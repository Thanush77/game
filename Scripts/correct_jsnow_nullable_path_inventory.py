#!/usr/bin/env python3
"""Retain v1, independently correct its static null-path instruction inventory."""
import sys
sys.dont_write_bytecode=True
import copy,json
from pathlib import Path
import check_jsnow_constructor_batch_model as core
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha

def walk(instructions):
    ops={i['rva']:i for i in instructions};start=0x7d5080;at=start;path=[]
    # These are exactly the two JE tests of the verified NULL field, not general
    # interpretation, live guest execution, or an oracle for unknown inputs.
    branches={start+30:start+39,start+45:start+58}
    for _ in range(24):
        if at not in ops or at in path:raise ValueError('missing or looping path')
        op=ops[at];path.append(at);control=op.get('control')
        if control=='return':
            if op['hex']!='c3':raise ValueError('unexpected return')
            return path
        if control=='conditional-branch':
            if at not in branches or branches[at] not in op['successors']:raise ValueError('wrong conditional successor')
            at=branches[at]
        elif control=='call':raise ValueError('null path reaches unknown call')
        else:
            if op['successors']!=[at+len(bytes.fromhex(op['hex']))]:raise ValueError('noncontiguous successor')
            at=op['successors'][0]
    raise ValueError('no bounded return')

def main():
    source=BASE/'nullable-slot-reset-investigation-v1.json';out=BASE/'nullable-slot-path-inventory-v2.json'
    assert not out.exists();old=read(source);core.verify_files(BASE,old)
    assert old['nullPathExpectedInstructions']==20
    path=walk(old['instructions']);assert len(path)==19
    skipped=sorted(set(i['rva']for i in old['instructions'])-set(path))
    assert skipped==[0x7d50a0,0x7d50af,0x7d50b2,0x7d50b7]
    rejected=[]
    for name,changed in [('missing-return',[v for v in old['instructions']if v['hex']!='c3']),('broken-branch',copy.deepcopy(old['instructions']))]:
        if name=='broken-branch':next(v for v in changed if v['rva']==0x7d50ad)['successors']=[0x7d50b7,0x7d50af]
        try:walk(changed)
        except ValueError:rejected.append(name)
        else:raise AssertionError('accepted malformed path')
    r=dict(status='STATIC_NULL_PATH_INVENTORY_CORRECTED_TO_19_ORIGINAL_INSTRUCTIONS_NOT_EXECUTED',
        sourceSHA256={'Scripts/correct_jsnow_nullable_path_inventory.py':sha(Path(__file__))},
        evidenceSHA256={str(source.relative_to(ROOT)):sha(source)},
        priorInvestigationSHA256=sha(source),priorStaticCount=20,correctedStaticCount=len(path),
        nullPathRVAs=path,skippedInstructionRVAs=skipped,rejectedControls=rejected,
        priorEvidencePreserved=True,codePreparationOrRuntimeChanged=False,gameplay=False)
    out.write_text(json.dumps(r,indent=2)+'\n');print(r['status'])

if __name__=='__main__':main()
