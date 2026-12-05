#!/usr/bin/env python3
"""Audit the 178 new calls, including DWORD multimedia-clock order and wrap.

No API is implemented here. This is not a whole-Windows execution oracle.
Keep raw traces intact; never compare unused registers as API arguments.
"""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import check_jsnow_constructor_batch_model as core
from compare_jsnow_pointer_encoding import rol17

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
CAPTURE = BASE/'gta-word-mask-startup-v1'
FIRST, COUNT = 27474, 178
REQUIRED = dict(InitializeCriticalSectionAndSpinCount=2, EnterCriticalSection=1,
    LeaveCriticalSection=1, EncodePointer=1, DecodePointer=1, HeapSize=3, QueryPerformanceCounter=1, timeGetTime=0)
EXPECTED = dict(EnterCriticalSection=25,LeaveCriticalSection=25,EncodePointer=48,
    DecodePointer=48,HeapSize=24,timeGetTime=4,InitializeCriticalSectionAndSpinCount=4)



def validate(result, manifest):
    trace = result['apiTrace']; tail = trace[FIRST:FIRST+COUNT]
    assert len(tail) == COUNT and dict(Counter(c['function'] for c in tail)) == EXPECTED
    first = trace[30]
    assert first['call'] == 31 and first['function'] == 'EncodePointer' and first['arguments'][0] == '0x0'
    seed = int(first['raxAfter'], 16)
    allocations, critical = {}, {}
    process_heap = None; previous_counter = 0
    heap_checks = clock_checks = multimedia_checks = 0; previous_tick = None
    for index, c in enumerate(trace[:FIRST+COUNT]):
        assert c['call'] == index+1
        name = c['function']; args = [int(a, 16) for a in c['arguments']]
        returned = int(c['raxAfter'], 16)
        if name == 'GetProcessHeap': process_heap = returned
        if name == 'HeapAlloc' and returned:
            assert args[0] == process_heap
            allocations[returned] = args[2]
        elif name == 'HeapReAlloc' and returned:
            assert args[0] == process_heap and args[2] in allocations
            allocations.pop(args[2]); allocations[returned] = args[3]
        elif name == 'HeapFree' and returned and args[2]:
            assert args[2] in allocations; allocations.pop(args[2])
        if name in ('InitializeCriticalSection', 'InitializeCriticalSectionEx', 'InitializeCriticalSectionAndSpinCount'):
            assert args[0] not in critical; critical[args[0]] = 0
        elif name == 'EnterCriticalSection':
            assert args[0] in critical; critical[args[0]] += 1
        elif name == 'LeaveCriticalSection':
            assert critical.get(args[0], 0) > 0; critical[args[0]] -= 1
        elif name == 'DeleteCriticalSection':
            assert critical[args[0]] == 0; critical.pop(args[0])
        if name == 'QueryPerformanceCounter':
            w = c['outputAfter']; assert w['readable'] and w['bytes'] == 8
            value = int.from_bytes(bytes.fromhex(w['hex']), 'little')
            assert previous_counter <= value < 1 << 63
            previous_counter = value
        if name == 'timeGetTime':
            assert 0 <= returned <= 0xffffffff
            if previous_tick is not None:
                # Original startup is bounded to minutes, so a delta of half a
                # DWORD period is invalid; a legitimate 32-bit wrap is allowed.
                assert ((returned-previous_tick)&0xffffffff) < 0x80000000
            previous_tick=returned;multimedia_checks+=1
        if index < FIRST: continue
        assert c['handled'] == 1 and c['library'] == ('winmm.dll'if name=='timeGetTime'else'kernel32.dll') and c['nameSource'] == 'import'
        assert c['lastErrorBeforeReadable'] and c['lastErrorAfterReadable']
        assert c['lastErrorBefore'] == c['lastErrorAfter'] == 0
        op = manifest['operations'][str(int(c['ip'], 16)-0x140000000)]
        assert op['bytes'] == op['guardExpectedBytes']
        assert manifest['imports'][str(op['importSlot'])]['name'] == name
        assert [s['position'] for s in c['stackArgumentSlots']] == [5, 6]
        for slot in c['stackArgumentSlots']:
            assert slot['readable'] and not slot['overflow']
            assert int(slot['address'], 16) == int(c['stackPointer'], 16)+8*slot['position']
        if name == 'EncodePointer': assert returned == seed ^ rol17(args[0])
        elif name == 'DecodePointer': assert args[0] == seed ^ rol17(returned)
        elif name in ('EnterCriticalSection', 'LeaveCriticalSection'):
            # Retained implementation preserves RAX; Windows declares no return value.
            assert c['raxBefore'] == c['raxAfter']
        elif name == 'HeapSize':
            assert args[0] == process_heap and args[1] == 0 and args[2] in allocations
            assert returned == allocations[args[2]]; heap_checks += 1
        elif name == 'InitializeCriticalSectionAndSpinCount':
            assert args[1] == 1000 and returned == 1
            for key, expected in (('outputBefore', '00'*40), ('outputAfter', 'ff'*12+'00'*28)):
                assert c[key] == dict(address=c['arguments'][0], bytes=40, readable=True, hex=expected)
        elif name == 'timeGetTime':
            assert 0 <= returned <= 0xffffffff
            assert c['outputBefore']==c['outputAfter']==dict(address='0x0',bytes=0,readable=False,hex='')
        elif name == 'QueryPerformanceCounter':
            assert returned == 1
            for key in ('outputBefore', 'outputAfter'):
                w = c[key]
                assert w['address'] == c['arguments'][0] and w['readable'] and w['bytes'] == 8
                assert len(bytes.fromhex(w['hex'])) == 8
            clock_checks += 1
    return dict(records=COUNT, functionCounts=EXPECTED, heapSizesFromActualAllocationHistory=heap_checks,
        countersOrderedWithEarlierTrace=clock_checks, multimediaTicksChecked=multimedia_checks, dwordClockWrapAllowed=True, criticalSectionEventsBalanced=all(v == 0 for v in critical.values()),
        opaquePointerArithmeticChecked=True, wholeWindowsOracle=False)


