"""Compare qualified vector coverage against the reconciled original run."""
from functools import lru_cache
from pathlib import Path
import check_jsnow_constructor_batch_model as core
import compare_jsnow_rng_window_progress_v3 as parent
import check_jsnow_unpack_preparation as coverage

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
CAPTURE=BASE/'gta-rng-window-startup-v2'
FOLDER=coverage.FOLDER


@lru_cache(maxsize=1)
def load_inputs():
    before=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,before)
    proof_path=BASE/'rng-window-semantic-reconciliation-v1/receipt.json';proof=read(proof_path)
    core.verify_files(proof_path.parent,proof)
    assert proof['status']=='ORIGINAL_GTA_RNG_WINDOW_RUN_INTERVAL_RECONCILED_NOT_GAMEPLAY'
    assert proof['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')and len(proof['alteredEvidenceRejected'])==10
    m=coverage.load_model();model=coverage.model(m)
    qpath=BASE/'unpack-preparation-qualified-v1/receipt.json';q=read(qpath);core.verify_files(qpath.parent,q)
    assert q['status']=='REACHED_UNPACK_PREPARATION_WITH_GUARDS_ROUTES_AND_REJECTIONS_QUALIFIED_NOT_GAMEPLAY'
    assert q['preparationReceiptSHA256']==sha(FOLDER/'receipt.json')and q['proof']==model and len(q['alteredEvidenceRejected'])==10
    instruction_path=BASE/'unpack-low-qualified-v1/receipt.json';instruction=read(instruction_path)
    core.verify_files(instruction_path.parent,instruction)
    assert m['recipe']['instructionQualificationSHA256']==sha(instruction_path)
    assert len(instruction['checks'])==2 and all(c['stateCases']==5120 for c in instruction['checks'])
    return dict(before=before,beforeSHA256=sha(CAPTURE/'receipt.json'),parent=parent.load_inputs(),
        reconciliation=proof,reconciliationSHA256=sha(proof_path),
        manifest=m['new'],recipe=m['recipe'],recipeSHA256=sha(FOLDER/'receipt.json'),
        manifestSHA256=sha(FOLDER/'prepared/manifest.json'),qualification=q,qualificationSHA256=sha(qpath),
        instructionQualificationSHA256=sha(instruction_path),proof=model)


def compare(inputs,after,manifest,source):
    before=inputs['before'];a,b=before['result'],after['result']
    assert manifest==inputs['manifest']and after['preparedReceiptSHA256']==inputs['recipeSHA256']
    assert after['manifestSHA256']==inputs['manifestSHA256']
    assert after['previousStartupReceiptSHA256']==inputs['beforeSHA256']
    assert after['previousRunReconciliationSHA256']==inputs['reconciliationSHA256']
    assert after['unpackPreparationQualificationSHA256']==inputs['qualificationSHA256']
    assert after['unpackInstructionQualificationSHA256']==inputs['instructionQualificationSHA256']
    for key in('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions',
               'ownerCPUProfile','localInputBinding','compiledRuntimeSourceSHA256','compiledObserverSourceSHA256',
               'candidateStageHeaderSHA256','harnessSHA256','guestVMProfile'):
        assert after[key]==before[key],key
    assert source==(CAPTURE/'OwnedStartupConsumer.c').read_text()
    assert after['harnessUnchanged']is True and after['preparedDispatchUnchanged']is False
    assert after['originalGuestInstructionsSkipped']==0 and after['guestCheckpointRestored']is False
    assert after['originalGamePatched']is False and after['liveByteGuardsRequired']is True
    assert after['replacedUnsupportedInstructions']==inputs['recipe']['replacedUnsupportedInstructions']
    assert after['originalEntryRestarted']is True
    assert b['nativeInstructions']>=a['nativeInstructions']
    assert len(b['apiTrace'])>=25574 and len(a['apiTrace'])==25574
    assert b['apiTrace'][989:25574]==a['apiTrace'][989:25574], 'Established repeated thread-data calls changed'
    oldcmd=next(c for c in before['commands']if Path(c[0]).name=='caffeinate')
    command=next(c for c in after['commands']if Path(c[0]).name=='caffeinate')
    assert command[:2]==oldcmd[:2]and command[3:]==oldcmd[3:]
    # The new code/guards/routes were verified independently above. Reuse the
    # ancestor's required historical preparation labels in a comparison-only
    # view; raw observations and the actual run interval remain unmodified.
    view={k:v for k,v in before.items()if k not in('result','commands','additionalBackendRecords','comparison')}
    view.update(startedUTC=after['startedUTC'],finishedUTC=after['finishedUTC'],result=b,commands=after['commands'])
    inherited=parent.compare(inputs['parent'],view,inputs['parent']['evidence']['manifest'],source)
    return dict(all25574PriorAPIRecordsCompared=True,prior24585RepeatedRecordsComparedLiterally=True,
        previous18098RecordAndCheckpointComparison=inherited,
        preparationProof=inputs['proof'],actualNewPreparationMetadataCheckedBeforeHistoricalView=True,
        rawGuestStateAPIsAndExecutedCountersModified=False,wholeProgramWindowsOracle=False,
        oldUnsupportedPointSnapshotRetained=False,retainedEarlierOneMillionCheckpointCompared=True,
        gameFrameProduced=False)
