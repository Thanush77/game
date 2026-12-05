#!/usr/bin/env python3
"""Audit the saved 273-row float-prefix tail, including its second semaphore.

Reuse existing typed contracts on either side of the unprojected semaphore row.
The semaphore result is derived from its qualified ABI and actual creation
history, not admitted solely because its function name was observed.
"""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path

import check_jsnow_constructor_batch_model as core
from audit_jsnow_known_api_tail import check as known_check, model

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
FIRST, END, SEMAPHORE_INDEX = 33770, 34043, 34014
COUNTS = dict(EnterCriticalSection=40, DecodePointer=76, HeapSize=38, EncodePointer=76,
              LeaveCriticalSection=40, InitializeCriticalSectionAndSpinCount=2, CreateSemaphoreA=1)
STATUS = 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
EMPTY = dict(address='0x0', bytes=0, readable=False, hex='')
QUALIFICATION = BASE / 'semaphore-a-qualified-v3'


def imported(call, manifest):
    assert call['handled'] == 1 and call['library'] == 'kernel32.dll' and call['nameSource'] == 'import'
    assert call['nativeLookupCall'] == 0 and call['nativeModule'] == '0x0'
    operation = manifest['operations'][str(int(call['ip'], 16) - 0x140000000)]
    assert operation['bytes'] == operation['guardExpectedBytes']
    entry = manifest['imports'][str(operation['importSlot'])]
    assert (entry['library'], entry['name']) == (call['library'], call['function'])
    assert int(call['target'], 16) == 0x7fff00000000 + entry['function']
    assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
    assert call['lastErrorBefore'] == call['lastErrorAfter'] == 0
    assert [slot['position'] for slot in call['stackArgumentSlots']] == [5, 6]
    for slot in call['stackArgumentSlots']:
        assert slot['readable'] and not slot['overflow']
        assert int(slot['address'], 16) == int(call['stackPointer'], 16) + slot['position'] * 8


def semaphore_history(raw, manifest):
    trace = raw['apiTrace'][:END]
    processes = [int(call['raxAfter'], 16) for call in trace
                 if call['function'] == 'GetCurrentProcessId' and call['handled'] == 1]
    assert processes and len(set(processes)) == 1 and 0 < processes[0] <= 0xffffffff
    process = processes[0]
    operations = {'CreateSemaphoreA', 'CreateSemaphoreExW', 'ReleaseSemaphore',
                  'WaitForSingleObject', 'WaitForSingleObjectEx', 'CloseHandle'}
    events = [(index, call) for index, call in enumerate(trace) if call['function'] in operations]
    # This exact observed profile has two creations and no releases, waits or
    # closes. A later/different lifecycle needs its own typed extension.
    assert [index for index, _ in events] == [25737, SEMAPHORE_INDEX]
    proof = []
    for serial, (index, call) in enumerate(events, 1):
        assert call['call'] == index + 1 and call['function'] == 'CreateSemaphoreA'
        assert call['ip'] == '0x1412e93bd'
        imported(call, manifest)
        assert len(call['arguments']) == 4
        assert [int(value, 16) for value in call['arguments']] == [0, 0, 32767, 0]
        # Qualified unnamed four-argument model: NULL security/name, signed
        # LONG initial=0/max=32767, implicit ALL_ACCESS; no fifth/sixth inputs.
        expected = 0x6200000000000000 | (process << 16) | serial
        assert int(call['raxAfter'], 16) == expected
        assert call['outputBefore'] == call['outputAfter'] == EMPTY
        proof.append(dict(call=index + 1, processID=process, creationSerial=serial,
                          handle=hex(expected), initialCount=0, maximumCount=32767,
                          implicitAccess=0x1f0003, lastError=0,
                          stackSlotsFiveAndSixNotArguments=True,
                          objectOrCountMemoryCaptured=False))
    return dict(successfulCreations=2, events=proof, serialDerivedFromActualCreationHistory=True,
                fourArgumentABI=True, unsupportedLifecycleVariantsRejected=True,
                wholeWindowsOracle=False)


def segments(raw):
    for start, end in ((FIRST, SEMAPHORE_INDEX), (SEMAPHORE_INDEX + 1, END)):
        counts = dict(Counter(call['function'] for call in raw['apiTrace'][start:end]))
        assert sum(counts.values()) == end - start
        yield start, end, counts


def validate(raw, manifest):
    assert len(raw['apiTrace']) == END and raw['apiTraceTruncated'] is False
    assert dict(Counter(call['function'] for call in raw['apiTrace'][FIRST:END])) == COUNTS
    known = [known_check(dict(raw, apiTrace=raw['apiTrace'][:end]), manifest, start, counts)
             for start, end, counts in segments(raw)]
    semaphore = semaphore_history(raw, manifest)
    return dict(records=END - FIRST, functionCounts=COUNTS, knownContractProofs=known,
                semaphoreProof=semaphore, rawEvidenceModified=False, wholeWindowsOracle=False)