def records(before, after, manifest):
    proofs = [validate(r, manifest) for r in (before, after)]
    assert proofs[0] == proofs[1]
    differences = 0
    for a, b in zip(before['apiTrace'][FIRST:FIRST+COUNT], after['apiTrace'][FIRST:FIRST+COUNT], strict=True):
        assert set(a) == set(b) and a['function'] == b['function']
        name = a['function']
        if name != 'DecodePointer': assert a['arguments'][:REQUIRED[name]] == b['arguments'][:REQUIRED[name]]
        if name in ('DecodePointer', 'HeapSize', 'InitializeCriticalSectionAndSpinCount', 'QueryPerformanceCounter'):
            assert a['raxAfter'] == b['raxAfter']
        for k in set(a)-{'arguments', 'raxBefore', 'raxAfter', 'stackArgumentSlots', 'outputBefore', 'outputAfter'}:
            assert a[k] == b[k], (a['call'], k)
        for key in ('outputBefore', 'outputAfter'):
            if name == 'QueryPerformanceCounter':
                assert {k:v for k,v in a[key].items() if k != 'hex'} == {k:v for k,v in b[key].items() if k != 'hex'}
            else: assert a[key] == b[key]
        differences += a != b
    return dict(**proofs[0], recordsWithRawDifferences=differences, requiredArgumentsCompared=True,
        unusedRegistersAndStackValuesNotAPIInputs=True, rawEvidenceModified=False)


