#!/usr/bin/env python3
"""Check the 317 successful calls following the previous registry boundary.

This validates recorded API signatures and allocation bookkeeping, not a
Windows-wide execution oracle or the unrecorded bytes copied by HeapReAlloc.
"""
import argparse
import copy
import importlib.util
import json
from pathlib import Path
import check_jsnow_constructor_batch_model as core
from compare_jsnow_pointer_encoding import rol17

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
CAPTURE = BASE/'gta-critical-registry-startup-v2-separate-object'
FIRST, COUNT = 26665, 317
spec = importlib.util.spec_from_file_location('jsnow_high_tail_private', ROOT/'Scripts/check_jsnow_indirect_helper_api_tail.py')
audit = importlib.util.module_from_spec(spec); spec.loader.exec_module(audit)
audit.FIRST, audit.COUNT = FIRST, COUNT
audit.REQUIRED = dict(audit.REQUIRED, HeapReAlloc=4)
audit.EXPECTED = dict(InitializeCriticalSectionAndSpinCount=31, EnterCriticalSection=42,
    LeaveCriticalSection=42, DecodePointer=80, HeapSize=40, EncodePointer=81, HeapReAlloc=1)


def resize_history(result):
    allocations = {}; heap = None; checked = []
    for index, call in enumerate(result['apiTrace'][:FIRST+COUNT]):
        name = call['function']; args = [int(a, 16) for a in call['arguments']]
        returned = int(call['raxAfter'], 16)
        if name == 'GetProcessHeap': heap = returned
        if name == 'HeapAlloc' and returned: allocations[returned] = args[2]
        elif name == 'HeapFree' and returned and args[2]: allocations.pop(args[2])
        elif name == 'HeapReAlloc' and returned:
            assert args[0] == heap and args[2] in allocations
            old_size = allocations.pop(args[2])
            if index >= FIRST:
                assert args[1] == 0 and args[3] > old_size > 0
                assert returned % 16 == 0 and 0x72000000 <= returned
                assert returned + args[3] <= 0x72400000
                assert all(returned + args[3] <= at or at + size <= returned
                           for at, size in allocations.items())
                checked.append(dict(call=call['call'], oldPointer=args[2], previousSize=old_size,
                                    newSize=args[3], returnedPointer=returned))
            allocations[returned] = args[3]
    assert len(checked) == 1
    return checked


def records(before, after, manifest):
    proof = audit.records(before, after, manifest)
    left, right = resize_history(before), resize_history(after)
    assert left == right
    # The shared signature comparator compares all four required arguments.
    # Unlike void or opaque-return APIs, this allocation result is exact.
    for a, b in zip(before['apiTrace'][FIRST:FIRST+COUNT], after['apiTrace'][FIRST:FIRST+COUNT], strict=True):
        if a['function'] == 'HeapReAlloc': assert a['raxAfter'] == b['raxAfter']
    return dict(**proof, resizedAllocationHistory=left, copiedAllocationContentsVerified=False)


def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--output', type=Path, required=True)
    out = p.parse_args().output.resolve(); out.relative_to(BASE); out.mkdir(exist_ok=False)
    names = ('Scripts/check_jsnow_unpack_high_api_tail.py', 'Scripts/check_jsnow_indirect_helper_api_tail.py')
    r = dict(status='INCOMPLETE', sourceSHA256={n:sha(ROOT/n) for n in names},
             captureReceiptSHA256=sha(CAPTURE/'receipt.json'), alteredEvidenceRejected=[], gameFrameProduced=False)
    try:
        prior = read(CAPTURE/'receipt.json'); core.verify_files(CAPTURE, prior)
        assert prior['comparison']['all26665SuccessfulPriorAPIRecordsCompared']
        raw = prior['result']; assert raw == read(CAPTURE/'reentry.stdout')
        assert len(raw['apiTrace']) == FIRST+COUNT and all(c['handled'] for c in raw['apiTrace'])
        manifest = read(BASE/'gta-unpack-high-code-v2/prepared/manifest.json')
        r['proof'] = records(raw, raw, manifest)
        def find(x, name): return next(c for c in x['apiTrace'][FIRST:] if c['function'] == name)
        edits = {
            'unhandled':lambda x:find(x,'HeapSize').update(handled=0),
            'heap-size':lambda x:find(x,'HeapSize').update(raxAfter='0x0'),
            'heap-pointer':lambda x:find(x,'HeapSize')['arguments'].__setitem__(2,'0x0'),
            'decode':lambda x:find(x,'DecodePointer').update(raxAfter='0x0'),
            'encode':lambda x:find(x,'EncodePointer').update(raxAfter='0x0'),
            'cs-output':lambda x:find(x,'InitializeCriticalSectionAndSpinCount')['outputAfter'].update(hex='00'*40),
            'cs-event':lambda x:find(x,'EnterCriticalSection')['arguments'].__setitem__(0,'0x0'),
            'last-error':lambda x:find(x,'HeapSize').update(lastErrorAfter=1),
            'stack-address':lambda x:find(x,'HeapSize')['stackArgumentSlots'][0].update(address='0x0'),
            'resize-old-pointer':lambda x:find(x,'HeapReAlloc')['arguments'].__setitem__(2,'0x0'),
            'resize-size':lambda x:find(x,'HeapReAlloc')['arguments'].__setitem__(3,'0x400'),
            'resize-flags':lambda x:find(x,'HeapReAlloc')['arguments'].__setitem__(1,'0x10'),
            'resize-result':lambda x:find(x,'HeapReAlloc').update(raxAfter='0x72004170'),
        }
        for label, mutate in edits.items():
            bad = dict(raw, apiTrace=raw['apiTrace'][:FIRST]+copy.deepcopy(raw['apiTrace'][FIRST:]))
            mutate(bad)
            try: records(raw, bad, manifest)
            except (AssertionError, ValueError, KeyError, TypeError): r['alteredEvidenceRejected'].append(label)
            else: raise AssertionError('Altered trace accepted: '+label)
        own = dict(raw, apiTrace=copy.deepcopy(raw['apiTrace']))
        seed = int(own['apiTrace'][30]['raxAfter'],16)^0x123456789
        own['apiTrace'][30]['raxAfter'] = hex(seed)
        for c in own['apiTrace'][FIRST:]:
            if c['function']=='EncodePointer': c['raxAfter']=hex(seed^rol17(int(c['arguments'][0],16)))
            elif c['function']=='DecodePointer': c['arguments'][0]=hex(seed^rol17(int(c['raxAfter'],16)))
            c['stackArgumentSlots'][0]['value']='0xdeadbeef'
            # R9 is required for HeapReAlloc, but unused for the other APIs.
            if c['function']!='HeapReAlloc': c['arguments'][3]='0xbeef'
        r['ownedDifferentSecretAndUnusedValues']=records(raw,own,manifest)
        r.update(status='UNPACK_HIGH_PREFIX_317_SUCCESSFUL_RECORDS_QUALIFIED_NOT_GAMEPLAY',
                 totalPriorRecords=FIRST+COUNT, newAPIImplemented=False)
    except BaseException as e: r['failure']=type(e).__name__+': '+str(e); raise
    finally:
        (out/'qualifier-source.py').write_bytes(Path(__file__).read_bytes())
        r['artifactSHA256']={str(f.relative_to(out)):sha(f) for f in out.rglob('*') if f.is_file() and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],totalPriorRecords=r['totalPriorRecords'],rejections=len(r['alteredEvidenceRejected']))))


if __name__=='__main__': main()
