#!/usr/bin/env python3
"""Check captured original constructor writes before its next uncovered helper.

The object model below checks only bytes explicitly written by the captured
instructions. It does not assume the rest of the object was initially zero.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
from compare_jsnow_vm_progress import compare_prefix
from inspect_jsnow_initializer_images import decode_prefix
from inspect_jsnow_zero_initializer import word
from replay_jsnow_adjacent_constructors import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
def read(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def check_object(raw, registers, manifest):
    assert len(raw) == 16384
    values, mask = bytearray(16384), bytearray(16384)
    writes = []
    def put(offset, value, size):
        assert 0 <= offset <= len(raw) - size
        data = value.to_bytes(size, 'little')
        assert not any(mask[offset:offset + size])
        values[offset:offset + size] = data;mask[offset:offset + size] = bytes([1]) * size
        writes.append(dict(offset=offset, bytes=size, value=hex(value)))
    def image_pointer(rva):
        op = manifest['operations'][str(rva)]
        assert op['ripRelative'] and op['opcode'] == 0x8d and op['kind'] == 12 and op['width'] == 8
        assert op['bytes'] == op['guardExpectedBytes']
        return 0x140000000 + rva + op['length'] + op['displacement']
    table = image_pointer(0x12ddfa5)
    bucket_table = image_pointer(0x12ddfe2)
    assert table == 0x141b4ae90 and bucket_table == 0x141b4acd0
    put(0, table, 8)
    for offset in (8, 16, 24, 32, 40): put(offset, 0, 8)
    put(0x1e0, registers[8], 8);put(0x1e8, registers[2], 8)
    put(0x1f0, 0xffffffff, 4);put(0x1f4, 0, 4)
    for n in range(32):
        start = 0x208 + n * 480
        for delta in (-8, 0, 8, 16, 24): put(start + delta, 0, 8)
        put(start - 16, bucket_table, 8)
    for n in range(32):
        put(0x3df8 + n * 8, 0, 8)
        put(0x3ef8 + n * 8, 0, 8)
    assert sum(mask) == 2120
    assert all(got == want for got, want, used in zip(raw, values, mask, strict=True) if used)
    return dict(explicitWrittenBytesCompared=sum(mask), writes=writes,
        originalObjectTable=hex(table), originalBucketTable=hex(bucket_table),
        bucketCount=32, pointerArrayEntriesEach=32, unwrittenBytesAssumedZero=False)


def establish(baseline, anchor, before, after, manifest):
    prefix = compare_prefix(baseline, anchor, after, manifest)
    a, b = before['result'], after['result']
    assert a['status'] == 10 and a['resumeAddress'] == a['stopTarget'] == '0x1412ddf9c'
    assert b['status'] == 10 and b['resumeAddress'] == b['stopTarget'] == '0x1412e3ce4'
    assert b['nativeInstructions'] - a['nativeInstructions'] == 501
    assert b['apiCalls'] == a['apiCalls'] and len(b['apiTrace']) == 235
    assert not b['interpreterInstructions'] and not b['observationWallLimitReached'] and not b['apiTraceTruncated']
    assert b['virtualMemoryAtStop'] == a['virtualMemoryAtStop']
    incoming, final = a['sliceSamples'][-1], b['sliceSamples'][-1]
    regs = [int(v, 16) for v in incoming['registers']]
    assert regs[1] == 0x141f1b4d0 and regs[2] == 8192 and regs[8] == 0x10000000
    assert word(incoming['stackMemory'], regs[4]) == 0x140001108
    expected = regs[:]
    expected[0] = regs[1] + 0x3ef8
    expected[3] = regs[1]
    expected[4] -= 8 + 32 + 8  # push RBX, shadow space, call return.
    expected[9], expected[10] = 0x141b4acd0, 0
    assert [int(v, 16) for v in final['registers']] == expected
    assert final['flags'] & 0x8c5 == 0x44
    assert final['xmm'] == incoming['xmm']
    saved = [(expected[4], 0x1412de03d), (regs[4] - 8, regs[3]), (regs[4], 0x140001108)]
    for address, value in saved: assert word(final['stackMemory'], address) == value
    observation = b['terminalImageObservation']
    assert observation['cpuResultAndSnapshotUnchanged'] and len(observation['windows']) == 12
    views = observation['windows']
    old_object = views[6]
    assert old_object['requestAdmitted'] and old_object['window']['readable']
    assert old_object['window']['address'] == '0x141f19168'
    assert bytes.fromhex(old_object['window']['hex']) == struct.pack('<QQQ', 0x301d210000, 0, 0)
    flag = views[7]
    assert flag['requestAdmitted'] and flag['window'] == dict(address='0x141f1b4c0', bytes=4, readable=True, hex='05000000')
    pieces = []
    for n, view in enumerate(views[8:12]):
        assert view['requestAdmitted']
        v = view['window']
        assert v['readable'] and v['bytes'] == 4096 and v['address'] == hex(regs[1] + n * 4096)
        data = bytes.fromhex(v['hex']);assert len(data) == 4096;pieces.append(data)
    object_result = check_object(b''.join(pieces), regs, manifest)
    assert views[0] == views[1] and views[0]['requestAdmitted']
    assert views[0]['window']['address'] == b['resumeAddress'] and views[0]['window']['readable']
    call = manifest['operations'][str(0x12de038)]
    assert call['bytes'] == call['guardExpectedBytes'] == 'e8a75c0000' and call['callTarget'] == 0x12e3ce4
    return dict(prefix=prefix, object=object_result, nativeBudgetDelta=501, apiDispatchDelta=0,
        nextActualStop=b['resumeAddress'], allFinalGeneralRegistersChecked=True,
        definedArithmeticFlagsChecked=True, xmmUnchanged=True,
        savedStackWords=[dict(address=hex(a), value=hex(v)) for a, v in saved],
        sharedInitializationFlagObserved=5, priorVirtualMemoryUnchanged=True,
        currentConstructorReturnReached=False, adjacentConstructorExecuted=False,
        independentInstructionTraceRecorded=False, windowsExecutionOracle=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    after = read(args.capture)
    previous = BASE / 'gta-zero-initializer-startup-v1/receipt.json';before = read(previous)
    anchor_path = BASE / 'gta-vm-forwarder-startup-v1/receipt.json';anchor = read(anchor_path)
    baseline = read(BASE / 'gta-cpuid-startup-v1/receipt.json')
    prepared = BASE / 'gta-adjacent-constructors-code-v2';recipe = read(prepared / 'receipt.json')
    manifest = read(prepared / 'prepared/manifest.json')
    assert after['status'] == 'ORIGINAL_GTA_ADJACENT_CONSTRUCTORS_CONTINUATION_OBSERVED_NOT_GAMEPLAY' and not after.get('failure')
    assert after['previousStartupReceiptSHA256'] == sha(previous)
    assert after['qualified235RecordAnchorSHA256'] == sha(anchor_path)
    assert after['preparedReceiptSHA256'] == sha(prepared / 'receipt.json')
    assert after['manifestSHA256'] == sha(prepared / 'prepared/manifest.json')
    assert read(args.capture.parent / 'reentry.stdout') == after['result']
    for folder, record in ((args.capture.parent, after), (previous.parent, before), (prepared, recipe)):
        verify(folder, record)
    findings = establish(baseline, anchor, before, after, manifest)
    rejected = []
    for label in ('wrongCount', 'wrongEarlierAPI', 'wrongRegister', 'wrongFlag', 'wrongReturn',
                  'wrongGlobalFlag', 'wrongGranularity', 'wrongOptions', 'wrongBucketPointer',
                  'unclearedBucket', 'unclearedSecondArray', 'changedVM'):
        bad = copy.deepcopy(after);r = bad['result'];f = r['sliceSamples'][-1]
        if label == 'wrongCount': r['nativeInstructions'] += 1
        elif label == 'wrongEarlierAPI': r['apiTrace'][234]['raxAfter'] = '0x0'
        elif label == 'wrongRegister': f['registers'][9] = '0x0'
        elif label == 'wrongFlag': f['flags'] ^= 1
        elif label == 'wrongReturn':
            v = f['stackMemory'];raw = bytearray.fromhex(v['hex']);raw[0x7000fec8 - int(v['address'], 16)] ^= 1;v['hex'] = raw.hex()
        elif label == 'wrongGlobalFlag': r['terminalImageObservation']['windows'][7]['window']['hex'] = '04000000'
        elif label == 'changedVM': r['virtualMemoryAtStop']['observedAllocations'][1]['queries'][1]['protection'] = 4
        else:
            offset = dict(wrongGranularity=0x1e8, wrongOptions=0x1e0, wrongBucketPointer=0x1f8,
                          unclearedBucket=0x220, unclearedSecondArray=0x3ff0)[label]
            v = r['terminalImageObservation']['windows'][8 + offset // 4096]['window']
            raw = bytearray.fromhex(v['hex']);raw[offset % 4096] ^= 1;v['hex'] = raw.hex()
        try: establish(baseline, anchor, before, bad, manifest)
        except AssertionError: rejected.append(label)
        else: raise AssertionError('Changed constructor evidence admitted: ' + label)
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder) == manifest['decoderSHA256']
    v = after['result']['terminalImageObservation']['windows'][0]['window']
    decoded = decode_prefix(decoder, int(v['address'], 16), bytes.fromhex(v['hex']))
    report = dict(status='ACTUAL_GTA_CONSTRUCTOR_TABLE_WRITES_VERIFIED_NEXT_HELPER_CAPTURED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(args.capture), previousReceiptSHA256=sha(previous),
        preparationReceiptSHA256=sha(prepared / 'receipt.json'), findings=findings,
        nextCapturedInstructions=decoded, alteredEvidenceRejected=rejected,
        rawEvidenceModified=False, originalGamePatched=False, runtimeChanged=False,
        startupComplete=False, graphicsInitialized=False, gameFrameProduced=False,
        gameplayQualified=False, phoneUsed=False, fps120Qualified=False,
        phone10PercentQualified=False, fiveHourHeatQualified=False,
        sourceSHA256={**after['sourceSHA256'], str(Path(__file__).resolve().relative_to(ROOT)): sha(Path(__file__).resolve())})
    with args.output.open('x') as f: f.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], **{k: findings[k] for k in ('nativeBudgetDelta', 'apiDispatchDelta', 'nextActualStop')})))


if __name__ == '__main__': main()
