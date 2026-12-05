#!/usr/bin/env python3
"""Build an isolated real-kernel save/restore fixture with the sealed iOS engine.

Reuses a previously signed/pinned Android diagnostic's exact vendor frameworks.
No game, Telegram or HALLOW app files are read or changed. Only normal signing.
"""
import argparse,hashlib,json,plistlib,shutil,subprocess
from datetime import datetime,timezone
from pathlib import Path
from build_android_system_probe_ios import ROOT,archive_entry,sha

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();base=a.base.resolve();out=a.output.resolve()
    parent=json.loads((base/'manifest.json').read_text());old=Path(parent['app'])
    subprocess.run(['codesign','--verify','--deep','--strict',str(old)],check=True)
    if sha(old/'AndroidSystem')!=parent['executableSHA256']:raise RuntimeError('Parent executable changed')
    for name,digest in parent['signedFrameworkSHA256'].items():
        if sha(old/'Frameworks'/name/name.removesuffix('.framework'))!=digest:raise RuntimeError('Parent vendor engine changed')
    out.mkdir(parents=True,exist_ok=False);app=out/'AndroidSystem.app'
    subprocess.run(['cp','-cR',str(old),str(app)],check=True)
    # Keep only the real virtio block module and pinned static BusyBox from the
    # old archive. The checkpoint workload is independent of Android services.
    raw=(app/'initramfs.cpio').read_bytes();pos=0;members={}
    while pos<len(raw):
        h=raw[pos:pos+110]
        if h[:6]!=b'070701':raise RuntimeError('Generated newc archive required')
        values=[int(h[6+8*i:14+8*i],16) for i in range(13)]
        name=raw[pos+110:pos+110+values[11]-1].decode();start=(pos+110+values[11]+3)&~3
        members[name]=raw[start:start+values[6]];pos=(start+values[6]+3)&~3
        if name=='TRAILER!!!':break
    if hashlib.sha256(members['bin/busybox']).hexdigest()!='a6bb1e6e349cbdfa690a78cd0017413c5446bdae02ee003ceb682d4ae1a004ff':
        raise RuntimeError('Pinned static BusyBox required')
    module=members['modules/virtio_blk.ko']
    if hashlib.sha256(module).hexdigest()!=parent['kernelModuleSHA256']['virtio_blk.ko']:raise RuntimeError('Pinned block driver required')
    source_names=['Scripts/build_android_checkpoint_probe.py','RuntimeDeviceProbe/AndroidSystemEmulator.c',
                  'RuntimeDeviceProbe/AndroidSystemEmulator.h','Tests/AndroidCheckpointProbeApp.swift',
                  'Tests/Fixtures/AndroidCheckpoint.c','Tests/Fixtures/AndroidCheckpointInit.sh']
    sources={name:sha(ROOT/name) for name in source_names}
    for name in source_names:
        target=out/'source-snapshot'/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,target)
    compiler=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/clang-22'
    commands=[]
    def run(command,log):
        command=list(map(str,command));commands.append(command);subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True)
    with (out/'build.log').open('w') as log:
        run([compiler,'--target=aarch64-linux-gnu','-O2','-std=c11','-Wall','-Wextra','-Werror','-fno-stack-protector',
             '-fno-builtin','-ffreestanding','-c',ROOT/'Tests/Fixtures/AndroidCheckpoint.c','-o',out/'guest.o'],log)
        run([compiler.parent/'lld','-flavor','gnu','-m','aarch64elf','-static','-e','_start',out/'guest.o','-o',out/'guest.elf'],log)
        cpio=b''
        for i,name in enumerate(['bin','dev','proc','sys','modules']):cpio+=archive_entry(name,0o40755,ino=i+1)
        cpio+=archive_entry('dev/console',0o20600,major=5,minor=1,ino=6)
        cpio+=archive_entry('dev/null',0o20666,major=1,minor=3,ino=7)
        for i,(name,data,mode) in enumerate([
            ('init',(ROOT/'Tests/Fixtures/AndroidCheckpointInit.sh').read_bytes(),0o100755),
            ('bin/busybox',members['bin/busybox'],0o100755),
            ('modules/virtio_blk.ko',module,0o100644),
            ('hallow-checkpoint',(out/'guest.elf').read_bytes(),0o100755)]):
            cpio+=archive_entry(name,mode,data,ino=8+i)
        cpio+=archive_entry('TRAILER!!!',0,ino=12);(app/'initramfs.cpio').write_bytes(cpio)
        sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
        header=out/'bridge.h';header.write_text('#include "'+str(ROOT/'RuntimeDeviceProbe/AndroidSystemEmulator.h')+'"\n')
        run(['xcrun','--sdk','iphoneos','clang','-target','arm64-apple-ios18.0','-isysroot',sdk,'-std=c11','-O2',
             '-Wall','-Wextra','-Werror','-c',ROOT/'RuntimeDeviceProbe/AndroidSystemEmulator.c','-o',out/'native.o'],log)
        run(['xcrun','--sdk','iphoneos','swiftc','-target','arm64-apple-ios18.0','-sdk',sdk,'-O','-parse-as-library',
             '-module-cache-path',out/'module-cache','-import-objc-header',header,ROOT/'Tests/AndroidCheckpointProbeApp.swift',out/'native.o',
             '-Xlinker','-rpath','-Xlinker','@executable_path/Frameworks','-o',app/'AndroidSystem'],log)
    config={'mode':'checkpoint-fixture','machine':'virt,gic-version=2','cpu':'cortex-a53','ramMiB':256,
            'nativeSHA256':sha(app/'AndroidSystem'),'kernelSHA256':sha(app/'kernel.Image'),'initramfsSHA256':sha(app/'initramfs.cpio'),
            'vendorFrameworkSHA256':parent['signedFrameworkSHA256'],'diskBytes':1<<20,'gpuAttached':False}
    (app/'probe-mode.json').write_text(json.dumps(config,sort_keys=True,indent=2)+'\n')
    build=datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
    info=plistlib.loads((app/'Info.plist').read_bytes());info.update(CFBundleVersion=build,CFBundleDisplayName='Android Checkpoint Experiment')
    (app/'Info.plist').write_bytes(plistlib.dumps(info))
    command=list(next(c for c in parent['commands'] if c[0]=='codesign' and '--entitlements' in c));command[-1]=str(app)
    subprocess.run(command,check=True,capture_output=True);subprocess.run(['codesign','--verify','--deep','--strict',str(app)],check=True)
    for name,digest in sources.items():
        if sha(ROOT/name)!=digest:raise RuntimeError('Source changed during checkpoint build')
    manifest={'buildID':build,'app':str(app),'repackagedFrom':str(base),'scope':'Kernel+disk fixture only; no Android/GTA/FPS qualification',
              'sourceSHA256':sources,'commands':commands+[command],'signedFrameworkSHA256':parent['signedFrameworkSHA256'],
              'configuration':config,'executableSHA256':sha(app/'AndroidSystem'),'HALLOWModified':False}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps({'buildID':build,'app':str(app),'vendorFrameworksUnchanged':True}))

if __name__=='__main__':main()
