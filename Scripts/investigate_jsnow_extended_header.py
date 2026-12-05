#!/usr/bin/env python3
"""Inspect the actual extended header constructor and its bounded dependencies."""
import json
import check_jsnow_constructor_batch_model as core
import jsnow_post_stop_requests as reader

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    folder=BASE/'gta-header-initializer-startup-v1';prep=BASE/'gta-header-initializer-code-v1'
    output=BASE/'extended-header-investigation-v1.json';assert not output.exists()
    receipt=read(folder/'receipt.json');core.verify_files(folder,receipt)
    assert receipt['status']=='ORIGINAL_GTA_HEADER_INITIALIZER_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert receipt['comparison']['all30556PriorAPIRecordsCompared']
    tail=read(BASE/'header-initializer-api-tail-qualified-v1.json');core.verify_files(BASE,tail)
    assert tail['captureReceiptSHA256']==sha(folder/'receipt.json')
    raw=receipt['result'];assert raw==read(folder/'reentry.stdout')and raw['resumeAddress']=='0x1404f27d8'
    manifest=read(prep/'prepared/manifest.json');assert sha(prep/'prepared/manifest.json')==receipt['manifestSHA256']
    spans=reader._paired_spans(raw)
    for line in(folder/'post-stop-responses.jsonl').read_text().splitlines():
        item=json.loads(line)
        if item.get('accepted'):
            assert item['matchedReadableCopies']and item['first']==item['second']
            w=item['first'];spans.append((int(w['address'],16),bytes.fromhex(w['hex']),'post-stop/'+str(item['sequence'])))
    functions=[]
    ranges=((0x4f27d8,211,True),(0x13c00c,403,False),(0x17fa3d0,135,False),(0x17fa8d8,97,False),
            (0x3f6f94,58,True),(0x130f5ac,9,False),(0x130f654,1,False),(0x12f43ac,8,True))
    for start,length,admit in ranges:
        code=reader._captured(spans,0x140000000+start,length)
        # Header's already qualified fill/copy bodies need not be read again:
        # retain their independently sealed earlier matching bytes verbatim.
        if len(code)!=length and not admit:
            previous=read(BASE/'header-initializer-investigation-v2.json')
            old=next(f for f in previous['functions']if f['rva']==start)
            code=bytes.fromhex(old['hex']);assert len(code)==length
            witness='previous paired helper capture; exact prepared bytes unchanged'
        else:witness='current same-stop paired image capture'
        assert len(code)==length
        decoder=reader._StreamDecoder();instructions=[];at=0
        try:
            while at<len(code):
                op=decoder.one(code[at:at+15]);n=op['length'];assert at+n<=len(code)
                instructions.append(dict(rva=start+at,hex=code[at:at+n].hex(),decode=op));at+=n
        finally:decoder.close()
        if not admit:
            for op in instructions:
                current=manifest['operations'][str(op['rva'])]
                assert current['bytes']==current['guardExpectedBytes']==op['hex']and current.get('control')!='unsupported'
        functions.append(dict(rva=start,hex=code.hex(),instructions=instructions,admitNewCoverage=admit,codeWitness=witness))
    obj=reader._captured(spans,0x14221a250,2912);assert len(obj)==2912
    assert obj[0xb28:0xb38]==bytes(16)
    literal=reader._captured(spans,0x1419c2240,1);assert literal==b'\0'
    values=read(BASE/'header-initializer-investigation-v2.json')['currentInputs']
    values=dict(values,currentObject=dict(address='0x14221a250',bytes=2912,hex=obj.hex()))
    result=dict(status='ORIGINAL_EXTENDED_HEADER_AND_ZERO_COUNT_DEPENDENCIES_INSPECTED_NOT_EXECUTED',
        sourceSHA256={name:sha(ROOT/name)for name in ('Scripts/investigate_jsnow_extended_header.py','Scripts/jsnow_post_stop_requests.py')},
        captureReceiptSHA256=sha(folder/'receipt.json'),captureStdoutSHA256=sha(folder/'reentry.stdout'),
        priorPreparationReceiptSHA256=sha(prep/'receipt.json'),priorManifestSHA256=sha(prep/'prepared/manifest.json'),
        parentHeaderInvestigationSHA256=sha(BASE/'header-initializer-investigation-v2.json'),
        parentHeaderQualificationSHA256=sha(BASE/'header-initializer-qualified-v1/receipt.json'),
        originalSHA256=receipt['gameSHA256'],decoderSHA256=reader.DECODER_SHA256,functions=functions,
        addedBytes=sum(len(bytes.fromhex(f['hex']))for f in functions if f['admitNewCoverage']),
        addedOriginalInstructions=sum(len(f['instructions'])for f in functions if f['admitNewCoverage']),
        currentInputs=values,headerLiteralInputsFromPreviousCaptureNotCurrentOracle=True,
        currentObjectFullyPaired=True,currentEmptyVectorPointerAndCount=0,
        currentEmptyStringLiteral=dict(address='0x1419c2240',hex='00'),
        observedCallerBehavior=['Calls the already qualified403-byte header constructor.',
            'Sets three string lengths to0 and calls their existing helper with R8D=0, whose exact path is TEST/JZ/RET.',
            'Reads the captured empty vector, calls the original58-byte erase helper, and clears its field.',
            'Calls an8-byte helper with RDX=0; TEST/JNZ/XOR/RET returns0 without an external service.'],
        newExplicitUnknownCoverageStop=0x12f43b4,
        nextRequirements=['Qualify the211-byte caller, original58-byte vector eraser and8-byte zero branch together with existing helpers.',
            'Admit only those277 original bytes; nonzero/unqualified branches retain explicit coverage stops.',
            'Replay original entry under unchanged limits and compare all30563 handled API records before reporting progress.'],
        newRuntimeAPIRequired=False,unknownGameResultsInvented=False,originalGamePatched=False,
        gameFrameProduced=False,phoneUsed=False,startupComplete=False)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(status=result['status'],addedBytes=result['addedBytes'],instructions=result['addedOriginalInstructions'],
                         fixtureInstructions=sum(len(f['instructions'])for f in functions))))


if __name__=='__main__':main()
