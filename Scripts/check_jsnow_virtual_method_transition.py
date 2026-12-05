#!/usr/bin/env python3
"""Check the actual 17-unit transition using registers, stack and captured object.

This validates observed state against the original method's bounded prefix.
The parent's child-pointer/count cells were not separately captured; this is
not a whole-Windows oracle or proof of unobserved reads.
"""
import argparse
import copy
import json
from pathlib import Path
import check_jsnow_constructor_batch_model as core

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha


def validate(before, after):
    assert after['nativeInstructions']-before['nativeInstructions'] == 17
    assert after['apiCalls'] == before['apiCalls'] and len(after['apiTrace']) == len(before['apiTrace']) == 29244
    assert after['status'] == 6 and after['resumeAddress'] == '0x1412e19ab' and after['stopTarget'] == '0x1412e5508'
    a, b = before['sliceSamples'][-1], after['sliceSamples'][-1]
    old, actual = ([int(v,16) for v in s['registers']] for s in (a,b))
    child_before = next(w['window'] for w in before['terminalImageObservation']['windows'] if w['window']['address'] == '0x141f19190')
    child_after = next(w['window'] for w in after['terminalImageObservation']['windows'] if w['window']['address'] == '0x141f19190')
    assert child_before == child_after and child_before['readable'] and child_before['bytes'] == 1024
    expected = old[:]
    expected[0] = int.from_bytes(bytes.fromhex(child_before['hex'])[:8],'little')
    expected[1] = int(child_before['address'],16)
    expected[3] = 0;expected[4] -= 48;expected[5] = old[2];expected[6] = old[1]+8;expected[7] = old[1]
    assert actual == expected and b['xmm'] == a['xmm']
    flags = b['flags'];assert not(flags&0x40) and bool(flags&0x80) == bool(flags&0x800)
    assert not(flags&1) and (flags&~0x8d5) == (a['flags']&~0x8d5)
    left, right = a['stackMemory'], b['stackMemory']
    assert left['readable'] and right['readable']
    lbase, rbase = int(left['address'],16), int(right['address'],16)
    lraw, rraw = bytes.fromhex(left['hex']), bytes.fromhex(right['hex'])
    writes = {old[4]-8:0x140001349,old[4]:old[3],old[4]+8:old[5],old[4]+16:old[6],old[4]-16:old[7]}
    for address,value in writes.items():
        offset = address-rbase;assert 0 <= offset and offset+8 <= len(rraw)
        assert int.from_bytes(rraw[offset:offset+8],'little') == value
    changed = {at for address in writes for at in range(address,address+8)}
    for address in range(max(lbase,rbase),min(lbase+len(lraw),rbase+len(rraw))):
        if address not in changed:assert lraw[address-lbase] == rraw[address-rbase]
    return dict(exactAdditionalNativeBudgetUnits=17,apiRecordsUnchanged=29244,allSixteenRegistersCompared=True,
                xmmRegistersUnchanged=True,stackWritesChecked=len(writes),overlappingOtherStackBytesUnchanged=True,
                unknownChildCallHasNotPushedFrame=True,childObject1024BytesUnchanged=True,
                positiveCountBranchFlagsConsistent=True,parentCountAndChildPointerCellsIndependentlyCaptured=False,
                exactParityOfUncapturedCountNotClaimed=True,wholeWindowsOracle=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    out=parser.parse_args().output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    previous=BASE/'gta-object-page-startup-v1';current=BASE/'gta-virtual-method-startup-v1'
    before,after=(read(p/'reentry.stdout')for p in (previous,current))
    receipt=read(current/'receipt.json');core.verify_files(current,receipt)
    assert receipt['comparison']['all29244PriorAPIRecordsCompared'] and receipt['result'] == after
    r=dict(status='INCOMPLETE',sourceSHA256={str(Path(__file__).relative_to(ROOT)):sha(Path(__file__))},
           previousCaptureSHA256=sha(previous/'receipt.json'),captureReceiptSHA256=sha(current/'receipt.json'),
           gameFrameProduced=False,phoneUsed=False,rawEvidenceModified=False,alteredEvidenceRejected=[])
    try:
        r['proof']=validate(before,after)
        def register(x,index,value):x['sliceSamples'][-1]['registers'][index]=value
        def stack_word(x,address,value):
            s=x['sliceSamples'][-1]['stackMemory'];data=bytearray.fromhex(s['hex']);offset=address-int(s['address'],16)
            data[offset:offset+8]=value.to_bytes(8,'little');s['hex']=data.hex()
        edits={'budget':lambda x:x.update(nativeInstructions=x['nativeInstructions']+1),
               'rsp':lambda x:register(x,4,'0x7000fe28'),
               'index':lambda x:register(x,3,'0x1'),
               'vtable':lambda x:register(x,0,'0x0'),
               'return':lambda x:stack_word(x,0x7000fe58,0),
               'saved-register':lambda x:stack_word(x,0x7000fe68,0),
               'unknown-callee-frame':lambda x:stack_word(x,0x7000fe28,0x1412e19b1),
               'xmm':lambda x:x['sliceSamples'][-1]['xmm'].__setitem__(0,'00'*16),
               'branch-flags':lambda x:x['sliceSamples'][-1].update(flags=0x242)}
        for label,mutate in edits.items():
            bad=dict(after,sliceSamples=after['sliceSamples'][:-1]+[copy.deepcopy(after['sliceSamples'][-1])]);mutate(bad)
            try:validate(before,bad)
            except (AssertionError,KeyError,ValueError,TypeError):r['alteredEvidenceRejected'].append(label)
            else:raise AssertionError('Changed state accepted: '+label)
        r['status']='ACTUAL_VIRTUAL_METHOD_REGISTER_STACK_TRANSITION_CHECKED_NOT_GAMEPLAY'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'qualifier-source.py').write_bytes(Path(__file__).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],proof=r['proof'],rejected=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()
