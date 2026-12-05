"""Compare an observation-only replay, retaining the established GTA boundary.

The only metadata view used by the historical prefix checker describes its
already-proven two-root preparation. No API, sample or result is changed for
that check. Terminal clock/opaque fields are conditioned only after checking
their per-run relationships. New unreadable reads remain explicit denials.
"""
import copy
import hashlib
import json
from pathlib import Path

from build_jsnow_constructor_observer import derive
from compare_jsnow_stream_vtable_progress import compare_prefix, load_preparation
from compare_jsnow_pointer_encoding import rol17
from jsnow_btr_provenance import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
VIEW_KEYS = ('previousStartupReceiptSHA256', 'preparedDispatchUnchanged', 'onlyNewEntryRootsAdded')


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_inputs():
    prior = BASE / 'gta-stream-vtable-startup-v1'
    plan_path = BASE / 'constructor-bulk-intake-plan-v1.json'
    qualification_path = BASE / 'constructor-intake-qualified-v1/receipt.json'
    old, plan, qualification = map(read, (prior / 'receipt.json', plan_path, qualification_path))
    for folder, record in ((prior, old), (BASE, plan), (qualification_path.parent, qualification)):
        verify(folder, record)
    assert old['status'] == 'ORIGINAL_GTA_STREAM_VTABLE_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert old['result'] == read(prior / 'reentry.stdout') and not old.get('failure')
    assert qualification['status'] == 'BOUNDED_CONSTRUCTOR_BATCH_READS_PRESERVE_REAL_CORE_STATE_AND_DENIALS_NOT_GAMEPLAY'
    assert len(qualification['checks']) == 2
    assert all(c['wholeCpuResultAndSnapshotUnchanged'] and c['ownedBatchCases'] == 9
               and c['rejectedInvalidBatchPolicies'] == 5 for c in qualification['checks'])
    assert plan['manifestSHA256'] == old['manifestSHA256']
    assert plan['preparationReceiptSHA256'] == old['preparedReceiptSHA256']
    assert plan['originalGameSHA256'] == old['gameSHA256']
    evidence = load_preparation()
    context = [read(BASE / name / 'receipt.json') for name in (
        'gta-cpuid-startup-v1', 'gta-vm-forwarder-startup-v1', 'gta-allocation-helper-startup-v1',
        'gta-metadata-list-startup-v1', 'gta-second-pool-startup-v1')]
    source = (prior / 'OwnedStartupConsumer.c').read_text()
    assert sha(prior / 'OwnedStartupConsumer.c') == old['harnessSHA256']
    derived = derive(source, plan, sha(plan_path))
    return dict(before=old, beforeSHA256=sha(prior / 'receipt.json'), plan=plan,
        planSHA256=sha(plan_path), qualificationSHA256=sha(qualification_path),
        headerSHA256=sha(ROOT / 'Tests/PreparedConstructorIntake.h'),
        expectedHarness=derived, expectedHarnessSHA256=hashlib.sha256(derived.encode()).hexdigest(),
        evidence=evidence, context=context)


def prove_harness(inputs, after, source):
    old = inputs['before']
    assert source == inputs['expectedHarness']
    assert after['harnessSHA256'] == hashlib.sha256(source.encode()).hexdigest()
    assert after['harnessSHA256'] == inputs['expectedHarnessSHA256']
    assert after['harnessUnchanged'] is False and after['harnessUnchangedFromPrevious'] is False
    assert after['harnessChange'] == dict(kind='qualified-post-stop-read-only-constructor-intake',
        previousHarnessSHA256=old['harnessSHA256'], planSHA256=inputs['planSHA256'],
        headerSHA256=inputs['headerSHA256'], existing76TerminalReadsPreserved=True,
        insideExistingFullCPUResultSnapshotCheck=True)
    assert after['constructorIntakePlanSHA256'] == inputs['planSHA256']
    assert after['constructorIntakeQualificationSHA256'] == inputs['qualificationSHA256']
    assert after['previousStartupReceiptSHA256'] == inputs['beforeSHA256']
    for key in ('preparedReceiptSHA256', 'streamVtablePreparationReceiptSHA256', 'manifestSHA256',
                'guestVMProfile', 'ownerCPUProfile', 'gameSHA256', 'localInputBinding',
                'observationWindowChange', 'stagedObservationChange',
                'ownerHeapWordReads', 'ownerPrimaryModulePath', 'ownerRawCommandLine',
                'ownerSelectedExtraArguments', 'ownerEnvironment', 'ownerEnvironmentUTF16Hex',
                'ownerAnsiCodePage', 'explicitOwnerNlsProfile'):
        assert after[key] == old[key], key
    assert (after['instructionCeiling'], after['nativeWallSeconds'], after['processDeadlineSeconds'],
            after['targetFollowupInstructions']) == (18000000000, 1485, 1500, 1000000)
    for key in ('runtimeCSourcesUnchanged', 'compilerUnchanged', 'cpuProfileUnchanged',
                'originalEntryRestarted', 'preparedDispatchUnchanged', 'liveByteGuardsRequired',
                'priorSupportedOperationsIdentical', 'capturedCodeWindowsUnchanged',
                'existingEntryRootsPreserved', 'observationLimitsUnchangedFromPrevious'):
        assert after[key] is True, key
    assert after['onlyNewEntryRootsAdded'] == after['onlyMissingPlaceholderReplaced'] == []
    for key in ('guestCheckpointRestored', 'originalGuestInstructionsSkipped', 'originalGamePatched',
                'onlyObservedCodeCoverageChanged', 'startupComplete', 'graphicsInitialized',
                'gameFrameProduced', 'gameplayQualified', 'phoneUsed', 'fps120Qualified',
                'phone10PercentQualified', 'fiveHourHeatQualified'):
        assert not after[key], key


