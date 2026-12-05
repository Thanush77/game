#!/usr/bin/env python3
"""Audit the actual 180-record empty-format continuation, without execution.

The leading 96 records use thread-last-error and the already allocated FLS
slot. The remaining 84 records compose the retained validator in private globals.
Historical FLS allocation/set/free events supply state, not a claim that every
historical API or Windows fiber scheduling has independently been qualified.
"""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path

import audit_jsnow_known_api_tail as known
import check_jsnow_constructor_batch_model as core

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
CAPTURE = BASE / 'gta-empty-format-startup-v1'
PRIOR = BASE / 'gta-word-initializer-startup-v1'
PREPARED = BASE / 'gta-empty-format-code-v1/prepared'
FIRST, SPECIAL, COUNT = 31684, 96, 180
SPECIAL_NAMES = ('GetLastError', 'FlsGetValue', 'SetLastError')
LIFETIME = frozenset(('FlsAlloc', 'FlsFree', 'FlsSetValue'))
KNOWN_COUNTS = dict(EnterCriticalSection=12, LeaveCriticalSection=12,
                    DecodePointer=24, EncodePointer=24, HeapSize=12)
EMPTY = dict(address='0x0', bytes=0, readable=False, hex='')
MASK = (1 << 64) - 1


def word(value):
    result = int(value, 16)
    assert 0 <= result <= MASK
    return result


def metadata(call, trace, manifest):
    """Bind an observed dispatch to its guarded instruction and name source."""
    assert call['handled'] == 1 and trace[call['call'] - 1] is call
    operation = manifest['operations'][str(word(call['ip']) - 0x140000000)]
    assert operation['allowed'] and operation['opcode'] == 255
    assert operation['bytes'] == operation['guardExpectedBytes']
    if call['nameSource'] == 'import':
        entry = manifest['imports'][str(operation['importSlot'])]
        assert call['function'] == entry['name'] and call['library'] == entry['library']
        assert word(call['target']) == 0x7fff00000000 + entry['function']
        assert call['nativeLookupCall'] == 0 and call['nativeModule'] == '0x0'
    else:
        # The FLS thunks jump through a real earlier GetProcAddress result;
        # unlike Get/SetLastError, these calls do not use a static IAT slot.
        assert call['nameSource'] == 'observedGetProcAddress' and call['library'] == ''
        lookup_index = call['nativeLookupCall']
        assert type(lookup_index) is int and 0 < lookup_index < call['call']
        lookup = trace[lookup_index - 1]
        assert lookup['call'] == lookup_index and lookup['function'] == 'GetProcAddress'
        metadata(lookup, trace, manifest)
        name = lookup['inputString']
        encoded = call['function'].encode('ascii') + b'\0'
        assert name['address'] == lookup['arguments'][1]
        assert name['unitBytes'] == 1 and name['bytes'] == len(encoded)
        assert name['terminated'] and not any(name[k] for k in ('inaccessible', 'truncated', 'nullPointer', 'ordinal'))
        assert bytes.fromhex(name['hex']) == encoded
        assert call['target'] == lookup['raxAfter'] and word(call['target']) != 0
        assert call['nativeModule'] == lookup['arguments'][0]
        assert operation['registerOperand'] and operation['control'] == 'indirect-jump'
        assert operation['rm'] == 0 and call['raxBefore'] == call['target']
    assert len(call['arguments']) == 4
    for argument in call['arguments']:
        word(argument)
    assert [slot['position'] for slot in call['stackArgumentSlots']] == [5, 6]
    for slot in call['stackArgumentSlots']:
        assert slot['readable'] and not slot['overflow']
        assert word(slot['address']) == word(call['stackPointer']) + 8 * slot['position']


def apply_fls_event(slots, call):
    """Retained serialized-fiber success subset; reject unobserved failures.

    A free with a non-null value and a callback would require callback execution;
    this checker refuses that case instead of pretending it happened.
    """
    name, arguments, returned = call['function'], list(map(word, call['arguments'])), word(call['raxAfter'])
    assert name in LIFETIME and call['handled'] == 1
    if name == 'FlsAlloc':
        assert 0 < returned < 128 and returned not in slots
        slots[returned] = dict(value=0, callback=arguments[0])
    else:
        index = arguments[0] & 0xffffffff
        assert index in slots and returned != 0
        if name == 'FlsSetValue':
            slots[index]['value'] = arguments[1]
        else:
            assert not (slots[index]['value'] and slots[index]['callback'])
            del slots[index]


