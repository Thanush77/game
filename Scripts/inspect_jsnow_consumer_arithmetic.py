#!/usr/bin/env python3
"""Check actual allocation-consumer writes against captured original dataflow.

This is a bounded original-byte interpretation, not a Windows/gameplay oracle.
Never infer completion merely from a later program counter.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
from compare_jsnow_initializer_progress import compare_prefix
from inspect_jsnow_initializer_images import decode_prefix

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'


def read(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def image_window(record, address, size):
    rows = record['result']['terminalImageObservation']['windows']
    row = next(r for r in rows if int(r['window']['address'], 16) == address
               and r['window']['bytes'] == size)
    assert row['requestAdmitted'] and row['window']['readable']
    raw = bytes.fromhex(row['window']['hex'])
    assert len(raw) == size
    return raw


def establish(before, after, manifest):
    a, b = before['result'], after['result']
    assert a['status'] == 10 and a['resumeAddress'] == '0x1412e5118'
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    assert b['nativeInstructions'] > a['nativeInstructions']
    assert b['terminalImageObservation']['cpuResultAndSnapshotUnchanged']
    # The qualified helper deliberately anchors to the 223-record CPUID
    # capture. Compare the latest three records separately below; passing a
    # 226-record capture to that helper trips its intentional length guard.
    baseline = read(BASE / 'gta-cpuid-startup-v1/receipt.json')
    prefix = compare_prefix(baseline, after, manifest)
    for index in range(223, 226):
        assert b['apiTrace'][index] == a['apiTrace'][index], index + 1
    registers = [int(s, 16) for s in a['sliceSamples'][-1]['registers']]
    obj, allocation, size = registers[1], registers[2], registers[8]
    assert obj == 0x141f19190 and allocation == 0x3000000000 and size == 0x1d200000
    assert registers[9] & 255 == 1 and size >= 0x100000 and size < 0x80000000
    captured = image_window(before, 0x1412e5118, 4096)
    assert hashlib.sha256(captured[:512]).hexdigest() == '20f110a4732bcaeff696a3ff294755773867aaa72dd97d2d3660ef8b69cc4608'
    for address, raw in ((0x1412e51b1, '480fbdc3'), (0x1412e5251, 'f7f9')):
        op = manifest['operations'][str(address - 0x140000000)]
        assert op['bytes'] == op['guardExpectedBytes'] == raw and op.get('special')
        assert op.get('control') != 'unsupported'
    data = image_window(after, obj, 1024)
    branch = image_window(after, 0x142f7660c, 4)
    fields = []

    def field(offset, fmt, expected, name):
        actual, = struct.unpack_from('<' + fmt, data, offset)
        assert actual == expected, (name, hex(offset), actual, expected)
        fields.append(dict(name=name, offset=offset, bytes=struct.calcsize('<' + fmt), actual=actual))

    aligned = ((allocation + 31) & ~31) + 16
    usable = (size + (allocation & 0xffffffff) - (aligned & 0xffffffff)) & 0xffffffff
    assert usable < 0x80000000
    block_size = usable - 16
    bucket = block_size.bit_length() - 1
    field(0x10, 'Q', allocation, 'original-allocation')
    field(0x8, 'Q', aligned, 'aligned-allocation-header')
    field(0x118, 'Q', usable, 'usable-size')
    field(0x267, 'B', 1, 'small-allocation-table-enabled')
    field(0x2f8, 'Q', allocation & ~16383, 'allocation-16KiB-alignment')
    table = []
    # Captured helper: EAX=16304, CDQ; eight iterations, divisors 16..128.
    # Python's integer divmod is independent of the emitted C division code.
    for row in range(8):
        divisor = 16 * (row + 1)
        quotient, remainder = divmod(16304, divisor)
        field(0x278 + row * 16, 'Q', 0, 'table-empty-list-' + str(row))
        field(0x280 + row * 16, 'H', divisor, 'table-divisor-' + str(row))
        field(0x282 + row * 16, 'H', quotient, 'table-quotient-' + str(row))
        table.append(dict(dividend=16304, divisor=divisor, quotient=quotient, remainder=remainder))
    field(24 + bucket * 8, 'Q', aligned, 'BSR-selected-bucket')
    field(0x128, 'Q', 16, 'initial-header-size')
    field(0x230, 'Q', block_size, 'initial-free-bytes')
    field(0x238, 'Q', block_size, 'initial-largest-block')
    for offset in range(0x130, 0x230, 8):
        field(offset, 'Q', 0, 'empty-owner-list-' + hex(offset))
    field(0x260, 'I', 0, 'initial-owner-counter')
    field(0x268, 'Q', 0, 'initial-owner-pointer')
    vm = b['virtualMemoryAtStop']['observedAllocations'][0]
    old_vm = a['virtualMemoryAtStop']['observedAllocations'][0]
    assert vm['call'] == old_vm['call'] == 225 and vm['address'] == old_vm['address'] == hex(allocation)
    assert vm['queries'] == old_vm['queries'] and vm['requestedBytes'] == old_vm['requestedBytes']
    first, last, guard = vm['sampleWindows']
    assert first['address'] == hex(allocation) and first['readable'] and first['bytes'] == 32
    raw = bytes.fromhex(first['hex'])
    assert raw == bytes(16) + struct.pack('<IIQ', aligned & 0xffffffff, block_size, 0)
    assert last == old_vm['sampleWindows'][1]
    assert guard == old_vm['sampleWindows'][2] and not guard['readable']
    return dict(prefix=prefix, priorRecords224Through226Compared=True, objectAddress=hex(obj),
                checkedObjectFields=fields, actualDivisionTable=table, derivedBSRBucket=bucket,
                actualInitialAllocationHeader=first, allocationQueriesAndNoaccessTailPreserved=True,
                memoryClearBranchWord=int.from_bytes(branch, 'little'),
                completeMemoryClearVolatileStateQualified=False,
                windowsExecutionOracle=False, fullInitializationQualified=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    before_path = BASE / 'gta-vm-wrapper-startup-v1/receipt.json'
    before, after = read(before_path), read(a.capture)
    prepared = BASE / 'gta-consumer-arithmetic-code-v1'
    recipe = read(prepared / 'receipt.json')
    manifest = read(prepared / 'prepared/manifest.json')
    # Preserve the raw driver's post-run comparison failure. Native execution
    # finished normally; this separate inspector establishes the result.
    assert after['status'] == 'INCOMPLETE' and after['stage'] == 'reentry'
    assert after['failure'] == 'AssertionError: '
    assert read(a.capture.parent / 'reentry.stdout') == after['result']
    assert after['previousStartupReceiptSHA256'] == sha(before_path)
    assert after['preparedReceiptSHA256'] == sha(prepared / 'receipt.json')
    assert after['manifestSHA256'] == recipe['manifestSHA256'] == sha(prepared / 'prepared/manifest.json')
    original = Path(after['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == after['gameSHA256']
    for folder, record in ((a.capture.parent, after), (prepared, recipe)):
        for n, d in record['artifactSHA256'].items(): assert sha(folder / n) == d, n
        for n, d in record['sourceSHA256'].items(): assert sha(ROOT / n) == d, n
    findings = establish(before, after, manifest)
    rejected = []
    for label in ('wrongAllocation', 'wrongAlignedPointer', 'wrongDivisor', 'wrongQuotient',
                  'nonemptyList', 'wrongBSRBucket', 'wrongHeader', 'readableGuard', 'missingBranchWord',
                  'changedPriorCall', 'wrongActualEnableFlag', 'wrongInstruction'):
        old, bad, m = copy.deepcopy(before), copy.deepcopy(after), copy.deepcopy(manifest)
        rows = bad['result']['terminalImageObservation']['windows']
        item = next(r['window'] for r in rows if r['window']['address'] == '0x141f19190' and r['window']['bytes'] == 1024)
        blob = bytearray.fromhex(item['hex'])
        offsets = {'wrongAllocation': 0x10, 'wrongAlignedPointer': 8, 'wrongDivisor': 0x280,
                   'wrongQuotient': 0x282, 'nonemptyList': 0x278, 'wrongBSRBucket': 24 + 28 * 8}
        if label in offsets:
            blob[offsets[label]] ^= 1
            item['hex'] = blob.hex()
        elif label == 'wrongHeader':
            w = bad['result']['virtualMemoryAtStop']['observedAllocations'][0]['sampleWindows'][0]
            w['hex'] = '01' + w['hex'][2:]
        elif label == 'readableGuard':
            bad['result']['virtualMemoryAtStop']['observedAllocations'][0]['sampleWindows'][2]['readable'] = True
        elif label == 'missingBranchWord':
            next(r['window'] for r in rows if r['window']['address'] == '0x142f7660c')['readable'] = False
        elif label == 'changedPriorCall': bad['result']['apiTrace'][225]['handled'] = 0
        elif label == 'wrongActualEnableFlag': old['result']['sliceSamples'][-1]['registers'][9] = '0x0'
        else: m['operations'][str(0x1412e5251 - 0x140000000)]['bytes'] = '90'
        try: establish(old, bad, m)
        except AssertionError: rejected.append(label)
        else: raise AssertionError('Altered evidence admitted: ' + label)
    result = after['result']
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder) == manifest['decoderSHA256']
    window = result['terminalImageObservation']['windows'][0]
    next_code = []
    if window['requestAdmitted'] and window['window']['readable']:
        v = window['window']
        next_code = decode_prefix(decoder, int(v['address'], 16), bytes.fromhex(v['hex']))
    report = dict(status='ORIGINAL_GTA_CONSUMER_TABLE_AND_BSR_SELECTED_HEADER_WRITES_VERIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(a.capture), previousReceiptSHA256=sha(before_path),
        rawDriverReportingFailureRetained=after['failure'],
        qualifiedPrefixAnchorSHA256=sha(BASE / 'gta-cpuid-startup-v1/receipt.json'),
        findings=findings, alteredEvidenceRejected=rejected,
        nativeBudgetDelta=result['nativeInstructions'] - before['result']['nativeInstructions'],
        apiDispatchDelta=result['apiCalls'] - before['result']['apiCalls'],
        nextStatus=result['status'], nextAddress=result['resumeAddress'], nextTarget=result['stopTarget'],
        nextMissingFunction=result['missingFunction'], nextCapturedInstructions=next_code,
        sourceSHA256={**after['sourceSHA256'], 'Scripts/inspect_jsnow_consumer_arithmetic.py': sha(Path(__file__).resolve())},
        startupComplete=False, graphicsInitialized=False, gameFrameProduced=False, gameplayQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    with a.output.open('x') as f: f.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('status', 'nativeBudgetDelta', 'apiDispatchDelta', 'nextStatus', 'nextAddress')}))


if __name__ == '__main__': main()