def callback(records, manifest):
    assert len(records) == 283
    calls = records[276:]
    expected = ['EnterCriticalSection', 'DecodePointer', 'DecodePointer', 'HeapSize',
                'EncodePointer', 'EncodePointer', 'LeaveCriticalSection']
    seed = int(records[30]['raxAfter'], 16)
    for index, (call, name) in enumerate(zip(calls, expected, strict=True)):
        assert call['call'] == 277 + index and call['function'] == name and call['handled'] == 1
        op = manifest['operations'][str(int(call['ip'], 16) - 0x140000000)]
        assert op['bytes'] == op['guardExpectedBytes']
        assert manifest['imports'][str(op['importSlot'])]['name'] == name
        assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
        assert call['lastErrorBefore'] == call['lastErrorAfter'] == 0
    assert calls[0]['arguments'][0] == calls[6]['arguments'][0] == '0x142f76700'
    for index, pointer in ((1, 0x72002260), (2, 0x72002290)):
        assert int(calls[index]['arguments'][0], 16) == seed ^ rol17(pointer)
        assert int(calls[index]['raxAfter'], 16) == pointer
        assert calls[index]['raxBefore'] == calls[index - 1]['raxAfter']
    assert calls[3]['arguments'][:3] == ['0x600000000010', '0x0', '0x72002260']
    assert calls[3]['raxAfter'] == '0x100'
    for index, pointer in ((4, 0x141998b60), (5, 0x72002298)):
        assert int(calls[index]['arguments'][0], 16) == pointer
        assert int(calls[index]['raxAfter'], 16) == seed ^ rol17(pointer)
    assert calls[5]['raxBefore'] == calls[4]['raxAfter']


def condition_clock(sample, trace, prior_sample):
    memory, old_memory = sample['stackMemory'], prior_sample['stackMemory']
    clock = trace[28]['outputAfter']
    assert trace[28]['function'] == 'QueryPerformanceCounter'
    assert clock['address'] == '0x7000ffc0' and clock['bytes'] == 8 and clock['readable']
    assert memory['readable'] and old_memory['readable']
    raw, old = bytearray.fromhex(memory['hex']), bytes.fromhex(old_memory['hex'])
    assert len(raw) == memory['bytes'] and len(old) == old_memory['bytes']
    offset, old_offset = 0x7000ffc0 - int(memory['address'], 16), 0x7000ffc0 - int(old_memory['address'], 16)
    assert 0 <= offset <= len(raw) - 8 and 0 <= old_offset <= len(old) - 8
    assert raw[offset:offset + 8] == bytes.fromhex(clock['hex'])
    raw[offset:offset + 8] = old[old_offset:old_offset + 8]
    memory['hex'] = raw.hex()


def validate_reads(plan, result):
    assert result['constructorIntakeCPUResultAndSnapshotUnchanged'] is True
    captured = result['constructorIntakeAtStop']
    assert captured['requestCount'] == plan['proposedReadOnlyCaptureRequests'] == 116
    assert captured['requestedBytes'] == plan['proposedReadOnlyCaptureBytes'] == 475136
    assert len(captured['windows']) == len(plan['captureRequests'])
    readable, denied = 0, []
    prior = result['terminalImageObservation']['windows']
    for number, (request, capture) in enumerate(zip(plan['captureRequests'], captured['windows'], strict=True)):
        window = capture['window']
        assert set(capture) == {'requestAdmitted', 'window'}
        assert set(window) == {'address', 'bytes', 'readable', 'hex'}
        assert type(capture['requestAdmitted']) is bool and type(window['readable']) is bool
        assert window['address'] == request['address'] and window['bytes'] == request['bytes'] == 4096
        raw = bytes.fromhex(window['hex'])
        if not capture['requestAdmitted'] or not window['readable']:
            assert not raw and not window['readable']
            denied.append(number)
            continue
        assert len(raw) == 4096
        readable += 1
        start, end = int(window['address'], 16), int(window['address'], 16) + len(raw)
        # New reads are independent copies of the same checked image memory.
        # Every available overlap must agree, including the actual target/table.
        for observed in prior:
            other = observed['window']
            if not observed['requestAdmitted'] or not other['readable']:
                continue
            other_start, data = int(other['address'], 16), bytes.fromhex(other['hex'])
            lo, hi = max(start, other_start), min(end, other_start + len(data))
            if lo < hi:
                assert raw[lo - start:hi - start] == data[lo - other_start:hi - other_start]
    return dict(readableRequests=readable, deniedRequestIndices=denied,
        capturedBytes=readable * 4096, requestedBytes=475136,
        existingImageOverlapsCompared=True, deniedReadsNotReplaced=True)