def records(before, after, manifest):
    proofs = [validate(raw, manifest) for raw in (before, after)]
    assert proofs[0] == proofs[1]
    known = []
    for start, end, counts in segments(before):
        _, compare = model(start, counts)
        known.append(compare(dict(before, apiTrace=before['apiTrace'][:end]),
                             dict(after, apiTrace=after['apiTrace'][:end]), manifest))
    a, b = before['apiTrace'][SEMAPHORE_INDEX], after['apiTrace'][SEMAPHORE_INDEX]
    assert set(a) == set(b)
    for key in set(a) - {'raxBefore', 'stackArgumentSlots'}:
        assert a[key] == b[key], (a['call'], key)
    for left, right in zip(a['stackArgumentSlots'], b['stackArgumentSlots'], strict=True):
        for key in set(left) - {'value'}:
            assert left[key] == right[key]
    return dict(**proofs[0], knownRecordComparisons=known, requiredArgumentsAndResultsCompared=True,
                unusedSemaphoreStackValuesNotAPIInputs=True,
                semaphoreRowWithRawDifferences=a != b)


def controls(raw, manifest):
    """Corrupt copies only; the saved trace and actual in-memory trace stay intact."""
    rejected = []
    edits = {
        'semaphore-unhandled': lambda c: c.update(handled=0),
        'semaphore-target': lambda c: c.update(target='0x0'),
        'semaphore-library': lambda c: c.update(library='advapi32.dll'),
        'semaphore-function': lambda c: c.update(function='CreateSemaphoreExW'),
        'semaphore-ip': lambda c: c.update(ip='0x1412e93be'),
        'semaphore-native-lookup': lambda c: c.update(nativeLookupCall=1),
        'semaphore-native-module': lambda c: c.update(nativeModule='0x76000000'),
        'semaphore-last-error': lambda c: c.update(lastErrorAfter=1),
        'semaphore-error-unreadable': lambda c: c.update(lastErrorBeforeReadable=False),
        'semaphore-null-result': lambda c: c.update(raxAfter='0x0'),
        'semaphore-reused-serial': lambda c: c.update(raxAfter='0x6200000000010001'),
        'semaphore-wrong-process': lambda c: c.update(raxAfter='0x6200000000020002'),
        'semaphore-security': lambda c: c['arguments'].__setitem__(0, '0x1'),
        'semaphore-initial-count': lambda c: c['arguments'].__setitem__(1, '0x1'),
        'semaphore-maximum-count': lambda c: c['arguments'].__setitem__(2, '0x1'),
        'semaphore-name': lambda c: c['arguments'].__setitem__(3, '0x1'),
        'semaphore-stack-location': lambda c: c['stackArgumentSlots'][0].update(address='0x0'),
        'semaphore-stack-overflow': lambda c: c['stackArgumentSlots'][1].update(overflow=True),
        'semaphore-forged-output': lambda c: c['outputAfter'].update(bytes=8, readable=True, hex='00' * 8),
        'semaphore-record-number': lambda c: c.update(call=1),
    }
    cases = [(label, SEMAPHORE_INDEX, edit) for label, edit in edits.items()]
    for name, field, value in (('HeapSize', 'raxAfter', '0x0'), ('HeapSize', 'target', '0x0'),
                               ('DecodePointer', 'raxAfter', '0x0'), ('EncodePointer', 'raxAfter', '0x0'),
                               ('EnterCriticalSection', 'raxAfter', '0x0'),
                               ('InitializeCriticalSectionAndSpinCount', 'raxAfter', '0x0')):
        index = next(i for i in range(FIRST, END) if raw['apiTrace'][i]['function'] == name)
        cases.append((name + '-' + field, index, lambda c, k=field, v=value: c.update({k: v})))
    for label, index, mutate in cases:
        bad = dict(raw, apiTrace=list(raw['apiTrace']))
        bad['apiTrace'][index] = copy.deepcopy(bad['apiTrace'][index])
        mutate(bad['apiTrace'][index])
        try:
            validate(bad, manifest)
        except (AssertionError, KeyError, ValueError, TypeError):
            rejected.append(label)
        else:
            raise AssertionError('corrupt API evidence accepted: ' + label)
    for label, bad in (('missing-record', dict(raw, apiTrace=raw['apiTrace'][:-1])),
                       ('truncated-trace', dict(raw, apiTraceTruncated=True))):
        try:
            validate(bad, manifest)
        except AssertionError:
            rejected.append(label)
        else:
            raise AssertionError('incomplete API evidence accepted: ' + label)
    own = dict(raw, apiTrace=list(raw['apiTrace']))
    own['apiTrace'][SEMAPHORE_INDEX] = copy.deepcopy(own['apiTrace'][SEMAPHORE_INDEX])
    call = own['apiTrace'][SEMAPHORE_INDEX]
    call['raxBefore'] = '0x12345678'
    for slot in call['stackArgumentSlots']:
        slot['value'] = '0xdeadbeef'
    return rejected, records(raw, own, manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.relative_to(BASE)
    assert not output.exists()
    capture, prior = BASE / 'gta-float-prefix-startup-v1', BASE / 'gta-stack-handoff-startup-v1'
    prepared = BASE / 'gta-observed-float-prefix-code-v1/prepared'
    names = ('Scripts/audit_jsnow_float_prefix_api_tail.py', 'Scripts/jsnow_float_prefix_startup_prefix.py',
             'Scripts/audit_jsnow_known_api_tail.py', 'Scripts/check_jsnow_virtual_range_api_tail.py',
             'Scripts/compare_jsnow_pointer_encoding.py', 'Scripts/compare_jsnow_semaphore_a_progress.py',
             'Scripts/compare_jsnow_field_init_progress.py')
    paths = (capture / 'receipt.json', capture / 'reentry.stdout', prior / 'receipt.json',
             prior / 'reentry.stdout', prepared / 'manifest.json', QUALIFICATION / 'receipt.json',
             BASE / 'float-prefix-api-tail-audited-v1.json')
    report = dict(status='INCOMPLETE', firstNewRecord=FIRST + 1, retainedPrefixRecords=END,
                  records=END - FIRST, functionCounts=COUNTS,
                  captureReceiptSHA256=sha(capture / 'receipt.json'), priorReceiptSHA256=sha(prior / 'receipt.json'),
                  manifestSHA256=sha(prepared / 'manifest.json'),
                  sourceSHA256={name: sha(ROOT / name) for name in names},
                  inputSHA256={str(path.relative_to(ROOT)): sha(path) for path in paths},
                  gameRerun=False, gameFrameProduced=False, phoneUsed=False, newAPIImplemented=False,
                  globalHistoricalModelMutated=False, preservedFailedAuditSHA256=sha(paths[-1]))
    try:
        current, previous = read(capture / 'receipt.json'), read(prior / 'receipt.json')
        core.verify_files(capture, current)
        core.verify_files(prior, previous)
        assert current['stage'] == previous['stage'] == 'complete'
        assert current['gameSHA256'] == previous['gameSHA256'] and current['manifestSHA256'] == sha(prepared / 'manifest.json')
        assert current['previousStartupReceiptSHA256'] == sha(prior / 'receipt.json')
        raw, before, manifest = current['result'], previous['result'], read(prepared / 'manifest.json')
        assert raw == read(capture / 'reentry.stdout') and before == read(prior / 'reentry.stdout')
        assert len(before['apiTrace']) == FIRST and len(raw['apiTrace']) == END
        qualified = read(QUALIFICATION / 'receipt.json')
        assert qualified['status'] == 'REACHED_CREATE_SEMAPHORE_A_ABI_COUNTS_AND_REJECTIONS_QUALIFIED_NOT_GAMEPLAY'
        assert len(qualified['checks']) == 4 and len(qualified['peChecks']) == 6
        for check in qualified['checks']:
            if check['fixture'] == 'new-abi':
                assert check['result']['passedCases'] == 21 and check['result']['fourArgumentABI']
                assert check['result']['unsupportedBehaviorStops'] and check['result']['realCountLifecycle']
        for name in ('Tests/PreparedSemaphoreAChecks.c', 'Tests/PreparedSemaphoreChecks.c',
                     'Tests/PreparedSemaphorePEChecks.c', 'Tests/Fixtures/JsnowSemaphoreA.c'):
            assert sha(QUALIFICATION / 'sources' / name) == qualified['sourceSHA256'][name]
        canonical = core.digest(core.encoded(raw))
        report['proof'] = validate(raw, manifest)
        report['isolatedSelfComparison'] = records(raw, raw, manifest)
        report['rejectedControls'], report['ownedUnusedSemaphoreValuesAccepted'] = controls(raw, manifest)
        from jsnow_stack_handoff_startup_prefix import compare as previous_compare
        report['prior33770RecordsCompared'] = previous_compare(before, dict(raw, apiTrace=raw['apiTrace'][:FIRST]), manifest)
        assert core.digest(core.encoded(raw)) == canonical
        assert all(sha(ROOT / name) == digest for name, digest in report['inputSHA256'].items())
        assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
        report.update(status=STATUS, rawEvidenceModified=False, wholeWindowsOracle=False,
                      rawCanonicalSHA256=canonical, inventoryCountsNotAnExpectedGameSequence=True,
                      semaphoreQualificationSHA256=sha(QUALIFICATION / 'receipt.json'))
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('status', 'records', 'functionCounts', 'rejectedControls')}))


if __name__ == '__main__':
    main()
