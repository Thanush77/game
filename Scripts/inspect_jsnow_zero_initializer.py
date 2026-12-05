#!/usr/bin/env python3
"""Check the actual original three-word initializer and its immediate caller.

This is a bounded dataflow/trace consistency check, not a Windows execution
oracle. It does not inject state, execute a substitute routine or patch GTA.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
from compare_jsnow_vm_progress import compare_prefix
from inspect_jsnow_initializer_images import decode_prefix
from replay_jsnow_zero_initializer import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
def read(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def word(view, address):
    raw = bytes.fromhex(view['hex'])
    offset = address - int(view['address'], 16)
    assert view['readable'] and len(raw) == view['bytes'] and 0 <= offset <= len(raw) - 8
    return struct.unpack_from('<Q', raw, offset)[0]


def establish(baseline, before, after, manifest):
    prefix = compare_prefix(baseline, before, after, manifest)
    a, b = before['result'], after['result']
    assert a['status'] == 10 and a['resumeAddress'] == a['stopTarget'] == '0x1407d7380'
    assert b['status'] == 10 and b['resumeAddress'] == b['stopTarget'] == '0x1412ddf9c'
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    assert b['nativeInstructions'] - a['nativeInstructions'] == 17
    assert b['apiCalls'] == a['apiCalls'] and len(b['apiTrace']) == 235
    assert a['virtualMemoryAtStop'] == b['virtualMemoryAtStop']
    incoming, final = a['sliceSamples'][-1], b['sliceSamples'][-1]
    registers = [int(v, 16) for v in incoming['registers']]
    assert registers[1] == 0x141f19168 and registers[3] == 0x301d210000
    assert word(incoming['stackMemory'], registers[4]) == 0x1400010d5
    # Six initializer instructions, then the eleven-instruction caller path to
    # the next uncovered call. The earlier constructor set bit 1 in this same
    # shared initialization flag word; that prior word was not directly sampled.
    path = [(0x7d7380, '33c0'), (0x7d7382, '488901'), (0x7d7385, '48894108'),
            (0x7d7389, '48894110'), (0x7d738d, '488bc1'), (0x7d7390, 'c3'),
            (0x10d5, '8b05e5a3f101'), (0x10db, '48891d8680f101'),
            (0x10e2, 'bd00200000'), (0x10e7, 'a804'), (0x10e9, '752f'),
            (0x10eb, '83c804'), (0x10ee, '488d0ddba3f101'),
            (0x10f5, '41b800000010'), (0x10fb, '8bd5'),
            (0x10fd, '8905bda3f101'), (0x1103, 'e894ce2d01')]
    assert len(path) == 17
    for rva, data in path:
        op = manifest['operations'][str(rva)]
        assert op['bytes'] == op['guardExpectedBytes'] == data
        assert op.get('control') != 'unsupported'
    call = manifest['operations'][str(0x1103)]
    assert call['callTarget'] == 0x12ddf9c and call['control'] == 'call'
    earlier = manifest['operations'][str(0x107c)]
    earlier_store = manifest['operations'][str(0x1091)]
    current_load = manifest['operations'][str(0x10d5)]
    assert earlier['bytes'] == earlier['guardExpectedBytes'] == '83c801'
    assert earlier_store['bytes'] == earlier_store['guardExpectedBytes'] == '890529a4f101'
    assert 0x140001091 + earlier_store['length'] + earlier_store['displacement'] == 0x141f1b4c0
    assert 0x1400010d5 + current_load['length'] + current_load['displacement'] == 0x141f1b4c0
    expected = registers[:]
    expected[0], expected[1], expected[2] = 1 | 4, 0x141f1b4d0, 8192
    expected[5], expected[8] = 8192, 0x10000000
    # RET pops the previous return, CALL pushes its new return at the same SP.
    assert [int(v, 16) for v in final['registers']] == expected
    assert final['flags'] & 0x8c5 == 4  # OR result 5 has even parity.
    assert final['xmm'] == incoming['xmm']
    assert word(final['stackMemory'], registers[4]) == 0x140001108
    terminal = b['terminalImageObservation']
    assert terminal['cpuResultAndSnapshotUnchanged'] and len(terminal['windows']) == 7
    view = terminal['windows'][6]
    assert view['requestAdmitted']
    view = view['window']
    assert view['address'] == '0x141f19168' and view['readable'] and view['bytes'] == 24
    assert bytes.fromhex(view['hex']) == struct.pack('<QQQ', registers[3], 0, 0)
    assert terminal['windows'][0] == terminal['windows'][1]
    code = terminal['windows'][0]
    assert code['requestAdmitted'] and code['window']['readable']
    assert code['window']['address'] == b['resumeAddress'] and code['window']['bytes'] == 4096
    return dict(prefix=prefix, nativeBudgetDelta=17, apiDispatchDelta=0,
        path=[dict(address=hex(0x140000000 + rva), bytes=data) for rva, data in path],
        immediateCallerReturn='0x1400010d5', nextSavedReturn='0x140001108',
        objectWords=[hex(registers[3]), '0x0', '0x0'],
        allFinalGeneralRegistersChecked=True, definedArithmeticFlagsChecked=True,
        xmmUnchanged=True, priorVirtualMemoryUnchanged=True,
        callerInitialFlagWordConsistentWith=1, earlierInitializationBitSet='0x14000107c',
        earlierSharedFlagStore='0x140001091', sharedFlagAddress='0x141f1b4c0',
        directPreInitializerFlagObservation=False, allInterveningMemoryWritesProven=False,
        independentInstructionTraceRecorded=False, windowsExecutionOracle=False,
        nextActualStop=b['resumeAddress'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    after = read(args.capture)
    before_path = BASE / 'gta-vm-forwarder-startup-v1/receipt.json'
    before = read(before_path)
    baseline_path = BASE / 'gta-cpuid-startup-v1/receipt.json'
    baseline = read(baseline_path)
    prepared = BASE / 'gta-zero-initializer-code-v1'
    recipe = read(prepared / 'receipt.json')
    manifest = read(prepared / 'prepared/manifest.json')
    assert after['status'] == 'ORIGINAL_GTA_ZERO_INITIALIZER_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert not after.get('failure')
    assert after['previousStartupReceiptSHA256'] == sha(before_path)
    assert after['preparedReceiptSHA256'] == sha(prepared / 'receipt.json')
    assert after['manifestSHA256'] == sha(prepared / 'prepared/manifest.json')
    assert read(args.capture.parent / 'reentry.stdout') == after['result']
    for folder, receipt in ((args.capture.parent, after), (before_path.parent, before), (prepared, recipe)):
        verify(folder, receipt)
    original = Path(after['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == after['gameSHA256']
    findings = establish(baseline, before, after, manifest)
    rejected = []
    for label in ('wrongInstructionCount', 'changedEarlierAPI', 'wrongRegister', 'wrongDefinedFlag',
                  'changedXMM', 'wrongReturn', 'wrongObjectPointer', 'unclearedSecondWord',
                  'unclearedThirdWord', 'changedEarlierAllocation', 'changedNextAddress',
                  'mutableObservation'):
        bad = copy.deepcopy(after)
        result, final = bad['result'], bad['result']['sliceSamples'][-1]
        if label == 'wrongInstructionCount': result['nativeInstructions'] += 1
        elif label == 'changedEarlierAPI': result['apiTrace'][234]['raxAfter'] = '0x0'
        elif label == 'wrongRegister': final['registers'][8] = '0x0'
        elif label == 'wrongDefinedFlag': final['flags'] ^= 1
        elif label == 'changedXMM': final['xmm'][0] = '01' + '00' * 15
        elif label == 'wrongReturn':
            v = final['stackMemory']; raw = bytearray.fromhex(v['hex'])
            raw[0x7000fef8 - int(v['address'], 16)] ^= 1; v['hex'] = raw.hex()
        elif label in ('wrongObjectPointer', 'unclearedSecondWord', 'unclearedThirdWord'):
            v = result['terminalImageObservation']['windows'][6]['window']
            raw = bytearray.fromhex(v['hex'])
            raw[{'wrongObjectPointer': 0, 'unclearedSecondWord': 8, 'unclearedThirdWord': 16}[label]] ^= 1
            v['hex'] = raw.hex()
        elif label == 'changedEarlierAllocation':
            result['virtualMemoryAtStop']['observedAllocations'][1]['queries'][1]['protection'] = 4
        elif label == 'changedNextAddress': result['resumeAddress'] = '0x0'
        else: result['terminalImageObservation']['cpuResultAndSnapshotUnchanged'] = False
        try: establish(baseline, before, bad, manifest)
        except AssertionError: rejected.append(label)
        else: raise AssertionError('Altered evidence admitted: ' + label)
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder) == manifest['decoderSHA256']
    window = after['result']['terminalImageObservation']['windows'][0]['window']
    decoded = decode_prefix(decoder, int(window['address'], 16), bytes.fromhex(window['hex']))
    report = dict(status='ACTUAL_GTA_ZERO_INITIALIZER_AND_CALLER_STATE_VERIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(args.capture), previousReceiptSHA256=sha(before_path),
        preparationReceiptSHA256=sha(prepared / 'receipt.json'), findings=findings,
        nextCapturedInstructions=decoded, alteredEvidenceRejected=rejected,
        rawEvidenceModified=False, originalGamePatched=False, runtimeChanged=False,
        startupComplete=False, graphicsInitialized=False, gameFrameProduced=False,
        gameplayQualified=False, phoneUsed=False, fps120Qualified=False,
        phone10PercentQualified=False, fiveHourHeatQualified=False,
        sourceSHA256={**after['sourceSHA256'], str(Path(__file__).resolve().relative_to(ROOT)): sha(Path(__file__).resolve())})
    frozen = BASE / 'zero-initializer-analysis-before-v2'
    rejected_analysis = read(frozen / 'manifest.json')
    assert rejected_analysis['captureReceiptSHA256'] == sha(args.capture)
    for name, digest in rejected_analysis['filesSHA256'].items(): assert sha(frozen / name) == digest
    report['earlierDiagnosticAssumptionFailureRetained'] = rejected_analysis
    report['earlierDiagnosticManifestSHA256'] = sha(frozen / 'manifest.json')
    with args.output.open('x') as f: f.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], **{k: findings[k] for k in
        ('nativeBudgetDelta', 'apiDispatchDelta', 'nextActualStop')})))


if __name__ == '__main__': main()
