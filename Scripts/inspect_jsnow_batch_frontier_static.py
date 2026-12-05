#!/usr/bin/env python3
"""Bounded static predictions from the actual GTA 0x140001268 input snapshot.

No instruction is executed. Unknown mutable lock-table/stream state remains
conditional. This report does not qualify or implement an instruction or API.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct

from jsnow_profile_provenance import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
IMAGE_BASE = 0x140000000


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def establish(capture, manifest, windows):
    result = capture['result']
    assert result['resumeAddress'] == result['stopTarget'] == '0x140001268' and result['status'] == 10
    incoming = result['sliceSamples'][-1]
    regs = [int(v, 16) for v in incoming['registers']]
    assert regs[0] == 0xc8 and regs[2] == 0x71002000 and regs[3] == 0x141f1f4d0
    assert regs[4] == 0x7000ff00

    def operation(rva, encoding):
        op = manifest['operations'][str(rva)]
        assert op['bytes'] == op['guardExpectedBytes'] == encoding, hex(rva)
        window = next(w for w in windows if w['rva'] <= rva and
                      rva + len(bytes.fromhex(encoding)) <= w['rva'] + len(bytes.fromhex(w['hex'])))
        raw = bytes.fromhex(window['hex'])
        assert raw[rva - window['rva']:rva - window['rva'] + len(bytes.fromhex(encoding))].hex() == encoding
        return op

    def rip(rva, encoding):
        op = operation(rva, encoding)
        assert op['ripRelative']
        return IMAGE_BASE + rva + op['length'] + op['displacement']

    for rva, encoding in (
        (0x1268, '48891c10'), (0x126c, 'b8c0000000'), (0x1271, '48891c10'),
        (0x1275, 'e842747f01'), (0x17f86bc, '488d059d456800'), (0x17f86c3, 'c3'),
        (0x127a, '488d15cf45f201'), (0x1281, '488d4830'),
        (0x1285, '41b900020000'), (0x128b, '41b840000000'),
        (0x1291, '488b5c2440'), (0x1296, '4883c430'),
        (0x129a, '5d'), (0x129b, 'e930757f01')):
        operation(rva, encoding)
    assert operation(0x1275, 'e842747f01')['callTarget'] == 0x17f86bc
    assert operation(0x129b, 'e930757f01')['successors'] == [0x17f87d0]
    stream_table = rip(0x17f86bc, '488d059d456800')
    buffer = rip(0x127a, '488d15cf45f201')
    stream = stream_table + 0x30
    assert (stream_table, stream, buffer) == (0x141e7cc60, 0x141e7cc90, 0x141f25850)
    mode = operation(0x128b, '41b840000000')['immediate']
    size = operation(0x1285, '41b900020000')['immediate']
    for rva, encoding in (
        (0x17f87f8, '4885c9'), (0x17f8806, '41f7c0bbffffff'),
        (0x17f8813, '4183f844'), (0x17f881d, '41f7c0bfffffff'),
        (0x17f8826, '498d41fe'), (0x17f882a, '483dfdffff7f'),
        (0x17f8836, '4883e6fe'), (0x17f883a, 'e885feffff')):
        operation(rva, encoding)
    assert stream and mode & 0xffffffbb == 0 and mode != 0x44
    assert mode & 0xffffffbf == 0 and 0 <= size - 2 <= 0x7ffffffd
    assert operation(0x17f883a, 'e885feffff')['callTarget'] == 0x17f86c4
    assert rip(0x17f86cd, '488d0d8c456800') == stream_table
    upper = rip(0x17f86d9, '488d0510496800')
    assert upper == 0x141e7cff0 and stream_table <= stream <= upper
    for rva, encoding in (
        (0x17f86e8, '48b8abaaaaaaaaaaaa2a'), (0x17f86f2, '482bd1'),
        (0x17f86f5, '48f7ea'), (0x17f86f8, '48c1fa03'),
        (0x17f86fc, '488bca'), (0x17f86ff, '48c1e93f'),
        (0x17f8703, '4803ca'), (0x17f8706, '83c110'),
        (0x17f8709, 'e81e170100')):
        operation(rva, encoding)
    # Signed high-product, arithmetic >>3 and sign correction implement the
    # original table-stride division. These operands are all nonnegative.
    difference = stream - stream_table
    magic = operation(0x17f86e8, '48b8abaaaaaaaaaaaa2a')['immediate']
    high = (difference * magic) >> 64
    quotient = (high >> 3) + ((high >> 3) >> 63)
    lock = quotient + operation(0x17f8706, '83c110')['immediate']
    assert difference == 48 and quotient == 1 and lock == 17
    assert operation(0x17f8709, 'e81e170100')['callTarget'] == 0x1809e2c
    lock_table = rip(0x1809e39, '488d3dd0356700')
    slot = lock_table + lock * 16
    assert lock_table == 0x141e7d410 and slot == 0x141e7d520
    bts = operation(0x17f870e, '0fba6b180f')
    assert bts['control'] == 'unsupported' and bts['base'] == 3 and bts['displacement'] == 24
    assert bts['immediate'] == 15 and bts['opcode'] == 0x1ba
    btr = operation(0x17f8778, '0fba71180f')
    assert btr['control'] == 'unsupported' and btr['base'] == 1 and btr['displacement'] == 24
    assert btr['immediate'] == 15 and btr['opcode'] == 0x1ba
    for rva, name in ((0x1809e69, 'EnterCriticalSection'),
                      (0x1809f81, 'InitializeCriticalSectionAndSpinCount'),
                      (0x1809f9a, 'LeaveCriticalSection')):
        op = manifest['operations'][str(rva)]
        assert op['bytes'] == op['guardExpectedBytes']
        assert manifest['imports'][str(op['importSlot'])]['name'] == name
    raw_stack = bytes.fromhex(incoming['stackMemory']['hex'])
    stack_base = int(incoming['stackMemory']['address'], 16)
    saved_rbx = struct.unpack_from('<Q', raw_stack, regs[4] + 0x40 - stack_base)[0]
    saved_rbp = struct.unpack_from('<Q', raw_stack, regs[4] + 0x30 - stack_base)[0]
    inherited_return = struct.unpack_from('<Q', raw_stack, regs[4] + 0x38 - stack_base)[0]
    return dict(actualInputOnly=capture['result']['resumeAddress'], preparedContinuationExecuted=False,
        twoCallerTLSStoresPredicted=[dict(address=hex(regs[2] + offset), value=hex(regs[3])) for offset in (0xc8, 0xc0)],
        constantAccessor=dict(address='0x1417f86bc', returns=hex(stream_table), instructions=2, callsAPI=False),
        tailCall=dict(address='0x1417f87d0', rcx=hex(stream), rdx=hex(buffer), r8=mode, r9=size,
                      rsp=hex(regs[4] + 0x38), restoredRBX=hex(saved_rbx), restoredRBP=hex(saved_rbp), inheritedReturn=hex(inherited_return)),
        constantArgumentValidationPassed=True, tableStride=48, tableIndex=quotient, selectedLockNumber=lock,
        unknownMutableLockPointerSlot=hex(slot), mutableLockPointerIndependentlyCaptured=False,
        bufferSizeAfterEvenRounding=size & ~1,
        rankedCandidates=[
            dict(rank=1, kind='existing API/conditional allocation path', address='0x141809e43',
                 condition='Unsampled lock17 pointer is zero or nonzero',
                 existingAPIs=['EnterCriticalSection', 'InitializeCriticalSectionAndSpinCount', 'LeaveCriticalSection', 'HeapAlloc'],
                 knownOriginalAllocationRequestBytesIfMissing=40, newRuntimeImplementationJustified=False,
                 detail='A nonzero slot enters its existing critical section directly; zero selects original lazy allocation/init. Downstream heap size and target pointers require actual evidence.'),
            dict(rank=2, kind='explicit supported-window ISA stop', address='0x1417f870e', bytes='0fba6b180f',
                 meaning='BTS dword [RBX+0x18],15', effectiveAddress=hex(stream + 24),
                 condition='Original selected lock helper returns normally',
                 capturedAndGuarded=True, currentlyUnsupported=True, actualReachNotEstablished=True,
                 detail='No LOCK prefix. The current read-only memory-BT qualification does not admit this write.'),
            dict(rank=3, kind='later conditional explicit ISA stop', address='0x1417f8778', bytes='0fba71180f',
                 meaning='BTR dword [RCX+0x18],15', effectiveAddress=hex(stream + 24),
                 condition='Later stream setup reaches its matching original unlock helper',
                 currentlyUnsupported=True, actualReachNotEstablished=True),
        ],
        nearestStraightLineCoverageGapBeforeLockPointerRead=False,
        postBTSBytesAlreadyCaptured='4883c4205bc3', postBTSMeaning='ADD RSP,0x20; POP RBX; RET',
        unknownStreamFlagsBufferAndHeapStateRetained=True, actualGameFrameProduced=False,
        noAPIOrInstructionImplementationAdded=True, noExecutionBudgetChange=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    capture_path = BASE / 'gta-pool-flag-startup-v1/receipt.json'
    capture = read(capture_path)
    prepared = BASE / 'gta-captured-batch-code-v1'
    recipe = read(prepared / 'receipt.json')
    manifest = read(prepared / 'prepared/manifest.json')
    windows = read(prepared / 'execution-windows.json')
    assert recipe['status'] == 'ACTUAL_GTA_CAPTURED_BATCH_PREPARED_NOT_EXECUTED'
    assert recipe['captureReceiptSHA256'] == sha(capture_path)
    assert recipe['manifestSHA256'] == sha(prepared / 'prepared/manifest.json')
    verify(capture_path.parent, capture)
    verify(prepared, recipe)
    findings = establish(capture, manifest, windows)
    rejected = []
    for label in ('wrongIncomingTLS', 'wrongIncomingOwner', 'wrongConstantAccessor', 'wrongTailMode',
                  'wrongTailBufferSize', 'wrongTailTarget', 'wrongMagicDivision', 'wrongBTSBytes',
                  'wrongBTROperation', 'pretendBTSAlreadySupported'):
        bad_capture, bad_manifest = copy.deepcopy(capture), copy.deepcopy(manifest)
        if label == 'wrongIncomingTLS':
            bad_capture['result']['sliceSamples'][-1]['registers'][2] = '0x0'
        elif label == 'wrongIncomingOwner':
            bad_capture['result']['sliceSamples'][-1]['registers'][3] = '0x0'
        elif label == 'wrongConstantAccessor':
            bad_manifest['operations'][str(0x17f86bc)]['displacement'] += 1
        elif label == 'wrongTailMode':
            bad_manifest['operations'][str(0x128b)]['immediate'] = 0x44
        elif label == 'wrongTailBufferSize':
            bad_manifest['operations'][str(0x1285)]['immediate'] = 1
        elif label == 'wrongTailTarget':
            bad_manifest['operations'][str(0x129b)]['successors'] = [0x17f87d1]
        elif label == 'wrongMagicDivision':
            bad_manifest['operations'][str(0x17f86e8)]['immediate'] = 0
        elif label == 'wrongBTSBytes':
            bad_manifest['operations'][str(0x17f870e)]['bytes'] = '0fba6b180e'
        elif label == 'wrongBTROperation':
            bad_manifest['operations'][str(0x17f8778)]['immediate'] = 14
        else:
            bad_manifest['operations'][str(0x17f870e)]['control'] = 'supported'
        try:
            establish(bad_capture, bad_manifest, windows)
        except AssertionError:
            rejected.append(label)
        else:
            raise AssertionError('Invalid static evidence accepted: ' + label)
    record = dict(status='BOUNDED_ORIGINAL_GTA_CALLER_AND_STREAM_FRONTIER_STATIC_PREDICTIONS_NOT_EXECUTION',
        captureReceiptSHA256=sha(capture_path), preparationReceiptSHA256=sha(prepared / 'receipt.json'),
        manifestSHA256=sha(prepared / 'prepared/manifest.json'), findings=findings,
        alteredStaticEvidenceRejected=rejected,
        sourceSHA256={'Scripts/inspect_jsnow_batch_frontier_static.py': sha(__file__),
                      'Scripts/jsnow_profile_provenance.py': sha(ROOT / 'Scripts/jsnow_profile_provenance.py')},
        activeReplayReceiptNotReadOrBound=True, nativeExecutionPerformed=False, runtimeChanged=False,
        compilerChanged=False, originalGamePatched=False, gameFrameProduced=False,
        phoneUsed=False, gameplayQualified=False, fps120Qualified=False,
        phone10PercentQualified=False, fiveHourHeatQualified=False)
    args.output.resolve().relative_to(ROOT / 'Reports/local')
    with args.output.open('x') as destination:
        destination.write(json.dumps(record, indent=2) + '\n')
    print(json.dumps(dict(status=record['status'], rejected=len(rejected), nearestISA='0x1417f870e', actualReachEstablished=False)))


if __name__ == '__main__':
    main()