def lifecycle(trace, manifest):
    slots, events = {}, []
    # Thread/fiber switching is not represented per record. This observed path
    # is serialized and contains none of these operations. Other paths fail
    # closed until a thread/fiber-context observation is available.
    switches = ('CreateThread', '_beginthreadex', 'SwitchToFiber', 'CreateFiber',
                'CreateFiberEx', 'ConvertThreadToFiber', 'ConvertThreadToFiberEx')
    assert not any(c['function'] in switches for c in trace)
    for index, call in enumerate(trace):
        assert call['call'] == index + 1
        if call['function'] not in LIFETIME:
            continue
        assert index < FIRST
        metadata(call, trace, manifest)
        apply_fls_event(slots, call)
        events.append(dict(call=call['call'], function=call['function'],
                           arguments=call['arguments'][:1 if call['function'] != 'FlsSetValue' else 2],
                           returned=call['raxAfter']))
    return slots, events


def special_contract(call, slots):
    """Check required inputs/results, not unused argument registers."""
    name = call['function']
    assert name in SPECIAL_NAMES
    assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
    before, after = call['lastErrorBefore'], call['lastErrorAfter']
    assert type(before) is int and type(after) is int and 0 <= before <= 0xffffffff and 0 <= after <= 0xffffffff
    assert call['outputBefore'] == call['outputAfter'] == EMPTY
    returned = word(call['raxAfter'])
    if name == 'GetLastError':
        assert returned == before and after == before
    elif name == 'FlsGetValue':
        index = word(call['arguments'][0]) & 0xffffffff
        assert index in slots and returned == slots[index]['value']
        # This is the retained JSNOW implementation's observable policy, not
        # an assertion that Microsoft promises success clears LastError.
        assert after == 0
    else:
        assert after == word(call['arguments'][0]) & 0xffffffff
        # SetLastError is VOID. RAX preservation is a retained implementation
        # policy, not a Windows return value or success status.
        assert call['raxBefore'] == call['raxAfter']


def validate(raw, manifest):
    trace = raw['apiTrace']
    assert len(trace) == FIRST + COUNT and not raw['apiTraceTruncated']
    tail = trace[FIRST:FIRST + SPECIAL]
    assert [call['function'] for call in tail] == list(SPECIAL_NAMES) * 32
    slots, events = lifecycle(trace, manifest)
    assert trace[FIRST - 1]['lastErrorAfterReadable']
    previous_error = trace[FIRST - 1]['lastErrorAfter']
    for call in tail:
        metadata(call, trace, manifest)
        special_contract(call, slots)
        assert call['lastErrorBefore'] == previous_error
        previous_error = call['lastErrorAfter']
    assert trace[FIRST + SPECIAL]['lastErrorBeforeReadable']
    assert trace[FIRST + SPECIAL]['lastErrorBefore'] == previous_error
    proof = known.check(raw, manifest, FIRST + SPECIAL, KNOWN_COUNTS)
    return dict(records=COUNT, specialRecords=SPECIAL,
                functionCounts=dict(Counter(c['function'] for c in trace[FIRST:])),
                historicalFLSEventsReconstructed=events, liveFLSAtTail=slots,
                remaining84RetainedContractProof=proof,
                lastErrorDWORDSemanticsChecked=True, successfulFLSLastErrorZeroIsRetainedPolicy=True,
                setLastErrorRAXIsNotWindowsReturnValue=True,
                historicalCallsNewlyAudited=False, generalFiberSchedulingQualified=False,
                wholeWindowsOracle=False)


