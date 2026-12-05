#!/usr/bin/env python3
"""Bind the actual first-child range query and its conditional delegation target."""
import argparse
import json
from pathlib import Path
import select
import subprocess
import check_jsnow_constructor_batch_model as core

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
START, LENGTH = 0x12e5508, 37


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve();out.relative_to(BASE)
    assert not out.exists()
    capture = BASE/'gta-virtual-method-startup-v1'
    receipt = read(capture/'receipt.json');core.verify_files(capture, receipt)
    assert receipt['status'] == 'ORIGINAL_GTA_VIRTUAL_METHOD_STARTUP_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert receipt['comparison']['all29244PriorAPIRecordsCompared'] and receipt['nativeBudgetDelta'] == 17
    raw = read(capture/'reentry.stdout');assert raw == receipt['result']
    assert raw['status'] == 6 and raw['resumeAddress'] == '0x1412e19ab' and raw['stopTarget'] == '0x1412e5508'
    assert raw['terminalImageObservation']['cpuResultAndSnapshotUnchanged'] and raw['postStopCodeBandCPUResultAndSnapshotUnchanged']
    final = raw['sliceSamples'][-1];registers = list(map(lambda x:int(x,16), final['registers']))
    windows = [w['window'] for w in raw['terminalImageObservation']['windows'] if w['requestAdmitted'] and w['window']['readable']]
    def captured(at, n):
        window = next(w for w in windows if int(w['address'],16) <= at and at+n <= int(w['address'],16)+w['bytes'])
        offset = at-int(window['address'],16)
        return bytes.fromhex(window['hex'])[offset:offset+n]
    def paired(at, n):
        index, page = next((i,p) for i,p in enumerate(raw['postStopCodeBand']['pages']) if int(p['first']['address'],16) <= at and at+n <= int(p['first']['address'],16)+p['first']['bytes'])
        assert page['requestAdmitted'] and page['first']['readable'] and page['first'] == page['second']
        offset=at-int(page['first']['address'],16)
        return index, bytes.fromhex(page['first']['hex'])[offset:offset+n]
    target=0x140000000+START
    page_index, method=paired(target,LENGTH);assert method == captured(target,LENGTH)
    assert method.hex() == '4c8b4108498d4010483bd07215488b89180100004903c8483bd17306b801000000c333c0c3'
    assert int.from_bytes(captured(registers[0]+256,8),'little') == target
    child=registers[1];assert child == 0x141f19190 and registers[3] == 0
    base=int.from_bytes(captured(child+8,8),'little')
    extent=int.from_bytes(captured(child+0x118,8),'little')
    lower=(base+16)&((1<<64)-1);upper=(base+extent)&((1<<64)-1)
    query=registers[2];expected=lower <= query < upper;assert expected
    delegated=int.from_bytes(captured(registers[0]+80,8),'little');assert delegated == 0x1412e1bb4
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    proc=subprocess.Popen([str(decoder),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    instructions=[];offset=0
    try:
        while offset<LENGTH:
            proc.stdin.write((method[offset:offset+15]+bytes(max(0,15-(LENGTH-offset)))).hex()+'\n');proc.stdin.flush()
            assert select.select([proc.stdout],[],[],5)[0]
            operations=json.loads(proc.stdout.readline())['operations'];assert len(operations)==1
            op=operations[0];n=op['length'];assert op['allowed'] and n>0 and offset+n<=LENGTH
            instructions.append(dict(rva=START+offset,hex=method[offset:offset+n].hex(),operation=op));offset+=n
        proc.stdin.close();assert proc.wait(timeout=5)==0
    finally:
        if proc.poll()is None:proc.kill();proc.wait()
    assert len(instructions)==12
    result=dict(status='ACTUAL_CHILD_RANGE_QUERY_AND_CONDITIONAL_DELEGATION_INVESTIGATED_NOT_EXECUTED',
                sourceSHA256={str(Path(__file__).relative_to(ROOT)):sha(Path(__file__))},
                captureReceiptSHA256=sha(capture/'receipt.json'), originalInputSHA256=receipt['gameSHA256'],
                callerRVA=0x12e19ab,targetRVA=START,originalMethodHex=method.hex(),methodPageIndex=page_index,
                methodPairedCapture=True,terminalMethodMatchesPairedPage=True,rootPrepared=False,
                instructions=instructions,actualChild=hex(child),actualVtable=hex(registers[0]),actualQuery=hex(query),
                actualBase=hex(base),actualExtent=hex(extent),wrappedLower=hex(lower),wrappedUpper=hex(upper),
                ownedRangeModelPredictsTrue=expected,originalRangeFunctionActuallyExecuted=False,
                conditionalNextSlot='+0x50',conditionalNextTarget=hex(delegated),conditionalTargetActuallyReached=False,
                originalGamePatched=False,gameFrameProduced=False,phoneUsed=False)
    out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k]for k in ('status','actualQuery','wrappedLower','wrappedUpper','conditionalNextTarget')}))


if __name__=='__main__':main()
