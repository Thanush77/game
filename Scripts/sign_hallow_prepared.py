#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Sign the compiled unified native-title candidate, preserving HALLOW identity.

The old signed main app is an identity/account-entitlement reference only.
Official provisioning may renew that existing identity. No app is installed,
no account database or key is exported, and native sections remain unchanged.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import re
import subprocess
import sys
from renew_hallow_development_profile import sections, resources

ROOT = Path(__file__).resolve().parents[1]
DEVICE = '00008150-0011394A0E61401C'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1048576), b''): h.update(chunk)
    return h.hexdigest()


def capture(command):
    return subprocess.check_output(list(map(str,command)),stderr=subprocess.PIPE,timeout=40)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build',type=Path,required=True)
    parser.add_argument('--reference-config',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    if any(Path(p.strip()).name in {'swiftc','swift-frontend','xcodebuild','clang','make','cmake','ld'}
           for p in capture(['ps','-Ao','comm']).decode().splitlines()): raise ValueError('Build lane occupied')
    build = json.loads((args.build/'receipt.json').read_bytes())
    if build['status'] != 'PASS_UNSIGNED_UNIFIED_HALLOW_BUILD_ONLY' or not build.get('preparedNativeRuntimeLinked'):
        raise ValueError('Compiled unified native-title candidate required')
    original = args.build.resolve()/'derived/Build/Products/Release-iphoneos/PCGameRuntime.app'
    info = plistlib.loads((original/'Info.plist').read_bytes()); executable = info['CFBundleExecutable']
    if info['CFBundleIdentifier'] != 'local.PCGameRuntime' or sha(original/executable) != build['executableSHA256']:
        raise ValueError('Compiled candidate identity changed')
    for name,digest in {**build['sourceSHA256'],**build['dependencySHA256']}.items():
        if sha(ROOT/name) != digest: raise ValueError('Candidate source/dependency changed: '+name)
    reference = json.loads(args.reference_config.read_bytes()); prior = Path(reference['app'])
    oldinfo = plistlib.loads((prior/'Info.plist').read_bytes())
    if sha(prior/oldinfo['CFBundleExecutable']) != reference['signedExecutableSHA256']:
        raise ValueError('Preserved identity reference changed')
    capture(['codesign','--verify','--deep','--strict',prior])
    rights = plistlib.loads(capture(['codesign','-d','--entitlements',':-',prior]))
    team = rights['com.apple.developer.team-identifier']
    account_group = oldinfo.get('TelegramDatabaseAccessGroup')
    if (rights['application-identifier'] != team+'.local.PCGameRuntime' or
        account_group not in rights.get('keychain-access-groups',[])):
        raise ValueError('Existing Telegram account access must be preserved')
    group_restored = info.get('TelegramDatabaseAccessGroup') != account_group
    if group_restored:
        template = plistlib.loads((ROOT/'PCGameRuntime/Resources/Info.plist').read_bytes()).get('TelegramDatabaseAccessGroup','')
        # Unsigned Xcode builds have no AppIdentifierPrefix; restore only that
        # exact documented substitution, using the verified old signed app.
        if (not template.startswith('$(AppIdentifierPrefix)') or
            info.get('TelegramDatabaseAccessGroup') != template.removeprefix('$(AppIdentifierPrefix)') or
            account_group != team+'.'+template.removeprefix('$(AppIdentifierPrefix)')):
            raise ValueError('Unexpected account group change')
    out = args.output.resolve(); out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False);out.chmod(0o700)
    report = dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
                  buildReceiptSHA256=sha(args.build/'receipt.json'),referenceConfigurationSHA256=sha(args.reference_config),
                  sourceSHA256={str(Path(__file__).resolve().relative_to(ROOT)):sha(Path(__file__).resolve()),
                    'Scripts/renew_hallow_development_profile.py':sha(ROOT/'Scripts/renew_hallow_development_profile.py')},
                  bundleIdentifier=info['CFBundleIdentifier'],buildID=info['CFBundleVersion'],installed=False,
                  phoneUsed=False,liveTelegram=False,phase0Complete=False,aaaGameplayQualified=False,
                  accountPrefixRestoredFromSignedReference=group_restored)
    try:
        candidates = []
        for p in (Path.home()/'Library/Developer/Xcode/UserData/Provisioning Profiles').glob('*.mobileprovision'):
            profile = plistlib.loads(capture(['security','cms','-D','-i',p]))
            if (profile['ExpirationDate'].replace(tzinfo=timezone.utc)>datetime.now(timezone.utc) and
                DEVICE in profile.get('ProvisionedDevices',[]) and
                all(profile['Entitlements'].get(k)==v for k,v in rights.items())): candidates.append((p,profile))
        if candidates:
            profilepath,profile = max(candidates,key=lambda x:x[1]['ExpirationDate'])
        else:
            # Existing reviewed official renewal target, preserving every old
            # account entitlement. Its reference clone is never installed.
            command = [sys.executable,ROOT/'Scripts/renew_hallow_development_profile.py','--configuration',
                       args.reference_config.resolve(),'--output',out/'profile-renewal']
            with (out/'profile-renewal.stdout').open('w') as so,(out/'profile-renewal.stderr').open('w') as se:
                subprocess.run(list(map(str,command)),cwd=ROOT,stdout=so,stderr=se,timeout=360,check=True)
            renewal = json.loads((out/'profile-renewal/receipt.json').read_bytes())
            profilepath = Path(renewal['app'])/'embedded.mobileprovision'
            profile = plistlib.loads(capture(['security','cms','-D','-i',profilepath]))
            report['profileRenewalReceiptSHA256'] = sha(out/'profile-renewal/receipt.json')
        if (profile['ExpirationDate'].replace(tzinfo=timezone.utc)<=datetime.now(timezone.utc) or
            DEVICE not in profile.get('ProvisionedDevices',[]) or
            any(profile['Entitlements'].get(k)!=v for k,v in rights.items())): raise ValueError('Matching official profile required')
        certs = {hashlib.sha1(c).hexdigest().upper() for c in profile['DeveloperCertificates']}
        identities = capture(['security','find-identity','-v','-p','codesigning']).decode()
        identity = next((x for x in re.findall(r'\b[A-F0-9]{40}\b',identities) if x in certs),None)
        if identity is None: raise ValueError('Existing development identity unavailable')
        before = resources(original,executable); code = sections(original/executable)
        app = out/'HALLOW.app'
        subprocess.run(['cp','-cR',str(original),str(app)],check=True)
        signed_info = dict(info,TelegramDatabaseAccessGroup=account_group)
        (app/'Info.plist').write_bytes(plistlib.dumps(signed_info))
        (app/'embedded.mobileprovision').write_bytes(profilepath.read_bytes())
        (out/'rights.plist').write_bytes(plistlib.dumps(rights))
        capture(['codesign','--force','--sign',identity,'--entitlements',out/'rights.plist','--generate-entitlement-der','--timestamp=none',app])
        capture(['codesign','--verify','--deep','--strict',app])
        actual = plistlib.loads(capture(['codesign','-d','--entitlements',':-',app]))
        if actual != rights or sections(app/executable) != code or resources(app,executable) != before:
            raise ValueError('Signing changed account rights, native code or resources')
        if plistlib.loads((app/'Info.plist').read_bytes()) != signed_info: raise ValueError('Signing changed app configuration')
        report.update(status='SIGNED_UNIFIED_NATIVE_TITLE_HALLOW_READY_NOT_INSTALLED',app=str(app),
                      signedExecutableSHA256=sha(app/executable),profileExpirationUTC=profile['ExpirationDate'].isoformat(),
                      preservedNativeSections=len(code),originalAccountRightsPreserved=True,
                      appBytes=sum(p.stat().st_size for p in app.rglob('*') if p.is_file()),gamePAKsBundled=False)
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error); raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],receipt=str(out/'receipt.json'))))


if __name__ == '__main__': main()
