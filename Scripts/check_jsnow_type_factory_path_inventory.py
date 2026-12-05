#!/usr/bin/env python3
"""Independently reproduce the retained invalid-selector path correction."""
import sys
sys.dont_write_bytecode=True
import copy,json
from pathlib import Path
import check_jsnow_constructor_batch_model as core
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha

def walk(instructions,selector):
    ops={v['rva']:v for v in instructions};at=0x7d5bdc;counter=selector;zero=None;path=[]
    for _ in range(100):
        if at not in ops or at in path:raise ValueError('missing/looping factory instruction')
        v=ops[at];op=v['decoded'];n=len(bytes.fromhex(v['hex']));path.append(at)
        if v.get('control')=='return':
            if v['hex']!='c3':raise ValueError('unexpected return encoding')
            return dict(selector=hex(selector),instructions=len(path),pathRVAs=path)
        if v['hex']=='85c9':zero=(counter&0xffffffff)==0
        elif v['hex']=='ffc9':counter=(counter-1)&0xffffffff;zero=counter==0
        if v.get('control')=='conditional-branch':
            if op['opcode']not in(0x74,0x184) or zero is None or v['successors']!=[at+n+op['displacement'],at+n]:raise ValueError('unproved branch')
            at=v['successors'][0 if zero else 1]
        elif v.get('control')=='branch':
            if v['successors']!=[at+n+op['displacement']]:raise ValueError('unproved jump')
            at=v['successors'][0]
        else:
            if v.get('control')=='call' or v['successors']!=[at+n]:raise ValueError('unexpected call/noncontiguous step')
            at=v['successors'][0]
    raise ValueError('no bounded return')

def main():
    investigation=BASE/'type-factory-investigation-v1.json';inventory=BASE/'type-factory-invalid-path-inventory-v1.json'
    out=BASE/'type-factory-invalid-path-inventory-qualified-v2.json';assert not out.exists()
    source=read(investigation);saved=read(inventory);assert saved['investigationSHA256']==sha(investigation)
    items=source['bodies'][0]['instructions'];paths=[walk(items,k)for k in(9,10,0x80000000,0xffffffff)]
    assert paths==saved['paths'] and all(v['instructions']==26 and 0x7d5d1e not in v['pathRVAs']for v in paths)
    rejected=[]
    for label in ('missing-return','wrong-branch','wrong-jump','unexpected-call'):
        bad=copy.deepcopy(items)
        if label=='missing-return':bad=[v for v in bad if v.get('control')!='return']
        elif label=='wrong-branch':next(v for v in bad if v['rva']==0x7d5be6)['successors'][1]+=1
        elif label=='wrong-jump':next(v for v in bad if v['rva']==0x7d5c1e)['successors'][0]=0x7d5d1e
        else:next(v for v in bad if v['rva']==0x7d5c1c)['control']='call'
        try:walk(bad,9)
        except (ValueError,KeyError):rejected.append(label)
        else:raise AssertionError('altered invalid path accepted:'+label)
    r=dict(status='EXACT_INVALID_FACTORY_PATH_INVENTORY_CORRECTION_REPRODUCED_NOT_NATIVE_EXECUTION',
        sourceSHA256={'Scripts/check_jsnow_type_factory_path_inventory.py':sha(Path(__file__))},
        evidenceSHA256={str(p.relative_to(ROOT)):sha(p)for p in(investigation,inventory)},
        originalInventoryPreserved=True,previousCount=27,correctedCount=26,paths=paths,rejectedControls=rejected,
        originalGameOrRuntimeChanged=False,gameplay=False)
    out.write_text(json.dumps(r,indent=2)+'\n');print(r['status'])

if __name__=='__main__':main()
