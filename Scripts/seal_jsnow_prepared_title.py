#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bind the prepared-title code, local controls, actual native game and signed app.

This is a local evidence audit, not another gameplay run or Telegram contact.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import subprocess
from renew_hallow_development_profile import sections, resources

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1048576),b''): h.update(chunk)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args(); proof = args.root.resolve(); output = args.output.resolve()
    proof.relative_to(ROOT/'Reports/local'); output.relative_to(proof)
    if output.exists(): raise ValueError('Fresh evidence output required')
    paths = ['intake-v3/receipt.json','save-regression-v2/receipt.json','unified-v2/receipt.json','signed-v2/receipt.json']
    receipts = {p:json.loads((proof/p).read_bytes()) for p in paths}
    expected = ['LOCAL_VERIFIED_TITLE_DELIVERY_TO_ACTUAL_NATIVE_GAME_AND_IOS_MODULE_NOT_LIVE_TELEGRAM',
                'PASS_LOCAL_NATIVE_SAVE_SYNC_AND_IOS_MODULE','PASS_UNSIGNED_UNIFIED_HALLOW_BUILD_ONLY',
                'SIGNED_UNIFIED_NATIVE_TITLE_HALLOW_READY_NOT_INSTALLED']
    for (name,receipt),status in zip(receipts.items(),expected):
        if receipt['status'] != status: raise ValueError('Incomplete required receipt: '+name)
        for path,digest in {**receipt.get('sourceSHA256',{}),**receipt.get('dependencySHA256',{})}.items():
            if sha(ROOT/path) != digest: raise ValueError('Current source/dependency differs: '+path)
    package = proof/'package-v2/LibreQuake'
    staged = json.loads((proof/'package-v2/receipt.json').read_bytes())
    for path,digest in staged['filesSHA256'].items():
        if sha(package/path) != digest: raise ValueError('Original staged content differs')
    controls = json.loads((proof/'intake-v3/controls.json').read_bytes())
    if controls['testCount'] != 28 or controls['liveTelegram'] or controls['phoneUsed']:
        raise ValueError('Wrong intake scope/control result')
    for path,digest in staged['filesSHA256'].items():
        if path != 'jsnow-prepared-title-v1.json' and sha(Path(controls['workingDirectory'])/path) != digest:
            raise ValueError('Runtime working files differ from actual staged content')
    game = json.loads((proof/'intake-v3/actual-native-game/gameplay-baseline.json').read_bytes())
    if not game.get('gameExecuted') or not game.get('saveRestored') or game.get('failure'):
        raise ValueError('Actual native title evidence missing')
    signed = receipts['signed-v2/receipt.json']; app = Path(signed['app'])
    original = proof/'unified-v2/derived/Build/Products/Release-iphoneos/PCGameRuntime.app'
    info = plistlib.loads((app/'Info.plist').read_bytes()); executable = info['CFBundleExecutable']
    if sha(app/executable) != signed['signedExecutableSHA256'] or list(app.rglob('*.pak')):
        raise ValueError('Signed candidate changed or bundles game PAKs')
    if (sections(app/executable) != sections(original/executable) or
        resources(app,executable) != resources(original,executable)):
        raise ValueError('Native code or resources changed at signing')
    subprocess.run(['codesign','--verify','--deep','--strict',str(app)],check=True,capture_output=True,timeout=30)
    source_names = [
        'CloudGaming/gameStream/HallowPreparedTitle.swift','CloudGaming/gameStream/HallowSavedCatalog.swift',
        'CloudGaming/gameStream/HallowNativeSaves.swift','CloudGaming/gameStream/HallowNativeUpload.swift',
        'CloudGaming/gameStream/HallowExistingTelegram.swift','CloudGaming/gameStream/HallowGamePreparation.swift',
        'CloudGaming/gameStream/prepared_title_probe.swift','CloudGaming/gameStream/native_upload_probe.swift',
        'CloudGaming/gameStream/HallowUnifiedNativeBridge.h','CloudGaming/gameStream/HallowUnifiedBridge.h',
        'PCGameRuntime/App/HallowPreparedLibrary.swift','PCGameRuntime/App/HallowUnifiedLibrary.swift',
        'jsnow/Phase0/NativePlayer.swift','jsnow/Phase0/NativePlayerApp.swift','jsnow/Phase0/PlayerBridge.c',
        'jsnow/Phase0/PlayerBridge.h','jsnow/Phase0/TitleHost.c','jsnow/Phase0/TitleHost.h',
        'Scripts/package_jsnow_phase0_title.py','Scripts/test_jsnow_prepared_title.py',
        'Scripts/test_hallow_native_saves.py','Scripts/build_hallow_unified_app.py','Scripts/sign_hallow_prepared.py',
        'Scripts/renew_hallow_development_profile.py',str(Path(__file__).resolve().relative_to(ROOT)),
        'Docs/JSNOW-PREPARED-TELEGRAM.md','Docs/JSNOW-PHASE0-PLAYER.md',
        'Docs/JSNOW-MAC-BAKERY.md','Docs/AGENT-COORDINATION.md',
        'Reports/local/webkit-memory-20261014/game 2/jsnow/ios/JsnowPlayer/HaloCloudLibrary.swift']
    frozen = output.with_suffix('.sources'); frozen.mkdir(exist_ok=False)
    sources = {}
    for name in source_names:
        target = frozen/name; target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(ROOT/name,target)
        digest = sha(ROOT/name)
        if sha(target) != digest: raise ValueError('Source changed during snapshot')
        sources[name] = dict(sha256=digest,frozen=str(target.relative_to(ROOT)))
    artifacts = {}
    include = [proof/p for p in paths]
    include += [proof/'package-v2/receipt.json',proof/'intake-v3/controls.json',proof/'save-regression-v2/controls.json']
    include += [p for p in (proof/'intake-v3/actual-native-game').rglob('*') if p.is_file()]
    include += [p for p in app.rglob('*') if p.is_file()]
    include += [p for p in package.rglob('*') if p.is_file()]
    for path in include: artifacts[str(path.relative_to(ROOT))] = sha(path)
    result = dict(status='SIGNED_PREPARED_TITLE_INTEGRATION_AND_LOCAL_NATIVE_GAME_EVIDENCE_VERIFIED_NOT_DEPLOYED',
                  recordedUTC=datetime.now(timezone.utc).isoformat(),sources=sources,artifactsSHA256=artifacts,
                  checks=dict(intake=28,storage=63,saves=34),actualNativeGameExecutedOn='Mac CPU',
                  signedAppBytes=signed['appBytes'],nativeSectionsPreserved=signed['preservedNativeSections'],
                  liveTelegram=False,newPhoneInstall=False,manualControlsConfirmed=False,
                  phase0Complete=False,aaaGameplayQualified=False,fps120Qualified=False,
                  tenPercentQualified=False,fiveHourHeatQualified=False)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(status=result['status'],sources=len(sources),artifacts=len(artifacts),sha256=sha(output))))


if __name__ == '__main__': main()
