#!/usr/bin/env python3
"""Check the completed second pool and the actually reached allocation failure.

This is a read-only evidence inspector. Expected bytes follow original x64
stores, not generated C. Unwritten object bytes are compared with the preserved
initial image, not a claimed pre-constructor runtime snapshot or Windows oracle.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import struct

from compare_jsnow_pool_observation import compare_prefix
from compare_jsnow_pointer_encoding import rol17
from inspect_jsnow_allocation_helper import legacy_object
from inspect_jsnow_zero_initializer import word


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
IMAGE_BASE = 0x140000000
OWNER = 0x141f1f520
NEXT_OWNER = 0x141f23520
METADATA = 0x302daa0000
DATA = 0x302db10000
RECORDS = 32767
RECORD_BYTES = 13


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as source:
        for piece in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(piece)
    return digest.hexdigest()


def verify_frozen(folder, record):
    """Verify sealed snapshots without depending on mutable runtime headers."""
    for name, digest in record.get('artifactSHA256', {}).items():
        assert sha(folder / name) == digest, name
    for name, digest in record['sourceSHA256'].items():
        assert sha(folder / 'sources' / name) == digest, name


def operation(manifest, rva, encoding):
    op = manifest['operations'][str(rva)]
    assert op['bytes'] == op['guardExpectedBytes'] == encoding, hex(rva)
    assert op.get('control') != 'unsupported', hex(rva)
    return op


def original_models(manifest, initial_object):
    """Apply original constructor, initializer, list and original-return stores."""
    expected = bytearray(initial_object)
    written = bytearray(len(expected))

    def put(offset, value, size):
        assert 0 <= offset <= len(expected) - size
        expected[offset:offset + size] = value.to_bytes(size, 'little')
        written[offset:offset + size] = bytes([1]) * size

    # The reached caller selects the same constructor, 8192-byte blocks, and a
    # desired 1GiB pool. The helper admits its first 256MiB piece, as in pool 1.
    caller = operation(manifest, 0x115e, '488d0dbbe3f101')
    assert IMAGE_BASE + 0x115e + caller['length'] + caller['displacement'] == OWNER
    operation(manifest, 0x1165, '41b800000040')
    assert operation(manifest, 0x1174, 'e823ce2d01')['callTarget'] == 0x12ddf9c
    for rva, encoding in (
        (0x12ddfa5, '488d05e4ce8600'), (0x12ddfc3, '488901'),
        (0x12ddfca, '488d8308020000'), (0x12ddfd1, 'ffc9'),
        (0x12ddfd3, '4c8950f8'), (0x12ddfd7, '4c8910'),
        (0x12ddfda, '4c895008'), (0x12ddfde, '4c895010'),
        (0x12ddfe2, '4c8d0de7cc8600'), (0x12ddfe9, '4c8948f0'),
        (0x12ddfed, '4c895018'), (0x12ddff1, '488d80e0010000'),
        (0x12ddffa, '838bf0010000ff'), (0x12de001, '4c8983e0010000'),
        (0x12de008, '488993e8010000'), (0x12de00f, '448993f4010000'),
        (0x12de016, '488d83f83d0000'), (0x12de01d, 'b920000000'),
        (0x12de022, '4c899000010000'), (0x12de029, '4c8910')):
        operation(manifest, rva, encoding)
    put(0, 0x141b4ae90, 8)
    for offset in (8, 16, 24, 32, 40):
        put(offset, 0, 8)
    put(0x1e0, 0x40000000, 8)
    put(0x1e8, 8192, 8)
    put(0x1f0, 0xffffffff, 4)
    put(0x1f4, 0, 4)
    for index in range(32):
        start = 0x208 + index * 480
        for delta in (-8, 0, 8, 16, 24):
            put(start + delta, 0, 8)
        put(start - 16, 0x141b4acd0, 8)
        put(0x3df8 + index * 8, 0, 8)
        put(0x3ef8 + index * 8, 0, 8)

    # Real allocator output enters the constructor through its pointer arrays.
    operation(manifest, 0x12e3d5e, '49898600ffffff')
    operation(manifest, 0x12e3d74, '498906')
    put(0x3df8, METADATA, 8)
    put(0x3ef8, DATA, 8)
    for rva, encoding in (
        (0x12ddea4, '48895108'), (0x12ddeab, '488901'),
        (0x12ddeb6, '48894110'), (0x12ddeba, '4883612800'),
        (0x12dded5, '48ffcf'), (0x12dded8, '488d4b28'),
        (0x12e4059, '48895108'), (0x12e405d, '4c8901'),
        (0x12e4066, '48895910'), (0x12e407d, '486bc90d'),
        (0x12e4087, '44891401'), (0x12e4091, '4489540104'),
        (0x12e4099, '6644214c0108'), (0x12e409f, '6609540108'),
        (0x12e40ad, '6644214c0108'), (0x12e40bc, '6644894c010a'),
        (0x12e40c5, 'c644010cff'), (0x12e40d9, '834860ff'),
        (0x12e40dd, '8918'), (0x12e40df, '8958a0'),
        (0x12e40ef, '41b880000000')):
        operation(manifest, rva, encoding)
    put(0x1f8, 0x141b4acd0, 8)
    put(0x200, DATA, 8)
    put(0x208, METADATA, 8)
    descriptor = 0x220
    put(descriptor, METADATA, 8)
    put(descriptor + 8, RECORDS, 8)
    put(descriptor + 16, 0, 8)
    for offset in range(descriptor + 0x18, descriptor + 0x158):
        put(offset, 0, 1)
    for offset in range(descriptor + 0x158, descriptor + 0x1b8):
        put(offset, 0xff, 1)
    row = struct.pack('<IIHHB', 0xfffffffe, 0xfffffffe, 0x18, 0xffff, 0xff)
    table = bytearray(row * RECORDS)
    partitions = []
    for rva, encoding in (
        (0x12e4104, '448bfe'), (0x12e4107, '4d85fe'),
        (0x12e4114, 'e8f3aeffff'), (0x12e4119, '4903df'),
        (0x12e411c, 'ffcd'), (0x12e411e, 'd1ee'),
        (0x12df028, '664321440a08'), (0x12df036, '664309440a08'),
        (0x12df043, '45890c02'), (0x12df052, '4189440a04'),
        (0x12df05f, '413bc1'), (0x12df070, '41ff8493f8000000'),
        (0x12df078, '41899c9358010000')):
        operation(manifest, rva, encoding)
    for bit in range(14, -1, -1):
        start = 32768 - (1 << (bit + 1))
        struct.pack_into('<IIHHB', table, start * RECORD_BYTES,
                         0xffffffff, 0xffffffff, bit, 0xffff, 0xff)
        put(descriptor + 0xf8 + 4 * bit, 1, 4)
        put(descriptor + 0x158 + 4 * bit, start, 4)
        partitions.append(dict(bit=bit, firstRecord=start, records=1 << bit))
    assert sum(p['records'] for p in partitions) == RECORDS
    # These original stores are after inner RET, proving return progress.
    for rva, encoding in (
        (0x12ddee7, '48897320'), (0x12ddef0, '480fafc7'),
        (0x12ddef9, '48894318'), (0x12e3e4c, 'ff83f4010000'),
        (0x12de03d, '8983f0010000'), (0x12de043, '488bc3'),
        (0x12de04b, 'c3')):
        operation(manifest, rva, encoding)
    put(0x210, 8192 * RECORDS, 8)
    put(0x218, 8192, 8)
    put(0x1f0, 0, 4)
    put(0x1f4, 1, 4)
    return bytes(expected), bytes(table), partitions, sum(written)


def establish(baseline, anchor, foundation, previous, record, manifest, initial_object, runtime):
    prefix = compare_prefix(baseline, anchor, foundation, previous, record, manifest)
    result = record['result']
    assert record['status'] == 'ORIGINAL_GTA_SECOND_POOL_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert not record.get('failure') and record['originalEntryRestarted']
    assert not record['originalGamePatched'] and not record['guestCheckpointRestored']
    assert not record['originalGuestInstructionsSkipped']
    assert not result['observationWallLimitReached'] and not result['exited']
    assert result['status'] == 3 and result['resumeAddress'] == result['stopAddress'] == '0x1412e51ea'
    assert result['stopTarget'] == '0x0'
    assert result['nativeInstructions'] == 14501973753 and result['apiCalls'] == 269
    assert result['targetInstructions'] == 14501283610
    assert result['nativeInstructions'] - result['targetInstructions'] == 690143 < 1000000
    assert len(result['apiTrace']) == 266
    assert record['newBackendRecords'] == result['apiTrace'][257:]
    assert (record['instructionCeiling'], record['nativeWallSeconds'], record['processDeadlineSeconds']) == (18000000000, 1485, 1500)
    assert not result['apiTraceTruncated'] and not result['interpreterInstructions']
    observation = result['terminalImageObservation']
    assert observation['cpuResultAndSnapshotUnchanged']
    assert len(observation['windows']) == 76
    assert observation['windows'][4:7] == previous['result']['terminalImageObservation']['windows'][4:7]
    assert observation['windows'][12:] == previous['result']['terminalImageObservation']['windows'][12:]
    assert observation['windows'][7]['window'] == dict(address='0x141f1b4c0', bytes=4, readable=True, hex='6d000000')
    assert legacy_object(result) == legacy_object(previous['result'])
    assert result['allocationMetadataAtStop'] == previous['result']['allocationMetadataAtStop']

    expected_object, expected_table, partitions, written = original_models(manifest, initial_object)
    pieces = result['secondPoolObjectAtStop']['windows']
    assert len(pieces) == 4
    for index, piece in enumerate(pieces):
        window = piece['window']
        assert piece['requestAdmitted'] and window['readable'] and window['bytes'] == 4096
        assert window['address'] == hex(OWNER + index * 4096)
        assert len(bytes.fromhex(window['hex'])) == 4096
    actual_object = b''.join(bytes.fromhex(p['window']['hex']) for p in pieces)
    assert actual_object == expected_object
    table = result['secondAllocationMetadataAtStop']
    assert table['pointerSlot'] == hex(OWNER + 0x3df8) and table['pointerReadable']
    assert table['address'] == hex(METADATA) and table['readable']
    assert table['recordCount'] == RECORDS and table['recordBytes'] == RECORD_BYTES
    assert table['bytes'] == len(expected_table) == 425971
    assert bytes.fromhex(table['hex']) == expected_table

    # Old allocations and both NOACCESS tails remain exactly as observed.
    allocations = result['virtualMemoryAtStop']['observedAllocations']
    old_allocations = copy.deepcopy(previous['result']['virtualMemoryAtStop']['observedAllocations'])
    assert len(allocations) == len(old_allocations) == 6
    for window in old_allocations[4]['sampleWindows']:
        raw = bytearray.fromhex(window['hex'])
        for index in range(len(raw)):
            at = int(window['address'], 16) + index - METADATA
            if 0 <= at < len(expected_table):
                raw[index] = expected_table[at]
        window['hex'] = raw.hex()
    assert allocations == old_allocations

    trace = result['apiTrace']
    seed = int(trace[30]['raxAfter'], 16)
    calls = trace[257:264]
    names = ['EnterCriticalSection', 'DecodePointer', 'DecodePointer', 'HeapSize',
             'EncodePointer', 'EncodePointer', 'LeaveCriticalSection']
    ips = [0x141809e69, 0x1417f7ffd, 0x1417f800d, 0x141803612,
           0x1417f809b, 0x1417f80a8, 0x14180a025]
    for index, (call, name, ip) in enumerate(zip(calls, names, ips, strict=True)):
        assert call['call'] == 258 + index and call['function'] == name and call['ip'] == hex(ip)
        assert call['library'] == 'kernel32.dll' and call['nameSource'] == 'import' and call['handled'] == 1
        assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
        assert call['lastErrorBefore'] == call['lastErrorAfter'] == 0
        op = manifest['operations'][str(ip - IMAGE_BASE)]
        assert op['bytes'] == op['guardExpectedBytes']
        assert manifest['imports'][str(op['importSlot'])]['name'] == name
        assert call['outputBefore'] == call['outputAfter'] == dict(address='0x0', bytes=0, readable=False, hex='')
    assert calls[0]['arguments'][0] == calls[6]['arguments'][0] == '0x142f76700'
    assert int(calls[0]['raxBefore'], 16) == int(calls[0]['raxAfter'], 16) == OWNER
    assert calls[6]['raxBefore'] == calls[6]['raxAfter']  # Existing void-API policy only.
    for index, address in ((1, 0x72002260), (2, 0x72002280)):
        assert int(calls[index]['arguments'][0], 16) == seed ^ rol17(address)
        assert int(calls[index]['raxAfter'], 16) == address
        assert calls[index]['raxBefore'] == calls[index - 1]['raxAfter']
    assert calls[3]['arguments'][:3] == ['0x600000000010', '0x0', '0x72002260']
    assert calls[3]['raxAfter'] == '0x100'
    for index, address in ((4, 0x141998bc4), (5, 0x72002288)):
        assert int(calls[index]['arguments'][0], 16) == address
        assert int(calls[index]['raxAfter'], 16) == seed ^ rol17(address)
    assert calls[5]['raxBefore'] == calls[4]['raxAfter']

    alloc, critical = trace[264:]
    assert alloc['call'] == 265 and alloc['function'] == 'VirtualAlloc' and alloc['ip'] == '0x1412e9c6b'
    assert alloc['arguments'] == ['0x0', '0xac01000', '0x3000', '0x4']
    assert alloc['raxBefore'] == '0xfffff000' and alloc['raxAfter'] == '0x0'
    assert alloc['lastErrorBefore'] == 0 and alloc['lastErrorAfter'] == 8
    assert critical['call'] == 266 and critical['function'] == 'InitializeCriticalSectionAndSpinCount'
    assert critical['ip'] == '0x1412de1f3'
    assert critical['arguments'] == ['0x141f25828', '0x3e8', '0x2004', '0x8']
    assert critical['raxBefore'] == '0x141f23820' and critical['raxAfter'] == '0x1'
    assert critical['lastErrorBefore'] == critical['lastErrorAfter'] == 8
    assert alloc['outputBefore'] == alloc['outputAfter'] == dict(address='0x0', bytes=0, readable=False, hex='')
    assert critical['outputBefore'] == dict(address='0x141f25828', bytes=40, readable=True, hex=bytes(40).hex())
    assert critical['outputAfter'] == dict(address='0x141f25828', bytes=40, readable=True,
        hex=struct.pack('<QiiQQQ', 0xffffffffffffffff, -1, 0, 0, 0, 0).hex())
    for call in (alloc, critical):
        assert call['handled'] == 1 and call['library'] == 'kernel32.dll' and call['nameSource'] == 'import'
        assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
        op = manifest['operations'][str(int(call['ip'], 16) - IMAGE_BASE)]
        assert op['bytes'] == op['guardExpectedBytes']
        assert manifest['imports'][str(op['importSlot'])]['name'] == call['function']

    # Frozen runtime rejects on this arithmetic guard before calloc/mmap. Six
    # live allocations and no release calls establish the actual quota usage.
    assert not any(c['function'] == 'VirtualFree' for c in trace)
    used = sum(a['requestedBytes'] for a in allocations)
    assert used == 0x3dad6000
    limit = int(re.search(r'#define JN_PREPARED_VM_LIMIT UINT64_C\((0x[0-9a-f]+)\)', runtime[0]).group(1), 16)
    assert limit == 0x40000000
    assert 'if(size>JN_PREPARED_VM_LIMIT-process->virtual_bytes)return 8;' in runtime[1]
    assert 'process->virtual_bytes+=size;*output=base;return 0;' in runtime[1]
    assert used + 0xac01000 == 0x486d7000 > limit
    assert all(a['requestedBytes'] % 4096 == 0 for a in allocations)

    # The original wrapper tests zero and returns it; the caller then passes
    # zero to the original constructor. No new missing API or ISA is involved.
    for rva, encoding in (
        (0x11b2, '33d2'), (0x11b4, 'b90000c00a'), (0x11b9, 'e8728a2e01'),
        (0x12e9c71, '488bd8'), (0x12e9c74, '4885c0'), (0x12e9c77, '741a'),
        (0x12e9c93, '488bc3'), (0x11e5, '488bd0'), (0x11e8, '488bcd'),
        (0x11eb, 'c644242000'), (0x11f0, 'e86bcf2d01'),
        (0x12de18c, '488bea'), (0x12de206, '488bd5'),
        (0x12de220, 'e8f36e0000'), (0x12e512f, '488bda'),
        (0x12e5135, '48895110'), (0x12e5172, '488d431f'),
        (0x12e5176, 'bd10000000'), (0x12e517f, '4883e0e0'),
        (0x12e518b, '4803c5'), (0x12e518e, '48894708'),
        (0x12e5198, '03f0'), (0x12e519a, '4863de'),
        (0x12e51a9, '488b4f08'), (0x12e51ad, '4883c3f0'),
        (0x12e51d1, '488d87b0010000'), (0x12e51d8, '4883608000'),
        (0x12e51dd, '48832000'), (0x12e51e1, '488d4008'),
        (0x12e51e5, '48ffcd'), (0x12e51e8, '75ee')):
        operation(manifest, rva, encoding)
    fault = operation(manifest, 0x12e51ea, '216908')
    assert fault['base'] == 1 and fault['index'] == -1 and fault['reg'] == 5
    assert fault['displacement'] == 8 and fault['width'] == 4
    final = result['sliceSamples'][-1]
    regs = [int(v, 16) for v in final['registers']]
    anchor_sample = next(s for s in result['sliceSamples'] if s['ip'] == '0x140001108')
    main_rsp = int(anchor_sample['registers'][4], 16)
    aligned = ((0 + 31) & ~31) + 16
    expected_regs = {0: NEXT_OWNER + 0x1b0 + 16 * 8, 1: aligned, 2: 0,
                     3: 0xac00000 - 32, 4: main_rsp - 96, 5: 0,
                     6: 0xac00000 - aligned, 7: NEXT_OWNER}
    assert all(regs[index] == value for index, value in expected_regs.items())
    assert regs[1] + fault['displacement'] == 0x18
    assert final['flags'] & 0x8d5 == 0x44
    assert final['flags'] & ~0x8d5 == anchor_sample['flags'] & ~0x8d5
    # XMM equality is observed, not a full proof of every intervening instruction.
    assert final['xmm'] == anchor_sample['xmm']
    saved = {main_rsp - 8: 0x1400011f5, main_rsp - 56: 0x1412de225,
             main_rsp - 48: NEXT_OWNER, main_rsp - 40: 0,
             main_rsp - 32: 0xac00000, main_rsp - 64: (8 << 23) + 1,
             main_rsp + 8: NEXT_OWNER, main_rsp + 16: int(anchor_sample['registers'][6], 16),
             main_rsp + 24: int(anchor_sample['registers'][7], 16)}
    assert all(word(final['stackMemory'], address) == value for address, value in saved.items())
    stop_window = observation['windows'][0]['window']
    assert stop_window['readable'] and stop_window['address'] == result['resumeAddress']
    assert bytes.fromhex(stop_window['hex'])[:3] == bytes.fromhex(fault['bytes'])
    return dict(prefix=prefix, all425971SecondMetadataBytesCompared=True,
                secondMetadataSHA256=hashlib.sha256(expected_table).hexdigest(),
                whole16KiBSecondObjectCompared=True,
                secondObjectSHA256=hashlib.sha256(expected_object).hexdigest(),
                explicitlyWrittenObjectBytesCompared=written,
                initialObjectSource='Preserved PreparedImage.bin bytes, not an earlier runtime object capture',
                initialUnwrittenBytesRuntimeSnapshotAvailable=False,
                partitions=partitions, totalPartitionRecords=RECORDS,
                secondPoolDesiredBytes=0x40000000, secondPoolAllocatedPieceBytes=0x10000000,
                secondPoolUsableBytes=8192 * RECORDS, secondPoolBlockBytes=8192,
                secondInnerAndOuterReturnStoresObserved=True,
                secondPoolConstructorReturned=True,
                callbackAfterSecondConstructor=dict(firstCall=258, callback='0x141998bc4',
                    returnedOwner=hex(OWNER), oldEnd='0x72002280', newEnd='0x72002288'),
                all257EstablishedBackendRecordsCompared=True, firstPoolObjectAndTableUnchanged=True,
                sixLiveVMAllocationsAndAllGuardsChecked=True,
                onlySecondMetadataVMSamplesChanged=True, failedAllocationCall=265,
                failedRequestBytes=0xac01000, liveVMBytes=used, frozenRuntimeLimitBytes=limit,
                requestedTotalVMBytes=used + 0xac01000, actualLastError=8,
                failurePrecedesHostMappingByFrozenRuntimeGuard=True,
                actualHostOutOfMemoryObserved=False, followingCriticalSectionCallSucceeded=True,
                nullReturnPassedThroughOriginalCaller=True, alignedNullDerivedPointer=hex(aligned),
                accessInstruction='0x1412e51ea', checkedAccessAddress='0x18', checkedAccessBytes=4,
                knownFinalRegistersChecked=sorted(expected_regs), allFinalRegistersIndependentlyVerified=False,
                definedDecFlagsChecked=True, xmmMatchesEarlierAnchor=True,
                knownStackWordsChecked=len(saved), completeStackIndependentlyVerified=False,
                newBackendRecordsChecked=9, newNativeBudgetUnits=result['nativeInstructions'] - previous['result']['nativeInstructions'],
                instructionOrAPIMissingAtStop=False, independentInstructionTraceRecorded=False,
                independentWindowsWholeProgramOracle=False,
                nextActualCompatibilityNeed='Qualify a suitable explicit bounded VM allocation profile; preserve real allocation/failure semantics and checked access')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    capture = args.capture.resolve()
    record = read(capture)
    previous_path = BASE / 'gta-metadata-list-startup-v1/receipt.json'
    previous = read(previous_path)
    prepared = BASE / 'gta-metadata-list-code-v1'
    recipe = read(prepared / 'receipt.json')
    manifest = read(prepared / 'prepared/manifest.json')
    baseline = read(BASE / 'gta-cpuid-startup-v1/receipt.json')
    anchor = read(BASE / 'gta-vm-forwarder-startup-v1/receipt.json')
    foundation = read(BASE / 'gta-allocation-helper-startup-v1/receipt.json')
    prefix_proof_path = BASE / 'pool-prefix-comparison-v1.json'
    prefix_proof = read(prefix_proof_path)
    first_proof_path = BASE / 'metadata-list-investigation-v1.json'
    first_proof = read(first_proof_path)
    assert prefix_proof['status'] == 'TWO_STAGE_OBSERVATION_AND_257_RECORD_COMPARISON_QUALIFIED_NOT_GAMEPLAY'
    assert len(prefix_proof['alteredEvidenceRejected']) == 22
    assert prefix_proof['captureReceiptSHA256'] == first_proof['captureReceiptSHA256'] == sha(previous_path)
    assert len(first_proof['alteredEvidenceRejected']) == 8
    assert record['previousStartupReceiptSHA256'] == sha(previous_path)
    assert record['comparisonChecksSHA256'] == sha(prefix_proof_path)
    assert record['manifestSHA256'] == sha(prepared / 'prepared/manifest.json')
    assert record['preparedReceiptSHA256'] == sha(prepared / 'receipt.json')
    assert read(capture.parent / 'reentry.stdout') == record['result']
    for folder, item in ((capture.parent, record), (previous_path.parent, previous), (prepared, recipe)):
        verify_frozen(folder, item)
    # Only the inspector and its actually imported Python helpers are current
    # source bindings. Runtime bindings below point to immutable replay copies.
    import sys
    local_sources = {str(Path(__file__).resolve().relative_to(ROOT)): sha(__file__)}
    for module in tuple(sys.modules.values()):
        path = getattr(module, '__file__', None)
        if not path:
            continue
        path = Path(path).resolve()
        if path.parent != ROOT / 'Scripts' or path == Path(__file__).resolve():
            continue
        name = str(path.relative_to(ROOT))
        assert record['sourceSHA256'][name] == sha(path), name
        local_sources[name] = sha(path)
    for name, digest in manifest['binaryAssets'].items():
        assert sha(prepared / 'prepared' / name) == digest
    with (prepared / 'prepared/PreparedImage.bin').open('rb') as image:
        image.seek(OWNER - IMAGE_BASE)
        initial_object = image.read(16384)
    assert len(initial_object) == 16384
    frozen = capture.parent / 'sources/jsnow/Windows'
    runtime = ((frozen / 'PreparedAddressSpace.h').read_text(), (frozen / 'PreparedPE.c').read_text())
    findings = establish(baseline, anchor, foundation, previous, record, manifest, initial_object, runtime)
    assert findings['prefix'] == record['comparison']
    rejected = []
    labels = ('wrongEstablishedAPI', 'wrongSecondMiddleRecord', 'wrongSecondPartition',
              'shortSecondTable', 'wrongSecondPointerSlot', 'wrongObjectOption',
              'wrongSecondBucketCount', 'wrongSecondBucketHead', 'wrongSecondReturnSize',
              'wrongSecondArrayPointer', 'wrongUnwrittenObjectByte', 'changedFirstObject',
              'changedFirstMetadata', 'removedOldGuard', 'wrongSecondVMSample',
              'wrongReturnedOwner', 'wrongCallback', 'wrongEncodedEnd', 'wrongDecodedEnd',
              'wrongHeapSize', 'allocationFalseSuccess', 'wrongAllocationSize',
              'wrongFailureError', 'wrongCriticalSectionError', 'wrongFaultRegister',
              'wrongFaultStop', 'wrongFlags', 'wrongReturnStack', 'wrongConstructorFlag',
              'changedGlobalBudget')
    for label in labels:
        bad = copy.deepcopy(record)
        result = bad['result']
        trace = result['apiTrace']
        final = result['sliceSamples'][-1]
        if label == 'wrongEstablishedAPI':
            trace[234]['raxAfter'] = '0x0'
        elif label in ('wrongSecondMiddleRecord', 'wrongSecondPartition', 'shortSecondTable'):
            table = result['secondAllocationMetadataAtStop']
            raw = bytearray.fromhex(table['hex'])
            if label == 'shortSecondTable':
                raw.pop()
            else:
                raw[(12345 if label == 'wrongSecondMiddleRecord' else 24576) * 13 + 8] ^= 1
            table['hex'] = raw.hex()
        elif label == 'wrongSecondPointerSlot':
            result['secondAllocationMetadataAtStop']['pointerSlot'] = '0x0'
        elif label in ('wrongObjectOption', 'wrongSecondBucketCount', 'wrongSecondBucketHead',
                       'wrongSecondReturnSize', 'wrongSecondArrayPointer', 'wrongUnwrittenObjectByte'):
            offset = dict(wrongObjectOption=0x1e0, wrongSecondBucketCount=0x318,
                          wrongSecondBucketHead=0x378, wrongSecondReturnSize=0x210,
                          wrongSecondArrayPointer=0x3df8, wrongUnwrittenObjectByte=0x100)[label]
            window = result['secondPoolObjectAtStop']['windows'][offset // 4096]['window']
            raw = bytearray.fromhex(window['hex'])
            raw[offset % 4096] ^= 1
            window['hex'] = raw.hex()
        elif label == 'changedFirstObject':
            window = result['terminalImageObservation']['windows'][8]['window']
            raw = bytearray.fromhex(window['hex']); raw[0x210] ^= 1; window['hex'] = raw.hex()
        elif label == 'changedFirstMetadata':
            table = result['allocationMetadataAtStop']
            raw = bytearray.fromhex(table['hex']); raw[200000] ^= 1; table['hex'] = raw.hex()
        elif label == 'removedOldGuard':
            result['virtualMemoryAtStop']['observedAllocations'][3]['queries'][1]['protection'] = 4
        elif label == 'wrongSecondVMSample':
            result['virtualMemoryAtStop']['observedAllocations'][4]['sampleWindows'][0]['hex'] = '00' * 32
        elif label == 'wrongReturnedOwner':
            trace[257]['raxBefore'] = '0x141f1b4d0'
        elif label == 'wrongCallback':
            trace[261]['arguments'][0] = '0x0'
        elif label == 'wrongEncodedEnd':
            trace[262]['raxAfter'] = '0x0'
        elif label == 'wrongDecodedEnd':
            trace[259]['raxAfter'] = '0x0'
        elif label == 'wrongHeapSize':
            trace[260]['raxAfter'] = '0x0'
        elif label == 'allocationFalseSuccess':
            trace[264]['raxAfter'] = '0x303db20000'
        elif label == 'wrongAllocationSize':
            trace[264]['arguments'][1] = '0x1000'
        elif label == 'wrongFailureError':
            trace[264]['lastErrorAfter'] = 0
        elif label == 'wrongCriticalSectionError':
            trace[265]['lastErrorAfter'] = 0
        elif label == 'wrongFaultRegister':
            final['registers'][1] = '0x20'
        elif label == 'wrongFaultStop':
            result['resumeAddress'] = '0x1412e51ed'
        elif label == 'wrongFlags':
            final['flags'] ^= 0x40
        elif label == 'wrongReturnStack':
            window = final['stackMemory']; raw = bytearray.fromhex(window['hex'])
            raw[0x7000fec8 - int(window['address'], 16)] ^= 1; window['hex'] = raw.hex()
        elif label == 'wrongConstructorFlag':
            result['terminalImageObservation']['windows'][7]['window']['hex'] = '2d000000'
        else:
            bad['instructionCeiling'] += 1
        # Keep the redundant new-record view internally consistent so each
        # negative actually tests the independently modelled evidence fields.
        bad['newBackendRecords'] = trace[257:]
        try:
            establish(baseline, anchor, foundation, previous, bad, manifest, initial_object, runtime)
        except AssertionError:
            rejected.append(label)
        else:
            raise AssertionError('Altered evidence accepted: ' + label)
    output = dict(status='ACTUAL_GTA_SECOND_POOL_COMPLETION_AND_QUOTA_FAILURE_VERIFIED_NOT_GAMEPLAY',
                  captureReceiptSHA256=sha(capture), previousReceiptSHA256=sha(previous_path),
                  preparationReceiptSHA256=sha(prepared / 'receipt.json'),
                  qualified257PrefixComparisonSHA256=sha(prefix_proof_path),
                  firstPoolInvestigationSHA256=sha(first_proof_path), findings=findings,
                  retainedInitialInspectorFailureManifestSHA256=sha(BASE / 'second-pool-completion-checker-before-v2/manifest.json'),
                  alteredEvidenceRejected=rejected, rawEvidenceModified=False, originalGamePatched=False,
                  runtimeChanged=False, compilerChanged=False, nativeExecutionPerformed=False,
                  startupComplete=False, graphicsInitialized=False, gameFrameProduced=False,
                  gameplayQualified=False, phoneUsed=False, fps120Qualified=False,
                  phone10PercentQualified=False, fiveHourHeatQualified=False,
                  sourceSHA256=local_sources,
                  frozenCaptureSourceBindings={name: dict(path=str(capture.parent / 'sources' / name), sha256=digest)
                                              for name, digest in record['sourceSHA256'].items()})
    args.output.resolve().relative_to(ROOT / 'Reports/local')
    with args.output.open('x') as destination:
        destination.write(json.dumps(output, indent=2) + '\n')
    print(json.dumps(dict(status=output['status'], alteredEvidenceRejected=len(rejected),
                          secondMetadataBytes=425971, explicitObjectWriteBytes=findings['explicitlyWrittenObjectBytesCompared'],
                          actualNextStop=findings['accessInstruction'], nextActualNeed=findings['nextActualCompatibilityNeed'])))


if __name__ == '__main__':
    main()
