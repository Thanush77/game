#!/usr/bin/env python3
"""Restart the sealed object-initializer binary after host sleep; no rebuild."""
import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import time
import check_jsnow_constructor_batch_model as core

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
PRIOR=BASE/'gta-object-init-startup-v1'


def stamp():return datetime.now(timezone.utc).isoformat()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    previous=read(PRIOR/'receipt.json');core.verify_files(PRIOR,previous)
    assert previous['status']=='ORIGINAL_GTA_OBJECT_INIT_WALL_BOUND_NOT_GAMEPLAY'and not previous.get('failure')
    assert previous['result']==read(PRIOR/'reentry.stdout')and previous['result']['observationWallLimitReached']
    assert previous['result']['nativeInstructions']==8495405056and not previous['result']['observationTargetReached']
    assert sha(PRIOR/'owned-startup')==previous['hostSHA256']==previous['artifactSHA256']['owned-startup']
    lid=subprocess.check_output(['ioreg','-r','-k','AppleClamshellState','-d','4'],text=True)
    assert '"AppleClamshellState" = No'in lid,'Leave the Mac lid open before the original-entry replay.'
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    excluded={'result','commands','comparison','artifactSHA256','failure','nativeBudgetDelta','apiDispatchDelta','additionalBackendRecords'}
    r={k:v for k,v in previous.items()if k not in excluded and not k.endswith('ElapsedSeconds')}
    r.update(status='RESTARTING_SEALED_ORIGINAL_GTA_OBJECT_INIT',startedUTC=stamp(),finishedUTC=None,
        previousHostSleepRunReceiptSHA256=sha(PRIOR/'receipt.json'),buildReusedWithoutRecompilation=True,
        originalEntryRestarted=True,originalGuestInstructionsSkipped=0,guestCheckpointRestored=False,
        hostBuildExecuted=False,commands=[],stage='verified-binary-reuse',sourceSHA256=dict(previous['sourceSHA256']))
    r['sourceSHA256']['Scripts/replay_jsnow_object_binary.py']=sha(__file__)
    lane=ROOT/'Reports/local/wine-pipeline.log';awake=None
    def store():(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    with lane.open('a')as f:f.write('\nJSNOW GTA OBJECT INIT sealed binary replay '+out.name+'\n')
    try:
        subprocess.run(['cp','-cR',PRIOR/'sources',out/'sources'],check=True)
        for name in('owned-startup','OwnedStartupConsumer.c','reference-profile.h'):
            subprocess.run(['cp','-c',PRIOR/name,out/name],check=True)
        target=out/'sources/Scripts/replay_jsnow_object_binary.py';target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(Path(__file__).read_bytes())
        assert sha(out/'owned-startup')==previous['hostSHA256']
        assert sha(out/'OwnedStartupConsumer.c')==previous['harnessSHA256']
        for name,digest in r['compiledRuntimeSourceSHA256'].items():assert sha(out/'sources'/name)==digest
        power=subprocess.check_output(['pmset','-g','batt'],text=True);r['hostPowerSourceObservation']=power
        r['hostLidOpenAtRestart']=True
        r['hostPowerAssertionCommand']=['/usr/bin/caffeinate','-d','-i',*(['-s']if 'AC Power'in power else[]),'-w',str(os.getpid())]
        awake=subprocess.Popen(r['hostPowerAssertionCommand'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        r['hostPowerAssertionPID']=awake.pid
        original=Path(r['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==r['gameSHA256']
        command=next(c for c in previous['commands']if Path(c[0]).name=='caffeinate')
        command=[*command[:2],str(out/'owned-startup'),*command[3:]]
        assert command[-2:]==['2000000',str(0x1108)]
        r.update(status='RUNNING_ORIGINAL_GTA_OBJECT_INIT',stage='reentry');r['commands'].append(command);store()
        start=time.monotonic()
        with(out/'reentry.stdout').open('w')as so,(out/'reentry.stderr').open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=r['processDeadlineSeconds'])
        r['reentryElapsedSeconds']=time.monotonic()-start
        native=read(out/'reentry.stdout');r.update(result=native,finishedUTC=stamp());store()
        assert native['nativeInstructions']<=r['instructionCeiling']and not native['interpreterInstructions']and not native['apiTraceTruncated']
        if native['observationWallLimitReached']:
            r['status']='ORIGINAL_GTA_OBJECT_INIT_WALL_BOUND_NOT_GAMEPLAY'
        else:
            # Load comparison ancestry after native execution, preserving every
            # check without keeping that multi-gigabyte graph resident in the run.
            from compare_jsnow_object_init_progress import load_inputs,compare
            inputs=load_inputs()
            r['comparison']=compare(inputs,r,inputs['manifest'],(out/'OwnedStartupConsumer.c').read_text())
            before=inputs['before']['result']
            r.update(nativeBudgetDelta=native['nativeInstructions']-before['nativeInstructions'],
                apiDispatchDelta=native['apiCalls']-before['apiCalls'],additionalBackendRecords=native['apiTrace'][25723:],
                status='ORIGINAL_GTA_OBJECT_INIT_CONTINUATION_OBSERVED_NOT_GAMEPLAY')
        assert sha(original)==r['gameSHA256']and sha(out/'owned-startup')==r['hostSHA256']
        assert all(sha(ROOT/n)==digest for n,digest in r['sourceSHA256'].items())
        r['stage']='complete'
    except BaseException as error:r['status']='INCOMPLETE';r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        if awake is not None and awake.poll()is None:awake.terminate();awake.wait(timeout=10)
        r['hostPowerAssertionReleased']=True;r['finishedUTC']=stamp()
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        store()
        with lane.open('a')as f:f.write('JSNOW GTA OBJECT INIT replay DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k)for k in('status','nativeBudgetDelta','apiDispatchDelta','reentryElapsedSeconds')}))


if __name__=='__main__':main()
