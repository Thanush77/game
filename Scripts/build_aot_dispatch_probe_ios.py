#!/usr/bin/env python3
"""Build/sign a short separate native CPU differential probe, never install it."""
import argparse
import hashlib
import json
import os
import plistlib
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--generated',type=Path,required=True);p.add_argument('--profile',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();generated=a.generated.resolve();generated.relative_to(ROOT/'Reports/local')
    if out.exists():raise ValueError('Preserve prior reports; use a fresh folder')
    selection=json.loads((generated/'selection.json').read_text())
    if selection['generatedSourceSHA256']!=sha(generated/'compiled-blocks.c') or selection['generatorSHA256']!=sha(ROOT/'Scripts/generate_aot_block_replay.py'):
        raise ValueError('Generated input/compiler identity changed')
    profile=plistlib.loads(subprocess.check_output(['security','cms','-D','-i',str(a.profile)],stderr=subprocess.DEVNULL))
    if profile['Entitlements']['application-identifier']!='5D24ZUVL72.local.RuntimeDeviceProbe' or profile['ExpirationDate'].replace(tzinfo=timezone.utc)<=datetime.now(timezone.utc):raise ValueError('Valid separate probe profile required')
    certificates={hashlib.sha1(b).hexdigest().upper() for b in profile['DeveloperCertificates']}
    identities=subprocess.check_output(['security','find-identity','-v','-p','codesigning'],text=True)
    identity=next((s for s in re.findall(r'\b[0-9A-F]{40}\b',identities) if s in certificates),None)
    if not identity:raise ValueError('Matching signing key missing')
    core=ROOT/'ThirdParty/build/blink-interpreter-ios';archive=core/'libblink-nojit.a'
    pinned=json.loads((ROOT/'Reports/local/jit-free-compute-20261005/after-render-pipeline/ios-d3d/manifest.json').read_text())
    if sha(archive)!=pinned['armCoreSha256'] or sha(core/'config.h')!=pinned['armConfigSha256'] or '\n#define DISABLE_JIT\n' not in (core/'config.h').read_text():raise ValueError('Reviewed no-JIT core required')
    sources=[ROOT/'Tests/BlinkUnicornAdapter.c',ROOT/'Tests/BlinkAotDispatchTests.c',ROOT/'Tests/AotDispatchProbePlatform.c',generated/'compiled-blocks.c']
    swift=ROOT/'Tests/AotDispatchProbeApp.swift'
    tracked=sources+[swift,Path(__file__),ROOT/'Tests/BlinkUnicornAdapter.h',ROOT/'Tests/BlinkAotDispatch.inc',ROOT/'Tests/AotBlockReplay.h',generated/'selection.json']
    digests={str(s.relative_to(ROOT)):sha(s) for s in tracked}
    out.mkdir(parents=True);app=out/'RuntimeDeviceProbe.app';app.mkdir()
    header=out/'bridge.h';header.write_text('int pc_blink_aot_dispatch_test_main(int,char **);\nint pc_aot_dispatch_debugger_attached(void);\n')
    sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
    env=dict(os.environ,CLANG_MODULE_CACHE_PATH=str(out/'module-cache'))
    with (out/'build.log').open('w') as log:
        def run(args):subprocess.run(list(map(str,args)),cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
        objects=[]
        for source in sources:
            obj=out/(source.stem+'.o');objects.append(obj)
            run(['xcrun','clang','-target','arm64-apple-ios18.0','-isysroot',sdk,'-std=c11','-Wall','-Wextra','-Werror','-O2',
                '-DPC_BLINK_AOT_BLOCKS=1','-DPC_AOT_DISPATCH_NO_MAIN=1','-I'+str(ROOT/'Tests'),
                '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
                '-iquote',core,'-iquote',ROOT/'ThirdParty/downloads/blink-interpreter','-c',source,'-o',obj])
        run(['xcrun','swiftc','-target','arm64-apple-ios18.0','-sdk',sdk,'-O','-parse-as-library','-import-objc-header',header,swift,*objects,archive,
             '-Xlinker','-syslibroot','-Xlinker',sdk,'-o',app/'RuntimeDeviceProbe'])
        (app/'Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier':'local.RuntimeDeviceProbe','CFBundleExecutable':'RuntimeDeviceProbe',
            'CFBundleName':'Compiled CPU Test','CFBundleDisplayName':'Compiled CPU Test','CFBundlePackageType':'APPL','CFBundleVersion':'1',
            'CFBundleShortVersionString':'0.1','MinimumOSVersion':'18.0','UIDeviceFamily':[1],'LSRequiresIPhoneOS':True,'UILaunchScreen':{},
            'UIFileSharingEnabled':True,'UISupportedInterfaceOrientations':['UIInterfaceOrientationLandscapeLeft','UIInterfaceOrientationLandscapeRight']}))
        shutil.copy2(a.profile,app/'embedded.mobileprovision');ent=out/'Entitlements.plist';ent.write_bytes(plistlib.dumps(profile['Entitlements']))
        run(['codesign','--force','--sign',identity,'--entitlements',ent,app]);run(['codesign','--verify','--strict',app])
    if digests!={str(s.relative_to(ROOT)):sha(s) for s in tracked}:raise ValueError('Source changed during compilation; retain but do not install')
    manifest={'status':'SIGNED_CPU_PROBE_NOT_INSTALLED','scope':'Live CPU comparison with authored memory, not GTA startup',
        'recordedAt':datetime.now(timezone.utc).isoformat(),'sourceSHA256':digests,'executableSHA256':sha(app/'RuntimeDeviceProbe'),
        'armCoreSHA256':sha(archive),'signingProfileUUID':profile['UUID'],'runtimeCodeGeneration':False,'standaloneGta60SecondsQualified':False}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps({'app':str(app),'status':manifest['status']}))
if __name__=='__main__':main()
