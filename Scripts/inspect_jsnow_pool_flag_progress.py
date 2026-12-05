#!/usr/bin/env python3
"""Inspect original third-pool stores and the reached flag continuation.

Only explicit original writes and one defined flag bit are modelled. The full
16KiB capture is retained without inventing values for the remaining bytes.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
import sys

from compare_jsnow_pool_flag_progress import compare_prefix
from inspect_jsnow_allocation_helper import legacy_object
from jsnow_profile_provenance import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
OWNER = 0x141f23520
DATA = 0x303db20000
SIZE = 0xac00000
IMAGE_BASE = 0x140000000


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def op(manifest, rva, encoding):
    operation = manifest['operations'][str(rva)]
    assert operation['bytes'] == operation['guardExpectedBytes'] == encoding, hex(rva)
    assert operation.get('control') != 'unsupported'
    return operation


def third_model(manifest, critical):
    values, masks = bytearray(16384), bytearray(16384)
    writes = []

    def put(offset, value, count, mask=255):
        raw = value.to_bytes(count, 'little')
        values[offset:offset + count] = raw
        masks[offset:offset + count] = bytes([mask]) * count
        writes.append(dict(offset=offset, bytes=count, value=hex(value), byteMask=hex(mask)))

    table = op(manifest, 0x12de179, '488d0560d08600')
    table_address = IMAGE_BASE + 0x12de179 + table['length'] + table['displacement']
    assert table_address == 0x141b4b1e0
    for rva, encoding in (
        (0x12de186, '488901'), (0x12de194, '488d8382020000'),
        (0x12de19b, '4533f6'), (0x12de19e, 'ffc9'),
        (0x12de1a0, '4c8970f6'), (0x12de1a4, '448970fe'),
        (0x12de1a8, '488d4010'), (0x12de1ac, '79f0'),
        (0x12de1e0, '808b0423000001'), (0x12de1fe, 'c1e717'),
        (0x12de201, 'ffc7'), (0x12de20c, '4488b366020000'),
        (0x12de213, '4889b320010000'), (0x12de21a, '89bb70020000'),
        (0x12e5135, '48895110'), (0x12e514e, '33c9'),
        (0x12e5153, '888f67020000'), (0x12e5159, '482500c0ffff'),
        (0x12e515f, '488987f8020000'), (0x12e5172, '488d431f'),
        (0x12e5176, 'bd10000000'), (0x12e517f, '4883e0e0'),
        (0x12e5185, '41b800010000'), (0x12e518b, '4803c5'),
        (0x12e518e, '48894708'), (0x12e5192, '8b4710'),
        (0x12e5195, '2b4708'), (0x12e5198, '03f0'),
        (0x12e519d, '48899f18010000'), (0x12e51b1, '480fbdc3'),
        (0x12e51b7, '48894cc718'), (0x12e51bc, '4889af28010000'),
        (0x12e51c3, '48899f30020000'), (0x12e51ca, '48899f38020000'),
        (0x12e51d1, '488d87b0010000'), (0x12e51d8, '4883608000'),
        (0x12e51dd, '48832000'), (0x12e51e1, '488d4008'),
        (0x12e51e5, '48ffcd'), (0x12e51e8, '75ee'),
        (0x12e520a, '21af60020000'), (0x12e5210, '4821af68020000')):
        op(manifest, rva, encoding)
    aligned = ((DATA + 31) & ~31) + 16
    usable = SIZE + ((DATA - aligned) & 0xffffffff)
    usable &= 0xffffffff
    block_bytes = usable - 16
    bucket = block_bytes.bit_length() - 1
    assert aligned == DATA + 16 and usable == 0xabffff0 and block_bytes == 0xabfffe0 and bucket == 27
    put(0, table_address, 8)
    put(8, aligned, 8)
    put(0x10, DATA, 8)
    for offset in range(0x18, 0x118):
        put(offset, 0, 1)
    put(0x18 + 8 * bucket, aligned, 8)
    put(0x118, usable, 8)
    put(0x120, SIZE, 8)
    put(0x128, 16, 8)
    for index in range(16):
        put(0x130 + index * 8, 0, 8)
        put(0x1b0 + index * 8, 0, 8)
    put(0x230, block_bytes, 8)
    put(0x238, block_bytes, 8)
    put(0x260, 0, 4)
    put(0x266, 0, 1)
    put(0x267, 0, 1)
    put(0x268, 0, 8)
    put(0x270, (8 << 23) + 1, 4)
    for index in range(8):
        put(0x278 + 16 * index, 0, 8)
        put(0x280 + 16 * index, 0, 4)
    put(0x2f8, DATA & ~16383, 8)
    # No earlier runtime capture proves all eight flag bits. The original OR
    # defines bit0=1; the exact helper with DL=0 defines only its cleared bit.
    put(0x2304, 0, 1, mask=1)
    cs = struct.pack('<QiiQQQ', 0xffffffffffffffff, -1, 0, 0, 0, 0)
    assert critical['call'] == 267 and critical['function'] == 'InitializeCriticalSectionAndSpinCount'
    assert critical['ip'] == '0x1412de1f3' and critical['handled'] == 1
    assert critical['arguments'] == [hex(OWNER + 0x2308), '0x3e8', '0x2004', '0x8']
    assert critical['outputAfter'] == dict(address=hex(OWNER + 0x2308), bytes=40, readable=True, hex=cs.hex())
    for index, value in enumerate(cs):
        put(0x2308 + index, value, 1)
    return bytes(values), bytes(masks), writes, aligned, usable, block_bytes, bucket


def capture_object(result, key, address):
    pieces = result[key]['windows']
    assert len(pieces) == 4
    data = []
    for index, piece in enumerate(pieces):
        window = piece['window']
        assert piece['requestAdmitted'] and window['readable'] and window['bytes'] == 4096
        assert window['address'] == hex(address + 4096 * index)
        raw = bytes.fromhex(window['hex'])
        assert len(raw) == 4096
        data.append(raw)
    return b''.join(data)


def classify_boundary(result, manifest):
    address = int(result['resumeAddress'], 16)
    rva = address - IMAGE_BASE
    views = result['terminalImageObservation']['windows']
    view = views[0]
    window = view['window']
    assert view['requestAdmitted'] and window['readable']
    assert window['address'] == result['resumeAddress'] and window['bytes'] == 4096
    raw = bytes.fromhex(window['hex'])
    assert len(raw) == 4096
    operation = manifest['operations'].get(str(rva))
    covering = [w for w in manifest['executionCodeWindows'] if w['rva'] <= rva < w['rva'] + w['bytes']]
    if operation and operation.get('control') == 'unsupported' and not covering and 'guardExpectedBytes' not in operation:
        category = 'UNWINDOWED_PREPARATION_STOP_REQUIRES_OBSERVED_LIVE_CODE'
        need = 'Prepare the reached original live instructions within explicit guarded capture policy; classify unsupported encodings before implementation'
        mutation = False
    elif operation and operation.get('codeWindowBoundary'):
        category = 'TRUNCATED_ADMITTED_WINDOW_BOUNDARY'
        need = 'Prepare only the complete actually captured continuation, preserving instruction guards'
        mutation = False
    elif operation and 'guardExpectedBytes' in operation and not raw.startswith(bytes.fromhex(operation['guardExpectedBytes'])):
        category = 'ADMITTED_EXPECTED_BYTE_MISMATCH'
        need = 'Investigate the actual original byte-version change before preparing new code'
        mutation = True
    elif result['status'] == 5:
        category = 'OBSERVATION_BOUNDARY'
        need = 'Inspect the reached state and focus the existing observation window without arbitrary global-budget increases'
        mutation = False
    else:
        category = 'REACHED_BOUNDARY_REQUIRES_ITS_OWN_SEMANTIC_ANALYSIS'
        need = 'Analyze the actual reached operation and captured state; do not fabricate an API or return'
        mutation = False
    return dict(status=result['status'], address=result['resumeAddress'], stopTarget=result['stopTarget'],
                classification=category, admittedCodeByteMismatchProved=mutation,
                preparedOperation=operation, coveringAdmittedWindows=covering,
                capturedFirst32Bytes=raw[:32].hex(), requiredNextWork=need)


def establish(context, record):
    baseline, anchor, foundation, oldpool, default, before, manifest = context
    prefix = compare_prefix(baseline, anchor, foundation, oldpool, default, before, record, manifest)
    result = record['result']
    assert record['status'] == 'ORIGINAL_GTA_POOL_FLAG_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert not record.get('failure') and record['originalEntryRestarted']
    assert not record['guestCheckpointRestored'] and not record['originalGuestInstructionsSkipped']
    assert not record['originalGamePatched'] and not result['interpreterInstructions']
    assert not result['apiTraceTruncated'] and not result['observationWallLimitReached']
    assert (record['instructionCeiling'], record['nativeWallSeconds'], record['processDeadlineSeconds'],
            record['targetFollowupInstructions']) == (18000000000, 1485, 1500, 1000000)
    assert result['terminalImageObservation']['cpuResultAndSnapshotUnchanged']
    assert not 0x1412e6dbc <= int(result['resumeAddress'], 16) < 0x1412e6ddd
    incoming = before['result']['sliceSamples'][-1]
    assert incoming['ip'] == '0x1412e6dbc'
    assert incoming['registers'][1] == hex(OWNER) and incoming['registers'][2] == '0x0'
    op(manifest, 0x1201, '33d2')
    op(manifest, 0x1203, '488bcd')
    assert op(manifest, 0x1206, 'e8b15b2e01')['callTarget'] == 0x12e6dbc
    trace = result['apiTrace']
    assert len(trace) >= 274
    values, masks, writes, aligned, usable, block_bytes, bucket = third_model(manifest, trace[266])
    actual = capture_object(result, 'thirdPoolObjectAtStop', OWNER)
    assert all((got & mask) == (want & mask) for got, want, mask in zip(actual, values, masks, strict=True))
    for offset, encoding in (
        (0x12e6dbc, '448a8904230000'), (0x12e6dc3, '458ac1'),
        (0x12e6dc6, '418ac1'), (0x12e6dc9, '4432c2'), (0x12e6dcc, '2401'),
        (0x12e6dce, '4180e001'), (0x12e6dd2, '4532c1'),
        (0x12e6dd5, '44888104230000'), (0x12e6ddc, 'c3')):
        op(manifest, offset, encoding)
    assert legacy_object(result) == legacy_object(before['result'])
    assert result['allocationMetadataAtStop'] == before['result']['allocationMetadataAtStop']
    assert result['secondPoolObjectAtStop'] == before['result']['secondPoolObjectAtStop']
    assert result['secondAllocationMetadataAtStop'] == before['result']['secondAllocationMetadataAtStop']
    allocations = result['virtualMemoryAtStop']['observedAllocations']
    earlier = before['result']['virtualMemoryAtStop']['observedAllocations']
    assert len(earlier) == 7 and allocations[:7] == earlier
    third = next(a for a in allocations if a['call'] == 265)
    assert third['address'] == hex(DATA) and third['requestedBytes'] == SIZE + 4096
    assert third['sampleWindows'][0] == dict(address=hex(DATA), bytes=32, readable=True,
        hex=(bytes(16) + struct.pack('<II', aligned & 0xffffffff, block_bytes) + bytes(8)).hex())
    boundary = classify_boundary(result, manifest)
    return dict(prefix=prefix, backendPrefixRecordsCompared=274,
                thirdObjectCaptureBytes=len(actual), whole16KiBThirdObjectModelCompared=False,
                fullByteMaskCompared=sum(mask == 255 for mask in masks), separatelyCheckedFlagBits=1,
                untouchedThirdObjectBytesNotAssumedZero=True, originalWriteExpectations=writes,
                knownObjectPointer=hex(OWNER), alignedDataPointer=hex(aligned), rawDataPointer=hex(DATA),
                usableBytes=usable, blockBytes=block_bytes, bsrBucket=bucket,
                originalFlagOROneAndHelperBitZeroClearChecked=True,
                flagAddress=hex(OWNER + 0x2304), finalFlagByteObserved=actual[0x2304],
                unobservedPreHelperUpperFlagBitsIndependentlyVerified=False,
                criticalSection40BytesMatchActualAPIOutput=True,
                originalAllocationHeaderLowPointerAndSizePackingChecked=True,
                headerBytesBeyondFirst32IndependentlyCaptured=False,
                priorTwoFullObjectsAndMetadataUnchanged=True, sevenEarlierVMStatesAndGuardsPreserved=True,
                additionalVMRecordsRetained=len(allocations) - 7,
                newNativeBudgetUnits=result['nativeInstructions'] - before['result']['nativeInstructions'],
                newAPIDispatches=result['apiCalls'] - before['result']['apiCalls'],
                newBackendRecords=trace[274:], nextBoundary=boundary,
                flagHelperALReturnIndependentlyCaptured=False,
                allTerminalRegistersIndependentlyVerified=False, fullInstructionTraceRecorded=False,
                independentWindowsWholeProgramOracle=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    capture_path = args.capture.resolve()
    record = read(capture_path)
    previous_path = BASE / 'gta-vm-profile-startup-v2/receipt.json'
    before = read(previous_path)
    prepared = BASE / 'gta-pool-flag-code-v1'
    recipe = read(prepared / 'receipt.json')
    manifest = read(prepared / 'prepared/manifest.json')
    proof_path = BASE / 'pool-flag-prefix-comparison-v1.json'
    proof = read(proof_path)
    assert proof['status'] == 'CAPTURED_FLAG_COVERAGE_AND_274_RECORD_PREFIX_COMPARISON_QUALIFIED_NOT_GAMEPLAY'
    assert proof['captureReceiptSHA256'] == sha(previous_path) and len(proof['alteredEvidenceRejected']) == 13
    assert record['previousStartupReceiptSHA256'] == sha(previous_path)
    assert record['flagComparisonSHA256'] == sha(proof_path)
    assert record['manifestSHA256'] == recipe['manifestSHA256'] == sha(prepared / 'prepared/manifest.json')
    assert record['preparedReceiptSHA256'] == sha(prepared / 'receipt.json')
    assert read(capture_path.parent / 'reentry.stdout') == record['result']
    for folder, item in ((capture_path.parent, record), (previous_path.parent, before), (prepared, recipe), (BASE, proof)):
        verify(folder, item)
    context = (read(BASE / 'gta-cpuid-startup-v1/receipt.json'),
               read(BASE / 'gta-vm-forwarder-startup-v1/receipt.json'),
               read(BASE / 'gta-allocation-helper-startup-v1/receipt.json'),
               read(BASE / 'gta-metadata-list-startup-v1/receipt.json'),
               read(BASE / 'gta-second-pool-startup-v1/receipt.json'), before, manifest)
    findings = establish(context, record)
    assert findings['prefix'] == record['comparison']
    rejected = []
    labels = ('wrongEstablishedAPI', 'wrongThirdPointer', 'wrongUsableSize', 'wrongBSRSlot',
              'unclearedKnownArrayByte', 'wrongBlockSize', 'wrongStridedClear', 'wrongBucketOptions',
              'flagBitNotCleared', 'corruptPreservedCSByte', 'corruptCSAPIOutput',
              'wrongThirdCaptureAddress', 'shortThirdCapture', 'changedFirstObject',
              'changedSecondMetadata', 'removedPriorVMGuard', 'corruptAllocationHeader',
              'wrongNextCodeAddress', 'changedGlobalLimit')
    for label in labels:
        bad = copy.deepcopy(record)
        result = bad['result']
        if label == 'wrongEstablishedAPI':
            result['apiTrace'][273]['raxAfter'] = '0x0'
        elif label in ('wrongThirdPointer', 'wrongUsableSize', 'wrongBSRSlot', 'unclearedKnownArrayByte',
                       'wrongBlockSize', 'wrongStridedClear', 'wrongBucketOptions', 'flagBitNotCleared', 'corruptPreservedCSByte'):
            offset = dict(wrongThirdPointer=8, wrongUsableSize=0x118, wrongBSRSlot=0xf0,
                unclearedKnownArrayByte=0x30, wrongBlockSize=0x230, wrongStridedClear=0x278,
                wrongBucketOptions=0x270, flagBitNotCleared=0x2304, corruptPreservedCSByte=0x2308)[label]
            window = result['thirdPoolObjectAtStop']['windows'][offset // 4096]['window']
            raw = bytearray.fromhex(window['hex']); raw[offset % 4096] ^= 1; window['hex'] = raw.hex()
        elif label == 'corruptCSAPIOutput':
            result['apiTrace'][266]['outputAfter']['hex'] = '00' * 40
        elif label == 'wrongThirdCaptureAddress':
            result['thirdPoolObjectAtStop']['windows'][1]['window']['address'] = '0x0'
        elif label == 'shortThirdCapture':
            window = result['thirdPoolObjectAtStop']['windows'][2]['window']; window['hex'] = window['hex'][:-2]
        elif label == 'changedFirstObject':
            window = result['terminalImageObservation']['windows'][8]['window']
            raw = bytearray.fromhex(window['hex']); raw[0x210] ^= 1; window['hex'] = raw.hex()
        elif label == 'changedSecondMetadata':
            table = result['secondAllocationMetadataAtStop']; raw = bytearray.fromhex(table['hex'])
            raw[100000] ^= 1; table['hex'] = raw.hex()
        elif label == 'removedPriorVMGuard':
            result['virtualMemoryAtStop']['observedAllocations'][6]['queries'][1]['protection'] = 4
        elif label == 'corruptAllocationHeader':
            window = result['virtualMemoryAtStop']['observedAllocations'][6]['sampleWindows'][0]
            raw = bytearray.fromhex(window['hex']); raw[16] ^= 1; window['hex'] = raw.hex()
        elif label == 'wrongNextCodeAddress':
            result['terminalImageObservation']['windows'][0]['window']['address'] = '0x0'
        else:
            bad['instructionCeiling'] += 1
        try:
            establish(context, bad)
        except AssertionError:
            rejected.append(label)
        else:
            raise AssertionError('Altered evidence accepted: ' + label)
    sources = {str(Path(__file__).resolve().relative_to(ROOT)): sha(__file__)}
    for module in tuple(sys.modules.values()):
        path = getattr(module, '__file__', None)
        if not path:
            continue
        path = Path(path).resolve()
        if path.parent == ROOT / 'Scripts' and path != Path(__file__).resolve():
            name = str(path.relative_to(ROOT))
            assert record['sourceSHA256'][name] == sha(path), name
            sources[name] = sha(path)
    output = dict(status='ACTUAL_GTA_THIRD_POOL_KNOWN_STORES_AND_FLAG_CLEAR_VERIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(capture_path), previousReceiptSHA256=sha(previous_path),
        preparationReceiptSHA256=sha(prepared / 'receipt.json'), prefixComparisonSHA256=sha(proof_path),
        findings=findings, alteredEvidenceRejected=rejected, sourceSHA256=sources,
        rawEvidenceModified=False, originalGamePatched=False, runtimeChanged=False,
        compilerChanged=False, nativeExecutionPerformed=False, startupComplete=False,
        graphicsInitialized=False, gameFrameProduced=False, gameplayQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    args.output.resolve().relative_to(ROOT / 'Reports/local')
    with args.output.open('x') as destination:
        destination.write(json.dumps(output, indent=2) + '\n')
    print(json.dumps(dict(status=output['status'], fullByteMaskCompared=findings['fullByteMaskCompared'],
        separatelyCheckedFlagBits=1, rejected=len(rejected), nextBoundary=findings['nextBoundary']['address'],
        nextClassification=findings['nextBoundary']['classification'])))


if __name__ == '__main__':
    main()
