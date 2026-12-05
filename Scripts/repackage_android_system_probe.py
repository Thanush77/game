#!/usr/bin/env python3
"""Re-sign changed guest bootstrap data, retaining exact native code sections."""
import argparse
from datetime import datetime,timezone
import hashlib,json,plistlib,shutil,struct,subprocess
from pathlib import Path
from build_android_system_probe_ios import ROOT,archive_entry,sha
from android_kernel_modules import load as load_android_modules

QEMU54_IMAGE_SHA256='8215bca222194dcd65fc3d57451a25adb26691645dbdf00527847f7c0c2e844a'
QEMU54_MODULE_SHA256={
    'virtio_pci.ko':'9bb7dc9f5e56ddc5dde7a8ddbf6a8e838b4f823ff2a3c587615e321e49c74b6b',
    'virtio_blk.ko':'84662fa5b90481b19110d477bbf70600d789ed6515708dd2a1817b9a5c53a0da'}
UBUNTU515_IMAGE_SHA256='46618648b9028844a92d4a62c095c6c9bc9eb008b2feb80d9de80a02b9118081'
UBUNTU515_MODULE_SHA256={
    'virtio_blk.ko':'4ce2aa29b0bc4b240ab9fc6fa19c0c0144b90c38a997f09d30eda3cbafe05d19',
    'binder_linux.ko':'9a4145a9a8cbe0e617329fe50c3e9977f62bde601a25d864e08663b4e11d96b9'}

