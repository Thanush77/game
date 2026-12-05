#!/usr/bin/env python3
"""Compare original startup states after the qualified service-call correction.

Default scope is the same complete64m and first-write observations. Optional
full startup retains the previous18b/1500second limits; no checkpoint/skip.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            digest.update(block)
    return digest.hexdigest()


def read(path):
    return json.loads(path.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', required=True, type=Path)
    parser.add_argument('--sdk-checks', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--full-startup', action='store_true')
    args = parser.parse_args()
    args.baseline = args.baseline.resolve()
    args.sdk_checks = args.sdk_checks.resolve()
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()), 'Sole lane occupied'
    old, sdk = read(args.baseline), read(args.sdk_checks)
    assert old['status'] == 'CURRENT_CALLBACK_BACKEND_ORIGINAL_NATIVE_STARTUP_OBSERVED_FOR_INVESTIGATION_NOT_GAMEPLAY' and not old.get('failure')
    assert sdk['status'] == 'SIXTEEN_CURRENT_CORE_SDK_REGRESSIONS_PRECISE_ERRORS_PRESERVED_NOT_GAMEPLAY' and not sdk.get('failure')
    for receipt, directory in ((old, args.baseline.parent), (sdk, args.sdk_checks.parent)):
        for name, digest in receipt['artifactsSHA256'].items():
            assert sha(directory / name) == digest, name
    for name, digest in sdk['sourceSHA256'].items():
        assert sha(ROOT / name) == digest, name
    for name, digest in old['reusedTranslationObjectsSHA256'].items():
        assert sha(Path(name)) == digest, name
    function_invocation = next(c for c in old['commands'] if c[0] == str(args.baseline.parent / 'phase-checks'))
    function_cases = Path(function_invocation[1])
    function_receipt_path = function_cases.parent / 'receipt.json'
    assert sha(function_receipt_path) == old['originalFunctionReceiptSHA256']
    function_receipt = read(function_receipt_path)
    assert sha(function_cases) == function_receipt['artifactSHA256'][function_cases.name]
    # Native translation-unit ABI/layout and compiler are unchanged. The only
    # header delta is the explanatory invoke contract, not declarations/types.
    header = 'jsnow/Windows/PreparedPE.h'
    previous = (args.baseline.parent / 'sources' / header).read_text()
    comment = ('    /* Trusted synchronous service: preserve entry RSP/return token. Nonzero\n'
               '     * means the operation was handled, including a Win32 FALSE result in RAX.\n'
               '     * Rejection may set a precise terminal jn_prepared_stop reason/target.\n'
               '     * BUDGET is reserved for instruction slicing, not backend suspension.\n'
               '     * No queued guest callback starts after rejection/error or process exit. */\n')
    assert (ROOT / header).read_text().replace(comment, '') == previous
    unchanged = [n for n in old['sourceSHA256'] if n.startswith('jsnow/Compiler/') or
                 (n.startswith('jsnow/Windows/') and Path(n).suffix == '.h' and n != header)]
    assert all(sha(ROOT / n) == old['sourceSHA256'][n] for n in unchanged)
    game = ROOT / 'Reports/local/gta-readiness/GTA5.exe'
    assert sha(game) == old['gameSHA256']
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(sdk['sourceSHA256']) | {str(Path(__file__).relative_to(ROOT))}
    proof = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
             'sourceSHA256': {n: sha(ROOT / n) for n in sorted(names)}, 'commands': [],
             'previousStartupReceiptSHA256': sha(args.baseline), 'sdkQualificationSHA256': sha(args.sdk_checks),
             'gameSHA256': sha(game), 'reusedTranslationObjectsSHA256': old['reusedTranslationObjectsSHA256'],
             'originalFunctionReceiptSHA256': sha(function_receipt_path), 'independentCasesSHA256': sha(function_cases),
             'onlyHeaderCommentChangedVerified': True, 'originalEntryRestartedEachRun': True,
             'originalGuestInstructionsSkipped': 0, 'originalImagePatched': False, 'guestCheckpointRestored': False,
             'fullBoundaryReplayed': False, 'completePostClockTraceEquivalenceVerified': False,
             'phoneUsed': False, 'startupComplete': False,
             'graphicsInitialized': False, 'gameplayQualified': False, 'phone10PercentQualified': False,
             'fps120Qualified': False, 'fiveHourHeatQualified': False}
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as log:
        log.write('\nJSNOW NATIVE RESULT STARTUP sole sequential lane ' + out.name + '\n')

    def run(command, label, timeout=300):
        command = list(map(str, command))
        proof['commands'].append(command)
        start = time.monotonic()
        with (out / (label + '.stdout')).open('w') as stdout, (out / (label + '.stderr')).open('w') as stderr:
            subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=timeout, check=True)
        proof[label + 'ElapsedSeconds'] = time.monotonic() - start
        return (out / (label + '.stdout')).read_text()

    try:
        for name in sorted(names):
            path = out / 'sources' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((ROOT / name).read_bytes())
        harness = out / 'OwnedStartupProfile.c'
        harness.write_bytes((args.baseline.parent / harness.name).read_bytes())
        assert sha(harness) == old['copiedHarnessSHA256']
        proof['copiedHarnessSHA256'] = sha(harness)
        assert run(['xcrun', 'clang', '--version'], 'compiler') == old['compiler']
        proof['compiler'] = old['compiler']
        for binary_name, check_label in (('phase-checks', 'optimizedFunctionChecks'), ('memory-guards', 'optimizedGuardChecks'), ('owned-startup', None)):
            previous_command = next(c for c in old['commands'] if '-o' in c and Path(c[c.index('-o') + 1]).name == binary_name)
            command = [str(out / 'sources' / Path(x).relative_to(args.baseline.parent / 'sources'))
                       if x.startswith(str(args.baseline.parent / 'sources') + '/') else
                       str(harness) if x == str(args.baseline.parent / harness.name) else x
                       for x in previous_command]
            command[command.index('-o') + 1] = str(out / binary_name)
            assert not any(x.startswith(str(args.baseline.parent / 'sources') + '/') for x in command)
            run(command, binary_name + '-build')
            if check_label:
                invocation = next(c for c in old['commands'] if c[0] == str(args.baseline.parent / binary_name))
                result = json.loads(run([out / binary_name, *invocation[1:]], binary_name + '-checks'))
                assert result == old[check_label], check_label
                proof[check_label] = result
        proof['hostSHA256'] = sha(out / 'owned-startup')
        for label, arguments, timeout in (
                ('baseline', ['64000000', '62667186'], 60),
                ('first-write', ['1600000000', '4096', '58072301', '585', '0'], 600)):
            result = json.loads(run([out / 'owned-startup', 'GTA5.exe', *arguments], label, timeout))
            proof[label + 'Result'] = result
            assert result == old[label + 'Result'], 'Complete recorded state differs: ' + label
            proof[label + 'EntireRecordedStateMatches'] = True
            (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        if args.full_startup:
            projection = proof['first-writeElapsedSeconds'] * 18000000000 / proof['first-writeResult']['nativeInstructions']
            proof['linearTimeProjectionForCapSeconds'] = projection
            assert projection <= 1440, 'Measured diagnostic cost does not fit the unchanged deadline'
            proof.update({'instructionCeiling': 18000000000, 'processDeadlineSeconds': 1500,
                          'nativeWallSeconds': 1485, 'targetFollowupInstructions': 100000})
            result = json.loads(run([out / 'owned-startup', 'GTA5.exe', '18000000000', '58895291', '58895291', '1485', '100000'], 'reentry', 1500))
            proof['result'] = result
            assert result['nativeInstructions'] <= 18000000000 and not result['interpreterInstructions']
            assert result['sliceSamples'][:-1] == old['result']['sliceSamples'][:-1]
            for key in ('status', 'nativeInstructions', 'apiCalls', 'resumeAddress', 'stopTarget', 'exited', 'exitCode',
                        'observationTargetReached', 'targetInstructions'):
                assert result[key] == old['result'][key], 'Actual final boundary differs: ' + key
            assert not result['observationWallLimitReached'] and not result['apiTraceTruncated']
            assert len(result['apiTrace']) == len(old['result']['apiTrace'])
            final, previous_final = result['apiTrace'][-1], old['result']['apiTrace'][-1]
            for key in ('ip', 'function', 'library', 'target', 'arguments', 'handled', 'inputString'):
                assert final[key] == previous_final[key], 'Final requested operation differs: ' + key
            proof['fullBoundaryReplayed'] = True
            # Dynamic clocks/cookie are not discarded or compared as constants.
            # A separate analyzer is required for those later observations.
        assert sha(game) == proof['gameSHA256']
        assert sha(function_cases) == proof['independentCasesSHA256']
        assert all(sha(Path(n)) == h for n, h in proof['reusedTranslationObjectsSHA256'].items())
        assert all(sha(ROOT / n) == h for n, h in proof['sourceSHA256'].items())
        proof['status'] = 'ORIGINAL_STARTUP_OBSERVED_WITH_CHECKED_SERVICE_RETURN_CORE_NOT_GAMEPLAY'
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        proof['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        proof['artifactsSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p != out / 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as log:
            log.write('JSNOW NATIVE RESULT STARTUP DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({'status': proof['status'], 'fullBoundaryReplayed': proof['fullBoundaryReplayed']}))


if __name__ == '__main__':
    main()
