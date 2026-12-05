#!/usr/bin/env python3
"""Compare all 233 established records without assuming opaque seeds are equal."""
import copy
from compare_jsnow_initializer_progress import compare_prefix as initializer_prefix
from compare_jsnow_pointer_encoding import rol17


def late_relationships(record, manifest):
    trace = record['result']['apiTrace']
    assert len(trace) >= 233
    seed_call = trace[30]
    assert seed_call['call'] == 31 and seed_call['function'] == 'EncodePointer'
    assert seed_call['arguments'][0] == '0x0' and seed_call['handled'] == 1
    seed = int(seed_call['raxAfter'], 16)
    expected = [(227, 'EnterCriticalSection', '0x141809e69'),
                (228, 'DecodePointer', '0x1417f7ffd'),
                (229, 'DecodePointer', '0x1417f800d'),
                (230, 'HeapSize', '0x141803612'),
                (231, 'EncodePointer', '0x1417f809b'),
                (232, 'EncodePointer', '0x1417f80a8'),
                (233, 'LeaveCriticalSection', '0x14180a025')]
    for number, name, ip in expected:
        call = trace[number - 1]
        assert call['call'] == number and call['function'] == name and call['ip'] == ip
        assert call['library'] == 'kernel32.dll' and call['nameSource'] == 'import' and call['handled'] == 1
        assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
        assert call['lastErrorBefore'] == call['lastErrorAfter'] == 0
        op = manifest['operations'][str(int(ip, 16) - 0x140000000)]
        assert op['bytes'] == op['guardExpectedBytes'] and op['opcode'] == 255
        assert manifest['imports'][str(op['importSlot'])]['name'] == name
    for number, address in ((228, 0x72002260), (229, 0x72002268)):
        call = trace[number - 1]
        assert int(call['arguments'][0], 16) == seed ^ rol17(address)
        assert int(call['raxAfter'], 16) == address
        assert call['raxBefore'] == trace[number - 2]['raxAfter']
    for number, address in ((231, 0x141998ba0), (232, 0x72002270)):
        call = trace[number - 1]
        assert int(call['arguments'][0], 16) == address
        assert int(call['raxAfter'], 16) == seed ^ rol17(address)
    assert trace[231]['raxBefore'] == trace[230]['raxAfter']
    assert trace[226]['arguments'][0] == trace[232]['arguments'][0] == '0x142f76700'
    assert trace[229]['arguments'][:3] == ['0x600000000010', '0x0', '0x72002260']
    assert trace[229]['raxAfter'] == '0x100'
    return dict(seedFromActualNullCall=31, checkedDecodeCalls=[228, 229],
                checkedEncodeCalls=[231, 232], carriedEncodedResultCall=232,
                heapSizeCall=230, lockCalls=[227, 233])


def compare_prefix(baseline, before, after, manifest):
    assert len(baseline['result']['apiTrace']) == 223
    assert len(before['result']['apiTrace']) == 233
    first = initializer_prefix(baseline, after, manifest)
    # No bytes, return values, arguments or states in the established prefix
    # are dropped. Independently validate late opaque values in BOTH runs,
    # then condition only the five fields whose per-process seed may differ.
    proofs = [late_relationships(r, manifest) for r in (before, after)]
    left = copy.deepcopy(before['result']['apiTrace'][223:233])
    right = copy.deepcopy(after['result']['apiTrace'][223:233])
    for number, field in ((228, 'arguments'), (229, 'arguments'),
                          (231, 'raxAfter'), (232, 'raxAfter'), (232, 'raxBefore')):
        index = number - 224
        if field == 'arguments': right[index][field][0] = left[index][field][0]
        else: right[index][field] = left[index][field]
    assert left == right, 'Established calls 224–233 differ outside verified opaque fields'
    return dict(initializerPrefix=first, backendPrefixRecordsCompared=233,
                latePointerRelationships=proofs, allOtherLateRecordFieldsStrict=True,
                rawEvidenceModified=False, terminalStateComparedAsEqual=False)
