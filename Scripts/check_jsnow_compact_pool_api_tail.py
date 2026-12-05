#!/usr/bin/env python3
"""Check the two reached creations and rejected inputs using bounded trace copies."""
import argparse
import copy
import json
from pathlib import Path
import compare_jsnow_compact_pool_init_progress as current
ROOT,BASE,read,sha=current.ROOT,current.BASE,current.read,current.sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    raw=read(current.CAPTURE/'receipt.json')['result']['apiTrace'][25793:25795]
    m=read(BASE/'gta-record-init-code-v1/prepared/manifest.json')
    names=('Scripts/check_jsnow_compact_pool_api_tail.py','Scripts/compare_jsnow_compact_pool_init_progress.py')
    r=dict(status='INCOMPLETE',captureReceiptSHA256=sha(current.CAPTURE/'receipt.json'),
        sourceSHA256={n:sha(ROOT/n)for n in names},alteredEvidenceRejected=[],gameRerun=False,gameFrameProduced=False)
    try:
        r['actualSelfComparison']=current.tail_records(raw,raw,m)
        own=copy.deepcopy(raw)
        for c in own:
            c['arguments'][2:]=['0x1234','0xabcd'];c['raxBefore']='0x5678'
            for s in c['stackArgumentSlots']:s['value']='0xdeadbeef'
        r['unusedValuesAccepted']=current.tail_records(raw,own,m)
        cases={
            'unhandled':lambda x:x[0].update(handled=0),
            'object-input':lambda x:x[0]['arguments'].__setitem__(0,'0x0'),
            'spin-input':lambda x:x[0]['arguments'].__setitem__(1,'0x0'),
            'return':lambda x:x[0].update(raxAfter='0x0'),
            'object-bytes':lambda x:x[0]['outputAfter'].update(hex='00'*40),
            'output-size':lambda x:x[0]['outputAfter'].update(bytes=39),
            'unreadable':lambda x:x[0]['outputAfter'].update(readable=False),
            'last-error':lambda x:x[0].update(lastErrorAfter=1),
            'stack-address':lambda x:x[0]['stackArgumentSlots'][0].update(address='0x0'),
            'missing-record':lambda x:x.pop(),
        }
        for label,mutate in cases.items():
            bad=copy.deepcopy(raw);mutate(bad)
            try:current.tail_records(raw,bad,m)
            except(AssertionError,ValueError,KeyError,TypeError):r['alteredEvidenceRejected'].append(label)
            else:raise AssertionError('Accepted altered trace: '+label)
        r['status']='COMPACT_POOL_PREFIX_TWO_SPIN_CREATIONS_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        for n in names:
            target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/n).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],rejected=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()
