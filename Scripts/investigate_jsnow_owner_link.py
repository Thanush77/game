#!/usr/bin/env python3
"""Bind the original indirect call, actual vtable slot and seven-byte owner setter."""
import sys
sys.dont_write_bytecode=True
import json,struct
from pathlib import Path
import check_jsnow_constructor_batch_model as core
from jsnow_post_stop_requests import _paired_spans,_captured,_StreamDecoder
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
START,IMAGE=0x7d575c,0x140000000

def main():
    capture=BASE/'gta-type-factory-startup-v1';parent=BASE/'gta-type-factory-code-v2';out=BASE/'owner-link-investigation-v1.json';assert not out.exists()
    names=('Scripts/investigate_jsnow_owner_link.py','Scripts/jsnow_post_stop_requests.py','Scripts/check_jsnow_constructor_batch_model.py')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},evidenceSHA256={},
        newBodyExecuted=False,runtimeChanged=False,originalGamePatched=False,heapPayloadCaptured=False,gameFrameProduced=False,phoneUsed=False)
    def load(p):r['evidenceSHA256'][str(p.relative_to(ROOT))]=sha(p);return read(p)
    try:
        receipt=load(capture/'receipt.json');core.verify_files(capture,receipt)
        assert receipt['stage']=='complete'and receipt['comparison']['allPriorAPIRecordsCompared']and receipt['comparison']['priorAPIRecordsCompared']==33103
        raw=load(capture/'reentry.stdout');assert raw==receipt['result']and raw['status']==6 and raw['resumeAddress']=='0x1407d30e8'and raw['stopTarget']==hex(IMAGE+START)
        assert not raw['apiTraceTruncated']and not raw['observationWallLimitReached']
        tail=load(BASE/'type-factory-api-tail-qualified-v1.json');core.verify_files(BASE,tail)
        assert tail['captureReceiptSHA256']==sha(capture/'receipt.json')and tail['records']==2
        snapshots=load(BASE/'type-factory-snapshot-differences-qualified-v1.json');core.verify_files(BASE,snapshots)
        for proof in(tail,snapshots):
            for n,h in proof.get('evidenceSHA256',{}).items():assert sha(ROOT/n)==h
        recipe=load(parent/'receipt.json');core.verify_files(parent,recipe);m=load(parent/'prepared/manifest.json')
        assert sha(parent/'receipt.json')==receipt['preparedReceiptSHA256']and sha(parent/'prepared/manifest.json')==receipt['manifestSHA256']
        assert str(START)not in m['operations']and START not in{v['rva']for v in m['executionEntryRoots']}
        original=Path(receipt['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==m['inputSHA256']==receipt['gameSHA256']
        r['evidenceSHA256'][str(original.relative_to(ROOT))]=sha(original)
        path=capture/'post-stop-responses.jsonl';r['evidenceSHA256'][str(path.relative_to(ROOT))]=sha(path);responses=[json.loads(x)for x in path.read_text().splitlines()]
        assert responses[-1]['closed']and responses[-1]['cpuResultAndSnapshotUnchanged']and not responses[-1]['guestExecutionResumed']
        spans=_paired_spans(raw)+_paired_spans(dict(responses=responses));snap=raw['sliceSamples'][-1];regs=list(map(lambda v:int(v,16),snap['registers']))
        assert regs[0]==regs[1]==0x3000003900 and regs[2]==regs[3]==0x1425bbb70 and regs[8]==0x141a4a380 and regs[4]==0x7000ff10
        caller=m['operations'][str(0x7d30e8)];assert caller['control']=='indirect-call'and caller['bytes']==caller['guardExpectedBytes']=='41ff5008'
        assert caller['base']==8 and caller['index']==-1 and caller['displacement']==8
        assert _captured(spans,0x1407d30e8,4).hex()==caller['bytes']
        slot=regs[8]+8;table=_captured(spans,regs[8],16);assert len(table)==16 and struct.unpack_from('<Q',table,8)[0]==IMAGE+START
        code=_captured(spans,IMAGE+START,7);assert code.hex()=='48895108b001c3'
        decoder=_StreamDecoder();at=0;items=[]
        try:
            while at<7:
                op=decoder.one(code[at:at+15]);n=op['length'];op['bytes']=code[at:at+n].hex();assert op['allowed']
                items.append(dict(rva=START+at,address=hex(IMAGE+START+at),hex=op['bytes'],decoded=op,successors=[]if op['opcode']==0xc3 else[START+at+n],control='return'if op['opcode']==0xc3 else'ordinary'))
                at+=n
        finally:decoder.close()
        assert [i['hex']for i in items]==['48895108','b001','c3']and at==7
        assert 0x1407d30ec in m['returnSites']
        stack=snap['stackMemory'];data=bytes.fromhex(stack['hex']);off=regs[4]-int(stack['address'],16)
        assert stack['readable']and off==64 and len(data)==stack['bytes']
        r.update(status='PAIRED_ORIGINAL_OWNER_SETTER_AND_OBSERVED_VTABLE_ENTRY_INSPECTED_NOT_PREPARED_OR_EXECUTED',
            captureReceiptSHA256=sha(capture/'receipt.json'),preparationReceiptSHA256=sha(parent/'receipt.json'),manifestSHA256=receipt['manifestSHA256'],
            originalSHA256=m['inputSHA256'],decoderSHA256=m['decoderSHA256'],address=hex(IMAGE+START),rva=START,bytes=7,hex=code.hex(),instructions=items,
            finalCPUSnapshot=snap,actualObject=hex(regs[1]),actualOwner=hex(regs[2]),actualVtable=hex(regs[8]),
            actualVtableSlot=dict(address=hex(slot),bytes=8,hex=table[8:].hex(),target=hex(IMAGE+START)),retainedCaller=caller,
            expectedCallReturnAddress='0x1407d30ec',callNotYetPushedBeforeCONTROL=True,
            behavior='Store RDX at RCX+8; replace AL with 1 preserving upper RAX and all flags; RET.',
            originalUnwindEntryRequiredForLeaf=False,leafExtentEstablishedByExactDecodedRET=True,
            oneObservedIndirectRootNeedsAdmission=True,callbackRegistrationNotGameInitialization=True,wholeWindowsOracle=False)
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        assert all(sha(ROOT/n)==h for n,h in r['evidenceSHA256'].items())
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:out.write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in('status','bytes','actualObject','actualOwner')}))

if __name__=='__main__':main()
