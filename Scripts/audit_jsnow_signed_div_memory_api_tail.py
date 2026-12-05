#!/usr/bin/env python3
"""Independently audit 443 saved calls after the signed memory-division admission.

Data only. Retain all 34,977 earlier records, reconstruct allocation/lock/FLS
and clock history, and check required inputs/results and real dispatch targets.
No compiler, guest, device or live service is started by this program.
"""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
import check_jsnow_empty_format_api_tail as thread
from audit_jsnow_known_api_tail import check as known_check, model
from jsnow_unpack_memory_startup_prefix import compare as previous_compare

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
FIRST, SPECIAL, KNOWN_FIRST, END = 34977, 51, 35028, 35420
KNOWN_COUNTS = dict(EnterCriticalSection=63, DecodePointer=106, HeapSize=53,
                    EncodePointer=106, LeaveCriticalSection=63, QueryPerformanceCounter=1)
COUNTS = dict(KNOWN_COUNTS, GetLastError=17, FlsGetValue=17, SetLastError=17)
STATUS = 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
THREAD_IPS = ('0x1418087d6', '0x1418169a8', '0x14180883a')
SITE_COUNTS = {('EnterCriticalSection', '0x141809e69'): 53,
               ('DecodePointer', '0x1417f7ffd'): 53, ('DecodePointer', '0x1417f800d'): 53,
               ('HeapSize', '0x141803612'): 53,
               ('EncodePointer', '0x1417f809b'): 53, ('EncodePointer', '0x1417f80a8'): 53,
               ('LeaveCriticalSection', '0x14180a025'): 53,
               ('EnterCriticalSection', '0x1412df81d'): 8,
               ('LeaveCriticalSection', '0x1412df8e4'): 8,
               ('EnterCriticalSection', '0x1412e1c43'): 2,
               ('LeaveCriticalSection', '0x1412e1cb2'): 2,
               ('QueryPerformanceCounter', '0x1412de5be'): 1}


def prefix(raw, count):
    return dict(raw, apiTrace=raw['apiTrace'][:count])


def validate(raw, manifest):
    trace = raw['apiTrace']
    assert len(trace) == END and raw['apiTraceTruncated'] is False
    assert dict(Counter(c['function'] for c in trace[FIRST:END])) == COUNTS
    assert [c['function'] for c in trace[FIRST:KNOWN_FIRST]] == list(thread.SPECIAL_NAMES) * 17
    assert [c['ip'] for c in trace[FIRST:KNOWN_FIRST]] == list(THREAD_IPS) * 17
    assert dict(Counter((c['function'], c['ip']) for c in trace[KNOWN_FIRST:END])) == SITE_COUNTS
    known = known_check(raw, manifest, KNOWN_FIRST, KNOWN_COUNTS)
    assert known['criticalSectionEventsBalanced']
    slots, events = thread.lifecycle(trace, manifest)
    assert trace[FIRST - 1]['lastErrorAfterReadable']
    previous_error = trace[FIRST - 1]['lastErrorAfter']
    for index in range(FIRST, END):
        call = trace[index]
        thread.metadata(call, trace, manifest)
        thread.word(call['raxBefore']); thread.word(call['raxAfter'])
        assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
        for field in ('lastErrorBefore', 'lastErrorAfter'):
            assert type(call[field]) is int and 0 <= call[field] <= 0xffffffff
        assert call['lastErrorBefore'] == previous_error
        previous_error = call['lastErrorAfter']
        if call['function'] != 'QueryPerformanceCounter':
            assert call['outputBefore'] == call['outputAfter'] == thread.EMPTY
        if index < KNOWN_FIRST:
            thread.special_contract(call, slots)
    clock = next(c for c in trace[KNOWN_FIRST:END] if c['function'] == 'QueryPerformanceCounter')
    # This is the observed saved preimage relationship at this stack address,
    # not a general assertion that guest code can never overwrite a QPC buffer.
    previous_clock = next(c for c in reversed(trace[:clock['call'] - 1])
                          if c['function'] == 'QueryPerformanceCounter' and
                          c['arguments'][0] == clock['arguments'][0])
    assert clock['outputBefore'] == previous_clock['outputAfter']
    return dict(records=END - FIRST, functionCounts=COUNTS, knownContractProof=known,
                threadErrorProof=dict(records=SPECIAL, historicalFLSEventsReconstructed=events,
                                      liveFLSAtTail=slots, actualEarlierExportLookupChecked=True,
                                      successfulFLSLastErrorZeroIsRetainedPolicy=True,
                                      setLastErrorRAXIsNotWindowsReturnValue=True,
                                      generalFiberSchedulingQualified=False),
                observedSpecialCallOrderAndKnownSiteInventoryChecked=True,
                importInstructionTargetsChecked=True,
                actualAllocationCriticalSectionAndClockHistoryChecked=True,
                observedQPCInputMatchesLastSameAddressWrite=True,
                newQPCRecordOrdinal=clock['call'], newQPCOutputAddress=clock['arguments'][0],
                lastErrorContinuityChecked=True, onlyQPCUsesOutputPointer=True,
                lockRAXPreservationIsRetainedPolicyNotWindowsReturnValue=True,
                rawEvidenceModified=False, wholeWindowsOracle=False)


