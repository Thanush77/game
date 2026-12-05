#!/usr/bin/env python3
"""Audit the exact 253-record initializer followup from retained evidence only.

Use this run's real heap/lock history and per-process opaque-pointer seed. No
clock is added: the new tail contains none. Lock memory is witnessed only for
the initialization captured by the observer; balanced enter/leave events do not
constitute an independent Windows or concurrent-lock execution oracle.
"""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path

import check_jsnow_constructor_batch_model as core
from compare_jsnow_pointer_encoding import rol17

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
CAPTURE = BASE/'gta-initializer-followup-v1'
PREVIOUS = BASE/'gta-initializer-startup-v1'
PREPARATION = BASE/'gta-initializer-code-v1'
FIRST, COUNT = 29654, 253
EXPECTED = dict(EnterCriticalSection=36, LeaveCriticalSection=36,
                EncodePointer=72, DecodePointer=72, HeapSize=36,
                InitializeCriticalSectionAndSpinCount=1)
REQUIRED = dict(EnterCriticalSection=1, LeaveCriticalSection=1, EncodePointer=1,
                DecodePointer=1, HeapSize=3, InitializeCriticalSectionAndSpinCount=2)
EMPTY = dict(address='0x0', bytes=0, readable=False, hex='')


def validate(result, manifest):
    trace = result['apiTrace']
    assert len(trace) == FIRST+COUNT and not result['apiTraceTruncated']
    assert dict(Counter(call['function'] for call in trace[FIRST:])) == EXPECTED
    first = trace[30]
    assert first['call'] == 31 and first['function'] == 'EncodePointer'
    assert first['arguments'][0] == '0x0' and first['handled'] == 1
    seed = int(first['raxAfter'], 16)
    allocations, critical = {}, {}
    process_heap = None
    inherited_locks = None
    heap_checks, init_checks, lock_events = [], [], []
    pointer_checks = history_pointer_checks = 0
    for index, call in enumerate(trace):
        assert call['call'] == index+1 and call['handled'] == 1
        name = call['function']
        args = [int(arg, 16) for arg in call['arguments']]
        returned = int(call['raxAfter'], 16)
        assert len(args) == 4 and all(0 <= arg < 1 << 64 for arg in args)
        assert 0 <= returned < 1 << 64
        if index == FIRST:
            inherited_locks = critical.copy()
        if name == 'GetProcessHeap':
            assert process_heap is None or process_heap == returned
            process_heap = returned
        elif name == 'HeapAlloc' and returned:
            assert args[0] == process_heap and returned not in allocations
            allocations[returned] = dict(bytes=args[2], allocationCall=call['call'])
        elif name == 'HeapReAlloc' and returned:
            assert args[0] == process_heap and args[2] in allocations
            prior = allocations.pop(args[2])
            assert returned not in allocations
            allocations[returned] = dict(bytes=args[3], allocationCall=prior['allocationCall'],
                                         lastResizeCall=call['call'])
        elif name == 'HeapFree' and returned and args[2]:
            assert args[0] == process_heap and args[2] in allocations
            allocations.pop(args[2])
        if name in ('InitializeCriticalSection', 'InitializeCriticalSectionEx',
                    'InitializeCriticalSectionAndSpinCount'):
            assert args[0] not in critical
            critical[args[0]] = 0
        elif name == 'EnterCriticalSection':
            assert args[0] in critical
            critical[args[0]] += 1
        elif name == 'LeaveCriticalSection':
            assert critical.get(args[0], 0) > 0
            critical[args[0]] -= 1
        elif name == 'DeleteCriticalSection':
            assert critical[args[0]] == 0
            critical.pop(args[0])
        if name == 'EncodePointer':
            assert returned == seed ^ rol17(args[0])
            history_pointer_checks += 1
        elif name == 'DecodePointer':
            assert args[0] == seed ^ rol17(returned)
            history_pointer_checks += 1
        if index < FIRST:
            continue
        assert name in EXPECTED and call['library'] == 'kernel32.dll'
        assert call['nameSource'] == 'import' and call['nativeLookupCall'] == 0
        assert call['nativeModule'] == '0x0'
        assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
        assert call['lastErrorBefore'] == call['lastErrorAfter'] == 0
        operation = manifest['operations'][str(int(call['ip'], 16)-0x140000000)]
        assert operation['bytes'] == operation['guardExpectedBytes'] and operation['opcode'] == 255
        entry = manifest['imports'][str(operation['importSlot'])]
        assert entry['name'] == name and entry['library'] == call['library']
        assert int(call['target'], 16) == 0x7fff00000000+entry['function']
        assert [slot['position'] for slot in call['stackArgumentSlots']] == [5, 6]
        for slot in call['stackArgumentSlots']:
            assert slot['readable'] and not slot['overflow']
            assert int(slot['address'], 16) == int(call['stackPointer'], 16)+8*slot['position']
        if name in ('EncodePointer', 'DecodePointer'):
            pointer_checks += 1
        elif name == 'HeapSize':
            assert args[0] == process_heap and args[1] == 0 and args[2] in allocations
            allocation = allocations[args[2]]
            assert returned == allocation['bytes']
            heap_checks.append(dict(call=call['call'], pointer=hex(args[2]),
                                    returnedBytes=returned, **allocation))
        elif name in ('EnterCriticalSection', 'LeaveCriticalSection'):
            assert call['raxBefore'] == call['raxAfter']
            lock_events.append(dict(call=call['call'], function=name, address=hex(args[0])))
        elif name == 'InitializeCriticalSectionAndSpinCount':
            assert args[1] == 1000 and returned == 1
            assert call['outputBefore'] == dict(address=call['arguments'][0], bytes=40,
                                                readable=True, hex='00'*40)
            assert call['outputAfter'] == dict(address=call['arguments'][0], bytes=40,
                                               readable=True, hex='ff'*12+'00'*28)
            init_checks.append(dict(call=call['call'], address=hex(args[0]),
                                    requestedSpinCount=1000, returned=returned,
                                    capturedInputBytes=40, capturedOutputBytes=40))
        if name != 'InitializeCriticalSectionAndSpinCount':
            assert call['outputBefore'] == call['outputAfter'] == EMPTY
    assert inherited_locks is not None and len(init_checks) == 1
    added = {int(item['address'], 16) for item in init_checks}
    assert not added & set(inherited_locks)
    assert set(critical) == set(inherited_locks) | added
    assert all(critical[address] == depth for address, depth in inherited_locks.items())
    assert all(depth == 0 for depth in critical.values())
    return dict(records=COUNT, functionCounts=EXPECTED, requiredArgumentsQualified=True,
                heapSizes=heap_checks, heapSizesChecked=len(heap_checks),
                actualAllocationAndResizeHistoryChecked=True, processHeap=hex(process_heap),
                lockEvents=lock_events, criticalSectionsInitialized=init_checks,
                inheritedLockDepthsPreserved=True, allRecordedLockDepthsZeroAtEnd=True,
                opaquePointerArithmeticChecks=pointer_checks,
                allRecordedOpaquePointerHistoryChecks=history_pointer_checks,
                encodingSeedFromActualNullCall=31, guardedImportsAndStackSlotAddressesChecked=True,
                newClockRecords=0, clockValuesOrGameplayTimingInferred=False,
                lockMemoryObservedForInitializationOnly=True,
                enterLeaveReturnPolicy='Retained JSNOW preserves RAX; Windows declares no return value',
                unusedRegistersOrStackValuesTreatedAsArguments=False, wholeWindowsOracle=False)


