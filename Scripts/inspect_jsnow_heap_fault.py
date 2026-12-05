#!/usr/bin/env python3
"""Bind the original GTA read fault to actual allocation and text bytes.

This is post-stop analysis, not an access service or a guest-state checkpoint.
It establishes the requested-size/capacity boundary without changing either.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from compare_jsnow_global_cookie_startup import compare_prefix

ROOT = Path(__file__).resolve().parents[1]
MASK = (1 << 64) - 1


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def analyze(prior, capture, heap, manifest):
    assert capture['status'] == 'ACTUAL_ORIGINAL_GTA_CHECKED_READ_FAULT_HEAP_OBSERVED_WITHOUT_RUNTIME_CHANGES_NOT_GAMEPLAY'
    assert capture['sameOriginalExecutionBoundary'] and capture['fullGuestCpuMemcmpUnchanged']
    assert capture['runtimeCSourcesUnchanged'] and not capture['guestPermissionsChanged']
    assert capture['originalEntryRestarted'] and not capture['originalGuestInstructionsSkipped']
    assert not capture['guestCheckpointRestored'] and not capture['originalGamePatched']
    for name in ['instructionCeiling', 'nativeWallSeconds', 'processDeadlineSeconds',
                 'ownerPrimaryModulePath', 'ownerRawCommandLine', 'ownerEnvironment',
                 'ownerEnvironmentUTF16Hex', 'ownerAnsiCodePage', 'gameSHA256']:
        assert capture[name] == prior[name], name
    a, b = prior['result'], capture['result']
    for name in ['status', 'nativeInstructions', 'interpreterInstructions', 'apiCalls',
                 'stopAddress', 'stopTarget', 'resumeAddress', 'missingFunction', 'apiTraceTruncated']:
        assert a[name] == b[name], name
    prefix = compare_prefix(prior, capture, manifest)
    assert b['status'] == 3 and b['resumeAddress'] == '0x1418081f1'
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    state = b['sliceSamples'][-1]
    assert state['ip'] == b['resumeAddress'] and state['instructions'] == b['nativeInstructions']
    regs = list(map(lambda value: int(value, 16), state['registers']))
    pointer, base = regs[0], regs[3]
    assert pointer == 0x72001ff0 and base == 0x72001fe0
    op = manifest['operations'][str(0x18081f1)]
    assert op['bytes'] == op['guardExpectedBytes'] == '488b10' and op['width'] == 8
    assert op['base'] == 0 and op['index'] == -1 and not op['displacement']
    assert heap == capture['heapObservation'] and heap['schema'] == 'jsnow.gta-heap-observation/1'
    assert heap['ownerAndHeapUnchanged'] and not heap['guestPermissionsChanged']
    assert heap['nativePaddingIsNotGuestAccess'] and len(heap['ranges']) == 6
    rows = [row for row in heap['allocations'] if int(row['address'], 16) == base]
    assert len(rows) == 1
    block = rows[0]
    assert block['active'] == 1 and block['kind'] == 2
    assert block['requested'] == 21 and block['capacity'] == 32
    assert base + block['capacity'] <= 0x72000000 + heap['heapEnd']
    ranges = {int(row['address'], 16): row for row in heap['ranges']}
    full, tail = ranges[base], ranges[pointer]
    assert full['guestRead1Allowed'] and full['guestRead8Allowed'] and not full['guestRead32Allowed']
    assert tail['guestRead1Allowed'] and not tail['guestRead8Allowed'] and not tail['guestRead32Allowed']
    raw = bytes.fromhex(full['hex'])
    assert len(raw) == full['rawBytes'] == 128
    assert bytes.fromhex(tail['hex'])[:112] == raw[16:]
    expected = ('\0'.join(capture['ownerEnvironment']) + '\0\0').encode('cp1252')
    assert expected == b'JSNOW_RUNTIME=JSNOW\0\0' and raw[:block['requested']] == expected
    nul = raw[:block['requested']].index(0)
    assert nul == 19 and pointer <= base + nul < base + block['requested']
    trace = b['apiTrace']
    assert len(trace) == 199 and all(call['handled'] == 1 for call in trace)
    allocate, query, convert, free = trace[97], trace[96], trace[98], trace[99]
    assert allocate['call'] == 98 and allocate['function'] == 'HeapAlloc'
    assert allocate['arguments'][:3] == ['0x600000000010', '0x0', '0x15'] and int(allocate['raxAfter'], 16) == base
    assert query['function'] == convert['function'] == 'WideCharToMultiByte'
    assert query['arguments'] == convert['arguments'] == ['0x0', '0x0', '0x72001fb0', '0x15']
    assert query['raxAfter'] == convert['raxAfter'] == '0x15'
    assert convert['stackArgumentSlots'][0]['value'] == hex(base)
    assert convert['stackArgumentSlots'][1]['value'] == '0x15'
    assert free['function'] == 'FreeEnvironmentStringsW' and free['raxAfter'] == '0x1'
    # The final R9/RDX values come from the previous readable word. This checks
    # actual input bytes against literal word-scan arithmetic, not just an IP.
    word8 = int.from_bytes(raw[8:16], 'little')
    expected_r9 = (0x7efefefefefefeff + word8) & MASK
    expected_rdx = (((~word8) & MASK) ^ expected_r9) & 0x8101010101010100
    assert regs[8] == 0x7efefefefefefeff and regs[11] == 0x8101010101010100
    assert regs[9] == expected_r9 and regs[2] == expected_rdx == 0 and regs[1] == (-base & MASK)
    assert pointer + 8 > base + block['requested'] and pointer + 8 <= base + block['capacity']
    return dict(status='ACTUAL_GTA_ENVIRONMENT_STRING_WORD_READ_REACHES_PRIVATE_ALLOCATION_PADDING_NOT_GAMEPLAY',
        prefixComparison=prefix, unchangedOriginalBoundary=True,
        allocationCall=98, allocationAddress=hex(base), requestedBytes=block['requested'], capacityBytes=block['capacity'],
        actualEnvironmentText=capture['ownerEnvironment'], firstNulOffset=nul,
        faultInstruction=b['resumeAddress'], faultReadAddress=hex(pointer), faultReadBytes=8,
        bytesBeyondRequested=pointer + 8 - base - block['requested'],
        nulIsInsideRequestedObject=True, fullWordIsInsideNativeAllocation=True,
        previousWordAndFinalRegistersMatchLiteralScanArithmetic=True,
        actualPayloadMatchesDeclaredOwnerAndConversion=True,
        staleOrFreedFaultObject=False, permissionsOrObjectBoundsChanged=False,
        conclusion='The live environment string is valid and terminated. The original aligned word load includes three bytes of private allocation padding; the current requested-size checker refuses the entire load.',
        nextRequirement='Establish and independently qualify an explicit bounded guest heap mapping policy before changing access. Do not synthesize a successful read or widen the whole arena.',
        windowsAllocatorOrFullStartupEquivalenceEstablished=False,
        startupComplete=False, graphicsInitialized=False, gameplayQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['prior', 'capture', 'transition', 'observer-checks', 'prepared', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    prior, capture, transition, checks = map(read, [args.prior, args.capture, args.transition, args.observer_checks])
    assert capture['previousStartupReceiptSHA256'] == transition['captureReceiptSHA256'] == checks['priorCaptureSHA256'] == sha(args.prior)
    assert capture['previousVerifiedAnalysisSHA256'] == sha(args.transition)
    assert capture['observerQualificationSHA256'] == sha(args.observer_checks)
    assert capture['preparedReceiptSHA256'] == sha(args.prepared / 'receipt.json')
    assert capture['manifestSHA256'] == sha(args.prepared / 'prepared/manifest.json')
    for path, record in [(args.prior, prior), (args.capture, capture), (args.observer_checks, checks)]:
        for name, digest in record['artifactSHA256'].items():
            assert sha(path.parent / name) == digest, name
        for name, digest in record['sourceSHA256'].items():
            assert sha(ROOT / name) == digest, name
    assert read(args.capture.parent / 'reentry.stdout') == capture['result']
    assert sha(capture['localInputBinding']['files'][0]['localPreparationFile']) == capture['gameSHA256']
    manifest = read(args.prepared / 'prepared/manifest.json')
    heap = read(args.capture.parent / 'heap-observation.json')
    report = analyze(prior, capture, heap, manifest)
    rejected = []
    for name in ['changedBytes', 'changedAllocationSize', 'freedBlock', 'changedFinalRegister', 'wrongConversionDestination', 'changedCeiling']:
        altered, view = copy.deepcopy(capture), copy.deepcopy(heap)
        if name == 'changedBytes':
            row = next(row for row in view['ranges'] if row['address'] == '0x72001fe0')
            row['hex'] = '00' + row['hex'][2:]
        elif name == 'changedAllocationSize':
            next(row for row in view['allocations'] if row['address'] == '0x72001fe0')['requested'] = 24
        elif name == 'freedBlock':
            next(row for row in view['allocations'] if row['address'] == '0x72001fe0')['active'] = 0
        elif name == 'changedFinalRegister':
            altered['result']['sliceSamples'][-1]['registers'][9] = '0xbad'
        elif name == 'wrongConversionDestination':
            altered['result']['apiTrace'][98]['stackArgumentSlots'][0]['value'] = '0x0'
        else:
            altered['instructionCeiling'] += 1
        altered['heapObservation'] = copy.deepcopy(view)
        try:
            analyze(prior, altered, view, manifest)
        except AssertionError:
            rejected.append(name)
        else:
            raise AssertionError('Altered evidence admitted: ' + name)
    report.update(captureReceiptSHA256=sha(args.capture), priorReceiptSHA256=sha(args.prior),
        heapObservationSHA256=sha(args.capture.parent / 'heap-observation.json'),
        observerQualificationSHA256=sha(args.observer_checks), transitionSHA256=sha(args.transition),
        manifestSHA256=sha(args.prepared / 'prepared/manifest.json'),
        changedEvidenceRejected=rejected, rawEvidenceModified=False,
        sourceSHA256={str(p.relative_to(ROOT)): sha(p) for p in [Path(__file__).resolve(), ROOT / 'Scripts/compare_jsnow_global_cookie_startup.py']})
    with args.output.open('x') as output:
        output.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ['status', 'requestedBytes', 'capacityBytes', 'firstNulOffset', 'bytesBeyondRequested']}))


if __name__ == '__main__':
    main()
