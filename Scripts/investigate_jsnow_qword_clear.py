#!/usr/bin/env python3
"""Bind the reached original six-byte qword clear and its captured operand."""
import sys
sys.dont_write_bytecode = True
import json
import struct
from pathlib import Path
import check_jsnow_constructor_batch_model as core
from jsnow_post_stop_requests import _paired_spans, _captured, _StreamDecoder

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
START, IMAGE = 0x13a8e68, 0x140000000


def main():
    capture = BASE/'gta-owner-link-startup-retry-v1'
    parent = BASE/'gta-owner-link-code-v1'
    output = BASE/'qword-clear-investigation-v1.json'
    assert not output.exists()
    names = ('Scripts/investigate_jsnow_qword_clear.py', 'Scripts/jsnow_post_stop_requests.py', 'Scripts/check_jsnow_constructor_batch_model.py')
    report = dict(status='INCOMPLETE', sourceSHA256={n: sha(ROOT/n) for n in names}, evidenceSHA256={},
                  runtimeChanged=False, originalGamePatched=False, newBodyExecuted=False,
                  gameFrameProduced=False, phoneUsed=False, exactMutationWriterIdentified=False)
    def load(path):
        report['evidenceSHA256'][str(path.relative_to(ROOT))] = sha(path)
        return read(path)
    try:
        receipt = load(capture/'receipt.json'); core.verify_files(capture, receipt)
        assert receipt['stage'] == 'complete' and receipt['comparison']['allPriorAPIRecordsCompared']
        assert receipt['comparison']['priorAPIRecordsCompared'] == 33105
        raw = load(capture/'reentry.stdout'); assert raw == receipt['result']
        assert raw['status'] == 10 and raw['resumeAddress'] == raw['stopTarget'] == hex(IMAGE+START)
        assert not raw['apiTraceTruncated'] and not raw['observationWallLimitReached'] and not raw['interpreterInstructions']
        for filename in ('owner-link-api-tail-qualified-v1.json', 'owner-link-retry-progress-comparison-v1.json'):
            proof = load(BASE/filename)
            for name, digest in {**proof['sourceSHA256'], **proof.get('evidenceSHA256', {})}.items():
                assert sha(ROOT/name) == digest
            if filename.startswith('owner-link-api'):
                assert proof['captureReceiptSHA256'] == sha(capture/'receipt.json') and proof['records'] == 301
            else:
                assert proof['all33105PriorAPIRecordsCompared'] and proof['commonCheckpoints'] == 37
        recipe = load(parent/'receipt.json'); core.verify_files(parent, recipe)
        manifest = load(parent/'prepared/manifest.json')
        assert receipt['manifestSHA256'] == recipe['manifestSHA256'] == sha(parent/'prepared/manifest.json')
        assert receipt['preparedReceiptSHA256'] == sha(parent/'receipt.json')
        old = manifest['operations'][str(START)]
        assert old['control'] == 'unsupported' and old['bytes'] == '92'
        original = Path(receipt['localInputBinding']['files'][0]['localPreparationFile'])
        assert sha(original) == manifest['inputSHA256'] == receipt['gameSHA256']
        report['evidenceSHA256'][str(original.relative_to(ROOT))] = sha(original)
        path = capture/'post-stop-responses.jsonl'; report['evidenceSHA256'][str(path.relative_to(ROOT))] = sha(path)
        responses = [json.loads(line) for line in path.read_text().splitlines()]
        closure = responses[-1]
        assert closure['closed'] and closure['cpuResultAndSnapshotUnchanged'] and not closure['guestExecutionResumed']
        spans = _paired_spans(raw)+_paired_spans(dict(responses=responses))
        code = _captured(spans, IMAGE+START, 6); assert code.hex() == '4883610c00c3'
        snapshot = raw['sliceSamples'][-1]; regs = [int(v, 16) for v in snapshot['registers']]
        assert regs[1] == 0x142609930 and regs[4] == 0x7000ff08
        operand = _captured(spans, regs[1]+12, 8); assert len(operand) == 8
        decoder = _StreamDecoder(); instructions = []; offset = 0
        try:
            while offset < len(code):
                op = decoder.one(code[offset:offset+15]); n = op['length']; assert op['allowed']
                data = code[offset:offset+n].hex(); op['bytes'] = data
                instructions.append(dict(rva=START+offset, address=hex(IMAGE+START+offset), hex=data, decoded=op,
                                         control='return' if op['opcode'] == 0xc3 else 'ordinary',
                                         successors=[] if op['opcode'] == 0xc3 else [START+offset+n]))
                offset += n
        finally:
            decoder.close()
        assert offset == 6 and [i['hex'] for i in instructions] == ['4883610c00', 'c3']
        windows = load(parent/'execution-windows.json')
        assert not any(w['rva'] < START+6 and START < w['rva']+len(bytes.fromhex(w['hex'])) for w in windows)
        stack = snapshot['stackMemory']; data = bytes.fromhex(stack['hex']); at = regs[4]-int(stack['address'], 16)
        assert stack['readable'] and 0 <= at <= len(data)-8
        target = struct.unpack_from('<Q', data, at)[0]
        assert target in manifest['returnSites']
        report.update(status='PAIRED_CURRENT_QWORD_CLEAR_AND_RETURN_INSPECTED_NOT_PREPARED_OR_EXECUTED',
                      captureReceiptSHA256=sha(capture/'receipt.json'), preparationReceiptSHA256=sha(parent/'receipt.json'),
                      manifestSHA256=receipt['manifestSHA256'], originalSHA256=manifest['inputSHA256'], decoderSHA256=manifest['decoderSHA256'],
                      rva=START, address=hex(IMAGE+START), bytes=6, hex=code.hex(), instructions=instructions,
                      priorPlaceholder=old, finalCPUSnapshot=snapshot,
                      operand=dict(address=hex(regs[1]+12), bytes=8, beforeHex=operand.hex()),
                      actualReturnAddress=hex(target), newIndirectRootRequired=False,
                      behavior='AND qword [RCX+12],0 then RET; zero eight bytes, update defined arithmetic flags; AF is undefined.',
                      originalUnwindEntryRequiredForLeaf=False, leafExtentEstablishedByExactDecodedRET=True,
                      wholeWindowsOracle=False)
        assert all(sha(ROOT/n) == h for n, h in report['evidenceSHA256'].items())
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k: report[k] for k in ('status', 'bytes', 'operand', 'actualReturnAddress')}))


if __name__ == '__main__':
    main()
