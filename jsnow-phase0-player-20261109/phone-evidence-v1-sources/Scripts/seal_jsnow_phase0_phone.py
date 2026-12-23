#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Seal the actual small-title iPhone run, preserving its scope and earlier failure."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PROOF=ROOT/'Reports/local/jsnow-phase0-player-20261109'
PDF=ROOT/'Experiments/JSNOW Engine — Invention Plan.pdf'
PDF_SHA='0598dd66f781f1b92eedcb5be2dc94d857c2420173752d5bd69559d53658946e'


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for value in iter(lambda:stream.read(1048576),b''):h.update(value)
    return h.hexdigest()


def rel(path):return str(Path(path).resolve().relative_to(ROOT))


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();frozen=out.with_name(out.stem+'-sources')
    if out.exists() or frozen.exists():raise ValueError('Fresh evidence output required')
    if sha(PDF)!=PDF_SHA:raise ValueError('Selected PDF differs')
    build_path=PROOF/'ios-player-v5/receipt.json';build=json.loads(build_path.read_text());app=Path(build['app'])
    phone_path=PROOF/'phone-v2/receipt.json';phone=json.loads(phone_path.read_text());data=phone_path.parent/'device-data'
    if build['status']!='SIGNED_NATIVE_3D_TITLE_PLAYER_READY_NOT_INSTALLED':raise ValueError('Verified signed build required')
    if phone['status']!='ACTUAL_IPHONE_OFFLINE_NATIVE_3D_GAME_PIXELS_CONTROLS_AUDIO_AND_SAVE_EXERCISED_NOT_FULL_PHASE0':raise ValueError('Actual phone run required')
    if phone['buildReceiptSHA256']!=sha(build_path):raise ValueError('Phone/build identity differs')
    if sha(app/'NativePlayer')!=build['executableSHA256'] or sha(app/'display.metallib')!=build['displayLibrarySHA256']:
        raise ValueError('Actual signed game/display binary differs')
    sources={}
    for record in (build,phone):
        for name,digest in record['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Bound source differs: '+name)
            sources[name]=digest
    for name,digest in phone['artifactSHA256'].items():
        if sha(phone_path.parent/name)!=digest:raise ValueError('Raw phone evidence differs: '+name)
    for name,digest in build['originalAssetSHA256'].items():
        if sha(app/'Title/id1'/name)!=digest:raise ValueError('Original game bytes differ')
    profile=plistlib.loads(subprocess.check_output(['security','cms','-D','-i',str(app/'embedded.mobileprovision')],stderr=subprocess.PIPE))
    if profile['Entitlements']['application-identifier']!='5D24ZUVL72.local.HaloCubeNode':raise ValueError('Test identity differs')
    session=json.loads((data/'session.json').read_text())
    if session['runID']!=phone['runID'] or session['buildID']!=build['buildID']:raise ValueError('Stale device report')
    if session.get('failure') or not session.get('automatedExerciseEnded'):raise ValueError('Incomplete phone game exercise')
    save=data/'saves/id1/jsnow_phone_slot.sav'
    if sha(save)!=session['savedFileSHA256'] or save.stat().st_size!=session['savedFileBytes']:raise ValueError('Original game save differs')

    # Recompute results from actual timestamps rather than trusting a status.
    from run_jsnow_phase0_player_device import analyze
    computed=analyze(data)
    if computed!=phone['metrics']:raise ValueError('Reported device metrics differ from raw observations')
    rows=[json.loads(line) for line in (data/'presentations.jsonl').read_text().splitlines() if line]
    windows=[]
    for start,end in [(6,8),(14,16)]:
        values=sorted([r for r in rows if r['presentedTime']>0 and start<=r['activeSeconds']<end],key=lambda r:r['presentedTime'])
        duration=values[-1]['presentedTime']-values[0]['presentedTime']
        changed=sum(a['pixelSHA256']!=b['pixelSHA256'] for a,b in zip(values,values[1:]))
        windows.append({'startActiveSeconds':start,'endActiveSeconds':end,'presentations':len(values),
                        'measuredSeconds':duration,'presentedFPS':(len(values)-1)/duration,'changedPixelBuffers':changed,
                        'changedBufferTransitionsPerSecond':changed/duration})
    project={ROOT/name for name in sources}
    project.update([Path(__file__).resolve(),ROOT/'Docs/JSNOW-PHASE0-PLAYER.md',ROOT/'Docs/JSNOW-PHASE0-NATIVE-GAME.md',
                    ROOT/'Docs/JSNOW-MAC-BAKERY.md',ROOT/'Docs/AGENT-COORDINATION.md',ROOT/'ThirdParty/NOTICES.md'])
    frozen.mkdir(parents=True);copies={}
    for path in sorted(project):
        if 'ThirdParty/build/' in rel(path) or 'ThirdParty/downloads/' in rel(path):continue
        target=frozen/rel(path);target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
        if sha(target)!=sha(path):raise ValueError('Frozen source differs')
        copies[rel(path)]={'sha256':sha(path),'frozenPath':rel(target)}
    artifacts={}
    for folder in [phone_path.parent,build_path.parent]:
        for path in folder.rglob('*'):
            if not path.is_file() or path.is_relative_to(app):continue
            if path.suffix in ('.json','.jsonl','.stdout','.stderr','.png','.sav','.metallib'):
                artifacts[rel(path)]=sha(path)
    artifacts[rel(app/'NativePlayer')]=build['executableSHA256']
    artifacts[rel(app/'display.metallib')]=build['displayLibrarySHA256']
    artifacts[rel(PROOF/'phone-v1/receipt.json')]=sha(PROOF/'phone-v1/receipt.json')
    artifact_notice=PROOF/'phone-v1/device-data/auto-save-request.json'
    artifacts[rel(artifact_notice)]=sha(artifact_notice)
    evidence={
        'version':1,'status':'ACTUAL_IPHONE_OFFLINE_NATIVE_3D_GAME_AND_SHORT_PRESENTATION_MEASUREMENTS_VERIFIED_NOT_FULL_PHASE0',
        'createdUTC':datetime.now(timezone.utc).isoformat(),'pdfSHA256':PDF_SHA,
        'buildReceiptSHA256':sha(build_path),'phoneReceiptSHA256':sha(phone_path),
        'artifactSHA256':artifacts,'sourceBindingsSHA256':sources,'frozenProjectSources':copies,
        'metrics':computed,'movingLookWindows':windows,'actualSaveSHA256':sha(save),'actualSaveBytes':save.stat().st_size,
        'manualControlsConfirmed':False,'manualConfirmationPending':True,'phoneGameExecuted':True,
        'actualGameGPUImageVerified':True,'originalAssetsUnchanged':True,'nativeRuntimeCodeGeneration':False,
        'liveTelegram':False,'phase0Complete':False,'locked120FPSQualified':False,
        'aaaGameplayQualified':False,'maxSettingsQualified':False,'tenPercentChipPowerQualified':False,'fiveHourHeatQualified':False,
        'scope':'One35-second native small-title run; bundled free title, no host streaming; no universal PC/AAA performance inference',
        'knownLimits':['one25ms native-load interval','static buffers in part of the automatic run','audible quality/manual controls awaiting creator confirmation',
                       'CPU software game renderer at320x200','not live Telegram title/save flow','connected USB battery reading is not a drain measurement'],
    }
    out.write_text(json.dumps(evidence,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'status':evidence['status'],'frozenSources':len(copies),'artifacts':len(artifacts),
                      'presentedFPS':computed['presentedFPS'],'movingLookWindows':windows}))


if __name__=='__main__':main()
