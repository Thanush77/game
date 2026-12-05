#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify the actual prepared-title intake with local TDLib protocol fixtures.

No live account, Telegram publication, phone action, or performance claim.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1048576), b''): h.update(chunk)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    names = subprocess.check_output(['ps', '-Ao', 'comm'], text=True).splitlines()
    if any(Path(n.strip()).name in {'swiftc','swift-frontend','xcodebuild','clang','make','cmake','ld'} for n in names):
        raise ValueError('Build lane occupied')
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=False)
    sources = [ROOT/'CloudGaming/gameStream'/n for n in ['HallowSavedCatalog.swift','HallowNativeUpload.swift',
               'HallowNativeSaves.swift','HallowGamePreparation.swift','HallowPreparedTitle.swift']]
    probe = ROOT/'CloudGaming/gameStream/prepared_title_probe.swift'
    protocol = ROOT/'Reports/local/webkit-memory-20261014/game 2/jsnow/ios/JsnowPlayer/HaloCloudLibrary.swift'
    declaration = protocol.read_text().split('protocol HaloCloudTelegramRequesting {',1)[1].split('\n}',1)[0]
    types = out/'ExistingTypes.swift'
    types.write_text('import Foundation\nprotocol HaloCloudTelegramRequesting {'+declaration+'\n}\n')
    tracked = [*sources,probe,protocol,Path(__file__).resolve()]
    receipt = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(), commands=[],
                   sourceSHA256={str(p.relative_to(ROOT)):sha(p) for p in tracked},
                   liveTelegram=False, phoneUsed=False, phase0Complete=False, aaaGameplayQualified=False)
    lane = ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as stream: stream.write('\nJSNOW prepared-title intake sole Swift lane '+out.name+'\n')

    def run(command, name, timeout=300):
        command = list(map(str,command)); receipt['commands'].append(command)
        with (out/(name+'.stdout')).open('w') as so,(out/(name+'.stderr')).open('w') as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,timeout=timeout,check=True)

    try:
        flags = ['-swift-version','5','-j','1','-num-threads','1','-parse-as-library','-warnings-as-errors']
        run(['xcrun','swiftc','-Onone','-sanitize=address',*flags,*sources,types,probe,'-o',out/'prepared-title-probe'],'mac-build')
        run([out/'prepared-title-probe',args.package.resolve(),out],'mac-checks',180)
        controls = json.loads((out/'controls.json').read_bytes())
        if controls['testCount'] < 25: raise ValueError('Incomplete intake rejection checks')
        sdk = subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
        run(['xcrun','swiftc','-O',*flags,'-target','arm64-apple-ios18.0','-sdk',sdk,
             '-module-name','HallowPreparedTitle','-emit-library','-static',*sources,types,
             '-o',out/'libHallowPreparedTitle.a'],'ios-build')
        run([sys.executable,ROOT/'Scripts/run_jsnow_phase0_mac.py','--core-build',ROOT/'ThirdParty/build/jsnow-phase0-native-mac-v1',
             '--content',Path(controls['pak']).parent,'--output',out/'actual-native-game'],'actual-native-game',150)
        game = json.loads((out/'actual-native-game/gameplay-baseline.json').read_bytes())
        if not game.get('saveRestored') or game.get('failure'): raise ValueError('Hydrated content did not reach real native gameplay')
        if any(sha(ROOT/n) != h for n,h in receipt['sourceSHA256'].items()): raise ValueError('Source changed during checks')
        receipt.update(status='LOCAL_VERIFIED_TITLE_DELIVERY_TO_ACTUAL_NATIVE_GAME_AND_IOS_MODULE_NOT_LIVE_TELEGRAM',
                       controls=controls, actualNativeGameReceiptSHA256=sha(out/'actual-native-game/receipt.json'),
                       gameExecutedOn='Mac CPU using verified intake working files',
                       iosArchiveSHA256=sha(out/'libHallowPreparedTitle.a'))
    except BaseException as error:
        receipt['failure'] = type(error).__name__+': '+str(error); raise
    finally:
        receipt['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with lane.open('a') as stream: stream.write('JSNOW prepared-title intake DONE '+receipt['status']+'; lane released\n')
    print(json.dumps(dict(status=receipt['status'],checks=controls['testCount'],receipt=str(out/'receipt.json'))))


if __name__ == '__main__': main()
