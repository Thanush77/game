#!/usr/bin/env python3
"""Inspect the actual 74-op caller/stream-lock path and its reached BTS stop.

This reads sealed evidence only. The BTS result below is an expectation for the
unexecuted next instruction, not a native or Intel qualification result.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
import sys

from compare_jsnow_pool_flag_progress import compare_prefix as flag_prefix
from inspect_jsnow_batch_frontier_static import establish as static_path
from inspect_jsnow_allocation_helper import legacy_object
from inspect_jsnow_zero_initializer import word
from jsnow_bts_provenance import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
IMAGE_BASE = 0x140000000


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def establish(context, after, manifest):
    baseline, anchor, foundation, oldpool, default, before, windows, stream_image, lock_metadata = context
    assert after['capturedBatchPriorSemanticsVerified']
    assert after['capturedBatchWindowCount'] == 64 and after['capturedBatchBytes'] == 122221
    assert len(after['onlyMissingPlaceholderReplaced']) == 24
    view = copy.deepcopy(after)
    view['onlyMissingPlaceholderReplaced'] = [str(0x12e6dbc)]
    prefix = flag_prefix(baseline, anchor, foundation, oldpool, default, before, view, manifest)
    assert prefix == after['comparison']['flagPrefix']
    static = static_path(before, manifest, windows)
    a, b = before['result'], after['result']
    assert b['status'] == 9 and b['resumeAddress'] == b['stopAddress'] == '0x1417f870e'
    assert b['stopTarget'] == '0x0' and not b['exited']
    assert b['nativeInstructions'] == 14501973974 and b['nativeInstructions'] - a['nativeInstructions'] == 74
    assert b['apiCalls'] == a['apiCalls'] + 1 == 278 and len(b['apiTrace']) == 275
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    assert after['originalEntryRestarted'] and not after['guestCheckpointRestored']
    assert not after['originalGuestInstructionsSkipped'] and not after['originalGamePatched']
    assert (after['instructionCeiling'], after['nativeWallSeconds'], after['processDeadlineSeconds'],
            after['targetFollowupInstructions']) == (18000000000, 1485, 1500, 1000000)

    # Fixed path is implied by the constant branch conditions, the original
    # code graph, the exact instruction delta, and the one actual API record.
    caller = [0x1268, 0x126c, 0x1271, 0x1275, 0x17f86bc, 0x17f86c3,
              0x127a, 0x1281, 0x1285, 0x128b, 0x1291, 0x1296, 0x129a, 0x129b]
    tail = sorted(int(k) for k in manifest['operations'] if 0x17f87d0 <= int(k) <= 0x17f883a)
    selected_lock = sorted(int(k) for k in manifest['operations'] if 0x17f86c4 <= int(k) <= 0x17f8709)
    direct_lock = [0x1809e2c, 0x1809e31, 0x1809e32, 0x1809e36, 0x1809e39,
                   0x1809e40, 0x1809e43, 0x1809e48, 0x1809e5b,
                   0x1809e5f, 0x1809e64, 0x1809e68, 0x1809e69]
    assert tuple(map(len, (caller, tail, selected_lock, direct_lock))) == (14, 28, 19, 13)
    path = caller + tail + selected_lock + direct_lock
    assert len(path) == 74
    instructions = []
    for rva in path:
        op = manifest['operations'][str(rva)]
        assert op.get('control') != 'unsupported'
        assert op['bytes'] == op['guardExpectedBytes']
        window = next(w for w in windows if w['rva'] <= rva and
                      rva + op['length'] <= w['rva'] + len(bytes.fromhex(w['hex'])))
        code = bytes.fromhex(window['hex'])
        assert code[rva - window['rva']:rva - window['rva'] + op['length']].hex() == op['bytes']
        instructions.append(dict(address=hex(IMAGE_BASE + rva), bytes=op['bytes']))

    # Preserved image metadata independently maps static lock17 to selected
    # critical-section ordinal12. Actual calls63..76 initialized all14 entries.
    rows = [struct.unpack_from('<QQ', lock_metadata, index * 16) for index in range(36)]
    selected = [index for index, row in enumerate(rows) if row[1] == 1]
    assert selected == [0, 1, 3, 4, 6, 7, 8, 10, 12, 13, 14, 16, 17, 18]
    assert selected.index(17) == 12
    init = manifest['operations'][str(0x1809fd8)]
    assert init['bytes'] == init['guardExpectedBytes'] == '488d1531c67601'
    critical_base = IMAGE_BASE + 0x1809fd8 + init['length'] + init['displacement']
    assert critical_base == 0x142f76610
    cs = struct.pack('<QiiQQQ', 0xffffffffffffffff, -1, 0, 0, 0, 0).hex()
    for index, slot in enumerate(selected):
        call = b['apiTrace'][62 + index]
        address = critical_base + index * 40
        assert call['call'] == 63 + index and call['function'] == 'InitializeCriticalSectionAndSpinCount'
        assert call['ip'] == '0x141809ff1' and call['arguments'] == [hex(address), '0xfa0', '0x0', '0x0']
        assert call['handled'] == 1 and call['raxAfter'] == '0x1'
        assert call['outputAfter'] == dict(address=hex(address), bytes=40, readable=True, hex=cs)
    critical = critical_base + 12 * 40
    assert critical == 0x142f767f0
    call = b['apiTrace'][274]
    assert call['call'] == 275 and call['function'] == 'EnterCriticalSection' and call['ip'] == '0x141809e69'
    assert call['library'] == 'kernel32.dll' and call['nameSource'] == 'import' and call['handled'] == 1
    assert call['arguments'] == [hex(critical), '0x1', '0x40', '0x200']
    assert call['raxBefore'] == call['raxAfter'] == '0x10'  # Existing void-API preservation policy.
    assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
    assert call['lastErrorBefore'] == call['lastErrorAfter'] == 0
    assert call['outputBefore'] == call['outputAfter'] == dict(address='0x0', bytes=0, readable=False, hex='')
    assert call['stackPointer'] == '0x7000fec8'
    assert call['stackArgumentSlots'] == [
        dict(position=5, address='0x7000fef0', readable=True, overflow=False, value='0x141e7cc90'),
        dict(position=6, address='0x7000fef8', readable=True, overflow=False, value='0x1417f883f')]
    imported = manifest['operations'][str(0x1809e69)]
    assert manifest['imports'][str(imported['importSlot'])]['name'] == call['function']

    incoming, final = a['sliceSamples'][-1], b['sliceSamples'][-1]
    initial = [int(value, 16) for value in incoming['registers']]
    stream, buffer = 0x141e7cc90, 0x141f25850
    product = 48 * 0x2aaaaaaaaaaaaaab
    assert product >> 64 == 8 and product & 0xffffffffffffffff == 16
    expected = initial[:]
    for index, value in {0: 16, 1: critical, 2: 1, 3: stream, 4: initial[4] - 48,
                         5: 0, 6: 512, 7: 0, 8: 64, 9: 512, 14: buffer, 15: 64}.items():
        expected[index] = value
    assert [int(value, 16) for value in final['registers']] == expected
    assert word(incoming['stackMemory'], initial[4] + 48) == 0
    saved_rbx = word(incoming['stackMemory'], initial[4] + 64)
    saved_rdi = initial[7]
    saved = {initial[4] + 0x48: saved_rbx, initial[4] + 0x50: initial[6],
             initial[4] + 0x40: stream, initial[4] + 0x30: saved_rdi,
             initial[4] + 0x28: initial[14], initial[4] + 0x20: initial[15],
             initial[4] - 8: 0x1417f883f, initial[4] - 16: stream,
             initial[4] - 56: 0x1417f870e, initial[4] - 48: stream,
             initial[4] - 64: 0,
             initial[4] + 0x38: word(incoming['stackMemory'], initial[4] + 0x38)}
    assert all(word(final['stackMemory'], address) == value for address, value in saved.items())
    # Last original ADD RSP,0x20 in the lock helper: fea0+20=fec0.
    # The following POP/import-tail and current void API preserve these flags.
    expected_flags = (incoming['flags'] & ~0x8d5) | 4
    assert final['flags'] == expected_flags == 0x206
    assert final['xmm'] == incoming['xmm']

    observation = b['terminalImageObservation']
    assert observation['cpuResultAndSnapshotUnchanged']
    stream_view = observation['windows'][3]
    stream_window = stream_view['window']
    assert stream_view['requestAdmitted'] and stream_window['readable']
    assert stream_window['address'] == hex(stream) and stream_window['bytes'] == 256
    stream_bytes = bytes.fromhex(stream_window['hex'])
    assert len(stream_bytes) == 256 and stream_bytes == stream_image
    current_word = struct.unpack_from('<I', stream_bytes, 24)[0]
    assert current_word == 2
    bts = manifest['operations'][str(0x17f870e)]
    assert bts['control'] == 'unsupported'
    assert bts['bytes'] == bts['guardExpectedBytes'] == '0fba6b180f'
    assert bts['opcode'] == 0x1ba and bts['alu'] == 5 and bts['immediate'] == 15
    assert bts['base'] == 3 and bts['index'] == -1 and bts['displacement'] == 24
    assert not any(bts[key] for key in ('locked', 'repeat', 'segment', 'operand16', 'rexW'))
    assert expected[3] + 24 == 0x141e7cca8
    code = observation['windows'][0]['window']
    assert code['address'] == b['resumeAddress'] and code['readable'] and code['bytes'] == 4096
    assert bytes.fromhex(code['hex'])[:5].hex() == bts['bytes']
    assert b['finalCodeObservation']['imageProbes'][7]['hex'].startswith(bts['bytes'])
    assert legacy_object(a) == legacy_object(b)
    for key in ('allocationMetadataAtStop', 'secondPoolObjectAtStop', 'secondAllocationMetadataAtStop',
                'thirdPoolObjectAtStop', 'virtualMemoryAtStop'):
        assert a[key] == b[key], key
    assert observation['windows'][4:12] == a['terminalImageObservation']['windows'][4:12]
    return dict(established274RecordPrefix=prefix, originalInstructionsInActualPath=74,
        groups=dict(callerAndAccessor=14, streamValidation=28, staticLockSelection=19, existingLockTail=13),
        originalInstructions=instructions, additionalAPIDispatches=1, actualNewBackendCall=275,
        actualNewAPI='EnterCriticalSection', actualCriticalSection=hex(critical), priorInitializationCall=75,
        lock17MetadataOrdinal=12, priorStaticLockInitializationCallsChecked=14,
        lockPointerSlot='0x141e7d520', liveLockPointerSlotIndependentlyCaptured=False,
        directNonzeroLockPathConsistentWithExactCountAndAPI=True, newAllocationReached=False,
        all16FinalGeneralRegistersCompared=True, expectedFinalRegisters=list(map(hex, expected)),
        lastDefinedAddFlagsCompared=True, expectedFinalFlags=hex(expected_flags),
        voidAPIRAXAndFlagsPreservationIsExistingRuntimePolicyNotWindowsDefined=True,
        xmmPreserved=True, knownStackWordsCompared=len(saved), wholeStackIndependentlyCompared=False,
        whole256ByteStreamComparedToPreservedImage=True, streamAddress=hex(stream),
        oldFlagsWordAddress='0x141e7cca8', oldFlagsWord=current_word,
        oldFlagsWordBytes=stream_bytes[24:28].hex(), btsDecodedOperandBytes=4,
        decoderGenericWidthFieldNotUsedFor0FBAOperandSize=True, reachedBTSNotExecuted=True,
        btsPrefix='unlocked', btsBit=15, expectedBTSWord=current_word | (1 << 15),
        expectedBTSCF=(current_word >> 15) & 1, expectedBTSZFUnchanged=True,
        btsUndefinedOF_SF_AF_PFNotPredicted=True, btsIntelSemanticsQualificationPerformed=False,
        allThreeEarlierPoolObjectsAndTablesAndSevenVMStatesPreserved=True,
        twoTLSStoresSourceDerived=static['twoCallerTLSStoresPredicted'], terminalTLSStoresIndependentlyCaptured=False,
        earlierGlobalStoresIndependentlyCaptured=False, independentInstructionTraceRecorded=False,
        independentWindowsWholeProgramOracle=False, actualNextRequirement='Qualify the reached unlocked BTS dword memory,imm8 write; retain checked reads/writes and byte/page guards')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    capture_path = BASE / 'gta-captured-batch-startup-v1/receipt.json'
    after = read(capture_path)
    previous_path = BASE / 'gta-pool-flag-startup-v1/receipt.json'
    before = read(previous_path)
    prepared = BASE / 'gta-captured-batch-code-v1'
    recipe = read(prepared / 'receipt.json')
    manifest = read(prepared / 'prepared/manifest.json')
    windows = read(prepared / 'execution-windows.json')
    proof_path = BASE / 'captured-batch-prefix-comparison-v1.json'
    proof = read(proof_path)
    static_proof_path = BASE / 'batch-frontier-static-v1.json'
    static_proof = read(static_proof_path)
    assert proof['status'] == 'CAPTURED_BATCH_AND_274_RECORD_PREFIX_COMPARISON_QUALIFIED_NOT_GAMEPLAY'
    assert proof['captureReceiptSHA256'] == sha(previous_path) and len(proof['alteredEvidenceRejected']) == 38
    assert after['status'] == 'ORIGINAL_GTA_CAPTURED_BATCH_CONTINUATION_OBSERVED_NOT_GAMEPLAY' and not after.get('failure')
    assert after['batchComparisonSHA256'] == sha(proof_path)
    assert after['previousStartupReceiptSHA256'] == sha(previous_path)
    assert after['manifestSHA256'] == recipe['manifestSHA256'] == sha(prepared / 'prepared/manifest.json')
    assert after['preparedReceiptSHA256'] == sha(prepared / 'receipt.json')
    assert read(capture_path.parent / 'reentry.stdout') == after['result']
    assert static_proof['preparationReceiptSHA256'] == sha(prepared / 'receipt.json')
    for folder, record in ((capture_path.parent, after), (previous_path.parent, before),
                           (prepared, recipe), (BASE, proof), (BASE, static_proof)):
        verify(folder, record)
    for name, digest in manifest['binaryAssets'].items():
        assert sha(prepared / 'prepared' / name) == digest
    with (prepared / 'prepared/PreparedImage.bin').open('rb') as image:
        image.seek(0x1e7cc90); stream_image = image.read(256)
        image.seek(0x1e7d410); lock_metadata = image.read(36 * 16)
    context = (read(BASE / 'gta-cpuid-startup-v1/receipt.json'),
               read(BASE / 'gta-vm-forwarder-startup-v1/receipt.json'),
               read(BASE / 'gta-allocation-helper-startup-v1/receipt.json'),
               read(BASE / 'gta-metadata-list-startup-v1/receipt.json'),
               read(BASE / 'gta-second-pool-startup-v1/receipt.json'), before, windows, stream_image, lock_metadata)
    findings = establish(context, after, manifest)
    rejected = []
    labels = ('wrongPriorRecord', 'wrongEarlierCSInitialization', 'wrongNewCriticalSection',
              'wrongVoidRAX', 'wrongLastError', 'wrongAPIStackArgument', 'wrongStreamWord',
              'changedStreamNeighbor', 'wrongStreamAddress', 'wrongInstructionBytes', 'wrongBTSImmediate',
              'wrongUnits', 'wrongRAX', 'wrongRBX', 'wrongRSP', 'wrongR14', 'wrongDefinedZF',
              'wrongDefinedAF', 'changedXMM', 'wrongOriginalReturnStack', 'removedOldVMGuard')
    for label in labels:
        bad = copy.deepcopy(after); changed_manifest = copy.deepcopy(manifest)
        result = bad['result']; final = result['sliceSamples'][-1]
        if label == 'wrongPriorRecord': result['apiTrace'][273]['raxAfter'] = '0x0'
        elif label == 'wrongEarlierCSInitialization': result['apiTrace'][74]['outputAfter']['hex'] = '00' * 40
        elif label == 'wrongNewCriticalSection': result['apiTrace'][274]['arguments'][0] = '0x0'
        elif label == 'wrongVoidRAX': result['apiTrace'][274]['raxAfter'] = '0x0'
        elif label == 'wrongLastError': result['apiTrace'][274]['lastErrorAfter'] = 8
        elif label == 'wrongAPIStackArgument': result['apiTrace'][274]['stackArgumentSlots'][1]['value'] = '0x0'
        elif label in ('wrongStreamWord', 'changedStreamNeighbor'):
            window = result['terminalImageObservation']['windows'][3]['window']; raw = bytearray.fromhex(window['hex'])
            raw[24 if label == 'wrongStreamWord' else 100] ^= 1; window['hex'] = raw.hex()
        elif label == 'wrongStreamAddress': result['terminalImageObservation']['windows'][3]['window']['address'] = '0x0'
        elif label == 'wrongInstructionBytes': result['terminalImageObservation']['windows'][0]['window']['hex'] = '90' + result['terminalImageObservation']['windows'][0]['window']['hex'][2:]
        elif label == 'wrongBTSImmediate': changed_manifest['operations'][str(0x17f870e)]['immediate'] = 14
        elif label == 'wrongUnits': result['nativeInstructions'] += 1; final['instructions'] = result['nativeInstructions']
        elif label in ('wrongRAX', 'wrongRBX', 'wrongRSP', 'wrongR14'):
            index = dict(wrongRAX=0, wrongRBX=3, wrongRSP=4, wrongR14=14)[label]
            final['registers'][index] = hex(int(final['registers'][index], 16) ^ 1)
        elif label == 'wrongDefinedZF': final['flags'] ^= 0x40
        elif label == 'wrongDefinedAF': final['flags'] ^= 0x10
        elif label == 'changedXMM': final['xmm'][4] = '01' + final['xmm'][4][2:]
        elif label == 'wrongOriginalReturnStack':
            window = final['stackMemory']; raw = bytearray.fromhex(window['hex'])
            raw[0x7000fec8 - int(window['address'], 16)] ^= 1; window['hex'] = raw.hex()
        else: result['virtualMemoryAtStop']['observedAllocations'][6]['queries'][1]['protection'] = 4
        try: establish(context, bad, changed_manifest)
        except AssertionError: rejected.append(label)
        else: raise AssertionError('Altered batch-path evidence accepted: ' + label)
    sources = {'Scripts/inspect_jsnow_captured_batch_path.py': sha(__file__),
               'Scripts/jsnow_bts_provenance.py': sha(ROOT / 'Scripts/jsnow_bts_provenance.py')}
    for module in tuple(sys.modules.values()):
        path = getattr(module, '__file__', None)
        if not path: continue
        path = Path(path).resolve()
        if path.parent != ROOT / 'Scripts' or path == Path(__file__).resolve(): continue
        name = str(path.relative_to(ROOT))
        if name in sources: continue
        expected = after['sourceSHA256'].get(name, static_proof['sourceSHA256'].get(name))
        assert expected == sha(path), name
        sources[name] = expected
    output = dict(status='ACTUAL_GTA_74_OP_STREAM_LOCK_PATH_AND_REACHED_BTS_VERIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(capture_path), previousReceiptSHA256=sha(previous_path),
        preparationReceiptSHA256=sha(prepared / 'receipt.json'), qualifiedBatchComparisonSHA256=sha(proof_path),
        earlierStaticPredictionSHA256=sha(static_proof_path), findings=findings,
        alteredEvidenceRejected=rejected, sourceSHA256=sources,
        originalCompilerSourceBinding=after['sourceSHA256']['jsnow/Compiler/PrepareInstructions.py'],
        rawEvidenceModified=False, runtimeChanged=False, compilerChanged=False,
        nativeExecutionPerformed=False, originalGamePatched=False, startupComplete=False,
        graphicsInitialized=False, gameFrameProduced=False, gameplayQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    args.output.resolve().relative_to(ROOT / 'Reports/local')
    with args.output.open('x') as destination: destination.write(json.dumps(output, indent=2) + '\n')
    print(json.dumps(dict(status=output['status'], rejected=len(rejected), nativeUnitDelta=74,
                          nextBTSAddress=findings['oldFlagsWordAddress'], wordBefore=2, expectedWordAfter=0x8002)))


if __name__ == '__main__': main()
