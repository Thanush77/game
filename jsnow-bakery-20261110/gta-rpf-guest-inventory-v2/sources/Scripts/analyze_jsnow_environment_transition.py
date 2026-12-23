#!/usr/bin/env python3
"""Check original GTA's captured nonempty environment scan and conversion query.

The expected path is conditional on the actual captured environment/stop.
This checks consistency of a bounded trace, not complete Windows equivalence.
It supplies no guest state and never replays GTA.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from analyze_jsnow_command_line_transition import memory, qword
from analyze_jsnow_spin_transition import lookup_prefix

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def analyze(before, after, manifest):
    assert before['status'] == 'LOCAL_GTA_COMMAND_LINE_BOUNDARY_PASSED_NOT_GAMEPLAY'
    assert after['status'] == 'LOCAL_GTA_ENVIRONMENT_BOUNDARY_PASSED_NOT_GAMEPLAY'
    assert after['stage'] == 'complete' and not after.get('failure')
    assert before['gameSHA256'] == after['gameSHA256'] == manifest['inputSHA256']
    assert after['originalEntryRestarted'] and after['liveByteGuardsRequired']
    assert not after['originalGuestInstructionsSkipped'] and not after['guestCheckpointRestored']
    assert not after['originalGamePatched']
    assert after['instructionCeiling'] == before['instructionCeiling'] == 18000000000
    assert after['nativeWallSeconds'] == before['nativeWallSeconds'] == 1485
    assert after['processDeadlineSeconds'] == before['processDeadlineSeconds'] == 1500
    a, b = before['result'], after['result']
    assert a['status'] == b['status'] == 9
    assert a['resumeAddress'] == '0x141809555' and a['missingFunction'] == 'GetEnvironmentStringsW'
    assert b['resumeAddress'] == b['stopAddress'] == '0x1418095ac'
    assert b['missingFunction'] == 'WideCharToMultiByte' and b['missingLibrary'] == 'kernel32.dll'
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    assert a['sliceSamples'][:-1] == b['sliceSamples'][:-1]
    assert len(a['apiTrace']) == 95 and len(b['apiTrace']) == 96
    arithmetic = [lookup_prefix(r, manifest['operations']) for r in [before, after]]
    permitted = {26: {'outputAfter'}, 27: {'raxBefore'}, 29: {'outputAfter'}, 31: {'raxAfter'},
                 32: {'raxBefore', 'raxAfter'}, 33: {'raxBefore'}}
    for x, y in zip(a['apiTrace'], b['apiTrace'][:95]):
        number = x['call']
        assert number == y['call']
        fields = {k for k in x.keys() | y.keys() if x.get(k) != y.get(k)}
        if number == 95:
            assert fields <= {'stackArgumentSlots'}
            assert x['stackArgumentSlots'][1] == y['stackArgumentSlots'][1]
            for trace, slot in [(a['apiTrace'], x['stackArgumentSlots'][0]), (b['apiTrace'], y['stackArgumentSlots'][0])]:
                qpc = trace[28]['outputAfter']
                assert qpc['address'] == slot['address'] and qpc['bytes'] == 8
                assert int(slot['value'], 16) == int.from_bytes(bytes.fromhex(qpc['hex']), 'little')
        else:
            assert fields <= permitted.get(number, {'raxBefore'} if 35 <= number <= 62 else set())
            if 'outputAfter' in fields:
                assert {k: v for k, v in x['outputAfter'].items() if k != 'hex'} == {
                    k: v for k, v in y['outputAfter'].items() if k != 'hex'}
    env = b['apiTrace'][-1]
    assert env['function'] == 'GetEnvironmentStringsW' and env['ip'] == a['resumeAddress'] and env['handled'] == 1
    assert env['lastErrorBeforeReadable'] and env['lastErrorAfterReadable']
    assert env['lastErrorBefore'] == env['lastErrorAfter'] == 0
    pointer = int(env['raxAfter'], 16)
    assert 0x72001000 <= pointer < 0x72400000
    block = b['environmentAtStop']
    raw = ('JSNOW_RUNTIME=JSNOW\0\0').encode('utf-16-le')
    assert after['ownerEnvironment'] == ['JSNOW_RUNTIME=JSNOW']
    assert after['ownerEnvironmentUTF16Hex'] == block['hex'] == raw.hex()
    assert block['readable'] and block['bytes'] == len(raw) and int(block['address'], 16) == pointer
    units = len(raw) // 2
    route = {
        0x1809555: 'ff15d9ab0c00', 0x180955b: '4533f6', 0x180955e: '488bf8', 0x1809561: '4885c0',
        0x1809564: '0f84a9000000', 0x180956a: '488bd8', 0x180956d: '66443930', 0x1809571: '7414',
        0x1809573: '4883c302', 0x1809577: '66443933', 0x180957b: '75f6', 0x180957d: '4883c302',
        0x1809581: '66443933', 0x1809585: '75ec', 0x1809587: '4c89742438', 0x180958c: '482bd8',
        0x180958f: '4c89742430', 0x1809594: '48d1fb', 0x1809597: '4c8bc0', 0x180959a: '33d2',
        0x180959c: '448d4b01', 0x18095a0: '33c9', 0x18095a2: '4489742428', 0x18095a7: '4c89742420',
        0x18095ac: 'ff15eaaf0c00'}
    for address, code in route.items():
        op = manifest['operations'][str(address)]
        assert op['allowed'] or op.get('special')
        assert op['bytes'] == op['guardExpectedBytes'] == code
    old, new = a['sliceSamples'][-1], b['sliceSamples'][-1]
    expected = list(map(lambda value: int(value, 16), old['registers']))
    expected[0] = expected[7] = expected[8] = pointer
    expected[1] = expected[2] = expected[14] = 0
    expected[3] = units - 1
    expected[9] = units
    assert expected == list(map(lambda value: int(value, 16), new['registers']))
    assert old['xmm'] == new['xmm']
    # XOR ECX,ECX is the final flag-setting instruction; AF is undefined.
    flags = (old['flags'] & ~0x8d5) | 0x44
    assert new['flags'] & ~16 == flags
    stack = new['stackMemory']
    assert stack == b['finalCodeObservation']['stackMemory']
    rsp = expected[4]
    assert qword(stack, rsp) == 0x1418095b2
    for offset in [40, 48, 56, 64]:
        assert qword(stack, rsp + offset) == 0
    stacks = [memory(r['sliceSamples'][-1]['stackMemory']) for r in [a, b]]
    for result, cells in zip([a, b], stacks):
        qpc = memory(result['apiTrace'][28]['outputAfter'])
        assert len(qpc) == 8 and min(qpc) == 0x7000ffc0
        assert all(cells[k] == v for k, v in qpc.items())
        for k in qpc:
            cells[k] = 0
    expected_stack = dict(stacks[0])
    expected_stack.update(enumerate((0x1418095b2).to_bytes(8, 'little'), rsp))
    # All four stack arguments were zeroed. Three are qword stores and the
    # output capacity is a DWORD store; its upper four prior bytes are zero.
    for offset, width in [(40, 8), (48, 4), (56, 8), (64, 8)]:
        expected_stack.update(enumerate(bytes(width), rsp + offset))
    shared = set(stacks[0]) & set(stacks[1])
    assert all(expected_stack[k] == stacks[1][k] for k in shared)
    loop_iterations = units - 2
    delta = 8 + 3 * loop_iterations + 3 + 10
    assert b['nativeInstructions'] - a['nativeInstructions'] == delta == 78
    assert b['apiCalls'] - a['apiCalls'] == 1
    captured = b['finalCodeObservation']['imageProbes'][-1]
    assert captured['address'] == b['resumeAddress'] and captured['readable'] and captured['bytes'] == 32
    assert captured['hex'].startswith(route[0x18095ac])
    return dict(status='ACTUAL_NONEMPTY_ENVIRONMENT_SCAN_AND_CONVERSION_QUERY_VERIFIED_NOT_GAMEPLAY',
                backendPrefixRecordsCompared=95, recordedPrefixStatesMatched=len(a['sliceSamples']) - 1,
                clockAndLookupArithmetic=arithmetic, actualEnvironmentCall=env,
                returnedEnvironmentBytesDirectlyCaptured=block, originalScanFirstStringCodeUnits=19,
                originalWideSizeQuery=dict(codePage=0, flags=0, source=hex(pointer), codeUnits=units,
                                           output=0, capacity=0, defaultCharacter=0, usedDefaultCharacter=0),
                finalGeneralAndVectorRegistersExplained=True, finalDefinedFlagsExplained=True,
                auxiliaryFlagUndefined=True, sharedFinalStackBytesCompared=len(shared), survivingQPCBytesConditioned=8,
                nativeBudgetDelta=delta, apiDispatchDelta=1, nextAddress=b['resumeAddress'],
                nextMissingFunction=b['missingFunction'], independentWindowsOracle=False,
                completeWindowsExecutionEquivalence=False, startupComplete=False, graphicsInitialized=False,
                gameplayQualified=False, phoneUsed=False, fps120Qualified=False,
                phone10PercentQualified=False, fiveHourHeatQualified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['before', 'capture', 'checks', 'prepared', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    before, after, checks = [read(p) for p in [args.before, args.capture, args.checks]]
    assert after['previousStartupReceiptSHA256'] == sha(args.before)
    assert after['environmentQualificationSHA256'] == sha(args.checks)
    assert checks['status'] == 'OWNER_SELECTED_UTF16_ENVIRONMENT_AND_COPY_LIFETIME_QUALIFIED_NOT_GAMEPLAY'
    for path, report in [(args.before, before), (args.capture, after), (args.checks, checks)]:
        for name, digest in report['artifactSHA256'].items():
            assert sha(path.parent / name) == digest, name
    for name, digest in after['sourceSHA256'].items():
        assert sha(ROOT / name) == digest, name
    assert read(args.capture.parent / 'reentry.stdout') == after['result']
    manifest_path = args.prepared / 'manifest.json'
    assert sha(manifest_path) == after['manifestSHA256']
    assert sha(after['localInputBinding']['files'][0]['localPreparationFile']) == after['gameSHA256']
    manifest = read(manifest_path)
    report = analyze(before, after, manifest)
    rejected = []
    for name in ['environmentBytes', 'sourcePointer', 'wideCount', 'returnToken', 'skippedInstructions']:
        changed = copy.deepcopy(after)
        if name == 'environmentBytes':
            value = changed['result']['environmentAtStop']['hex']
            changed['result']['environmentAtStop']['hex'] = '00' + value[2:]
        elif name in ['sourcePointer', 'wideCount']:
            index = 8 if name == 'sourcePointer' else 9
            changed['result']['sliceSamples'][-1]['registers'][index] = '0x1'
        elif name == 'returnToken':
            for s in [changed['result']['sliceSamples'][-1]['stackMemory'], changed['result']['finalCodeObservation']['stackMemory']]:
                data = bytearray.fromhex(s['hex'])
                data[0x7000ff48 - int(s['address'], 16)] ^= 1
                s['hex'] = data.hex()
        else:
            changed['originalGuestInstructionsSkipped'] = 1
        try:
            analyze(before, changed, manifest)
        except AssertionError:
            rejected.append(name)
        else:
            raise AssertionError('Changed evidence accepted: ' + name)
    files = [Path(__file__), ROOT / 'Scripts/analyze_jsnow_command_line_transition.py',
             ROOT / 'Scripts/analyze_jsnow_spin_transition.py', ROOT / 'Scripts/analyze_jsnow_callback_transition.py']
    report.update(beforeReceiptSHA256=sha(args.before), captureReceiptSHA256=sha(args.capture),
                  qualificationReceiptSHA256=sha(args.checks), manifestSHA256=sha(manifest_path),
                  sourceSHA256={str(p.relative_to(ROOT)): sha(p) for p in files},
                  nativeElapsedSeconds=after['reentryElapsedSeconds'], changedEvidenceRejected=rejected,
                  secondaryAnalysisOnly=True, rawEvidenceModified=False)
    with args.output.open('x') as stream:
        stream.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ['status', 'nativeBudgetDelta', 'nextMissingFunction', 'changedEvidenceRejected']}))


if __name__ == '__main__':
    main()
