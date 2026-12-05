#!/usr/bin/env python3
"""Predict the bounded original stream path after the observed BTS stop.

This reads the prior completed capture and the qualified preparation. It never
opens the active BTS replay or executes guest/native code. Predictions here
must be checked against a later capture before being described as executed.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
import sys

from compare_jsnow_memory_bts_progress import load_preparation
from jsnow_bts_provenance import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
IMAGE_BASE = 0x140000000
STREAM = 0x141e7cc90

# Literal original encodings, grouped by selected call/return path. This list
# is independent of the compiler's generated C and operation enumeration.
GROUPS = {
    'btsAndReturn': '''17f870e 0fba6b180f
17f8713 4883c420
17f8717 5b
17f8718 c3''',
    'firstCaller': '''17f883f 90
17f8840 488bcb
17f8843 e84cbf0000''',
    'flushHelper': '''1804794 48895c2408
1804799 4889742410
180479e 57
180479f 4883ec20
18047a3 8b4118
18047a6 33f6
18047a8 488bd9
18047ab 2403
18047ad 3c02
18047af 753f
18047b1 f7411808010000
18047b8 7436
18047f0 488b4b10
18047f4 83630800
18047f8 8bc6
18047fa 488b742438
18047ff 48890b
1804802 488b5c2430
1804807 4883c420
180480b 5f
180480c c3''',
    'secondCaller': '''17f8848 488bcb
17f884b e8d8190100''',
    'freeHelper': '''180a228 4053
180a22a 4883ec20
180a22e f6411883
180a232 488bd9
180a235 7422
180a237 f6411808
180a23b 741c
180a259 4883c420
180a25d 5b
180a25e c3''',
    'bufferSetup': '''17f8850 816318f3c2ffff
17f8857 8b4318
17f885a 41f6c704
17f885e 7416
17f8876 4d85f6
17f8879 7524
17f889f 0d00050000
17f88a4 894318
17f88a7 897324
17f88aa 4c897310
17f88ae 4c8933
17f88b1 897b08
17f88b4 488bcb
17f88b7 e8a4feffff''',
    'unlockRangeChecks': '''17f8760 488d15f9446800
17f8767 483bca
17f876a 7237
17f876c 488d057d486800
17f8773 483bc8
17f8776 772b''',
}


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def subtraction_flags(old_flags, left, right):
    """Defined arithmetic flags for the final 64-bit CMP only."""
    mask = (1 << 64) - 1
    result = (left - right) & mask
    parity = (result & 255).bit_count() % 2 == 0
    arithmetic = (int(left < right) | (int(parity) << 2) |
                  (((left ^ right ^ result) >> 4 & 1) << 4) |
                  (int(result == 0) << 6) | ((result >> 63) << 7) |
                  ((((left ^ right) & (left ^ result)) >> 63 & 1) << 11))
    return (old_flags & ~0x8d5) | arithmetic


def establish(before, manifest, windows, stream_image):
    result = before['result']
    assert result['status'] == 9 and result['resumeAddress'] == result['stopAddress'] == '0x1417f870e'
    assert result['nativeInstructions'] == 14501973974 and result['apiCalls'] == 278
    assert len(result['apiTrace']) == 275 and result['apiTrace'][274]['function'] == 'EnterCriticalSection'
    incoming = result['sliceSamples'][-1]
    registers = [int(value, 16) for value in incoming['registers']]
    assert registers == [0x10, 0x142f767f0, 1, STREAM, 0x7000fed0, 0, 512, 0,
                         64, 512, 0x67fe6, 0x141f23538, 0, 0, 0x141f25850, 64]
    assert incoming['flags'] == 0x206
    view = result['terminalImageObservation']['windows'][3]
    assert view['requestAdmitted'] and view['window']['readable']
    assert view['window']['address'] == hex(STREAM) and view['window']['bytes'] == 256
    stream = bytes.fromhex(view['window']['hex'])
    assert len(stream) == 256 and stream == stream_image

    instructions, counts = [], {}
    for group, rows in GROUPS.items():
        entries = [line.split() for line in rows.splitlines()]
        counts[group] = len(entries)
        for address, encoding in entries:
            rva = int(address, 16)
            op = manifest['operations'][str(rva)]
            assert op.get('control') != 'unsupported'
            assert op['bytes'] == op['guardExpectedBytes'] == encoding
            raw = bytes.fromhex(encoding)
            assert op['length'] == len(raw)
            window = next(w for w in windows if w['rva'] <= rva and
                          rva + len(raw) <= w['rva'] + len(bytes.fromhex(w['hex'])))
            actual = bytes.fromhex(window['hex'])
            assert actual[rva - window['rva']:rva - window['rva'] + len(raw)] == raw
            instructions.append(dict(address=hex(IMAGE_BASE + rva), bytes=encoding, group=group))
    assert counts == dict(btsAndReturn=4, firstCaller=3, flushHelper=21,
                         secondCaller=2, freeHelper=10, bufferSetup=14, unlockRangeChecks=6)
    assert len(instructions) == 60
    for source, target in ((0x17f8843, 0x1804794), (0x17f884b, 0x180a228), (0x17f88b7, 0x17f8760)):
        assert manifest['operations'][str(source)]['callTarget'] == target

    bts = manifest['operations'][str(0x17f870e)]
    assert bts['opcode'] == 0x1ba and bts['alu'] == 5 and bts['immediate'] == 15
    assert bts['base'] == 3 and bts['displacement'] == 24
    assert not any(bts[key] for key in ('locked', 'repeat', 'segment', 'operand16', 'rexW'))
    old_flags = struct.unpack_from('<I', stream, 24)[0]
    assert old_flags == 2
    bts_flags = old_flags | (1 << bts['immediate'])
    assert bts_flags == 0x8002 and (old_flags >> 15 & 1) == 0
    # Constants select both original helper skips. The first helper still
    # writes stream[0] = stream[16], and clears its dword byte count at +8.
    assert bts_flags & 3 == 2 and bts_flags & 0x108 == 0
    assert bts_flags & 0x83 != 0 and bts_flags & 8 == 0
    assert registers[15] & 4 == 0 and registers[14] != 0
    mask = int.from_bytes(bytes.fromhex('f3c2ffff'), 'little')
    expected_flags = (bts_flags & mask) | 0x500
    assert mask == 0xffffc2f3 and expected_flags == 0x8502
    expected_stream = bytearray(stream)
    struct.pack_into('<Q', expected_stream, 0, registers[14])
    struct.pack_into('<I', expected_stream, 8, 0)
    struct.pack_into('<Q', expected_stream, 16, registers[14])
    struct.pack_into('<I', expected_stream, 24, expected_flags)
    struct.pack_into('<I', expected_stream, 36, registers[6])

    lower, upper = 0x141e7cc60, 0x141e7cff0
    for rva, target in ((0x17f8760, lower), (0x17f876c, upper)):
        op = manifest['operations'][str(rva)]
        assert op['ripRelative'] and IMAGE_BASE + rva + op['length'] + op['displacement'] == target
    assert lower <= STREAM <= upper
    btr = manifest['operations'][str(0x17f8778)]
    assert btr['control'] == 'unsupported' and btr['bytes'] == btr['guardExpectedBytes'] == '0fba71180f'
    assert btr['opcode'] == 0x1ba and btr['alu'] == 6 and btr['immediate'] == 15
    assert btr['base'] == 1 and btr['index'] == -1 and btr['displacement'] == 24
    assert not any(btr[key] for key in ('locked', 'repeat', 'segment', 'operand16', 'rexW'))
    final = registers[:]
    for index, value in {0: upper, 1: STREAM, 2: lower, 4: 0x7000fef8}.items():
        final[index] = value
    terminal_flags = subtraction_flags(incoming['flags'], STREAM, upper)
    assert terminal_flags == 0x287
    return dict(actualInputAddress=result['resumeAddress'], nextReplayRead=False,
        predictionsAreExecutedEvidence=False, exactOriginalInstructionCount=60,
        groupInstructionCounts=counts, originalInstructions=instructions,
        newAPIDispatchesBeforePredictedBoundary=0, preservedPriorAPIRecordsRequired=275,
        selectedFlushCallSkipped=True, selectedFreeCallSkipped=True,
        expectedNativeInstructions=14501974034, expectedAPIDispatches=278,
        expectedBackendRecords=275, expectedRegisters=list(map(hex, final)),
        expectedFlags=hex(terminal_flags), flagsDerivedFromLastOriginal64BitCMP=True,
        expectedXMM=incoming['xmm'],
        predictedBoundary=dict(address='0x1417f8778', status=9, bytes='0fba71180f',
            operation='BTR dword [RCX+24],15', effectiveAddress=hex(STREAM + 24),
            currentlyUnsupported=True, notYetObserved=True),
        streamAddress=hex(STREAM), oldStreamHex=stream.hex(), expectedStreamHex=expected_stream.hex(),
        expectedStreamFlags=expected_flags, expectedStreamByteCount=0,
        expectedBufferPointer=hex(registers[14]), expectedBufferSize=registers[6],
        explicitFinalStreamStoreBytes=28, otherStreamBytesExpectedPreserved=228,
        originalStreamSourceFullyCapturedBeforeBTS=True,
        postBTSIntermediateWord=0x8002, postBTSIntermediateWordIndependentlyObserved=False,
        postBTSIntermediateCF=0, postBTSZFUnchanged=True,
        undefinedBTSFlagsPreservedByQualifiedPolicyNotIntelRequirement=True,
        expectedFinalStackWrites={hex(k): hex(v) for k, v in {
            0x7000ff00: STREAM, 0x7000ff08: registers[6],
            0x7000fef0: STREAM, 0x7000fef8: 0x1417f88bc}.items()},
        terminalStreamCaptureRequiredForObservedWholeStreamComparison=True,
        terminalWindow3FollowsFinalRBXNotFixedStreamAddress=True,
        missingStreamCaptureMustNotBeReportedAsObservedWord=True,
        priorPoolsAndMetadataAndSevenVMStatesMustRemainChecked=True,
        terminalTLSAndGlobalStoresNotCapturedByPriorObserver=True,
        postBTRContinuationNotModeled=True, independentWholeWindowsOracle=False,
        runtimeOrInstructionImplementationAdded=False, executionBoundsChanged=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    evidence = load_preparation()
    before, manifest, windows = evidence['before'], evidence['manifest'], evidence['model']['windows']
    folder = BASE / 'gta-memory-bts-code-v2'
    with (folder / 'prepared/PreparedImage.bin').open('rb') as image:
        image.seek(STREAM - IMAGE_BASE)
        original = image.read(256)
    findings = establish(before, manifest, windows, original)
    rejected = []
    labels = ('wrongInputWord', 'changedStreamNeighbor', 'wrongRBX', 'wrongBuffer', 'wrongMode',
              'wrongSize', 'wrongInputFlags', 'wrongBTSBit', 'wrongBTSBytes', 'wrongFlushCall',
              'wrongMaskBytes', 'wrongRangeDisplacement', 'wrongBTRBit', 'pretendBTRSupported')
    for label in labels:
        bad, altered, observed = copy.deepcopy(before), copy.deepcopy(manifest), copy.deepcopy(windows)
        if label in ('wrongInputWord', 'changedStreamNeighbor'):
            window = bad['result']['terminalImageObservation']['windows'][3]['window']
            raw = bytearray.fromhex(window['hex']); raw[24 if label == 'wrongInputWord' else 100] ^= 1
            window['hex'] = raw.hex()
        elif label in ('wrongRBX', 'wrongBuffer', 'wrongMode', 'wrongSize'):
            index = dict(wrongRBX=3, wrongBuffer=14, wrongMode=15, wrongSize=6)[label]
            bad['result']['sliceSamples'][-1]['registers'][index] = '0x0'
        elif label == 'wrongInputFlags': bad['result']['sliceSamples'][-1]['flags'] ^= 0x40
        elif label == 'wrongBTSBit': altered['operations'][str(0x17f870e)]['immediate'] = 14
        elif label == 'wrongBTSBytes': altered['operations'][str(0x17f870e)]['bytes'] = '0fba6b180e'
        elif label == 'wrongFlushCall': altered['operations'][str(0x17f8843)]['callTarget'] += 1
        elif label == 'wrongMaskBytes': altered['operations'][str(0x17f8850)]['bytes'] = '816318f3c2fffe'
        elif label == 'wrongRangeDisplacement': altered['operations'][str(0x17f876c)]['displacement'] += 1
        elif label == 'wrongBTRBit': altered['operations'][str(0x17f8778)]['immediate'] = 14
        else: altered['operations'][str(0x17f8778)]['control'] = 'regular'
        try: establish(bad, altered, observed, original)
        except AssertionError: rejected.append(label)
        else: raise AssertionError('Altered static evidence accepted: ' + label)
    proof_path = BASE / 'memory-bts-prefix-comparison-v1.json'
    proof = read(proof_path)
    assert len(proof['alteredEvidenceRejected']) == 53
    verify(BASE, proof)
    sources = {str(Path(__file__).resolve().relative_to(ROOT)): sha(__file__)}
    for module in tuple(sys.modules.values()):
        path = getattr(module, '__file__', None)
        if path and Path(path).resolve().parent == ROOT / 'Scripts':
            resolved = Path(path).resolve(); sources[str(resolved.relative_to(ROOT))] = sha(resolved)
    output = dict(status='BOUNDED_POST_BTS_ORIGINAL_STREAM_PATH_PREDICTED_NOT_EXECUTED',
        priorCaptureReceiptSHA256=evidence['beforeSHA256'],
        preparationReceiptSHA256=evidence['recipeSHA256'], manifestSHA256=evidence['manifestSHA256'],
        memoryBTSQualificationSHA256=evidence['qualificationSHA256'],
        memoryBTSBeforeManifestSHA256=evidence['freezeSHA256'],
        qualifiedPrefixComparisonSHA256=sha(proof_path), qualifiedPreparationProof=evidence['proof'],
        findings=findings, alteredEvidenceRejected=rejected, sourceSHA256=sources,
        originalCompilerSourceBinding=evidence['recipe']['sourceSHA256']['jsnow/Compiler/PrepareInstructions.py'],
        activeReplayReceiptRead=False, nativeExecutionPerformed=False, rawEvidenceModified=False,
        runtimeChanged=False, compilerChanged=False, originalGamePatched=False,
        startupComplete=False, graphicsInitialized=False, gameFrameProduced=False,
        gameplayQualified=False, phoneUsed=False, fps120Qualified=False,
        phone10PercentQualified=False, fiveHourHeatQualified=False)
    args.output.resolve().relative_to(ROOT / 'Reports/local')
    with args.output.open('x') as destination: destination.write(json.dumps(output, indent=2) + '\n')
    print(json.dumps(dict(status=output['status'], instructions=60, APIs=0,
                         predictedBoundary=findings['predictedBoundary'], rejected=len(rejected))))


if __name__ == '__main__': main()
