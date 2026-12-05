#!/usr/bin/env python3
"""Replay the same original GTA fault, then inspect bounded private heap data.

No runtime/permissions/original bytes change. The observer runs only after the
stopped native result has been printed, never supplies data to guest execution.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from compare_jsnow_global_cookie_startup import compare_prefix

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['checks','analysis','output']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();checks=read(args.checks);analysis=read(args.analysis)
    prior=BASE/'gta-argument-cleanup-startup-v1';old=read(prior/'receipt.json')
    assert checks['status']=='READ_ONLY_HEAP_OBSERVER_PRESERVES_REQUESTED_BOUNDS_AND_OWNER_STATE_NOT_GAMEPLAY'
    assert checks['priorCaptureSHA256']==analysis['captureReceiptSHA256']==sha(prior/'receipt.json')
    assert analysis['status']=='ACTUAL_GTA_ARGUMENT_PROGRESS_AND_CHECKED_WORD_READ_FAULT_VERIFIED_NOT_GAMEPLAY'
    assert old['status']=='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY' and not old.get('failure')
    assert old['result']['status']==3 and old['result']['resumeAddress']=='0x1418081f1'
    for directory,r in [(prior,old),(args.checks.parent,checks)]:
        for n,h in r['artifactSHA256'].items():assert sha(directory/n)==h,n
        for n,h in r['sourceSHA256'].items():assert sha(ROOT/n)==h,n
    recipe_path=BASE/'gta-argument-cleanup-code-v1/receipt.json';recipe=read(recipe_path)
    assert sha(recipe_path)==old['preparedReceiptSHA256'];manifest=read(recipe_path.parent/'prepared/manifest.json')
    assert sha(recipe_path.parent/'prepared/manifest.json')==old['manifestSHA256']
    for n,h in recipe['artifactSHA256'].items():assert sha(recipe_path.parent/n)==h,n
    original=Path(old['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==old['gameSHA256']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False);out.chmod(0o700)
    names=set(old['sourceSHA256'])|set(checks['sourceSHA256'])|{str(Path(__file__).resolve().relative_to(ROOT)),'Scripts/inspect_jsnow_argument_cleanup.py'}
    r=dict(status='BUILDING_READ_ONLY_GTA_HEAP_OBSERVATION',stage='freeze',startedUTC=datetime.now(timezone.utc).isoformat(),
        previousStartupReceiptSHA256=sha(prior/'receipt.json'),previousVerifiedAnalysisSHA256=sha(args.analysis),
        observerQualificationSHA256=sha(args.checks),preparedReceiptSHA256=sha(recipe_path),manifestSHA256=old['manifestSHA256'],
        gameSHA256=old['gameSHA256'],localInputBinding=old['localInputBinding'],sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},
        commands=[],reusedTranslationObjectsSHA256={**old['reusedTranslationObjectsSHA256'],**old.get('builtTranslationObjectsSHA256',{})},
        originalEntryRestarted=True,originalGuestInstructionsSkipped=0,guestCheckpointRestored=False,originalGamePatched=False,
        liveByteGuardsRequired=True,runtimeCSourcesUnchanged=True,guestPermissionsChanged=False,observerRunsAfterExecution=True,
        instructionCeiling=old['instructionCeiling'],nativeWallSeconds=old['nativeWallSeconds'],processDeadlineSeconds=old['processDeadlineSeconds'],
        targetFollowupInstructions=old['targetFollowupInstructions'],phoneUsed=False,startupComplete=False,graphicsInitialized=False,
        gameplayQualified=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    for name in ['ownerPrimaryModulePath','ownerRawCommandLine','ownerSelectedExtraArguments','ownerEnvironment',
                 'ownerEnvironmentUTF16Hex','ownerAnsiCodePage','explicitOwnerNlsProfile']:
        r[name]=old[name]
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def store():(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    def run(cmd,label,timeout=300,env=None):
        cmd=list(map(str,cmd));r['commands'].append(cmd);r['stage']=label;store();started=time.monotonic()
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:
            subprocess.run(cmd,cwd=ROOT,stdout=stdout,stderr=stderr,timeout=timeout,check=True,env=env)
        r[label+'ElapsedSeconds']=time.monotonic()-started;store();return(out/(label+'.stdout')).read_text()
    lane.open('a').write('\nJSNOW GTA read-only heap sole build/run lane '+out.name+'\n')
    try:
        for n in names:
            q=out/'sources'/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes((ROOT/n).read_bytes())
        for p,h in r['reusedTranslationObjectsSHA256'].items():assert sha(p)==h,p
        original_harness=(prior/'OwnedStartupProfile.c').read_text()
        assert sha(prior/'OwnedStartupProfile.c')==old['copiedHarnessSHA256']
        prefix='#include "sources/Tests/GtaTextObservation.h"';assert original_harness.count(prefix)==1
        harness=original_harness.replace(prefix,prefix+'\n#include "sources/Tests/GtaHeapObservation.h"',1)
        anchor='    jn_prepared_session_destroy(session);free(observer);';assert harness.count(anchor)==1
        diagnostic='''    fflush(stdout);
    if(!observer->cpu)return 20;
    uint8_t before_heap_observation[sizeof(*observer->cpu)];
    memcpy(before_heap_observation,observer->cpu,sizeof(before_heap_observation));
    const uint64_t heap_addresses[]={0x72000800,0x72001f70,0x72001fb0,0x72001fe0,0x72001ff0,0x72001000};
    if(!jn_gta_heap_write(windows,heap_addresses,6,getenv("JSNOW_GTA_HEAP_OBSERVATION")))return 21;
    if(memcmp(before_heap_observation,observer->cpu,sizeof(before_heap_observation)))return 22;
'''
        harness=harness.replace(anchor,diagnostic+anchor,1)
        host=out/'OwnedStartupHeapObservation.c';host.write_text(harness);r['copiedHarnessSHA256']=sha(host)
        previous=next(c for c in old['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        command=[];replaced=0
        for value in previous:
            if value==str(prior/'sources/jsnow/Windows/PreparedWin32.c'):
                value=str(out/'sources/Tests/GtaHeapObservation.c');replaced+=1
            elif value.startswith(str(prior/'sources')+'/'):value=str(out/'sources'/Path(value).relative_to(prior/'sources'))
            if value==str(prior/'OwnedStartupProfile.c'):value=str(host)
            command.append(value)
        assert replaced==1;command[command.index('-o')+1]=str(out/'owned-startup')
        run(command,'host-build');r['hostSHA256']=sha(out/'owned-startup')
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        previous_run=next(c for c in old['commands']if Path(c[0]).name=='caffeinate')
        assert previous_run[1]=='-i' and Path(previous_run[2]).name=='owned-startup'
        command=[*previous_run[:2],str(out/'owned-startup'),*previous_run[3:]]
        env=os.environ.copy();env['JSNOW_GTA_HEAP_OBSERVATION']=str(out/'heap-observation.json')
        r['status']='RUNNING_READ_ONLY_GTA_HEAP_OBSERVATION';store()
        result=json.loads(run(command,'reentry',old['processDeadlineSeconds'],env));r['result']=result
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['heapObservation']=read(out/'heap-observation.json')
        assert r['heapObservation']['ownerAndHeapUnchanged'] and not r['heapObservation']['guestPermissionsChanged']
        r['prefixComparison']=compare_prefix(old,r,manifest)
        for name in ['status','nativeInstructions','interpreterInstructions','apiCalls','stopAddress','stopTarget','resumeAddress','missingFunction','apiTraceTruncated']:
            assert result[name]==old['result'][name],name
        r['sameOriginalExecutionBoundary']=True;r['fullGuestCpuMemcmpUnchanged']=True
        assert sha(original)==old['gameSHA256'] and all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        r['status']='ACTUAL_ORIGINAL_GTA_CHECKED_READ_FAULT_HEAP_OBSERVED_WITHOUT_RUNTIME_CHANGES_NOT_GAMEPLAY';r['stage']='complete'
    except BaseException as error:r['status']='INCOMPLETE';r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['artifactSHA256']={str(q.relative_to(out)):sha(q)for q in out.rglob('*')if q.is_file()and q.name!='receipt.json'};store()
        lane.open('a').write('JSNOW GTA read-only heap DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k]for k in ['status','sameOriginalExecutionBoundary','fullGuestCpuMemcmpUnchanged','reentryElapsedSeconds']}))


if __name__=='__main__':main()
