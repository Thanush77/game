#!/usr/bin/env python3
"""Check the four actually reached qword-clear/return/MOV/CALL operations.

Cross-run clock words must match exact own-run API outputs and their addresses;
no generic timer mask or unexplained stack difference is accepted.
"""
import argparse
import json
import mmap
from pathlib import Path
import re
import sys

sys.dont_write_bytecode=True
import check_jsnow_constructor_batch_model as core
from plan_jsnow_observed_windows import field
ROOT,BASE,sha=core.ROOT,core.BASE,core.sha


def counters(path):
    found={}
    with path.open('rb')as stream,mmap.mmap(stream.fileno(),0,access=mmap.ACCESS_READ)as data:
        for hit in re.finditer(rb'"function"\s*:\s*"QueryPerformanceCounter"',data):
            begin=data.rfind(b'{"call":',max(0,hit.start()-8192),hit.start());assert begin>=0
            obj,_=json.JSONDecoder().raw_decode(data[begin:begin+16384].decode())
            assert obj['function']=='QueryPerformanceCounter'and obj['call']not in found
            found[obj['call']]=obj
    return found


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('before','after','output'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();before,after,out=[getattr(args,n).resolve()for n in ('before','after','output')]
    for p in (before,after,out):p.relative_to(BASE)
    assert not out.exists()
    sources=(Path(__file__),ROOT/'Scripts/plan_jsnow_observed_windows.py')
    inputs=[f/n for f in (before,after)for n in ('receipt.json','reentry.stdout','post-stop-responses.jsonl')]
    report=dict(status='INCOMPLETE',sourceSHA256={str(p.relative_to(ROOT)):sha(p)for p in sources},
        evidenceSHA256={str(p.relative_to(ROOT)):sha(p)for p in inputs},runtimeChanged=False,
        blanketClockMask=False,rawEvidenceChanged=False,wholeWindowsOracle=False,gameFrameProduced=False)
    try:
        for f in (before,after):
            receipt=f/'receipt.json'
            assert field(receipt,'stage',True)=='complete'and'OBSERVED_NOT_GAMEPLAY'in field(receipt,'status',True)
            core.verify_files(f,{k:field(receipt,k,True)for k in ('sourceSHA256','artifactSHA256')})
        assert field(after/'receipt.json','previousStartupReceiptSHA256',True)==sha(before/'receipt.json')
        a,z=[field(f/'reentry.stdout','sliceSamples')[-1]for f in (before,after)]
        assert a['ip']=='0x1413a8e68'and z['ip']=='0x1407e196c'
        assert z['instructions']-a['instructions']==4 and a['apiCalls']==z['apiCalls']
        expected_regs=list(a['registers']);expected_regs[1]=expected_regs[3]
        assert z['registers']==expected_regs and a['xmm']==z['xmm']
        assert (((a['flags']&~0x8d5)|0x44)^z['flags'])&~16==0
        sa,sz=a['stackMemory'],z['stackMemory']
        assert {k:v for k,v in sa.items()if k!='hex'}=={k:v for k,v in sz.items()if k!='hex'}
        assert sa['readable']
        expected=bytearray.fromhex(sa['hex']);actual=bytes.fromhex(sz['hex']);base=int(sa['address'],16)
        off=int(a['registers'][4],16)-base;assert int.from_bytes(expected[off:off+8],'little')==0x1407da511
        expected[off:off+8]=(0x1407da519).to_bytes(8,'little')
        clocks=[counters(f/'reentry.stdout')for f in (before,after)];assert clocks[0].keys()==clocks[1].keys()
        explanations=[]
        for offset in range(0,len(expected),8):
            if expected[offset:offset+8]==actual[offset:offset+8]:continue
            address=base+offset;matches=[]
            for call,x in clocks[0].items():
                y=clocks[1][call]
                if x['outputAfter']['address']!=hex(address)or y['outputAfter']['address']!=hex(address):continue
                if x['outputAfter']['hex']!=expected[offset:offset+8].hex()or y['outputAfter']['hex']!=actual[offset:offset+8].hex():continue
                assert call<=a['apiCalls']
                for record in (x,y):
                    assert record['handled']==1 and record['raxAfter']=='0x1'and record['arguments'][0]==hex(address)
                    assert record['outputAfter']['readable']and record['outputAfter']['bytes']==8
                    assert int.from_bytes(bytes.fromhex(record['outputAfter']['hex']),'little')>0
                matches.append(call)
            assert len(matches)==1,(hex(address),matches)
            explanations.append(dict(address=hex(address),call=matches[0],beforeHex=expected[offset:offset+8].hex(),afterHex=actual[offset:offset+8].hex()))
            expected[offset:offset+8]=actual[offset:offset+8]
        assert bytes(expected)==actual
        pages=[]
        for f in (before,after):
            rows=[json.loads(line)for line in (f/'post-stop-responses.jsonl').read_text().splitlines()]
            row=next(r for r in rows if r.get('accepted')and r['first']['address']=='0x142609000')
            assert row['first']==row['second']and row['first']['readable']and row['first']['bytes']==4096
            pages.append(bytes.fromhex(row['first']['hex']))
        expected=bytearray(pages[0]);old_value=expected[0x93c:0x944].hex();expected[0x93c:0x944]=b'\0'*8
        report['rawObjectPageDifferences']=[i for i,(x,y)in enumerate(zip(expected,pages[1],strict=True))if x!=y]
        assert bytes(expected)==pages[1]
        report.update(status='ACTUAL_FOUR_STEP_CLEAR_CALL_REGISTERS_FLAGS_STACK_AND_OBJECT_PAGE_CHECKED_NOT_GAMEPLAY',
            instructionPath=['0x1413a8e68','0x1413a8e6d','0x1407da511','0x1407da514'],nextActualStop=z['ip'],
            nativeBudgetDelta=4,newAPIRecords=0,all16GeneralAndVectorRegistersCompared=True,
            definedFlagsCompared=True,undefinedAFOnlyAfterAND=True,wholeCapturedStackCompared=True,
            exactClockWordExplanations=explanations,whole4096ByteObjectPageCompared=True,
            clearedAddress='0x14260993c',clearedBeforeHex=old_value,
            initialCommonCheckpointOnlyClockListRejected=True,
            laterClock33321RequiresOwnFinalTraceBinding=True)
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ('status','nativeBudgetDelta','exactClockWordExplanations')}))


if __name__=='__main__':main()
