#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe private Telegram -> native HALLOW -> original save on the real phone.

Developer USB staging is internal qualification. Existing account/game/save
data stays intact; no uninstall or external game executor is involved.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import subprocess
import time
import uuid
from run_jsnow_phase0_player_device import analyze

ROOT = Path(__file__).resolve().parents[1]
DEVICE = '00008150-0011394A0E61401C'
BUNDLE = 'local.PCGameRuntime'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as s:
        for b in iter(lambda:s.read(1048576),b''):h.update(b)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build',type=Path,required=True)
    parser.add_argument('--compiled-build',type=Path,required=True)
    parser.add_argument('--package',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--restore',action='store_true')
    parser.add_argument('--reuse-upload',action='store_true',help='Use the exact existing cloud package without uploading it twice')
    parser.add_argument('--previous',type=Path,help='First live run, required for the cloud-restore comparison')
    args = parser.parse_args()
    if args.restore != bool(args.previous):raise ValueError('Restore comparison requires the first live run')
    signed = json.loads((args.build/'receipt.json').read_bytes())
    compiled = json.loads((args.compiled_build/'receipt.json').read_bytes())
    if signed['status'] != 'SIGNED_UNIFIED_NATIVE_TITLE_HALLOW_READY_NOT_INSTALLED':raise ValueError('Signed prepared title required')
    if sha(args.compiled_build/'receipt.json') != signed['buildReceiptSHA256']:raise ValueError('Compiled candidate changed')
    app = Path(signed['app']); info = plistlib.loads((app/'Info.plist').read_bytes())
    if info['CFBundleIdentifier'] != BUNDLE or sha(app/info['CFBundleExecutable']) != signed['signedExecutableSHA256']:
        raise ValueError('Signed main app changed')
    if datetime.fromisoformat(signed['profileExpirationUTC']).replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc):
        raise ValueError('Development profile expired')
    for path,digest in {**compiled['sourceSHA256'],**compiled['dependencySHA256']}.items():
        if sha(ROOT/path) != digest:raise ValueError('Compiled source/dependency changed: '+path)
    package = args.package.resolve(); manifest = json.loads((package/'jsnow-prepared-title-v1.json').read_bytes())
    for file in manifest['files']:
        if sha(package/file['path']) != file['sha256'] or (package/file['path']).stat().st_size != file['size']:
            raise ValueError('Staged private title changed')
    out = args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    run_id = 'tg-'+uuid.uuid4().hex
    receipt = dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),runID=run_id,
                   buildID=signed['buildID'],signedBuildReceiptSHA256=sha(args.build/'receipt.json'),
                   sourceSHA256={str(Path(__file__).resolve().relative_to(ROOT)):sha(Path(__file__).resolve()),
                                 'Scripts/run_jsnow_phase0_player_device.py':sha(ROOT/'Scripts/run_jsnow_phase0_player_device.py')},
                   commands=[],restorePass=args.restore,liveTelegram=False,phoneUsed=False,
                   phase0Complete=False,manualControlsConfirmed=False,aaaGameplayQualified=False,
                   fps120Qualified=False,tenPercentQualified=False,fiveHourHeatQualified=False)
    def run(arguments,label,timeout=20,required=True):
        command = ['xcrun','devicectl','--timeout',str(timeout),'--json-output',str(out/(label+'.json')),*map(str,arguments)]
        receipt['commands'].append(command)
        r = subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=timeout+10)
        (out/(label+'.stdout')).write_text(r.stdout);(out/(label+'.stderr')).write_text(r.stderr)
        if required and r.returncode:raise ValueError('Device command failed: '+label)
        return r
    def copy(source,destination,label,required=True):
        destination.parent.mkdir(parents=True,exist_ok=True)
        return run(['device','copy','from','--device',DEVICE,'--domain-type','appDataContainer','--domain-identifier',BUNDLE,
                    '--source',source,'--destination',destination],label,15,required)
    try:
        run(['device','info','lockState','--device',DEVICE],'lock')
        if json.loads((out/'lock.json').read_bytes()).get('result',{}).get('passcodeRequired') is not False:
            raise ValueError('iPhone must be connected and unlocked')
        if not args.restore:
            print('Installing the signed main HALLOW update; preserving its data container.',flush=True)
            run(['device','install','app','--device',DEVICE,app],'install',100)
            if not args.reuse_upload:
                print('Staging the private prepared free-title input for the actual uploader.',flush=True)
                run(['device','copy','to','--device',DEVICE,'--domain-type','appDataContainer','--domain-identifier',BUNDLE,
                     '--source',package,'--destination','Documents/HallowPreparedIntake/LibreQuake'],'stage',120)
        flags = ['--jsnow-prepared-telegram-check','--run-id',run_id]
        if args.restore:flags.append('--jsnow-cloud-restore-check')
        if args.reuse_upload:flags.append('--jsnow-use-existing-upload')
        run(['device','process','launch','--device',DEVICE,'--terminate-existing',BUNDLE,'--',*flags],'launch',25)
        receipt['phoneUsed'] = True
        print('HALLOW is using the existing Telegram account and real uploader/player/save path.',flush=True)
        deadline = time.monotonic()+1800; last = None; status = None
        for index in range(1000):
            if time.monotonic() >= deadline:raise TimeoutError('Live Telegram/device run exceeded observation deadline')
            target = out/f'observed-{index}.json'
            result = copy('Documents/HallowPreparedChecks/'+run_id+'/status.json',target,f'observe-{index}',False)
            if result.returncode == 0:
                status = json.loads(target.read_bytes())
                if status.get('runID') != run_id or status.get('buildID') != signed['buildID']:
                    raise ValueError('Observed a different run/build')
                summary = (status.get('stage'),status.get('confirmedUploadBytes'),status.get('status'))
                if summary != last: print(json.dumps(dict(stage=summary[0],confirmedUploadBytes=summary[1],status=summary[2])),flush=True);last = summary
                if status.get('status') == 'INCOMPLETE':
                    (out/'device-status.json').write_bytes(target.read_bytes());raise ValueError('Device stage stopped: '+str(status.get('failure')))
                if str(status.get('status','')).startswith('ACTUAL_TELEGRAM_NATIVE_GAME_AND_ACKNOWLEDGED_SAVE'):break
            time.sleep(5)
        if status is None or status.get('stage') != 'complete':raise ValueError('No completed device receipt')
        (out/'device-status.json').write_text(json.dumps(status,indent=2)+'\n')
        raw = out/'device-data';raw.mkdir()
        files = ['session.json','presentations.jsonl','gpu.jsonl','samples.jsonl','actual-game-gpu.png',
                 'initial-session.json','auto-save-request.json','auto-before-load.json','auto-restored.json',
                 'auto-ended.json','exit.json','saves/id1/jsnow_phone_slot.sav']
        for index,file in enumerate(files):copy('Documents/JSNOWPhase0/'+run_id+'/'+file,raw/file,f'collect-{index}')
        copy('Documents/HallowPreparedChecks/'+run_id+'/exit-save.sav',out/'exit-save.sav','collect-exit-save')
        metrics = analyze(raw);(out/'metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')
        flow = status['nativeFlow']; saved = next(f for f in flow['savedFiles'] if f['path']=='id1/jsnow_phone_slot.sav')
        if sha(out/'exit-save.sav') != saved['sha256']:raise ValueError('Acknowledged cloud save differs from original exit save')
        if status.get('injectedTelegramReplies') or not status.get('allSendsToSavedMessages'):
            raise ValueError('Wrong live Telegram scope')
        session = json.loads((raw/'session.json').read_bytes())
        if not session.get('exitReturnedToLibrary'):raise ValueError('Actual Exit did not return to the library')
        if args.restore:
            prior = json.loads((args.previous/'device-status.json').read_bytes())['nativeFlow']
            previous_saved = next(f for f in prior['savedFiles'] if f['path']=='id1/jsnow_phone_slot.sav')
            if (not flow.get('cloudSaveRestored') or not flow.get('freshHomeBeforeRestore') or
                flow['restoredCloudVersionSHA256'] != prior['savedCloudVersionSHA256'] or
                session.get('initialSaveSHA256') != previous_saved['sha256'] or not session.get('startedFromExistingSave')):
                raise ValueError('Fresh cloud save continuation not established')
            initial = json.loads((raw/'initial-session.json').read_bytes())
            old_exit = json.loads((args.previous/'device-data/exit.json').read_bytes())
            distance = sum((a-b)**2 for a,b in zip(initial['origin'],old_exit['origin']))**.5
            if initial['map'] != old_exit['map'] or initial['health'] != old_exit['health'] or distance>3:
                raise ValueError('Original game did not restore the previous exit state')
            receipt['freshCloudRestoreDistance'] = distance
        receipt.update(status=status['status'],liveTelegram=True,metrics=metrics,
                       actualExitSaveSHA256=sha(out/'exit-save.sav'),allSendsToSavedMessages=True)
        print(json.dumps(dict(status=receipt['status'],presentedFPS=metrics['presentedFPS'],restored=args.restore)),flush=True)
    except BaseException as error:
        receipt['failure'] = type(error).__name__+': '+str(error);raise
    finally:
        receipt['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        receipt['artifactSHA256'] = {str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')


if __name__=='__main__':main()