def records(before, after, manifest):
    assert all(len(r['apiTrace']) >= END and r['apiTraceTruncated'] is False for r in (before, after))
    projected = [prefix(r, END) for r in (before, after)]
    proofs = [validate(r, manifest) for r in projected]
    assert proofs[0] == proofs[1]
    known = model(KNOWN_FIRST, KNOWN_COUNTS)[1](*projected, manifest)
    differences = 0
    for left, right in zip(projected[0]['apiTrace'][FIRST:KNOWN_FIRST],
                           projected[1]['apiTrace'][FIRST:KNOWN_FIRST], strict=True):
        assert set(left) == set(right) and left['function'] == right['function']
        if left['function'] != 'GetLastError':
            assert thread.word(left['arguments'][0]) & 0xffffffff == thread.word(right['arguments'][0]) & 0xffffffff
        if left['function'] != 'SetLastError':
            assert left['raxAfter'] == right['raxAfter']
        for key in set(left) - {'arguments', 'raxBefore', 'raxAfter', 'stackArgumentSlots'}:
            assert left[key] == right[key], (left['call'], key)
        for a, b in zip(left['stackArgumentSlots'], right['stackArgumentSlots'], strict=True):
            assert {k: v for k, v in a.items() if k != 'value'} == {k: v for k, v in b.items() if k != 'value'}
        differences += left != right
    return dict(**proofs[0], knownRecordComparison=known, specialRecordsWithRawDifferences=differences,
                requiredArgumentsAndResultsCompared=True, requiredDWORDArgumentsCompared=True,
                unusedRegistersAndStackValuesNotAPIInputs=True,
                QPCWordsComparedByOwnRunOrderedContractNotByteEquality=True,
                laterRecordsAudited=False)


