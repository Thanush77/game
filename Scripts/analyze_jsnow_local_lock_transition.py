#!/usr/bin/env python3
"""Explain the actual local GTA lock transition without changing guest state."""
import argparse
import hashlib
import json
from pathlib import Path

from analyze_jsnow_spin_transition import lookup_prefix
from analyze_jsnow_captured_transition import stack_without_clock


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def analyze(before, after, manifest, image):
    a, b = before['result'], after['result']
    assert before['status'] == after['status'] == 'LOCAL_GTA_REACHED_HELPER_REPLAY_OBSERVED_NOT_GAMEPLAY'
    assert before['gameSHA256'] == after['gameSHA256'] == manifest['inputSHA256']
    assert a['resumeAddress'] == '0x141809e2c' and b['resumeAddress'] == '0x14180fb64'
    assert a['status'] == b['status'] == 10 and not b['observationWallLimitReached']
    assert b['nativeInstructions'] - a['nativeInstructions'] == 46
    assert not a['interpreterInstructions'] and not b['interpreterInstructions']
    assert a['sliceSamples'][:-1] == b['sliceSamples'][:-1]
    mathematics = [lookup_prefix(record, manifest['operations']) for record in (before, after)]
    permitted = {26: {'outputAfter'}, 27: {'raxBefore'}, 29: {'outputAfter'},
                 31: {'raxAfter'}, 32: {'raxBefore', 'raxAfter'}, 33: {'raxBefore'}}
    differences = []
    assert len(a['apiTrace']) == 79 and len(b['apiTrace']) == 82
    for old, new in zip(a['apiTrace'], b['apiTrace'][:79]):
        assert old['call'] == new['call']
        fields = {key for key in old.keys() | new.keys() if old.get(key) != new.get(key)}
        assert fields <= permitted.get(old['call'], {'raxBefore'} if 35 <= old['call'] <= 62 else set())
        if 'outputAfter' in fields:
            assert {key: value for key, value in old['outputAfter'].items() if key != 'hex'} == {
                key: value for key, value in new['outputAfter'].items() if key != 'hex'}
        if fields:
            differences.append(dict(call=old['call'], fields=sorted(fields)))

    # The original range list excludes these data, unlike the rewritten code.
    # This checks only this scan's writes, not every possible program write.
    excluded = [(0x1e7d410, 36 * 16), (0x1e7df70, 48)]
    cursor, offset, length, ranges, total = 0x3774000, 0, 0, 0, 0

    def variable():
        nonlocal cursor
        value = 0
        for shift in range(0, 35, 7):
            byte = image[cursor]
            cursor += 1
            value = (value + ((byte & 127) << (shift & 31))) & 0xffffffff
            if byte < 128:
                return value
        raise AssertionError('Overlong original range field')

    while True:
        previous = offset + length
        offset = (previous + variable()) & 0xffffffff
        if offset == 0xffffffff:
            break
        length = variable()
        assert length and offset >= previous and offset + length <= len(image)
        assert all(not (offset < start + count and start < offset + length) for start, count in excluded)
        ranges += 1
        total += length
        assert ranges <= 200000
    assert (ranges, total) == (125150, 37271153)
    table = image[0x1e7d410:0x1e7d410 + 36 * 16]
    indices = [index for index in range(36) if int.from_bytes(table[index * 16 + 8:index * 16 + 12], 'little') == 1]
    initializers = b['apiTrace'][62:76]
    assert len(indices) == len(initializers) == 14
    lock_addresses = {}
    for counter, (index, call) in enumerate(zip(indices, initializers)):
        assert call['function'] == 'InitializeCriticalSectionAndSpinCount' and call['handled'] == 1
        address = 0x142f76610 + counter * 40
        assert int(call['arguments'][0], 16) == address and call['arguments'][1] == '0xfa0'
        lock_addresses[index] = address
    observed = []
    for call, name, index, ip in zip(b['apiTrace'][79:],
                                   ['EnterCriticalSection', 'LeaveCriticalSection', 'EnterCriticalSection'],
                                   [13, 13, 12], [0x141809e69, 0x14180a025, 0x141809e69]):
        assert call['function'] == name and int(call['ip'], 16) == ip
        assert int(call['arguments'][0], 16) == lock_addresses[index] and call['handled'] == 1
        assert call['lastErrorBefore'] == call['lastErrorAfter'] == 0
        observed.append(dict(function=name, tableIndex=index, address=call['arguments'][0]))

    old, new = a['sliceSamples'][-1], b['sliceSamples'][-1]
    registers = [int(value, 16) for value in old['registers']]
    default_locale = int.from_bytes(image[0x1e7df70:0x1e7df78], 'little')
    assert default_locale == 0x141e7df80
    registers[0] = registers[1] = default_locale
    assert [int(value, 16) for value in new['registers']] == registers
    assert new['flags'] & 0x8c5 == 0x44 and new['xmm'] == old['xmm']
    assert bytes.fromhex(new['imageProbes'][0]['hex']) == image[0x1e7df80:0x1e7dfa0]
    stack = int(new['registers'][4], 16)
    left, right = [stack_without_clock(record) for record in (before, after)]
    assert left['address'] == right['address'] and left['bytes'] == right['bytes']
    x, y = bytes.fromhex(left['normalizedHex']), bytes.fromhex(right['normalizedHex'])
    base = int(right['address'], 16)
    writes = {stack - 8: 0, stack: 0x1418088fc, stack + 8: 0x72001000}
    for address, value in writes.items():
        assert int.from_bytes(y[address - base:address - base + 8], 'little') == value
    assert all(x[index] == y[index] or any(address <= base + index < address + 8 for address in writes)
               for index in range(len(x)))
    expected = 'f0ff01488b81d80000004885c07403f0ff00'
    captured = b['finalCodeObservation']['imageProbes'][-1]
    assert captured['address'] == b['resumeAddress'] and captured['readable'] and captured['bytes'] == 32
    assert captured['hex'].startswith(expected)
    return dict(status='LOCAL_GTA_LOCK_TRANSITION_AND_NEXT_REFERENCE_HELPER_EXPLAINED_NOT_GAMEPLAY',
                apiPrefixRecordsCompared=79, lookupArithmetic=mathematics,
                explainedClockDifferences=differences, actualLockCalls=observed,
                activeOriginalTableIndices=indices, scanDoesNotRewriteTableOrDefaultLocale=True,
                allFinalRegistersExplained=True, definedLogicalFlagsChecked=True, xmmUnchanged=True,
                returnTokensAndSavedRegistersChecked=True, unexplainedSharedStackDifferences=[],
                sharedCounterAfterValueDirectlyCaptured=False,
                defaultLocaleFirst32BytesMatchOriginal=True,
                nextReferenceHelperFirstInstructionExecuted=False,
                nativeBudgetDelta=46, independentWindowsOracle=False,
                startupComplete=False, graphicsInitialized=False, gameplayQualified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('before', 'after', 'prepared', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    manifest_path = args.prepared / 'manifest.json'
    manifest = read(manifest_path)
    before, after = read(args.before), read(args.after)
    assert sha(manifest_path) == after['manifestSHA256']
    image_path = args.prepared / 'PreparedImage.bin'
    assert sha(image_path) == manifest['binaryAssets']['PreparedImage.bin']
    image = image_path.read_bytes()
    report = analyze(before, after, manifest, image)
    # Evidence-analysis controls: wrong actual call, register, or code capture
    # must reject. These are not additional game executions.
    rejected = []
    for name in ('lockAddress', 'finalRegister', 'codeCapture'):
        bad = json.loads(json.dumps(after))
        if name == 'lockAddress':
            bad['result']['apiTrace'][79]['arguments'][0] = '0x142f76610'
        elif name == 'finalRegister':
            bad['result']['sliceSamples'][-1]['registers'][1] = '0x1'
        else:
            bad['result']['finalCodeObservation']['imageProbes'][-1]['hex'] = '00' * 32
        try:
            analyze(before, bad, manifest, image)
        except AssertionError:
            rejected.append(name)
        else:
            raise AssertionError('Changed evidence accepted: ' + name)
    report.update(beforeReceiptSHA256=sha(args.before), afterReceiptSHA256=sha(args.after),
                  manifestSHA256=sha(manifest_path), changedEvidenceRejected=rejected,
                  sourceSHA256={str(Path(__file__).resolve()): sha(Path(__file__))})
    with args.output.open('x') as stream:
        stream.write(json.dumps(report, indent=2) + '\n')
    print(report['status'])


if __name__ == '__main__':
    main()
