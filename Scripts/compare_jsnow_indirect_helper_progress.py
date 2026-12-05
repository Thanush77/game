"""Bind exact reached helper coverage and retain all 26,388 earlier API records."""
import check_jsnow_constructor_batch_model as core
import compare_jsnow_next_pool_init_progress as parent
from check_jsnow_indirect_helper_api_tail import records

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
CAPTURE = BASE/'gta-next-pool-init-startup-v1'
FOLDER = BASE/'gta-indirect-helper-code-v1'


def load_inputs():
    before = read(CAPTURE/'receipt.json'); core.verify_files(CAPTURE, before)
    assert before['status'] == 'ORIGINAL_GTA_NEXT_POOL_INIT_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert before['comparison']['all25798PriorAPIRecordsCompared'] and len(before['result']['apiTrace']) == 26388
    recipe = read(FOLDER/'receipt.json'); core.verify_files(FOLDER, recipe)
    qp = BASE/'indirect-helper-qualified-v3/receipt.json'; q = read(qp); core.verify_files(qp.parent, q)
    assert q['status'] == 'MATCHED_INDIRECT_HELPER_NULL_BRANCH_AND_HANDOFF_WITH_GUARDS_QUALIFIED_NOT_GAMEPLAY'
    assert q['preparationReceiptSHA256'] == sha(FOLDER/'receipt.json') and len(q['alteredEvidenceRejected']) == 10
    assert len(q['functionalChecks']) == len(q['checks']) == 2
    tp = BASE/'indirect-helper-api-tail-qualified-v1/receipt.json'; t = read(tp); core.verify_files(tp.parent, t)
    assert t['status'] == 'INDIRECT_HELPER_PREFIX_590_API_RECORDS_QUALIFIED_NOT_GAMEPLAY'
    assert t['captureReceiptSHA256'] == sha(CAPTURE/'receipt.json') and t['totalPriorRecords'] == 26388
    assert len(t['alteredEvidenceRejected']) == 13
    inherited = parent.load_inputs(); manifest = read(FOLDER/'prepared/manifest.json')
    for k in ('sourceSHA256', 'binaryAssets', 'offlineCompilerExtension'): assert manifest[k] == inherited['manifest'][k]
    assert recipe['captureReceiptSHA256'] == sha(CAPTURE/'receipt.json')
    records(before['result'], before['result'], inherited['manifest'])
    return dict(before=before, beforeSHA256=sha(CAPTURE/'receipt.json'), manifest=manifest,
        recipe=recipe, recipeSHA256=sha(FOLDER/'receipt.json'), manifestSHA256=sha(FOLDER/'prepared/manifest.json'),
        qualification=q, qualificationSHA256=sha(qp), proof=q['proof'], apiTailQualificationSHA256=sha(tp),
        reconciliationSHA256=sha(CAPTURE/'receipt.json'), parent=inherited)


def compare(inputs, after, manifest, source):
    before = inputs['before']; a, b = before['result'], after['result']
    assert manifest == inputs['manifest'] and source == (CAPTURE/'OwnedStartupConsumer.c').read_text()
    assert after['harnessSHA256'] == before['harnessSHA256'] and after['harnessUnchanged'] is True
    assert after['preparedReceiptSHA256'] == inputs['recipeSHA256'] and after['manifestSHA256'] == inputs['manifestSHA256']
    assert after['previousStartupReceiptSHA256'] == inputs['beforeSHA256']
    assert after['indirectHelperQualificationSHA256'] == inputs['qualificationSHA256']
    assert after['indirectHelperPreparationProof'] == inputs['proof']
    assert after['apiTailQualificationSHA256'] == inputs['apiTailQualificationSHA256']
    assert after['onlyMissingPlaceholderReplaced'] == inputs['recipe']['replacedLiveCoverageStops']
    assert after['onlyNewOperationRVAs'] == inputs['recipe']['onlyNewOperationRVAs'] and after['onlyNewEntryRootsAdded'] == []
    assert not after['activeRuntimeChanged'] and after['runtimeCSourcesUnchanged']
    for k in ('instructionCeiling', 'nativeWallSeconds', 'processDeadlineSeconds', 'targetFollowupInstructions',
              'ownerCPUProfile', 'localInputBinding', 'compiledRuntimeSourceSHA256', 'compiledObserverSourceSHA256',
              'candidateStageHeaderSHA256', 'guestVMProfile', 'codeBandObserverQualificationSHA256'):
        assert after[k] == before[k], k
    assert after['originalGuestInstructionsSkipped'] == 0 and not after['guestCheckpointRestored'] and after['originalEntryRestarted']
    assert not after['originalGamePatched'] and after['liveByteGuardsRequired']
    assert b['nativeInstructions'] >= a['nativeInstructions'] and len(b['apiTrace']) >= 26388
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    tail = records(a, b, inputs['parent']['manifest'])
    # Preparation metadata view only. Retain and compare the untouched raw state,
    # API records, snapshots and separately validated post-stop observation band.
    view = dict(before, startedUTC=after['startedUTC'], finishedUTC=after['finishedUTC'], result=b, commands=after['commands'])
    inherited = parent.compare(inputs['parent'], view, inputs['parent']['manifest'], source)
    return dict(all26388PriorAPIRecordsCompared=True, earlier25798Comparison=inherited, next590SignatureComparison=tail,
        newPreparationProof=inputs['proof'], priorPreparationMetadataViewDisclosed=True,
        rawGuestStateOrAPIRecordsChanged=False, wholeProgramWindowsOracle=False, gameFrameProduced=False)
