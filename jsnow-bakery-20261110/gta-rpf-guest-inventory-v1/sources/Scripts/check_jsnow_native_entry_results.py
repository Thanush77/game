#!/usr/bin/env python3
"""Qualify checked native/import service returns against sealed old observations.

Builds the same owned observational fixture with the completed GTA diagnostic's
old core and the current core. Old observations are retained, never asserted
correct. This does not run GTA, a Windows oracle, an iPhone or SDK regressions.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
CORE = 'jsnow/Windows/PreparedPE.c'
HEADER = 'jsnow/Windows/PreparedPE.h'
FIXTURE = 'Tests/PreparedNativeEntryResultChecks.c'
SCRIPT = 'Scripts/check_jsnow_native_entry_results.py'
ALLOWED = {CORE, HEADER, 'Tests/PreparedUserLocaleNameChecks.c',
           'Tests/PreparedValidLocaleNameChecks.c'}
BASELINE_STATUS = 'CURRENT_CALLBACK_BACKEND_ORIGINAL_NATIVE_STARTUP_OBSERVED_FOR_INVESTIGATION_NOT_GAMEPLAY'
COMPLETE = 'NATIVE_AND_IMPORT_ENTRY_RETURN_ERRORS_CALLBACKS_AND_EXIT_VERIFIED_NOT_GAMEPLAY'
MODES = (
    'success', 'access-reason', 'unsupported-reason', 'access-zero-target',
    'unsupported-zero-target', 'reasonless-false', 'budget-false',
    'corrupt-return-success', 'corrupt-return-reject',
    'copied-return-changed-rsp-success', 'copied-return-changed-rsp-reject',
    'unreadable-return-reject', 'unknown-target', 'interior-target',
    'modified-iat', 'misaligned-caller', 'handled-with-error',
    'bool-false-handled', 'queued-success', 'queued-reject-access',
    'queued-handled-with-error', 'exit-actual', 'exit-actual-queued',
    'exit-deferred', 'exit-deferred-queued', 'exit-corrupt-return')
NEXT = 0x140001010
INITIAL_OUTPUT = 0xaabbccdd11223344
CONTINUED_OUTPUT = 0xdeadbeefdeadbeef
ACCESS_TARGET = 0x123400000123
INITIAL_ERROR = 0x12345678


def require(value, reason):
    if not value:
        raise ValueError(reason)


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1_048_576), b''):
            digest.update(block)
    return digest.hexdigest()


def read(path):
    return json.loads(path.read_text())


def within(directory, name):
    relative = Path(name)
    require(not relative.is_absolute() and '..' not in relative.parts,
            'Non-relative evidence path: ' + str(name))
    path = directory / relative
    path.resolve().relative_to(directory.resolve())
    require(path.is_file() and not path.is_symlink(), 'Missing/aliased evidence: ' + str(path))
    return path


def observations(document):
    require(document.get('count') == 51 and len(document.get('cases', [])) == 51,
            'Expected 51 actual dispatch observations')
    for name in ('legacyBehaviorAssertedCorrect', 'actualGetProcAddressExecuted',
                 'gameExecuted', 'phoneUsed'):
        require(document.get(name) is False, 'Observation scope differs: ' + name)
    require(document.get('nativeEntryUsesControlledToken') is True, 'Controlled token scope missing')
    indexed = {}
    for case in document['cases']:
        key = (case['name'], case['route'])
        require(key not in indexed, 'Duplicate observation: ' + str(key))
        indexed[key] = case
    expected = {(mode, route) for mode in MODES for route in ('imported', 'native-entry')
                if not (mode == 'modified-iat' and route == 'native-entry')}
    require(set(indexed) == expected, 'Observation mode/route coverage differs')
    return indexed


def number(case, key):
    value = case[key]
    return int(value, 0) if isinstance(value, str) else value


def qualify(document):
    indexed = observations(document)
    normal = {'success', 'bool-false-handled', 'queued-success'}
    clean_exit = {'exit-actual', 'exit-actual-queued', 'exit-deferred', 'exit-deferred-queued'}
    pre_handler = {'unknown-target', 'interior-target', 'modified-iat', 'misaligned-caller'}
    queued = {'queued-success', 'queued-reject-access', 'queued-handled-with-error',
              'exit-actual-queued', 'exit-deferred-queued'}
    contracts = []
    for (mode, route), case in indexed.items():
        label = route + ':' + mode
        first, repeat = case['first'], case['repeat']

        def check(value, reason):
            require(value, label + ': ' + reason)

        check(case['repeatResultIdentical'] is True and first == repeat,
              'terminal repeat result changed')
        check(case['budgetWasResumable'] is False, 'backend produced a resumable status')
        for a, b in (('handlerInvocationsAtFirstStop', 'handlerInvocationsAfterRepeat'),
                     ('dispatchAttemptsAtFirstStop', 'dispatchAttemptsAfterRepeat'),
                     ('continuationsAtFirstStop', 'continuationsAfterRepeat'),
                     ('callbackActivationsAtFirstStop', 'callbackActivationsAfterRepeat'),
                     ('callbackBodiesAtFirstStop', 'callbackBodiesAfterRepeat'),
                     ('outputAtFirstStop', 'outputAfterRepeat'),
                     ('firstRSP', 'repeatRSP'), ('firstIP', 'repeatIP'), ('firstRAX', 'repeatRAX')):
            check(case[a] == case[b], 'repeat mutated ' + a)
        check(case['dispatchAttemptsAtFirstStop'] == 1, 'dispatch was unexpectedly retried')
        check(case['lastErrorUnchanged'] is True and
              case['lastErrorAtFirstStop'] == case['lastErrorAfterRepeat'] == INITIAL_ERROR,
              'guest LastError changed')
        check(first['interpretedInstructions'] == 0, 'interpreter work appeared')
        check(case['flagsBefore'] == case['flagsAtFirstStop'] == 0x202, 'guest flags changed')
        check(case['callbacksQueued'] == (1 if mode in queued else 0), 'queued callback count differs')
        check(case['callbackActivationsAtFirstStop'] == (1 if mode == 'queued-success' else 0),
              'callback activation occurred on rejected/exit path or was lost')
        check(case['callbackBodiesAtFirstStop'] == (1 if mode == 'queued-success' else 0),
              'callback execution occurred on rejected/exit path or was lost')
        deferred = mode in {'exit-deferred', 'exit-deferred-queued'}
        check(case['emptyLinkedLoader'] is deferred, 'wrong loader observation scope')
        check(case['loaderEnabled'] == case['loaderInitialized'] == int(deferred) and
              case['loaderFailed'] == 0, 'empty loader lifecycle differs')
        invokes = 0 if mode in pre_handler else 1
        check(case['handlerInvocationsAtFirstStop'] == invokes and first['apiCalls'] == invokes,
              'handler/API accounting differs')
        if invokes:
            check(number(case, 'expectedReturnToken') == number(case, 'handlerObservedReturnToken') == NEXT,
                  'handler did not receive the exact return token')
            check(number(case, 'handlerEntryRSP') == number(case, 'callerRSP') - 8,
                  'handler did not receive the exact pushed stack')
            check(case['flagsAfterHandler'] == 0x202, 'handler changed flags')
        else:
            check(number(case, 'handlerEntryRSP') == 0 and
                  number(case, 'handlerObservedReturnToken') == 0 and case['flagsAfterHandler'] == 0,
                  'pre-call rejection entered a handler')

        if mode in normal:
            check(first['status'] == 0 and first['exited'] == 1 and first['exitCode'] == 0 and
                  case['continuationsAtFirstStop'] == 1 and number(case, 'outputAtFirstStop') == CONTINUED_OUTPUT,
                  'handled call did not continue and exit normally')
            check(case['handlerReturned'] == 1 and number(case, 'firstRSP') == number(case, 'callerRSP'),
                  'successful return did not restore the caller stack')
            check(number(case, 'firstRAX') == (0 if mode == 'bool-false-handled' else 0x99887766),
                  'ordinary guest result was lost or mistaken for backend rejection')
        elif mode in clean_exit:
            check(first['status'] == 0 and first['exited'] == 1 and first['exitCode'] == 77 and
                  case['continuationsAtFirstStop'] == 0 and number(case, 'outputAtFirstStop') == INITIAL_OUTPUT,
                  'process exit lost or caller continued after exit')
            check(case['exitRequested'] == case['exitSignalObservedByHandler'] == 1,
                  'actual/deferred exit signal missing')
            check(number(case, 'firstRSP') == number(case, 'callerRSP'), 'exit bypassed checked stack restoration')
        else:
            check(case['continuationsAtFirstStop'] == 0 and number(case, 'outputAtFirstStop') == INITIAL_OUTPUT,
                  'rejected service continued into caller code')
            check(first['exited'] == (1 if mode == 'exit-corrupt-return' else 0),
                  'unexpected process exit state')
            if mode in {'access-reason', 'handled-with-error', 'queued-reject-access', 'queued-handled-with-error'}:
                status, target = 3, ACCESS_TARGET
            elif mode == 'access-zero-target':
                status, target = 3, 0
            elif mode == 'unsupported-reason':
                status, target = 9, number(case, 'handlerStopTarget')
            elif mode == 'unsupported-zero-target':
                status, target = 9, 0
            elif mode == 'reasonless-false':
                status, target = 9, number(case, 'requestedTarget')
            elif mode == 'budget-false':
                status, target = 4, number(case, 'requestedTarget')
            elif mode in {'corrupt-return-success', 'corrupt-return-reject', 'exit-corrupt-return'}:
                status, target = 4, NEXT + 8
            elif mode.startswith('copied-return-changed-rsp-'):
                status, target = 4, number(case, 'postHandlerRSP')
                check(target == number(case, 'handlerEntryRSP') + 16, 'changed-stack fixture did not move RSP')
            elif mode == 'unreadable-return-reject':
                status, target = 3, number(case, 'postHandlerRSP')
            elif mode in {'unknown-target', 'interior-target'}:
                status, target = 6, number(case, 'requestedTarget')
            elif mode == 'modified-iat':
                status, target = 4, 0x7fff00000000 + 1001
            elif mode == 'misaligned-caller':
                status, target = 4, number(case, 'callerRSP') + 8
            else:
                raise ValueError(label + ': missing explicit contract')
            check(first['status'] == status and int(first['stopTarget'], 0) == target,
                  'terminal status/target differs: ' + str((status, hex(target))))
            if invokes:
                check(number(case, 'firstRSP') == number(case, 'postHandlerRSP'),
                      'fault path silently repaired or consumed the handler stack')
            if mode == 'exit-corrupt-return':
                check(first['exitCode'] == 77 and case['exitRequested'] == 1,
                      'prior actual exit was lost while reporting corrupted return')
        contracts.append({'name': mode, 'route': route, 'status': first['status'],
                          'stopTarget': first['stopTarget'], 'terminalRepeatVerified': True})
    return contracts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True,
                        help='Completed gta-valid-locale-startup-v1/receipt.json')
    parser.add_argument('--output', type=Path, required=True, help='Fresh Reports/local directory')
    args = parser.parse_args()
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    proof = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
             'commands': [], 'sourceSHA256': {}, 'baselineSourceSHA256': {}, 'checks': [],
             'legacyBehaviorAssertedCorrect': False, 'sameFixtureForOldAndCurrent': True,
             'windowsOracleExecuted': False, 'actualGetProcAddressExecuted': False,
             'gameExecuted': False, 'originalGameStartupExecuted': False, 'phoneUsed': False,
             'liveTelegram': False, 'gameplayQualified': False, 'fpsQualified': False,
             'fps120Qualified': False, 'phone10PercentQualified': False,
             'fiveHourHeatQualified': False, 'longSessionHeatQualified': False,
             'sdkRegressionsExecuted': False, 'originalPrefixComparisonExecuted': False,
             'arm64CompilationOnly': True}
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    acquired = False

    def run(command, label, timeout=180):
        command = list(map(str, command))
        proof['commands'].append(command)
        began = time.monotonic()
        with (out / (label + '.stdout')).open('w') as stdout, (out / (label + '.stderr')).open('w') as stderr:
            process = subprocess.Popen(command, cwd=ROOT, stdout=stdout, stderr=stderr, start_new_session=True)
            try:
                code = process.wait(timeout=timeout)
            except BaseException:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
                raise
        proof.setdefault('commandResults', []).append({'label': label, 'returnCode': code,
                                                       'elapsedSeconds': time.monotonic() - began})
        require(code == 0, label + ' failed; see its retained stdout/stderr')
        require((out / (label + '.stderr')).stat().st_size == 0, label + ' produced diagnostics')
        return (out / (label + '.stdout')).read_text()

    try:
        baseline_path = args.baseline.resolve()
        baseline_path.relative_to(ROOT / 'Reports/local')
        baseline = read(baseline_path)
        require(baseline.get('status') == BASELINE_STATUS and not baseline.get('failure'),
                'Completed successful original baseline required')
        require(baseline.get('originalEntryRestartedEachRun') is True and
                baseline.get('originalImagePatched') is False and
                type(baseline.get('originalGuestInstructionsSkipped')) is int and
                baseline['originalGuestInstructionsSkipped'] == 0,
                'Baseline original execution scope differs')
        old_sources = baseline.get('sourceSHA256', {})
        require(ALLOWED <= set(old_sources), 'Baseline lacks required core/SDK sources')
        artifacts = baseline.get('artifactsSHA256', {})
        require(artifacts and artifacts.get('owned-startup') == baseline.get('hostSHA256'),
                'Baseline must seal its actual diagnostic host and artifacts')
        for name, digest in artifacts.items():
            require(sha(within(baseline_path.parent, name)) == digest, 'Baseline artifact changed: ' + name)
        for name, digest in baseline.get('reusedTranslationObjectsSHA256', {}).items():
            path = Path(name).resolve()
            path.relative_to(ROOT / 'Reports/local')
            require(sha(path) == digest, 'Baseline reused translation object changed: ' + name)
        proof['baselineReceiptSHA256'] = sha(baseline_path)
        proof['baselineArtifactsSHA256'] = artifacts
        proof['baselineArtifactsVerified'] = True
        proof['baselineSourceSHA256'] = old_sources
        changed = {}
        for name, digest in old_sources.items():
            source = within(baseline_path.parent / 'sources', name)
            require(sha(source) == digest, 'Baseline snapshot changed: ' + name)
            current = within(ROOT, name)
            now = sha(current)
            if now != digest:
                require(name in ALLOWED, 'Unapproved current delta: ' + name)
                changed[name] = {'baseline': digest, 'current': now}
        require(CORE in changed, 'Current core must contain the intended correction')
        proof['intentionalSourceDelta'] = changed
        names = set(old_sources) | {SCRIPT, FIXTURE}
        proof['sourceSHA256'] = {name: sha(within(ROOT, name)) for name in sorted(names)}
        for kind, mapping, directory in (('baseline', old_sources, baseline_path.parent / 'sources'),
                                         ('current', proof['sourceSHA256'], ROOT)):
            for name, digest in mapping.items():
                source = within(directory, name)
                destination = out / (kind + '-sources') / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(source.read_bytes())
                require(sha(destination) == digest, 'Source changed while sealing: ' + name)
        (out / 'baseline-receipt.json').write_bytes(baseline_path.read_bytes())
        require(sha(out / 'baseline-receipt.json') == proof['baselineReceiptSHA256'], 'Baseline receipt changed')
        proof['baselineSourcesVerified'] = True

        busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld',
                'owned-startup', 'ninja', 'llvm-lto', 'llvm-lto2'}
        processes = subprocess.check_output(['ps', '-Ao', 'comm='], text=True)
        require(not any(Path(value.strip()).name in busy for value in processes.splitlines()),
                'Sole build/execution lane is occupied')
        tail = lane.read_text().splitlines()[-32:] if lane.exists() else []
        proof['laneBefore'] = tail
        latest = next((line.strip() for line in reversed(tail) if line.strip()), '')
        require(not latest or 'DONE' in latest or 'lane released' in latest or 'idle' in latest.lower(),
                'Pipeline log has an unreleased lane: ' + latest)
        with lane.open('a') as stream:
            stream.write('\nJSNOW NATIVE ENTRY RESULTS sole sequential C lane ' + out.name + '\n')
        acquired = True
        current_root = out / 'current-sources'
        fixture = current_root / FIXTURE
        flags = ['-std=c11', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                 '-fno-sanitize-recover=undefined', '-fno-omit-frame-pointer']
        results = {}
        for version in ('baseline', 'current'):
            source_root = out / (version + '-sources')
            windows = source_root / 'jsnow/Windows'
            for optimization in ('O1', 'O3'):
                tag = version + '-' + optimization
                binary = out / tag
                run(['xcrun', 'clang', *flags, '-' + optimization, '-I', windows,
                     fixture, source_root / CORE, '-pthread', '-o', binary], tag + '-build')
                document = json.loads(run([binary], tag + '-run', timeout=90))
                observations(document)
                results[(version, optimization)] = document
                if version == 'current':
                    contracts = qualify(document)
                    proof['checks'].append({'optimization': optimization, 'observations': len(contracts),
                                            'contracts': contracts})
        for version in ('baseline', 'current'):
            require(results[(version, 'O1')] == results[(version, 'O3')],
                    version + ' observations differ between optimization levels')
        old = observations(results[('baseline', 'O1')])
        new = observations(results[('current', 'O1')])
        proof['changedObservations'] = [{'name': key[0], 'route': key[1],
            'changedFields': sorted(name for name in set(old[key]) | set(new[key]) if old[key].get(name) != new[key].get(name))}
            for key in sorted(new) if old[key] != new[key]]
        require(proof['changedObservations'], 'No observed correction versus sealed old core')
        proof['bothOptimizationLevelsAgree'] = True
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'iphoneos-sdk').strip()
        obj = out / 'PreparedPE-arm64.o'
        run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
             '-target', 'arm64-apple-ios18.0', '-isysroot', sdk, '-I', current_root / 'jsnow/Windows',
             '-c', current_root / CORE, '-o', obj], 'arm64-core-build')
        archive = out / 'libJsnowNativeEntryCore-arm64.a'
        run(['xcrun', 'libtool', '-static', '-o', archive, obj], 'arm64-core-archive')
        proof['arm64ArchiveInfo'] = run(['xcrun', 'lipo', '-info', archive], 'arm64-core-info').strip()
        for name, digest in proof['sourceSHA256'].items():
            require(sha(within(ROOT, name)) == digest, 'Current source changed during qualification: ' + name)
        for name, digest in old_sources.items():
            require(sha(within(baseline_path.parent / 'sources', name)) == digest,
                    'Baseline source changed during qualification: ' + name)
        require(sha(baseline_path) == proof['baselineReceiptSHA256'], 'Baseline receipt changed during qualification')
        proof['sourcesUnchanged'] = True
        proof['preciseNativeEntryFailuresPreserved'] = True
        proof['status'] = COMPLETE
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        proof['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        proof['artifactsSHA256'] = {str(path.relative_to(out)): sha(path) for path in sorted(out.rglob('*'))
                                  if path.is_file() and path != out / 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        if acquired:
            with lane.open('a') as stream:
                stream.write('JSNOW NATIVE ENTRY RESULTS DONE ' + proof['status'] + ' ' + out.name + ' lane released\n')
    print(json.dumps({'status': proof['status'], 'checks': len(proof['checks']),
                      'observationsPerOptimization': 51, 'receipt': str(out / 'receipt.json')}))


if __name__ == '__main__':
    main()
