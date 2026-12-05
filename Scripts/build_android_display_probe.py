#!/usr/bin/env python3
"""Add the matching upstream native SPICE/Metal client to an isolated probe.

No helper application, TCP service, JIT setup or game modifications. Keep the
parent's exact QEMU/graphics libraries; only add the original client's closure.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path, PurePosixPath
import plistlib
import re
import shutil
import subprocess
import zipfile
from build_android_system_probe_ios import ROOT, IPA_SHA256, sha

REVISION='d8d29fc810047a3ddcebb351cdadc8fe4b4f308d'
VENDOR=ROOT/('ThirdParty/CocoaSpice-'+REVISION)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',type=Path,required=True)
    p.add_argument('--ipa',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();base=a.base.resolve();out=a.output.resolve()
    if sha(a.ipa)!=IPA_SHA256:raise RuntimeError('Pinned original UTM SE IPA required')
    m=json.loads((base/'manifest.json').read_text());old=Path(m['app'])
    if sha(old/'AndroidSystem')!=m['executableSHA256']:raise RuntimeError('Parent binary changed')
    subprocess.run(['codesign','--verify','--deep','--strict',str(old)],check=True)
    profile=plistlib.loads(subprocess.check_output(['security','cms','-D','-i',str(old/'embedded.mobileprovision')],stderr=subprocess.DEVNULL))
    if profile['ExpirationDate']<=datetime.now(timezone.utc).replace(tzinfo=None):raise RuntimeError('Diagnostic signing profile expired')
    command=m.get('resignCommand') or next(c for c in m['commands'] if c[0]=='codesign' and '--entitlements' in c)
    identity=command[command.index('--sign')+1]
    out.mkdir(parents=True,exist_ok=False);app=out/'AndroidSystem.app'
    subprocess.run(['cp','-cR',str(old),str(app)],check=True)
    fw=app/'Frameworks';frameworks=dict(m['signedFrameworkSHA256']);new_frameworks={}
    commands=[]
    def run(cmd):
        cmd=list(map(str,cmd));commands.append(cmd)
        with (out/'build.log').open('a') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True)
    with zipfile.ZipFile(a.ipa) as z:
        prefix='Payload/UTM SE.app/Frameworks/';pending=['spice-client-glib-2.0.8.framework']
        while pending:
            name=pending.pop()
            if name in frameworks:continue
            if not re.fullmatch(r'[A-Za-z0-9_.-]+\.framework',name):raise RuntimeError('Invalid dependency')
            for entry in z.infolist():
                if not entry.filename.startswith(prefix+name+'/'):continue
                rel=PurePosixPath(entry.filename[len(prefix):])
                if rel.is_absolute() or '..' in rel.parts:raise RuntimeError('Unsafe archive path')
                if '_CodeSignature' in rel.parts:continue
                dest=fw.joinpath(*rel.parts)
                if entry.is_dir():dest.mkdir(parents=True,exist_ok=True)
                else:
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    with z.open(entry) as src,dest.open('wb') as dst:shutil.copyfileobj(src,dst)
            binary=fw/name/name.removesuffix('.framework')
            original=sha(binary)
            if subprocess.check_output(['lipo','-archs',str(binary)],text=True).strip()!='arm64':raise RuntimeError('ARM64 dependency required')
            for line in subprocess.check_output(['otool','-L',str(binary)],text=True).splitlines()[1:]:
                dependency=line.strip().split(' ',1)[0]
                if dependency.startswith('@rpath/'):
                    child=dependency.split('/')[1]
                    if child!=name and child not in frameworks:pending.append(child)
            run(['xcrun','strip','-x',binary])
            run(['codesign','--force','--sign',identity,'--timestamp=none',fw/name])
            frameworks[name]=sha(binary);new_frameworks[name]={'originalSHA256':original,'signedSHA256':frameworks[name]}
        for filename in ['default.metallib','Info.plist']:
            rel='CocoaSpice_CocoaSpiceRenderer.bundle/'+filename
            target=app/rel;target.parent.mkdir(exist_ok=True)
            target.write_bytes(z.read('Payload/UTM SE.app/'+rel))
    source=VENDOR/'Sources/CocoaSpice';renderer=VENDOR/'Sources/CocoaSpiceRenderer';ext=source/'ExternalHeaders'
    module=out/'CocoaSpiceRenderer.modulemap'
    module.write_text('module CocoaSpiceRenderer { umbrella header "'+str(renderer/'include/CocoaSpiceRenderer.h')+'" export * }\n')
    sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
    includes=[source,source/'include',renderer,renderer/'include',ext,
              ext/'glib-2.0',ext/'gstreamer-1.0',ext/'spice-1',ext/'spice-client-glib-2.0']
    flags=['-target','arm64-apple-ios18.0','-isysroot',sdk,'-O2','-fobjc-arc','-fblocks','-fmodules',
           '-fmodules-cache-path='+str(out/'module-cache'),'-fmodule-map-file='+str(module)]
    for include in includes:flags+=['-I',str(include)]
    files=sorted(f for f in source.glob('*.m') if f.name not in ['CSUSBDevice.m','CSUSBManager.m','gst_ios_init.m'])+[renderer/'CSMetalRenderer.m',ROOT/'RuntimeDeviceProbe/AndroidDisplay.m',ROOT/'RuntimeDeviceProbe/AndroidSpiceMedia.m']
    objects=[]
    for i,f in enumerate(files):
        obj=out/(str(i)+'.o');run(['xcrun','--sdk','iphoneos','clang',*flags,'-c',f,'-o',obj]);objects.append(obj)
    native=out/'android-system.o'
    run(['xcrun','--sdk','iphoneos','clang','-target','arm64-apple-ios18.0','-isysroot',sdk,
         '-std=c11','-O2','-Wall','-Wextra','-Werror','-c',ROOT/'RuntimeDeviceProbe/AndroidSystemEmulator.c','-o',native])
    bridge=out/'bridge.h';bridge.write_text('#include "'+str(ROOT/'RuntimeDeviceProbe/AndroidSystemEmulator.h')+'"\n#import "'+str(ROOT/'RuntimeDeviceProbe/AndroidDisplay.h')+'"\n')
    cmd=['xcrun','--sdk','iphoneos','swiftc','-target','arm64-apple-ios18.0','-sdk',sdk,'-O',
         '-parse-as-library','-module-cache-path',out/'module-cache','-D','HALLOW_ANDROID_DISPLAY',
         '-import-objc-header',bridge,ROOT/'Tests/AndroidSystemProbeApp.swift',ROOT/'RuntimeDeviceProbe/AndroidDisplayView.swift',
         native,*objects,'-F',fw,'-Xlinker','-rpath','-Xlinker','@executable_path/Frameworks']
    # Link the client's public dependencies only. EGL/GLES remain loaded by
    # the existing wrapper: their names collide with restricted SDK stubs.
    for name in ['spice-client-glib-2.0.8','glib-2.0.0','gobject-2.0.0','gio-2.0.0','gstreamer-1.0.0']:
        cmd+=['-framework',name]
    cmd+=['-framework','MetalKit','-framework','CoreImage','-framework','AudioToolbox','-o',app/'AndroidSystem']
    run(cmd)
    info=plistlib.loads((app/'Info.plist').read_bytes());build=datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
    info['CFBundleVersion']=build;(app/'Info.plist').write_bytes(plistlib.dumps(info))
    sources=[ROOT/'RuntimeDeviceProbe/AndroidDisplay.m',ROOT/'RuntimeDeviceProbe/AndroidDisplay.h',ROOT/'RuntimeDeviceProbe/AndroidSpiceMedia.m',
             ROOT/'RuntimeDeviceProbe/AndroidDisplayView.swift',ROOT/'Tests/AndroidSystemProbeApp.swift',
             ROOT/'RuntimeDeviceProbe/AndroidSystemEmulator.c',ROOT/'RuntimeDeviceProbe/AndroidSystemEmulator.h',Path(__file__).resolve()]
    sources+=[f for f in VENDOR.rglob('*') if f.is_file() and not f.is_symlink() and 'CocoaSpiceNoUsb' not in f.parts]
    shutil.copytree(base/'source-snapshot',out/'source-snapshot')
    for f in sources:
        rel=f.relative_to(ROOT);dest=out/'source-snapshot'/rel;dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(f,dest);m['sourceSHA256'][str(rel)]=sha(f)
    shutil.copyfile(VENDOR/'LICENSE',app/'CocoaSpice-LICENSE')
    command=list(command);command[-1]=str(app);run(command)
    run(['codesign','--verify','--deep','--strict',app])
    for name,digest in frameworks.items():
        if sha(fw/name/name.removesuffix('.framework'))!=digest:raise RuntimeError('Framework changed during build')
    m.update(buildID=build,app=str(app),executableSHA256=sha(app/'AndroidSystem'),
             signedFrameworkSHA256=frameworks,resignCommand=command,repackagedFrom=str(base),
             CocoaSpiceRevision=REVISION,addedClientFrameworks=new_frameworks,displayClientIntegrated=True,
             mediaProfile='raw local display only; audio and compressed media disabled',
             androidFrameQualified=False,gameplayQualified=False,fpsQualified=False)
    m['commands']+=commands
    (out/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')
    print(json.dumps({'buildID':build,'frameworks':len(frameworks),'clientIntegrated':True,'gameplayQualified':False}))

if __name__=='__main__':main()