def sections(path):
    data=path.read_bytes();count=struct.unpack_from('<I',data,16)[0];pos=32;result={}
    if data[:4]!=b'\xcf\xfa\xed\xfe':raise RuntimeError('ARM64 Mach-O required')
    for _ in range(count):
        cmd,size=struct.unpack_from('<II',data,pos)
        if cmd==0x19:
            for i in range(struct.unpack_from('<I',data,pos+64)[0]):
                q=pos+72+80*i;name=data[q:q+32];length=struct.unpack_from('<Q',data,q+40)[0]
                offset=struct.unpack_from('<I',data,q+48)[0];flags=struct.unpack_from('<I',data,q+64)[0]&255
                if offset and flags not in [1,12,18]:result[name.hex()]=hashlib.sha256(data[offset:offset+length]).hexdigest()
        pos+=size
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--timeout-seconds',type=int,default=600)
    p.add_argument('--android13-qemu54-kernel',type=Path)
    p.add_argument('--android13-qemu54-modules',type=Path)
    p.add_argument('--rebuild-native-observer',action='store_true',
                   help='Recompile only the diagnostic C/Swift wrapper; retain exact vendor frameworks')
    p.add_argument('--art-mode',choices=['default','interpreter','aot'])
    p.add_argument('--virtual-cpus',type=int,choices=[1,2],
                   help='Isolated diagnostic only: two CPUs require the rebuilt native wrapper')
    p.add_argument('--translation-cache-mib',type=int,choices=[64,128],
                   help='Guest interpreter translation cache; no native JIT permission')
    p.add_argument('--zygote64-only',action='store_true',
                   help='Reversible guest-only ARM64 profile for the original ARM64 Winlator APK')
    p.add_argument('--virgl-graphics-probe',type=Path,
                   help='Sealed guest-to-Metal graphics probe manifest supplying signed ANGLE libraries')
    p.add_argument('--graphics-qualification',type=Path,
                   help='Matching physical result with a real guest GPU buffer round trip')
    p.add_argument('--shared-display',action='store_true',help='Low-rate real Android framebuffer diagnostic over a private local 9p share')
    p.add_argument('--network-stats-modules',action='store_true',help='Include matched PF_KEY driver required by the observed Android stats-map synchronization')
    p.add_argument('--reduced-boot-observer',action='store_true',help='Keep errors, fatal detection and boot milestones; omit per-service debug and repeated thread scans')
    p.add_argument('--ubuntu515-kernel-bundle',type=Path,
                   help='Exact Ubuntu 5.15.0-198 ARM64 kernel/modules with real tmpfs xattrs')
    p.add_argument('--preinstalled-system-manifest',type=Path,
                   help='Qualified owned system image with the original Winlator APK preinstalled')
    p.add_argument('--profile',type=Path,help='Renewed normal development profile for this isolated diagnostic')
    a=p.parse_args()
    if not 30<=a.timeout_seconds<=900:raise RuntimeError('Bounded timeout required')
    base=a.base.resolve();out=a.output.resolve();m=json.loads((base/'manifest.json').read_text())
    art_mode=a.art_mode or m.get('ARTMode','interpreter')
    kernel54=a.android13_qemu54_kernel
    if kernel54 and a.ubuntu515_kernel_bundle:raise RuntimeError('Select one matched kernel family')
    selected_kernel=kernel54
    selected_modules=QEMU54_MODULE_SHA256 if kernel54 else {}
    module_paths={n:a.android13_qemu54_modules/n for n in selected_modules}
    if bool(kernel54)!=bool(a.android13_qemu54_modules):raise RuntimeError('Matched kernel and modules required together')
    if kernel54:
        if sha(kernel54)!=QEMU54_IMAGE_SHA256:raise RuntimeError('Pinned Android13-release QEMU kernel required')
        for name,digest in QEMU54_MODULE_SHA256.items():
            if sha(a.android13_qemu54_modules/name)!=digest:raise RuntimeError('Mismatched kernel module: '+name)
    ubuntu=a.ubuntu515_kernel_bundle
    if a.shared_display and (not ubuntu or not a.rebuild_native_observer):
        raise RuntimeError('Shared display requires matched modules and native wrapper rebuild')
    if ubuntu:
        selected_kernel=ubuntu/'kernel.Image'
        module_paths=load_android_modules(ubuntu)
        if a.virgl_graphics_probe:module_paths.update(load_android_modules(ubuntu,graphics=True))
        if a.shared_display:module_paths.update(load_android_modules(ubuntu,sharing=True))
        if a.network_stats_modules:module_paths.update(load_android_modules(ubuntu,network_stats=True))
        selected_modules={name:sha(path) for name,path in module_paths.items()}
        if sha(selected_kernel)!=UBUNTU515_IMAGE_SHA256:raise RuntimeError('Pinned Ubuntu ARM64 kernel required')
        for name,digest in UBUNTU515_MODULE_SHA256.items():
            if sha(module_paths[name])!=digest:raise RuntimeError('Mismatched Ubuntu kernel module: '+name)
    replacements={'init':'Tests/Fixtures/AndroidSystemInit.sh','hallow-diagnostics.rc':'Tests/Fixtures/AndroidDiagnostics.rc'}
    additions={'hallow-cgroups.sh':'Tests/Fixtures/AndroidCgroupSetup.sh',
               'hallow-boot-progress.sh':'Tests/Fixtures/AndroidBootProgress.sh',
               'hallow-boot-report.sh':'Tests/Fixtures/AndroidWinlatorReport.sh',
               'hallow-frame-report.sh':'Tests/Fixtures/AndroidFrameReport.sh',
               'hallow-virtual-hardware.xml':'Tests/Fixtures/AndroidVirtualHardware.xml'}
    if a.zygote64_only:additions['hallow-zygote64.rc']='Tests/Fixtures/AndroidZygote64.rc'
    if a.virgl_graphics_probe:
        if not ubuntu or not a.rebuild_native_observer or not a.graphics_qualification:
            raise RuntimeError('Graphics integration requires matched kernel, native wrapper rebuild and physical qualification')
        graphics=json.loads(a.virgl_graphics_probe.read_text());qualification=json.loads(a.graphics_qualification.read_text())
        if not (qualification.get('stage')=='finished' and qualification.get('passed') and qualification.get('guestGPUBufferPassed') and
                qualification.get('buildID')==graphics['buildID'] and qualification.get('nativeJITSetupRequested') is False):
            raise RuntimeError('Physical guest GPU qualification required')
    native_sources=['RuntimeDeviceProbe/AndroidSystemEmulator.c','RuntimeDeviceProbe/AndroidSystemEmulator.h',
                    'Tests/AndroidSystemProbeApp.swift'] if a.rebuild_native_observer else []
    if a.shared_display:native_sources+=['RuntimeDeviceProbe/AndroidRawFrame.swift','RuntimeDeviceProbe/AndroidRawDisplayView.swift']
    extra_sources=['Tests/Fixtures/AndroidKernelCapabilities.c','Scripts/android_kernel_modules.py'] if ubuntu else []
    if a.network_stats_modules and not ubuntu:raise RuntimeError('Matched Ubuntu module bundle required for PF_KEY')
    if a.preinstalled_system_manifest:
        extra_sources+=['Scripts/preinstall_winlator_android.py']
        disk_source=json.loads(a.preinstalled_system_manifest.read_text())
        if disk_source.get('appAot'):
            if not disk_source['appAot'].get('acceptedByOriginalART'):
                raise RuntimeError('Original ART acceptance required for prepared app AOT')
            extra_sources+=['Scripts/prepare_android_aot_disk.py']
    resource_sources=set(replacements.values())|set(additions.values())|set(native_sources)|set(extra_sources)|{str(Path(__file__).resolve().relative_to(ROOT)),'Scripts/build_android_system_probe_ios.py'}
    for name,digest in m['sourceSHA256'].items():
        if name not in resource_sources and sha(ROOT/name)!=digest:raise RuntimeError('Native/non-resource source changed: '+name)
    old=Path(m['app']);subprocess.run(['codesign','--verify','--deep','--strict',str(old)],check=True)
    if sha(old/'AndroidSystem')!=m['executableSHA256']:raise RuntimeError('Parent executable changed')
    profile_path=a.profile.resolve() if a.profile else old/'embedded.mobileprovision'
    profile=plistlib.loads(subprocess.check_output(['security','cms','-D','-i',str(profile_path)],stderr=subprocess.DEVNULL))
    if (profile['Entitlements'].get('application-identifier')!='5D24ZUVL72.local.RuntimeDeviceProbe' or
        profile['ExpirationDate']<=datetime.now(timezone.utc).replace(tzinfo=None)):
        raise RuntimeError('Valid isolated diagnostic development profile required')
    out.mkdir(parents=True,exist_ok=False);app=out/'AndroidSystem.app'
    subprocess.run(['cp','-cR',str(old),str(app)],check=True)
    if a.profile:shutil.copyfile(profile_path,app/'embedded.mobileprovision')
    if a.virgl_graphics_probe:
        donor=Path(graphics['app'])
        for name in ['GLESv2.framework','EGL.framework']:
            expected=graphics['signedFrameworkSHA256'][name]
            if sha(donor/'Frameworks'/name/name.removesuffix('.framework'))!=expected:raise RuntimeError('Graphics donor changed')
            target=app/'Frameworks'/name
            if target.exists():shutil.rmtree(target)
            subprocess.run(['cp','-cR',str(donor/'Frameworks'/name),str(target)],check=True)
            m['signedFrameworkSHA256'][name]=expected
        m['graphicsPhysicalQualification']=qualification
    capability=None
    if ubuntu:
        compiler=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/clang-22'
        capability=out/'guest-capabilities.elf'
        command=[str(compiler),'--target=aarch64-linux-gnu','-O2','-std=c11','-Wall','-Wextra','-Werror',
                 '-fno-stack-protector','-fno-builtin','-ffreestanding','-mno-outline-atomics','-c',str(ROOT/extra_sources[0]),'-o',str(out/'guest-capabilities.o')]
        if a.network_stats_modules:command.insert(1,'-DHALLOW_KERNEL_REQUIRE_PF_KEY=1')
        subprocess.run(command,check=True);m['commands'].append(command)
        command=[str(compiler.parent/'lld'),'-flavor','gnu','-m','aarch64elf','-static','-e','_start',str(out/'guest-capabilities.o'),'-o',str(capability)]
        subprocess.run(command,check=True);m['commands'].append(command)
    raw=(app/'initramfs.cpio').read_bytes();pos=0;result=b'';changed=set()
    while pos<len(raw):
        h=raw[pos:pos+110]
        if h[:6]!=b'070701':raise RuntimeError('Expected generated newc archive')
        values=[int(h[6+i*8:14+i*8],16) for i in range(13)]
        length,namesize=values[6],values[11];name=raw[pos+110:pos+110+namesize-1].decode();body=(pos+110+namesize+3)&~3;payload=raw[body:body+length]
        if name in replacements:
            payload=(ROOT/replacements[name]).read_bytes();changed.add(name)
            if name=='hallow-diagnostics.rc' and art_mode=='default':
                for line in [b'    setprop dalvik.vm.usejit false\n', b'    setprop dalvik.vm.usejitprofiles false\n',
                             b'    setprop dalvik.vm.extra-opts -Xint\n']:
                    if payload.count(line)!=1:raise RuntimeError('ART diagnostic definition changed')
                    payload=payload.replace(line,b'')
            elif name=='hallow-diagnostics.rc' and art_mode=='aot':
                payload=payload.replace(b'    setprop dalvik.vm.extra-opts -Xint\n',b'')
            if name=='hallow-diagnostics.rc' and a.reduced_boot_observer:
                original=b'SystemServerTiming:D'
                if payload.count(original)!=1:raise RuntimeError('Unexpected Android log filter')
                payload=payload.replace(original,b'SystemServerTiming:W')
                command=b'/system/bin/sh /hallow/boot-progress.sh & '
                if payload.count(command)!=1:raise RuntimeError('Unexpected Android observer service')
                payload=payload.replace(command,b'')
        if selected_kernel and name=='TRAILER!!!':
            plan=' '.join(Path(n).stem for n in selected_modules)+'\n'
            result+=archive_entry('hallow-kernel-modules',0o100644,plan.encode(),ino=80)
            for i,module in enumerate(selected_modules):
                result+=archive_entry('modules/'+module,0o100644,module_paths[module].read_bytes(),ino=81+i)
        if name=='TRAILER!!!':
            if a.virgl_graphics_probe:result+=archive_entry('hallow-host-graphics',0o100644,b'',ino=96)
            if a.shared_display:result+=archive_entry('hallow-shared-display',0o100644,b'',ino=97)
            for i,(added,source) in enumerate(additions.items()):
                result+=archive_entry(added,0o100755,(ROOT/source).read_bytes(),ino=90+i)
            if capability:result+=archive_entry('hallow-kernel-capabilities',0o100755,capability.read_bytes(),ino=95)
        replaced_module=selected_kernel and (name.startswith('modules/') or name=='hallow-kernel-modules')
        if name not in additions and name not in ['hallow-zygote64.rc','hallow-host-graphics','hallow-shared-display'] and not replaced_module and not (capability and name=='hallow-kernel-capabilities'):
            result+=archive_entry(name,values[1],payload,values[9],values[10],values[0])
        pos=(body+length+3)&~3
        if name=='TRAILER!!!':break
    if changed!=set(replacements):raise RuntimeError('Both guest resources must exist in parent')
    (app/'initramfs.cpio').write_bytes(result)
    if selected_kernel:
        # The cloned parent normally already contains this exact kernel.
        # Rewriting it needlessly allocates another ~47 MB on the small Mac.
        if sha(selected_kernel)!=sha(app/'kernel.Image'):
            temporary=app/'kernel.Image.replacement'
            subprocess.run(['cp','-c',str(selected_kernel),str(temporary)],check=True)
            temporary.replace(app/'kernel.Image')
        m['kernelSHA256']=sha(app/'kernel.Image')
        m['kernelFamily']='Ubuntu 5.15.0-198-generic ARM64' if ubuntu else 'AOSP Android13-release emulator kernel 5.4.78-android12'
        m['kernelGitBlob']=None if ubuntu else '773d45866c7b8762f594b5e65359a30ac4698b35'
        m['kernelModuleSHA256']=selected_modules
        if ubuntu:
            m['kernelPackageProvenance']=json.loads((ubuntu/'provenance.json').read_text())
            m['kernelModulePlan']=json.loads((ubuntu/'android-modules/manifest.json').read_text())
            if a.shared_display:m['kernelSharingModulePlan']=json.loads((ubuntu/'android-sharing-modules/manifest.json').read_text())
            if a.network_stats_modules:m['kernelNetworkStatsModulePlan']=json.loads((ubuntu/'android-network-stats-modules/manifest.json').read_text())
    config=json.loads((app/'probe-mode.json').read_text());config['timeoutSeconds']=a.timeout_seconds;config['ARTMode']=art_mode
    config['zygote64Only']=a.zygote64_only
    config['virglGraphics']=bool(a.virgl_graphics_probe)
    config['sharedDisplay']=a.shared_display
    config['reducedBootObserver']=a.reduced_boot_observer
    if a.virtual_cpus is not None:config['virtualCPUs']=a.virtual_cpus
    if a.translation_cache_mib is not None:config['translationCacheMiB']=a.translation_cache_mib
    if a.preinstalled_system_manifest:
        disk=json.loads(a.preinstalled_system_manifest.read_text())
        if (disk['baseSystemImageSHA256']!=config['diskManifest']['systemImageSHA256'] or
            disk['privilegedApp'] or disk['filesystemCheckReturnCode']!=0 or
            sha(a.preinstalled_system_manifest.parent/'system.img')!=disk['systemImageSHA256']):
            raise RuntimeError('Unqualified preinstalled diagnostic system image')
        config['diskManifest']['preinstalledSystem']=disk
        config['diskManifest']['systemImageSHA256']=disk['systemImageSHA256']
        filename=disk.get('systemImageFilename','system-preinstalled-v1.img')
        if Path(filename).name!=filename or not filename.endswith('.img'):
            raise RuntimeError('Owned system image basename required')
        config['systemImageFilename']=filename
        m['androidDisks']=config['diskManifest']
    (app/'probe-mode.json').write_text(json.dumps(config,indent=2)+'\n')
    info=plistlib.loads((app/'Info.plist').read_bytes());build=datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S');info['CFBundleVersion']=build;(app/'Info.plist').write_bytes(plistlib.dumps(info))
    shutil.copytree(base/'source-snapshot',out/'source-snapshot')
    for source in list(replacements.values())+list(additions.values())+native_sources+extra_sources+['Scripts/build_android_system_probe_ios.py',str(Path(__file__).resolve().relative_to(ROOT))]:
        destination=out/'source-snapshot'/source;destination.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/source,destination);m['sourceSHA256'][source]=sha(ROOT/source)
    if a.rebuild_native_observer:
        sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
        header=out/'bridge.h';header.write_text('#include "'+str(ROOT/'RuntimeDeviceProbe/AndroidSystemEmulator.h')+'"\n')
        native=out/'android-system.o'
        commands=[['xcrun','--sdk','iphoneos','clang','-target','arm64-apple-ios18.0','-isysroot',sdk,
                   '-std=c11','-O2','-Wall','-Wextra','-Werror','-c',str(ROOT/native_sources[0]),'-o',str(native)],
                  ['xcrun','--sdk','iphoneos','swiftc','-target','arm64-apple-ios18.0','-sdk',sdk,'-O',
                   '-parse-as-library','-module-cache-path',str(out/'module-cache'),'-import-objc-header',str(header),
                   str(ROOT/native_sources[2]),str(native),'-Xlinker','-rpath','-Xlinker','@executable_path/Frameworks',
                   '-o',str(app/'AndroidSystem')]]
        if a.shared_display:
            commands[1][commands[1].index('-parse-as-library'):commands[1].index('-parse-as-library')]=['-D','HALLOW_ANDROID_RAW_DISPLAY']
            index=commands[1].index(str(native))
            commands[1][index:index]=[str(ROOT/source) for source in native_sources[3:]]
        with (out/'native-build.log').open('w') as log:
            for command in commands:subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True)
        m['commands'].extend(commands)
    command=list(next(c for c in m['commands'] if c[0]=='codesign' and '--entitlements' in c));command[-1]=str(app)
    subprocess.run(command,check=True,capture_output=True);subprocess.run(['codesign','--verify','--deep','--strict',str(app)],check=True)
    unchanged=sections(old/'AndroidSystem')==sections(app/'AndroidSystem')
    if not a.rebuild_native_observer and not unchanged:raise RuntimeError('Native code/data sections changed')
    if not all(sha(app/'Frameworks'/n/n.removesuffix('.framework'))==h for n,h in m['signedFrameworkSHA256'].items()):raise RuntimeError('Native framework changed')
    m.update(buildID=build,app=str(app),initramfsSHA256=sha(app/'initramfs.cpio'),modeSHA256=sha(app/'probe-mode.json'),executableSHA256=sha(app/'AndroidSystem'),nativeSectionsUnchanged=unchanged,resourceOnlyRepackage=not a.rebuild_native_observer,repackagedFrom=str(base),ARTMode=art_mode,zygote64Only=a.zygote64_only,resignCommand=command,profileUUID=profile['UUID'],profileExpiration=profile['ExpirationDate'].isoformat()+'Z')
    (out/'manifest.json').write_text(json.dumps(m,indent=2)+'\n');print(json.dumps({'buildID':build,'nativeSectionsUnchanged':unchanged,'vendorFrameworksUnchanged':True}))

if __name__=='__main__':main()