def controls(raw, before, manifest):
    trace = raw['apiTrace']
    index = {name: next(n for n in range(FIRST, END) if trace[n]['function'] == name) for name in COUNTS}
    enter, leave, encode, decode, heap = [index[name] for name in
        ('EnterCriticalSection', 'LeaveCriticalSection', 'EncodePointer', 'DecodePointer', 'HeapSize')]
    get, fls, put = (index[name] for name in thread.SPECIAL_NAMES)
    clock = index['QueryPerformanceCounter']
    previous_clock = max(n for n, c in enumerate(trace[:clock]) if c['function'] == 'QueryPerformanceCounter')
    other_lock = next(n for n in range(KNOWN_FIRST, END) if trace[n]['function'] == 'EnterCriticalSection'
                      and trace[n]['arguments'][0] != trace[enter]['arguments'][0])
    other_critical = next(n for n, c in enumerate(trace[:FIRST]) if c['function'].startswith('InitializeCriticalSection')
                          and c['arguments'][0] == trace[other_lock]['arguments'][0])
    allocation = next(n for n, c in enumerate(trace[:FIRST]) if c['function'] == 'HeapReAlloc'
                      and c['raxAfter'] == trace[heap]['arguments'][2])
    critical = next(n for n, c in enumerate(trace[:FIRST]) if c['function'].startswith('InitializeCriticalSection')
                    and c['arguments'][0] == trace[enter]['arguments'][0])
    cases = [
        ('unhandled', enter, lambda c: c.update(handled=0)),
        ('call-ordinal', enter, lambda c: c.update(call=1)),
        ('wrong-function', enter, lambda c: c.update(function='UnqualifiedNewAPI')),
        ('wrong-IP', enter, lambda c: c.update(ip='0x140000000')),
        ('import-target', enter, lambda c: c.update(target='0x0')),
        ('import-library', enter, lambda c: c.update(library='')),
        ('import-name-source', enter, lambda c: c.update(nameSource='observedGetProcAddress')),
        ('import-lookup', enter, lambda c: c.update(nativeLookupCall=1)),
        ('import-module', enter, lambda c: c.update(nativeModule='0x1')),
        ('enter-unknown-lock', enter, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('leave-unknown-lock', leave, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('lock-VOID-RAX-policy', enter, lambda c: c.update(raxAfter='0x0')),
        ('encode-input', encode, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('encode-result', encode, lambda c: c.update(raxAfter='0x0')),
        ('decode-input', decode, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('decode-result', decode, lambda c: c.update(raxAfter='0x0')),
        ('heap-size-result', heap, lambda c: c.update(raxAfter='0x3001')),
        ('heap-handle', heap, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('heap-flags', heap, lambda c: c['arguments'].__setitem__(1, '0x1')),
        ('heap-unknown-allocation', heap, lambda c: c['arguments'].__setitem__(2, '0x72007161')),
        ('allocation-history-size', allocation, lambda c: c['arguments'].__setitem__(3, '0x3001')),
        ('critical-initialization-history', critical, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('pointer-seed-history', 30, lambda c: c.update(raxAfter='0x0')),
        ('unreadable-error-before', enter, lambda c: c.update(lastErrorBeforeReadable=False)),
        ('unreadable-error-after', enter, lambda c: c.update(lastErrorAfterReadable=False)),
        ('error-before', enter, lambda c: c.update(lastErrorBefore=1)),
        ('error-after', enter, lambda c: c.update(lastErrorAfter=1)),
        ('prior-error-continuity', FIRST - 1, lambda c: c.update(lastErrorAfter=1)),
        ('unexpected-output-before', encode, lambda c: c['outputBefore'].update(bytes=1)),
        ('unexpected-output-after', encode, lambda c: c['outputAfter'].update(bytes=1)),
        ('stack-position', enter, lambda c: c['stackArgumentSlots'][0].update(position=6)),
        ('stack-address', enter, lambda c: c['stackArgumentSlots'][0].update(address='0x70000000')),
        ('stack-unreadable', enter, lambda c: c['stackArgumentSlots'][0].update(readable=False)),
        ('stack-overflow', enter, lambda c: c['stackArgumentSlots'][0].update(overflow=True)),
        ('get-error-result', get, lambda c: c.update(raxAfter='0x1')),
        ('get-error-DWORD', get, lambda c: c.update(raxAfter='0x100000000')),
        ('get-error-mutates', get, lambda c: c.update(lastErrorAfter=1)),
        ('FLS-target', fls, lambda c: c.update(target='0x76000000')),
        ('FLS-lookup-provenance', fls, lambda c: c.update(nativeLookupCall=34)),
        ('FLS-module', fls, lambda c: c.update(nativeModule='0x0')),
        ('FLS-result', fls, lambda c: c.update(raxAfter='0x72001008')),
        ('FLS-inactive-index', fls, lambda c: c['arguments'].__setitem__(0, '0x2')),
        ('FLS-error-policy', fls, lambda c: c.update(lastErrorAfter=1)),
        ('FLS-unreadable-error', fls, lambda c: c.update(lastErrorBeforeReadable=False)),
        ('FLS-allocation-history', 76, lambda c: c.update(raxAfter='0x2')),
        ('FLS-set-failure', 78, lambda c: c.update(raxAfter='0x0')),
        ('FLS-stored-value', 78, lambda c: c['arguments'].__setitem__(1, '0x72001008')),
        ('set-error-input', put, lambda c: c['arguments'].__setitem__(0, '0x1')),
        ('set-error-output', put, lambda c: c.update(lastErrorAfter=1)),
        ('set-error-void-policy', put, lambda c: c.update(raxAfter='0x0')),
        ('auxiliary-unknown-lock', other_lock, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('auxiliary-lock-initialization-history', other_critical, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('QPC-result', clock, lambda c: c.update(raxAfter='0x0')),
        ('QPC-output-address', clock, lambda c: c['outputAfter'].update(address='0x0')),
        ('QPC-output-length', clock, lambda c: c['outputAfter'].update(bytes=7)),
        ('QPC-output-unreadable', clock, lambda c: c['outputAfter'].update(readable=False)),
        ('QPC-input-address', clock, lambda c: c['outputBefore'].update(address='0x0')),
        ('QPC-input-length', clock, lambda c: c['outputBefore'].update(bytes=7)),
        ('QPC-input-unreadable', clock, lambda c: c['outputBefore'].update(readable=False)),
        ('QPC-input-history', clock, lambda c: c['outputBefore'].update(hex='00' * 8)),
        ('QPC-counter-decrease', clock, lambda c: c['outputAfter'].update(hex='00' * 8)),
        ('QPC-negative-counter', clock, lambda c: c['outputAfter'].update(hex='ff' * 8)),
        ('QPC-historical-counter', previous_clock, lambda c: c['outputAfter'].update(hex='00' * 8)),
    ]
    rejected = []

    def reject(label, bad, candidate=manifest):
        try:
            validate(bad, candidate)
        except (AssertionError, KeyError, ValueError, TypeError):
            rejected.append(label)
        else:
            raise AssertionError('corrupt signed-div-memory API evidence accepted: ' + label)

    for label, n, mutate in cases:
        bad = dict(raw, apiTrace=list(trace))
        bad['apiTrace'][n] = copy.deepcopy(trace[n])
        mutate(bad['apiTrace'][n])
        reject(label, bad)
    reject('missing-tail-record', dict(raw, apiTrace=trace[:-1]))
    reject('truncated-trace', dict(raw, apiTraceTruncated=True))
    swapped = dict(raw, apiTrace=list(trace))
    for a, b in ((FIRST + 1, FIRST + 2), (FIRST + 2, FIRST + 1)):
        swapped['apiTrace'][a] = dict(trace[b], call=a + 1)
    reject('special-call-sites-reordered', swapped)
    for n, label in ((enter, 'import'), (fls, 'dynamic-FLS'), (clock, 'QPC-import')):
        key = str(thread.word(trace[n]['ip']) - 0x140000000)
        for field, value in (('allowed', False), ('opcode', 1), ('guardExpectedBytes', '00')):
            candidate = dict(manifest, operations=dict(manifest['operations']))
            candidate['operations'][key] = dict(candidate['operations'][key], **{field: value})
            reject('prepared-' + label + '-' + field, raw, candidate)
    # The retained comparator covers every earlier record, including fields not
    # consumed by the tail's allocation/lock/FLS state reconstruction.
    retained_rejected = []
    for n in (0, 30, 35, 76, 78, FIRST - 1):
        bad = prefix(raw, FIRST)
        bad['apiTrace'][n] = dict(trace[n], call=0)
        try:
            previous_compare(before, bad, manifest)
        except (AssertionError, KeyError, ValueError, TypeError):
            retained_rejected.append(dict(record=n + 1, corruption='call-ordinal'))
        else:
            raise AssertionError('corrupt retained record accepted: ' + str(n + 1))
    unused = dict(raw, apiTrace=list(trace))
    required = dict(EnterCriticalSection=1, LeaveCriticalSection=1, EncodePointer=1,
                    DecodePointer=1, HeapSize=3, GetLastError=0, FlsGetValue=1, SetLastError=1,
                    QueryPerformanceCounter=1)
    for n in range(FIRST, END):
        call = copy.deepcopy(trace[n]); unused['apiTrace'][n] = call
        for argument in range(required[call['function']], 4):
            call['arguments'][argument] = '0xdeadbeef12345678'
        if call['function'] != 'FlsGetValue':
            call['raxBefore'] = '0x123456789abcdef0'
        if call['function'] in ('EnterCriticalSection', 'LeaveCriticalSection', 'SetLastError'):
            call['raxAfter'] = call['raxBefore']
        if call['function'] in ('FlsGetValue', 'SetLastError'):
            call['arguments'][0] = hex(thread.word(call['arguments'][0]) | 0xabcdef0000000000)
        for slot in call['stackArgumentSlots']:
            slot['value'] = '0xffffffffffffffff'
    unused_proof = records(raw, unused, manifest)
    assert unused_proof['knownRecordComparison']['recordsWithRawDifferences'] == 392
    assert unused_proof['specialRecordsWithRawDifferences'] == 51
    triplet = copy.deepcopy(trace[FIRST:FIRST + 3])
    triplet[0].update(lastErrorBefore=0xfedcba98, lastErrorAfter=0xfedcba98, raxAfter='0xfedcba98')
    triplet[1].update(lastErrorBefore=0xfedcba98, lastErrorAfter=0)
    triplet[1]['arguments'][0] = '0xabcdef0000000001'
    triplet[2]['arguments'][0] = '0x12345678ffffffff'; triplet[2]['lastErrorAfter'] = 0xffffffff
    for call in triplet:
        thread.special_contract(call, {1: dict(value=0x72001000, callback=0)})
    own_clock = dict(raw, apiTrace=list(trace))
    own_clock['apiTrace'][clock] = copy.deepcopy(trace[clock])
    own_clock['apiTrace'][clock]['outputAfter']['hex'] = (
        int.from_bytes(bytes.fromhex(trace[clock]['outputAfter']['hex']), 'little') + 1
    ).to_bytes(8, 'little').hex()
    clock_proof = records(raw, own_clock, manifest)
    assert clock_proof['knownRecordComparison']['recordsWithRawDifferences'] == 1
    return dict(rejectedControls=rejected, retainedPrefixCorruptionControls=retained_rejected,
                historicalAllocationLockAndFLSCorruptionsRejected=True,
                ownedUnusedArgumentsStackDWORDUpperBitsAndVoidRAXAccepted=unused_proof,
                ownedNonzeroErrorAndDWORDArgumentsAccepted=True,
                ownedChangedMonotonicQPCWordAccepted=clock_proof)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    output = parser.parse_args().output.resolve()
    output.relative_to(BASE)
    assert not output.exists(), 'Never overwrite failed or successful evidence'
    capture, prior = BASE / 'gta-signed-div-memory-startup-v1', BASE / 'gta-unpack-memory-startup-v1'
    prepared = BASE / 'gta-observed-signed-div-memory-code-v1/prepared'
    prior_audit, qualification = BASE / 'unpack-memory-api-tail-audited-v1.json', BASE / 'empty-format-api-tail-qualified-v2.json'
    sources = ('Scripts/audit_jsnow_signed_div_memory_api_tail.py', 'Scripts/jsnow_signed_div_memory_startup_prefix.py',
               'Scripts/check_jsnow_constructor_batch_model.py', 'Scripts/audit_jsnow_known_api_tail.py',
               'Scripts/check_jsnow_virtual_range_api_tail.py', 'Scripts/compare_jsnow_pointer_encoding.py',
               'Scripts/check_jsnow_empty_format_api_tail.py', 'Scripts/jsnow_unpack_memory_startup_prefix.py',
               'Scripts/audit_jsnow_unpack_memory_api_tail.py')
    inputs = (capture / 'receipt.json', capture / 'reentry.stdout', prior / 'receipt.json', prior / 'reentry.stdout',
              prepared / 'manifest.json', prepared.parent / 'receipt.json', prior_audit, qualification)
    report = dict(status='INCOMPLETE', firstNewRecord=FIRST + 1, retainedPrefixRecords=END, records=END - FIRST,
                  functionCounts=COUNTS, captureReceiptSHA256=sha(inputs[0]), priorReceiptSHA256=sha(inputs[2]),
                  manifestSHA256=sha(inputs[4]), preparationReceiptSHA256=sha(inputs[5]),
                  retainedHistorical80TailAuditSHA256=sha(prior_audit), threadContractQualificationSHA256=sha(qualification),
                  sourceSHA256={name: sha(ROOT / name) for name in sources},
                  inputSHA256={str(p.relative_to(ROOT)): sha(p) for p in inputs},
                  newAPIImplemented=False, globalHistoricalModelMutated=False, gameRerun=False,
                  gameFrameProduced=False, phoneUsed=False)
    try:
        current, previous, candidate = read(inputs[0]), read(inputs[2]), read(inputs[5])
        for folder, receipt in ((capture, current), (prior, previous), (prepared.parent, candidate)):
            core.verify_files(folder, receipt)
        assert current['stage'] == previous['stage'] == 'complete'
        assert current['previousStartupReceiptSHA256'] == sha(inputs[2])
        assert current['preparedReceiptSHA256'] == sha(inputs[5])
        assert Path(current['preparationDirectory']).resolve() == prepared.parent
        assert current['gameSHA256'] == previous['gameSHA256']
        assert current['manifestSHA256'] == report['manifestSHA256']
        raw, before, manifest = current['result'], previous['result'], read(inputs[4])
        assert raw == read(inputs[1]) and before == read(inputs[3]) and len(before['apiTrace']) == FIRST
        assert raw['status'] == 10 and raw['stopAddress'] == '0x140a4aea0'
        assert current['apiDispatchDelta'] == END - FIRST == raw['apiCalls'] - before['apiCalls']
        assert raw['interpreterInstructions'] == 0
        retained = read(prior_audit); core.verify_files(prior_audit.parent, retained)
        assert retained['status'] == STATUS and retained['records'] == 80
        assert retained['retainedPrefixRecords'] == FIRST
        assert current['retainedAPITailAuditSHA256'] == sha(prior_audit)
        assert retained['captureReceiptSHA256'] == sha(prior / 'receipt.json')
        assert all(sha(ROOT / name) == digest for name, digest in retained['inputSHA256'].items())
        contract = read(qualification); core.verify_files(qualification.parent, contract)
        assert contract['status'] == 'EMPTY_FORMAT_180_ACTUAL_API_RECORDS_FLS_LIFETIME_AND_LAST_ERROR_AUDITED_NOT_GAMEPLAY'
        assert contract['ownedNonzeroDWORDUpperBitsAndFreeReuseControls']
        canonical = core.digest(core.encoded(raw))
        report['proof'] = validate(raw, manifest)
        report['isolatedSelfComparison'] = records(raw, raw, manifest)
        report['prior34977RecordsCompared'] = previous_compare(before, prefix(raw, FIRST), manifest)
        assert json.loads(json.dumps(report['prior34977RecordsCompared'], allow_nan=False)) == current['comparison']
        report.update(controls(raw, before, manifest))
        assert core.digest(core.encoded(raw)) == canonical
        assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
        assert all(sha(ROOT / name) == digest for name, digest in report['inputSHA256'].items())
        report.update(status=STATUS, rawCanonicalSHA256=canonical, rawEvidenceModified=False,
                      historical80TailAuditRetainedThroughCurrentFullComparison=True,
                      inventoryCountsNotAnExpectedGameSequence=True, wholeWindowsOracle=False)
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], records=report['records'], functionCounts=COUNTS,
                          rejections=len(report['rejectedControls']),
                          retainedRejections=len(report['retainedPrefixCorruptionControls']))))


if __name__ == '__main__':
    main()
