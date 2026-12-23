#!/usr/bin/env python3
"""Replay original startup after qualified case mapping, with unchanged limits.

Uses the exact historical cached executable, not a full current Telegram title.
Reuses sealed native translation objects only; never restores a guest checkpoint,
skips original guest work, raises a limit or changes game bytes.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time
from check_jsnow_map_string import previous_backend

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-m6-20261108'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def verify_artifacts(base,receipt):
    for n,h in receipt['artifactsSHA256'].items():assert sha(base/n)==h,n


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--checks',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();a.checks=a.checks.resolve()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()),'Sole lane occupied'
    baseline=BASE/'native-entry-startup-v1';old=read(baseline/'receipt.json')
    full_path=BASE/'gta-valid-locale-startup-v1/receipt.json';full=read(full_path)
    checks=read(a.checks)
    assert old['status']=='ORIGINAL_STARTUP_OBSERVED_WITH_CHECKED_SERVICE_RETURN_CORE_NOT_GAMEPLAY' and not old.get('failure')
    assert checks['status']=='PINNED_CASE_MAPPING_SDK_AND_REJECTIONS_VERIFIED_NOT_WINDOWS_OR_GAMEPLAY' and not checks.get('failure')
    for directory,receipt in [(baseline,old),(a.checks.parent,checks),(full_path.parent,full)]:verify_artifacts(directory,receipt)
    for n,h in checks['sourceSHA256'].items():assert sha(ROOT/n)==h,n
    for n,h in old['sourceSHA256'].items():
        if n=='jsnow/Windows/PreparedWin32.c':
            assert previous_backend((ROOT/n).read_text())==(baseline/'sources'/n).read_text()
        else:assert sha(ROOT/n)==h,n
    assert full['gameSHA256']==old['gameSHA256']
    game=ROOT/'Reports/local/gta-readiness/GTA5.exe';assert sha(game)==old['gameSHA256']
    for n,h in old['reusedTranslationObjectsSHA256'].items():assert sha(Path(n))==h,n
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(checks['sourceSHA256'])|set(old['sourceSHA256'])|{str(Path(__file__).relative_to(ROOT))}
    proof={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
        'sourceSHA256':{n:sha(ROOT/n)for n in sorted(names)},'commands':[],
        'previousStartupReceiptSHA256':sha(baseline/'receipt.json'),'previousFullStartupReceiptSHA256':sha(full_path),
        'mappingSDKReceiptSHA256':sha(a.checks),'manifestSHA256':full['manifestSHA256'],
        'gameSHA256':sha(game),'reusedTranslationObjectsSHA256':old['reusedTranslationObjectsSHA256'],
        'originalEntryRestartedEachRun':True,'guestCheckpointRestored':False,'originalGuestInstructionsSkipped':0,
        'originalImagePatched':False,'instructionCeiling':18000000000,'processDeadlineSeconds':1500,
        'nativeWallSeconds':1485,'targetFollowupInstructions':100000,
        'phoneUsed':False,'startupComplete':False,'graphicsInitialized':False,'gameplayQualified':False,
        'phone10PercentQualified':False,'fps120Qualified':False,'fiveHourHeatQualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW MAP ORIGINAL STARTUP sole sequential lane '+out.name+'\n')
    def run(command,label,timeout=300):
        command=list(map(str,command));proof['commands'].append(command);began=time.monotonic()
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:
            subprocess.run(command,cwd=ROOT,stdout=stdout,stderr=stderr,timeout=timeout,check=True)
        proof[label+'ElapsedSeconds']=time.monotonic()-began
        return(out/(label+'.stdout')).read_text()
    try:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        harness=out/'OwnedStartupProfile.c';harness.write_bytes((baseline/harness.name).read_bytes())
        assert sha(harness)==old['copiedHarnessSHA256'];proof['copiedHarnessSHA256']=sha(harness)
        proof['compiler']=run(['xcrun','clang','--version'],'compiler');assert proof['compiler']==old['compiler']
        for name,label in [('phase-checks','optimizedFunctionChecks'),('memory-guards','optimizedGuardChecks'),('owned-startup',None)]:
            previous=next(c for c in old['commands']if '-o'in c and Path(c[c.index('-o')+1]).name==name)
            command=[str(out/'sources'/Path(x).relative_to(baseline/'sources'))if x.startswith(str(baseline/'sources')+'/')else
                str(harness)if x==str(baseline/harness.name)else x for x in previous]
            command[command.index('-o')+1]=str(out/name);run(command,name+'-build')
            if label:
                invocation=next(c for c in old['commands']if c[0]==str(baseline/name))
                result=json.loads(run([out/name,*invocation[1:]],name+'-checks'));assert result==old[label];proof[label]=result
        proof['hostSHA256']=sha(out/'owned-startup')
        for label,arguments,timeout in [('baseline',['64000000','62667186'],60),
            ('first-write',['1600000000','4096','58072301','585','0'],600)]:
            result=json.loads(run([out/'owned-startup','GTA5.exe',*arguments],label,timeout));proof[label+'Result']=result
            assert result==old[label+'Result'],'Complete recorded state differs: '+label
            proof[label+'EntireRecordedStateMatches']=True
            (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        projection=proof['first-writeElapsedSeconds']*18000000000/proof['first-writeResult']['nativeInstructions']
        proof['linearTimeProjectionForCapSeconds']=projection;assert projection<=1440
        result=json.loads(run([out/'owned-startup','GTA5.exe','18000000000','58895291','58895291','1485','100000'],'reentry',1500))
        proof['result']=result
        assert result['nativeInstructions']<=18000000000 and not result['interpreterInstructions']
        assert result['sliceSamples'][:-1]==full['result']['sliceSamples'][:-1]
        assert not result['observationWallLimitReached'] and not result['apiTraceTruncated']
        passed=[call for call in result['apiTrace']if call['function']=='GetProcAddress' and
            call.get('inputString',{}).get('hex')==b'LCMapStringEx\0'.hex()]
        assert len(passed)==1 and passed[0]['ip']=='0x141816d92' and passed[0]['handled']==1
        assert int(passed[0]['raxAfter'],16)==0x760013f0
        proof['actualPriorLookupResolved']=True
        proof['mappingBodyObserved']=any(call['function']=='LCMapStringEx'for call in result['apiTrace'])
        proof['previousBoundary']=full['result']['resumeAddress'];proof['postEntryNativeInstructions']=result['nativeInstructions']-result['targetInstructions']
        assert sha(game)==proof['gameSHA256']
        assert all(sha(ROOT/n)==h for n,h in proof['sourceSHA256'].items())
        assert all(sha(Path(n))==h for n,h in proof['reusedTranslationObjectsSHA256'].items())
        proof['status']='ORIGINAL_MAPPING_LOOKUP_ADVANCED_UNCHANGED_LIMITS_NOT_GAMEPLAY'
    except BaseException as e:proof['failure']=type(e).__name__+': '+str(e);raise
    finally:
        proof['finishedUTC']=datetime.now(timezone.utc).isoformat()
        proof['artifactsSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p!=out/'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW MAP ORIGINAL STARTUP DONE '+proof['status']+' lane released\n')
    print(json.dumps({k:proof.get(k)for k in ['status','actualPriorLookupResolved','mappingBodyObserved','postEntryNativeInstructions']}))


if __name__=='__main__':main()
