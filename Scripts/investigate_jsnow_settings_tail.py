#!/usr/bin/env python3
"""Inspect the reached instruction split and original settings-tail continuation."""
import json
import check_jsnow_constructor_batch_model as core
import jsnow_post_stop_requests as reader

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    folder=BASE/'gta-numeric-fields-startup-v1';prepared=BASE/'gta-numeric-fields-code-v1'
    output=BASE/'settings-tail-investigation-v1.json';assert not output.exists()
    receipt=read(folder/'receipt.json');core.verify_files(folder,receipt)
    assert receipt['stage']=='complete' and receipt['comparison']['all30877PriorAPIRecordsCompared']
    assert sha(prepared/'prepared/manifest.json')==receipt['manifestSHA256']
    result=receipt['result'];assert result==read(folder/'reentry.stdout')
    assert result['status']==9 and result['resumeAddress']=='0x140505fff'
    manifest=read(prepared/'prepared/manifest.json');spans=reader._paired_spans(result)
    for line in(folder/'post-stop-responses.jsonl').read_text().splitlines():
        response=json.loads(line)
        if response.get('accepted'):
            assert response['matchedReadableCopies']and response['first']==response['second']
            view=response['first'];spans.append((int(view['address'],16),bytes.fromhex(view['hex']),'post-stop/'+str(response['sequence'])))
    start,length=0x140505fff,652;code=reader._captured(spans,start,length)
    assert len(code)==length
    decoder=reader._StreamDecoder();at=0;instructions=[];memory={}
    try:
        while at<len(code):
            op=decoder.one(code[at:at+15]);n=op['length'];assert at+n<=len(code)
            assert op['opcode']not in (0xe8,0xe9,0xeb,0xff)and not(0x70<=op['opcode']<0x80 or 0x180<=op['opcode']<0x190)
            if op['opcode']==0xc3:assert at+n==len(code)
            item=dict(rva=start+at-0x140000000,hex=code[at:at+n].hex(),decode=op);instructions.append(item)
            if op.get('ripRelative'):
                address=start+at+n+op['displacement'];write=op['opcode']==0x89
                count=4 if write or op['opcode']==0x110 and op['repeat']==3 else 16
                value=reader._captured(spans,address,count);assert len(value)==count
                memory[address]=dict(address=hex(address),bytes=count,hex=value.hex(),write=write)
            at+=n
    finally:decoder.close()
    assert len(instructions)==95 and instructions[-1]['decode']['opcode']==0xc3
    from jsnow_packed_float_int import floating,vector
    special=[dict(rva=op['rva'],hex=op['hex'])for op in instructions
        if floating(dict(op['decode'],bytes=op['hex']),0)or vector(dict(op['decode'],bytes=op['hex']),0)]
    assert special==[]
    reads=[memory[v]for v in sorted(memory)if not memory[v]['write']]
    assert len(reads)==2 and reads[0]['address']=='0x141a27240'
    assert reads[1]['address']=='0x141a2724c' and reads[1]['bytes']==4
    assert reads[1]['hex']==reads[0]['hex'][-8:]
    # The second actual load is wholly inside the first paired literal span.
    containedLiteralReads=reads[1:];reads=reads[:1]
    old=manifest['operations'][str(start-0x140000000)]
    assert old['control']=='unsupported'and old['bytes']==old['guardExpectedBytes']=='44' and old['codeWindowBoundary']
    window=next(w for w in read(prepared/'execution-windows.json')if w['rva']==0x505ff8)
    assert window['hex'].endswith('44')and len(bytes.fromhex(window['hex']))==8
    report=dict(status='ORIGINAL_SETTINGS_TAIL_SPLIT_INSTRUCTION_AND_LITERAL_INSPECTED_NOT_EXECUTED',
        sourceSHA256={name:sha(ROOT/name)for name in('Scripts/investigate_jsnow_settings_tail.py','Scripts/jsnow_packed_float_int.py','Scripts/jsnow_post_stop_requests.py')},
        captureReceiptSHA256=sha(folder/'receipt.json'),captureStdoutSHA256=sha(folder/'reentry.stdout'),
        preparationReceiptSHA256=sha(prepared/'receipt.json'),manifestSHA256=sha(prepared/'prepared/manifest.json'),
        originalSHA256=receipt['gameSHA256'],decoderSHA256=reader.DECODER_SHA256,
        startAddress=hex(start),bytes=length,hex=code.hex(),instructions=instructions,
        newInstructionFormsAndAddresses=special,currentRIPReads=reads,containedLiteralReads=containedLiteralReads,currentOutputFields=[],objectAddress=result['sliceSamples'][-1]['registers'][1],objectExtentMinimum=1136,actualFullObjectNotCaptured=True,
        finalCPUSnapshot=result['sliceSamples'][-1],actualMXCSRNotCaptured=True,
        observedBehavior=['The reached REX prefix is the first byte of a seven-byte original MOV crossing the saved window end.',
            'The captured tail contains95 instructions: constant/register stores, vector moves/shuffles and a return.',
            'It uses the current RCX object and one captured16-byte literal; no new instruction semantics or API is needed.'],
        inferredSemanticNamesNotProven=True,newRuntimeAPIRequired=False,
        directCalls=False,branches=False,originalGamePatched=False,
        nextRequirement='Extend the existing eight-byte window with matching captured bytes through RET, preserving all old bytes; qualify the original tail and re-run entry.',
        gameFrameProduced=False,phoneUsed=False,startupComplete=False)
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in('status','bytes','currentRIPReads','objectAddress')}))


if __name__=='__main__':main()
