#!/usr/bin/env python3
"""Audit the actual calendar continuation's 585 records, including one resize.

The trace has no resize content windows. This checks observable allocation
history and API contracts; it cannot qualify copied or zero-extended bytes.
Historical validators and the game/runtime are not changed.
"""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import types

import check_jsnow_constructor_batch_model as core
import check_jsnow_virtual_range_api_tail as retained

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
FIRST, COUNT = 31921, 585
COUNTS = dict(timeGetTime=2, EnterCriticalSection=87, DecodePointer=162,
              HeapSize=81, EncodePointer=163, LeaveCriticalSection=87,
              InitializeCriticalSectionAndSpinCount=2, HeapReAlloc=1)
ENV = dict(retained.__dict__, FIRST=FIRST, COUNT=COUNT, EXPECTED=COUNTS,
           REQUIRED={**retained.REQUIRED, 'HeapReAlloc': 4})
_validate = types.FunctionType(retained.validate.__code__, ENV)
ENV['validate'] = _validate
_records = types.FunctionType(retained.records.__code__, ENV)


def resize_history(raw):
    allocations = {}
    heap = None
    checks = []
    for index, call in enumerate(raw['apiTrace'][:FIRST+COUNT]):
        name = call['function']
        args = [int(value, 16) for value in call['arguments']]
        returned = int(call['raxAfter'], 16)
        if name == 'GetProcessHeap':
            heap = returned
        elif name == 'HeapAlloc' and returned:
            assert args[0] == heap and returned not in allocations
            allocations[returned] = args[2]
        elif name == 'HeapReAlloc' and returned:
            assert args[0] == heap and args[2] in allocations
            old_size = allocations[args[2]]
            if index >= FIRST:
                # Closed to the actual successful, moving, flags-zero growth.
                # No unobserved payload is reconstructed or claimed compared.
                assert args[1] == 0 and old_size > 0 and args[3] > old_size
                assert returned != args[2] and returned % 16 == 0
                assert returned <= (1 << 64)-args[3]
                for address, size in allocations.items():
                    assert returned+args[3] <= address or address+size <= returned
                assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
                assert call['lastErrorBefore'] == call['lastErrorAfter'] == 0
                absent = dict(address='0x0', bytes=0, readable=False, hex='')
                assert call['outputBefore'] == call['outputAfter'] == absent
                checks.append(dict(call=index+1, heap=hex(heap), old=hex(args[2]),
                                   oldRequestedBytes=old_size, new=hex(returned),
                                   newRequestedBytes=args[3], flags=0,
                                   actualPayloadCompared=False))
            allocations.pop(args[2])
            allocations[returned] = args[3]
        elif name == 'HeapFree' and returned and args[2]:
            assert args[2] in allocations
            allocations.pop(args[2])
    assert len(checks) == 1
    event = checks[0]
    assert event['old'] not in [hex(value) for value in allocations]
    assert allocations[int(event['new'], 16)] == event['newRequestedBytes']
    later = [call for call in raw['apiTrace'][event['call']:FIRST+COUNT]
             if call['function'] == 'HeapSize' and call['arguments'][2] == event['new']]
    assert len(later) == 3 and all(int(call['raxAfter'], 16) == event['newRequestedBytes'] for call in later)
    return dict(resize=event, laterSizeObservations=len(later),
                memoryPreservationNotObservable=True, zeroExtensionNotRequested=True,
                failedResizeNotObserved=True)


def validate(raw, manifest):
    assert len(raw['apiTrace']) == FIRST+COUNT and not raw['apiTraceTruncated']
    inherited = _validate(raw, manifest)
    for call in raw['apiTrace'][FIRST:]:
        op = manifest['operations'][str(int(call['ip'], 16)-0x140000000)]
        entry = manifest['imports'][str(op['importSlot'])]
        assert call['function'] == entry['name'] and call['library'] == entry['library']
        assert int(call['target'], 16) == 0x7fff00000000+entry['function']
        assert call['nativeLookupCall'] == 0 and call['nativeModule'] == '0x0'
    return dict(inherited=inherited, allocationHistory=resize_history(raw))


