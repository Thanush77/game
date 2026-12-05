#!/usr/bin/env python3
"""Verify the actual second allocation/protection, prior trace and next stop."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
from compare_jsnow_consumer_progress import compare_prefix
from inspect_jsnow_consumer_arithmetic import establish as consumer_state
from inspect_jsnow_initializer_images import decode_prefix

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
def read(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def establish(baseline, before, after, manifest):
    prefix = compare_prefix(baseline, before, after, manifest)
    a, b = before['result'], after['result']
    assert a['status'] == 10 and a['resumeAddress'] == '0x1412e9a1c'
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    assert b['nativeInstructions'] > a['nativeInstructions'] and b['apiCalls'] > a['apiCalls']
    alloc, protect = b['apiTrace'][233:235]
    for number, call, name, ip in ((234, alloc, 'VirtualAlloc', '0x1412e9c6b'),
                                   (235, protect, 'VirtualProtect', '0x1412e9c8d')):
        assert call['call'] == number and call['function'] == name and call['ip'] == ip
        assert call['handled'] == 1 and call['library'] == 'kernel32.dll'
        assert call['lastErrorBefore'] == call['lastErrorAfter'] == 0
        op = manifest['operations'][str(int(ip, 16) - 0x140000000)]
        assert op['bytes'] == op['guardExpectedBytes'] and manifest['imports'][str(op['importSlot'])]['name'] == name
    assert alloc['arguments'] == ['0x0', '0x801000', '0x3000', '0x4']
    address = int(alloc['raxAfter'], 16)
    first = a['virtualMemoryAtStop']['observedAllocations'][0]
    expected = (int(first['address'], 16) + first['requestedBytes'] + 65535) & ~65535
    assert address == expected == 0x301d210000
    assert protect['arguments'][:3] == [hex(address + 0x800000), '0x1000', '0x1']
    assert protect['raxAfter'] == '0x1'
    old = protect['outputAfter']
    assert old == dict(address=protect['arguments'][3], bytes=4, readable=True, hex='04000000')
    vm = b['virtualMemoryAtStop']['observedAllocations']
    assert len(vm) == 2 and vm[0] == first
    second = vm[1]
    assert second['call'] == 234 and second['address'] == hex(address) and second['requestedBytes'] == 0x801000
    assert second['queries'] == [dict(valid=True, base=hex(address), allocation=hex(address), bytes=0x800000,
        initial=4, state=0x1000, protection=4, type=0x20000),
        dict(valid=True, base=hex(address + 0x800000), allocation=hex(address), bytes=4096,
             initial=4, state=0x1000, protection=1, type=0x20000)]
    for sample, offset, readable in zip(second['sampleWindows'], (0, 0x800000 - 32, 0x800000), (True, True, False), strict=True):
        assert sample['address'] == hex(address + offset) and sample['bytes'] == 32 and sample['readable'] == readable
        assert sample['hex'] == ('00' * 32 if readable else '')
    assert b['terminalImageObservation']['cpuResultAndSnapshotUnchanged']
    return dict(prefix=prefix, actualAllocation=alloc, actualProtection=protect,
                secondAllocationAtStop=second, firstAllocationUnchanged=True,
                terminalSamplesAreInitialContentOracle=False, windowsExecutionOracle=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    after = read(a.capture)
    before_path = BASE / 'gta-consumer-arithmetic-startup-v1/receipt.json'
    before = read(before_path)
    baseline_path = BASE / 'gta-cpuid-startup-v1/receipt.json'
    baseline = read(baseline_path)
    prepared = BASE / 'gta-vm-forwarder-code-v2'
    recipe = read(prepared / 'receipt.json')
    manifest = read(prepared / 'prepared/manifest.json')
    assert after['status'] == 'INCOMPLETE' and after['failure'] == "KeyError: 'finishedUTC'"
    assert read(a.capture.parent / 'reentry.stdout') == after['result']
    assert after['previousStartupReceiptSHA256'] == sha(before_path)
    assert after['preparedReceiptSHA256'] == sha(prepared / 'receipt.json')
    assert after['manifestSHA256'] == recipe['manifestSHA256'] == sha(prepared / 'prepared/manifest.json')
    frozen = BASE / 'vm-forwarder-driver-before-v2'
    frozen_manifest = read(frozen / 'manifest.json')
    assert frozen_manifest['captureReceiptSHA256'] == sha(a.capture)
    driver = 'Scripts/replay_jsnow_vm_forwarder.py'
    assert list(frozen_manifest['filesSHA256']) == [driver]
    resolutions = []
    for folder, record in ((a.capture.parent, after), (prepared, recipe)):
        for n, d in record['artifactSHA256'].items(): assert sha(folder / n) == d, n
        for n, d in record['sourceSHA256'].items():
            source = frozen / n if n == driver else ROOT / n
            assert sha(source) == d, n
            if n == driver:
                assert d == frozen_manifest['filesSHA256'][driver]
                assert sha(folder / 'sources' / n) == d
                resolutions.append(dict(source=n, historicalSHA256=d, currentSHA256=sha(ROOT / n),
                                        reason='Post-native reporting timestamp set before comparison'))
    assert sha(Path(after['localInputBinding']['files'][0]['localPreparationFile'])) == after['gameSHA256']
    findings = establish(baseline, before, after, manifest)
    old_consumer = consumer_state(read(BASE / 'gta-vm-wrapper-startup-v1/receipt.json'), after, manifest)
    rejected = []
    for label in ('wrongSize', 'falseAllocation', 'wrongGuardAddress', 'falseProtection', 'wrongOldProtection',
                  'wrongQuery', 'readableGuard', 'wrongSample', 'changedFirstAllocation', 'changedLatePointer'):
        bad = copy.deepcopy(after)
        trace, vm = bad['result']['apiTrace'], bad['result']['virtualMemoryAtStop']['observedAllocations']
        if label == 'wrongSize': trace[233]['arguments'][1] = '0x1000'
        elif label == 'falseAllocation': trace[233]['raxAfter'] = '0x0'
        elif label == 'wrongGuardAddress': trace[234]['arguments'][0] = '0x301d210000'
        elif label == 'falseProtection': trace[234]['raxAfter'] = '0x0'
        elif label == 'wrongOldProtection': trace[234]['outputAfter']['hex'] = '01000000'
        elif label == 'wrongQuery': vm[1]['queries'][0]['bytes'] = 4096
        elif label == 'readableGuard': vm[1]['sampleWindows'][2]['readable'] = True
        elif label == 'wrongSample': vm[1]['sampleWindows'][0]['hex'] = '01' + '00' * 31
        elif label == 'changedFirstAllocation': vm[0]['sampleWindows'][0]['hex'] = '00' * 32
        else: trace[231]['arguments'][0] = '0x0'
        try: establish(baseline, before, bad, manifest)
        except AssertionError: rejected.append(label)
        else: raise AssertionError('Altered evidence admitted: ' + label)
    result, state = after['result'], after['result']['sliceSamples'][-1]
    w = result['terminalImageObservation']['windows'][0]
    assert w['requestAdmitted'] and w['window']['readable'] and w['window']['address'] == result['resumeAddress']
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder) == manifest['decoderSHA256']
    code = bytes.fromhex(w['window']['hex'])
    instructions = decode_prefix(decoder, int(w['window']['address'], 16), code)
    stack = state['stackMemory']
    offset = int(state['registers'][4], 16) - int(stack['address'], 16)
    assert stack['readable'] and 0 <= offset <= stack['bytes'] - 8
    return_address, = struct.unpack_from('<Q', bytes.fromhex(stack['hex']), offset)
    report = dict(status='ACTUAL_GTA_SECOND_VM_ALLOCATION_AND_PRIOR_CONSUMER_STATE_VERIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(a.capture), previousReceiptSHA256=sha(before_path),
        findings=findings, earlierConsumerState=old_consumer, alteredEvidenceRejected=rejected,
        rawPostRunReportingFailureRetained=after['failure'], historicalSourceResolutions=resolutions,
        driverBeforeManifestSHA256=sha(frozen / 'manifest.json'),
        sourceSHA256={**{n: sha(ROOT / n) for n in after['sourceSHA256']},
                      'Scripts/inspect_jsnow_vm_forwarder.py': sha(Path(__file__).resolve())},
        nativeBudgetDelta=result['nativeInstructions'] - before['result']['nativeInstructions'],
        apiDispatchDelta=result['apiCalls'] - before['result']['apiCalls'],
        nextStatus=result['status'], nextAddress=result['resumeAddress'], nextTarget=result['stopTarget'],
        nextCapturedInstructions=instructions, nextCapturedPrefixHex=code[:17].hex(),
        actualReturnAddress=hex(return_address), actualIncomingRegisters=state['registers'],
        startupComplete=False, graphicsInitialized=False, gameFrameProduced=False, gameplayQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    with a.output.open('x') as f: f.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('status', 'nativeBudgetDelta', 'apiDispatchDelta', 'nextAddress')}))


if __name__ == '__main__': main()
