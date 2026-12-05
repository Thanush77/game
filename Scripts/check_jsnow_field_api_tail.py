#!/usr/bin/env python3
"""Exercise the seventeen newly retained API records and rejection behavior."""
import argparse
import copy
import json
from pathlib import Path
import compare_jsnow_field_init_progress as current
from compare_jsnow_pointer_encoding import rol17

ROOT,BASE,read,sha=current.ROOT,current.BASE,current.read,current.sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    raw=read(current.CAPTURE/'receipt.json')['result'];manifest=read(BASE/'gta-object-init-code-v1/prepared/manifest.json')
    r=dict(status='INCOMPLETE',captureReceiptSHA256=sha(current.CAPTURE/'receipt.json'),
        sourceSHA256={n:sha(ROOT/n) for n in ('Scripts/check_jsnow_field_api_tail.py','Scripts/compare_jsnow_field_init_progress.py')},
        alteredEvidenceRejected=[],gameRerun=False,gameFrameProduced=False)
    try:
        r['actualSelfComparison']=current.tail(raw,raw,manifest)
        own=copy.deepcopy(raw);seed=int(own['apiTrace'][30]['raxAfter'],16)^0x123456789
        own['apiTrace'][30]['raxAfter']=hex(seed)
        for c in own['apiTrace'][25737:25754]:
            if c['function']=='EncodePointer':c['raxAfter']=hex(seed^rol17(int(c['arguments'][0],16)))
            elif c['function']=='DecodePointer':c['arguments'][0]=hex(seed^rol17(int(c['raxAfter'],16)))
            c['stackArgumentSlots'][0]['value']='0xdeadbeef'
        for c in own['apiTrace'][25737:25754]:
            if c['function']=='QueryPerformanceCounter':
                c['outputBefore']['hex']='aa'*8
                value=int.from_bytes(bytes.fromhex(c['outputAfter']['hex']),'little')+1
                c['outputAfter']['hex']=value.to_bytes(8,'little').hex()
        r['ownedDifferentSecretClockAndUnusedSlots']=current.tail(raw,own,manifest)
        def find(x,name):return next(c for c in x['apiTrace'][25737:25754] if c['function']==name)
        cases={
            'unhandled':lambda x:find(x,'HeapSize').update(handled=0),
            'wrong-heap-input':lambda x:find(x,'HeapSize')['arguments'].__setitem__(2,'0x0'),
            'wrong-heap-size':lambda x:find(x,'HeapSize').update(raxAfter='0x0'),
            'wrong-decoded-pointer':lambda x:find(x,'DecodePointer').update(raxAfter='0x1'),
            'wrong-encoded-pointer':lambda x:find(x,'EncodePointer').update(raxAfter='0x1'),
            'last-error':lambda x:find(x,'HeapSize').update(lastErrorAfter=1),
            'wrong-stack-location':lambda x:find(x,'HeapSize')['stackArgumentSlots'][0].update(address='0x0'),
            'missing-record':lambda x:x['apiTrace'].pop(),
            'counter-backwards':lambda x:find(x,'QueryPerformanceCounter')['outputAfter'].update(hex='00'*8),
            'counter-output-pointer':lambda x:find(x,'QueryPerformanceCounter')['outputAfter'].update(address='0x0'),
        }
        for label,mutate in cases.items():
            bad=copy.deepcopy(raw);mutate(bad)
            try:current.tail(raw,bad,manifest)
            except (AssertionError,ValueError,KeyError,TypeError):r['alteredEvidenceRejected'].append(label)
            else:raise AssertionError('Accepted altered API prefix: '+label)
        r['status']='FIELD_PREFIX_17_API_SIGNATURE_CLOCK_AND_POINTER_CASES_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in r['sourceSHA256']:
            target=out/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],rejections=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()
