#!/usr/bin/env python3
"""Investigate only the reached paired 16-byte object initializer."""
import argparse
import json
from pathlib import Path
import struct

import check_jsnow_constructor_batch_model as core
from jsnow_post_stop_requests import DECODER, _paired_spans, _captured, _StreamDecoder

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
START = 0x140813d5c
EXPECTED = '488d05c5d3240133d2488901895108c7410c08000000488bc1c3'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    output = parser.parse_args().output.resolve()
    output.relative_to(BASE)
    assert not output.exists()
    capture = BASE/'gta-leap-year-startup-v2'
    parent = BASE/'gta-leap-year-code-v1'
    previous, recipe = read(capture/'receipt.json'), read(parent/'receipt.json')
    core.verify_files(capture, previous)
    core.verify_files(parent, recipe)
    assert previous['stage'] == 'complete' and previous['comparison']['all31921PriorAPIRecordsCompared']
    raw = previous['result']
    assert raw['status'] == 10 and int(raw['resumeAddress'],16) == START
    manifest = read(parent/'prepared/manifest.json')
    assert sha(parent/'prepared/manifest.json') == recipe['manifestSHA256'] == previous['manifestSHA256']
    spans = _paired_spans(raw)
    responses = [json.loads(line) for line in (capture/'post-stop-responses.jsonl').read_text().splitlines()]
    spans += _paired_spans(dict(responses=responses))
    code = _captured(spans, START, len(bytes.fromhex(EXPECTED)))
    assert code.hex() == EXPECTED
    instructions = []
    decoder = _StreamDecoder()
    at = 0
    try:
        while at < len(code):
            op = decoder.one(code[at:at+15])
            length = op['length']
            instructions.append(dict(address=hex(START+at), rva=START+at-0x140000000,
                                     hex=code[at:at+length].hex(), decoded=op))
            at += length
    finally:
        decoder.close()
    assert len(instructions) == 7 and at == 26 and instructions[-1]['hex'] == 'c3'
    snapshot = raw['sliceSamples'][-1]
    assert int(snapshot['ip'],16) == START
    object_address = int(snapshot['registers'][1],16)
    object_bytes = _captured(spans, object_address, 16)
    assert len(object_bytes) == 16
    stack = snapshot['stackMemory']
    assert stack['readable']
    offset = int(snapshot['registers'][4],16)-int(stack['address'],16)
    assert 0 <= offset <= stack['bytes']-8
    actual_return = struct.unpack_from('<Q',bytes.fromhex(stack['hex']),offset)[0]
    caller = manifest['operations'][str(actual_return-5-0x140000000)]
    assert caller['control'] == 'call' and caller['length'] == 5
    assert caller['bytes'] == caller['guardExpectedBytes']
    assert caller['callTarget'] == START-0x140000000 and actual_return in manifest['returnSites']
    vtable = START+7+instructions[0]['decoded']['displacement']
    assert vtable == 0x141a61128
    expected_object = struct.pack('<QII',vtable,0,8)
    original = Path(previous['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == manifest['inputSHA256']
    assert sha(DECODER) == manifest['decoderSHA256']
    report = dict(status='CURRENT_OBJECT16_INITIALIZER_PAIRED_CODE_CALLER_AND_STATE_INVESTIGATED_NOT_EXECUTED',
        sourceSHA256={name:sha(ROOT/name) for name in ('Scripts/investigate_jsnow_object16.py',
                      'Scripts/jsnow_post_stop_requests.py')},
        captureReceiptSHA256=sha(capture/'receipt.json'), preparationReceiptSHA256=sha(parent/'receipt.json'),
        manifestSHA256=sha(parent/'prepared/manifest.json'), originalSHA256=sha(original),
        decoderSHA256=sha(DECODER), address=hex(START), rva=START-0x140000000,
        hex=code.hex(), instructions=instructions,
        originalMappedBytes=manifest['operations'][str(START-0x140000000)]['bytes'],
        finalCPUSnapshot=snapshot, actualObjectAddress=hex(object_address),
        actualObjectSixteenBytes=object_bytes.hex(), actualReturnToken=hex(actual_return),
        retainedCaller=caller, callerBytesCopiedAnew=False, actualReturnTokenPrepared=True,
        ripRelativePointer=hex(vtable), expectedObjectSixteenBytes=expected_object.hex(),
        inferredObjectInitializerNotExactCppType=True, noAPICallsInCapturedBody=True,
        actualMXCSRNotCaptured=True, undefinedAFNotCompared=True,
        boundedOfflinePreparationPermittedOnlyWithConstantExpectedBytes=True,
        runtimeChanged=False, originalGamePatched=False, gameFrameProduced=False, phoneUsed=False)
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({key:report[key] for key in ['status','address','actualObjectAddress','actualReturnToken']}))


if __name__ == '__main__':
    main()
