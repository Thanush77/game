#!/usr/bin/env python3
"""Check the merged root Win32 services using sealed, owned SDK fixtures.

Compile fresh staged root sources, never reconstructed historical candidates.
This component check does not execute GTA, prepare game code or use a device.
"""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
ARCHIVES = {
    'semaphore': ('semaphore-a-qualified-v3',
                  'REACHED_CREATE_SEMAPHORE_A_ABI_COUNTS_AND_REJECTIONS_QUALIFIED_NOT_GAMEPLAY'),
    'clock': ('multimedia-clock-qualified-v1',
              'ISOLATED_BOOT_MILLISECOND_TIMER_SDK_WRAP_AND_STATE_QUALIFIED_NOT_GTA_EXECUTION'),
    'default': ('critical-default-qualified-v2',
                'ISOLATED_MODERN_FLAGS_ZERO_CRITICAL_SECTION_SDK_STATE_AND_REJECTIONS_QUALIFIED_NOT_GTA_EXECUTION'),
    'growth': ('critical-registry-growth-qualified-v1',
               'GROWABLE_MODERN_CRITICAL_REGISTRY_SDK_FAILURE_AND_LIFETIME_QUALIFIED_NOT_GAMEPLAY'),
    'public': ('critical-registry-object-qualified-v1',
               'SEPARATE_O3_NON_LTO_BACKEND_PUBLIC_SDK_LIFECYCLE_QUALIFIED_NOT_GAMEPLAY'),
}
HARNESSES = ('PreparedSemaphoreAChecks.c', 'PreparedSemaphoreChecks.c', 'PreparedSemaphorePEChecks.c',
             'PreparedMultimediaClockChecks.c', 'PreparedCriticalDefaultChecks.c',
             'PreparedCriticalSpinChecks.c', 'PreparedCriticalRegistryGrowthChecks.c',
             'PreparedCriticalRegistryPublicChecks.c')
FRAMEWORKS = ['-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation', '-pthread']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def stamp():
    return datetime.now(timezone.utc).isoformat()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sealed_copy(source, destination, digest):
    require(source.is_file() and not source.is_symlink() and sha(source) == digest,
            'source hash or file type mismatch: ' + str(source))
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(source.read_bytes())
    require(sha(destination) == digest, 'staged hash mismatch: ' + str(destination))


def fixture(out, receipts, key, prepared, executable, source_name):
    """Copy only owned fixture artifacts; no historical runtime object is used."""
    archive = BASE / ARCHIVES[key][0]
    receipt = receipts[key]
    destination = out / 'fixtures' / (key + '-' + prepared)
    selected = [archive / executable, *sorted((archive / prepared).rglob('*'))]
    selected = [path for path in selected if path.is_file()]
    require(selected, 'missing prepared fixture: ' + str(archive / prepared))
    for path in selected:
        relative = str(path.relative_to(archive))
        require(relative in receipt['artifactSHA256'], 'unsealed fixture artifact: ' + relative)
        sealed_copy(path, destination / relative, receipt['artifactSHA256'][relative])
    source = 'Tests/Fixtures/' + source_name
    require(sha(out / 'sources' / source) == receipt['sourceSHA256'][source],
            'current fixture source differs from sealed SDK input: ' + source)
    sealed_copy(archive / 'sources' / source, destination / source, receipt['sourceSHA256'][source])
    folder = destination / prepared
    manifest = read(folder / 'manifest.json')
    require(manifest['inputSHA256'] == sha(destination / executable), 'fixture PE/manifest mismatch')
    require(not manifest['unsupportedInstructions'] and not manifest.get('binaryAssets') and
            manifest['imageStorage'] == 'c-arrays' and manifest['backendNamedImports'],
            'unsupported owned fixture preparation')
    units = list(manifest['translationUnits']) or ['PreparedProgram.c']
    require(all(Path(name).name == name and name.endswith('.c') for name in units), 'fixture unit path')
    for name in units:
        require((folder / name).is_file(), 'missing generated fixture unit: ' + name)
    return [folder / name for name in units]


