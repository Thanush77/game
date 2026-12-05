"""Strict prior API prefix for the independently qualified captured-code batch.

The historical checker receives a private *metadata* view after the actual new
preparation is verified. No actual API records, memory, samples or result are
replaced. A successful comparison does not independently prove Windows behavior.
"""
import copy
from functools import lru_cache
import check_jsnow_constructor_batch_aligned as aligned
import check_jsnow_constructor_batch_model as core
from compare_jsnow_constructor_intake import callback
import compare_jsnow_stream_vtable_progress as ancestor

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha


@lru_cache(maxsize=1)
def load_inputs():
    evidence = aligned.load_preparation()
    path = BASE / 'constructor-batch-aligned-qualified-v1/receipt.json'
    checks = read(path); core.verify_files(path.parent, checks)
    assert checks['status'] == 'SAME_CAPTURED_BYTES_REWINDOWED_AROUND_COMPLETE_INSTRUCTIONS_QUALIFIED_NOT_EXECUTED'
    assert checks['preparationReceiptSHA256'] == evidence['recipeSHA256']
    assert checks['alignmentProof'] == evidence['alignmentProof'] and len(checks['alteredEvidenceRejected']) >= 14
    context = [read(BASE / name / 'receipt.json') for name in (
        'gta-cpuid-startup-v1', 'gta-vm-forwarder-startup-v1', 'gta-allocation-helper-startup-v1',
        'gta-metadata-list-startup-v1', 'gta-second-pool-startup-v1')]
    old = evidence['before']; folder = BASE / 'gta-constructor-dependencies-startup-v1'
    source = (folder / 'OwnedStartupConsumer.c').read_text()
    assert sha(folder / 'OwnedStartupConsumer.c') == old['harnessSHA256']
    assert old['result'] == read(folder / 'reentry.stdout') and not old.get('failure')
    return dict(evidence=evidence, checksSHA256=sha(path), context=context, ancestor=ancestor.load_preparation(),
                expectedHarness=source, expectedHarnessSHA256=old['harnessSHA256'])


def prove_scope(inputs, after, manifest, source):
    evidence = inputs['evidence']; before = evidence['before']
    assert manifest == evidence['manifest']
    assert after['previousStartupReceiptSHA256'] == evidence['beforeSHA256']
    assert after['preparedReceiptSHA256'] == evidence['recipeSHA256']
    assert after['manifestSHA256'] == evidence['manifestSHA256']
    assert after['constructorBatchPreparationQualificationSHA256'] == inputs['checksSHA256']
    assert after['harnessSHA256'] == inputs['expectedHarnessSHA256'] and source == inputs['expectedHarness']
    assert after['harnessUnchanged'] is True and after['harnessUnchangedFromPrevious'] is True
    for key in ('ownerHeapWordReads','ownerPrimaryModulePath','ownerRawCommandLine','ownerSelectedExtraArguments',
                'ownerEnvironment','ownerEnvironmentUTF16Hex','ownerAnsiCodePage','explicitOwnerNlsProfile',
                'ownerCPUProfile','localInputBinding','gameSHA256','guestVMProfile','observationWindowChange',
                'stagedObservationChange','constructorIntakePlanSHA256','constructorIntakeQualificationSHA256',
                'constructorDependencyPlanSHA256'):
        assert after[key] == before[key], key
    assert (after['instructionCeiling'], after['nativeWallSeconds'], after['processDeadlineSeconds'],
            after['targetFollowupInstructions']) == (18000000000,1485,1500,1000000)
    for key in ('runtimeCSourcesUnchanged','activeCompilerUnchanged','decoderAndInstructionEmittersUnchanged',
                'candidateCompilerValidationProfileChanged','priorSupportedInstructionSemanticsPreserved',
                'cpuProfileUnchanged','originalEntryRestarted','liveByteGuardsRequired','existingEntryRootsPreserved',
                'observationLimitsUnchangedFromPrevious'):
        assert after[key] is True, key
    for key in ('compilerUnchanged','preparedDispatchUnchanged','capturedCodeWindowsUnchanged',
                'priorSupportedOperationsIdentical','guestCheckpointRestored','originalGuestInstructionsSkipped',
                'originalGamePatched','startupComplete','graphicsInitialized','gameFrameProduced','gameplayQualified',
                'phoneUsed','fps120Qualified','phone10PercentQualified','fiveHourHeatQualified'):
        assert not after[key], key
    assert after['onlyNewEntryRootsAdded'] == evidence['recipe']['onlyNewEntryRootsAdded']
    # The qualified isolated profile changes only offline validation and
    # manifest metadata. All runtime C, decoder and emitter sources are exact.
    for name, digest in before['sourceSHA256'].items():
        if name.startswith('jsnow/'):
            assert after['sourceSHA256'][name] == digest == sha(ROOT / name), name


