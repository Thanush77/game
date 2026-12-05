#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the actual native title player in the existing HALLOW Test identity."""
import argparse
from datetime import datetime, timezone
import fnmatch
import hashlib
import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = 'local.HaloCubeNode'
DEVICE = '00008150-0011394A0E61401C'
REVISION = '67db338ff4d27fdbcead61d4e54938d758ae62cb'
ASSETS = {'pak0.pak':'08018cb7fc66908881dbae75fbf691125d3f3524fcfddc5c579e8e8877d46382',
          'pak1.pak':'0123a39fe034a93cc69ff033f1f707a49d1f64c91833368d38d9a0c70892fe54'}


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1048576),b''): h.update(chunk)
    return h.hexdigest()


def capture(command):
    return subprocess.check_output(list(map(str,command)),stderr=subprocess.PIPE,timeout=30)


def profiles():
    choices = []
    for path in (Path.home()/'Library/Developer/Xcode/UserData/Provisioning Profiles').glob('*.mobileprovision'):
        value = plistlib.loads(capture(['security','cms','-D','-i',path]))
        if (value['Entitlements'].get('application-identifier','').endswith('.'+BUNDLE) and
                DEVICE in value.get('ProvisionedDevices',[])):
            choices.append((value['ExpirationDate'].replace(tzinfo=timezone.utc),path,value))
    return choices


