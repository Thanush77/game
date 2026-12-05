#!/usr/bin/env python3
"""Audit 749 saved calls using retained semaphore, clock, FLS/error contracts."""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import sys
import types

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
import audit_jsnow_float_prefix_api_tail as semaphore_prior
import check_jsnow_empty_format_api_tail as thread
from audit_jsnow_known_api_tail import check as known_check, model

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
FIRST, END, SEMAPHORE_INDEX, THREAD_FIRST = 34043, 34792, 34125, 34789
COUNTS = dict(EnterCriticalSection=115, LeaveCriticalSection=115, DecodePointer=204,
              HeapSize=102, EncodePointer=204, timeGetTime=2,
              InitializeCriticalSectionAndSpinCount=2, CreateSemaphoreA=1,
              QueryPerformanceCounter=1, GetLastError=1, FlsGetValue=1, SetLastError=1)
STATUS = 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'


def segments(raw):
    for start, end in ((FIRST, SEMAPHORE_INDEX), (SEMAPHORE_INDEX + 1, THREAD_FIRST)):
        counts = dict(Counter(call['function'] for call in raw['apiTrace'][start:end]))
        assert sum(counts.values()) == end - start
        yield start, end, counts


def semaphore_history(raw, manifest):
    trace = raw['apiTrace']
    pids = [int(c['raxAfter'], 16) for c in trace if c['function'] == 'GetCurrentProcessId' and c['handled']]
    assert pids and len(set(pids)) == 1 and 0 < pids[0] <= 0xffffffff
    names = {'CreateSemaphoreA', 'CreateSemaphoreExW', 'ReleaseSemaphore',
             'WaitForSingleObject', 'WaitForSingleObjectEx', 'CloseHandle'}
    events = [(i, c) for i, c in enumerate(trace) if c['function'] in names]
    assert [i for i, _ in events] == [25737, 34014, SEMAPHORE_INDEX]
    result = []
    for serial, (index, call) in enumerate(events, 1):
        assert call['call'] == index + 1 and call['function'] == 'CreateSemaphoreA'
        assert call['ip'] == '0x1412e93bd' and len(call['arguments']) == 4
        semaphore_prior.imported(call, manifest)
        assert list(map(thread.word, call['arguments'])) == [0, 0, 32767, 0]
        handle = 0x6200000000000000 | (pids[0] << 16) | serial
        assert thread.word(call['raxAfter']) == handle
        assert call['outputBefore'] == call['outputAfter'] == thread.EMPTY
        result.append(dict(call=index + 1, processID=pids[0], creationSerial=serial,
                           handle=hex(handle), initialCount=0, maximumCount=32767,
                           implicitAccess=0x1f0003, objectOrCountMemoryCaptured=False))
    return dict(successfulCreations=3, events=result, fourArgumentABI=True,
                serialDerivedFromActualCreationHistory=True, wholeWindowsOracle=False)


def thread_contract(raw, manifest):
    trace = raw['apiTrace']
    assert [c['function'] for c in trace[THREAD_FIRST:END]] == list(thread.SPECIAL_NAMES)
    assert [c['ip'] for c in trace[THREAD_FIRST:END]] == ['0x1418087d6', '0x1418169a8', '0x14180883a']
    slots, events = thread.lifecycle(trace, manifest)
    assert trace[THREAD_FIRST - 1]['lastErrorAfterReadable']
    previous = trace[THREAD_FIRST - 1]['lastErrorAfter']
    for call in trace[THREAD_FIRST:END]:
        thread.metadata(call, trace, manifest)
        thread.special_contract(call, slots)
        assert call['lastErrorBefore'] == previous
        previous = call['lastErrorAfter']
    return dict(records=3, historicalFLSEventsReconstructed=events, liveFLSAtTail=slots,
                actualEarlierExportLookupChecked=True, lastErrorContinuityChecked=True,
                successfulFLSLastErrorZeroIsRetainedPolicy=True,
                setLastErrorRAXIsNotWindowsReturnValue=True, generalFiberSchedulingQualified=False)


