#!/usr/bin/env python3
"""Seal the next actual constructor boundary and its still-missing input evidence."""
import json
from pathlib import Path

import check_jsnow_constructor_batch_model as core
import jsnow_post_stop_requests as reader

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
FOLDER = BASE/'gta-record-array-startup-v1'
START, LENGTH = 0x13c00c, 403


def main():
    output = BASE/'header-initializer-investigation-v1.json'
    assert not output.exists()
    receipt = read(FOLDER/'receipt.json')
    core.verify_files(FOLDER, receipt)
    raw = receipt['result']
    assert raw == read(FOLDER/'reentry.stdout') and raw['status'] == 10
    assert raw['resumeAddress'] == raw['stopTarget'] == raw['stopAddress'] == '0x14013c00c'
    assert receipt['comparison']['all29963PriorAPIRecordsCompared']
    manifest_path = BASE/'gta-record-array-code-v1/prepared/manifest.json'
    manifest = read(manifest_path)
    assert sha(manifest_path) == receipt['manifestSHA256']
    assert manifest['operations'][str(START)].get('codeWindowRequired')
    spans = reader._paired_spans(raw)
    responses = [json.loads(line) for line in (FOLDER/'post-stop-responses.jsonl').read_text().splitlines()]
    for item in responses:
        if item.get('matchedReadableCopies'):
            assert item['first'] == item['second']
            view = item['first']
            spans.append((int(view['address'],16), bytes.fromhex(view['hex']), 'post-stop-reader/'+str(item['sequence'])))
    code = reader._captured(spans, 0x140000000+START, LENGTH)
    assert len(code) == LENGTH
    decoder = reader._StreamDecoder()
    instructions, calls, relative_inputs = [], [], []
    at = 0
    try:
        while at < len(code):
            operation = decoder.one(code[at:at+15])
            size, rva = operation['length'], START+at
            assert at+size <= len(code)
            instructions.append(dict(rva=rva, hex=code[at:at+size].hex(), decode=operation))
            if operation['opcode'] in (0xe8,0xe9):
                target = rva+size+operation['displacement']
                calls.append(dict(sourceRVA=rva, targetRVA=target,
                    tailTransfer=operation['opcode']==0xe9,
                    currentlyPrepared=target in set(map(int,manifest['operations'])),
                    pairedCapturedPrefixBytes=len(reader._captured(spans,0x140000000+target,64)),
                    currentPathNotExecuted=True))
            if operation.get('ripRelative'):
                address = 0x140000000+rva+size+operation['displacement']
                relative_inputs.append(dict(sourceRVA=rva, address=hex(address),
                    opcode=operation['opcode'], width=operation['width'],
                    pairedBytesAvailable=len(reader._captured(spans,address,max(1,operation['width'])))))
            at += size
    finally:
        decoder.close()
    assert calls[-1]['tailTransfer'] and len(calls)==8
    assert {item['targetRVA'] for item in calls} == {0x17fa3d0,0x17fa8d8}
    assert [(item['address'],item['pairedBytesAvailable']) for item in relative_inputs] == [
        ('0x141f25b28',0),('0x1419c5720',0),('0x1419c5730',0)]
    final = raw['sliceSamples'][-1]
    obj = int(final['registers'][1],16)
    assert obj==0x1421f5330 and len(reader._captured(spans,obj,0xad0))==0xad0
    feature = next(item['window'] for item in raw['terminalImageObservation']['windows']
                   if item.get('window',{}).get('address')=='0x142f7660c')
    assert feature['readable'] and feature['bytes']==4 and feature['hex']=='02000000'
    result = dict(status='NEXT_ORIGINAL_HEADER_INITIALIZER_CAPTURED_DEPENDENCIES_IDENTIFIED_NOT_PREPARED',
        sourceSHA256={name:sha(ROOT/name) for name in ('Scripts/investigate_jsnow_header_initializer.py',
                                                    'Scripts/jsnow_post_stop_requests.py')},
        captureReceiptSHA256=sha(FOLDER/'receipt.json'), manifestSHA256=sha(manifest_path),
        originalSHA256=receipt['gameSHA256'], startRVA=START, bytes=LENGTH,
        originalHex=code.hex(), instructions=instructions, originalTransfers=calls,
        unobservedRIPRelativeInputs=relative_inputs,
        currentObject=dict(address=hex(obj), fullyPairedCapturedBytes=0xad0,
            inferredGameStructureName=None, literalFirstDWORD='0x52504c59', literalSizeDWORD='0xad0'),
        featureCell=dict(**feature, sameRunPaired=False, value=2,
                         helperBranchStillRequiresQualification=True),
        literalCallerFillLengths=[32,128,128,2048,128,128],
        literalCallerStringBounds=[12,9],
        requiredDataPages=[dict(address='0x141f25000',bytes=4096),dict(address='0x1419c5000',bytes=4096)],
        rankedNextRequirements=[
            'Retain/acquire the actual input DWORD and two bounded source strings; never replace missing input with a guessed default.',
            'Qualify the exact403-byte caller and original fill/copy helpers, including the observed feature-selected path and explicit rejected/error paths.',
            'Admit only qualified guarded original coverage, then replay entry and compare all30556 handled records plus retained CPU checkpoints.',
            'Continue complete initialization, graphics and first-original-scene validation before playable Telegram delivery.'],
        codeAdded=False, runtimeChanged=False, helperReturnInvented=False, originalGameChanged=False,
        startupComplete=False, graphicsInitialized=False, gameFrameProduced=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(status=result['status'], bytes=LENGTH, instructions=len(instructions), missingInputRanges=3)))


if __name__ == '__main__':
    main()
