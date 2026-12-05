#!/usr/bin/env python3
"""Observe diagnosed fixed-loop work with qualified diagnostic-only limits."""
import argparse
import copy
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import time
import check_jsnow_constructor_batch_model as core

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
PRIOR=BASE/'gta-initializer-startup-v1'
FOLLOWUP=4000000


def compare_prefix(before,after,manifest):
    from jsnow_virtual_range_prefix import compare
    from check_jsnow_initializer_api_tail import records
    assert len(before['apiTrace'])>=29654 and len(after['apiTrace'])>=29654
    earlier=compare(dict(before,apiTrace=before['apiTrace'][:29585]),
        dict(after,apiTrace=after['apiTrace'][:29585]),manifest)
    tail=records(dict(before,apiTrace=before['apiTrace'][:29654]),
        dict(after,apiTrace=after['apiTrace'][:29654]),manifest)
    return dict(all29654PriorAPIRecordsCompared=True,earlier29585Comparison=earlier,
        next69SignatureComparison=tail,wholeWindowsOracle=False)


def stamp():return datetime.now(timezone.utc).isoformat()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    out=parser.parse_args().output.resolve();out.relative_to(BASE)
    previous=read(PRIOR/'receipt.json');core.verify_files(PRIOR,previous)
    assert previous['status']=='ORIGINAL_GTA_INITIALIZER_STARTUP_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    before=previous['result'];assert before['status']==5 and before['resumeAddress']=='0x1400fc480'
    assert before['nativeInstructions']-before['targetInstructions']==previous['targetFollowupInstructions']==2000000
    assert (previous['instructionCeiling'],previous['nativeWallSeconds'],previous['processDeadlineSeconds'])==(18000000000,1485,1500)
    proof_path=BASE/'initializer-iterator-budget-v1/analysis.json'
    proof=read(proof_path)
    for name,digest in proof['evidenceSHA256'].items():assert sha(ROOT/name)==digest
    for name,digest in proof['sourceSHA256'].items():assert sha(ROOT/name)==digest
    assert proof['status']=='ACTUAL_SUPPORTED_NESTED_ITERATOR_STATE_AND_REMAINING_FIXED_WORK_EXPLAIN_DIAGNOSTIC_BUDGET_NOT_GAMEPLAY'
    assert proof['proposal']['proposedPostAnchorUnits']==FOLLOWUP
    policy_path=BASE/'initializer-followup-policy-qualified-v1/receipt.json'
    policy=read(policy_path);core.verify_files(policy_path.parent,policy)
    assert policy['status']=='MEASURED_INITIALIZER_FOUR_MILLION_OBSERVATION_POLICY_WITH_PRIOR_CHECKPOINTS_QUALIFIED_NOT_GAMEPLAY'
    assert policy['justificationSHA256']==sha(proof_path)
    assert policy['previousStartupReceiptSHA256']==sha(PRIOR/'receipt.json')
    qp=BASE/'initializer-api-tail-qualified-v1/receipt.json';qualification=read(qp);core.verify_files(qp.parent,qualification)
    assert qualification['captureReceiptSHA256']==sha(PRIOR/'receipt.json')
    assert qualification['status']=='INITIALIZER_NEXT_69_HANDLED_API_RECORDS_AND_CLOCK_UNCERTAINTY_QUALIFIED_NOT_GAMEPLAY'
    manifest=read(BASE/'gta-initializer-code-v1/prepared/manifest.json')
    assert previous['manifestSHA256']==sha(BASE/'gta-initializer-code-v1/prepared/manifest.json')
    compare_prefix(before,before,manifest)
    assert sha(PRIOR/'owned-startup')==previous['hostSHA256']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir(exist_ok=False)
    r=copy.deepcopy(previous)
    for key in list(r):
        if key.endswith('ElapsedSeconds') or key in ('result','artifactSHA256','comparison','failure','finishedUTC',
            'nativeBudgetDelta','apiDispatchDelta','additionalBackendRecords'):del r[key]
    r.update(status='BUILDING_QUALIFIED_INITIALIZER_DIAGNOSTIC_FOLLOWUP',startedUTC=stamp(),finishedUTC=None,
        previousStartupReceiptSHA256=sha(PRIOR/'receipt.json'),
        sourceSHA256={**previous['sourceSHA256'],
            'Scripts/replay_jsnow_initializer_followup.py':sha(__file__),
            'Scripts/jsnow_initializer_followup_policy.py':sha(ROOT/'Scripts/jsnow_initializer_followup_policy.py'),
            'Scripts/check_jsnow_initializer_api_tail.py':sha(ROOT/'Scripts/check_jsnow_initializer_api_tail.py')},
        targetFollowupInstructions=FOLLOWUP,observationLimitsUnchangedFromPrevious=False,
        nativeCeilingAndDeadlinesUnchanged=True,followupLimitJustificationSHA256=sha(proof_path),
        followupLimitReason='Prior stop is exactly the two-million post-anchor observation bound in a supported fixed-count iterator. Its captured counters establish 40,780 remaining callbacks and 415,131 units through registration. Change only the qualified host policy and argv cap; keep global bounds, skip no guest work and retain guards.',
        priorFollowupInstructionLimit=2000000,apiTailQualificationSHA256=sha(qp),
        hostBuildExecuted=True,buildReusedWithoutRecompilation=False,hostBackendLinkModeChanged=False,
        diagnosticPolicyQualificationSHA256=sha(policy_path),
        diagnosticStageHeaderSHA256=policy['candidateStageHeaderSHA256'],
        harnessUnchanged=False,harnessUnchangedFromPrevious=False,
        harnessChange='qualified argv cap and post-anchor host policy only; old one/two-million checkpoints retained',
        reusedBuildReceiptSHA256=sha(PRIOR/'receipt.json'),guestExecutionCoverageChanged=False,preparedCodeChanged=False,
        builtTranslationObjectsSHA256={},reusedTranslationObjectsSHA256={**previous['builtTranslationObjectsSHA256'],**previous['reusedTranslationObjectsSHA256']},
        commandRecordMeaning='reusedCommandProvenance records old commands; executedCommands records this relink and run',
        reusedCommandProvenance=previous['commands'],commands=[],executedCommands=[],fileOperations=[],
        additionalNativeExecutionObserved=False,newExecutionProgress=False,startupCountersRegressed=False,
        sameStopEvidenceAcquisitionOnly=False,priorContinuationAddedNoAPICalls=False,
        originalEntryRestarted=True,originalGuestInstructionsSkipped=0,guestCheckpointRestored=False,
        compiledRuntimeChanged=False,activeRuntimeChanged=False,originalGamePatched=False,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,phoneUsed=False,
        gameplayQualified=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log';awake=None
    def store():(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    with lane.open('a')as f:f.write('\nJSNOW INITIALIZER FOLLOWUP sole diagnostic relink/run lane '+out.name+'\n')
    try:
        hp=out/'OwnedStartupConsumer.c';hp.write_bytes((policy_path.parent/'OwnedStartupConsumer.c').read_bytes())
        assert sha(hp)==policy['candidateHarnessSHA256'];r['harnessSHA256']=sha(hp)
        stage=out/'sources/Tests/PreparedStartupRngWindow.h';stage.parent.mkdir(parents=True)
        stage.write_bytes((policy_path.parent/'sources/Tests/PreparedStartupRngWindow.h').read_bytes())
        assert sha(stage)==policy['candidateStageHeaderSHA256']
        for name,digest in r['reusedTranslationObjectsSHA256'].items():assert sha(name)==digest
        assert sha(previous['backendObjectPath'])==previous['backendObjectSHA256']
        build=list(next(c for c in previous['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup'))
        build[build.index(str(PRIOR/'OwnedStartupConsumer.c'))]=str(hp)
        build[build.index('-o')+1]=str(out/'owned-startup')
        build[2:2]=['-I',str(stage.parent)]
        r['commands'].append(build);r['executedCommands'].append(build);r['stage']='host-build';store();start=time.monotonic()
        with(out/'host-build.stdout').open('w')as stdout,(out/'host-build.stderr').open('w')as stderr:
            subprocess.run(build,cwd=ROOT,stdout=stdout,stderr=stderr,check=True,timeout=r['hostBuildDeadlineSeconds'])
        r['host-buildElapsedSeconds']=time.monotonic()-start;r['hostSHA256']=sha(out/'owned-startup')
        # Argument rejection happens before guest session creation.
        invalid=list(previous['commands'][-1])[2:];invalid[0]=str(out/'owned-startup');invalid[-2]='4000001'
        rejected=subprocess.run(invalid,cwd=ROOT,capture_output=True,timeout=10)
        assert rejected.returncode==2 and not rejected.stdout and not rejected.stderr
        r['overLimitArgvRejectedBeforeGuestSession']=True;r['executedCommands'].append(invalid)
        command=list(previous['commands'][-1]);assert Path(command[0]).name=='caffeinate'
        assert command[-2]=='2000000';command[2]=str(out/'owned-startup');command[-2]=str(FOLLOWUP)
        assert [(a,b)for a,b in zip(previous['commands'][-1],command,strict=True)if a!=b]==[
            (str(PRIOR/'owned-startup'),str(out/'owned-startup')),('2000000',str(FOLLOWUP))]
        r['commands'].append(command);r['executedCommands'].append(command)
        power=subprocess.check_output(['pmset','-g','batt'],text=True);r['hostPowerSourceObservation']=power
        hold=['/usr/bin/caffeinate','-d','-i',*(['-s']if'AC Power'in power else[]),'-w',str(os.getpid())]
        awake=subprocess.Popen(hold,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);r['hostPowerAssertionCommand']=hold
        r['status']='RUNNING_ORIGINAL_GTA_QUALIFIED_INITIALIZER_FOLLOWUP';r['stage']='reentry';store();start=time.monotonic()
        with(out/'reentry.stdout').open('w')as stdout,(out/'reentry.stderr').open('w')as stderr:
            subprocess.run(command,cwd=ROOT,stdout=stdout,stderr=stderr,check=True,timeout=r['processDeadlineSeconds'])
        r['reentryElapsedSeconds']=time.monotonic()-start
        raw=read(out/'reentry.stdout');r['result']=raw;store()
        assert not raw['interpreterInstructions'] and not raw['apiTraceTruncated']
        assert raw['followupInstructionLimit']==FOLLOWUP and raw['instructionCeiling']==r['instructionCeiling']
        assert raw['nativeInstructions']<=r['instructionCeiling']
        if raw['observationWallLimitReached']:r['status']='ORIGINAL_GTA_INITIALIZER_FOLLOWUP_WALL_BOUND_NOT_GAMEPLAY'
        else:
            assert len(raw['apiTrace'])>=29654
            r['comparison']=compare_prefix(before,raw,manifest)
            old=before['sliceSamples'][-1]
            retained=[v for v in raw['sliceSamples']if v['instructions']==before['nativeInstructions']]
            assert len(retained)==1
            for key in ('instructions','apiCalls','ip','registers','flags','xmm'):
                assert retained[0][key]==old[key],key
            # Stack includes host-clock-derived cells from prior calls. Their
            # differing values remain raw evidence and require separate scope.
            r['priorTwoMillionCPUCheckpointCompared']=True
            r['priorCheckpointStackRawEqualityClaimed']=False
            r.update(status='ORIGINAL_GTA_INITIALIZER_FOLLOWUP_OBSERVED_NOT_GAMEPLAY',
                nativeBudgetDelta=raw['nativeInstructions']-before['nativeInstructions'],
                apiDispatchDelta=raw['apiCalls']-before['apiCalls'],additionalBackendRecords=raw['apiTrace'][29654:])
            r['additionalNativeExecutionObserved']=r['nativeBudgetDelta']>0
            r['newExecutionProgress']=r['additionalNativeExecutionObserved']
            r['startupCountersRegressed']=r['nativeBudgetDelta']<0 or r['apiDispatchDelta']<0
            if r['startupCountersRegressed']:r['status']='ORIGINAL_GTA_INITIALIZER_FOLLOWUP_REGRESSION_NOT_GAMEPLAY'
        original=Path(r['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==r['gameSHA256']
        for name,digest in r['compiledRuntimeSourceSHA256'].items():assert sha(BASE/'gta-object-reset-startup-v1/sources'/name)==digest
        for name,digest in r['sourceSHA256'].items():assert sha(ROOT/name)==digest
        r['stage']='complete'
    except BaseException as error:r['status']='INCOMPLETE';r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        if awake is not None and awake.poll()is None:awake.terminate();awake.wait(timeout=10)
        r['hostPowerAssertionReleased']=True;r['finishedUTC']=stamp()
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        store()
        with lane.open('a')as f:f.write('JSNOW INITIALIZER FOLLOWUP DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k)for k in ('status','nativeBudgetDelta','apiDispatchDelta','reentryElapsedSeconds')}),flush=True)


if __name__=='__main__':main()
