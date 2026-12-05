#!/usr/bin/env python3
"""Inspect only the reached string-stream/empty-format path and real helpers."""
import json
from pathlib import Path
import struct

import check_jsnow_constructor_batch_model as core
import jsnow_post_stop_requests as reader

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
RANGES = ((0x180e830, 0x90), (0x180e94f, 0x29), (0x180f213, 0x3d))
HELPERS = (0x17fa93c, 0x1804c48, 0x180b850)


def main():
    folder, prepared = BASE/'gta-word-initializer-startup-v1', BASE/'gta-word-initializer-code-v1'
    output = BASE/'empty-format-investigation-v1.json'
    assert not output.exists()
    receipt = read(folder/'receipt.json')
    core.verify_files(folder, receipt)
    assert receipt['stage'] == 'complete' and receipt['comparison']['all31267PriorAPIRecordsCompared']
    recipe = read(prepared/'receipt.json')
    core.verify_files(prepared, recipe)
    manifest = read(prepared/'prepared/manifest.json')
    assert sha(prepared/'prepared/manifest.json') == recipe['manifestSHA256'] == receipt['manifestSHA256']
    result = receipt['result']
    assert result == read(folder/'reentry.stdout')
    assert result['status'] == 10 and result['resumeAddress'] == result['stopTarget'] == '0x14180e830'
    assert not result['interpreterInstructions'] and not result['apiTraceTruncated']
    original = Path(receipt['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == manifest['inputSHA256'] == receipt['gameSHA256']
    spans = reader._paired_spans(result)
    for line in (folder/'post-stop-responses.jsonl').read_text().splitlines():
        response = json.loads(line)
        if response.get('accepted') and response['first']['readable']:
            assert response['matchedReadableCopies'] and response['first'] == response['second']
            view = response['first']
            spans.append((int(view['address'],16), bytes.fromhex(view['hex']), 'post-stop/'+str(response['sequence'])))
    snapshot = result['sliceSamples'][-1]
    stack = snapshot['stackMemory']
    assert stack['readable']
    stack_base, stack_data = int(stack['address'],16), bytes.fromhex(stack['hex'])
    def stack_read(address, count):
        offset = address-stack_base
        assert 0 <= offset <= len(stack_data)-count
        return stack_data[offset:offset+count]
    rsp = int(snapshot['registers'][4],16)
    returned = struct.unpack('<Q',stack_read(rsp,8))[0]
    caller_address = 0x18036c0
    caller = manifest['operations'][str(caller_address)]
    assert returned == 0x1418036c5 and caller['control'] == 'call' and caller['callTarget'] == RANGES[0][0]
    assert caller['bytes'] == caller['guardExpectedBytes']
    file_address = int(snapshot['registers'][1],16)
    file_data = stack_read(file_address,40)
    assert file_address == 0x7000fe60 and file_data[24]&0x40
    format_address = int(snapshot['registers'][2],16)
    format_data = reader._captured(spans,format_address,16)
    assert len(format_data) == 16 and format_data[0] == 0
    assert snapshot['registers'][8] == '0x0'
    ranges, instructions = [], []
    decoder = reader._StreamDecoder()
    try:
        for start,length in RANGES:
            raw = reader._captured(spans,0x140000000+start,length)
            assert len(raw) == length
            ranges.append(dict(rva=start,bytes=length,hex=raw.hex()))
            at = 0
            while at < length:
                op = decoder.one(raw[at:at+15])
                n = op['length']
                assert 0 < n <= length-at
                instructions.append(dict(rva=start+at,hex=raw[at:at+n].hex(),decode=op))
                at += n
    finally:
        decoder.close()
    calls = []
    exits = []
    selected = {i['rva'] for i in instructions}
    for item in instructions:
        op, address = item['decode'], item['rva']
        if op['opcode'] == 0xe8:
            target = address+op['length']+op['displacement']
            helper = manifest['operations'].get(str(target))
            assert target in HELPERS and helper and helper.get('control') != 'unsupported'
            assert helper.get('guardExpectedBytes') == helper['bytes']
            calls.append(dict(rva=address,target=target,returnRVA=address+op['length'],oldHelperOperation=helper))
        elif 0x70 <= op['opcode'] < 0x80 or 0x180 <= op['opcode'] < 0x190:
            target = address+op['length']+op['displacement']
            if target not in selected:
                exits.append(dict(rva=address,target=target,admitted=False))
    assert [c['target'] for c in calls] == list(HELPERS)
    assert {e['target'] for e in exits} == {0x180f1fb}
    # These two fall-through paths require nonempty formatting or a non-string
    # stream and deliberately receive no speculative implementation.
    outside = sorted({RANGES[0][0]+RANGES[0][1],RANGES[1][0]+RANGES[1][1],0x180f1fb})
    assert not set(outside)&selected
    cookie_op = next(i for i in instructions if i['rva'] == 0x180e84f)
    assert cookie_op['decode']['ripRelative'] and cookie_op['decode']['width'] == 8
    cookie_address = 0x140000000+cookie_op['rva']+cookie_op['decode']['length']+cookie_op['decode']['displacement']
    cookie = reader._captured(spans,cookie_address,8)
    assert len(cookie) == 8 and cookie_address == 0x141e7d680
    old = manifest['operations'][str(RANGES[0][0])]
    assert old['control'] == 'unsupported' and old['codeWindowRequired']
    assert selected & set(map(int,manifest['operations'])) == {RANGES[0][0]}
    report = dict(status='ACTUAL_EMPTY_FORMAT_STRING_STREAM_PATH_AND_EXISTING_HELPERS_INSPECTED_NOT_EXECUTED',
        sourceSHA256={n:sha(ROOT/n) for n in ('Scripts/investigate_jsnow_empty_format.py','Scripts/jsnow_post_stop_requests.py','Scripts/check_jsnow_constructor_batch_model.py')},
        captureReceiptSHA256=sha(folder/'receipt.json'), preparationReceiptSHA256=sha(prepared/'receipt.json'),
        captureStdoutSHA256=sha(folder/'reentry.stdout'), manifestSHA256=sha(prepared/'prepared/manifest.json'),
        originalSHA256=sha(original), decoderSHA256=reader.DECODER_SHA256,
        codeRanges=ranges,instructions=instructions,originalInstructions=len(instructions),selectedCurrentBytes=sum(n for _,n in RANGES),
        finalCPUSnapshot=snapshot,currentFile=dict(address=hex(file_address),bytes=40,hex=file_data.hex()),
        format=dict(address=hex(format_address),bytes=16,hex=format_data.hex(),firstByteNUL=True),
        actualReturnAddress=hex(returned),callerRVA=caller_address,caller=caller,
        currentCookie=dict(address=hex(cookie_address),bytes=8,hex=cookie.hex()),calls=calls,
        excludedPathRVAs=outside,conditionalExcludedEdges=exits,
        symbolicCRTFunctionNamesInferred=True,fullFormatterNotQualified=True,
        realHelpersMustRemainUnchanged=True,fixtureModelsNotPermittedInGame=True,
        helperPostStateNotCaptured=True,cleanupFlagBothOutcomesRequireQualification=True,
        actualMXCSRNotCaptured=True,gameFrameProduced=False,phoneUsed=False,startupComplete=False,
        nextRequirement='Qualify the exact empty string-stream caller path with explicitly controlled fixture callee contracts, retaining the actual existing game helpers and explicit stops for other paths.')
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('status','originalInstructions','selectedCurrentBytes','format','excludedPathRVAs')}))


if __name__ == '__main__':
    main()
