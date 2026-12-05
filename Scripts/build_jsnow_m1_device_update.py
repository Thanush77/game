#!/usr/bin/env python3
"""Build/sign an update of the existing M1 diagnostic using Apple's automatic provisioning."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import shlex
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--unsigned-build',type=Path,default=ROOT/'Reports/local/jsnow-m1-20261102/device-app-v1')
    parser.add_argument('--generic-destination',action='store_true',help='Sign for the existing registered iPhone without requiring it online.')
    parser.add_argument('--target-only',action='store_true',help='Use the installed arm64 target rather than scheme destination discovery.')
    args=parser.parse_args()
    for row in subprocess.check_output(['ps','-Ao','pid=,comm='],text=True).splitlines():
        fields=row.strip().split(maxsplit=1)
        if len(fields)!=2:continue
        pid,name=fields;program=Path(name).name
        if program=='xcodebuild':
            arguments=shlex.split(subprocess.check_output(['ps','-p',pid,'-o','args='],text=True))
            if '-downloadPlatform' in arguments or '-downloadAllPlatforms' in arguments:continue
        if program in {'swiftc','swift-frontend','xcodebuild','clang','make','cmake','ld'}:
            raise SystemExit('Build lane occupied')
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False);out.chmod(0o700)
    base=args.unsigned_build.resolve()
    built=json.loads((base/'receipt.json').read_text())
    if built['status']!='PASS':
        raise SystemExit('Unsigned diagnostic must build first')
    derived=Path(built.get('derivedDataPath',str(base/'derived'))).resolve()
    for name,digest in built['sourceSHA256'].items():
        if sha(ROOT/name)!=digest:
            raise SystemExit('Unsigned source receipt no longer matches')
    old=ROOT/'Reports/local/hallow-native-upload-20261029/diagnostic-sign-v2/HallowUploadCheck.app'
    original_hash=sha(old/'HaloPlay')
    rights=plistlib.loads(subprocess.check_output(['codesign','-d','--entitlements',':-',str(old)],stderr=subprocess.DEVNULL))
    identifier=rights.get('application-identifier','')
    if not identifier.endswith('.local.HaloCubeNode') or not rights.get('keychain-access-groups'):
        raise SystemExit('Unexpected existing diagnostic identity')
    team=rights['com.apple.developer.team-identifier']
    info=plistlib.loads((ROOT/'Reports/local/webkit-memory-20261014/game 2/jsnow/ios/Info.plist').read_bytes())
    build_id=datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
    info.update(CFBundleIdentifier='$(PRODUCT_BUNDLE_IDENTIFIER)',CFBundleVersion=build_id,
                CFBundleDisplayName='HALLOW Test',CFBundleShortVersionString='1.0')
    (out/'Info.plist').write_bytes(plistlib.dumps(info))
    (out/'Entitlements.plist').write_bytes(plistlib.dumps(rights))
    receipt={'status':'INCOMPLETE','build':build_id,'bundleIdentifier':'local.HaloCubeNode',
             'installed':False,'uninstallRequired':False,'protectedHALLOWIdentifier':'local.PCGameRuntime',
             'originalDiagnosticSHA256':original_hash,'unsignedReceiptSHA256':sha(base/'receipt.json'),
             'genericSigning':args.generic_destination,'targetOnly':args.target_only}
    destination='generic/platform=iOS' if args.generic_destination else 'id=00008150-0011394A0E61401C'
    selector=['-target','HaloPlay','-arch','arm64'] if args.target_only else ['-scheme','HaloPlay','-destination',destination]
    location=['SYMROOT='+str(derived/'Build/Products'),'OBJROOT='+str(derived/'Build/Intermediates.noindex'),
              'CONFIGURATION_BUILD_DIR='+str(derived/'Build/Products/Release-iphoneos')] if args.target_only else ['-derivedDataPath',str(derived)]
    command=['xcodebuild','-project',str(ROOT/'Reports/local/webkit-memory-20261014/game 2/jsnow/ios/HaloPlay.xcodeproj'),
             *selector,'-configuration','Release','-sdk','iphoneos',*location,'-jobs','2',
             '-allowProvisioningUpdates','-allowProvisioningDeviceRegistration',
             'PRODUCT_BUNDLE_IDENTIFIER=local.HaloCubeNode','DEVELOPMENT_TEAM='+team,'CODE_SIGN_STYLE=Automatic',
             'CODE_SIGN_IDENTITY=Apple Development','CODE_SIGN_ENTITLEMENTS='+str(out/'Entitlements.plist'),
             'INFOPLIST_FILE='+str(out/'Info.plist'),'CURRENT_PROJECT_VERSION='+build_id,
             'COMPILER_INDEX_STORE_ENABLE=NO','build']
    receipt['command']=command
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as log:
        log.write('\nJSNOW M1 DIAGNOSTIC '+build_id+' sole official Xcode signing jobs2; same diagnostic identity\n')
    try:
        with (out/'build-private.log').open('w') as log:
            subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
        app=derived/'Build/Products/Release-iphoneos/HaloPlay.app'
        subprocess.run(['codesign','--verify','--deep','--strict',str(app)],capture_output=True,check=True)
        actual=plistlib.loads(subprocess.check_output(['codesign','-d','--entitlements',':-',str(app)],stderr=subprocess.DEVNULL))
        if any(actual.get(k)!=rights.get(k) for k in ['application-identifier','com.apple.developer.team-identifier','keychain-access-groups']):
            raise RuntimeError('Diagnostic account identity changed')
        profile=plistlib.loads(subprocess.check_output(['security','cms','-D','-i',str(app/'embedded.mobileprovision')],stderr=subprocess.DEVNULL))
        if profile['ExpirationDate'].replace(tzinfo=timezone.utc)<=datetime.now(timezone.utc):
            raise RuntimeError('Signing profile expired')
        if '00008150-0011394A0E61401C' not in profile.get('ProvisionedDevices',[]):
            raise RuntimeError('Existing iPhone is missing from the development profile')
        if sha(old/'HaloPlay')!=original_hash:
            raise RuntimeError('Preserved diagnostic changed')
        receipt.update(status='READY_SIGNED_M1_DEVICE_UPDATE',app=str(app),accountGroupPreserved=True,
                       profileExpires=profile['ExpirationDate'].isoformat(),executableSHA256=sha(app/'HaloPlay'))
    except Exception as error:
        receipt['errorType']=type(error).__name__
        raise
    finally:
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with lane.open('a') as log:
            log.write('JSNOW M1 DIAGNOSTIC DONE '+receipt['status']+' lane released\n')
    print(json.dumps({'status':receipt['status'],'build':build_id,'receipt':str(out/'receipt.json')}))


if __name__=='__main__':
    main()