def renew(out, team, run):
    # Use the existing reviewed official provisioning target template. Only
    # the isolated test bundle's identifier is substituted; no main app/account
    # entitlements, keychain groups or preserved binaries are changed.
    template = ROOT/'Scripts/renew_hallow_development_profile.py'
    text = template.read_text()
    marker = "(project / 'project.pbxproj').write_text('''"
    start = text.index(marker)+len(marker); end = text.index("''')",start)
    project = text[start:end]
    if project.count('PRODUCT_BUNDLE_IDENTIFIER = local.PCGameRuntime;') != 1:
        raise ValueError('Reviewed provisioning template changed')
    project = project.replace('PRODUCT_BUNDLE_IDENTIFIER = local.PCGameRuntime;','PRODUCT_BUNDLE_IDENTIFIER = '+BUNDLE+';')
    folder = out/'provisioning'; folder.mkdir(); target = folder/'Profile.xcodeproj'; target.mkdir()
    (target/'project.pbxproj').write_text(project)
    (folder/'main.c').write_text('int main(void) { return 0; }\n')
    (folder/'Rights.plist').write_bytes(plistlib.dumps({}))
    (folder/'Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier':BUNDLE,'CFBundleExecutable':'Profile',
        'CFBundlePackageType':'APPL','CFBundleVersion':'1','CFBundleShortVersionString':'1.0',
        'MinimumOSVersion':'18.0','LSRequiresIPhoneOS':True,'UIDeviceFamily':[1]}))
    run(['xcodebuild','-project',target,'-target','Profile','-configuration','Release','-sdk','iphoneos','-arch','arm64',
         '-jobs','1','-allowProvisioningUpdates','-allowProvisioningDeviceRegistration','DEVELOPMENT_TEAM='+team,
         'CODE_SIGN_IDENTITY=Apple Development','SYMROOT='+str(folder/'products'),'OBJROOT='+str(folder/'objects'),
         'COMPILER_INDEX_STORE_ENABLE=NO','build'],'profile',timeout=300)
    path = folder/'products/Release-iphoneos/Profile.app/embedded.mobileprovision'
    info = plistlib.loads(capture(['security','cms','-D','-i',path]))
    if (info['ExpirationDate'].replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc) or
        DEVICE not in info.get('ProvisionedDevices',[]) or
        info['Entitlements'].get('application-identifier') != team+'.'+BUNDLE):
        raise ValueError('Fresh matching device development profile required')
    return path, info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core-build',type=Path,required=True)
    parser.add_argument('--content',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--compile-only',action='store_true',help='Stop at the compiled game bundle; sign it separately after account renewal')
    args = parser.parse_args()
    if any(Path(x.strip()).name in {'make','cmake','clang','clang++','swiftc','swift-frontend','xcodebuild','ld'}
           for x in capture(['ps','-Ao','comm']).decode().splitlines()): raise ValueError('Build lane occupied')
    core = args.core_build.resolve(); build = json.loads((core/'receipt.json').read_text())
    if build['status'] != 'NATIVE_GAME_HOST_COMPILED_AND_LINKED_FOR_ARM64_IOS_NOT_DEPLOYED':
        raise ValueError('Verified native iOS game/host archive required')
    for name, digest in build['sourceSHA256'].items():
        if sha(ROOT/name) != digest: raise ValueError('Native host source changed')
    archive = Path(build['archive'])
    if sha(archive) != build['archiveSHA256']: raise ValueError('Native host archive changed')
    for name, digest in ASSETS.items():
        if sha(args.content/name) != digest: raise ValueError('Original game content changed')
    out = args.output.resolve(); out.mkdir(parents=True,exist_ok=False)
    app = out/'NativePlayer.app'; app.mkdir()
    sources = [*sorted((ROOT/'jsnow/Phase0').glob('*.h')),*sorted((ROOT/'jsnow/Phase0').glob('*.c')),
               *sorted((ROOT/'jsnow/Phase0').glob('*.swift')),ROOT/'jsnow/Phase0/Display.metal',
               Path(__file__).resolve(),ROOT/'Scripts/renew_hallow_development_profile.py',ROOT/'ThirdParty/NOTICES.md']
    receipt = {'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
               'sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in sources},'commands':[],
               'coreReceiptSHA256':sha(core/'receipt.json'),'nativeArchiveSHA256':sha(archive),
               'bundleIdentifier':BUNDLE,'buildID':datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S'),
               'originalAssetSHA256':ASSETS,'phoneUsed':False,'installed':False,
               'phase0Complete':False,'liveTelegram':False,'fps120Qualified':False}
    lane = ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as stream: stream.write('\nPHASE0 native player sole build/sign lane '+out.name+'\n')

    def run(command,label,timeout=180):
        command = list(map(str,command)); receipt['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as stdout,(out/(label+'.stderr')).open('w') as stderr:
            subprocess.run(command,cwd=ROOT,stdout=stdout,stderr=stderr,check=True,timeout=timeout)

    try:
        sdk = capture(['xcrun','--sdk','iphoneos','--show-sdk-path']).decode().strip()
        source = ROOT/'ThirdParty/downloads/jsnow-phase0-tyrquake'/('tyrquake-'+REVISION)
        for name in ('AudioRing','PlayerBridge'):
            run(['xcrun','clang','-target','arm64-apple-ios18.0','-isysroot',sdk,'-std=c11','-O2',
                 '-Wall','-Wextra','-Werror','-I'+str(source/'libretro-common/include'),
                 '-c',ROOT/('jsnow/Phase0/'+name+'.c'),'-o',out/(name+'.o')],name)
        run(['xcrun','-sdk','iphoneos','metal','-std=metal3.1','--target=air64-apple-ios18.0',
             '-c',ROOT/'jsnow/Phase0/Display.metal','-o',out/'display.air'],'display-shader')
        run(['xcrun','-sdk','iphoneos','metallib',out/'display.air','-o',app/'display.metallib'],'display-library')
        run(['xcrun','--sdk','iphoneos','swiftc','-target','arm64-apple-ios18.0','-sdk',sdk,'-swift-version','5','-j','1','-num-threads','1',
             '-O','-warnings-as-errors','-parse-as-library','-import-objc-header',ROOT/'jsnow/Phase0/PlayerBridge.h',
             ROOT/'jsnow/Phase0/NativePlayer.swift',ROOT/'jsnow/Phase0/NativePlayerApp.swift',
             out/'AudioRing.o',out/'PlayerBridge.o',archive,'-framework','UIKit','-framework','Metal',
             '-framework','AVFoundation','-framework','GameController','-framework','QuartzCore',
             '-framework','CoreFoundation','-o',app/'NativePlayer'],'player')
        receipt['unsignedExecutableSHA256'] = sha(app/'NativePlayer')
        title = app/'Title/id1'; title.mkdir(parents=True)
        for name in ASSETS: run(['cp','-c',args.content/name,title/name],'clone-'+name)
        shutil.copytree(args.content/'docs',title/'docs')
        shutil.copyfile(source/'LICENSE.txt',app/'LICENSE-ENGINE.txt')
        shutil.copyfile(ROOT/'ThirdParty/NOTICES.md',app/'THIRD-PARTY-NOTICES.md')
        (app/'Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier':BUNDLE,'CFBundleExecutable':'NativePlayer',
            'CFBundleDisplayName':'HALLOW Test','CFBundleName':'NativePlayer','CFBundlePackageType':'APPL',
            'CFBundleVersion':receipt['buildID'],'CFBundleShortVersionString':'1.0','MinimumOSVersion':'18.0',
            'UIDeviceFamily':[1],'LSRequiresIPhoneOS':True,'UILaunchScreen':{},
            'UISupportedInterfaceOrientations':['UIInterfaceOrientationLandscapeLeft','UIInterfaceOrientationLandscapeRight'],
            'CADisableMinimumFrameDurationOnPhone':True,'UIRequiresFullScreen':True}))
        if args.compile_only:
            for name,digest in receipt['sourceSHA256'].items():
                if sha(ROOT/name) != digest: raise ValueError('Player source changed during compilation')
            receipt.update(status='UNSIGNED_NATIVE_3D_TITLE_PLAYER_BUILT_SIGNING_REQUIRED',app=str(app),
                           displayLibrarySHA256=sha(app/'display.metallib'),appBytes=sum(p.stat().st_size for p in app.rglob('*') if p.is_file()))
            return
        available = profiles()
        if not available: raise ValueError('Existing HALLOW Test signing identity must be present')
        latest = max(available,key=lambda p:p[0]); expiry,profile,info = latest
        if expiry <= datetime.now(timezone.utc):
            team = info['Entitlements']['com.apple.developer.team-identifier']
            profile, info = renew(out,team,run)
        rights = dict(info['Entitlements']); appid = rights['application-identifier']; prefix = appid.split('.')[0]
        if 'keychain-access-groups' in rights:
            group = prefix+'.'+BUNDLE
            if not any(fnmatch.fnmatchcase(group,g) for g in rights['keychain-access-groups']): raise ValueError('Test signing group mismatch')
            rights['keychain-access-groups'] = [group]
        certs = {hashlib.sha1(c).hexdigest().upper() for c in info['DeveloperCertificates']}
        identities = capture(['security','find-identity','-v','-p','codesigning']).decode()
        identity = next((key for key in re.findall(r'\b[A-F0-9]{40}\b',identities) if key in certs),None)
        if identity is None: raise ValueError('Existing development key unavailable')
        shutil.copyfile(profile,app/'embedded.mobileprovision'); (out/'rights.plist').write_bytes(plistlib.dumps(rights))
        run(['codesign','--force','--sign',identity,'--entitlements',out/'rights.plist','--generate-entitlement-der','--timestamp=none',app],'sign')
        run(['codesign','--verify','--deep','--strict',app],'verify')
        run(['xcrun','nm','-u',app/'NativePlayer'],'imports')
        if any(token in (out/'imports.stdout').read_text() for token in ('_LLVM','_pthread_jit_write_protect_np','_SM50')):
            raise ValueError('Unexpected JIT/translation dependency')
        for name,digest in receipt['sourceSHA256'].items():
            if sha(ROOT/name) != digest: raise ValueError('Player source changed during build')
        for name,digest in ASSETS.items():
            if sha(title/name) != digest or sha(args.content/name) != digest: raise ValueError('Original/bundled game changed')
        receipt.update(status='SIGNED_NATIVE_3D_TITLE_PLAYER_READY_NOT_INSTALLED',app=str(app),
                       executableSHA256=sha(app/'NativePlayer'),profileExpiresUTC=info['ExpirationDate'].isoformat(),
                       displayLibrarySHA256=sha(app/'display.metallib'),appBytes=sum(p.stat().st_size for p in app.rglob('*') if p.is_file()))
    except BaseException as error:
        receipt['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        receipt['finishedUTC'] = datetime.now(timezone.utc).isoformat(); (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with lane.open('a') as stream: stream.write('PHASE0 native player DONE '+receipt['status']+'; lane released\n')
    print(json.dumps({'status':receipt['status'],'app':str(app),'buildID':receipt['buildID']}))


if __name__ == '__main__': main()
