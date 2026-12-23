#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Continue the current-Telegram GTA bake after a throttled timing preflight.

Reuses a hash-bound compiled host and already completed independent prefix
checks. The actual continuation still starts from original entry and executes
all original instructions; no checkpoint, permission bypass or cap increase.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import unquote, urlparse

ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for part in iter(lambda:stream.read(1048576),b''):h.update(part)
    return h.hexdigest()


def read(path):return json.loads(Path(path).read_bytes())


def validate_local_source(directory, expected_game_sha):
    """Bind exact copied Incoming bytes; a path listing alone is insufficient."""
    directory=Path(directory).resolve();directory.relative_to(ROOT/'Reports/local')
    packet=read(directory/'selected-local-files.json')
    observations={f['path']:f for f in packet['files']}
    if len(observations)!=len(packet['files']):raise ValueError('Duplicate local source observation')
    bound=[]
    for index,name in enumerate(['GTA5.exe','PlayGTAV.exe']):
        file=directory/'Source'/name;copied=directory/('copy-'+str(index)+'.json');record=read(copied)
        result=record['result'];observed=observations[name]
        destination=urlparse(result['destination'])
        if (record['info']['outcome']!='success' or
            record['info']['commandType']!='devicectl.device.copy.from' or
            result['deviceIdentifier']!='BAF81B3E-0311-477E-A0E2-057C31D013BA' or
            result['domain']!='appDataContainer' or result['domainIdentifier']!='local.PCGameRuntime' or
            result['source']!='Documents/Incoming/GTA5/'+name or
            destination.scheme!='file' or destination.netloc or
            Path(unquote(destination.path)).resolve()!=file.resolve() or file.is_symlink() or
            file.stat().st_size!=observed['bytes'] or sha(file)!=observed['sha256']):
            raise ValueError('Local original source binding differs: '+name)
        if name=='GTA5.exe' and observed['sha256']!=expected_game_sha:
            raise ValueError('Local original differs from compiled GTA preparation')
        bound.append(dict(path=name,originalPhonePath=result['source'],localPreparationFile=str(file),
            bytes=observed['bytes'],sha256=observed['sha256'],copyReceiptSHA256=sha(copied)))
    return dict(files=bound,observationSHA256=sha(directory/'selected-local-files.json'),
        existingCompiledOriginalBytesIdentical=True,fullGameBytesVerified=False,
        scope='Original local iPhone Incoming executables; identical compiled preparation reused, not a completed GTA bake')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['qualified-build','prior-power','output']:parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--local-source',type=Path,help='Verified read-only iPhone Incoming copy; reuse only identical compiled original bytes')
    parser.add_argument('--wait-for-power-seconds',type=int,default=600)
    args=parser.parse_args();build=args.qualified_build.resolve();prior=read(build/'receipt.json')
    assert 0<=args.wait_for_power_seconds<=1800
    assert prior['status']=='INCOMPLETE' and prior['failure'].startswith('AssertionError')
    assert prior['baselineEntireRecordedStateMatches'] and prior['first-writeEntireRecordedStateMatches']
    assert prior['linearTimeProjectionForCapSeconds']>1440 and not (build/'reentry.stdout').exists()
    assert prior['instructionCeiling']==18000000000 and prior['nativeWallSeconds']==1485 and prior['processDeadlineSeconds']==1500
    assert prior['originalGuestInstructionsSkipped']==0 and prior['guestCheckpointRestored'] is False
    assert prior['currentTelegramInputBinding']['reusedTranslationImageBytesIdentical']
    for name,digest in prior['artifactsSHA256'].items():assert sha(build/name)==digest,name
    for name,digest in prior['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    host=build/'owned-startup';assert sha(host)==prior['hostSHA256']
    binding=prior['currentTelegramInputBinding'];assert sha(binding['currentOriginalFile'])==prior['gameSHA256']
    local_binding=validate_local_source(args.local_source,prior['gameSHA256']) if args.local_source else None
    power=read(args.prior_power);match=re.search(r'CPU_Speed_Limit\s*=\s*(\d+)',power['pmsetThermal'])
    assert match and 0<int(match[1])<100;old_speed=int(match[1])
    busy={'clang','clang++','xcodebuild','swiftc','swift-frontend','ld','make','cmake','owned-startup'}
    assert not any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    report=dict(status='WAITING_FOR_MAC_PREPARATION_POWER',startedUTC=datetime.now(timezone.utc).isoformat(),
        qualifiedBuildReceiptSHA256=sha(build/'receipt.json'),priorPowerSHA256=sha(args.prior_power),
        hostSHA256=sha(host),currentTelegramInputBinding=binding,sourceSHA256=dict(prior['sourceSHA256']),
        instructionCeiling=18000000000,nativeWallSeconds=1485,processDeadlineSeconds=1500,
        targetFollowupInstructions=100000,originalEntryRestarted=True,guestCheckpointRestored=False,
        originalGuestInstructionsSkipped=0,originalImagePatched=False,reusedQualifiedPrefixEvidence=True,
        phoneUsed=False,startupComplete=False,graphicsInitialized=False,gameplayQualified=False,
        phone10PercentQualified=False,fps120Qualified=False,fiveHourHeatQualified=False,commands=[],powerReadings=[])
    report['priorPowerSnapshotReportedSpeedLimit']=old_speed
    report['currentPrefixPreparationSeconds']=prior['first-writeElapsedSeconds']
    if local_binding:report['currentLocalInputBinding']=local_binding
    # A single instantaneous speed limit cannot reliably scale a complete
    # startup duration. Require AC/unrestricted speed instead; retain the same
    # hard wall/instruction bounds and reuse no guest state.
    report['sourceSHA256'][str(Path(__file__).resolve().relative_to(ROOT))]=sha(Path(__file__).resolve())
    def store(): (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    lane=ROOT/'Reports/local/wine-pipeline.log';lane_owned=False
    try:
        deadline=time.monotonic()+args.wait_for_power_seconds
        while True:
            thermal=subprocess.check_output(['pmset','-g','therm'],text=True)
            battery=subprocess.check_output(['pmset','-g','batt'],text=True)
            match=re.search(r'CPU_Speed_Limit\s*=\s*(\d+)',thermal)
            speed=int(match[1]) if match else None
            ready="Now drawing from 'AC Power'" in battery and speed==100
            reading=dict(atUTC=datetime.now(timezone.utc).isoformat(),macCPUReportedSpeedLimit=speed,
                macOnACPower="Now drawing from 'AC Power'" in battery,
                scope='Instantaneous Mac preparation condition, not a duration prediction or iPhone gaming performance')
            report['powerReadings'].append(reading);store()
            print(json.dumps(dict(macPowerReady=ready,**reading)),flush=True)
            if ready:break
            if time.monotonic()>=deadline:raise TimeoutError('Mac charger/CPU preparation power is still required')
            time.sleep(min(30,max(.1,deadline-time.monotonic())))
        assert not any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
        with lane.open('a')as log:log.write('\nJSNOW current Telegram GTA full native continuation sole lane '+out.name+'\n')
        lane_owned=True;report['status']='RUNNING_ORIGINAL_GTA_PREPARATION';store()
        command=[str(host),'GTA5.exe','18000000000','58895291','58895291','1485','100000']
        report['commands'].append(command)
        began=time.monotonic()
        with (out/'reentry.stdout').open('w')as o,(out/'reentry.stderr').open('w')as e:
            subprocess.run(command,cwd=ROOT,stdout=o,stderr=e,check=True,timeout=1500)
        report['elapsedPreparationSeconds']=time.monotonic()-began
        result=read(out/'reentry.stdout');report['result']=result
        assert result['nativeInstructions']<=18000000000 and result['interpreterInstructions']==0 and not result['apiTraceTruncated']
        old=read(ROOT/'Reports/local/jsnow-m6-20261108/gta-captured-thunk-startup-v1/receipt.json')
        assert result['sliceSamples'][:-1]==old['result']['sliceSamples'][:-1]
        report['recordedOriginalPrefixStatesMatch']=True
        calls=[c for c in result['apiTrace']if c['function']=='InitializeCriticalSectionAndSpinCount']
        assert len(calls)==14 and all(c['handled']==1 for c in calls)
        if result.get('observationWallLimitReached'):
            report['status']='BOUNDED_ORIGINAL_GTA_PREPARATION_WALL_LIMIT_NOT_GAMEPLAY'
        else:
            call=result['apiTrace'][76]
            assert call['call']==77 and call['function']=='FlsAlloc' and call['ip']=='0x141816970'
            assert call['arguments'][0]=='0x141808674' and call['handled']==1 and call['raxAfter']=='0x1'
            assert result['nativeInstructions']>old['result']['nativeInstructions']
            report['actualPriorFlsRegistrationHandled']=True
            report['status']='CURRENT_TELEGRAM_GTA_NATIVE_FLS_STARTUP_ADVANCED_NOT_GAMEPLAY'
        assert sha(host)==report['hostSHA256']
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        print(json.dumps({k:report.get(k)for k in ['status','actualPriorFlsRegistrationHandled','elapsedPreparationSeconds']}),flush=True)
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error)
        if report['status']=='WAITING_FOR_MAC_PREPARATION_POWER':report['status']='MAC_PREPARATION_POWER_REQUIRED_INPUT_AND_PREFIX_EVIDENCE_PRESERVED'
        else:report['status']='INCOMPLETE'
        raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        store()
        if lane_owned:
            with lane.open('a')as log:log.write('JSNOW current GTA continuation DONE '+report['status']+' lane released\n')


if __name__=='__main__':main()