def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--output', type=Path, required=True)
    a = p.parse_args(); out = a.output.resolve(); out.relative_to(BASE); out.mkdir(exist_ok=False)
    r = dict(status='INCOMPLETE', sourceSHA256={
        n:sha(ROOT/n) for n in ('Scripts/check_jsnow_word_mask_api_tail.py', 'Scripts/compare_jsnow_pointer_encoding.py')},
        captureReceiptSHA256=sha(CAPTURE/'receipt.json'), alteredEvidenceRejected=[], gameRerun=False, gameFrameProduced=False)
    try:
        prior = read(CAPTURE/'receipt.json'); core.verify_files(CAPTURE, prior)
        assert prior['comparison']['all27474PriorAPIRecordsCompared']
        raw = prior['result']; assert raw == read(CAPTURE/'reentry.stdout')
        manifest = read(BASE/'gta-word-mask-code-v1/prepared/manifest.json')
        r['proof'] = records(raw, raw, manifest)
        def find(x, name): return next(c for c in x['apiTrace'][FIRST:] if c['function'] == name)
        edits = {
            'unhandled': lambda x:find(x,'HeapSize').update(handled=0),
            'heap-pointer': lambda x:find(x,'HeapSize')['arguments'].__setitem__(2,'0x0'),
            'heap-result': lambda x:find(x,'HeapSize').update(raxAfter='0x0'),
            'heap-flags': lambda x:find(x,'HeapSize')['arguments'].__setitem__(1,'0x8'),
            'decode': lambda x:find(x,'DecodePointer').update(raxAfter='0x0'),
            'encode': lambda x:find(x,'EncodePointer').update(raxAfter='0x0'),
            'cs-event': lambda x:find(x,'EnterCriticalSection')['arguments'].__setitem__(0,'0x0'),
            'cs-init-result': lambda x:find(x,'InitializeCriticalSectionAndSpinCount').update(raxAfter='0x0'),
            'cs-init-bytes': lambda x:find(x,'InitializeCriticalSectionAndSpinCount')['outputAfter'].update(hex='00'*40),
            'cs-init-spin': lambda x:find(x,'InitializeCriticalSectionAndSpinCount')['arguments'].__setitem__(1,'0x0'),
            'tick-wide': lambda x:find(x,'timeGetTime').update(raxAfter='0x100000000'),
            'tick-backward': lambda x:find(x,'timeGetTime').update(raxAfter=hex((int(next(c for c in reversed(x['apiTrace'][:FIRST])if c['function']=='timeGetTime')['raxAfter'],16)-1)&0xffffffff)),
            'tick-library': lambda x:find(x,'timeGetTime').update(library='kernel32.dll'),
            'tick-output': lambda x:find(x,'timeGetTime')['outputAfter'].update(bytes=8),
            'last-error': lambda x:find(x,'HeapSize').update(lastErrorAfter=1),
            'stack-address': lambda x:find(x,'HeapSize')['stackArgumentSlots'][0].update(address='0x0'),
        }
        for label, mutate in edits.items():
            bad = dict(raw, apiTrace=raw['apiTrace'][:FIRST]+copy.deepcopy(raw['apiTrace'][FIRST:]))
            mutate(bad)
            try: records(raw, bad, manifest)
            except (AssertionError, ValueError, KeyError, TypeError): r['alteredEvidenceRejected'].append(label)
            else: raise AssertionError('Altered trace accepted: '+label)
        own = dict(raw, apiTrace=copy.deepcopy(raw['apiTrace']))
        seed = int(own['apiTrace'][30]['raxAfter'], 16)^0x123456789
        own['apiTrace'][30]['raxAfter'] = hex(seed)
        for c in own['apiTrace'][FIRST:]:
            if c['function'] == 'EncodePointer': c['raxAfter'] = hex(seed^rol17(int(c['arguments'][0],16)))
            elif c['function'] == 'DecodePointer': c['arguments'][0] = hex(seed^rol17(int(c['raxAfter'],16)))
            elif c['function'] == 'timeGetTime':c['raxAfter']=hex((int(c['raxAfter'],16)+1)&0xffffffff)
            c['stackArgumentSlots'][0]['value'] = '0xdeadbeef'
            c['arguments'][3] = '0xbeef'
        r['ownedDifferentSecretClockAndUnusedValues'] = records(raw, own, manifest)
        wrapped=dict(raw,apiTrace=copy.deepcopy(raw['apiTrace']))
        tick=0xfffffff0
        for c in wrapped['apiTrace']:
            if c['function']=='timeGetTime':c['raxAfter']=hex(tick&0xffffffff);tick+=4
        r['validOwnedDwordWrapAccepted']=records(raw,wrapped,manifest)
        r.update(status='WORD_MASK_NEXT_178_SUCCESSFUL_RECORDS_QUALIFIED_NOT_GAMEPLAY',
            totalPriorRecords=FIRST+COUNT, newAPIImplemented=False)
    except BaseException as e: r['failure'] = type(e).__name__+': '+str(e); raise
    finally:
        (out/'qualifier-source.py').write_bytes(Path(__file__).read_bytes())
        r['artifactSHA256'] = {str(f.relative_to(out)):sha(f) for f in out.rglob('*') if f.is_file() and f.name != 'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],proof=r['proof'],rejections=len(r['alteredEvidenceRejected']))))


if __name__ == '__main__': main()