def records(before, after, manifest):
    """Compare exactly records 31685..31864 in two original-entry traces.

    Later records, if present, are not audited by this function. Both bounded
    projections are independently checked; process-local pointer encodings and
    unused values retain the known validator's narrowly scoped comparison.
    """
    projected = []
    for raw in (before, after):
        assert len(raw['apiTrace']) >= FIRST + COUNT and not raw['apiTraceTruncated']
        projected.append(dict(raw, apiTrace=raw['apiTrace'][:FIRST + COUNT]))
    proofs = [validate(raw, manifest) for raw in projected]
    assert proofs[0] == proofs[1]
    required = dict(GetLastError=0, FlsGetValue=1, SetLastError=1)
    differences = 0
    for left, right in zip(projected[0]['apiTrace'][FIRST:FIRST + SPECIAL],
                           projected[1]['apiTrace'][FIRST:FIRST + SPECIAL], strict=True):
        assert set(left) == set(right) and left['function'] == right['function']
        name = left['function']
        if required[name]:
            assert word(left['arguments'][0]) & 0xffffffff == word(right['arguments'][0]) & 0xffffffff
        if name != 'SetLastError':
            assert left['raxAfter'] == right['raxAfter']
        for key in set(left) - {'arguments', 'raxBefore', 'raxAfter', 'stackArgumentSlots'}:
            assert left[key] == right[key], (left['call'], key)
        for a, b in zip(left['stackArgumentSlots'], right['stackArgumentSlots'], strict=True):
            assert {k: v for k, v in a.items() if k != 'value'} == {k: v for k, v in b.items() if k != 'value'}
        differences += left != right
    known_comparison = known.model(FIRST + SPECIAL, KNOWN_COUNTS)[1](*projected, manifest)
    return dict(**proofs[0], specialRecordsWithRawDifferences=differences,
                remaining84Comparison=known_comparison, laterRecordsAudited=False,
                requiredDWORDArgumentsCompared=True, unusedRegistersAndStackValuesNotAPIInputs=True,
                rawEvidenceModified=False)