def compare_callback_prefix(before, after, manifest):
    a, b = before['apiTrace'], after['apiTrace']
    assert len(a) == 283 and len(b) >= 283
    for trace in (a,b): callback(trace[:283], manifest)
    left, right = copy.deepcopy(a[276:283]), copy.deepcopy(b[276:283])
    for index in (1,2): right[index]['arguments'][0] = left[index]['arguments'][0]
    for index in (4,5): right[index]['raxAfter'] = left[index]['raxAfter']
    right[5]['raxBefore'] = left[5]['raxBefore']
    assert left == right, 'all other records277-through283 fields must match'


def compare(inputs, after, manifest, source):
    prove_scope(inputs, after, manifest, source)
    old = inputs['evidence']['before']; prior = inputs['ancestor']
    frozen = copy.deepcopy(after); view = copy.deepcopy(after)
    labels = dict(previousStartupReceiptSHA256=prior['beforeSHA256'],
        preparedReceiptSHA256=prior['recipeSHA256'], streamVtablePreparationReceiptSHA256=prior['recipeSHA256'],
        manifestSHA256=prior['manifestSHA256'], compilerUnchanged=True,
        onlyObservedCodeCoverageChanged=False, onlyMissingPlaceholderReplaced=[],
        onlyNewEntryRootsAdded=prior['recipe']['onlyNewEntryRootsAdded'],
        priorSupportedOperationsIdentical=True, capturedCodeWindowsUnchanged=True)
    view.update(copy.deepcopy(labels))
    assert {k:v for k,v in view.items() if k not in labels} == {k:v for k,v in after.items() if k not in labels}
    assert view['result'] == after['result'] and view['commands'] == after['commands']
    prefix = ancestor.compare_prefix(*inputs['context'],prior['before'],view,prior['manifest'])
    assert prefix['backendPrefixRecordsCompared'] == 276
    compare_callback_prefix(old['result'], after['result'], prior['manifest'])
    result = after['result']
    assert not result['interpreterInstructions'] and not result['apiTraceTruncated']
    assert result['nativeInstructions'] <= after['instructionCeiling']
    assert result['terminalImageObservation']['cpuResultAndSnapshotUnchanged'] is True
    assert result['constructorIntakeCPUResultAndSnapshotUnchanged'] is True
    assert result['constructorDependencyIntakeCPUResultAndSnapshotUnchanged'] is True
    assert after == frozen
    return dict(established276RecordPrefix=prefix, all283PriorAPIRecordsCompared=True,
        guardedBatchProof=inputs['evidence']['proof'], alignedWindowProof=inputs['evidence']['alignmentProof'],
        priorHandledRecordCount=283, currentHandledRecordCount=len(result['apiTrace']),
        nativeBudgetDelta=result['nativeInstructions']-old['result']['nativeInstructions'],
        apiDispatchDelta=result['apiCalls']-old['result']['apiCalls'],
        comparisonOnlyMetadataView=sorted(labels), rawEvidenceModified=False,
        apiRecordsSamplesAndResultChangedForAncestorCheck=False, terminalStateComparedAsEqual=False,
        windowsExecutionOracle=False, gameFrameProduced=False)