def records(before, after, manifest):
    left, right = validate(before, manifest), validate(after, manifest)
    assert left == right
    for old, new in zip(before['apiTrace'][FIRST:], after['apiTrace'][FIRST:], strict=True):
        assert set(old) == set(new) and old['function'] == new['function']
        name = old['function']
        if name != 'DecodePointer':
            assert old['arguments'][:REQUIRED[name]] == new['arguments'][:REQUIRED[name]]
        if name in ('DecodePointer', 'HeapSize', 'InitializeCriticalSectionAndSpinCount'):
            assert old['raxAfter'] == new['raxAfter']
        for key in set(old)-{'arguments', 'raxBefore', 'raxAfter', 'stackArgumentSlots'}:
            assert old[key] == new[key], (old['call'], key)
    return left


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    out.mkdir(exist_ok=False)
    names = ('Scripts/check_jsnow_initializer_followup_api_tail.py',
             'Scripts/check_jsnow_constructor_batch_model.py',
             'Scripts/compare_jsnow_pointer_encoding.py',
             'Scripts/replay_jsnow_initializer_followup.py')
    receipt = dict(status='INCOMPLETE', sourceSHA256={name:sha(ROOT/name) for name in names},
                   captureReceiptSHA256=sha(CAPTURE/'receipt.json'),
                   rawOutputSHA256=sha(CAPTURE/'reentry.stdout'),
                   previousStartupReceiptSHA256=sha(PREVIOUS/'receipt.json'),
                   preparationReceiptSHA256=sha(PREPARATION/'receipt.json'),
                   manifestSHA256=sha(PREPARATION/'prepared/manifest.json'),
                   alteredEvidenceRejected=[], gameRerun=False, newAPIImplemented=False,
                   gameFrameProduced=False, phoneUsed=False, wholeWindowsOracle=False)
    try:
        capture, previous = read(CAPTURE/'receipt.json'), read(PREVIOUS/'receipt.json')
        core.verify_files(CAPTURE, capture)
        core.verify_files(PREVIOUS, previous)
        preparation = read(PREPARATION/'receipt.json')
        core.verify_files(PREPARATION, preparation)
        assert capture['status'] == 'ORIGINAL_GTA_INITIALIZER_FOLLOWUP_OBSERVED_NOT_GAMEPLAY'
        assert capture['previousStartupReceiptSHA256'] == receipt['previousStartupReceiptSHA256']
        assert capture['preparedReceiptSHA256'] == receipt['preparationReceiptSHA256']
        assert capture['manifestSHA256'] == receipt['manifestSHA256'] == previous['manifestSHA256']
        assert capture['comparison']['all29654PriorAPIRecordsCompared']
        assert capture['priorTwoMillionCPUCheckpointCompared']
        raw = capture['result']
        assert raw == read(CAPTURE/'reentry.stdout')
        assert raw['status'] == 10 and raw['stopTarget'] == raw['resumeAddress'] == '0x14035d0c4'
        assert not raw['observationWallLimitReached'] and not raw['interpreterInstructions']
        assert len(previous['result']['apiTrace']) == FIRST
        assert capture['additionalBackendRecords'] == raw['apiTrace'][FIRST:]
        prior_q = BASE/'initializer-api-tail-qualified-v1/receipt.json'
        qualification = read(prior_q)
        core.verify_files(prior_q.parent, qualification)
        assert qualification['captureReceiptSHA256'] == receipt['previousStartupReceiptSHA256']
        assert qualification['status'] == 'INITIALIZER_NEXT_69_HANDLED_API_RECORDS_AND_CLOCK_UNCERTAINTY_QUALIFIED_NOT_GAMEPLAY'
        receipt['priorAPITailQualificationSHA256'] = sha(prior_q)
        manifest = read(PREPARATION/'prepared/manifest.json')
        from replay_jsnow_initializer_followup import compare_prefix
        prefix = compare_prefix(previous['result'], raw, manifest)
        assert prefix == capture['comparison']
        receipt['prior29654RecordComparisonRecomputed'] = True
        frozen = Path(capture['actualCompiledSourceRoot'])/'jsnow/Windows/PreparedWin32.c'
        assert sha(frozen) == capture['compiledRuntimeSourceSHA256']['jsnow/Windows/PreparedWin32.c']
        receipt['compiledBackendSHA256'] = sha(frozen)
        receipt['proof'] = records(raw, raw, manifest)

        def find(result, name):
            return next(call for call in result['apiTrace'][FIRST:] if call['function'] == name)

        edits = {
            'unhandled':lambda x:find(x, 'HeapSize').update(handled=0),
            'heap-pointer':lambda x:find(x, 'HeapSize')['arguments'].__setitem__(2, '0x0'),
            'heap-handle':lambda x:find(x, 'HeapSize')['arguments'].__setitem__(0, '0x0'),
            'heap-result':lambda x:find(x, 'HeapSize').update(raxAfter='0x0'),
            'heap-flags':lambda x:find(x, 'HeapSize')['arguments'].__setitem__(1, '0x8'),
            'decode-result':lambda x:find(x, 'DecodePointer').update(raxAfter='0x0'),
            'encode-result':lambda x:find(x, 'EncodePointer').update(raxAfter='0x0'),
            'lock-address':lambda x:find(x, 'EnterCriticalSection')['arguments'].__setitem__(0, '0x0'),
            'lock-count':lambda x:find(x, 'LeaveCriticalSection').update(function='EnterCriticalSection'),
            'lock-return-policy':lambda x:find(x, 'EnterCriticalSection').update(raxAfter='0x0'),
            'last-error':lambda x:find(x, 'HeapSize').update(lastErrorAfter=1),
            'stack-address':lambda x:find(x, 'HeapSize')['stackArgumentSlots'][0].update(address='0x0'),
            'stack-readability':lambda x:find(x, 'HeapSize')['stackArgumentSlots'][0].update(readable=False),
            'import-target':lambda x:find(x, 'HeapSize').update(target='0x7fff00000000'),
            'init-spin':lambda x:find(x, 'InitializeCriticalSectionAndSpinCount')['arguments'].__setitem__(1, '0x0'),
            'init-result':lambda x:find(x, 'InitializeCriticalSectionAndSpinCount').update(raxAfter='0x0'),
            'init-output-bytes':lambda x:find(x, 'InitializeCriticalSectionAndSpinCount')['outputAfter'].update(hex='00'*40),
            'init-input-bytes':lambda x:find(x, 'InitializeCriticalSectionAndSpinCount')['outputBefore'].update(hex='ff'*40),
            'init-output-pointer':lambda x:find(x, 'InitializeCriticalSectionAndSpinCount')['outputAfter'].update(address='0x0'),
            'init-output-size':lambda x:find(x, 'InitializeCriticalSectionAndSpinCount')['outputAfter'].update(bytes=8),
        }
        for label, mutate in edits.items():
            bad = dict(raw, apiTrace=raw['apiTrace'][:FIRST]+copy.deepcopy(raw['apiTrace'][FIRST:]))
            mutate(bad)
            try:
                records(raw, bad, manifest)
            except (AssertionError, ValueError, KeyError, TypeError):
                receipt['alteredEvidenceRejected'].append(label)
            else:
                raise AssertionError('Altered trace accepted: '+label)
        own = dict(raw, apiTrace=list(raw['apiTrace']))
        seed = int(raw['apiTrace'][30]['raxAfter'], 16)^0x123456789
        for index, original in enumerate(raw['apiTrace']):
            name = original['function']
            if index < FIRST and name not in ('EncodePointer', 'DecodePointer'):
                continue
            call = copy.deepcopy(original)
            own['apiTrace'][index] = call
            if name == 'EncodePointer':
                call['raxAfter'] = hex(seed ^ rol17(int(call['arguments'][0], 16)))
            elif name == 'DecodePointer':
                call['arguments'][0] = hex(seed ^ rol17(int(call['raxAfter'], 16)))
            if index >= FIRST:
                for position in range(REQUIRED[name], 4):
                    call['arguments'][position] = '0xfeedface'
                for slot in call['stackArgumentSlots']:
                    slot['value'] = '0xdeadbeef'
        records(raw, own, manifest)
        receipt['ownedChangedProcessSecretAndUnusedInputsAccepted'] = True
        receipt.update(status='INITIALIZER_FOLLOWUP_NEXT_253_HANDLED_API_RECORDS_QUALIFIED_NOT_GAMEPLAY',
                       totalPriorRecords=FIRST+COUNT)
    except BaseException as error:
        receipt['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        (out/'qualifier-source.py').write_bytes(Path(__file__).read_bytes())
        receipt['artifactSHA256'] = {str(path.relative_to(out)):sha(path) for path in out.rglob('*')
                                    if path.is_file() and path.name != 'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps(dict(status=receipt['status'], records=COUNT,
                         rejections=len(receipt['alteredEvidenceRejected']))))


if __name__ == '__main__':
    main()
