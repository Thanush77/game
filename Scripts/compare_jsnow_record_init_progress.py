"""Bind the reached record preparation and retain the full earlier API oracle."""
import check_jsnow_constructor_batch_model as core
import compare_jsnow_pool_init_progress as parent

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
CAPTURE=BASE/'gta-pool-init-startup-v1'
FOLDER=BASE/'gta-record-init-code-v1'


def load_inputs():
    before=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,before)
    assert before['status']=='ORIGINAL_GTA_POOL_INIT_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert before['comparison']['all25793PriorAPIRecordsCompared']
    recipe=read(FOLDER/'receipt.json');core.verify_files(FOLDER,recipe)
    qpath=BASE/'record-init-qualified-v1/receipt.json';q=read(qpath);core.verify_files(qpath.parent,q)
    assert q['status']=='MATCHED_RECORD_CODE_AND_CLOSED_SLOT_LOOP_WITH_GUARDS_QUALIFIED_NOT_GAMEPLAY'
    assert q['preparationReceiptSHA256']==sha(FOLDER/'receipt.json') and len(q['alteredEvidenceRejected'])==10
    assert len(q['functionalChecks'])==2 and len(q['checks'])==2
    manifest=read(FOLDER/'prepared/manifest.json')
    old=read(BASE/'gta-pool-init-code-v1/prepared/manifest.json')
    assert manifest['sourceSHA256']==old['sourceSHA256'] and manifest['binaryAssets']==old['binaryAssets']
    assert manifest['offlineCompilerExtension']==old['offlineCompilerExtension']
    assert before['manifestSHA256']==sha(BASE/'gta-pool-init-code-v1/prepared/manifest.json')
    inherited=parent.load_inputs()
    assert before['apiTailQualificationSHA256']==inherited['apiTailQualificationSHA256']
    return dict(before=before,beforeSHA256=sha(CAPTURE/'receipt.json'),manifest=manifest,oldManifest=old,
        recipe=recipe,recipeSHA256=sha(FOLDER/'receipt.json'),manifestSHA256=sha(FOLDER/'prepared/manifest.json'),
        qualification=q,qualificationSHA256=sha(qpath),proof=q['proof'],
        apiTailQualificationSHA256=inherited['apiTailQualificationSHA256'],
        reconciliationSHA256=sha(CAPTURE/'receipt.json'),parent=inherited)


def compare(inputs,after,manifest,source):
    before=inputs['before'];a,b=before['result'],after['result']
    assert manifest==inputs['manifest'] and after['preparedReceiptSHA256']==inputs['recipeSHA256']
    assert after['manifestSHA256']==inputs['manifestSHA256'] and after['previousStartupReceiptSHA256']==inputs['beforeSHA256']
    assert after['recordInitQualificationSHA256']==inputs['qualificationSHA256'] and after['recordInitPreparationProof']==inputs['proof']
    assert after['apiTailQualificationSHA256']==inputs['apiTailQualificationSHA256']
    assert after['onlyMissingPlaceholderReplaced']==inputs['recipe']['replacedLiveCoverageStops']
    assert after['runtimeCSourcesUnchanged'] is True and after['activeRuntimeChanged'] is False
    for k in ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions','ownerCPUProfile',
              'localInputBinding','compiledRuntimeSourceSHA256','compiledObserverSourceSHA256','candidateStageHeaderSHA256','harnessSHA256','guestVMProfile'):
        assert after[k]==before[k],k
    assert source==(CAPTURE/'OwnedStartupConsumer.c').read_text() and after['harnessUnchanged']
    assert after['originalGuestInstructionsSkipped']==0 and not after['guestCheckpointRestored'] and after['originalEntryRestarted']
    assert after['originalGamePatched'] is False and after['liveByteGuardsRequired']
    assert b['nativeInstructions']>=a['nativeInstructions'] and len(b['apiTrace'])>=25793
    # Only preparation metadata is viewed at the preceding gate. Raw new guest
    # state/API records remain unchanged; the complete inherited oracle runs.
    view=dict(before,startedUTC=after['startedUTC'],finishedUTC=after['finishedUTC'],result=b,commands=after['commands'])
    inherited=parent.compare(inputs['parent'],view,inputs['parent']['manifest'],source)
    return dict(all25793PriorAPIRecordsCompared=True,earlier25793Comparison=inherited,
        newPreparationProof=inputs['proof'],priorPreparationMetadataViewDisclosed=True,
        rawGuestStateOrAPIRecordsChanged=False,wholeProgramWindowsOracle=False,gameFrameProduced=False)