def validate(raw, manifest):
    assert len(raw['apiTrace']) == END and raw['apiTraceTruncated'] is False
    assert dict(Counter(c['function'] for c in raw['apiTrace'][FIRST:END])) == COUNTS
    known = [known_check(dict(raw, apiTrace=raw['apiTrace'][:end]), manifest, start, counts)
             for start, end, counts in segments(raw)]
    return dict(records=END - FIRST, functionCounts=COUNTS, knownContractProofs=known,
                semaphoreProof=semaphore_history(raw, manifest), threadErrorProof=thread_contract(raw, manifest),
                rawEvidenceModified=False, wholeWindowsOracle=False)


def records(before, after, manifest):
    proofs = [validate(raw, manifest) for raw in (before, after)]
    assert proofs[0] == proofs[1]
    comparisons = []
    for start, end, counts in segments(before):
        _, compare = model(start, counts)
        comparisons.append(compare(dict(before, apiTrace=before['apiTrace'][:end]),
                                   dict(after, apiTrace=after['apiTrace'][:end]), manifest))
    a, b = before['apiTrace'][SEMAPHORE_INDEX], after['apiTrace'][SEMAPHORE_INDEX]
    assert set(a) == set(b)
    for key in set(a) - {'raxBefore', 'stackArgumentSlots'}:
        assert a[key] == b[key], (a['call'], key)
    required = dict(GetLastError=0, FlsGetValue=1, SetLastError=1)
    for left, right in zip(before['apiTrace'][THREAD_FIRST:END], after['apiTrace'][THREAD_FIRST:END], strict=True):
        assert set(left) == set(right) and left['function'] == right['function']
        name = left['function']
        if required[name]:
            assert thread.word(left['arguments'][0]) & 0xffffffff == thread.word(right['arguments'][0]) & 0xffffffff
        if name != 'SetLastError':
            assert left['raxAfter'] == right['raxAfter']
        for key in set(left) - {'arguments', 'raxBefore', 'raxAfter', 'stackArgumentSlots'}:
            assert left[key] == right[key], (left['call'], key)
    for index in (SEMAPHORE_INDEX, *range(THREAD_FIRST, END)):
        for left, right in zip(before['apiTrace'][index]['stackArgumentSlots'], after['apiTrace'][index]['stackArgumentSlots'], strict=True):
            assert {k: v for k, v in left.items() if k != 'value'} == {k: v for k, v in right.items() if k != 'value'}
    return dict(**proofs[0], knownRecordComparisons=comparisons, requiredArgumentsAndResultsCompared=True,
                unusedRegistersAndStackValuesNotAPIInputs=True)


