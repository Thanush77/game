#!/usr/bin/env python3
"""Inspect the reached original fixed-count initializer and its direct wrapper."""
import json
import struct
import sys
from pathlib import Path

import check_jsnow_constructor_batch_model as core
import jsnow_post_stop_requests as reader

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
CAPTURE = BASE/'gta-field-reset-startup-v1'
PREPARATION = BASE/'gta-field-reset-code-v1'


def main():
    out = BASE/'record-array-investigation-v1.json'
    assert not out.exists()
    receipt = read(CAPTURE/'receipt.json')
    core.verify_files(CAPTURE, receipt)
    raw = receipt['result']
    assert raw == read(CAPTURE/'reentry.stdout')
    assert receipt['comparison']['all29907PriorAPIRecordsCompared']
    assert raw['resumeAddress'] == raw['stopAddress'] == raw['stopTarget'] == '0x14049e7d0'
    assert raw['status'] == 10 and not raw['apiTraceTruncated']
    manifest = read(PREPARATION/'prepared/manifest.json')
    assert receipt['manifestSHA256'] == sha(PREPARATION/'prepared/manifest.json')
    spans = reader._paired_spans(raw)
    decoder = reader._StreamDecoder()
    functions = []
    try:
        for start, length, count in ((0x49e7d0, 56, 14), (0x49e808, 79, 18)):
            data = reader._captured(spans, 0x140000000+start, length)
            assert len(data) == length
            at, instructions, calls = 0, [], []
            while at < length:
                operation = decoder.one(data[at:at+15])
                size = operation['length']
                assert at+size <= length
                instructions.append(dict(rva=start+at, hex=data[at:at+size].hex(), decode=operation))
                if operation['opcode'] == 0xe8:
                    calls.append(dict(sourceRVA=start+at, targetRVA=start+at+size+operation['displacement']))
                at += size
            assert len(instructions) == count and instructions[-1]['hex'] == 'c3'
            functions.append(dict(rva=start, hex=data.hex(), instructions=instructions, directCalls=calls))
    finally:
        decoder.close()
    assert functions[0]['directCalls'] == []
    assert functions[1]['directCalls'] == [dict(sourceRVA=0x49e811, targetRVA=0x49e7d0)]
    for function in functions:
        assert manifest['operations'][str(function['rva'])].get('codeWindowRequired')
    # Retain the actual caller stack; do not infer a later wrapper was executed.
    final = raw['sliceSamples'][-1]
    stack = final['stackMemory']
    rsp = int(final['registers'][4], 16)
    payload = bytes.fromhex(stack['hex'])
    returned_to = struct.unpack_from('<Q', payload, rsp-int(stack['address'], 16))[0]
    assert returned_to == 0x140463365
    call = manifest['operations'][str(returned_to-0x140000000-5)]
    assert call['control'] == 'call' and call['callTarget'] == 0x49e7d0
    result = dict(status='PAIRED_REACHED_RECORD_ARRAY_AND_DIRECT_WRAPPER_INSPECTED_NOT_EXECUTED',
        sourceSHA256={name:sha(ROOT/name) for name in ('Scripts/investigate_jsnow_record_array.py',
                                                    'Scripts/jsnow_post_stop_requests.py')},
        captureReceiptSHA256=sha(CAPTURE/'receipt.json'), captureStdoutSHA256=sha(CAPTURE/'reentry.stdout'),
        priorPreparationReceiptSHA256=sha(PREPARATION/'receipt.json'),
        priorManifestSHA256=sha(PREPARATION/'prepared/manifest.json'), originalSHA256=receipt['gameSHA256'],
        decoderSHA256=sha(reader.DECODER), functions=functions,
        actualReachedRVA=0x49e7d0, wrapperActuallyReached=False,
        actualCaller=dict(returnAddress=hex(returned_to), sourceRVA=returned_to-0x140000000-5),
        literalBehavior=dict(records=32, strideBytes=156, recordStartOffset=16,
            loopInstructions=9, firstRoutineInstructions=293, wrapperPlusFirstInstructions=311,
            firstRoutineRequiredObjectBytes=5001, wrapperRequiredObjectBytes=5088,
            originalBytesTotal=135, staticInstructionsTotal=32,
            externalCalls=[], freshGameResultsInvented=False),
        inputWitness=dict(address=final['registers'][1], initialCapturedBytes=256,
            full5001Or5088BytesCaptured=False,
            noUnreadCapturedBytesAssumedZero=True,
            runtimeMustCheckEveryOriginalReadAndWrite=True),
        nextAction='Qualify original Intel output/preserved gaps/flags/stack for both exact bodies, then prepare guarded coverage; do not infer full initialization.',
        startupComplete=False, graphicsInitialized=False, gameFrameProduced=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    out.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(dict(status=result['status'], functions=2, bytes=135, instructions=32)))


if __name__ == '__main__':
    main()
