#!/usr/bin/env python3
"""Check the captured original GTA command-line-to-environment transition.

This is offline analysis of sealed runs, not a new execution or a Windows oracle.
Only the recorded QPC word may vary in the shared final stack. Earlier clock
locals were overwritten by real saves and must not be normalized as clock data.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from analyze_jsnow_spin_transition import lookup_prefix

ROOT = Path(__file__).resolve().parents[1]
IMAGE_BASE = 0x140000000


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def memory(snapshot):
    assert snapshot['readable']
    raw = bytes.fromhex(snapshot['hex'])
    assert len(raw) == snapshot['bytes']
    address = int(snapshot['address'], 16)
    return dict(enumerate(raw, address))


def qword(snapshot, address):
    data = memory(snapshot)
    return int.from_bytes(bytes(data[address + i] for i in range(8)), 'little')


def subtract_flags(old, left, right):
    result = (left - right) & ((1 << 64) - 1)
    flags = old & ~0x8d5
    flags |= int(left < right)
    flags |= int((result & 255).bit_count() % 2 == 0) << 2
    flags |= int(bool((left ^ right ^ result) & 16)) << 4
    flags |= int(result == 0) << 6
    flags |= (result >> 63) << 7
    flags |= int(bool((left ^ right) & (left ^ result) & (1 << 63))) << 11
    return flags


def analyze(before, after, manifest):
    a, b = before['result'], after['result']
    assert after['status'] == 'LOCAL_GTA_COMMAND_LINE_BOUNDARY_PASSED_NOT_GAMEPLAY'
    assert after['stage'] == 'complete' and not after.get('failure')
    assert before['gameSHA256'] == after['gameSHA256'] == manifest['inputSHA256']
    assert after['ownerRawCommandLine'] == 'GTA5.exe'
    assert after['ownerSelectedExtraArguments'] == []
    assert after['originalEntryRestarted'] and after['liveByteGuardsRequired']
    assert not after['originalGuestInstructionsSkipped'] and not after['guestCheckpointRestored']
    assert not after['originalGamePatched']
    assert after['instructionCeiling'] == before['instructionCeiling'] == 18000000000
    assert after['nativeWallSeconds'] == before['nativeWallSeconds'] == 1485
    assert after['processDeadlineSeconds'] == before['processDeadlineSeconds'] == 1500
    assert a['status'] == b['status'] == 9
    assert a['missingFunction'] == 'GetCommandLineA' and a['resumeAddress'] == '0x1417f7e33'
    assert b['missingFunction'] == 'GetEnvironmentStringsW' and b['missingLibrary'] == 'kernel32.dll'
    assert b['resumeAddress'] == b['stopAddress'] == '0x141809555'
    assert b['stopTarget'] == '0x7fff00001018'
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated']
    assert not b['observationWallLimitReached']
    assert a['targetInstructions'] == b['targetInstructions'] == 14500559494
    assert a['followupInstructionLimit'] == b['followupInstructionLimit'] == 100000
    assert a['sliceSamples'][:-1] == b['sliceSamples'][:-1]
    arithmetic = [lookup_prefix(r, manifest['operations']) for r in [before, after]]

    allowed = {26: {'outputAfter'}, 27: {'raxBefore'}, 29: {'outputAfter'},
               31: {'raxAfter'}, 32: {'raxBefore', 'raxAfter'}, 33: {'raxBefore'}}
    assert len(a['apiTrace']) == 94 and len(b['apiTrace']) == 95
    for old, new in zip(a['apiTrace'], b['apiTrace'][:94]):
        number = old['call']
        assert number == new['call']
        changed = {k for k in old.keys() | new.keys() if old.get(k) != new.get(k)}
        assert changed <= allowed.get(number, {'raxBefore'} if 35 <= number <= 62 else set())
        if 'outputAfter' in changed:
            assert {k: v for k, v in old['outputAfter'].items() if k != 'hex'} == {
                k: v for k, v in new['outputAfter'].items() if k != 'hex'}
    call = b['apiTrace'][-1]
    assert call['call'] == 95 and call['function'] == 'GetCommandLineA'
    assert call['library'] == 'kernel32.dll' and call['ip'] == a['resumeAddress']
    assert call['target'] == a['stopTarget'] and call['handled'] == 1
    assert call['raxBefore'] == '0x0' and call['raxAfter'] == '0x72000800'
    assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
    assert call['lastErrorBefore'] == call['lastErrorAfter'] == 0
    # This zero-parameter API's observer register slots are not real arguments.
    assert call['outputAfter']['bytes'] == 0

    route = [(0x1417f7e33, 'ff1533c60d00'), (0x1417f7e39, '488905a0527901'),
             (0x1417f7e40, 'e8f7160100'), (0x14180953c, '488bc4'),
             (0x14180953f, '48895808'), (0x141809543, '48896810'),
             (0x141809547, '48897018'), (0x14180954b, '48897820'),
             (0x14180954f, '4156'), (0x141809551, '4883ec40'),
             (0x141809555, 'ff15d9ab0c00')]
    for address, code in route:
        op = manifest['operations'][str(address - IMAGE_BASE)]
        assert op['allowed'] and op['bytes'] == op['guardExpectedBytes'] == code
        assert op['length'] == len(bytes.fromhex(code))
    assert manifest['operations'][str(0x17f7e40)]['callTarget'] == 0x180953c
    captured = b['finalCodeObservation']['imageProbes'][-1]
    assert captured['address'] == b['resumeAddress'] and captured['readable']
    assert captured['bytes'] == 32 and bytes.fromhex(captured['hex']).startswith(bytes.fromhex(route[-1][1]))

    old, new = a['sliceSamples'][-1], b['sliceSamples'][-1]
    registers = list(map(lambda value: int(value, 16), old['registers']))
    assert registers[0] == 0 and registers[4] == 0x7000ff98
    assert call['stackPointer'] == old['registers'][4]
    registers[4] += 8  # the handled command-line API returns to its actual caller
    registers[0] = 0x72000800
    registers[4] -= 8  # CALL environment helper
    helper_rsp = registers[4]
    registers[0] = helper_rsp
    writes = {helper_rsp: 0x1417f7e45}
    for offset, register in [(8, 3), (16, 5), (24, 6), (32, 7)]:
        writes[helper_rsp + offset] = registers[register]
    registers[4] -= 8  # PUSH R14
    writes[registers[4]] = registers[14]
    flags = subtract_flags(old['flags'], registers[4], 0x40)
    registers[4] -= 0x40
    registers[4] -= 8  # the rejected GetEnvironmentStringsW import's return token
    writes[registers[4]] = 0x14180955b
    assert registers == list(map(lambda value: int(value, 16), new['registers']))
    assert flags == new['flags'] == b['finalCodeObservation']['flags']
    assert old['xmm'] == new['xmm'] and new['ip'] == b['resumeAddress']
    assert b['finalCodeObservation']['stackMemory'] == new['stackMemory']
    for address, value in writes.items():
        assert qword(new['stackMemory'], address) == value

    stacks = [memory(r['sliceSamples'][-1]['stackMemory']) for r in [a, b]]
    for result, stack in zip([a, b], stacks):
        qpc = result['apiTrace'][28]
        assert qpc['call'] == 29 and qpc['function'] == 'QueryPerformanceCounter'
        address = int(qpc['arguments'][0], 16)
        assert address == 0x7000ffc0
        output = memory(qpc['outputAfter'])
        assert len(output) == 8 and all(stack[k] == v for k, v in output.items())
        for k in output:
            stack[k] = 0
    shared = set(stacks[0]) & set(stacks[1])
    expected = dict(stacks[0])
    for address, value in writes.items():
        expected.update(enumerate(value.to_bytes(8, 'little'), address))
    assert all(expected[k] == stacks[1][k] for k in shared)
    assert b['nativeInstructions'] - a['nativeInstructions'] == 10
    assert b['apiCalls'] - a['apiCalls'] == 1
    return dict(status='ACTUAL_COMMAND_LINE_RETURN_AND_ENVIRONMENT_CALL_TRANSITION_VERIFIED_NOT_GAMEPLAY',
                backendPrefixRecordsCompared=94, priorRepresentativeStatesMatched=len(a['sliceSamples']) - 1,
                clockAndLookupArithmetic=arithmetic, nativeBudgetDelta=10, apiDispatchDelta=1,
                originalCommandLineCall=call, observerRegisterSlotsAreAPIArguments=False,
                commandLineBytesCapturedDuringGTA=False, commandLineGlobalStoreDirectlyObserved=False,
                commandLineBytesQualifiedInSeparateFixtures=True, finalGPRAndXMMAndDefinedFlagsExplained=True,
                sharedFinalStackBytesCompared=len(shared), survivingQPCBytesConditioned=8,
                expectedStackWrites={hex(k): hex(v) for k, v in writes.items()},
                finalAddress=b['resumeAddress'], nextMissingFunction=b['missingFunction'],
                nextCodeBytes=captured['hex'], preparedInstructionSequence=[hex(a) for a, _ in route],
                completeRegisterMemoryEquivalenceToWindowsProven=False, independentWindowsOracle=False,
                startupComplete=False, graphicsInitialized=False, gameplayQualified=False, phoneUsed=False,
                fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['before', 'capture', 'checks', 'prepared', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    before, after, checks = [read(p) for p in [args.before, args.capture, args.checks]]
    assert after['previousRawStartupReceiptSHA256'] == sha(args.before)
    assert after['commandLineQualificationSHA256'] == sha(args.checks)
    prior_analysis = args.before.parent.parent / 'file-type-transition-v1.json'
    verified = read(prior_analysis)
    assert after['previousVerifiedAnalysisSHA256'] == sha(prior_analysis)
    assert verified['rawCaptureReceiptSHA256'] == sha(args.before)
    assert verified['status'] == 'SEALED_LOCAL_GTA_FILE_TYPE_BOUNDARY_PASSED_NOT_GAMEPLAY'
    assert checks['status'] == 'OWNER_SELECTED_RAW_ASCII_COMMAND_LINE_QUALIFIED_NOT_GAMEPLAY'
    for path, report in [(args.before, before), (args.capture, after), (args.checks, checks)]:
        for name, digest in report['artifactSHA256'].items():
            assert sha(path.parent / name) == digest, name
    for name, digest in after['sourceSHA256'].items():
        assert sha(ROOT / name) == digest, name
    assert read(args.capture.parent / 'reentry.stdout') == after['result']
    manifest_path = args.prepared / 'manifest.json'
    assert sha(manifest_path) == after['manifestSHA256']
    original = Path(after['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == after['gameSHA256']
    report = analyze(before, after, read(manifest_path))
    rejected = []
    for name in ['returnedPointer', 'finalFlags', 'returnToken', 'survivingClockWord', 'skippedInstructions']:
        changed = copy.deepcopy(after)
        if name == 'returnedPointer':
            changed['result']['apiTrace'][-1]['raxAfter'] = '0x72000080'
        elif name == 'finalFlags':
            changed['result']['sliceSamples'][-1]['flags'] ^= 4
        elif name in ['returnToken', 'survivingClockWord']:
            address = 0x7000ff98 if name == 'returnToken' else 0x7000ffc0
            for stack in [changed['result']['sliceSamples'][-1]['stackMemory'],
                          changed['result']['finalCodeObservation']['stackMemory']]:
                raw = bytearray.fromhex(stack['hex'])
                raw[address - int(stack['address'], 16)] ^= 1
                stack['hex'] = raw.hex()
        else:
            changed['originalGuestInstructionsSkipped'] = 1
        try:
            analyze(before, changed, read(manifest_path))
        except AssertionError:
            rejected.append(name)
        else:
            raise AssertionError('Changed evidence accepted: ' + name)
    report.update(beforeReceiptSHA256=sha(args.before), completedCaptureReceiptSHA256=sha(args.capture),
                  qualificationReceiptSHA256=sha(args.checks), manifestSHA256=sha(manifest_path),
                  sourceSHA256={str(p.relative_to(ROOT)): sha(p) for p in [
                      Path(__file__), ROOT / 'Scripts/analyze_jsnow_spin_transition.py',
                      ROOT / 'Scripts/analyze_jsnow_callback_transition.py']},
                  nativeElapsedSeconds=after['reentryElapsedSeconds'], rawEvidenceModified=False,
                  changedEvidenceRejected=rejected, secondaryAnalysisOnly=True)
    with args.output.open('x') as stream:
        stream.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in [
        'status', 'nativeBudgetDelta', 'apiDispatchDelta', 'nextMissingFunction', 'changedEvidenceRejected']}))


if __name__ == '__main__':
    main()