def compare(inputs, after, source):
    prove_harness(inputs, after, source)
    old, evidence = inputs['before'], inputs['evidence']
    raw_snapshot = copy.deepcopy(after)
    view = copy.deepcopy(after)
    view.update(previousStartupReceiptSHA256=evidence['beforeSHA256'], preparedDispatchUnchanged=False,
                onlyNewEntryRootsAdded=copy.deepcopy(evidence['recipe']['onlyNewEntryRootsAdded']))
    assert {k: v for k, v in view.items() if k not in VIEW_KEYS} == {
        k: v for k, v in after.items() if k not in VIEW_KEYS}
    assert view['result'] == after['result'] and view['commands'] == after['commands']
    prefix = compare_prefix(*inputs['context'], evidence['before'], view, evidence['manifest'])
    assert prefix['backendPrefixRecordsCompared'] == 276
    a, b = old['result'], after['result']
    assert (b['status'], b['nativeInstructions'], b['apiCalls'], len(b['apiTrace']),
            b['resumeAddress'], b['stopTarget']) == (6, 14501974166, 286, 283, '0x141804ff2', '0x14194dfc0')
    for record in (a, b):
        assert not record['interpreterInstructions'] and not record['apiTraceTruncated']
        assert not record['observationWallLimitReached'] and not record['exited']
        callback(record['apiTrace'], evidence['manifest'])
        assert record['terminalImageObservation']['cpuResultAndSnapshotUnchanged']
        assert record['sliceSamples'][-1]['instructions'] == record['nativeInstructions']
        assert record['sliceSamples'][-1]['ip'] == record['resumeAddress']
    left, right = copy.deepcopy(a['apiTrace'][276:]), copy.deepcopy(b['apiTrace'][276:])
    for index in (1, 2):
        right[index]['arguments'][0] = left[index]['arguments'][0]
    for index in (4, 5):
        right[index]['raxAfter'] = left[index]['raxAfter']
    right[5]['raxBefore'] = left[5]['raxBefore']
    assert left == right
    for left, right in ((a['sliceSamples'][-1], b['sliceSamples'][-1]),
                        (a['finalCodeObservation'], b['finalCodeObservation'])):
        left, right = copy.deepcopy(left), copy.deepcopy(right)
        condition_clock(left, a['apiTrace'], left)
        condition_clock(right, b['apiTrace'], left)
        assert left == right, 'terminal registers/flags/XMM/stack/probes'
    special = {'apiTrace', 'sliceSamples', 'finalCodeObservation', 'textCookieWitnessesAtStop',
               'constructorIntakeAtStop', 'constructorIntakeCPUResultAndSnapshotUnchanged',
               'constructorIntakePlanSHA256'}
    assert {k: v for k, v in a.items() if k not in special} == {
        k: v for k, v in b.items() if k not in special}, 'preserved scalar and all prior terminal observations'
    # The prefix checker proves each run's actual global against clock arithmetic.
    cells_left, cells_right = copy.deepcopy(a['textCookieWitnessesAtStop']), copy.deepcopy(b['textCookieWitnessesAtStop'])
    assert len(cells_left) == len(cells_right) == 3
    assert cells_left[0]['address'] == cells_right[0]['address'] == '0x141e7d680'
    cells_right[0]['hex'] = cells_left[0]['hex']
    assert cells_left == cells_right
    assert b['constructorIntakePlanSHA256'] == inputs['planSHA256']
    reads = validate_reads(inputs['plan'], b)
    assert after == raw_snapshot
    return dict(established276RecordPrefix=prefix, all283APIRecordsCompared=True,
        originalBoundaryAndNativeCountPreserved=True, nativeBudgetDelta=0, apiDispatchDelta=0,
        allTerminalRegistersFlagsXMMStackAndPriorCapturesCompared=True,
        terminalClockWordVerifiedFromActualCall29=True, constructorReads=reads,
        comparisonOnlyScopeLabels=list(VIEW_KEYS), apiRecordsAndSamplesChangedForAncestorCheck=False,
        allIntermediateSamplesIndependentlyCompared=False, rawEvidenceModified=False,
        newOriginalExecutionProgress=False, windowsExecutionOracle=False, gameFrameProduced=False)
