#!/usr/bin/env python3
"""Build checked copied-string hosts and an isolated iPhone qualification.

Preserves the previous renderer baseline. A passing native host report is
required before building the phone test; physical results are verified later.
This is a bounded native delta, not a new GTA or complete-renderer qualification.
"""
import argparse, hashlib, json, plistlib, re, subprocess
from datetime import datetime, timezone
from pathlib import Path
from build_webkit_x64_probe_ios import copy_resource

ROOT=Path(__file__).resolve().parents[1]
NATIVE=['PCGameRuntime/WebKitGuestEngine/MetalHost.m','RuntimeDeviceProbe/JitFreeMetalBridge.c',
        'Tests/WebKitMetalPublicProvider.m','PCGameRuntime/WebKitGuestEngine/WebKitRenderSnapshots.c']
DELTA=NATIVE[:3]+['RuntimeDeviceProbe/JitFreeMetalBridge.h']
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['qualified','baseline','output','profile','module-cache']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--resume',action='store_true',help='Retain passed checks only with identical implementation/test source hashes')
    a=p.parse_args();out=a.output.resolve();q=a.qualified.resolve();base=a.baseline.resolve()
    if out.exists() and not a.resume:raise RuntimeError('Fresh qualification directory required')
    out.mkdir(parents=True,exist_ok=a.resume);host=out/'host';host.mkdir(exist_ok=a.resume)
    names=NATIVE+['RuntimeDeviceProbe/JitFreeMetalBridge.h','PCGameRuntime/WebKitGuestEngine/MetalHost.h',
     'Tests/WebKitMetalCommands.inc','Tests/WebKitMetalStringOracle.m','Tests/WebKitMetalStringOracle.h',
     'Tests/WebKitMetalStringHostTool.m','Tests/WebKitMetalHostTool.m','Tests/WebKitMetalStringTests.js',
     'Tests/JitFreeMetalStringTests.c','Tests/WebKitMetalStringDeviceApp.swift',
     'Tests/WebKitX64HostService.swift','Tests/WebKitX64ClockImports.h','PCGameRuntime/WebKitGuestEngine/NTFileHost.swift',
     'Scripts/qualify_webkit_metal_strings.py']
    names+=['RuntimeDeviceProbe/'+f.name for f in (ROOT/'RuntimeDeviceProbe').glob('JitFreeMetal*.inc')]
    names+=['Tests/'+f.name for f in (ROOT/'Tests').glob('JitFreeMetal*Tests.c')]
    names+=['Tests/WebKitMetalBufferHostTests.js','PCGameRuntime/WebKitGuestEngine/WebKitRenderSnapshots.h']
    names+=['PCGameRuntime/WebKitGuestEngine/'+s+'.js' for s in ['X64Wasm','WindowsRuntime','WindowsThreads','WindowsProcess','WindowsMetal']]
    names+=['ThirdParty/downloads/madeira/research/dxmt/src/winemetal/'+s for s in ['winemetal.h','winemetal_thunks.h']]
    sources={n:sha(ROOT/n) for n in names}
    if a.resume:
        old=json.loads((out/'source-hashes.json').read_text())
        delta={n for n in set(old)|set(sources) if old.get(n)!=sources.get(n)}
        if delta-{'Scripts/qualify_webkit_metal_strings.py'}:raise RuntimeError('Cannot resume changed implementation/tests: '+str(delta))
        (out/'prior-source-hashes.json').write_text(json.dumps(old,indent=2)+'\n')
    (out/'source-hashes.json').write_text(json.dumps(sources,indent=2)+'\n')
    log=(out/'build.log').open('a' if a.resume else 'w')
    def run(cmd,timeout=180):
        r=subprocess.run([str(x) for x in cmd],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=timeout);log.flush();r.check_returncode()
    flags=['-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-I',ROOT/'RuntimeDeviceProbe',
           '-DPC_JF_METAL_GAME_TEXTURES=1','-DPC_JF_METAL_GAME_RENDER=1']
    for n in NATIVE:
        if not a.resume:run(['xcrun','clang',*flags,'-c',ROOT/n,'-o',host/(Path(n).stem+'.o')])
    objects=[host/(Path(n).stem+'.o') for n in NATIVE]
    for tool,extra in [('metal-host',[]),('string-host',[ROOT/'Tests/WebKitMetalStringOracle.m'])]:
        if a.resume and (host/tool).exists():continue
        source='WebKitMetalStringHostTool.m' if extra else 'WebKitMetalHostTool.m'
        run(['xcrun','clang',*flags,ROOT/'Tests'/source,*extra,*objects,'-framework','Foundation','-framework','Metal','-o',host/tool])
    # Recheck the existing native ownership/command families against this core.
    from probe_webkit_x64_translator import METAL_BOUNDARY_TESTS
    boundaries={}
    for source in [*METAL_BOUNDARY_TESTS,Path('Tests/JitFreeMetalBridgeTests.c'),Path('Tests/JitFreeMetalStringTests.c')]:
        previous=host/(source.stem+'.json');err=host/(source.stem+'.stderr')
        if a.resume and previous.exists() and previous.stat().st_size and err.exists() and not err.read_text():
            d=json.loads(previous.read_text())
            d['checks']=d.get('checks',d.get('testCases',0))
            if d.get('passed') and d.get('checks',0)>0:
                boundaries[source.stem]=d;print(source.stem,'RETAINED PASS',d['checks'],flush=True);continue
        includes_core=source.stem in ['JitFreeMetalBufferTextureTests','JitFreeMetalRenderTests','JitFreeMetalBlitTests','JitFreeMetalLogTests','JitFreeMetalWritebackTests']
        exe=host/source.stem
        selected_flags=flags;core=host/'JitFreeMetalBridge.o'
        if source.stem=='JitFreeMetalBridgeTests':
            # This original fixture asserts the separate diagnostic ABI (e.g.
            # operation13 size16); game-mode operation13 has its original size8.
            selected_flags=[x for x in flags if not str(x).startswith('-DPC_JF_METAL_GAME_')]
            core=host/'diagnostic-core.o'
            run(['xcrun','clang',*selected_flags,'-c',ROOT/'RuntimeDeviceProbe/JitFreeMetalBridge.c','-o',core])
        run(['xcrun','clang',*selected_flags,'-I',ROOT/'Tests',ROOT/source,*([] if includes_core else [core]),'-o',exe])
        r=subprocess.run([str(exe)],capture_output=True,text=True,timeout=60)
        (host/(source.stem+'.json')).write_text(r.stdout);(host/(source.stem+'.stderr')).write_text(r.stderr)
        r.check_returncode();d=json.loads(r.stdout);d['checks']=d.get('checks',d.get('testCases',0))
        if not d.get('passed') or not d.get('checks') or r.stderr:raise RuntimeError('Native boundary failed: '+source.stem)
        boundaries[source.stem]=d
        print(source.stem,'PASS',d['checks'],flush=True)
    run(['node',ROOT/'Tests/WebKitMetalStringTests.js',q,host/'string-host',host/'strings.json'])
    result=json.loads((host/'strings.json').read_text())
    if not result.get('passed') or not result.get('originalExportsExecuted') or result.get('nativeHostExit')!=0 or result.get('nativeSanitizerOutput'):
        raise RuntimeError('Actual original string exports/native sanitizer failed')
    run(['node',ROOT/'Tests/WebKitMetalBufferHostTests.js',host/'metal-host',host/'buffers.json'])
    buffers=json.loads((host/'buffers.json').read_text())
    if not buffers.get('passed') or buffers.get('nativeHostExit')!=0 or buffers.get('nativeSanitizerOutput'):raise RuntimeError('Actual native buffer/command regression failed')
    (out/'host-validation.json').write_text(json.dumps({'status':'HOST_ORIGINAL_METAL_STRINGS_CHECKED',
     'sources':sources,'boundaries':boundaries,'strings':result,'buffers':buffers,'gtaVTested':False},indent=2)+'\n')
    app=out/'RuntimeDeviceProbe.app';folder=app/'StringProbe';folder.mkdir(parents=True)
    js=['X64Wasm','WindowsRuntime','WindowsThreads','WindowsProcess','WindowsMetal']
    for name in js:copy_resource(ROOT/'PCGameRuntime/WebKitGuestEngine'/(name+'.js'),folder/(name+'.js'))
    copy_resource(ROOT/'Tests/WebKitMetalStringTests.js',folder/'strings.js')
    for name in ['ntdll.dll','kernelbase.dll','kernel32.dll','ucrtbase.dll','winemetal.dll','metal-shader.exe',
                 'c_1252.nls','c_437.nls','l_intl.nls','locale.nls','sortdefault.nls','normnfc.nls','c_20127.nls']:
        copy_resource(q/name,folder/name)
    (folder/'index.html').write_text('<!doctype html><meta charset="utf-8"><p>Checking original Metal string exports…</p>'+''.join('<script src="'+n+'.js"></script>' for n in js)+'''<script src="strings.js"></script><script>
    (async()=>{try {
      const resource=async n=>new Uint8Array(await(await fetch(n)).arrayBuffer()),oracle=await(await fetch('oracle.json')).json();
      const result=await PCMetalStringTests.run(resource,r=>window.webkit.messageHandlers.hostService.postMessage(r),oracle);
      window.webkit.messageHandlers.result.postMessage(JSON.stringify(result));
    }catch(e){window.webkit.messageHandlers.result.postMessage(JSON.stringify({passed:false,error:String(e),stack:e.stack}));}})();</script>''')
    profile=plistlib.loads(subprocess.check_output(['security','cms','-D','-i',str(a.profile)],stderr=subprocess.DEVNULL))
    if profile['ExpirationDate'].replace(tzinfo=timezone.utc)<=datetime.now(timezone.utc) or not profile['Entitlements']['application-identifier'].endswith('.local.RuntimeDeviceProbe'):
        raise RuntimeError('Valid matching diagnostic profile required')
    certificates={hashlib.sha1(c).hexdigest().upper() for c in profile['DeveloperCertificates']}
    identities=subprocess.check_output(['security','find-identity','-v','-p','codesigning'],text=True)
    identity=next((s for s in re.findall(r'\b[0-9A-F]{40}\b',identities) if s in certificates),None)
    if not identity:raise RuntimeError('Matching development signing identity missing')
    ent=out/'entitlements.plist';ent.write_bytes(plistlib.dumps({k:v for k,v in profile['Entitlements'].items() if k in [
     'application-identifier','com.apple.developer.team-identifier','get-task-allow','keychain-access-groups']}))
    copy_resource(a.profile,app/'embedded.mobileprovision')
    build=datetime.now().strftime('%Y%m%d%H%M%S')
    (app/'Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier':'local.RuntimeDeviceProbe','CFBundleExecutable':'RuntimeDeviceProbe',
     'CFBundleName':'Metal String Qualification','CFBundleDisplayName':'Metal String Qualification','CFBundlePackageType':'APPL',
     'CFBundleVersion':build,'CFBundleShortVersionString':'1.0','MinimumOSVersion':'18.0','LSRequiresIPhoneOS':True,'UIDeviceFamily':[1],
     'UIFileSharingEnabled':True,'UISupportedInterfaceOrientations':['UIInterfaceOrientationPortrait','UIInterfaceOrientationLandscapeLeft','UIInterfaceOrientationLandscapeRight']}))
    sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip();ios_objects={}
    for n in NATIVE+['Tests/WebKitMetalStringOracle.m']:
        obj=out/(Path(n).stem+'.o')
        run(['xcrun','clang','-O2','-Wall','-Wextra','-Werror','-isysroot',sdk,'-target','arm64-apple-ios18.0',
         '-I',ROOT/'RuntimeDeviceProbe','-DPC_JF_METAL_GAME_TEXTURES=1','-DPC_JF_METAL_GAME_RENDER=1','-c',ROOT/n,'-o',obj])
        ios_objects[Path(n).stem]=str(obj)
    sealed=json.loads((base/'frozen-source-hashes.json').read_text())
    for stem,source in [('wine-clock',None),('JitFreeShaderBridge','RuntimeDeviceProbe/JitFreeShaderBridge.c'),
     ('WebKitShaderSnapshots','PCGameRuntime/WebKitGuestEngine/WebKitShaderSnapshots.c'),('ShaderHost','PCGameRuntime/WebKitGuestEngine/ShaderHost.m'),
     ('ShaderNativeProvider','PCGameRuntime/WebKitGuestEngine/ShaderNativeProvider.c')]:
        if source and sha(ROOT/source)!=sealed[source]:raise RuntimeError('Unrelated baseline native source changed: '+source)
        copy_resource(base/(stem+'.o'),out/(stem+'.o'));ios_objects[stem]=str(out/(stem+'.o'))
    frameworks=app/'Frameworks';frameworks.mkdir();library=base/'RuntimeDeviceProbe.app/Frameworks/libWineNativeCheck.dylib'
    copy_resource(library,frameworks/library.name)
    header=out/'imports.h';header.write_text('#include "'+str(ROOT/'Tests/WebKitX64ClockImports.h')+'"\n#include "'+str(ROOT/'Tests/WebKitMetalStringOracle.h')+'"\n')
    run(['xcrun','swiftc','-O','-parse-as-library','-sdk',sdk,'-target','arm64-apple-ios18.0','-module-cache-path',a.module_cache,
     '-import-objc-header',header,ROOT/'Tests/WebKitMetalStringDeviceApp.swift',ROOT/'Tests/WebKitX64HostService.swift',
     ROOT/'PCGameRuntime/WebKitGuestEngine/NTFileHost.swift',*ios_objects.values(),frameworks/library.name,
     '-Xlinker','-rpath','-Xlinker','@executable_path/Frameworks','-framework','UIKit','-framework','SwiftUI','-framework','WebKit','-framework','Metal',
     '-Xclang-linker','-isysroot','-Xclang-linker',sdk,'-Xlinker','-syslibroot','-Xlinker',sdk,'-o',app/'RuntimeDeviceProbe'])
    run(['codesign','--force','--sign',identity,'--entitlements',ent,app]);run(['codesign','--verify','--deep','--strict',app])
    for n,h in sources.items():
        if sha(ROOT/n)!=h:raise RuntimeError('Source changed during qualification: '+n)
    manifest={'status':'SIGNED_METAL_STRING_QUALIFICATION_READY','probeBuild':build,'sources':sources,
     'nativeDelta':DELTA,'nativeObjects':{n:{'path':v,'sha256':sha(v)} for n,v in ios_objects.items()},
     'app':str(app),'executableSHA256':sha(app/'RuntimeDeviceProbe'),'resources':{str(f.relative_to(folder)):sha(f) for f in folder.iterdir()},
     'hostValidationSHA256':sha(out/'host-validation.json'),'baseline':str(base),'gtaVTested':False,'fpsQualified':False}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps({'built':str(app),'probeBuild':build}))
if __name__=='__main__':main()
