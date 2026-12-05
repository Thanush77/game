#!/usr/bin/env python3
"""Run original GTA with only the qualified CreateSemaphoreA backend delta."""
import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import time
from compare_jsnow_semaphore_a_progress import ROOT,BASE,CAPTURE,CANDIDATE,QUALIFICATION,load_local,compare,read,sha


def stamp():return datetime.now(timezone.utc).isoformat()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    inputs=load_local();old=inputs['before'];build_folder=BASE/'gta-object-init-startup-v1';build=read(build_folder/'receipt.json')
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    excluded={'result','commands','comparison','artifactSHA256','failure','additionalBackendRecords','sourceSHA256',
              'nativeBudgetDelta','apiDispatchDelta'}
    r={k:v for k,v in old.items() if k not in excluded and not k.endswith('ElapsedSeconds')}
    names=set(old['sourceSHA256'])|{'Scripts/replay_jsnow_semaphore_a.py','Scripts/compare_jsnow_semaphore_a_progress.py',
          'Scripts/prepare_jsnow_semaphore_a.py','Scripts/check_jsnow_semaphore_a.py',
          'Tests/PreparedSemaphoreAChecks.c','Tests/Fixtures/JsnowSemaphoreA.c','Scripts/reconcile_jsnow_object_binary.py'}
    r.update(status='BUILDING_ORIGINAL_GTA_SEMAPHORE_A',startedUTC=stamp(),finishedUTC=None,
        previousStartupReceiptSHA256=sha(CAPTURE/'receipt.json'),
        previousRunReconciliationSHA256=sha(BASE/'object-binary-reconciliation-v1/receipt.json'),
        semaphoreAQualificationSHA256=sha(QUALIFICATION/'receipt.json'),semaphoreACandidateReceiptSHA256=sha(CANDIDATE/'receipt.json'),
        sourceSHA256={n:sha(ROOT/n) for n in sorted(names)},commands=[],runtimeCSourcesUnchanged=False,
        activeRuntimeChanged=False,preparedCodeChanged=False,originalGuestInstructionsSkipped=0,
        originalEntryRestarted=True,guestCheckpointRestored=False,originalGamePatched=False,
        liveByteGuardsRequired=True,hostBuildExecuted=True,buildReusedWithoutRecompilation=False,
        originalTranslationObjectsReused=True,compiledRuntimeSourceSHA256=dict(old['compiledRuntimeSourceSHA256']),
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    r['compiledRuntimeSourceSHA256']['jsnow/Windows/PreparedWin32.c']=inputs['candidate']['candidateSHA256']
    lane=ROOT/'Reports/local/wine-pipeline.log';awake=None
    def store():(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    def run(command,label,timeout):
        command=list(map(str,command));r['commands'].append(command);r['stage']=label;store();start=time.monotonic()
        with(out/(label+'.stdout')).open('w') as so,(out/(label+'.stderr')).open('w') as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=timeout)
        r[label+'ElapsedSeconds']=time.monotonic()-start;store()
        return (out/(label+'.stdout')).read_text()
    with lane.open('a') as f:f.write('\nJSNOW GTA CREATE SEMAPHORE A sole build/run lane '+out.name+'\n')
    try:
        power=subprocess.check_output(['pmset','-g','batt'],text=True)
        assert '"AppleClamshellState" = No' in subprocess.check_output(['ioreg','-r','-k','AppleClamshellState','-d','4'],text=True)
        awake=subprocess.Popen(['/usr/bin/caffeinate','-d','-i',*(['-s'] if 'AC Power' in power else []),'-w',str(os.getpid())])
        r['hostPowerSourceObservation']=power
        subprocess.run(['cp','-cR',CAPTURE/'sources',out/'sources'],check=True)
        for name in names-set(old['sourceSHA256']):
            target=out/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/name).read_bytes())
        (out/'sources/jsnow/Windows/PreparedWin32.c').write_bytes((CANDIDATE/'PreparedWin32.c').read_bytes())
        for name,digest in r['compiledRuntimeSourceSHA256'].items():assert sha(out/'sources'/name)==digest
        for name in ('OwnedStartupConsumer.c','reference-profile.h'):
            subprocess.run(['cp','-c',CAPTURE/name,out/name],check=True)
        assert sha(out/'OwnedStartupConsumer.c')==r['harnessSHA256']
        command=next(c for c in build['commands'] if '-o' in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        for name,digest in {**old['builtTranslationObjectsSHA256'],**old['reusedTranslationObjectsSHA256']}.items():assert sha(name)==digest
        command=[str(out/Path(arg).relative_to(build_folder)) if arg==str(build_folder) or arg.startswith(str(build_folder)+'/sources/') or arg==str(build_folder/'OwnedStartupConsumer.c') or arg==str(build_folder/'owned-startup') else arg for arg in command]
        # The object-initializer build owns three prepared object files. Keep
        # those exact verified objects in place; only source/include/output paths move.
        assert command[command.index('-o')+1]==str(out/'owned-startup')
        run(command,'host-build',r['hostBuildDeadlineSeconds']);r['hostSHA256']=sha(out/'owned-startup')
        original=Path(r['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==r['gameSHA256']
        assert all(sha(ROOT/n)==digest for n,digest in r['sourceSHA256'].items())
        r['status']='RUNNING_ORIGINAL_GTA_SEMAPHORE_A';store()
        old_run=old['commands'][0];command=[*old_run[:2],out/'owned-startup',*old_run[3:]]
        native=json.loads(run(command,'reentry',r['processDeadlineSeconds']))
        r.update(result=native,finishedUTC=stamp());store()
        assert native['nativeInstructions']<=r['instructionCeiling'] and not native['interpreterInstructions'] and not native['apiTraceTruncated']
        if native['observationWallLimitReached']:r['status']='ORIGINAL_GTA_SEMAPHORE_A_WALL_BOUND_NOT_GAMEPLAY'
        else:
            r['comparison']=compare(inputs,r)
            r.update(status='ORIGINAL_GTA_SEMAPHORE_A_CONTINUATION_OBSERVED_NOT_GAMEPLAY',
                nativeBudgetDelta=native['nativeInstructions']-old['result']['nativeInstructions'],
                apiDispatchDelta=native['apiCalls']-old['result']['apiCalls'])
        assert sha(original)==r['gameSHA256'] and all(sha(ROOT/n)==digest for n,digest in r['sourceSHA256'].items())
        r['stage']='complete'
    except BaseException as error:r['status']='INCOMPLETE';r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        if awake is not None and awake.poll() is None:awake.terminate();awake.wait(timeout=10)
        r['finishedUTC']=stamp();r['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        store()
        with lane.open('a') as f:f.write('JSNOW GTA CREATE SEMAPHORE A DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k) for k in ('status','nativeBudgetDelta','apiDispatchDelta','reentryElapsedSeconds')}))


if __name__=='__main__':main()
