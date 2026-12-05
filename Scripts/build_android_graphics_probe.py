#!/usr/bin/env python3
"""Verify the pinned iOS ANGLE Metal backend without changing HALLOW or games."""
import argparse,json,plistlib,shutil,subprocess,zipfile
from datetime import datetime,timezone
from pathlib import Path,PurePosixPath
from build_android_system_probe_ios import ROOT,IPA_SHA256,sha
from build_android_system_probe_ios import archive_entry
from android_kernel_modules import load as load_modules

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True)
    p.add_argument('--ipa',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--guest-buffer-kernel-bundle',type=Path,help='Matched Ubuntu DRM/Virtio-GPU module profile')
    a=p.parse_args()
    if sha(a.ipa)!=IPA_SHA256:raise RuntimeError('Pinned official UTM SE IPA required')
    base=a.base.resolve();out=a.output.resolve();m=json.loads((base/'manifest.json').read_text());old=Path(m['app'])
    subprocess.run(['codesign','--verify','--deep','--strict',str(old)],check=True)
    if sha(old/'AndroidSystem')!=m['executableSHA256']:raise RuntimeError('Parent native code changed')
    out.mkdir(parents=True,exist_ok=False);app=out/'AndroidSystem.app'
    subprocess.run(['cp','-cR',str(old),str(app)],check=True)
    command=list(next(c for c in m['commands'] if c[0]=='codesign' and '--entitlements' in c));command[-1]=str(app)
    identity=command[command.index('--sign')+1]
    original={};signed=dict(m['signedFrameworkSHA256'])
    with zipfile.ZipFile(a.ipa) as z:
        for name in ['GLESv2','EGL']:
            prefix=f'Payload/UTM SE.app/Frameworks/{name}.framework/'
            for info in z.infolist():
                if not info.filename.startswith(prefix):continue
                relative=PurePosixPath(info.filename[len('Payload/UTM SE.app/Frameworks/'):])
                if relative.is_absolute() or '..' in relative.parts:raise RuntimeError('Unsafe vendor archive path')
                if '_CodeSignature' in relative.parts:continue
                target=app/'Frameworks'/str(relative)
                if info.is_dir():target.mkdir(parents=True,exist_ok=True)
                else:target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(z.read(info))
            framework=app/'Frameworks'/f'{name}.framework';original[name]=sha(framework/name)
            subprocess.run(['codesign','--force','--sign',identity,str(framework)],check=True,capture_output=True)
            signed[name+'.framework']=sha(framework/name)
    sources=['Scripts/build_android_graphics_probe.py','RuntimeDeviceProbe/AndroidMetalGraphics.c',
             'RuntimeDeviceProbe/AndroidMetalGraphics.h','RuntimeDeviceProbe/AndroidSystemEmulator.c',
             'RuntimeDeviceProbe/AndroidSystemEmulator.h','Tests/AndroidGraphicsProbeApp.swift']
    if a.guest_buffer_kernel_bundle:
        sources+=['Tests/Fixtures/AndroidGraphicsBuffer.c','Tests/Fixtures/AndroidGraphicsInit.sh','Scripts/android_kernel_modules.py']
    seals={name:sha(ROOT/name) for name in sources}
    for name in sources:
        dest=out/'source-snapshot'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,dest)
    sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
    bridge=out/'bridge.h';bridge.write_text(''.join('#include "'+str(ROOT/name)+'"\n' for name in ['RuntimeDeviceProbe/AndroidMetalGraphics.h','RuntimeDeviceProbe/AndroidSystemEmulator.h']))
    commands=[]
    with (out/'build.log').open('w') as log:
        if a.guest_buffer_kernel_bundle:
            if sha(app/'kernel.Image')!='46618648b9028844a92d4a62c095c6c9bc9eb008b2feb80d9de80a02b9118081':raise RuntimeError('Matched pinned Ubuntu kernel required')
            modules=load_modules(a.guest_buffer_kernel_bundle,graphics=True)
            raw=(app/'initramfs.cpio').read_bytes();pos=0;busybox=None
            while pos<len(raw):
                h=raw[pos:pos+110];values=[int(h[6+8*i:14+8*i],16) for i in range(13)];name=raw[pos+110:pos+110+values[11]-1].decode();start=(pos+110+values[11]+3)&~3
                if name=='bin/busybox':busybox=raw[start:start+values[6]]
                pos=(start+values[6]+3)&~3
                if name=='TRAILER!!!':break
            if not busybox:raise RuntimeError('Parent static BusyBox required')
            compiler=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/clang-22'
            guest_commands=[[str(compiler),'--target=aarch64-linux-gnu','-O2','-std=c11','-Wall','-Wextra','-Werror','-fno-stack-protector','-fno-builtin','-ffreestanding','-c',str(ROOT/'Tests/Fixtures/AndroidGraphicsBuffer.c'),'-o',str(out/'guest.o')],
                            [str(compiler.parent/'lld'),'-flavor','gnu','-m','aarch64elf','-static','-e','_start',str(out/'guest.o'),'-o',str(out/'guest.elf')]]
            for c in guest_commands:subprocess.run(c,stdout=log,stderr=subprocess.STDOUT,check=True)
            commands+=guest_commands
            cpio=b''
            for i,name in enumerate(['bin','dev','proc','sys','modules']):cpio+=archive_entry(name,0o40755,ino=i+1)
            cpio+=archive_entry('dev/console',0o20600,major=5,minor=1,ino=6)
            for i,(name,data,mode) in enumerate([('init',(ROOT/'Tests/Fixtures/AndroidGraphicsInit.sh').read_bytes(),0o100755),('bin/busybox',busybox,0o100755),('hallow-graphics-buffer',(out/'guest.elf').read_bytes(),0o100755),('hallow-graphics-modules',(' '.join(modules)+'\n').encode(),0o100644)]+[('modules/'+n,p.read_bytes(),0o100644) for n,p in modules.items()]):
                cpio+=archive_entry(name,mode,data,ino=i+7)
            cpio+=archive_entry('TRAILER!!!',0,ino=30);(app/'initramfs.cpio').write_bytes(cpio)
        for name in ['AndroidMetalGraphics','AndroidSystemEmulator']:
            commands.append(['xcrun','--sdk','iphoneos','clang','-target','arm64-apple-ios18.0','-isysroot',sdk,'-O2','-std=c11',
                             '-Wall','-Wextra','-Werror','-c',str(ROOT/f'RuntimeDeviceProbe/{name}.c'),'-o',str(out/(name+'.o'))])
        commands.append(['xcrun','--sdk','iphoneos','swiftc','-target','arm64-apple-ios18.0','-sdk',sdk,'-O','-parse-as-library',
                         '-module-cache-path',str(out/'module-cache'),'-import-objc-header',str(bridge),str(ROOT/'Tests/AndroidGraphicsProbeApp.swift'),
                         str(out/'AndroidMetalGraphics.o'),str(out/'AndroidSystemEmulator.o'),'-Xlinker','-rpath','-Xlinker','@executable_path/Frameworks',
                         '-o',str(app/'AndroidSystem')])
        for c in commands:
            if c not in (guest_commands if a.guest_buffer_kernel_bundle else []):subprocess.run(c,stdout=log,stderr=subprocess.STDOUT,check=True)
    build=datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
    info=plistlib.loads((app/'Info.plist').read_bytes());info.update(CFBundleVersion=build,CFBundleDisplayName='Android Graphics Experiment')
    (app/'Info.plist').write_bytes(plistlib.dumps(info));(app/'probe-mode.json').write_text(json.dumps({'mode':'native-Metal-graphics-check','guestBufferProbe':bool(a.guest_buffer_kernel_bundle)})+'\n')
    subprocess.run(command,check=True,capture_output=True);subprocess.run(['codesign','--verify','--deep','--strict',str(app)],check=True)
    for name,digest in m['signedFrameworkSHA256'].items():
        if sha(app/'Frameworks'/name/name.removesuffix('.framework'))!=digest:raise RuntimeError('Existing vendor framework changed')
    for name,digest in seals.items():
        if sha(ROOT/name)!=digest:raise RuntimeError('Source changed during graphics build')
    manifest={'buildID':build,'app':str(app),'repackagedFrom':str(base),'commands':commands+[command],
              'sourceSHA256':seals,'originalGraphicsFrameworkSHA256':original,'signedFrameworkSHA256':signed,
              'guestGraphicsModules':{n:sha(p) for n,p in modules.items()} if a.guest_buffer_kernel_bundle else {},
              'executableSHA256':sha(app/'AndroidSystem'),'HALLOWModified':False,'GTAQualified':False}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps({'buildID':build,'app':str(app),'originalEngineUnchanged':True}))

if __name__=='__main__':main()
