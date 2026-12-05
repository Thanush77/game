"""Retain the prior original execution and audit the three new real CS calls."""
import check_jsnow_constructor_batch_model as core
import compare_jsnow_code_band_progress as parent
from check_jsnow_next_pool_api_tail import records
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
CAPTURE=BASE/'gta-code-band-startup-v1'
FOLDER=BASE/'gta-next-pool-init-code-v1'


def load_inputs():
    before=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,before)
    assert before['status']=='ORIGINAL_GTA_CODE_BAND_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert before['comparison']['all25795PriorAPIRecordsCompared']
    assert len(before['result']['apiTrace'])==25798
    recipe=read(FOLDER/'receipt.json');core.verify_files(FOLDER,recipe)
    qp=BASE/'next-pool-init-qualified-v1/receipt.json';q=read(qp);core.verify_files(qp.parent,q)
    assert q['status']=='MATCHED_NEXT_POOL_CODE_AND_CLOSED_INDEX_LOOP_WITH_GUARDS_QUALIFIED_NOT_GAMEPLAY'
    assert q['preparationReceiptSHA256']==sha(FOLDER/'receipt.json')and len(q['alteredEvidenceRejected'])==10
    assert len(q['functionalChecks'])==len(q['checks'])==2
    tp=BASE/'next-pool-api-tail-qualified-v1/receipt.json';t=read(tp);core.verify_files(tp.parent,t)
    assert t['status']=='NEXT_POOL_PREFIX_NEW_CRITICAL_SECTION_RECORDS_QUALIFIED_NOT_GAMEPLAY'
    assert t['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')and t['totalPriorRecords']==25798 and len(t['alteredEvidenceRejected'])==10
    inherited=parent.load_inputs();manifest=read(FOLDER/'prepared/manifest.json')
    for key in ('sourceSHA256','binaryAssets','offlineCompilerExtension'):assert manifest[key]==inherited['manifest'][key]
    assert recipe['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')
    records(before['result']['apiTrace'][25795:],before['result']['apiTrace'][25795:],inherited['manifest'])
    return dict(before=before,beforeSHA256=sha(CAPTURE/'receipt.json'),manifest=manifest,
        recipe=recipe,recipeSHA256=sha(FOLDER/'receipt.json'),manifestSHA256=sha(FOLDER/'prepared/manifest.json'),
        qualification=q,qualificationSHA256=sha(qp),proof=q['proof'],
        apiTailQualificationSHA256=sha(tp),reconciliationSHA256=sha(CAPTURE/'receipt.json'),parent=inherited)


def compare(inputs,after,manifest,source):
    before=inputs['before'];a,b=before['result'],after['result']
    assert manifest==inputs['manifest']and source==(CAPTURE/'OwnedStartupConsumer.c').read_text()
    assert after['harnessSHA256']==before['harnessSHA256']and after['harnessUnchanged']is True
    assert after['preparedReceiptSHA256']==inputs['recipeSHA256']and after['manifestSHA256']==inputs['manifestSHA256']
    assert after['previousStartupReceiptSHA256']==inputs['beforeSHA256']
    assert after['nextPoolInitQualificationSHA256']==inputs['qualificationSHA256']and after['nextPoolInitPreparationProof']==inputs['proof']
    assert after['apiTailQualificationSHA256']==inputs['apiTailQualificationSHA256']
    assert after['onlyMissingPlaceholderReplaced']==inputs['recipe']['replacedLiveCoverageStops']
    assert after['onlyNewOperationRVAs']==inputs['recipe']['onlyNewOperationRVAs']and after['onlyNewEntryRootsAdded']==[]
    assert not after['activeRuntimeChanged']and after['runtimeCSourcesUnchanged']
    for k in ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions','ownerCPUProfile','localInputBinding',
              'compiledRuntimeSourceSHA256','compiledObserverSourceSHA256','candidateStageHeaderSHA256','guestVMProfile','codeBandObserverQualificationSHA256'):
        assert after[k]==before[k],k
    assert after['originalGuestInstructionsSkipped']==0 and not after['guestCheckpointRestored']and after['originalEntryRestarted']
    assert not after['originalGamePatched']and after['liveByteGuardsRequired']
    assert b['nativeInstructions']>=a['nativeInstructions']and len(b['apiTrace'])>=25798
    assert not b['interpreterInstructions']and not b['apiTraceTruncated']and not b['observationWallLimitReached']
    tail=records(a['apiTrace'][25795:25798],b['apiTrace'][25795:25798],inputs['parent']['manifest'])
    # Prior preparation metadata view only. Raw execution/API/snapshots, including
    # the separately checked post-stop band, are passed without alteration.
    view=dict(before,startedUTC=after['startedUTC'],finishedUTC=after['finishedUTC'],result=b,commands=after['commands'])
    inherited=parent.compare(inputs['parent'],view,inputs['parent']['manifest'],source)
    return dict(all25798PriorAPIRecordsCompared=True,earlier25795Comparison=inherited,nextThreeSignatureComparison=tail,
        newPreparationProof=inputs['proof'],priorPreparationMetadataViewDisclosed=True,
        rawGuestStateOrAPIRecordsChanged=False,wholeProgramWindowsOracle=False,gameFrameProduced=False)
