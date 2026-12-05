#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Install the existing HALLOW Test identity and observe actual native gameplay.

The free title is bundled for this runtime/presentation qualification. This is
not live Telegram delivery, full phase 0, AAA support, or a thermal qualification.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = 'local.HaloCubeNode'
DEVICE = '00008150-0011394A0E61401C'


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def percentile(values, ratio):
    ordered = sorted(values)
    return ordered[min(len(ordered)-1,int((len(ordered)-1)*ratio))] if ordered else None


def analyze(directory):
    session = json.loads((directory/'session.json').read_text())
    rows = [json.loads(s) for s in (directory/'presentations.jsonl').read_text().splitlines() if s]
    gpu = [json.loads(s) for s in (directory/'gpu.jsonl').read_text().splitlines() if s]
    samples = [json.loads(s) for s in (directory/'samples.jsonl').read_text().splitlines() if s]
    valid = [r for r in rows if r['presentedTime'] > 0 and 5 <= r['activeSeconds'] <= 34]
    valid.sort(key=lambda r:r['presentedTime'])
    if len(valid) < 120: raise ValueError('Too few actual on-screen game presentations')
    intervals = [(b['presentedTime']-a['presentedTime'])*1000 for a,b in zip(valid,valid[1:])]
    duration = valid[-1]['presentedTime']-valid[0]['presentedTime']
    changed = sum(a['pixelSHA256'] != b['pixelSHA256'] for a,b in zip(valid,valid[1:]))
    metrics = {
        'window': 'actual presented timestamps, active game seconds 5 through 34; warmup excluded',
        'presentations': len(valid),'durationSeconds':duration,
        'presentedFPS':(len(valid)-1)/duration,
        'intervalMS':{k:percentile(intervals,v) for k,v in [('p50',.5),('p95',.95),('p99',.99)]},
        'intervalsOver12_5ms':sum(v>12.5 for v in intervals),
        'changedSuccessivePixelBuffers':changed,'changedBufferTransitionsPerSecond':changed/duration,
        'distinctGameFrameIDs':len({r['gameFrame'] for r in valid}),
        'callbackCPUms':{k:percentile([r['cpuMS'] for r in valid],v) for k,v in [('p50',.5),('p95',.95),('p99',.99)]},
        'unpresentedOrSkippedCallbackCount':sum(r['presentedTime'] == 0 for r in rows),
        'gpuSubmissionErrors':sum(r['status'] != 4 for r in gpu),
        'displayGPUmsP50':percentile([(r['gpuEnd']-r['gpuStart'])*1000 for r in gpu if r['gpuStart']>0 and r['gpuEnd']>=r['gpuStart']],.5),
        'thermalStates':sorted({r['thermalState'] for r in samples}),
        'processCPUPercentOfOneCoreP50':percentile([r['processCPUPercentOfOneCore'] for r in samples if r['processCPUPercentOfOneCore']>=0],.5),
        'lastSample':samples[-1] if samples else None,
        'scope':'short original free-game runtime/display exercise; not five-hour heat, 10% chip power, max graphics, or universal PC support',
    }
    if metrics['gpuSubmissionErrors']: raise ValueError('Actual Metal submission error')
    if session.get('failure'): raise ValueError('Phone runtime reports: '+session['failure'])
    if not session.get('gpuPixelCheckPassed') or not session.get('autoRestoreObserved'):
        raise ValueError('Actual game pixels or save restoration not established')
    if session.get('autoRestoreDistance',1000)>3: raise ValueError('Game state restoration differs')
    save = directory/'saves/id1/jsnow_phone_slot.sav'
    if not save.is_file() or sha(save) != session.get('savedFileSHA256'):
        raise ValueError('Actual original save bytes missing or different')
    saved = json.loads((directory/'auto-save-request.json').read_text())
    restored = json.loads((directory/'auto-restored.json').read_text())
    before = json.loads((directory/'auto-before-load.json').read_text())
    if saved['health']<=0 or restored['health']<=0 or restored['programLoads']<=before['programLoads']:
        raise ValueError('Actual live save/reloaded program not established')
    if restored['serverTime']>=before['serverTime'] or before['serverTime']-restored['serverTime']<3:
        raise ValueError('Original save did not rewind game time')
    ended = json.loads((directory/'auto-ended.json').read_text())
    if ended['nativeStatements']<=0 or ended['programLoads']<2 or ended['nonzeroAudioSamples']<=0:
        raise ValueError('Native gameplay/program/audio path not observed')
    metrics['nativeEndSnapshot'] = ended
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    build = json.loads((args.build/'receipt.json').read_text())
    if build['status'] != 'SIGNED_NATIVE_3D_TITLE_PLAYER_READY_NOT_INSTALLED': raise ValueError('Signed player build required')
    app = Path(build['app'])
    if build['executableSHA256'] != sha(app/'NativePlayer'): raise ValueError('Signed game executable changed')
    for name,expected in build['sourceSHA256'].items():
        if sha(ROOT/name) != expected: raise ValueError('Player source changed: '+name)
    if datetime.fromisoformat(build['profileExpiresUTC']).replace(tzinfo=timezone.utc)<=datetime.now(timezone.utc):
        raise ValueError('Development profile expired')
    out = args.output.resolve(); out.mkdir(parents=True,exist_ok=False)
    run_id = 'native-game-'+uuid.uuid4().hex
    receipt = {'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'runID':run_id,
               'bundleIdentifier':BUNDLE,'buildID':build['buildID'],'buildReceiptSHA256':sha(args.build/'receipt.json'),
               'commands':[],'phase0Complete':False,'liveTelegram':False,'aaaGameplayQualified':False,
               'fps120Qualified':False,'tenPercentQualified':False,'fiveHourHeatQualified':False}

    def run(arguments,label,timeout=15,required=True):
        command = ['xcrun','devicectl','--timeout',str(timeout),'--json-output',str(out/(label+'.json')),*map(str,arguments)]
        receipt['commands'].append(command)
        result = subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=timeout+5)
        (out/(label+'.stdout')).write_text(result.stdout); (out/(label+'.stderr')).write_text(result.stderr)
        if required and result.returncode: raise ValueError('Device command failed: '+label)
        return result

    def copy(source,destination,label,required=True):
        destination.parent.mkdir(parents=True,exist_ok=True)
        return run(['device','copy','from','--device',DEVICE,'--domain-type','appDataContainer','--domain-identifier',BUNDLE,
                    '--source','Documents/JSNOWPhase0/'+run_id+'/'+source,'--destination',destination],label,12,required)
    try:
        run(['device','info','lockState','--device',DEVICE],'lock')
        if json.loads((out/'lock.json').read_text()).get('result',{}).get('passcodeRequired') is not False:
            raise ValueError('Connected iPhone must be unlocked')
        print('Installing the actual prepared 3D game in HALLOW Test.',flush=True)
        run(['device','install','app','--device',DEVICE,app],'install',90)
        run(['device','process','launch','--device',DEVICE,'--terminate-existing',BUNDLE,'--','--run-id',run_id,'--auto-exercise'],'launch',20)
        receipt['phoneUsed'] = True
        print('Native game launched; collecting the 35-second real presentation exercise.',flush=True)
        found = None
        deadline = time.monotonic()+100
        for index in range(25):
            time.sleep(4)
            path = out/('observed-session-'+str(index)+'.json')
            result = copy('session.json',path,'observe-'+str(index),False)
            if not result.returncode and path.is_file():
                value = json.loads(path.read_text())
                if value.get('runID') != run_id or value.get('buildID') != build['buildID']: raise ValueError('Stale phone report')
                if value.get('failure'): found = value; break
                if value.get('automatedExerciseEnded'): found = value; break
            if time.monotonic()>deadline: break
        data = out/'device-data'; data.mkdir()
        for index,name in enumerate(['session.json','presentations.jsonl','gpu.jsonl','samples.jsonl','actual-game-gpu.png',
                                     'auto-save-request.json','auto-before-load.json','auto-restored.json','auto-ended.json','saves/id1/jsnow_phone_slot.sav']):
            copy(name,data/name,'collect-'+str(index),required=False)
        if found is None: raise ValueError('No completed matching actual game session; partial evidence retained')
        if found.get('failure'): raise ValueError('Phone runtime error: '+found['failure'])
        metrics = analyze(data)
        (out/'metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')
        receipt.update(status='ACTUAL_IPHONE_OFFLINE_NATIVE_3D_GAME_PIXELS_CONTROLS_AUDIO_AND_SAVE_EXERCISED_NOT_FULL_PHASE0',
                       metrics=metrics,originalContentChanged=False,manualControlsConfirmed=False)
        print(json.dumps({'status':receipt['status'],'presentedFPS':metrics['presentedFPS'],'intervalMS':metrics['intervalMS']}),flush=True)
    except BaseException as error:
        receipt['failure'] = type(error).__name__+': '+str(error); raise
    finally:
        receipt['sourceSHA256'] = {str(Path(__file__).resolve().relative_to(ROOT)):sha(Path(__file__).resolve())}
        receipt['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        receipt['artifactSHA256'] = {str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')


if __name__ == '__main__': main()