def fixture_defines(receipt, harness):
    commands = [command for command in receipt['commands']
                if any(Path(value).name == harness for value in command)]
    candidates = {tuple(value for value in command if value.startswith('-D')) for command in commands}
    require(len(candidates) == 1, 'ambiguous sealed SDK symbol definitions: ' + harness)
    return list(candidates.pop())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.relative_to(BASE)
    require(out != BASE, 'output must be a fresh child directory')
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a+b') as log:
        fcntl.flock(log, fcntl.LOCK_EX | fcntl.LOCK_NB)
        log.seek(0, 2)
        log.seek(max(0, log.tell() - 8192))
        prior_log = log.read()
        require(prior_log.splitlines() and prior_log.splitlines()[-1].endswith(b'lane released'),
                'pipeline log has not released the preceding lane')
        processes = subprocess.check_output(['ps', '-Ao', 'pid=,comm='], text=True)
        busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'ninja', 'xcodebuild',
                'swiftc', 'swift-frontend', 'owned-startup'}
        require(not any(Path(line.strip().split(maxsplit=1)[1]).name in busy
                        for line in processes.splitlines() if len(line.strip().split(maxsplit=1)) == 2),
                'build or original-startup lane is occupied')
        out.mkdir(parents=True, exist_ok=False)
        (out / 'lane-preflight.log').write_bytes(prior_log)
        (out / 'lane-preflight-processes.txt').write_text(processes)
        report = dict(schema='jsnow.current-root-win32-integration/1', status='INCOMPLETE',
                      startedUTC=stamp(), commands=[], commandResults=[], checks=[],
                      sourceSHA256={}, inputReceiptSHA256={},
                      currentRootSourcesCompiled=False, historicalRuntimeObjectsReused=False,
                      ownedPreparedFixtureInputsReused=True, fixturePreparationRerun=False,
                      originalGameExecuted=False, gameFrameProduced=False, gameplayQualified=False,
                      phoneUsed=False, liveTelegram=False, arm64CompilationOnly=True,
                      windowsOracleExecuted=False, backendLTO=False)
        log.seek(0, 2)
        log.write(('\nJSNOW CURRENT ROOT WIN32 INTEGRATION sole sequential lane ' + out.name + '\n').encode())
        log.flush()

        def save():
            (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')

        def run(command, label, timeout=300):
            command = list(map(str, command))
            report['commands'].append(command)
            report['stage'] = label
            save()
            with (out / (label + '.stdout')).open('w') as stdout, (out / (label + '.stderr')).open('w') as stderr:
                result = subprocess.run(command, cwd=out, stdout=stdout, stderr=stderr, timeout=timeout)
            report['commandResults'].append(dict(stage=label, returnCode=result.returncode))
            result.check_returncode()
            return (out / (label + '.stdout')).read_text()

        try:
            fixtures = ('JsnowSemaphoreA.c', 'JsnowMultimediaClock.c', 'JsnowCriticalDefault.c',
                        'JsnowCriticalSpin.c', 'JsnowCriticalRegistryPublic.c')
            names = {str(path.relative_to(ROOT)) for path in (ROOT / 'jsnow/Windows').rglob('*')
                     if path.is_file() and path.suffix in ('.c', '.h', '.m', '.inc')}
            names |= {'Scripts/check_jsnow_current_runtime_integration.py'}
            names |= {'Tests/' + name for name in HARNESSES}
            names |= {'Tests/Fixtures/' + name for name in fixtures}
            report['sourceSHA256'] = {name: sha(ROOT / name) for name in sorted(names)}
            for name, digest in report['sourceSHA256'].items():
                sealed_copy(ROOT / name, out / 'sources' / name, digest)
            receipts = {}
            for key, (name, status) in ARCHIVES.items():
                path = BASE / name / 'receipt.json'
                receipts[key] = read(path)
                require(receipts[key]['status'] == status, 'completed fixture qualification required: ' + name)
                report['inputReceiptSHA256'][str(path.relative_to(ROOT))] = sha(path)
                sealed_copy(path, out / 'inputs' / (name + '.json'), sha(path))
            semaphore = [fixture(out, receipts, 'semaphore', 'fixture-' + str(mode) + '-prepared',
                                 'fixture-' + str(mode) + '.exe', 'JsnowSemaphoreA.c') for mode in range(3)]
            clock = fixture(out, receipts, 'clock', 'prepared', 'clock.exe', 'JsnowMultimediaClock.c')
            default = fixture(out, receipts, 'default', 'prepared', 'default.exe', 'JsnowCriticalDefault.c')
            spin = fixture(out, receipts, 'growth', 'prepared', 'spin.exe', 'JsnowCriticalSpin.c')
            public = fixture(out, receipts, 'public', 'prepared', 'growth.exe', 'JsnowCriticalRegistryPublic.c')
            report['fixtureInputSHA256'] = {str(path.relative_to(out)): sha(path)
                                           for path in sorted((out / 'fixtures').rglob('*')) if path.is_file()}
            defines = {
                'clock': fixture_defines(receipts['clock'], 'PreparedMultimediaClockChecks.c'),
                'default': fixture_defines(receipts['default'], 'PreparedCriticalDefaultChecks.c'),
                'spin': fixture_defines(receipts['growth'], 'PreparedCriticalRegistryGrowthChecks.c'),
            }
            report['fixtureDefines'] = defines
            windows = out / 'sources/jsnow/Windows'
            tests = out / 'sources/Tests'
            flags = ['-std=c11', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                     '-fno-sanitize-recover=undefined', '-fno-omit-frame-pointer', '-fno-lto', '-I', windows]
            expected_default = dict(sdkImportedAndResolvedCases=20, inline64AndGrowth65=True,
                                    recursionOwnershipDeleteChecked=True, unchangedDefaultRejection=True,
                                    windowsOracleExecuted=False, gameplay=False)
            expected_spin = dict(sdkImportedAndResolvedCases=20, realRestrictedWorkerCases=3,
                                 actual36LockInitializationCovered=True, inline64AndGrowth65=True,
                                 spinZeroForSingleVirtualProcessor=True, noFalseContendedOwnership=True,
                                 gameplay=False, phoneUsed=False, windowsOracleExecuted=False)
            expected_growth = {key: value for key, value in receipts['growth']['checks'][0].items()
                               if key not in ('optimization', 'kernelExportImageByteIdentical')}
            for optimization in ('O1', 'O3'):
                common = [*flags, '-' + optimization]
                objects = {}
                for name in ('PreparedPE.c', 'PreparedWin32.c', 'PreparedGDI.c', 'PreparedText.m'):
                    target = out / (optimization + '-' + name + '.o')
                    run(['xcrun', 'clang', *common, '-c', windows / name, '-o', target],
                        optimization + '-' + name + '-build')
                    objects[name] = target
                graphics = [objects['PreparedGDI.c'], objects['PreparedText.m']]

                def check(name, harness, units, embedded=False, extra=(), arguments=(), expected=None):
                    binary = out / (optimization + '-' + name)
                    runtime = graphics if embedded else list(objects.values())
                    run(['xcrun', 'clang', *common, *extra, *units, tests / harness,
                         *runtime, *FRAMEWORKS, '-o', binary], optimization + '-' + name + '-build')
                    result = json.loads(run([binary, *arguments], optimization + '-' + name + '-run'))
                    if expected is not None:
                        require(result == expected, 'unexpected component result: ' + name)
                    report['checks'].append(dict(optimization=optimization, fixture=name, result=result))
                    return result

                for name, harness in (('semaphore-a', 'PreparedSemaphoreAChecks.c'),
                                      ('semaphore-legacy', 'PreparedSemaphoreChecks.c')):
                    old_name = 'new-abi' if name == 'semaphore-a' else 'legacy'
                    expected = next(row['result'] for row in receipts['semaphore']['checks']
                                    if row['optimization'] == optimization and row['fixture'] == old_name)
                    check(name, harness, [], expected=expected)
                for mode, units in enumerate(semaphore):
                    result = check('semaphore-pe-' + str(mode), 'PreparedSemaphorePEChecks.c', units)
                    require(len(result['sessions']) == 2, 'semaphore session isolation missing')
                    prior = next(row['result'] for row in receipts['semaphore']['peChecks']
                                 if row['optimization'] == optimization and row['mode'] == mode)
                    for session, old in zip(result['sessions'], prior['sessions']):
                        require(session['status'] == (0 if mode == 0 else 9) and
                                session['exited'] == int(mode == 0) and not session['interpreted'] and
                                not session['exitCode'] and not session['outputBytes'] and session['native'] > 0 and
                                session['apiCalls'] > 0 and session['stopAddress'] == old['stopAddress'] and
                                session['stopTarget'] == old['stopTarget'], 'semaphore SDK completion/rejection mismatch')
                check('clock', 'PreparedMultimediaClockChecks.c', clock, True, defines['clock'],
                      expected=receipts['clock']['checks'][0]['result'])
                check('critical-default', 'PreparedCriticalDefaultChecks.c', default, True, defines['default'],
                      expected=expected_default)
                spin_image = out / (optimization + '-spin-kernel32.dll')
                growth_image = out / (optimization + '-growth-kernel32.dll')
                check('critical-spin', 'PreparedCriticalSpinChecks.c', spin, True, defines['spin'],
                      [spin_image], expected_spin)
                check('critical-growth', 'PreparedCriticalRegistryGrowthChecks.c', spin, True, defines['spin'],
                      [growth_image], expected_growth)
                require(spin_image.read_bytes() == growth_image.read_bytes(), 'root builtin module images differ')
                check('critical-public', 'PreparedCriticalRegistryPublicChecks.c', public,
                      expected=receipts['public']['proof'])
            sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'iphoneos-sdk').strip()
            for name in ('PreparedPE.c', 'PreparedWin32.c'):
                run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                     '-target', 'arm64-apple-ios18.0', '-isysroot', sdk, '-I', windows,
                     '-c', windows / name, '-o', out / (name + '-arm64.o')], name + '-arm64-build')
            require(all(sha(ROOT / name) == digest and sha(out / 'sources' / name) == digest
                        for name, digest in report['sourceSHA256'].items()), 'root/staged sources changed during checks')
            require(all(sha(ROOT / name) == digest for name, digest in report['inputReceiptSHA256'].items()),
                    'fixture qualification receipt changed during checks')
            require(all(sha(out / name) == digest for name, digest in report['fixtureInputSHA256'].items()),
                    'sealed owned fixture input changed during checks')
            report.update(status='CURRENT_ROOT_WIN32_FOUR_FEATURES_AND_REJECTIONS_QUALIFIED_NOT_GAMEPLAY',
                          stage='complete', currentRootSourcesCompiled=True, rootAndStagedSourcesUnchanged=True,
                          kernelExportImagesMatch=True, largestSDKInitialization=193)
        except BaseException as error:
            report['failure'] = type(error).__name__ + ': ' + str(error)
            raise
        finally:
            report['finishedUTC'] = stamp()
            report['artifactSHA256'] = {str(path.relative_to(out)): sha(path) for path in sorted(out.rglob('*'))
                                       if path.is_file() and path != out / 'receipt.json'}
            save()
            log.write(('JSNOW CURRENT ROOT WIN32 INTEGRATION DONE ' + report['status'] + ' lane released\n').encode())
            log.flush()
    print(json.dumps(dict(status=report['status'], componentExecutions=len(report['checks']),
                          originalGameExecuted=False, phoneUsed=False)))


if __name__ == '__main__':
    main()
