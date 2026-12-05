#!/usr/bin/env python3
"""Restart original entry using the sealed binary after host sleep, not a checkpoint."""
import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import time
import check_jsnow_constructor_batch_model as core
from compare_jsnow_object_reset_progress import load_inputs,compare

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
BUILD=BASE/'gta-object-reset-startup-v1'


def stamp():return datetime.now(timezone.utc).isoformat()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    out=p.parse_args().output.resolve();out.relative_to(BASE)
    inputs=load_inputs();build=read(BUILD/'receipt.json');core.verify_files(BUILD,build)
    assert build['status']=='ORIGINAL_GTA_OBJECT_RESET_CONTINUATION_WALL_BOUND_NOT_GAMEPLAY'
    assert build['result']['observationWallLimitReached'] and build['result']['apiTrace']==inputs['before']['result']['apiTrace'][:25]
    assert build['manifestSHA256']==inputs['manifestSHA256'] and build['preparedReceiptSHA256']==inputs['recipeSHA256']
    for name,digest in build['compiledRuntimeSourceSHA256'].items():assert sha(BUILD/'sources'/name)==digest
    assert sha(BUILD/'owned-startup')==build['hostSHA256']
    assert sha(BUILD/'OwnedStartupConsumer.c')==build['harnessSHA256']
    assert sha(build['backendObjectPath'])==build['backendObjectSHA256']
    assert all(sha(ROOT/name)==digest for name,digest in build['sourceSHA256'].items())
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir(exist_ok=False)
    excluded={'result','commands','comparison','sourceSHA256','artifactSHA256','failure','additionalBackendRecords',
              'nativeBudgetDelta','apiDispatchDelta'}
    r={k:v for k,v in build.items()if k not in excluded and not k.endswith('ElapsedSeconds')}
    r.update(status='RUNNING_ORIGINAL_GTA_OBJECT_RESET_BINARY_RETRY',stage='reentry',startedUTC=stamp(),finishedUTC=None,
        commands=[],buildReusedWithoutRecompilation=True,hostBuildExecuted=False,
        reusedHostReceiptSHA256=sha(BUILD/'receipt.json'),reusedHostPath=str(BUILD/'owned-startup'),
        interruptedRunUsedAsProgressEvidence=False,hostSleepEvidenceSHA256=sha(BASE/'object-reset-host-sleep-v1.json'),
        sourceSHA256=dict(build['sourceSHA256'],**{'Scripts/retry_jsnow_object_reset.py':sha(__file__)}))
    native_command=next(c for c in build['commands']if Path(c[0]).name=='caffeinate')
    build_commands=[c for c in build['commands']if c is not native_command]
    provenance=dict(buildReceiptSHA256=r['reusedHostReceiptSHA256'],hostSHA256=r['hostSHA256'],
                    priorBuildCommands=build_commands,executedAgain=False,
                    sourceOrNativeExecutionBoundsChanged=False)
    (out/'build-provenance.json').write_text(json.dumps(provenance,indent=2)+'\n')
    r['buildProvenanceSHA256']=sha(out/'build-provenance.json')
    awake=None;lane=ROOT/'Reports/local/wine-pipeline.log'
    def store():(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    with lane.open('a')as f:f.write('\nJSNOW GTA OBJECT RESET sealed-binary original-entry retry '+out.name+'\n')
    try:
        power=subprocess.check_output(['pmset','-g','batt'],text=True)
        r['hostPowerSourceObservation']=power
        r['hostPowerAssertionCommand']=['/usr/bin/caffeinate','-d','-i',*(['-s']if 'AC Power'in power else[]),'-w',str(os.getpid())]
        awake=subprocess.Popen(r['hostPowerAssertionCommand'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        r['hostPowerAssertionPID']=awake.pid
        r['commands'].append(native_command);store();started=time.monotonic()
        with(out/'reentry.stdout').open('w')as so,(out/'reentry.stderr').open('w')as se:
            subprocess.run(native_command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=r['processDeadlineSeconds'])
        r['reentryElapsedSeconds']=time.monotonic()-started
        raw=read(out/'reentry.stdout');r.update(result=raw,finishedUTC=stamp(),stage='comparison');store()
        assert raw['nativeInstructions']<=r['instructionCeiling'] and not raw['interpreterInstructions'] and not raw['apiTraceTruncated']
        if raw['observationWallLimitReached']:
            r['status']='ORIGINAL_GTA_OBJECT_RESET_CONTINUATION_WALL_BOUND_NOT_GAMEPLAY'
        else:
            # Earlier comparators inspect the build commands as provenance.
            # This explicitly disclosed view binds the sealed previous build;
            # the raw retry command list contains only the fresh execution.
            view=dict(r,commands=[*build_commands,native_command])
            proof=compare(inputs,view,inputs['manifest'],(BUILD/'OwnedStartupConsumer.c').read_text())
            r['comparison']=dict(**proof,reusedBuildCommandViewDisclosed=True,
                priorBuildReexecuted=False,rawRetryCommandsOrGuestStateModified=False)
            r.update(status='ORIGINAL_GTA_OBJECT_RESET_CONTINUATION_OBSERVED_NOT_GAMEPLAY',
                     nativeBudgetDelta=raw['nativeInstructions']-inputs['before']['result']['nativeInstructions'],
                     apiDispatchDelta=raw['apiCalls']-inputs['before']['result']['apiCalls'],
                     additionalBackendRecords=raw['apiTrace'][27027:])
        assert sha(BUILD/'owned-startup')==r['hostSHA256']
        assert all(sha(ROOT/name)==digest for name,digest in r['sourceSHA256'].items())
        r['stage']='complete'
    except BaseException as error:r['status']='INCOMPLETE';r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        if awake is not None and awake.poll()is None:awake.terminate();awake.wait(timeout=10)
        r.update(hostPowerAssertionReleased=True,finishedUTC=stamp())
        (out/'retry-source.py').write_bytes(Path(__file__).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        store()
        with lane.open('a')as f:f.write('JSNOW GTA OBJECT RESET binary retry DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k)for k in ('status','nativeBudgetDelta','apiDispatchDelta','reentryElapsedSeconds')}),flush=True)


if __name__=='__main__':
    main()
    import sys
    sys.stdout.flush();sys.stderr.flush();os._exit(0)
