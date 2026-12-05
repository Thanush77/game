#!/usr/bin/env python3
"""Sole-lane owned-static preparation proof; never run GTA or load native modules.

Stages a fresh frozen registry-runtime-v2 copy, then compiles/runs only the owned
real-core fixture at O1/O3 with ASan/UBSan. Failed directories are retained and
cannot be reused. This does not qualify generated/dlopen/artifact admission.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
from stage_jsnow_mac_preparation import validate_output_path, FROZEN
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
RECIPE = BASE / 'critical-registry-growth-qualified-v1'
SOURCE_NAMES = ('Scripts/check_jsnow_mac_preparation.py', 'Scripts/stage_jsnow_mac_preparation.py',
                'Tests/PreparedMacPreparation.h', 'Tests/PreparedMacPreparation.inc',
                'Tests/PreparedMacPreparationChecks.c')
STATUS = 'MAC_PREPARATION_OWNED_STATIC_CORE_STATE_AND_REJECTIONS_CHECKED_NOT_GTA_OR_ARTIFACT_ADMISSION'
EXPECTED = dict(ownedStaticModulesBeforeEntryVsIncremental=True, nativeInstructions=21, apiCalls=1,
                admissionChecks=29, rejections=23, fullStateAndMemoryPreservedAcrossAdmission=True,
                repeatedCallsAndCrossModuleReturns=True, terminalGuardsAndBackendErrorsLatched=True,
                cancelledAtPauseAndBudgetHookLatched=True, cancellationPrecedesPreparationBounds=True,
                exitedOrderingUnchanged=True,
                cumulativeDeadlinesAndBudgets=True, bakingWaitCountsTowardDeadline=True,
                rootDescriptorTrust='sealed-owned-source-only-no-manifest-reader',
                instructionCeilingMaximum=18000000000, staticInstructionCeiling=131072,
                nativeWallSecondsMaximum=1485, processSecondsMaximum=1500,
                nativeArtifactAdmissionComplete=False, qualificationReceiptAdmissionComplete=False,
                dlopenImplemented=False, mechanismUsableForGTA=False, gameplay=False)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def seal(folder):
    return {str(path.relative_to(folder)): sha(path) for path in folder.rglob('*') if path.is_file()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    # No subprocess, mkdir, temporary file or mutation is used for these
    # rejection controls. resolve() also checks the destination of symlinks.
    path_rejections = []
    for name, path in (('frozen-root', FROZEN), ('frozen-child', FROZEN / 'never-created'),
                       ('normalized-frozen-child', FROZEN / 'unused/../never-created')):
        try:
            validate_output_path(path)
        except ValueError as error:
            assert str(error) == 'Protected frozen runtime subtree'
            path_rejections.append(name)
        else:
            raise AssertionError('Protected output path accepted: ' + name)
    out = validate_output_path(args.output)
    out.mkdir()
    source = {name: sha(ROOT / name) for name in SOURCE_NAMES}
    report = dict(status='INCOMPLETE', sourceSHA256=source, commands=[], checks=[],
                  ownedSyntheticGuestOnly=True, originalGTAExecuted=False, phoneUsed=False,
                  nativeArtifactAdmissionComplete=False, qualificationReceiptAdmissionComplete=False,
                  dlopenImplemented=False, mechanismUsableForGTA=False, gameFrameProduced=False,
                  fullGeneratedStaticReplayQualified=False, originalGamePatched=False,
                  rootRuntimeEdited=False, frozenRuntimeEdited=False, compilerChanged=False,
                  descriptorTrust='sealed-owned-source-only-no-manifest-reader',
                  protectedOutputPathRejections=path_rejections, protectedOutputPathChecksReadOnly=True,
                  bakingWaitExcludedFromDeadlines=False)
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    lane_owned = False

    def run(command, folder, label, commands, timeout=180):
        command = list(map(str, command))
        commands.append(command)
        try:
            result = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired as error:
            (folder / (label + '.stdout')).write_bytes(error.stdout or b'')
            (folder / (label + '.stderr')).write_bytes(error.stderr or b'')
            raise
        (folder / (label + '.stdout')).write_bytes(result.stdout)
        (folder / (label + '.stderr')).write_bytes(result.stderr)
        assert result.returncode == 0, (label, result.returncode, result.stderr[-2000:])
        return result.stdout

    try:
        busy_names = {'owned-startup', 'clang', 'clang++', 'ld', 'make', 'cmake',
                      'xcodebuild', 'swiftc', 'swift-frontend'}
        processes = subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()
        report['busyProcesses'] = [name.strip() for name in processes if Path(name.strip()).name in busy_names]
        report['pipelineTailAtPreflight'] = lane.read_text().strip().splitlines()[-1]
        assert not report['busyProcesses'], 'Sole build/run lane is occupied'
        assert report['pipelineTailAtPreflight'].endswith('lane released')
        with lane.open('a') as log:
            log.write('\nJSNOW MAC PREPARATION OWNED STATIC sole build lane ' + out.name + '\n')
        lane_owned = True
        # The retained successful recipe proves the dependency shape. Never
        # reuse its .o files or require current root to match its old snapshot.
        recipe_path = RECIPE / 'receipt.json'
        recipe = json.loads(recipe_path.read_text())
        assert recipe['status'] == 'GROWABLE_MODERN_CRITICAL_REGISTRY_SDK_FAILURE_AND_LIFETIME_QUALIFIED_NOT_GAMEPLAY'
        commands = [command for command in recipe['commands']
                    if any('PreparedCriticalRegistryGrowthChecks.c' in str(part) for part in command)]
        assert len(commands) == 2 and all(command[:2] == ['xcrun', 'clang'] for command in commands)
        assert {level for command in commands for level in command if level in ('-O1', '-O3')} == {'-O1', '-O3'}
        for command in commands:
            assert all(any(Path(part).name == name for part in command)
                       for name in ('PreparedGDI.c.o', 'PreparedText.m.o'))
            assert [command[n + 1] for n, part in enumerate(command[:-1]) if part == '-framework'] == [
                'CoreGraphics', 'CoreText', 'CoreFoundation']
            assert '-pthread' in command
        evidence = {str(recipe_path.relative_to(ROOT)): sha(recipe_path)}
        for name in ('sources/Tests/PreparedCriticalRegistryGrowthChecks.c',
                     'sources/jsnow/Windows/PreparedGDI.c', 'sources/jsnow/Windows/PreparedText.m'):
            path = RECIPE / name
            assert sha(path) == recipe['artifactSHA256'][name]
            evidence[str(path.relative_to(ROOT))] = sha(path)
        report['dependencyRecipeEvidenceSHA256'] = evidence
        staged = out / 'stage'
        run([sys.executable, '-B', ROOT / 'Scripts/stage_jsnow_mac_preparation.py', '--output', staged],
            out, 'stage', report['commands'])
        staged_receipt_path = staged / 'receipt.json'
        staged_receipt = json.loads(staged_receipt_path.read_text())
        assert staged_receipt['status'] == 'MAC_PREPARATION_OWNED_STATIC_EXPERIMENT_STAGED_NOT_COMPILED_OR_QUALIFIED'
        assert staged_receipt['ownedStaticPointersOnly'] and not staged_receipt['mechanismUsableForGTA']
        assert all(sha(staged / name) == digest for name, digest in staged_receipt['artifactSHA256'].items())
        report['stagingReceiptSHA256'] = sha(staged_receipt_path)
        staged_inputs = {str((staged / name).relative_to(ROOT)): digest
                         for name, digest in staged_receipt['artifactSHA256'].items()}
        staged_inputs[str(staged_receipt_path.relative_to(ROOT))] = report['stagingReceiptSHA256']
        report['stagedInputSHA256'] = staged_inputs
        report['frozenRuntimeSHA256'] = staged_receipt['frozenRuntimeSHA256']
        report['runtimeBinding'] = staged_receipt['runtimeBinding']
        # Seal the checker itself alongside the independently sealed stage.
        target = out / 'sources/Scripts/check_jsnow_mac_preparation.py'
        target.parent.mkdir(parents=True)
        target.write_bytes((ROOT / 'Scripts/check_jsnow_mac_preparation.py').read_bytes())
        for level in ('O1', 'O3'):
            folder = out / level
            folder.mkdir()
            flags = ['-std=c11', '-' + level, '-g', '-Wall', '-Wextra', '-Werror',
                     '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined',
                     '-fno-omit-frame-pointer', '-fno-lto', '-I', str(staged / 'jsnow/Windows')]
            check = dict(status='INCOMPLETE', optimization=level, flags=flags, commands=[],
                         sourceSHA256=source, stagedInputSHA256=staged_inputs,
                         ownedStaticPointersOnly=True, originalGTAExecuted=False,
                         nativeArtifactAdmissionComplete=False, qualificationReceiptAdmissionComplete=False,
                         dlopenImplemented=False, mechanismUsableForGTA=False)
            try:
                objects = []
                for name in ('PreparedGDI.c', 'PreparedText.m'):
                    obj = folder / (name + '.o')
                    run(['xcrun', 'clang', *flags, '-c', staged / 'jsnow/Windows' / name, '-o', obj],
                        folder, name + '-build', check['commands'])
                    objects.append(obj)
                binary = folder / 'owned-mac-preparation'
                run(['xcrun', 'clang', *flags, staged / 'Tests/PreparedMacPreparationChecks.c', *objects,
                     '-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation',
                     '-pthread', '-o', binary], folder, 'fixture-build', check['commands'])
                result = json.loads(run([binary], folder, 'fixture-run', check['commands']))
                assert result == EXPECTED, result
                assert all(sha(ROOT / name) == digest for name, digest in source.items())
                assert all(sha(ROOT / name) == digest for name, digest in staged_inputs.items())
                check.update(status=STATUS, result=result)
                report['checks'].append(dict(optimization=level, status=STATUS, result=result))
            except BaseException as error:
                check['failure'] = type(error).__name__ + ': ' + str(error)
                raise
            finally:
                check['artifactSHA256'] = seal(folder)
                (folder / 'receipt.json').write_text(json.dumps(check, indent=2) + '\n')
        assert all(sha(ROOT / name) == digest for name, digest in source.items())
        assert all(sha(ROOT / name) == digest for name, digest in staged_inputs.items())
        assert all(sha(ROOT / name) == digest for name, digest in evidence.items())
        report['status'] = STATUS
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['artifactSHA256'] = seal(out)
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
        if lane_owned:
            with lane.open('a') as log:
                log.write('JSNOW MAC PREPARATION OWNED STATIC DONE ' + report['status'] + ' lane released\n')
    print(json.dumps(dict(status=report['status'], checks=report['checks'],
                          mechanismUsableForGTA=False, nativeArtifactAdmissionComplete=False)))


if __name__ == '__main__':
    main()
