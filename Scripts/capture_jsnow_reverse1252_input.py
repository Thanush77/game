#!/usr/bin/env python3
"""Capture complete actual conversion input before proposing a compatibility fix.

Same original entry, prepared objects, runtime semantics and safety limits.
Adds only checked terminal reads of the declined request and optional args.
"""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

from compare_jsnow_stack_text_startup import compare_prefix

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def stamp():return datetime.now(timezone.utc).isoformat()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path)
    args=p.parse_args();prior=BASE/'gta-reverse1252-startup-v1';old=read(prior/'receipt.json')
    assert old['status']=='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY'
    assert old['result']['missingFunction']=='WideCharToMultiByte' and len(old['result']['apiTrace'])==141
    assert not old['result']['apiTraceTruncated'] and read(prior/'reentry.stdout')==old['result']
    for name,digest in old['sourceSHA256'].items():assert sha(ROOT/name)==digest and sha(prior/'sources'/name)==digest,name
    assert sha(prior/'owned-startup')==old['hostSHA256']
    original=Path(old['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==old['gameSHA256']
    prepared=BASE/'gta-case-map-code-v1';manifest=read(prepared/'prepared/manifest.json')
    assert sha(prepared/'prepared/manifest.json')==old['manifestSHA256'] and manifest['inputSHA256']==old['gameSHA256']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(s.strip()).name in busy for s in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(old['sourceSHA256'])|{'Tests/GtaReverseInputObservation.h',str(Path(__file__).resolve().relative_to(ROOT)),
                                  'Scripts/compare_jsnow_stack_text_startup.py'}
    report={'status':'BUILDING_ORIGINAL_GTA_REVERSE_INPUT_OBSERVER','startedUTC':stamp(),'sourceSHA256':{n:sha(ROOT/n)for n in sorted(names)},
            'priorReceiptSHA256':sha(prior/'receipt.json'),'gameSHA256':old['gameSHA256'],
            'manifestSHA256':old['manifestSHA256'],'commands':[],
            'runtimeCSourcesUnchanged':True,'originalGamePatched':False,'originalEntryRestarted':True,
            'originalGuestInstructionsSkipped':0,'guestCheckpointRestored':False,
            'instructionCeiling':old['instructionCeiling'],'nativeWallSeconds':old['nativeWallSeconds'],
            'processDeadlineSeconds':old['processDeadlineSeconds'],'phoneUsed':False,
            'startupComplete':False,'graphicsInitialized':False,'gameplayQualified':False,
            'fps120Qualified':False,'phone10PercentQualified':False,'fiveHourHeatQualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def store():(out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    def run(cmd,label,timeout=300,env=None):
        cmd=list(map(str,cmd));report['commands'].append(cmd);report['stage']=label;store();began=time.monotonic()
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:
            subprocess.run(cmd,cwd=ROOT,stdout=stdout,stderr=stderr,check=True,timeout=timeout,env=env)
        report[label+'ElapsedSeconds']=time.monotonic()-began;store()
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW GTA REVERSE INPUT sole build/run lane '+out.name+'\n')
    try:
        for n in names:
            target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/n).read_bytes())
        objects={**old['reusedTranslationObjectsSHA256'],**old.get('builtTranslationObjectsSHA256',{})}
        for path,digest in objects.items():assert sha(path)==digest,path
        report['reusedTranslationObjectsSHA256']=objects
        original_harness=(prior/'OwnedStartupProfile.c').read_text()
        assert sha(prior/'OwnedStartupProfile.c')==old['copiedHarnessSHA256']
        prefix='#include "sources/Tests/GtaTextObservation.h"'
        assert original_harness.count(prefix)==1
        harness=original_harness.replace(prefix,prefix+'\n#include "sources/Tests/GtaReverseInputObservation.h"')
        anchor='    jn_prepared_session_destroy(session);free(observer);'
        assert harness.count(anchor)==1
        harness=harness.replace(anchor,'    fflush(stdout);\n    if(!jn_gta_reverse_input_observe(observer,getenv("JSNOW_REVERSE_INPUT")))return 12;\n'+anchor)
        host_source=out/'OwnedStartupReverseInput.c';host_source.write_text(harness);report['harnessSHA256']=sha(host_source)
        previous=next(c for c in old['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        command=[str(out/'sources'/Path(x).relative_to(prior/'sources'))if x.startswith(str(prior/'sources')+'/')else
                 str(host_source)if x==str(prior/'OwnedStartupProfile.c')else x for x in previous]
        command[command.index('-o')+1]=str(out/'owned-startup');run(command,'host-build');report['hostSHA256']=sha(out/'owned-startup')
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        env=os.environ.copy();env['JSNOW_REVERSE_INPUT']=str(out/'declined-input.json')
        report['status']='RUNNING_ORIGINAL_GTA_REVERSE_INPUT_OBSERVER';store()
        old_run=next(c for c in old['commands']if Path(c[0]).name=='caffeinate')
        result=json.loads(run([old_run[0],old_run[1],str(out/'owned-startup'),*old_run[3:]],'reentry',old['processDeadlineSeconds'],env))
        report['result']=result;captured=read(out/'declined-input.json');report['declinedInput']=captured
        after=deepcopy(old);after.update(result=result,startedUTC=report['startedUTC'],finishedUTC=stamp())
        report['prefixComparison']=compare_prefix(old,after,manifest)
        for key in ['status','nativeInstructions','interpreterInstructions','apiCalls','stopAddress','stopTarget','resumeAddress','missingFunction','apiTraceTruncated']:
            assert result[key]==old['result'][key],key
        assert captured['call']==141 and captured['words']==256 and len(bytes.fromhex(captured['hex']))==512
        assert captured['source']==result['apiTrace'][-1]['arguments'][2] and captured['cpuAndInputUnchanged']
        assert captured['defaultCharacterPointer']==captured['usedDefaultPointer']=='0x0'
        report['sameOriginalExecutionBoundary']=True
        assert sha(original)==old['gameSHA256'] and all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['status']='ORIGINAL_GTA_DECLINED_REVERSE_INPUT_CAPTURED_NOT_GAMEPLAY';report['stage']='complete'
    except BaseException as error:
        report['status']='INCOMPLETE';report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=stamp();report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'};store()
        with lane.open('a')as f:f.write('JSNOW GTA REVERSE INPUT DONE '+report['status']+' lane released\n')
    print(json.dumps({'status':report['status'],'elapsedSeconds':report['reentryElapsedSeconds'],'capturedWords':256}))


if __name__=='__main__':main()
