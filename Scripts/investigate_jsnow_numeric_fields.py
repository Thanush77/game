#!/usr/bin/env python3
"""Inspect the stopped original straight-line numeric packing routine."""
import json
import check_jsnow_constructor_batch_model as core
import jsnow_post_stop_requests as reader

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    folder=BASE/'gta-extended-header-reconciled-v1';prepared=BASE/'gta-extended-header-code-v1'
    output=BASE/'numeric-fields-investigation-v1.json';assert not output.exists()
    receipt=read(folder/'receipt.json');core.verify_files(folder,receipt)
    assert receipt['recordedChildClosureValidated'] and receipt['comparison']['all30563PriorAPIRecordsCompared']
    assert sha(prepared/'prepared/manifest.json')==receipt['manifestSHA256']
    original_receipt=read(receipt['interruptedReceiptPath'])
    assert sha(receipt['interruptedReceiptPath'])==receipt['interruptedReceiptSHA256']
    source_folder=__import__('pathlib').Path(receipt['interruptedReceiptPath']).parent
    for name,digest in receipt['interruptedArtifactsSHA256'].items():assert sha(source_folder/name)==digest
    result=receipt['result'];assert result==read(folder/'reentry.stdout')
    assert result['status']==9 and result['resumeAddress']=='0x141959042'
    manifest=read(prepared/'prepared/manifest.json');spans=reader._paired_spans(result)
    for line in(folder/'post-stop-responses.jsonl').read_text().splitlines():
        response=json.loads(line)
        if response.get('accepted'):
            assert response['matchedReadableCopies']and response['first']==response['second']
            view=response['first'];spans.append((int(view['address'],16),bytes.fromhex(view['hex']),'post-stop/'+str(response['sequence'])))
    start,length=0x141959042,721;code=reader._captured(spans,start,length)
    assert len(code)==length
    decoder=reader._StreamDecoder();at=0;instructions=[];memory={}
    try:
        while at<len(code):
            op=decoder.one(code[at:at+15]);n=op['length'];assert at+n<=len(code)
            assert op['opcode']not in (0xe8,0xe9,0xeb,0xff)and not(0x70<=op['opcode']<0x80 or 0x180<=op['opcode']<0x190)
            if op['opcode']==0xc3:assert at+n==len(code)
            item=dict(rva=start+at-0x140000000,hex=code[at:at+n].hex(),decode=op);instructions.append(item)
            if op.get('ripRelative'):
                address=start+at+n+op['displacement'];write=op['opcode']==0x89;count=4 if write else 16
                value=reader._captured(spans,address,count);assert len(value)==count
                memory[address]=dict(address=hex(address),bytes=count,hex=value.hex(),write=write)
            at+=n
    finally:decoder.close()
    assert len(instructions)==197 and instructions[-1]['decode']['opcode']==0xc3
    from jsnow_packed_float_int import floating,vector
    special=[dict(rva=op['rva'],hex=op['hex'])for op in instructions
        if floating(dict(op['decode'],bytes=op['hex']),0)or vector(dict(op['decode'],bytes=op['hex']),0)]
    assert len([v for v in special if v['hex']=='f30f5bc8'])==8
    writes=sorted(v for v in memory if memory[v]['write'])
    assert writes==list(range(0x1422b1310,0x1422b1330,4))
    reads=[memory[v]for v in sorted(memory)if not memory[v]['write']]
    assert len(reads)==2
    old=manifest['operations'][str(start-0x140000000)]
    assert old['control']=='unsupported'and old['bytes']==old['guardExpectedBytes']=='f30f5bc8'
    report=dict(status='ORIGINAL_NUMERIC_PACKING_CONTINUATION_AND_ALL_RIP_INPUTS_INSPECTED_NOT_EXECUTED',
        sourceSHA256={name:sha(ROOT/name)for name in('Scripts/investigate_jsnow_numeric_fields.py','Scripts/jsnow_packed_float_int.py','Scripts/jsnow_post_stop_requests.py')},
        captureReceiptSHA256=sha(folder/'receipt.json'),captureStdoutSHA256=sha(folder/'reentry.stdout'),
        preparationReceiptSHA256=sha(prepared/'receipt.json'),manifestSHA256=sha(prepared/'prepared/manifest.json'),
        originalSHA256=receipt['gameSHA256'],decoderSHA256=reader.DECODER_SHA256,
        startAddress=hex(start),bytes=length,hex=code.hex(),instructions=instructions,
        newInstructionFormsAndAddresses=special,currentRIPReads=reads,currentOutputFields=[memory[v]for v in writes],
        finalCPUSnapshot=result['sliceSamples'][-1],actualMXCSRNotCaptured=True,
        observedBehavior=['Continue the reached packed float-to-integer conversion with truncation.',
            'Use byte shifts and byte extraction to combine four components into each DWORD.',
            'Read two captured vector constants and store eight consecutive fields, then return.'],
        inferredSemanticNamesNotProven=True,newRuntimeAPIRequired=False,
        directCalls=False,branches=False,originalGamePatched=False,
        nextRequirement='Add and independently qualify exact CVTTPS2DQ and PSRLDQ forms; retain byte guards and re-run original entry.',
        gameFrameProduced=False,phoneUsed=False,startupComplete=False)
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in('status','bytes','currentRIPReads','currentOutputFields')}))


if __name__=='__main__':main()
