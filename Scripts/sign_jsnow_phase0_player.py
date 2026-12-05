#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Resume the native game's signing stage without rebuilding engine/UI/assets."""
import argparse
from datetime import datetime,timezone
import fnmatch
import hashlib
import json
from pathlib import Path
import plistlib
import re
import subprocess

from build_jsnow_phase0_player_ios import ROOT,BUNDLE,ASSETS,sha,capture,profiles,renew


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if any(Path(x.strip()).name in {'make','cmake','clang','clang++','swiftc','swift-frontend','xcodebuild','ld'}
           for x in capture(['ps','-Ao','comm']).decode().splitlines()):raise ValueError('Build lane occupied')
    compiled=json.loads((args.build/'receipt.json').read_text())
    if compiled['status']!='UNSIGNED_NATIVE_3D_TITLE_PLAYER_BUILT_SIGNING_REQUIRED':raise ValueError('Verified compiled player required')
    for name,digest in compiled['sourceSHA256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Compiled source changed: '+name)
    original=Path(compiled['app'])
    if sha(original/'NativePlayer')!=compiled['unsignedExecutableSHA256']:raise ValueError('Compiled executable changed')
    if sha(original/'display.metallib')!=compiled['displayLibrarySHA256']:raise ValueError('Prepared display shader changed')
    for name,digest in ASSETS.items():
        if sha(original/'Title/id1'/name)!=digest:raise ValueError('Compiled title content changed')
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    receipt=dict(compiled,status='INCOMPLETE',commands=[],compiledReceiptSHA256=sha(args.build/'receipt.json'),
                 signingStartedUTC=datetime.now(timezone.utc).isoformat())
    receipt['sourceSHA256']=dict(compiled['sourceSHA256'])
    receipt['sourceSHA256'][str(Path(__file__).resolve().relative_to(ROOT))]=sha(Path(__file__).resolve())
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nPHASE0 signing-only sole lane '+out.name+'\n')
    def run(command,label,timeout=180):
        command=list(map(str,command));receipt['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as so,(out/(label+'.stderr')).open('w') as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=timeout)
    try:
        choices=profiles()
        if not choices:
            # Xcode may remove expired profiles from its account cache during
            # sign-in. Retain the exact prior test identity from our verified
            # signed shader app, rather than changing bundle/team or asking
            # for another account. This old profile only identifies the team;
            # it must still be renewed before signing/installing anything.
            preserved=ROOT/'Reports/local/jsnow-bakery-20261109/shader-ios-v3/BakedShaderProof.app/embedded.mobileprovision'
            if not preserved.is_file():raise ValueError('Preserved HALLOW Test identity required')
            info=plistlib.loads(capture(['security','cms','-D','-i',preserved]))
            if (not info['Entitlements'].get('application-identifier','').endswith('.'+BUNDLE) or
                    '00008150-0011394A0E61401C' not in info.get('ProvisionedDevices',[])):
                raise ValueError('Preserved test profile identity differs')
            choices=[(info['ExpirationDate'].replace(tzinfo=timezone.utc),preserved,info)]
        expiry,profile,info=max(choices,key=lambda p:p[0])
        if expiry<=datetime.now(timezone.utc):profile,info=renew(out,info['Entitlements']['com.apple.developer.team-identifier'],run)
        rights=dict(info['Entitlements']);prefix=rights['application-identifier'].split('.')[0]
        if 'keychain-access-groups' in rights:
            group=prefix+'.'+BUNDLE
            if not any(fnmatch.fnmatchcase(group,g) for g in rights['keychain-access-groups']):raise ValueError('Test signing identity changed')
            rights['keychain-access-groups']=[group]
        certs={hashlib.sha1(c).hexdigest().upper() for c in info['DeveloperCertificates']}
        identities=capture(['security','find-identity','-v','-p','codesigning']).decode()
        identity=next((s for s in re.findall(r'\b[A-F0-9]{40}\b',identities) if s in certs),None)
        if not identity:raise ValueError('Existing development key unavailable')
        app=out/'NativePlayer.app';run(['cp','-cR',original,app],'clone-compiled')
        (app/'embedded.mobileprovision').write_bytes(profile.read_bytes());(out/'rights.plist').write_bytes(plistlib.dumps(rights))
        run(['codesign','--force','--sign',identity,'--entitlements',out/'rights.plist','--generate-entitlement-der','--timestamp=none',app],'sign')
        run(['codesign','--verify','--deep','--strict',app],'verify')
        receipt.update(status='SIGNED_NATIVE_3D_TITLE_PLAYER_READY_NOT_INSTALLED',app=str(app),
                       executableSHA256=sha(app/'NativePlayer'),profileExpiresUTC=info['ExpirationDate'].isoformat(),
                       appBytes=sum(p.stat().st_size for p in app.rglob('*') if p.is_file()))
    except BaseException as error:
        receipt['failure']=type(error).__name__+': '+str(error);raise
    finally:
        receipt['finishedUTC']=datetime.now(timezone.utc).isoformat();(out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with lane.open('a') as f:f.write('PHASE0 signing-only DONE '+receipt['status']+'; lane released\n')
    print(json.dumps({'status':receipt['status'],'app':str(app)}))


if __name__=='__main__':main()