def records(before, after, manifest):
    left, right = validate(before, manifest), validate(after, manifest)
    assert left == right
    inherited = _records(before, after, manifest)
    for first, second in zip(before['apiTrace'][FIRST:], after['apiTrace'][FIRST:], strict=True):
        if first['function'] == 'HeapReAlloc':
            assert first['raxAfter'] == second['raxAfter']
    return dict(**left, comparison=inherited, wholeWindowsOracle=False,
                copiedPayloadQualified=False, rawEvidenceModified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    output = parser.parse_args().output.resolve()
    output.relative_to(BASE)
    assert not output.exists()
    capture = BASE/'gta-leap-year-startup-v2'
    prepared = BASE/'gta-leap-year-code-v1/prepared'
    names = ['Scripts/check_jsnow_leap_year_api_tail.py',
             'Scripts/check_jsnow_virtual_range_api_tail.py',
             'Scripts/compare_jsnow_pointer_encoding.py']
    report = dict(status='INCOMPLETE', captureReceiptSHA256=sha(capture/'receipt.json'),
                  manifestSHA256=sha(prepared/'manifest.json'),
                  sourceSHA256={name: sha(ROOT/name) for name in names},
                  records=COUNT, functionCounts=COUNTS, newAPIImplemented=False,
                  historicalModelsMutated=False, gameFrameProduced=False, phoneUsed=False,
                  actualResizePayloadCaptured=False, rejectedControls=[])
    try:
        receipt = read(capture/'receipt.json')
        core.verify_files(capture, receipt)
        assert receipt['stage'] == 'complete' and receipt['comparison']['all31921PriorAPIRecordsCompared']
        assert receipt['manifestSHA256'] == report['manifestSHA256']
        raw = receipt['result']
        assert raw == read(capture/'reentry.stdout')
        manifest = read(prepared/'manifest.json')
        assert dict(Counter(call['function'] for call in raw['apiTrace'][FIRST:])) == COUNTS
        report['proof'] = records(raw, raw, manifest)
        def find(value, function):
            return next(call for call in value['apiTrace'][FIRST:] if call['function'] == function)
        changes = {
            'unhandled': lambda v: find(v,'HeapReAlloc').update(handled=0),
            'resize-target': lambda v: find(v,'HeapReAlloc').update(target='0x0'),
            'resize-native-lookup': lambda v: find(v,'HeapReAlloc').update(nativeLookupCall=1),
            'resize-heap': lambda v: find(v,'HeapReAlloc')['arguments'].__setitem__(0,'0x0'),
            'resize-old-pointer': lambda v: find(v,'HeapReAlloc')['arguments'].__setitem__(2,'0x0'),
            'resize-zero-flag-unobserved': lambda v: find(v,'HeapReAlloc')['arguments'].__setitem__(1,'0x8'),
            'resize-inplace-move': lambda v: find(v,'HeapReAlloc')['arguments'].__setitem__(1,'0x10'),
            'resize-size': lambda v: find(v,'HeapReAlloc')['arguments'].__setitem__(3,'0x4000'),
            'resize-null': lambda v: find(v,'HeapReAlloc').update(raxAfter='0x0'),
            'resize-unaligned': lambda v: find(v,'HeapReAlloc').update(raxAfter='0x72007161'),
            'resize-alias': lambda v: find(v,'HeapReAlloc').update(raxAfter='0x72005160'),
            'resize-last-error': lambda v: find(v,'HeapReAlloc').update(lastErrorAfter=1),
            'invented-payload-window': lambda v: find(v,'HeapReAlloc')['outputAfter'].update(readable=True),
            'stack-argument-address': lambda v: find(v,'HeapReAlloc')['stackArgumentSlots'][0].update(address='0x0'),
            'opaque-pointer': lambda v: find(v,'DecodePointer').update(raxAfter='0x0'),
            'lock-object': lambda v: find(v,'EnterCriticalSection')['arguments'].__setitem__(0,'0x0'),
        }
        for name, change in changes.items():
            bad = dict(raw, apiTrace=raw['apiTrace'][:FIRST]+copy.deepcopy(raw['apiTrace'][FIRST:]))
            change(bad)
            try:
                records(raw, bad, manifest)
            except (AssertionError, ValueError, KeyError, TypeError):
                report['rejectedControls'].append(name)
            else:
                raise AssertionError('invalid trace accepted: '+name)
        owned = dict(raw, apiTrace=raw['apiTrace'][:FIRST]+copy.deepcopy(raw['apiTrace'][FIRST:]))
        for call in owned['apiTrace'][FIRST:]:
            if call['function'] != 'HeapReAlloc':
                call['arguments'][3] = '0xdeadbeef'
            if call['function'] == 'timeGetTime':
                call['raxAfter'] = hex((int(call['raxAfter'],16)+1)&0xffffffff)
        report['ownedUnusedRegisterAndTickVariation'] = records(raw, owned, manifest)
        assert all(sha(ROOT/name) == value for name,value in report['sourceSHA256'].items())
        report.update(status='LEAP_YEAR_585_API_RECORDS_AND_OBSERVABLE_RESIZE_HISTORY_AUDITED_NOT_GAMEPLAY',
                      wholeWindowsOracle=False, copiedPayloadQualified=False)
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({key: report[key] for key in ['status','records','rejectedControls']}))


if __name__ == '__main__':
    main()
