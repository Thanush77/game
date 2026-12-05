#!/usr/bin/env python3
"""Check actual GTA metadata writes against the captured original instruction path."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
from compare_jsnow_metadata_progress import compare_prefix
from inspect_jsnow_allocation_helper import legacy_object
from inspect_jsnow_zero_initializer import word
from prepare_jsnow_allocation_helper import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
def read(p): return json.loads(Path(p).read_bytes())
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def establish(baseline, anchor, before, after, manifest):
    prefix = compare_prefix(baseline, anchor, before, after, manifest)
    a, b = before['result'], after['result']
    assert a['status'] == 10 and a['resumeAddress'] == a['stopTarget'] == '0x1412dde88'
    assert b['status'] == 9 and b['resumeAddress'] == '0x1412df05f' and b['stopTarget'] == '0x0'
    assert b['nativeInstructions'] - a['nativeInstructions'] == 688392
    assert b['apiCalls'] == a['apiCalls'] == 242 and len(b['apiTrace']) == 239
    assert not b['interpreterInstructions'] and not b['observationWallLimitReached'] and not b['apiTraceTruncated']
    assert b['observationTargetReached'] and not b['exited']
    entry, final = a['sliceSamples'][-1], b['sliceSamples'][-1]
    incoming = [int(v, 16) for v in entry['registers']]
    owner, data, metadata = 0x141f1b4d0, 0x301da90000, 0x301da20000
    constructor, descriptor = owner + 0x1f8, owner + 0x220
    assert incoming[1] == constructor and incoming[2] == data
    assert incoming[8] == 8192 and incoming[9] == 32768
    assert word(entry['stackMemory'], incoming[4] + 40) == metadata
    registers = [0xffffffff, metadata, 14, 0, incoming[4] - 112, 14, 0x4000,
                 descriptor, 14, 0xffffffff, 0, descriptor,
                 incoming[12], incoming[13], 32767, 0x4000]
    assert [int(v, 16) for v in final['registers']] == registers
    # Last flag-writing instruction is OR R9D,-1: CF/OF/ZF clear, SF/PF set.
    # AF is architecturally undefined and is not treated as an Intel oracle.
    assert final['flags'] & 0x8c5 == 0x84
    assert final['flags'] & ~0x8d5 == entry['flags'] & ~0x8d5
    assert final['xmm'] == entry['xmm']

    # These bytes follow the original stores/AND/OR operations, not emitter output.
    base_row = struct.pack('<IIHHB', 0xfffffffe, 0xfffffffe, 0x18, 0xffff, 0xff)
    first_row = struct.pack('<IIHHB', 0xffffffff, 0xffffffff, 14, 0xffff, 0xff)
    expected_metadata = first_row + base_row * 32766
    sample = b['allocationMetadataAtStop']
    assert sample['readable'] and sample['address'] == hex(metadata)
    assert sample['recordCount'] == 32767 and sample['recordBytes'] == 13 and sample['bytes'] == 425971
    actual_metadata = bytes.fromhex(sample['hex'])
    assert len(actual_metadata) == 425971 and actual_metadata == expected_metadata

    observed_before = legacy_object(a)
    expected_object = bytearray(observed_before)
    struct.pack_into('<QQQ', expected_object, 0x1f8, 0x141b4acd0, data, metadata)
    struct.pack_into('<QQQ', expected_object, 0x220, metadata, 32767, 0)
    expected_object[0x220 + 0x18:0x220 + 0x98] = bytes(128)
    expected_object[0x220 + 0x98:0x220 + 0x158] = bytes(192)
    expected_object[0x220 + 0x158:0x220 + 0x1b8] = b'\xff' * 96
    assert legacy_object(b) == bytes(expected_object)
    for offset, value in {
        0: 0x1412e3e39, 8: incoming[3], 16: incoming[6], 24: incoming[7],
        -8: incoming[14], -48: 0x1412ddee4, -40: constructor,
        -32: incoming[5], -24: 8192, -56: 32767, -64: incoming[14],
        -72: incoming[15], -112: 0x1412e4119, -104: 0, -120: descriptor,
    }.items():
        assert word(final['stackMemory'], incoming[4] + offset) == value, offset
    # Compare overlapping stack bytes against their observed input, applying only
    # known original stores. Lower previously-unsampled words are checked above.
    old_stack, new_stack = entry['stackMemory'], final['stackMemory']
    lo = max(int(old_stack['address'], 16), int(new_stack['address'], 16))
    hi = min(int(old_stack['address'], 16) + old_stack['bytes'],
             int(new_stack['address'], 16) + new_stack['bytes'])
    old_bytes = bytearray.fromhex(old_stack['hex'])
    for offset, value in {8: incoming[3], 16: incoming[6], 24: incoming[7],
        -8: incoming[14], -48: 0x1412ddee4, -40: constructor, -32: incoming[5],
        -24: 8192, -56: 32767, -64: incoming[14]}.items():
        at = incoming[4] + offset - int(old_stack['address'], 16)
        assert 0 <= at <= len(old_bytes) - 8
        struct.pack_into('<Q', old_bytes, at, value)
    assert old_bytes[lo-int(old_stack['address'],16):hi-int(old_stack['address'],16)] == bytes.fromhex(
        new_stack['hex'])[lo-int(new_stack['address'],16):hi-int(new_stack['address'],16)]

    expected_vm = copy.deepcopy(a['virtualMemoryAtStop'])
    allocations = expected_vm['observedAllocations']
    assert len(allocations) == 4 and allocations[2]['address'] == hex(metadata)
    for window in allocations[2]['sampleWindows']:
        address = int(window['address'], 16)
        raw = bytearray.fromhex(window['hex'])
        for index in range(len(raw)):
            offset = address + index - metadata
            if 0 <= offset < len(expected_metadata): raw[index] = expected_metadata[offset]
        window['hex'] = raw.hex()
    assert b['virtualMemoryAtStop'] == expected_vm
    old_views = a['terminalImageObservation']['windows']
    new_observation = b['terminalImageObservation']
    new_views = new_observation['windows']
    assert new_observation['cpuResultAndSnapshotUnchanged'] and len(old_views) == len(new_views) == 76
    assert new_views[4:8] == old_views[4:8] and new_views[12:] == old_views[12:]
    target = new_views[0]['window']
    assert new_views[0]['requestAdmitted'] and target['readable']
    assert target['address'] == '0x1412df05f' and len(bytes.fromhex(target['hex'])) == 4096
    boundary = manifest['operations'][str(0x12df05f)]
    assert boundary['control'] == 'unsupported' and boundary['codeWindowBoundary']
    assert boundary['bytes'] == boundary['guardExpectedBytes'] == target['hex'][:2] == '41'
    return dict(prefix=prefix, nativeBudgetDelta=688392, apiDispatchDelta=0,
        metadataRecordCount=32767, metadataRecordBytes=13, allMetadataBytesCompared=425971,
        firstRecordChangedByReachedListHelper=True, metadataSHA256=hashlib.sha256(actual_metadata).hexdigest(),
        whole16KiBObjectCompared=True, objectSHA256=hashlib.sha256(expected_object).hexdigest(),
        allFinalGeneralRegistersChecked=True, definedLogicalFlagsChecked=True, xmmPreserved=True,
        knownStackWordsChecked=15, overlappingStackBytesCompared=hi-lo,
        earlierVMAndNoAccessTailsPreserved=True, onlyExpectedMetadataVMSamplesChanged=True,
        nextActualStop='0x1412df05f', nextOriginalListHelperReached=True,
        metadataInitializerReturned=False, outerConstructorReturned=False,
        independentWindowsExecutionOracle=False, originalEntryTraceComplete=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    after = read(args.capture)
    previous = BASE / 'gta-allocation-helper-startup-v1/receipt.json'
    before = read(previous)
    anchor = read(BASE / 'gta-vm-forwarder-startup-v1/receipt.json')
    baseline = read(BASE / 'gta-cpuid-startup-v1/receipt.json')
    prepared = BASE / 'gta-allocation-metadata-code-v1'
    recipe = read(prepared / 'receipt.json')
    manifest = read(prepared / 'prepared/manifest.json')
    assert after['status'] == 'ORIGINAL_GTA_ALLOCATION_METADATA_CONTINUATION_OBSERVED_NOT_GAMEPLAY' and not after.get('failure')
    assert after['previousStartupReceiptSHA256'] == sha(previous)
    assert after['preparedReceiptSHA256'] == sha(prepared / 'receipt.json')
    assert after['manifestSHA256'] == sha(prepared / 'prepared/manifest.json')
    assert read(args.capture.parent / 'reentry.stdout') == after['result']
    for folder, record in ((args.capture.parent, after), (previous.parent, before), (prepared, recipe)):
        verify(folder, record)
    findings = establish(baseline, anchor, before, after, manifest)
    rejected = []
    for label in ('wrongUnits', 'wrongEarlierAPI', 'wrongLastVMCall', 'wrongRegister', 'wrongDefinedFlags',
                  'wrongFirstRecord', 'wrongMiddleRecord', 'wrongLastRecord', 'shortTable',
                  'wrongDescriptor', 'wrongStackReturn', 'changedVMTail', 'changedFeatureFlag', 'wrongNextBytes'):
        bad = copy.deepcopy(after)
        result = bad['result']
        final = result['sliceSamples'][-1]
        if label == 'wrongUnits': result['nativeInstructions'] += 1
        elif label == 'wrongEarlierAPI': result['apiTrace'][234]['raxAfter'] = '0x0'
        elif label == 'wrongLastVMCall': result['apiTrace'][238]['raxAfter'] = '0x0'
        elif label == 'wrongRegister': final['registers'][14] = '0x8000'
        elif label == 'wrongDefinedFlags': final['flags'] ^= 1
        elif label in ('wrongFirstRecord', 'wrongMiddleRecord', 'wrongLastRecord', 'shortTable'):
            table = result['allocationMetadataAtStop']
            raw = bytearray.fromhex(table['hex'])
            if label == 'shortTable': raw.pop()
            else: raw[{'wrongFirstRecord': 0, 'wrongMiddleRecord': 13*16383, 'wrongLastRecord': len(raw)-1}[label]] ^= 1
            table['hex'] = raw.hex()
        elif label == 'wrongDescriptor':
            w = result['terminalImageObservation']['windows'][8]['window']
            raw = bytearray.fromhex(w['hex']); raw[0x228] ^= 1; w['hex'] = raw.hex()
        elif label == 'wrongStackReturn':
            w = final['stackMemory']; raw = bytearray.fromhex(w['hex'])
            raw[int(final['registers'][4],16)-int(w['address'],16)] ^= 1; w['hex'] = raw.hex()
        elif label == 'changedVMTail': result['virtualMemoryAtStop']['observedAllocations'][3]['queries'][1]['protection'] = 4
        elif label == 'changedFeatureFlag': result['terminalImageObservation']['windows'][5]['window']['hex'] = '00000000'
        else: result['terminalImageObservation']['windows'][0]['window']['hex'] = '00' + result['terminalImageObservation']['windows'][0]['window']['hex'][2:]
        try: establish(baseline, anchor, before, bad, manifest)
        except AssertionError: rejected.append(label)
        else: raise AssertionError('Changed metadata evidence accepted: ' + label)
    record = dict(status='ACTUAL_GTA_ALL_32767_METADATA_RECORDS_AND_LIST_ENTRY_VERIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(args.capture), previousReceiptSHA256=sha(previous),
        preparationReceiptSHA256=sha(prepared / 'receipt.json'), findings=findings,
        alteredEvidenceRejected=rejected, rawEvidenceModified=False, originalGamePatched=False,
        startupComplete=False, graphicsInitialized=False, gameFrameProduced=False, gameplayQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False,
        sourceSHA256={**after['sourceSHA256'], 'Scripts/inspect_jsnow_allocation_metadata.py': sha(Path(__file__))})
    with args.output.open('x') as out: out.write(json.dumps(record, indent=2) + '\n')
    print(json.dumps(dict(status=record['status'], nextActualStop=findings['nextActualStop'],
                         comparedMetadataBytes=findings['allMetadataBytesCompared'])))


if __name__ == '__main__': main()
