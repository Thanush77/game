#!/usr/bin/env python3
"""Build the isolated TDLib/native-streaming HaloPlay app unsigned; no device action."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import plistlib
import shlex
import subprocess
import build_hallow_gamestream as core
ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/'Reports/local/webkit-memory-20261014/game 2/jsnow/ios'
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--derived-data',type=Path)
    p.add_argument('--target-only',action='store_true',help='Build the explicit arm64 target without scheme destination discovery.');a=p.parse_args()
    for row in core.output(['ps','-Ao','pid=,comm=']).splitlines():
        fields=row.strip().split(maxsplit=1)
        if len(fields)!=2:continue
        pid,name=fields;program=Path(name).name
        if program=='xcodebuild':
            arguments=shlex.split(core.output(['ps','-p',pid,'-o','args=']))
            if '-downloadPlatform' in arguments or '-downloadAllPlatforms' in arguments:continue
        if program in {'xcodebuild','swift-frontend','swiftc','clang','cmake','make','ld'}:raise SystemExit('Build lane occupied')
    folder=a.output.resolve();folder.mkdir(parents=True,exist_ok=False)
    derived=(a.derived_data or folder/'derived').resolve()
    receipt={'status':'INCOMPLETE','date':datetime.now(timezone.utc).isoformat(),'jobs':2,'installed':False,'signed':False,'phoneUsed':False,'liveService':False,'gameplayQualified':False,'commands':[]}
    receipt['derivedDataPath']=str(derived)
    with (ROOT/'Reports/local/wine-pipeline.log').open('a') as log:log.write('\nHALLOW STREAM APP '+receipt['date']+' sole xcodebuild jobs2 unsigned local.HaloPlay '+folder.name+'\n')
    def run(command,name,timeout=300):
        receipt['commands'].append(list(map(str,command)))
        with (folder/name).open('w') as log:subprocess.run(list(map(str,command)),stdout=log,stderr=subprocess.STDOUT,cwd=ROOT,check=True,timeout=timeout)
    try:
        run(['python3',APP/'create_project.py','--tdlib','--gamestream'],'project.log')
        base=ROOT/'Reports/local/hallow-worker-20261024'
        upstream=ROOT/'ThirdParty/downloads/moonlight-common-c-421bd74'
        locked=json.loads((ROOT/'CloudGaming/gameStream/source-lock.json').read_text())
        source_receipt=json.loads((base/'gamestream-repro-ios-v1/receipt.json').read_text())
        if source_receipt.get('buildSucceeded') is not True or core.fingerprint(upstream,locked)!=source_receipt['sourceSHA256']:
            raise RuntimeError('Pinned transport source/dependency mismatch')
        dependencies={}
        for name in ['build/libmoonlight-common-c.a','build/enet/libenet.a']:
            path=base/'gamestream-repro-ios-v1'/name
            digest=core.sha(path)
            if digest!=source_receipt['artifactsSHA256'][name]:raise RuntimeError('Modified transport archive')
            dependencies[str(path.relative_to(ROOT))]=digest
        opus=base/'opus-ios-v1/build/libopus.a'
        if core.sha(opus)!=json.loads((base/'opus-ios-v1/receipt.json').read_text())['archiveSHA256']:
            raise RuntimeError('Modified Opus archive')
        dependencies[str(opus.relative_to(ROOT))]=core.sha(opus)
        for path in [ROOT/'ThirdParty/build/tdlib-ios/libPCGRTelegramNamespaced.a',ROOT/'ThirdParty/build/openssl-ios-install/lib/libcrypto.a',
                     upstream/'src/Limelight.h',ROOT/'ThirdParty/downloads/opus-1.6.1/include/opus_multistream.h']:
            dependencies[str(path.relative_to(ROOT))]=core.sha(path)
        receipt['dependencySHA256']=dependencies
        files=[*sorted((APP/'JsnowPlayer').glob('*.swift')),APP/'create_project.py',APP/'Info.plist',APP/'HaloTDLibBridge.h',APP/'HaloPlay.xcodeproj/project.pbxproj',Path(__file__).resolve(),
            *[ROOT/'CloudGaming/gameStream'/n for n in ['HallowCloudAPI.swift','HallowCloudPlaySession.swift','HallowCloudUpload.swift','HallowSavedCatalog.swift','HallowNativeUpload.swift','HallowNativeSaves.swift','HallowGamePreparation.swift','HallowGameStreamPlayer.swift','HallowStreamFrameOrder.swift','HallowStreamCPUUsage.swift','HallowStreamDisplayFormat.swift','HallowGameStreamControl.swift','HallowGameStreamHTTP.swift','HallowGameStreamSession.c','HallowGameStreamSession.h','HallowH264Adapter.c','HallowH264Adapter.h','HallowOpusAdapter.c','HallowOpusAdapter.h','HallowPairCrypto.c','HallowPairCrypto.h','HallowGameStreamBridge.h']]]
        receipt['sourceSHA256']={str(f.relative_to(ROOT)):core.sha(f) for f in files}
        selector=['-target','HaloPlay','-arch','arm64'] if a.target_only else ['-scheme','HaloPlay','-destination','generic/platform=iOS']
        location=['SYMROOT='+str(derived/'Build/Products'),'OBJROOT='+str(derived/'Build/Intermediates.noindex'),
                  'CONFIGURATION_BUILD_DIR='+str(derived/'Build/Products/Release-iphoneos')] if a.target_only else ['-derivedDataPath',derived]
        run(['xcodebuild','-project',APP/'HaloPlay.xcodeproj',*selector,'-configuration','Release','-sdk','iphoneos',*location,
             '-jobs','2','CODE_SIGNING_ALLOWED=NO','CODE_SIGNING_REQUIRED=NO','COMPILER_INDEX_STORE_ENABLE=NO','build'],'build.log',timeout=600)
        app=derived/'Build/Products/Release-iphoneos/HaloPlay.app'
        receipt['app']=str(app)
        info=plistlib.loads((app/'Info.plist').read_bytes())
        if info.get('CFBundleIdentifier')!='local.HaloPlay' or not info.get('CADisableMinimumFrameDurationOnPhone'): raise RuntimeError('Wrong target identity or refresh configuration')
        receipt['bundleIdentifier']=info['CFBundleIdentifier'];receipt['executableSHA256']=core.sha(app/info['CFBundleExecutable'])
        receipt['apiIDConfigured']=str(info.get('HaloAPIID','')).isdigit()
        receipt['apiHashConfigured']=len(str(info.get('HaloAPIHash','')))==32
        receipt['licensesBundled']=(app/'GameStreamLicenses/Moonlight.txt').is_file() and (app/'TelegramLicenses/TDLib.txt').is_file()
        if not receipt['licensesBundled']: raise RuntimeError('Missing dependency notices')
        receipt['linkedPlatform']=core.output(['xcrun','vtool','-show-build',str(app/info['CFBundleExecutable'])])
        if 'platform IOS\n' not in receipt['linkedPlatform']:raise RuntimeError('Wrong linked platform')
        if any(core.sha(ROOT/n)!=h for n,h in {**receipt['sourceSHA256'],**dependencies}.items()):raise RuntimeError('Sources/dependencies changed during app build')
        receipt['status']='PASS'
    finally:
        (folder/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with (ROOT/'Reports/local/wine-pipeline.log').open('a') as log:log.write('HALLOW STREAM APP DONE '+receipt['status']+' '+folder.name+' lane released\n')
    print(json.dumps({'status':receipt['status'],'receipt':str(folder/'receipt.json')}))
if __name__=='__main__':main()