def controls(raw, manifest):
    def special(name):
        return next(i for i in range(FIRST, FIRST + SPECIAL) if raw['apiTrace'][i]['function'] == name)
    get, fls, put = map(special, SPECIAL_NAMES)
    heap = next(i for i in range(FIRST + SPECIAL, FIRST + COUNT) if raw['apiTrace'][i]['function'] == 'HeapSize')
    cases = [('unhandled', get, 'handled', 0), ('wrong-function', get, 'function', 'FlsGetValue'),
             ('import-target', get, 'target', '0x0'), ('import-library', put, 'library', ''),
             ('lookup-target', fls, 'target', '0x76000000'), ('lookup-provenance', fls, 'nativeLookupCall', 34),
             ('get-result', get, 'raxAfter', '0x1'), ('get-upper-DWORD', get, 'raxAfter', '0x100000000'),
             ('get-mutates-error', get, 'lastErrorAfter', 1), ('unreadable-before', fls, 'lastErrorBeforeReadable', False),
             ('fls-result', fls, 'raxAfter', '0x72001008'), ('fls-error-policy', fls, 'lastErrorAfter', 1),
             ('set-error-value', put, 'lastErrorAfter', 1), ('set-void-policy', put, 'raxAfter', '0x0'),
             ('FLS-allocation-lifetime', 76, 'raxAfter', '0x2'), ('FLS-set-failure', 78, 'raxAfter', '0x0'),
             ('known-heap-result', heap, 'raxAfter', '0x0')]
    rejected = []
    for label, index, field, value in cases:
        trace = raw['apiTrace'].copy(); trace[index] = copy.deepcopy(trace[index]); trace[index][field] = value
        try:
            validate(dict(raw, apiTrace=trace), manifest)
        except (AssertionError, ValueError, KeyError, TypeError):
            rejected.append(label)
        else:
            raise AssertionError('Altered evidence accepted: ' + label)
    for label, index, position, value in (('FLS-inactive-index', fls, 0, '0x2'),
                                        ('FLS-set-wrong-index', 78, 0, '0x2'),
                                        ('FLS-set-wrong-value', 78, 1, '0x72001008')):
        trace = raw['apiTrace'].copy(); trace[index] = copy.deepcopy(trace[index]); trace[index]['arguments'][position] = value
        try:
            validate(dict(raw, apiTrace=trace), manifest)
        except (AssertionError, ValueError, KeyError, TypeError):
            rejected.append(label)
        else:
            raise AssertionError('Altered evidence accepted: ' + label)
    # Owned arithmetic/contract vectors exercise values absent from the actual
    # all-zero LastError trace. They do not manufacture extra observed calls.
    slots = {1: dict(value=0x72001000, callback=0)}
    triplet = copy.deepcopy(raw['apiTrace'][FIRST:FIRST + 3])
    triplet[0].update(lastErrorBefore=0xfedcba98, lastErrorAfter=0xfedcba98, raxAfter='0xfedcba98')
    triplet[1].update(lastErrorBefore=0xfedcba98, lastErrorAfter=0)
    triplet[1]['arguments'][0] = '0xabcdef0000000001'
    triplet[2]['arguments'][0] = '0x12345678ffffffff'; triplet[2]['lastErrorAfter'] = 0xffffffff
    for call in triplet:
        special_contract(call, slots)
    # Owned lifecycle success: callback-free free/reuse must reset the slot.
    allocation = dict(function='FlsAlloc', arguments=['0x0'] * 4, raxAfter='0x1', handled=1)
    release = dict(function='FlsFree', arguments=['0x1', '0x0', '0x0', '0x0'], raxAfter='0x1', handled=1)
    own_slots = {}; apply_fls_event(own_slots, allocation)
    apply_fls_event(own_slots, raw['apiTrace'][78]); assert own_slots[1]['value'] == 0x72001000
    apply_fls_event(own_slots, release); assert not own_slots
    apply_fls_event(own_slots, allocation); assert own_slots[1]['value'] == 0
    for label, event in (('owned-double-free', release), ('owned-set-after-free', raw['apiTrace'][78])):
        try:
            apply_fls_event({}, event)
        except AssertionError:
            rejected.append(label)
        else:
            raise AssertionError(label)
    try:
        special_contract(triplet[1], {})
    except AssertionError:
        rejected.append('owned-get-after-free')
    else:
        raise AssertionError('owned-get-after-free')
    return rejected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(); output = args.output.resolve(); output.relative_to(BASE)
    assert not output.exists(), 'Never overwrite a failed or successful proof'
    report = dict(status='INCOMPLETE', captureReceiptSHA256=sha(CAPTURE / 'receipt.json'),
                  priorReceiptSHA256=sha(PRIOR / 'receipt.json'), manifestSHA256=sha(PREPARED / 'manifest.json'),
                  retainedFailedGenericAuditSHA256=sha(BASE / 'empty-format-api-tail-qualified-v1.json'),
                  sourceSHA256={name: sha(ROOT / name) for name in (
                      'Scripts/check_jsnow_empty_format_api_tail.py', 'Scripts/audit_jsnow_known_api_tail.py',
                      'Scripts/check_jsnow_virtual_range_api_tail.py', 'Scripts/compare_jsnow_pointer_encoding.py')},
                  references=[
                      'https://learn.microsoft.com/en-us/windows/win32/api/fibersapi/nf-fibersapi-flsgetvalue',
                      'https://learn.microsoft.com/en-us/windows/win32/api/fibersapi/nf-fibersapi-flsfree',
                      'https://learn.microsoft.com/en-us/windows/win32/api/errhandlingapi/nf-errhandlingapi-getlasterror',
                      'https://learn.microsoft.com/en-us/windows/win32/api/errhandlingapi/nf-errhandlingapi-setlasterror'],
                  runtimeChanged=False, gameRerun=False, phoneUsed=False, gameFrameProduced=False,
                  rawEvidenceModified=False, retainedValidatorGlobalsModified=False)
    try:
        receipt, previous = read(CAPTURE / 'receipt.json'), read(PRIOR / 'receipt.json')
        assert receipt['stage'] == 'complete' and receipt['gameSHA256'] == previous['gameSHA256']
        assert receipt['comparison']['all31684PriorAPIRecordsCompared']
        assert receipt['previousStartupReceiptSHA256'] == report['priorReceiptSHA256']
        assert receipt['manifestSHA256'] == report['manifestSHA256']
        assert receipt['preparedReceiptSHA256'] == sha(PREPARED.parent / 'receipt.json')
        assert len(previous['result']['apiTrace']) == FIRST
        for folder, binding in ((CAPTURE, receipt), (PRIOR, previous)):
            assert sha(folder / 'reentry.stdout') == binding['artifactSHA256']['reentry.stdout']
        raw = receipt['result']; assert raw == read(CAPTURE / 'reentry.stdout')
        frozen = Path(receipt['actualCompiledSourceRoot']) / 'jsnow/Windows/PreparedWin32.c'
        report['frozenWin32SHA256'] = sha(frozen)
        assert report['frozenWin32SHA256'] == receipt['compiledRuntimeSourceSHA256']['jsnow/Windows/PreparedWin32.c']
        manifest = read(PREPARED / 'manifest.json')
        report['proof'] = validate(raw, manifest)
        report['isolatedSelfComparison'] = records(raw, raw, manifest)
        report['retained84SelfComparison'] = known.model(FIRST + SPECIAL, KNOWN_COUNTS)[1](raw, raw, manifest)
        report['alteredEvidenceRejected'] = controls(raw, manifest)
        report['ownedNonzeroDWORDUpperBitsAndFreeReuseControls'] = True
        report['status'] = 'EMPTY_FORMAT_180_ACTUAL_API_RECORDS_FLS_LIFETIME_AND_LAST_ERROR_AUDITED_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], records=COUNT, rejections=len(report['alteredEvidenceRejected']))))


if __name__ == '__main__':
    main()
