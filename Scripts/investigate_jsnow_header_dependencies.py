#!/usr/bin/env python3
"""Inspect actual header inputs and distinguish missing coverage from existing helpers."""
import json

import check_jsnow_constructor_batch_model as core
import jsnow_post_stop_requests as reader

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
CAPTURE=BASE/'gta-header-dependencies-startup-v1'
PREPARATION=BASE/'gta-record-array-code-v1'


def main():
    output=BASE/'header-initializer-investigation-v2.json';assert not output.exists()
    receipt=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,receipt)
    assert receipt['status']=='ORIGINAL_GTA_HEADER_DEPENDENCIES_SAME_STOP_OBSERVED_NOT_GAMEPLAY'
    assert receipt['comparison']['all30556PriorAPIRecordsCompared']
    raw=receipt['result'];assert raw==read(CAPTURE/'reentry.stdout')
    manifest_path=PREPARATION/'prepared/manifest.json';manifest=read(manifest_path)
    assert sha(manifest_path)==receipt['manifestSHA256']
    spans=reader._paired_spans(raw)
    for line in (CAPTURE/'post-stop-responses.jsonl').read_text().splitlines():
        response=json.loads(line)
        if response.get('accepted'):
            assert response['matchedReadableCopies']and response['first']==response['second']
            view=response['first'];spans.append((int(view['address'],16),bytes.fromhex(view['hex']),'same-stop-read/'+str(response['sequence'])))
    functions=[]
    for start,length,admit in ((0x13c00c,403,True),(0x17fa3d0,135,False),(0x17fa8d8,97,False)):
        data=reader._captured(spans,0x140000000+start,length);assert len(data)==length
        decoder=reader._StreamDecoder();instructions=[];at=0
        try:
            while at<len(data):
                op=decoder.one(data[at:at+15]);n=op['length'];assert at+n<=len(data)
                instructions.append(dict(rva=start+at,hex=data[at:at+n].hex(),decode=op));at+=n
        finally:decoder.close()
        if not admit:
            for instruction in instructions:
                operation=manifest['operations'][str(instruction['rva'])]
                assert operation['bytes']==operation['guardExpectedBytes']==instruction['hex']
                assert operation.get('control')!='unsupported'
        else:assert manifest['operations'][str(start)].get('codeWindowRequired')
        functions.append(dict(rva=start,hex=data.hex(),instructions=instructions,admitNewCoverage=admit,
                              existingExactPreparedHelper=not admit))
    def window(address,count):
        value=reader._captured(spans,address,count);assert len(value)==count;return value
    first=window(0x1419c5720,12);second=window(0x1419c5730,9)
    # The original bounded copy includes the terminator within this capacity.
    assert 0 in first and 0 in second
    feature=window(0x142f7660c,4);assert int.from_bytes(feature,'little')&2
    original_object=window(0x1421f5330,2768)
    prior=read(BASE/'header-initializer-investigation-v1.json')
    assert functions[0]['hex']==prior['originalHex']
    result=dict(status='ORIGINAL_HEADER_INPUTS_PAIRED_EXISTING_HELPERS_IDENTIFIED_ONLY_CALLER_MISSING',
        sourceSHA256={'Scripts/investigate_jsnow_header_dependencies.py':sha(ROOT/'Scripts/investigate_jsnow_header_dependencies.py'),
                      'Scripts/jsnow_post_stop_requests.py':sha(ROOT/'Scripts/jsnow_post_stop_requests.py')},
        captureReceiptSHA256=sha(CAPTURE/'receipt.json'),captureStdoutSHA256=sha(CAPTURE/'reentry.stdout'),
        priorPreparationReceiptSHA256=sha(PREPARATION/'receipt.json'),priorManifestSHA256=sha(manifest_path),
        priorInvestigationSHA256=sha(BASE/'header-initializer-investigation-v1.json'),
        originalSHA256=receipt['gameSHA256'],decoderSHA256=reader.DECODER_SHA256,
        functions=functions,newCoverageBytes=403,newCoverageInstructions=len(functions[0]['instructions']),
        existingHelperInstructions=sum(len(f['instructions'])for f in functions[1:]),
        currentInputs=dict(dword=dict(address='0x141f25b28',hex=window(0x141f25b28,4).hex()),
            firstString=dict(address='0x1419c5720',capacity=12,hex=first.hex(),terminatorOffset=first.index(0)),
            secondString=dict(address='0x1419c5730',capacity=9,hex=second.hex(),terminatorOffset=second.index(0)),
            featureDWORD=dict(address='0x142f7660c',hex=feature.hex(),bit1Set=True),
            currentObject=dict(address='0x1421f5330',bytes=2768,hex=original_object.hex())),
        clarification='Both fill/copy helpers already have exact guarded prepared coverage. The403-byte caller is missing; no new helper implementation is justified.',
        nextFixtureHandoffs=[dict(address='0x1417fa467',why='Unqualified larger feature-clear fill path, unchanged in actual preparation.'),
            dict(address='0x141804c48',why='Original bounded-copy error helper; no guessed return.'),
            dict(address='0x14180a190',why='Original invalid-parameter callback; no guessed return.')],
        nextRequirements=['Qualify the403-byte caller together with existing fill/copy paths using exact Intel code and varied owned inputs.',
            'Add only the missing caller and retain all helper operations and guarded errors unchanged.',
            'Replay original entry once and compare all30556 API records and retained CPU checkpoints.'],
        valuesAreFromStoppedSessionNotFutureExecutionOracle=True,codeAdded=False,runtimeChanged=False,
        gameFrameProduced=False,phoneUsed=False,startupComplete=False)
    assert result['newCoverageInstructions']==80
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(status=result['status'],newInstructions=80,existingHelperInstructions=result['existingHelperInstructions'],
        stringLengths=[first.index(0),second.index(0)],feature=int.from_bytes(feature,'little'))))


if __name__=='__main__':main()
