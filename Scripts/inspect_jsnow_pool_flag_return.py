#!/usr/bin/env python3
"""Check the exact 30-op original flag-return/caller path without native execution.

The 256-byte small object has observed input and output snapshots. TLS pointer
loads follow the frozen primary-thread initialization contract; terminal TLS
memory and two global stores were not independently sampled.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
import sys

from compare_jsnow_pool_flag_progress import compare_prefix
from inspect_jsnow_zero_initializer import word
from jsnow_profile_provenance import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
IMAGE_BASE = 0x140000000
PATH = (
    (0x12e6dbc, '448a8904230000', 'MOV R9B,[RCX+0x2304]'),
    (0x12e6dc3, '458ac1', 'MOV R8B,R9B'),
    (0x12e6dc6, '418ac1', 'MOV AL,R9B'),
    (0x12e6dc9, '4432c2', 'XOR R8B,DL'),
    (0x12e6dcc, '2401', 'AND AL,1'),
    (0x12e6dce, '4180e001', 'AND R8B,1'),
    (0x12e6dd2, '4532c1', 'XOR R8B,R9B'),
    (0x12e6dd5, '44888104230000', 'MOV [RCX+0x2304],R8B'),
    (0x12e6ddc, 'c3', 'RET to original caller'),
    (0x120b, '8b05777ff101', 'MOV EAX,[primary initialization flag]'),
    (0x1211, 'a801', 'TEST AL,1'),
    (0x1213, '7515', 'JNE 0x14000122a'),
    (0x122a, '488d155f7ff101', 'LEA RDX,original descriptor'),
    (0x1231, '488bcb', 'MOV RCX,RBX'),
    (0x1234, '48892d457ff101', 'MOV [original global pointer],RBP'),
    (0x123b, 'e840db2d01', 'CALL original small-object list helper'),
    (0x12ded80, '8b4148', 'MOV EAX,[RCX+0x48]'),
    (0x12ded83, '4c63c0', 'MOVSXD R8,EAX'),
    (0x12ded86, '4d8bc8', 'MOV R9,R8'),
    (0x12ded89, '41ffc0', 'INC R8D'),
    (0x12ded8c, '44894148', 'MOV [RCX+0x48],R8D'),
    (0x12ded90, '4a8954c908', 'MOV [RCX+R9*8+8],RDX'),
    (0x12ded95, 'c3', 'RET to 0x140001240'),
    (0x1240, '8b0d1a49f702', 'MOV ECX,[primary TLS index]'),
    (0x1246, '65488b042558000000', 'MOV RAX,GS:[0x58]'),
    (0x124f, '488b14c8', 'MOV RDX,[RAX+RCX*8]'),
    (0x1253, 'b8b8000000', 'MOV EAX,0xb8'),
    (0x1258, '48891da97cf101', 'MOV [original root global],RBX'),
    (0x125f, '48891c10', 'MOV [RDX+RAX],RBX'),
    (0x1263, 'b8c8000000', 'MOV EAX,0xc8'),
)


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def operation(manifest, rva, encoding):
    op = manifest['operations'][str(rva)]
    assert op['bytes'] == op['guardExpectedBytes'] == encoding, hex(rva)
    assert op.get('control') != 'unsupported'
    return op


def rip_target(manifest, rva, encoding):
    op = operation(manifest, rva, encoding)
    assert op['ripRelative'] and op['base'] == -1
    return IMAGE_BASE + rva + op['length'] + op['displacement']


def tiny_window(result):
    view = result['terminalImageObservation']['windows'][3]
    window = view['window']
    assert view['requestAdmitted'] and window['readable']
    assert window['address'] == '0x141f1f4d0' and window['bytes'] == 256
    raw = bytes.fromhex(window['hex'])
    assert len(raw) == 256
    return raw


def model_final(incoming, count, tls_vector, tls_data, old_flag):
    """Original instruction arithmetic, independent of emitted prepared C.

    The flag byte's upper bits may vary; later original stores overwrite every
    register they could affect before this terminal boundary.
    """
    assert 0 <= old_flag < 256 and old_flag & 1
    regs = [int(value, 16) for value in incoming['registers']]
    regs[9] = (regs[9] & ~255) | old_flag
    regs[8] = (regs[8] & ~255) | old_flag
    regs[0] = (regs[0] & ~255) | old_flag
    regs[8] = (regs[8] & ~255) | ((regs[8] ^ regs[2]) & 255)
    regs[0] = (regs[0] & ~255) | (regs[0] & 1)
    regs[8] = (regs[8] & ~255) | (regs[8] & 1)
    regs[8] = (regs[8] & ~255) | ((regs[8] ^ regs[9]) & 255)
    flag_after = regs[8] & 255
    assert flag_after == old_flag & ~1
    regs[4] += 8  # Original flag RET.
    # Original caller loads/tests a previously initialized bit, selects its
    # existing-object path and appends the descriptor through the captured list.
    regs[0] = 1  # Only its tested low bit matters; EAX is overwritten below.
    regs[2] = 0x141f19190
    regs[1] = regs[3]
    # CALL/RET restore this RSP; the pushed return is checked separately.
    regs[0] = count
    signed_count = count if count < 0x80000000 else count - 0x100000000
    regs[8] = signed_count & 0xffffffffffffffff
    regs[9] = regs[8]
    regs[8] = (regs[8] + 1) & 0xffffffff
    regs[1] = 0  # Frozen primary static-TLS initialization sets index zero.
    regs[0] = tls_vector
    regs[2] = tls_data
    regs[0] = 0xb8
    tls_store = dict(address=hex(regs[2] + regs[0]), value=hex(regs[3]), bytes=8)
    regs[0] = 0xc8
    # Last flag-writing instruction is INC R8D, 4 -> 5. It defines PF,AF,ZF,
    # SF,OF and retains the CF=0 defined by the caller's TEST AL,1.
    assert count == 4
    flags = (incoming['flags'] & ~0x8d5) | 4
    return regs, flags, tls_store, flag_after


def establish(context, after, manifest):
    baseline, anchor, foundation, oldpool, default, before, runtime = context
    prefix = compare_prefix(baseline, anchor, foundation, oldpool, default, before, after, manifest)
    a, b = before['result'], after['result']
    assert a['status'] == b['status'] == 10
    assert a['resumeAddress'] == a['stopTarget'] == '0x1412e6dbc'
    assert b['resumeAddress'] == b['stopAddress'] == b['stopTarget'] == '0x140001268'
    assert b['nativeInstructions'] - a['nativeInstructions'] == len(PATH) == 30
    assert b['apiCalls'] == a['apiCalls'] == 277
    assert len(a['apiTrace']) == len(b['apiTrace']) == 274
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    incoming, final = a['sliceSamples'][-1], b['sliceSamples'][-1]
    input_regs = [int(value, 16) for value in incoming['registers']]
    assert input_regs[1] == input_regs[5] == 0x141f23520 and input_regs[2] == 0
    assert input_regs[3] == 0x141f1f4d0
    assert word(incoming['stackMemory'], input_regs[4]) == 0x14000120b
    instructions = []
    for rva, encoding, meaning in PATH:
        op = operation(manifest, rva, encoding)
        assert op['length'] == len(bytes.fromhex(encoding))
        instructions.append(dict(address=hex(IMAGE_BASE + rva), bytes=encoding, meaning=meaning))
    assert operation(manifest, 0x123b, 'e840db2d01')['callTarget'] == 0x12ded80
    branch = operation(manifest, 0x1213, '7515')
    assert branch['successors'] == [0x122a, 0x1215]
    descriptor = rip_target(manifest, 0x122a, '488d155f7ff101')
    assert descriptor == 0x141f19190
    global_flag = rip_target(manifest, 0x120b, '8b05777ff101')
    setter = operation(manifest, 0x10c3, '890dbf80f101')
    assert global_flag == IMAGE_BASE + 0x10c3 + setter['length'] + setter['displacement']
    operation(manifest, 0x10c0, '83c901')  # Earlier original flag OR 1.
    globals_expected = [
        dict(address=hex(rip_target(manifest, 0x1234, '48892d457ff101')), bytes=8, value=hex(input_regs[5])),
        dict(address=hex(rip_target(manifest, 0x1258, '48891da97cf101')), bytes=8, value=hex(input_regs[3])),
    ]
    tls_index_address = rip_target(manifest, 0x1240, '8b0d1a49f702')
    assert tls_index_address == IMAGE_BASE + manifest['tls']['indexRVA'] == 0x142f75b60
    assert manifest['tls']['bytes'] == 2194 and manifest['tls']['zeros'] == 0
    # These are declared runtime inputs, not terminal TLS-memory observations.
    assert '#define JN_PREPARED_THREAD_BASE UINT64_C(0x71000000)' in runtime[0]
    for source in (
        'value=THREAD_BASE+4096;memcpy(session->context.thread+0x58,&value,8);',
        'value=THREAD_BASE+8192;memcpy(session->context.thread+4096,&value,8);',
        'memset(session->context.image+jn_prepared_tls_index,0,4);'):
        assert source in runtime[1]
    tls_vector, tls_data = 0x71001000, 0x71002000
    old_object, new_object = tiny_window(a), tiny_window(b)
    count = struct.unpack_from('<I', old_object, 0x48)[0]
    assert count == 4
    expected_object = bytearray(old_object)
    struct.pack_into('<I', expected_object, 0x48, count + 1)
    struct.pack_into('<Q', expected_object, 8 + 8 * count, descriptor)
    assert bytes(expected_object) == new_object
    expected_regs, expected_flags, tls_store, _ = model_final(incoming, count, tls_vector, tls_data, 1)
    assert list(map(lambda value: int(value, 16), final['registers'])) == expected_regs
    assert final['flags'] == expected_flags
    assert final['xmm'] == incoming['xmm']
    assert word(final['stackMemory'], input_regs[4]) == 0x140001240
    # All 128 odd input bytes produce identical terminal registers, flags and
    # TLS store. We do not substitute a guessed pre-helper flag-byte value.
    for old_flag in range(1, 256, 2):
        regs, flags, store, resulting_flag = model_final(incoming, count, tls_vector, tls_data, old_flag)
        assert regs == expected_regs and flags == expected_flags and store == tls_store
        assert resulting_flag == old_flag & ~1
    views = b['terminalImageObservation']['windows']
    assert b['terminalImageObservation']['cpuResultAndSnapshotUnchanged']
    window = views[0]['window']
    assert views[0]['requestAdmitted'] and window['readable'] and window['address'] == b['resumeAddress']
    assert bytes.fromhex(window['hex'])[:4] == bytes.fromhex('48891c10')
    placeholder = manifest['operations'][str(0x1268)]
    assert placeholder['control'] == 'unsupported' and placeholder['codeWindowRequired']
    assert not any(w['rva'] <= 0x1268 < w['rva'] + w['bytes'] for w in manifest['executionCodeWindows'])
    return dict(prefix=prefix, exactNativeInstructionDelta=30,
        originalInstructionGroups=dict(flagRoutine=9, callerTestBranch=3, appendSetupAndCall=4, smallListHelper=7, tlsCallerTail=7),
        instructions=instructions, additionalAPICalls=0, establishedBackendRecordsCompared=274,
        whole256ByteSmallObjectCompared=True, inputCount=count, outputCount=count + 1,
        changedSmallObjectStores=[dict(offset=0x48, bytes=4, value=hex(count + 1)),
                                  dict(offset=8 + 8 * count, bytes=8, value=hex(descriptor))],
        untouchedSmallObjectBytesCompared=244, allFinalGeneralRegistersComparedToBoundedDataflow=True,
        expectedFinalRegisters=list(map(hex, expected_regs)), finalDefinedINCFlagsCompared=True,
        expectedFinalFlags=hex(expected_flags), xmmPreserved=True,
        observedFlagCallerReturnWord='0x14000120b', observedAppendCallerReturnWord='0x140001240',
        knownReturnStackWordsCompared=2, wholeStackCompared=False,
        arbitraryPreHelperUpperFlagBitsDoNotAffectTerminalRegisters=True,
        oddPreHelperFlagByteCasesChecked=128, preHelperFlagByteIndependentlyCaptured=False,
        helperALReturnIndependentlyCaptured=False, earlierInitializationFlagMemoryIndependentlyCaptured=False,
        earlierInitializationFlagPathSource='Original earlier OR1/store, current TEST/branch and exact path-length consistency',
        primaryTLSIndex=0, primaryTLSVector=hex(tls_vector), primaryTLSData=hex(tls_data),
        frozenTLSInitializationSourcesChecked=True, loadedTLSMemoryIndependentlyCaptured=False,
        originalTLSStoreExpected=tls_store, terminalTLSStoreIndependentlyCaptured=False,
        originalGlobalStoresExpected=globals_expected, terminalGlobalStoresIndependentlyCaptured=False,
        actualNextStop=b['resumeAddress'], nextInstructionCaptured='MOV qword [RDX+RAX],RBX',
        nextTLSStoreNotExecuted=True, nextTLSStoreAddressFromTerminalRegisters=hex(expected_regs[2] + expected_regs[0]),
        nextStopRequiresAdmittedOriginalLiveCode=True, independentInstructionTraceRecorded=False,
        independentWindowsWholeProgramOracle=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    capture_path = args.capture.resolve()
    after = read(capture_path)
    previous_path = BASE / 'gta-vm-profile-startup-v2/receipt.json'
    before = read(previous_path)
    prepared = BASE / 'gta-pool-flag-code-v1'
    manifest = read(prepared / 'prepared/manifest.json')
    recipe = read(prepared / 'receipt.json')
    prior_proof_path = BASE / 'pool-flag-progress-investigation-v1.json'
    prior_proof = read(prior_proof_path)
    assert prior_proof['status'] == 'ACTUAL_GTA_THIRD_POOL_KNOWN_STORES_AND_FLAG_CLEAR_VERIFIED_NOT_GAMEPLAY'
    assert prior_proof['captureReceiptSHA256'] == sha(capture_path) and len(prior_proof['alteredEvidenceRejected']) == 19
    assert after['previousStartupReceiptSHA256'] == sha(previous_path)
    assert after['manifestSHA256'] == sha(prepared / 'prepared/manifest.json') == recipe['manifestSHA256']
    assert after['preparedReceiptSHA256'] == sha(prepared / 'receipt.json')
    assert read(capture_path.parent / 'reentry.stdout') == after['result']
    for folder, record in ((capture_path.parent, after), (previous_path.parent, before), (prepared, recipe), (BASE, prior_proof)):
        verify(folder, record)
    frozen = capture_path.parent / 'sources/jsnow/Windows'
    runtime = ((frozen / 'PreparedAddressSpace.h').read_text(), (frozen / 'PreparedPE.c').read_text())
    context = (read(BASE / 'gta-cpuid-startup-v1/receipt.json'),
               read(BASE / 'gta-vm-forwarder-startup-v1/receipt.json'),
               read(BASE / 'gta-allocation-helper-startup-v1/receipt.json'),
               read(BASE / 'gta-metadata-list-startup-v1/receipt.json'),
               read(BASE / 'gta-second-pool-startup-v1/receipt.json'), before, runtime)
    findings = establish(context, after, manifest)
    assert findings['prefix'] == after['comparison']
    rejected = []
    labels = ('wrongUnitDelta', 'wrongEstablishedAPI', 'wrongSmallCount', 'wrongAppendedPointer',
              'changedUntouchedSmallByte', 'wrongSmallCaptureAddress', 'shortSmallCapture',
              'wrongFinalRAX', 'wrongFinalRCX', 'wrongFinalRDX', 'wrongFinalR8', 'wrongFinalR9',
              'wrongPreservedR10', 'wrongRSP', 'wrongDefinedAF', 'wrongDefinedPF', 'changedXMM',
              'wrongInputReturnWord', 'wrongAppendedReturnWord', 'wrongOriginalCallTarget',
              'wrongOriginalFlagEncoding', 'wrongTLSIndexMetadata')
    for label in labels:
        bad = copy.deepcopy(after)
        changed_manifest = copy.deepcopy(manifest)
        changed_context = context
        result = bad['result']
        final = result['sliceSamples'][-1]
        if label == 'wrongUnitDelta':
            result['nativeInstructions'] += 1; final['instructions'] = result['nativeInstructions']
        elif label == 'wrongEstablishedAPI':
            result['apiTrace'][273]['raxAfter'] = '0x0'
        elif label in ('wrongSmallCount', 'wrongAppendedPointer', 'changedUntouchedSmallByte'):
            window = result['terminalImageObservation']['windows'][3]['window']
            raw = bytearray.fromhex(window['hex'])
            raw[dict(wrongSmallCount=0x48, wrongAppendedPointer=0x28, changedUntouchedSmallByte=0x70)[label]] ^= 1
            window['hex'] = raw.hex()
        elif label == 'wrongSmallCaptureAddress':
            result['terminalImageObservation']['windows'][3]['window']['address'] = '0x0'
        elif label == 'shortSmallCapture':
            window = result['terminalImageObservation']['windows'][3]['window']; window['hex'] = window['hex'][:-2]
        elif label.startswith('wrongFinal') or label in ('wrongPreservedR10', 'wrongRSP'):
            index = dict(wrongFinalRAX=0, wrongFinalRCX=1, wrongFinalRDX=2, wrongFinalR8=8,
                         wrongFinalR9=9, wrongPreservedR10=10, wrongRSP=4)[label]
            final['registers'][index] = hex(int(final['registers'][index], 16) ^ 1)
        elif label in ('wrongDefinedAF', 'wrongDefinedPF'):
            final['flags'] ^= 0x10 if label == 'wrongDefinedAF' else 4
        elif label == 'changedXMM':
            final['xmm'][3] = '01' + final['xmm'][3][2:]
        elif label in ('wrongInputReturnWord', 'wrongAppendedReturnWord'):
            if label == 'wrongInputReturnWord':
                changed_context = list(context); changed_context[5] = copy.deepcopy(before)
                window = changed_context[5]['result']['sliceSamples'][-1]['stackMemory']
            else:
                window = final['stackMemory']
            raw = bytearray.fromhex(window['hex']); raw[0x7000fef8 - int(window['address'], 16)] ^= 1
            window['hex'] = raw.hex()
        elif label == 'wrongOriginalCallTarget':
            changed_manifest['operations'][str(0x123b)]['callTarget'] += 1
        elif label == 'wrongOriginalFlagEncoding':
            changed_manifest['operations'][str(0x12e6dc9)]['bytes'] = '4432c1'
        else:
            changed_manifest['tls']['indexRVA'] += 4
        try:
            establish(changed_context, bad, changed_manifest)
        except AssertionError:
            rejected.append(label)
        else:
            raise AssertionError('Altered transition evidence accepted: ' + label)
    sources = {str(Path(__file__).resolve().relative_to(ROOT)): sha(__file__)}
    for module in tuple(sys.modules.values()):
        path = getattr(module, '__file__', None)
        if not path:
            continue
        path = Path(path).resolve()
        if path.parent == ROOT / 'Scripts' and path != Path(__file__).resolve():
            name = str(path.relative_to(ROOT))
            assert after['sourceSHA256'][name] == sha(path), name
            sources[name] = sha(path)
    output = dict(status='ACTUAL_GTA_30_OP_FLAG_RETURN_AND_256_BYTE_SMALL_OBJECT_TRANSITION_VERIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(capture_path), previousReceiptSHA256=sha(previous_path),
        preparationReceiptSHA256=sha(prepared / 'receipt.json'), priorAdditiveInvestigationSHA256=sha(prior_proof_path),
        findings=findings, alteredEvidenceRejected=rejected, sourceSHA256=sources,
        frozenTLSRuntimeSourceSHA256={name: sha(frozen / name) for name in ('PreparedAddressSpace.h', 'PreparedPE.c')},
        rawEvidenceModified=False, earlierInspectorOrReportModified=False, originalGamePatched=False,
        runtimeChanged=False, compilerChanged=False, nativeExecutionPerformed=False,
        startupComplete=False, graphicsInitialized=False, gameFrameProduced=False, gameplayQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    args.output.resolve().relative_to(ROOT / 'Reports/local')
    with args.output.open('x') as destination:
        destination.write(json.dumps(output, indent=2) + '\n')
    print(json.dumps(dict(status=output['status'], nativeUnitDelta=30, smallObjectBytesCompared=256,
        finalGeneralRegistersCompared=16, rejected=len(rejected), terminalTLSStoreIndependentlyCaptured=False)))


if __name__ == '__main__':
    main()