def controls(raw, manifest):
    # Clone the already checked 28 corruption controls into private globals;
    # neither historical validators nor their module globals are modified.
    environment = dict(semaphore_prior.__dict__, FIRST=FIRST, END=END, SEMAPHORE_INDEX=SEMAPHORE_INDEX,
                       validate=validate, records=records)
    previous = types.FunctionType(semaphore_prior.controls.__code__, environment)
    rejected, unused = previous(raw, manifest)
    assert len(rejected) == 28
    first_tick, second_tick = [i for i in range(FIRST, END) if raw['apiTrace'][i]['function'] == 'timeGetTime']
    qpc = next(i for i in range(FIRST, END) if raw['apiTrace'][i]['function'] == 'QueryPerformanceCounter')
    cases = [
        ('tick-DWORD', first_tick, lambda c: c.update(raxAfter='0x100000000')),
        ('tick-backwards', second_tick, lambda c: c.update(raxAfter=hex((thread.word(raw['apiTrace'][first_tick]['raxAfter']) - 1) & 0xffffffff))),
        ('tick-output', first_tick, lambda c: c['outputAfter'].update(bytes=1)),
        ('counter-result', qpc, lambda c: c.update(raxAfter='0x0')),
        ('counter-backwards', qpc, lambda c: c['outputAfter'].update(hex='00' * 8)),
        ('counter-unreadable', qpc, lambda c: c['outputAfter'].update(readable=False)),
        ('get-error-result', THREAD_FIRST, lambda c: c.update(raxAfter='0x1')),
        ('get-error-DWORD', THREAD_FIRST, lambda c: c.update(raxAfter='0x100000000')),
        ('get-error-mutates', THREAD_FIRST, lambda c: c.update(lastErrorAfter=1)),
        ('FLS-target', THREAD_FIRST + 1, lambda c: c.update(target='0x76000000')),
        ('FLS-lookup-provenance', THREAD_FIRST + 1, lambda c: c.update(nativeLookupCall=34)),
        ('FLS-module', THREAD_FIRST + 1, lambda c: c.update(nativeModule='0x0')),
        ('FLS-result', THREAD_FIRST + 1, lambda c: c.update(raxAfter='0x72001008')),
        ('FLS-inactive-index', THREAD_FIRST + 1, lambda c: c['arguments'].__setitem__(0, '0x2')),
        ('FLS-error-policy', THREAD_FIRST + 1, lambda c: c.update(lastErrorAfter=1)),
        ('FLS-unreadable-error', THREAD_FIRST + 1, lambda c: c.update(lastErrorBeforeReadable=False)),
        ('FLS-allocation-history', 76, lambda c: c.update(raxAfter='0x2')),
        ('FLS-set-failure', 78, lambda c: c.update(raxAfter='0x0')),
        ('FLS-stored-value', 78, lambda c: c['arguments'].__setitem__(1, '0x72001008')),
        ('set-error-input', END - 1, lambda c: c['arguments'].__setitem__(0, '0x1')),
        ('set-error-output', END - 1, lambda c: c.update(lastErrorAfter=1)),
        ('set-error-void-policy', END - 1, lambda c: c.update(raxAfter='0x0')),
    ]
    for label, index, mutate in cases:
        bad = dict(raw, apiTrace=list(raw['apiTrace']))
        bad['apiTrace'][index] = copy.deepcopy(bad['apiTrace'][index])
        mutate(bad['apiTrace'][index])
        try:
            validate(bad, manifest)
        except (AssertionError, KeyError, ValueError, TypeError):
            rejected.append(label)
        else:
            raise AssertionError('corrupt clock/FLS/error evidence accepted: ' + label)
    triplet = copy.deepcopy(raw['apiTrace'][THREAD_FIRST:END])
    triplet[0].update(lastErrorBefore=0xfedcba98, lastErrorAfter=0xfedcba98, raxAfter='0xfedcba98')
    triplet[1].update(lastErrorBefore=0xfedcba98, lastErrorAfter=0)
    triplet[1]['arguments'][0] = '0xabcdef0000000001'
    triplet[2]['arguments'][0] = '0x12345678ffffffff'
    triplet[2]['lastErrorAfter'] = 0xffffffff
    for call in triplet:
        thread.special_contract(call, {1: dict(value=0x72001000, callback=0)})
    wrapped = dict(raw, apiTrace=list(raw['apiTrace']))
    tick = 0xfffffff0
    for i, call in enumerate(wrapped['apiTrace']):
        if call['function'] == 'timeGetTime':
            wrapped['apiTrace'][i] = dict(call, raxAfter=hex(tick & 0xffffffff))
            tick += 4
    wrap = records(raw, wrapped, manifest)
    return dict(rejectedControls=rejected, prior28ControlsReusedUnchanged=True,
                ownedUnusedSemaphoreValuesAccepted=unused,
                ownedNonzeroErrorAndDWORDArgumentsAccepted=True, ownedDWORDClockWrapAccepted=wrap)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.relative_to(BASE)
    assert not output.exists()
    capture, prior = BASE / 'gta-allocation-caller-startup-v1', BASE / 'gta-float-prefix-startup-v1'
    prepared = BASE / 'gta-observed-allocation-caller-code-v1/prepared'
    qualification = BASE / 'empty-format-api-tail-qualified-v2.json'
    sources = ('Scripts/audit_jsnow_allocation_caller_api_tail.py', 'Scripts/jsnow_allocation_caller_startup_prefix.py',
               'Scripts/audit_jsnow_float_prefix_api_tail.py', 'Scripts/jsnow_float_prefix_startup_prefix.py',
               'Scripts/audit_jsnow_known_api_tail.py', 'Scripts/check_jsnow_virtual_range_api_tail.py',
               'Scripts/compare_jsnow_pointer_encoding.py', 'Scripts/check_jsnow_empty_format_api_tail.py')
    inputs = (capture / 'receipt.json', capture / 'reentry.stdout', prior / 'receipt.json', prior / 'reentry.stdout',
              prepared / 'manifest.json', qualification, semaphore_prior.QUALIFICATION / 'receipt.json',
              BASE / 'float-prefix-api-tail-audited-v2.json')
    report = dict(status='INCOMPLETE', firstNewRecord=FIRST + 1, retainedPrefixRecords=END, records=END - FIRST,
                  functionCounts=COUNTS, captureReceiptSHA256=sha(inputs[0]), priorReceiptSHA256=sha(inputs[2]),
                  manifestSHA256=sha(prepared / 'manifest.json'),
                  sourceSHA256={name: sha(ROOT / name) for name in sources},
                  inputSHA256={str(path.relative_to(ROOT)): sha(path) for path in inputs},
                  newAPIImplemented=False, globalHistoricalModelMutated=False,
                  gameRerun=False, gameFrameProduced=False, phoneUsed=False)
    try:
        current, previous = read(inputs[0]), read(inputs[2])
        for path, receipt in ((capture, current), (prior, previous)):
            core.verify_files(path, receipt)
            assert receipt['stage'] == 'complete'
        assert current['previousStartupReceiptSHA256'] == sha(inputs[2])
        assert current['gameSHA256'] == previous['gameSHA256']
        assert current['manifestSHA256'] == report['manifestSHA256']
        raw, before, manifest = current['result'], previous['result'], read(prepared / 'manifest.json')
        assert raw == read(inputs[1]) and before == read(inputs[3]) and len(before['apiTrace']) == FIRST
        proof = read(qualification)
        core.verify_files(qualification.parent, proof)
        assert proof['status'] == 'EMPTY_FORMAT_180_ACTUAL_API_RECORDS_FLS_LIFETIME_AND_LAST_ERROR_AUDITED_NOT_GAMEPLAY'
        assert proof['ownedNonzeroDWORDUpperBitsAndFreeReuseControls']
        assert read(semaphore_prior.QUALIFICATION / 'receipt.json')['status'] == 'REACHED_CREATE_SEMAPHORE_A_ABI_COUNTS_AND_REJECTIONS_QUALIFIED_NOT_GAMEPLAY'
        canonical = core.digest(core.encoded(raw))
        report['proof'] = validate(raw, manifest)
        report['isolatedSelfComparison'] = records(raw, raw, manifest)
        report.update(controls(raw, manifest))
        from jsnow_float_prefix_startup_prefix import compare as previous_compare
        report['prior34043RecordsCompared'] = previous_compare(before, dict(raw, apiTrace=raw['apiTrace'][:FIRST]), manifest)
        assert core.digest(core.encoded(raw)) == canonical
        assert all(sha(ROOT / name) == digest for name, digest in report['inputSHA256'].items())
        assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
        report.update(status=STATUS, rawCanonicalSHA256=canonical, rawEvidenceModified=False,
                      inventoryCountsNotAnExpectedGameSequence=True, wholeWindowsOracle=False)
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], records=report['records'],
                          functionCounts=COUNTS, rejections=len(report['rejectedControls']))))


if __name__ == '__main__':
    main()
