#!/usr/bin/env python3
"""Qualify 139 observed API records; preserve clocks and unused raw slots."""
import argparse
import copy
import json
from pathlib import Path
import compare_jsnow_object_init_progress as current
import check_jsnow_constructor_batch_model as core

ROOT,BASE,read,sha=current.ROOT,current.BASE,current.read,current.sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    out=args.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    receipt=read(current.CAPTURE/'receipt.json');core.verify_files(current.CAPTURE,receipt)
    raw=receipt['result'];manifest=read(BASE/'gta-cutscene-selector-code-v1/prepared/manifest.json')
    names=('Scripts/check_jsnow_object_api_tail.py','Scripts/compare_jsnow_object_init_progress.py')
    r=dict(status='INCOMPLETE',captureReceiptSHA256=sha(current.CAPTURE/'receipt.json'),
        sourceSHA256={n:sha(ROOT/n)for n in names},alteredEvidenceRejected=[],
        scope='Calls25585-25723 by signatures; clock units/monotonicity and each-run pointer math',
        gameExecuted=False,rawEvidenceModified=False)
    try:
        r['actualProof']=current.tail(raw,raw,manifest)
        own=copy.deepcopy(raw);seed=int(own['apiTrace'][30]['raxAfter'],16)^0x1267c3f40ae8325b
        own['apiTrace'][30]['raxAfter']=hex(seed)
        for call in own['apiTrace'][25584:25723]:
            name=call['function']
            if name=='EncodePointer':call['raxAfter']=hex(seed^current.rol17(int(call['arguments'][0],16)))
            elif name=='DecodePointer':call['arguments'][0]=hex(seed^current.rol17(int(call['raxAfter'],16)))
            elif name=='QueryPerformanceCounter':
                w=call['outputAfter'];value=int.from_bytes(bytes.fromhex(w['hex']),'little')+1000
                w['hex']=value.to_bytes(8,'little').hex()
            call['arguments'][3]='0x1'
            for slot in call['stackArgumentSlots']:slot['value']='0x1'
        r['ownedDifferentCounterPointerSecretAndUnusedSlots']=current.tail(raw,own,manifest)
        def find(x,name):return next(c for c in x['apiTrace'][25584:25723]if c['function']==name)
        cases={
            'unhandled':lambda x:find(x,'HeapSize').update(handled=0),
            'last-error':lambda x:find(x,'HeapSize').update(lastErrorAfter=1),
            'heap-return':lambda x:find(x,'HeapSize').update(raxAfter='0x0'),
            'heap-flags':lambda x:find(x,'HeapSize')['arguments'].__setitem__(1,'0x8'),
            'decoded-pointer':lambda x:find(x,'DecodePointer').update(raxAfter='0x1'),
            'encoded-pointer':lambda x:find(x,'EncodePointer').update(raxAfter='0x1'),
            'lock-output':lambda x:find(x,'InitializeCriticalSectionAndSpinCount')['outputAfter'].update(hex='00'*40),
            'frequency':lambda x:find(x,'QueryPerformanceFrequency')['outputAfter'].update(hex='01'+'00'*7),
            'counter-backwards':lambda x:find(x,'QueryPerformanceCounter')['outputAfter'].update(hex='00'*8),
            'counter-failed':lambda x:find(x,'QueryPerformanceCounter').update(raxAfter='0x0'),
            'counter-pointer':lambda x:find(x,'QueryPerformanceCounter')['arguments'].__setitem__(0,'0x0'),
            'stack-slot-address':lambda x:find(x,'HeapSize')['stackArgumentSlots'][0].update(address='0x0'),
            'record-missing':lambda x:x['apiTrace'].pop(),
        }
        for label,mutate in cases.items():
            bad=copy.deepcopy(raw);mutate(bad)
            try:current.tail(raw,bad,manifest)
            except(AssertionError,ValueError,KeyError,TypeError,StopIteration)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Changed API tail accepted: '+label)
        r['status']='OBJECT_PREFIX_139_API_SIGNATURE_CLOCK_AND_POINTER_CASES_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],rejectedCases=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()
