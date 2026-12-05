#!/usr/bin/env python3
"""Freeze the bounded original path after the completed BTS/reached-BTR capture.

The active BTR replay is never opened. The existing decoder reads instruction
bytes as data; no guest code or qualification binary is executed.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys

from compare_jsnow_memory_btr_progress import load_preparation
from inspect_jsnow_memory_bts_frontier_static import subtraction_flags
from inspect_jsnow_pool_flag_return import tiny_window
from inspect_jsnow_zero_initializer import word
from jsnow_btr_provenance import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
IMAGE_BASE = 0x140000000
DECODER = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
GROUPS = {
    'resetAndLockIndex': '''17f8778 0fba71180f
17f877d 482bca
17f8780 48b8abaaaaaaaaaaaa2a
17f878a 48f7e9
17f878d 48c1fa03
17f8791 488bca
17f8794 48c1e93f
17f8798 4803ca
17f879b 83c110
17f879e e971180100''',
    'unlockTail': '''180a014 4863c9
180a017 488d05f2336700
180a01e 4803c9
180a021 488b0cc8
180a025 48ff2578a30c00''',
    'streamCallerReturn': '''17f88bc 8bc7
17f88be eb13
17f88d3 488b5c2448
17f88d8 488b742450
17f88dd 4883c420
17f88e1 415f
17f88e3 415e
17f88e5 5f
17f88e6 c3''',
    'tlsCallerBeforeRejectedCall': '''194df5d 8b0dfd7b6201
194df63 65488b042558000000
194df6c 488b04c8
194df70 bab8000000
194df75 488b0c02
194df79 488b01''',
}
REJECTED_CALL = (0x194df7c, 'ff90c8000000')
FORWARDER = ((0x12dfc20, '488b4908'), (0x12dfc24, '488b01'), (0x12dfc27, '48ffa0c8000000'))
FORWARDED_HELPER = ((0x12dfc30, '48639160020000'), (0x12dfc37, '8b8170020000'),
                    (0x12dfc3d, '89849140020000'), (0x12dfc44, 'ff8160020000'), (0x12dfc4a, 'c3'))


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def encodings():
    return [(int(a, 16), code, group) for group, lines in GROUPS.items()
            for a, code in (line.split() for line in lines.splitlines())]


def code_at(windows, rva, count):
    matching = [bytes.fromhex(w['hex'])[rva - w['rva']:rva - w['rva'] + count]
                for w in windows if w['rva'] <= rva and
                rva + count <= w['rva'] + len(bytes.fromhex(w['hex']))]
    assert matching and all(raw == matching[0] for raw in matching)
    return matching[0]


def establish(before, manifest, windows, inputs):
    result = before['result']; incoming = result['sliceSamples'][-1]
    assert result['status'] == 9 and result['resumeAddress'] == result['stopAddress'] == '0x1417f8778'
    assert result['nativeInstructions'] == 14501974034 and result['apiCalls'] == 278
    assert len(result['apiTrace']) == 275
    registers = [int(value, 16) for value in incoming['registers']]
    assert registers == [0x141e7cff0, 0x141e7cc90, 0x141e7cc60, 0x141e7cc90,
        0x7000fef8, 0, 512, 0, 64, 512, 0x67fe6, 0x141f23538, 0, 0, 0x141f25850, 64]
    assert incoming['flags'] == 0x287
    view = result['terminalImageObservation']['windows'][3]
    assert view['requestAdmitted'] and view['window']['readable']
    assert view['window']['address'] == '0x141e7cc90' and view['window']['bytes'] == 256
    stream = bytes.fromhex(view['window']['hex'])
    assert len(stream) == 256 and struct.unpack_from('<I', stream, 24)[0] == 0x8502

    instructions = []
    rows = encodings()
    assert len(rows) == 30
    for rva, encoding, group in rows + [(REJECTED_CALL[0], REJECTED_CALL[1], 'rejectedNotAccounted')]:
        op = manifest['operations'][str(rva)]
        assert op.get('control') != 'unsupported' and op['bytes'] == op['guardExpectedBytes'] == encoding
        assert op['length'] == len(bytes.fromhex(encoding))
        assert code_at(windows, rva, op['length']).hex() == encoding
        decoded = inputs['decoded'][str(rva)]
        assert all(op[key] == value for key, value in decoded.items())
        instructions.append(dict(address=hex(IMAGE_BASE + rva), bytes=encoding, group=group,
                                 accounted=group != 'rejectedNotAccounted'))
    btr = manifest['operations'][str(0x17f8778)]
    assert btr['opcode'] == 0x1ba and btr['alu'] == 6 and btr['base'] == 1
    assert btr['displacement'] == 24 and btr['immediate'] == 15
    assert not any(btr[key] for key in ('locked', 'repeat', 'segment', 'operand16', 'rexW'))
    expected_stream = bytearray(stream)
    old_word = struct.unpack_from('<I', stream, 24)[0]
    new_word = old_word & ~(1 << btr['immediate'])
    struct.pack_into('<I', expected_stream, 24, new_word)
    assert new_word == 0x502 and old_word >> 15 & 1 == 1

    # Original signed multiply/shift and sign correction divide a nonnegative
    # 48-byte table displacement by48, selecting static lock17 again.
    difference = registers[1] - registers[2]
    magic = manifest['operations'][str(0x17f8780)]['immediate']
    product = difference * magic
    high, low = product >> 64, product & ((1 << 64) - 1)
    quotient = high >> 3
    lock = quotient + manifest['operations'][str(0x17f879b)]['immediate']
    assert (difference, magic, high, low, quotient, lock) == (48, 0x2aaaaaaaaaaaaaab, 8, 16, 1, 17)
    tail = manifest['operations'][str(0x17f879e)]
    assert tail['successors'] == [0x180a014]
    table_op = manifest['operations'][str(0x180a017)]
    table = IMAGE_BASE + 0x180a017 + table_op['length'] + table_op['displacement']
    assert table == 0x141e7d410
    assert inputs['priorLockMetadataOrdinal'] == 12 and inputs['priorCriticalSection'] == '0x142f767f0'
    assert result['apiTrace'][274]['arguments'][0] == inputs['priorCriticalSection']
    imported = manifest['operations'][str(0x180a025)]
    entry = manifest['imports'][str(imported['importSlot'])]
    assert entry['name'] == 'LeaveCriticalSection' and entry['library'] == 'kernel32.dll'
    assert entry['function'] == 4198
    critical = int(inputs['priorCriticalSection'], 16)
    predicted_call = dict(call=276, ip='0x14180a025', function='LeaveCriticalSection',
        arguments=[hex(critical), '0x1', '0x40', '0x200'], stackPointer='0x7000fef8',
        raxBefore=hex(table), raxAfter=hex(table), lastErrorBefore=0, lastErrorAfter=0,
        voidRAXAndFlagsPreservationIsExistingRuntimePolicyNotWindowsDefined=True,
        stackArguments=[dict(position=5, address='0x7000ff20', value='0x0'),
                        dict(position=6, address='0x7000ff28', value='0x0')])
    assert word(incoming['stackMemory'], registers[4]) == 0x1417f88bc
    assert all(word(incoming['stackMemory'], int(slot['address'], 16)) == int(slot['value'], 16)
               for slot in predicted_call['stackArguments'])

    # The original stream epilogue restores only values already captured on
    # its actual guest stack. The rejected indirect call must not push a frame.
    final = registers[:]
    final[0] = 0  # MOV EAX,EDI after successful stream setup.
    rsp = registers[4] + 8  # Existing import tail returns via its original word.
    final[3] = word(incoming['stackMemory'], rsp + 0x48)
    final[6] = word(incoming['stackMemory'], rsp + 0x50)
    rsp += 0x20
    for index in (15, 14, 7):
        final[index] = word(incoming['stackMemory'], rsp); rsp += 8
    caller_return = word(incoming['stackMemory'], rsp); rsp += 8
    assert caller_return == 0x14194df5d and rsp == 0x7000ff40
    final[4] = rsp
    # ADD RSP,0x20 is the last flag-writing original instruction. MOV/POP/RET
    # and the later rejected indirect call do not define new arithmetic flags.
    flags = subtraction_flags(incoming['flags'], 0x7000ff00 + 0x20, 0)
    assert flags == 0x202

    tls = inputs['tlsContract']
    assert tls == dict(index=0, vector=0x71001000, data=0x71002000, owner=0x141f1f4d0)
    index_op = manifest['operations'][str(0x194df5d)]
    assert IMAGE_BASE + 0x194df5d + index_op['length'] + index_op['displacement'] == IMAGE_BASE + manifest['tls']['indexRVA'] == 0x142f75b60
    assert manifest['operations'][str(0x194df70)]['immediate'] == 0xb8
    tiny = bytes.fromhex(inputs['priorSmallOwnerHex'])
    assert len(tiny) == 256 and inputs['priorOriginalTLSStore'] == dict(address='0x710020b8', value='0x141f1f4d0', bytes=8)
    vtable = struct.unpack_from('<Q', tiny)[0]
    assert vtable == 0x141b4b9f0
    slot = vtable + manifest['operations'][str(REJECTED_CALL[0])]['displacement']
    assert slot == 0x141b4bab8
    target = struct.unpack('<Q', bytes.fromhex(inputs['ownerVtableSlotImageHex']))[0]
    assert target == 0x1412dfc20 and str(target - IMAGE_BASE) not in manifest['operations']
    assert target not in inputs['preparedCodeTargets']
    assert all(target != 0x7fff00000000 + value['function'] for value in manifest['imports'].values())
    for i, value in {0: vtable, 1: tls['owner'], 2: 0xb8}.items(): final[i] = value
    assert final == [vtable, 0x141f1f4d0, 184, 0x1419b0ee0, 0x7000ff40, 0, 0,
                     0x1419c0ac8, 64, 512, 0x67fe6, 0x141f23538, 0, 0, 0, 0]
    # Frozen runtime and emitted call establish rejection before accounting or
    # pushing a return frame, instead of inventing an instruction at target.
    core, win32, emitted = (inputs[key] for key in ('runtimeCore', 'runtimeWin32', 'emittedCall'))
    assert 'if(code_target(cpu,target))return jn_prepared_stack_call(cpu,target,next) ? 1 : 0;' in core
    assert 'return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,target);' in core
    assert 'if(jn_prepared_code_targets[index]==target)return 1;' in core
    assert 'static const JNPreparedImport *identify(uint64_t token)' in win32
    assert 'if(!entry)return 0;' in win32
    assert 'if(!dispatch || !jn_prepared_account(cpu,1))return 0;' in emitted
    assert emitted.index('int dispatch=jn_prepared_indirect_call') < emitted.index('if(!dispatch || !jn_prepared_account')
    for rva, code in FORWARDER + FORWARDED_HELPER:
        assert code_at(windows, rva, len(bytes.fromhex(code))).hex() == code
        decoded = inputs['decoded'][str(rva)]
        assert decoded['length'] == len(bytes.fromhex(code)) and decoded['allowed']
    forward_load, forward_vtable, forward_jump = (inputs['decoded'][str(rva)] for rva, _ in FORWARDER)
    assert (forward_load['opcode'], forward_load['reg'], forward_load['base'], forward_load['displacement']) == (0x8b, 1, 1, 8)
    assert (forward_vtable['opcode'], forward_vtable['reg'], forward_vtable['base']) == (0x8b, 0, 1)
    assert (forward_jump['opcode'], forward_jump['alu'], forward_jump['base'], forward_jump['displacement']) == (0xff, 4, 0, 200)
    descriptor = struct.unpack_from('<Q', tiny, 8)[0]
    descriptor_view = result['terminalImageObservation']['windows'][4]['window']
    assert descriptor == 0x141f19190 and descriptor_view['address'] == hex(descriptor)
    assert descriptor_view['readable'] and descriptor_view['bytes'] == 1024
    descriptor_vtable = struct.unpack_from('<Q', bytes.fromhex(descriptor_view['hex']))[0]
    assert descriptor_vtable == 0x141b4b1e0
    forwarded = struct.unpack('<Q', bytes.fromhex(inputs['descriptorVtableSlotImageHex']))[0]
    assert forwarded == 0x1412dfc30
    descriptor_bytes = bytes.fromhex(descriptor_view['hex'])
    count = struct.unpack_from('<i', descriptor_bytes, 0x260)[0]
    value = struct.unpack_from('<I', descriptor_bytes, 0x270)[0]
    assert count == 0 and value == 1 and struct.unpack_from('<I', descriptor_bytes, 0x240)[0] == 0
    if_forwarded = bytearray(descriptor_bytes)
    struct.pack_into('<I', if_forwarded, 0x240 + count * 4, value)
    struct.pack_into('<I', if_forwarded, 0x260, count + 1)
    return dict(actualInputAddress=result['resumeAddress'], activeReplayRead=False,
        predictionsAreExecutedEvidence=False, originalAccountedInstructionCount=30,
        inspectedButRejectedInstructionCount=1, originalInstructions=instructions,
        expectedNativeInstructions=14501974064, expectedAPIDispatches=279, expectedBackendRecords=276,
        predictedNewAPI=predicted_call, preservedPriorAPIRecordsRequired=275,
        predictedBoundary=dict(status=6, statusName='CONTROL', address='0x14194df7c',
            bytes=REJECTED_CALL[1], stopTarget=hex(target), reason='Indirect target has no prepared operation/target entry',
            targetBytesAlreadyCaptured=True, targetInExistingWindow='0x1412df05f',
            targetInstructionNotExecuted=True, rejectedCallNotAccounted=True, rejectedCallReturnNotPushed=True),
        expectedRegisters=list(map(hex, final)), expectedFlags=hex(flags),
        lastDefinedFlagsFromOriginalStackADD=True, expectedXMM=incoming['xmm'],
        expectedStreamHex=expected_stream.hex(), streamAddress='0x141e7cc90',
        expectedStreamFlags=0x502, expectedBTRCF=1, expectedBTRZFUnchanged=True,
        finalStreamChangedStoreBytes=4, otherStreamBytesExpectedPreserved=252,
        additionalGuestStackChangesExceptSameValueAPIReturn=False,
        finalStackStartExpected='0x7000ff00', finalStackBytesExpected=256,
        priorPerformanceCounterStackBytesMustRelateToOwnNewCall29=True,
        finalRBX='0x1419b0ee0', terminalWindow3WillFollowRBX=True,
        fixedStreamWordLikelyNotCapturedAtPredictedStop=True,
        postBTRWordMustNotBeClaimedObservedWithoutActualRangeCoverage=True,
        TLSIndexAndVectorFromFrozenInitialization=True, TLSOwnerFromPriorOriginalStore=True,
        terminalTLSIndependentlyCaptured=False, smallOwnerLiveAtInputIndependentlyCaptured=False,
        smallOwnerFromPrior256ByteCaptureAndBoundedInterveningPaths=True,
        ownerVtableSlotFromPreservedImageNotIndependentTerminalSample=True,
        predictionDependsOnOriginalTLSAndVtableDataPersisting=True,
        forwardedDependency=dict(firstTarget=hex(target), wrapperBytes=''.join(code for _, code in FORWARDER),
            originalInstructions=3, ownerPlus8FromPriorSmallOwner=hex(descriptor),
            descriptorAddressAndVtableCurrentlyCaptured=True, descriptorVtable=hex(descriptor_vtable),
            descriptorSlotAddress=hex(descriptor_vtable + 200),
            descriptorSlotIndependentlyCaptured=False, descriptorSlotPreservedImageValue=hex(forwarded),
            possibleNextTargetIfLiveSlotMatchesPreservedImage=hex(forwarded),
            possibleNextTargetAlsoAbsent=str(forwarded - IMAGE_BASE) not in manifest['operations'],
            nextTargetHelperBytes=''.join(code for _, code in FORWARDED_HELPER),
            nextTargetHelperOriginalInstructions=5, nextTargetHelperCountCurrentlyCaptured=count,
            nextTargetHelperValueCurrentlyCaptured=value, nextTargetHelperOutputCurrentlyCaptured=0,
            expectedDescriptorHexIfBothRootsAdmittedAndOriginalPathExecutes=if_forwarded.hex(),
            predictedDescriptorWritesIfHelperExecutes=[dict(address=hex(descriptor + 0x240), bytes=4, value=value),
                                                       dict(address=hex(descriptor + 0x260), bytes=4, value=count + 1)],
            notExecutedOrAuthorizedAsNewRoot=True),
        guardedRootCandidates=[dict(address=hex(target), bytes=14, originalWindow='0x1412df05f',
            reason='Expected actually selected small-owner vtable entry, pending replay confirmation'),
            dict(address=hex(forwarded), bytes=27, originalWindow='0x1412df05f',
            reason='Original descriptor vtable slot dependency; live slot not independently captured')],
        pointerEvidenceSpans=[dict(kind='prior live small owner +8', address='0x141f1f4d8', bytes=8,
            hex=tiny[8:16].hex(), receiptSHA256=inputs['smallOwnerCaptureSHA256']),
            dict(kind='current live descriptor vtable pointer', address=hex(descriptor), bytes=8,
            hex=descriptor_bytes[:8].hex(), receiptSHA256=inputs['beforeSHA256']),
            dict(kind='preserved image small-owner vtable slot', address=hex(slot), bytes=8,
            hex=inputs['ownerVtableSlotImageHex'], preparedImageSHA256=inputs['preparedImageSHA256'], independentlyLiveSampled=False),
            dict(kind='preserved image descriptor vtable slot', address=hex(descriptor_vtable + 200), bytes=8,
            hex=inputs['descriptorVtableSlotImageHex'], preparedImageSHA256=inputs['preparedImageSHA256'], independentlyLiveSampled=False)],
        nextRequirement='If actual CONTROL confirms this target, admit only the newly reached guarded original entry root within the existing captured window',
        noRootsAdded=True, noCoverageOrBudgetIncrease=True, independentWindowsWholeProgramOracle=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    evidence = load_preparation()
    before, manifest, windows = evidence['before'], evidence['manifest'], evidence['model']['windows']
    assert sha(DECODER) == manifest['decoderSHA256']
    rows = encodings() + [(REJECTED_CALL[0], REJECTED_CALL[1], 'rejectedNotAccounted')] + [
        (address, code, 'unexecutedDependency') for address, code in FORWARDER + FORWARDED_HELPER]
    request = ''.join(code + '\n' for _, code, _ in rows)
    decoded_result = subprocess.run([str(DECODER), '--stream'], input=request, text=True,
                                    capture_output=True, check=True, timeout=10)
    decoded_rows = [json.loads(line)['operations'][0] for line in decoded_result.stdout.splitlines()]
    assert len(decoded_rows) == len(rows)
    decoded = {str(address): value for (address, _, _), value in zip(rows, decoded_rows)}
    flag_path = BASE / 'gta-pool-flag-startup-v1/receipt.json'; flag = read(flag_path)
    flag_report_path = BASE / 'pool-flag-return-investigation-v1.json'; flag_report = read(flag_report_path)
    batch_report_path = BASE / 'captured-batch-path-investigation-v1.json'; batch_report = read(batch_report_path)
    bts_report_path = BASE / 'memory-bts-progress-investigation-v1.json'; bts_report = read(bts_report_path)
    comparison_path = BASE / 'memory-btr-prefix-comparison-v1.json'; comparison = read(comparison_path)
    for directory, record in ((flag_path.parent, flag), (BASE, flag_report), (BASE, batch_report),
                              (BASE, bts_report), (BASE, comparison)):
        verify(directory, record)
    assert flag_report['captureReceiptSHA256'] == sha(flag_path)
    assert bts_report['captureReceiptSHA256'] == evidence['beforeSHA256']
    assert bts_report['previousReceiptSHA256'] == batch_report['captureReceiptSHA256']
    assert batch_report['previousReceiptSHA256'] == sha(flag_path)
    assert bts_report['findings']['originalInstructionsInBoundedActualPath'] == 60
    assert batch_report['findings']['originalInstructionsInActualPath'] == 74
    assert comparison['captureReceiptSHA256'] == evidence['beforeSHA256']
    prepared = BASE / 'gta-memory-btr-code-v1/prepared'
    tiny = tiny_window(flag['result'])
    with (prepared / 'PreparedImage.bin').open('rb') as image:
        image.seek(0x1b4b9f0 + 200); owner_slot = image.read(8)
        image.seek(0x1b4b1e0 + 200); descriptor_slot = image.read(8)
    entry = (prepared / 'PreparedEntry.c').read_text()
    target_text = re.search(r'const uint64_t jn_prepared_code_targets\[\]=\{(.*?)\};', entry, re.S)[1]
    targets = list(map(int, re.findall(r'UINT64_C\((\d+)\)', target_text)))
    assert len(targets) == len(set(targets)) == len(manifest['operations']) == 9053
    assert set(targets) == {IMAGE_BASE + int(address) for address in manifest['operations']}
    emitted = next((prepared / name).read_text() for name in manifest['translationUnits']
                   if 'prepared_194df7c: {' in (prepared / name).read_text())
    emitted = emitted.split('prepared_194df7c: {', 1)[1].split('\n}', 1)[0]
    frozen_sources = BASE / 'gta-memory-bts-startup-v1/sources'
    core, win32 = (frozen_sources / name for name in ('jsnow/Windows/PreparedPE.c', 'jsnow/Windows/PreparedWin32.c'))
    assert sha(core) == before['sourceSHA256']['jsnow/Windows/PreparedPE.c']
    assert sha(win32) == before['sourceSHA256']['jsnow/Windows/PreparedWin32.c']
    inputs = dict(decoded=decoded, priorSmallOwnerHex=tiny.hex(), ownerVtableSlotImageHex=owner_slot.hex(),
        descriptorVtableSlotImageHex=descriptor_slot.hex(), preparedCodeTargets=targets,
        priorOriginalTLSStore=flag_report['findings']['originalTLSStoreExpected'],
        tlsContract=dict(index=0, vector=0x71001000, data=0x71002000, owner=0x141f1f4d0),
        priorLockMetadataOrdinal=batch_report['findings']['lock17MetadataOrdinal'],
        priorCriticalSection=batch_report['findings']['actualCriticalSection'],
        runtimeCore=core.read_text(), runtimeWin32=win32.read_text(), emittedCall=emitted,
        smallOwnerCaptureSHA256=sha(flag_path), beforeSHA256=evidence['beforeSHA256'],
        preparedImageSHA256=manifest['binaryAssets']['PreparedImage.bin'])
    findings = establish(before, manifest, windows, inputs)
    rejected = []
    labels = ('wrongInputStreamWord', 'wrongInputRCX', 'wrongInputRSP', 'wrongInputFlags',
        'wrongBTRBit', 'wrongMagic', 'wrongUnlockTable', 'wrongLeaveAPI', 'wrongReturnWord',
        'wrongSavedRBX', 'wrongTLSIndex', 'wrongTLSOwnerStore', 'wrongOwnerVtable', 'wrongVtableSlot',
        'pretendTargetPrepared', 'wrongRejectedCallBytes', 'wrongDecoderOperand', 'wrongForwarderBytes',
        'wrongDescriptorVtable', 'wrongForwardedSlot')
    for label in labels:
        bad, changed, observed, model = copy.deepcopy(before), copy.deepcopy(manifest), copy.deepcopy(windows), copy.deepcopy(inputs)
        final = bad['result']['sliceSamples'][-1]
        if label == 'wrongInputStreamWord':
            window = bad['result']['terminalImageObservation']['windows'][3]['window']; raw = bytearray.fromhex(window['hex']); raw[24] ^= 1; window['hex'] = raw.hex()
        elif label in ('wrongInputRCX', 'wrongInputRSP'): final['registers'][1 if label == 'wrongInputRCX' else 4] = '0x0'
        elif label == 'wrongInputFlags': final['flags'] ^= 0x40
        elif label == 'wrongBTRBit': changed['operations'][str(0x17f8778)]['immediate'] = 14
        elif label == 'wrongMagic': changed['operations'][str(0x17f8780)]['immediate'] = 0
        elif label == 'wrongUnlockTable': changed['operations'][str(0x180a017)]['displacement'] += 1
        elif label == 'wrongLeaveAPI': changed['imports'][str(26035108)]['name'] = 'EnterCriticalSection'
        elif label in ('wrongReturnWord', 'wrongSavedRBX'):
            address = 0x7000ff38 if label == 'wrongReturnWord' else 0x7000ff48
            window = final['stackMemory']; raw = bytearray.fromhex(window['hex']); raw[address - int(window['address'], 16)] ^= 1; window['hex'] = raw.hex()
        elif label == 'wrongTLSIndex': changed['tls']['indexRVA'] += 4
        elif label == 'wrongTLSOwnerStore': model['priorOriginalTLSStore']['value'] = '0x0'
        elif label == 'wrongOwnerVtable': model['priorSmallOwnerHex'] = '00' * 8 + model['priorSmallOwnerHex'][16:]
        elif label == 'wrongVtableSlot': model['ownerVtableSlotImageHex'] = '00' * 8
        elif label == 'pretendTargetPrepared': model['preparedCodeTargets'].append(0x1412dfc20)
        elif label == 'wrongRejectedCallBytes': changed['operations'][str(REJECTED_CALL[0])]['bytes'] = 'ff90c0000000'
        elif label == 'wrongDecoderOperand': model['decoded'][str(0x17f8778)]['immediate'] = 14
        elif label == 'wrongForwarderBytes':
            window = next(w for w in observed if w['rva'] <= 0x12dfc20 < w['rva'] + len(bytes.fromhex(w['hex'])))
            raw = bytearray.fromhex(window['hex']); raw[0x12dfc20 - window['rva']] ^= 1; window['hex'] = raw.hex()
        elif label == 'wrongDescriptorVtable':
            window = bad['result']['terminalImageObservation']['windows'][4]['window']; window['hex'] = '00' * 8 + window['hex'][16:]
        else: model['descriptorVtableSlotImageHex'] = '00' * 8
        try: establish(bad, changed, observed, model)
        except AssertionError: rejected.append(label)
        else: raise AssertionError('Altered BTR prediction evidence accepted: ' + label)
    sources = {str(Path(__file__).resolve().relative_to(ROOT)): sha(__file__)}
    for module in tuple(sys.modules.values()):
        path = getattr(module, '__file__', None)
        if path and Path(path).resolve().parent == ROOT / 'Scripts':
            resolved = Path(path).resolve(); sources[str(resolved.relative_to(ROOT))] = sha(resolved)
    output = dict(status='BOUNDED_POST_BTR_ORIGINAL_UNLOCK_AND_INDIRECT_TARGET_GAP_PREDICTED_NOT_EXECUTED',
        priorCaptureReceiptSHA256=evidence['beforeSHA256'], preparationReceiptSHA256=evidence['recipeSHA256'],
        manifestSHA256=evidence['manifestSHA256'], memoryBTRQualificationSHA256=evidence['qualificationSHA256'],
        qualifiedPreparationProof=evidence['proof'], qualifiedPrefixComparisonSHA256=sha(comparison_path),
        priorSmallOwnerInspectionSHA256=sha(flag_report_path), priorActualBatchInspectionSHA256=sha(batch_report_path),
        priorActualBTSInspectionSHA256=sha(bts_report_path), decoderSHA256=sha(DECODER),
        decoderExecutedOnBytesOnly=True, decoderGuestCodeExecuted=False,
        decodedOriginalOperations={str(address): decoded[str(address)] for address, _, _ in rows},
        frozenRuntimeSourcesSHA256={str(path.relative_to(frozen_sources)): sha(path) for path in (core, win32)},
        findings=findings, alteredEvidenceRejected=rejected, sourceSHA256=sources,
        activeReplayReceiptRead=False, nativeGuestExecutionPerformed=False, runtimeChanged=False,
        compilerChanged=False, rawEvidenceModified=False, originalGamePatched=False,
        startupComplete=False, graphicsInitialized=False, gameFrameProduced=False,
        gameplayQualified=False, phoneUsed=False, fps120Qualified=False,
        phone10PercentQualified=False, fiveHourHeatQualified=False)
    args.output.resolve().relative_to(ROOT / 'Reports/local')
    with args.output.open('x') as destination: destination.write(json.dumps(output, indent=2) + '\n')
    print(json.dumps(dict(status=output['status'], predictedInstructions=30, APIs=1,
        predictedBoundary=findings['predictedBoundary'], rejected=len(rejected))))


if __name__ == '__main__': main()
