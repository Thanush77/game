#!/usr/bin/env python3
"""Verify the original pool's completed list construction and report its next boundary."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
from compare_jsnow_metadata_progress import compare_prefix
from inspect_jsnow_allocation_helper import legacy_object
from prepare_jsnow_allocation_helper import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
def read(p): return json.loads(Path(p).read_bytes())
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def establish_pool(baseline, anchor, foundation, before, after, manifest):
    prefix = compare_prefix(baseline, anchor, foundation, after, manifest)
    a, b = before['result'], after['result']
    assert a['resumeAddress'] == '0x1412df05f' and a['status'] == 9
    assert b['nativeInstructions'] > a['nativeInstructions']
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    assert not after['originalGamePatched'] and not after['guestCheckpointRestored']
    assert after['originalEntryRestarted'] and not after['originalGuestInstructionsSkipped']
    assert b['apiTrace'][235:239] == a['apiTrace'][235:239]
    owner, descriptor = 0x141f1b4d0, 0x220
    expected_object = bytearray(legacy_object(a))
    row = struct.pack('<IIHHB', 0xfffffffe, 0xfffffffe, 0x18, 0xffff, 0xff)
    expected_metadata = bytearray(row * 32767)
    partitions = []
    for bit in range(14, -1, -1):
        start = 32768 - (1 << (bit + 1))
        struct.pack_into('<IIHHB', expected_metadata, start * 13,
                         0xffffffff, 0xffffffff, bit, 0xffff, 0xff)
        struct.pack_into('<I', expected_object, descriptor + 0xf8 + 4*bit, 1)
        struct.pack_into('<I', expected_object, descriptor + 0x158 + 4*bit, start)
        partitions.append(dict(bit=bit, firstRecord=start, records=1 << bit))
    assert sum(p['records'] for p in partitions) == 32767
    # These writes occur only after the inner initializer returns through its
    # original caller. They distinguish return progress from merely filling rows.
    struct.pack_into('<QQ', expected_object, 0x210, 8192 * 32767, 8192)
    struct.pack_into('<II', expected_object, 0x1f0, 0, 1)
    assert legacy_object(b) == bytes(expected_object)
    table = b['allocationMetadataAtStop']
    assert table['address'] == '0x301da20000' and table['readable']
    assert table['bytes'] == 425971 and table['recordCount'] == 32767 and table['recordBytes'] == 13
    assert bytes.fromhex(table['hex']) == bytes(expected_metadata)
    # All prior allocations remain, with only the known first table samples
    # changing. Newly reached allocations are retained separately, never dropped.
    expected_vm = copy.deepcopy(a['virtualMemoryAtStop']['observedAllocations'])
    for window in expected_vm[2]['sampleWindows']:
        raw = bytearray.fromhex(window['hex']); address = int(window['address'],16)
        for i in range(len(raw)):
            offset = address + i - 0x301da20000
            if 0 <= offset < len(expected_metadata): raw[i] = expected_metadata[offset]
        window['hex'] = raw.hex()
    assert b['virtualMemoryAtStop']['observedAllocations'][:4] == expected_vm
    old_views = a['terminalImageObservation']['windows']
    new_observation = b['terminalImageObservation']
    views = new_observation['windows']
    assert new_observation['cpuResultAndSnapshotUnchanged'] and len(views) == len(old_views) == 76
    assert views[4:7] == old_views[4:7] and views[12:] == old_views[12:]
    return dict(prefix=prefix, whole16KiBFirstPoolCompared=True, all425971MetadataBytesCompared=True,
        partitions=partitions, totalPartitionRecords=32767, firstPoolUsableBytes=8192*32767,
        originalInnerAndOuterConstructorReturnStoresObserved=True, earlierVMAndGuardsPreserved=True,
        newNativeBudgetUnits=b['nativeInstructions']-a['nativeInstructions'],
        newAPIDispatches=b['apiCalls']-a['apiCalls'], nextActualStop=b['resumeAddress'],
        nextStatus=b['status'], nextStopTarget=b['stopTarget'],
        newAPIRecords=b['apiTrace'][239:], independentWindowsWholeProgramOracle=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    after = read(args.capture)
    previous = BASE / 'gta-allocation-metadata-startup-v2/receipt.json'; before = read(previous)
    foundation = read(BASE / 'gta-allocation-helper-startup-v1/receipt.json')
    baseline = read(BASE / 'gta-cpuid-startup-v1/receipt.json')
    anchor = read(BASE / 'gta-vm-forwarder-startup-v1/receipt.json')
    prepared = BASE / 'gta-metadata-list-code-v1'; recipe = read(prepared / 'receipt.json')
    manifest = read(prepared / 'prepared/manifest.json')
    assert after['status'] == 'ORIGINAL_GTA_METADATA_LIST_CONTINUATION_OBSERVED_NOT_GAMEPLAY' and not after.get('failure')
    assert after['previousStartupReceiptSHA256'] == sha(previous)
    assert after['preparedReceiptSHA256'] == sha(prepared / 'receipt.json')
    assert after['manifestSHA256'] == sha(prepared / 'prepared/manifest.json')
    assert read(args.capture.parent / 'reentry.stdout') == after['result']
    for folder, record in ((args.capture.parent, after), (previous.parent, before), (prepared, recipe)):
        verify(folder, record)
    findings = establish_pool(baseline, anchor, foundation, before, after, manifest)
    rejected = []
    for label in ('wrongEarlierAPI', 'wrongLastOldAPI', 'wrongMiddlePartition', 'wrongBucketCount',
                  'wrongBucketHead', 'wrongUsableBytes', 'wrongAllocationIndex', 'changedOldVMGuard'):
        bad = copy.deepcopy(after); result = bad['result']
        if label == 'wrongEarlierAPI': result['apiTrace'][234]['raxAfter'] = '0x0'
        elif label == 'wrongLastOldAPI': result['apiTrace'][238]['raxAfter'] = '0x0'
        elif label == 'wrongMiddlePartition':
            table=result['allocationMetadataAtStop']; raw=bytearray.fromhex(table['hex'])
            raw[24576*13+8] ^= 1; table['hex']=raw.hex()
        elif label == 'changedOldVMGuard': result['virtualMemoryAtStop']['observedAllocations'][3]['queries'][1]['protection']=4
        else:
            window=result['terminalImageObservation']['windows'][8]['window']; raw=bytearray.fromhex(window['hex'])
            offset={'wrongBucketCount':0x220+0xf8+14*4,'wrongBucketHead':0x220+0x158+14*4,
                    'wrongUsableBytes':0x210,'wrongAllocationIndex':0x1f0}[label]
            raw[offset] ^= 1; window['hex']=raw.hex()
        try: establish_pool(baseline, anchor, foundation, before, bad, manifest)
        except AssertionError: rejected.append(label)
        else: raise AssertionError('Corrupt completed-pool evidence accepted: '+label)
    record=dict(status='ACTUAL_GTA_FIRST_POOL_LIST_PARTITIONS_AND_RETURN_STORES_VERIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(args.capture), previousReceiptSHA256=sha(previous),
        preparationReceiptSHA256=sha(prepared/'receipt.json'), findings=findings,
        alteredEvidenceRejected=rejected, rawEvidenceModified=False, originalGamePatched=False,
        startupComplete=False, graphicsInitialized=False, gameFrameProduced=False, gameplayQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False,
        finalBoundaryRegistersIndependentlyVerified=False,
        sourceSHA256={**after['sourceSHA256'],'Scripts/inspect_jsnow_metadata_list.py':sha(Path(__file__))})
    with args.output.open('x')as out: out.write(json.dumps(record,indent=2)+'\n')
    print(json.dumps(dict(status=record['status'],nextActualStop=findings['nextActualStop'],
                         newNativeBudgetUnits=findings['newNativeBudgetUnits'])))


if __name__=='__main__': main()
