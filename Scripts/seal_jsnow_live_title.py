#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Audit real Telegram/native-phone save continuation and freeze its evidence.

Read-only local audit: never contacts Telegram, launches a game or fabricates
device observations. Historical fresh-download evidence stays separately scoped.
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
from run_jsnow_phase0_player_device import analyze

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT/'Experiments/JSNOW Engine — Invention Plan.pdf'
PDF_SHA = '0598dd66f781f1b92eedcb5be2dc94d857c2420173752d5bd69559d53658946e'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1048576),b''):h.update(block)
    return h.hexdigest()


def read(path):return json.loads(Path(path).read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['build','signed','regression','live','restore','output']:
        parser.add_argument('--'+name,type=Path,required=True)
    args = parser.parse_args()
    output = args.output.resolve(); output.relative_to(ROOT/'Reports/local')
    if output.exists() or sha(PDF) != PDF_SHA:raise ValueError('Fresh output and exact invention PDF required')
    build = read(args.build/'receipt.json'); signed = read(args.signed/'receipt.json')
    regression = read(args.regression/'receipt.json')
    if build['status'] != 'PASS_UNSIGNED_UNIFIED_HALLOW_BUILD_ONLY':raise ValueError('Build incomplete')
    if signed['status'] != 'SIGNED_UNIFIED_NATIVE_TITLE_HALLOW_READY_NOT_INSTALLED':raise ValueError('Signing incomplete')
    if signed['buildReceiptSHA256'] != sha(args.build/'receipt.json'):raise ValueError('Different signed build')
    if regression['status'] != 'PASS_LOCAL_NATIVE_SAVE_SYNC_AND_IOS_MODULE':raise ValueError('Regression incomplete')
    sources = {}
    for receipt in [build,regression,signed]:
        for path,digest in receipt.get('sourceSHA256',{}).items():
            if sha(ROOT/path) != digest:raise ValueError('Current source changed: '+path)
            sources[path] = digest
    for path,digest in build['dependencySHA256'].items():
        if sha(ROOT/path) != digest:raise ValueError('Compiled dependency changed: '+path)
    app = Path(signed['app']); info = plistlib.loads((app/'Info.plist').read_bytes())
    original = args.build/'derived/Build/Products/Release-iphoneos/PCGameRuntime.app'
    executable = info['CFBundleExecutable']
    if (info['CFBundleIdentifier'] != 'local.PCGameRuntime' or
        sha(app/executable) != signed['signedExecutableSHA256'] or list(app.rglob('*.pak'))):
        raise ValueError('Signed main app changed or bundles game PAKs')
    if sections(app/executable) != sections(original/executable) or resources(app,executable) != resources(original,executable):
        raise ValueError('Native code/resources changed in signing')
    subprocess.run(['codesign','--verify','--deep','--strict',str(app)],check=True,capture_output=True,timeout=30)
    measurements = {}
    for path,restore in [(args.live,False),(args.restore,True)]:
        receipt = read(path/'receipt.json'); device = read(path/'device-status.json')
        expected = 'ACTUAL_TELEGRAM_NATIVE_GAME_AND_ACKNOWLEDGED_SAVE'+('_FRESH_CLOUD_RESTORE' if restore else '')
        if (receipt['status'] != expected or device['status'] != expected or
            receipt['signedBuildReceiptSHA256'] != sha(args.signed/'receipt.json') or
            receipt['buildID'] != signed['buildID'] or device['runID'] != receipt['runID'] or
            not device['allSendsToSavedMessages'] or device['injectedTelegramReplies'] or device['externalGameHost']):
            raise ValueError('Different/partial live phone observation')
        for name,digest in receipt['artifactSHA256'].items():
            if sha(path/name) != digest:raise ValueError('Changed phone artifact: '+name)
        for name,digest in receipt['sourceSHA256'].items():
            if sha(ROOT/name) != digest:raise ValueError('Changed observer: '+name)
            sources[name] = digest
        metrics = analyze(path/'device-data')
        if metrics != receipt['metrics']:raise ValueError('Raw phone metrics differ')
        saved = next(f for f in device['nativeFlow']['savedFiles'] if f['path']=='id1/jsnow_phone_slot.sav')
        if sha(path/'exit-save.sav') != saved['sha256']:raise ValueError('Cloud/actual save bytes differ')
        measurements[path.name] = metrics
    prior = read(args.live/'device-status.json')['nativeFlow']
    flow = read(args.restore/'device-status.json')['nativeFlow']
    restored_session = read(args.restore/'device-data/session.json')
    saved = next(f for f in prior['savedFiles'] if f['path']=='id1/jsnow_phone_slot.sav')
    if (not flow['freshHomeBeforeRestore'] or not flow['cloudSaveRestored'] or
        flow['restoredCloudVersionSHA256'] != prior['savedCloudVersionSHA256'] or
        restored_session['initialSaveSHA256'] != saved['sha256'] or not restored_session['startedFromExistingSave']):
        raise ValueError('Fresh actual cloud continuation missing')
    initial = read(args.restore/'device-data/initial-session.json')
    previous = read(args.live/'device-data/exit.json')
    distance = sum((a-b)**2 for a,b in zip(initial['origin'],previous['origin']))**.5
    if initial['map'] != previous['map'] or initial['health'] != previous['health'] or distance>3:
        raise ValueError('Original game state did not continue')
    for name in ['Scripts/seal_jsnow_live_title.py','Docs/JSNOW-PREPARED-TELEGRAM.md',
                 'Docs/JSNOW-PHASE0-PLAYER.md','Docs/JSNOW-MAC-BAKERY.md','Docs/AGENT-COORDINATION.md']:
        sources[name] = sha(ROOT/name)
    frozen = output.with_suffix('.sources');frozen.mkdir(exist_ok=False);frozen.chmod(0o700)
    for name,digest in sources.items():
        target = frozen/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,target)
        if sha(target) != digest:raise ValueError('Source changed during freeze')
    artifacts = {}
    paths = [args.build/'receipt.json',args.signed/'receipt.json',args.regression/'receipt.json',
             args.regression/'controls.json',PDF]
    for directory in [args.live,args.restore,app]:paths += [p for p in directory.rglob('*') if p.is_file()]
    for path in paths:artifacts[str(path.resolve().relative_to(ROOT))] = sha(path)
    result = dict(status='LIVE_PRIVATE_TELEGRAM_NATIVE_PHONE_GAME_SAVE_AND_FRESH_RESTORE_VERIFIED',
        recordedUTC=datetime.now(timezone.utc).isoformat(),pdfSHA256=PDF_SHA,
        sourceSHA256=sources,frozenSources=str(frozen.relative_to(ROOT)),artifactSHA256=artifacts,
        measurements=measurements,cloudRestorePositionDistance=distance,
        privateSavedMessages=True,physicalExecution='iPhone CPU game simulation/software rendering; Metal display and audio',
        originalGameDataUnmodified=True,gamePAKsBundled=False,externalGameHost=False,
        checks=dict(storage=regression['controls']['tests'],saves=regression['controls']['saveSync']['tests']),
        phase0Complete=False,manualControlsConfirmed=False,aaaGameplayQualified=False,fps120Qualified=False,
        tenPercentQualified=False,fiveHourHeatQualified=False)
    output.write_text(json.dumps(result,indent=2)+'\n');output.chmod(0o600)
    print(json.dumps(dict(status=result['status'],sources=len(sources),artifacts=len(artifacts),sha256=sha(output))))


if __name__=='__main__':main()
