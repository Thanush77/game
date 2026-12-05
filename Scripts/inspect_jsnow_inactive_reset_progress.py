#!/usr/bin/env python3
"""Check the retained reset/caller path against its actual input/output state.

This is a bounded trace consistency audit, not instruction execution, a complete
Windows oracle, or evidence for game initialization or graphics.
"""
import argparse
import json
import struct
from pathlib import Path
from jsnow_object_dependencies import ROOT, BASE, read, sha
import check_jsnow_constructor_batch_model as core

BEFORE=BASE/'gta-scalar-setting-startup-v1'
AFTER=BASE/'gta-inactive-reset-startup-v1'
PREPARED=BASE/'gta-inactive-reset-code-v1'
BASE_ADDRESS=0x140000000


def audit(before, after, operations):
    a,b=before['result'],after['result'];x,y=a['sliceSamples'][-1],b['sliceSamples'][-1]
    assert a['status']==b['status']==10
    assert a['resumeAddress']=='0x14019f374' and b['resumeAddress']=='0x14019f314'
    assert after['comparison']['all27034PriorAPIRecordsCompared']
    assert b['apiCalls']==a['apiCalls'] and len(a['apiTrace'])==len(b['apiTrace'])==27034
    assert not after['additionalBackendRecords']
    assert before['originalEntryRestarted'] and after['originalEntryRestarted']
    assert not before['guestCheckpointRestored'] and not after['guestCheckpointRestored']
    regs=[int(v,16)for v in x['registers']];sp=regs[4];obj=regs[1]
    assert obj==regs[3] and regs[2]==0
    def object_view(raw):
        assert raw['terminalImageObservation']['cpuResultAndSnapshotUnchanged']
        matches=[v['window']for v in raw['terminalImageObservation']['windows']if v['requestAdmitted'] and v['window']['readable'] and int(v['window']['address'],16)==obj]
        assert len(matches)==1;return bytes.fromhex(matches[0]['hex'])
    old,new=object_view(a),object_view(b)
    assert len(old)>=108 and len(new)>=108
    assert int.from_bytes(old[:8],'little')==0 and int.from_bytes(old[52:56],'little')!=1
    stack=x['stackMemory'];stack_data=bytes.fromhex(stack['hex']);stack_lo=int(stack['address'],16)
    def stack_word(at):
        offset=at-stack_lo;assert stack['readable'] and 0<=offset<=len(stack_data)-8
        return int.from_bytes(stack_data[offset:offset+8],'little')
    # Real retained return tokens establish these caller continuations. Never
    # choose an arbitrary successor or supply an unknown callee's return value.
    assert stack_word(sp)==BASE_ADDRESS+0x15272b
    assert stack_word(sp+48)==BASE_ADDRESS+0x1512a6
    assert stack_word(sp+40)==obj
    path=[];at=0x19f374;returns=[0x15272b,0x1512a6]
    while at!=0x19f314:
        assert len(path)<64 and at not in path
        op=operations[str(at)];assert not op.get('codeWindowRequired')
        assert op['guardExpectedBytes']==op['bytes'];path.append(at)
        if at==0x19f383:
            assert op['bytes']=='740c';at=0x19f391
        elif at==0x19f6ed:
            assert op['bytes']=='7523';at=0x19f712
        elif op['opcode']==0xc3:at=returns.pop(0)
        elif op['opcode'] in (0xe8,0xe9):
            at+=op['length']+op['displacement']
        else:
            assert op['opcode'] not in range(0x70,0x80)
            assert op['opcode']!=0xff
            at+=op['length']
    assert not returns and len(path)==45
    assert b['nativeInstructions']-a['nativeInstructions']==len(path)==after['nativeBudgetDelta']
    assert len([at for at in path if operations[str(at)]['opcode']==0xe8])==1
    expected=bytearray(old[:108])
    def put(at,value,n):expected[at:at+n]=value.to_bytes(n,'little')
    put(8,0xc1200000c1200000,8)
    for at in (16,24,44,48,52):put(at,0xffffffff,4)
    for at in (20,40,68,88):put(at,0,4)
    put(28,0xbf800000,4);put(80,0,8);put(100,0x3f0000003f000000,8)
    assert bytes(expected)==new[:108]
    regs[0]=0x3f0000003f000000;regs[1]=regs[3]=obj;regs[4]=sp+48
    assert regs==[int(v,16)for v in y['registers']]
    assert x['xmm']==y['xmm']
    assert y['flags']==((x['flags']&~0x8d5)|0x44)
    final_stack=y['stackMemory'];lo=int(final_stack['address'],16);data=bytes.fromhex(final_stack['hex'])
    assert final_stack['readable']
    writes={sp-8:obj,sp+8:0xc1200000c1200000,sp+48:BASE_ADDRESS+0x1512d3,sp+104:0x3f0000003f000000}
    for at,value in writes.items():
        offset=at-lo;assert 0<=offset<=len(data)-8
        assert int.from_bytes(data[offset:offset+8],'little')==value
    return dict(originalInstructionPath=[hex(at+BASE_ADDRESS)for at in path],count=len(path),
        actualRegistersFlagsXMMAndSelectedStackWritesMatch=True,observedObjectPrefixBytesCompared=108,
        unexaminedAdjacentBytesNotClaimed=True,unknownCalleeReturned=False,
        callsAdded=0,originalEntryRestarted=True,rawEvidenceModified=False,wholeWindowsOracle=False)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);out=p.parse_args().output.resolve();out.relative_to(BASE);assert not out.exists()
    before,after=read(BEFORE/'receipt.json'),read(AFTER/'receipt.json')
    for folder,r in ((BEFORE,before),(AFTER,after)):core.verify_files(folder,r);assert r['result']==read(folder/'reentry.stdout')
    manifest=read(PREPARED/'prepared/manifest.json');assert sha(PREPARED/'prepared/manifest.json')==after['manifestSHA256']
    report=dict(status='ORIGINAL_INACTIVE_RESET_45_INSTRUCTION_PATH_AND_STATE_CONSISTENT_NOT_GAMEPLAY',
        beforeReceiptSHA256=sha(BEFORE/'receipt.json'),afterReceiptSHA256=sha(AFTER/'receipt.json'),
        manifestSHA256=sha(PREPARED/'prepared/manifest.json'),sourceSHA256={'Scripts/inspect_jsnow_inactive_reset_progress.py':sha(__file__)},
        audit=audit(before,after,manifest['operations']),originalScene=False,phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status=report['status'],count=report['audit']['count'])))


if __name__=='__main__':main()
