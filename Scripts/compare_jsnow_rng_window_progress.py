"""Compare a qualified window-only harness change without replacing guest data."""
import copy
from functools import lru_cache
from pathlib import Path
import compare_jsnow_rng_table_progress as parent
import compare_jsnow_rng_window_pool as window_pool
import compare_jsnow_vm_profile_progress as historical_hook
import check_jsnow_constructor_batch_model as core
import jsnow_rng_window_evidence as evidence

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


@lru_cache(maxsize=1)
def load_inputs():
    before=evidence.load_data();proof=evidence.model(before)
    qpath=BASE/'rng-window-qualified-v1/receipt.json';q=read(qpath);core.verify_files(qpath.parent,q)
    assert q['status']=='MEASURED_PARTIAL_TABLE_AND_TWO_MILLION_WINDOW_WITH_CHECKPOINT_QUALIFIED_NOT_GAMEPLAY'
    assert q['captureReceiptSHA256']==sha(evidence.CAPTURE/'receipt.json') and len(q['alteredEvidenceRejected'])==12
    assert q['partialStateProof']==proof and len(q['checks'])==2
    original=(ROOT/'Scripts/compare_jsnow_pool_observation.py').read_text()
    expected=original.replace('Validate the later observation anchor and preserve every established API record.','Historical prefix comparison under an independently qualified two-million window.')
    expected=expected.replace("    a,b=before['result'],after['result']","    a,b=before['result'],after['result']\n    assert after['_qualifiedRngFollowupWindow']==2000000",1)
    expected=expected.replace("assert b['nativeInstructions']-b['targetInstructions']<=1000000","assert b['nativeInstructions']-b['targetInstructions']<=2000000")
    expected=expected.replace("assert b['nativeInstructions']-b['targetInstructions']==1000000","assert b['nativeInstructions']-b['targetInstructions']==2000000")
    assert (ROOT/'Scripts/compare_jsnow_rng_window_pool.py').read_text()==expected
    inherited=parent.load_inputs();e=dict(inherited['evidence'],before=before['receipt'],beforeSHA256=sha(evidence.CAPTURE/'receipt.json'))
    return dict(parent=inherited,evidence=e,candidate=inherited['candidate'],checksSHA256=inherited['checksSHA256'],
        observerProof=inherited['observerProof'],observerProofSHA256=inherited['observerProofSHA256'],
        expectedHarness=(qpath.parent/'OwnedStartupConsumer.c').read_text(),
        windowProof=q,windowProofSHA256=sha(qpath),partialProof=proof,
        originalHarness=(evidence.CAPTURE/'OwnedStartupConsumer.c').read_text())


def compare(inputs,after,manifest,source):
    before=inputs['evidence']['before'];q=inputs['windowProof'];a,b=before['result'],after['result']
    assert after['previousStartupReceiptSHA256']==inputs['evidence']['beforeSHA256']
    assert after['rngWindowQualificationSHA256']==inputs['windowProofSHA256']
    assert after['compiledRuntimeSourceSHA256']==before['compiledRuntimeSourceSHA256']
    assert after['compiledObserverSourceSHA256']==before['compiledObserverSourceSHA256']
    assert after['preparedReceiptSHA256']==before['preparedReceiptSHA256'] and after['manifestSHA256']==before['manifestSHA256']
    assert after['candidateStageHeaderSHA256']==q['candidateStageHeaderSHA256']
    assert after['harnessSHA256']==q['candidateHarnessSHA256'] and source==inputs['expectedHarness']
    assert after['harnessUnchanged'] is False and after['preparedDispatchUnchanged'] is True
    assert after['priorSupportedOperationsIdentical'] is True and after['compilerUnchanged'] is True
    assert after['onlyObservedCodeCoverageChanged'] is False and after['onlyMissingPlaceholderReplaced']==[]
    for key in('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','ownerCPUProfile','localInputBinding'):
        assert after[key]==before[key],key
    assert after['targetFollowupInstructions']==b['followupInstructionLimit']==2000000
    assert after['diagnosticObserverCapacity']==after['previousDiagnosticObserverCapacity']==32768
    assert b['targetInstructions']==a['targetInstructions'] and b['prefixTargetInstructions']==a['prefixTargetInstructions']
    assert b['followupAnchorRVA']==a['followupAnchorRVA']=='0x1108'
    assert b['targetInstructions']<=b['nativeInstructions']<=min(after['instructionCeiling'],b['targetInstructions']+2000000)
    assert not b['apiTraceTruncated'] and not b['interpreterInstructions'] and not b['observationWallLimitReached']
    old_command=next(c for c in before['commands']if Path(c[0]).name=='caffeinate')
    command=next(c for c in after['commands']if Path(c[0]).name=='caffeinate')
    assert command[:2]==old_command[:2] and command[3:-2]==old_command[3:-2] and command[-1]==old_command[-1]
    assert old_command[-2]=='1000000' and command[-2]=='2000000'
    checkpoints=[s for s in b['sliceSamples']if s['instructions']==a['nativeInstructions']]
    assert len(checkpoints)==1
    checkpoint=checkpoints[0];old_final=a['sliceSamples'][-1]
    assert checkpoint==old_final,'Original1M checkpoint differs; inspect raw fields rather than masking them.'
    assert len(b['apiTrace'])>=18098 and b['apiTrace'][989:18098]==a['apiTrace'][989:18098], 'Original repeated-call prefix differs'
    # The complete unmodified raw result is validated above. Older validators
    # require their historical policy/harness labels. Use a comparison-only
    # reference view with those labels and a qualified2M bound in its one leaf.
    # No API record, register, snapshot or executed counter is changed.
    view=copy.deepcopy(before);view['result']=copy.deepcopy(b);view['commands']=copy.deepcopy(after['commands'])
    view['result']['followupInstructionLimit']=1000000
    next(c for c in view['commands']if Path(c[0]).name=='caffeinate')[-2]='1000000'
    view['_qualifiedRngFollowupWindow']=2000000
    raw_fields={k:v for k,v in b.items()if k!='followupInstructionLimit'}
    assert {k:v for k,v in view['result'].items()if k!='followupInstructionLimit'}==raw_fields
    old_hook=historical_hook.pool_prefix
    assert old_hook.__module__=='compare_jsnow_pool_observation'
    historical_hook.pool_prefix=window_pool.compare_prefix
    try:
        inherited=parent.compare(inputs['parent'],view,manifest,inputs['originalHarness'])
    finally:
        historical_hook.pool_prefix=old_hook
    return dict(previous989RecordComparison=inherited,all18098PriorAPIRecordsCompared=True,
        repeated17109RecordsComparedLiterally=True,oldOneMillionCheckpointComparedLiterally=True,
        qualifiedMeasuredWindow=inputs['partialProof'],
        comparisonOnlyPolicyFields=['targetFollowupInstructions','result.followupInstructionLimit','native command followup argument'],
        comparisonUsesQualifiedPreviousHarnessReference=True,
        rawGuestStateAPIsAndExecutedCountersModified=False,wholeProgramWindowsOracle=False,gameFrameProduced=False)
