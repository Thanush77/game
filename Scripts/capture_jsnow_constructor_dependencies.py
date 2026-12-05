#!/usr/bin/env python3
"""Capture original constructor direct dependencies with unchanged guest execution.

This adds no translated operations and expects no execution progress. It keeps
the original entry, all earlier observations, guards and bounds. New code bytes
are research intake, not executable coverage or a gameplay readiness signal.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time

from compare_jsnow_constructor_dependencies import ROOT, BASE, compare, load_dependencies, read, sha
from build_jsnow_constructor_dependencies_observer import derive
from jsnow_btr_provenance import verify


def stamp():
    return datetime.now(timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    inputs = load_dependencies()
    prior, old = BASE / 'gta-constructor-intake-startup-v1', inputs['before']
    checks_path = BASE / 'constructor-dependency-observer-qualified-v2/receipt.json'
    checks = read(checks_path)
    verify(checks_path.parent, checks)
    assert checks['status'] == 'EXACT_TWO_POLICY_BOUNDED_DEPENDENCY_READ_BATCHES_AND_COMPARISON_QUALIFIED_NOT_GAMEPLAY'
    assert len(checks['alteredEvidenceRejected']) >= 19
    assert checks['priorCaptureSHA256'] == inputs['beforeSHA256']
    assert checks['dependencyPlanSHA256'] == inputs['planSHA256']
    assert len(checks['nativeOwnedChecks']) == 2
    assert checks['expectedDerivedHarnessSHA256'] == inputs['expectedSourceSHA256']
    prepared = BASE / 'gta-stream-vtable-code-v1'
    manifest = inputs['inputs']['evidence']['manifest']
    original = Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == old['gameSHA256']
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(old['sourceSHA256']) | set(checks['sourceSHA256']) | set(inputs['plan']['sourceSHA256']) | {
        'Scripts/capture_jsnow_constructor_dependencies.py', 'Tests/PreparedConstructorIntake.h'}
    r = {k: old[k] for k in (
        'ownerHeapWordReads', 'ownerPrimaryModulePath', 'ownerRawCommandLine',
        'ownerSelectedExtraArguments', 'ownerEnvironment', 'ownerEnvironmentUTF16Hex',
        'ownerAnsiCodePage', 'explicitOwnerNlsProfile', 'ownerCPUProfile', 'instructionCeiling',
        'nativeWallSeconds', 'processDeadlineSeconds', 'targetFollowupInstructions', 'localInputBinding',
        'qualified235RecordAnchorSHA256', 'qualifiedPrefixAnchorSHA256', 'preparedReceiptSHA256',
        'comparisonChecksSHA256', 'twoStageQualificationSHA256', 'poolInitializationAggregateSHA256',
        'virtualMemoryQualificationSHA256', 'capacityQualificationSHA256', 'vmProfileQualificationSHA256',
        'streamVtableComparisonSHA256', 'streamVtablePreparationReceiptSHA256', 'memoryBTRQualificationSHA256',
        'gameSHA256', 'manifestSHA256', 'observationWindowChange', 'stagedObservationChange', 'guestVMProfile',
        'constructorIntakePlanSHA256', 'constructorIntakeQualificationSHA256')}
    r.update(status='BUILDING_ORIGINAL_GTA_CONSTRUCTOR_DEPENDENCIES', startedUTC=stamp(),
        previousStartupReceiptSHA256=inputs['beforeSHA256'], constructorCaptureComparisonSHA256=sha(checks_path),
        constructorDependencyPlanSHA256=inputs['planSHA256'],
        sourceSHA256={n: sha(ROOT / n) for n in sorted(names)}, commands=[],
        reusedTranslationObjectsSHA256={}, builtTranslationObjectsSHA256={},
        runtimeCSourcesUnchanged=True, compilerUnchanged=True, cpuProfileUnchanged=True,
        originalEntryRestarted=True, originalGuestInstructionsSkipped=0, guestCheckpointRestored=False,
        originalGamePatched=False, liveByteGuardsRequired=True, preparedDispatchUnchanged=True,
        priorSupportedOperationsIdentical=True, capturedCodeWindowsUnchanged=True,
        onlyObservedCodeCoverageChanged=False, onlyMissingPlaceholderReplaced=[], onlyNewEntryRootsAdded=[],
        existingEntryRootsPreserved=True, observationLimitsUnchangedFromPrevious=True,
        projectionQualificationEvidenceReusedNotRerun=True, startupComplete=False, graphicsInitialized=False,
        gameFrameProduced=False, gameplayQualified=False, phoneUsed=False, fps120Qualified=False,
        phone10PercentQualified=False, fiveHourHeatQualified=False)
    lane = ROOT / 'Reports/local/wine-pipeline.log'

    def store():
        (out / 'receipt.json').write_text(json.dumps(r, indent=2) + '\n')

    def run(command, label, timeout=300):
        command = list(map(str, command))
        r['commands'].append(command)
        r['stage'] = label
        store()
        start = time.monotonic()
        with (out / (label + '.stdout')).open('w') as so, (out / (label + '.stderr')).open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=timeout)
        r[label + 'ElapsedSeconds'] = time.monotonic() - start
        store()
        return (out / (label + '.stdout')).read_text()

    with lane.open('a') as log:
        log.write('\nJSNOW GTA CONSTRUCTOR DEPENDENCIES sole build/run lane ' + out.name + '\n')
    try:
        for name in sorted(names):
            destination = out / 'sources' / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(['cp', '-c', ROOT / name, destination], check=True)
        (out / 'reference-profile.h').write_bytes((prior / 'reference-profile.h').read_bytes())
        host = out / 'OwnedStartupConsumer.c'
        host.write_text(derive((prior / host.name).read_text(), inputs['plan'], inputs['planSHA256']))
        r.update(harnessSHA256=sha(host), harnessUnchanged=False, harnessUnchangedFromPrevious=False,
            harnessChange=dict(kind='two-existing-policy-post-stop-dependency-read-batches',
                previousHarnessSHA256=old['harnessSHA256'], planSHA256=inputs['planSHA256'],
                headerSHA256=sha(ROOT / 'Tests/PreparedConstructorIntake.h'), existing76Plus116ReadsPreserved=True,
                insideExistingFullCPUResultSnapshotCheck=True))
        assert r['harnessSHA256'] == inputs['expectedSourceSHA256']
        # Reuse every identical, sealed translation object. No guest code is
        # recompiled and no instruction or entry root is added in this run.
        cached = {Path(name).stem: (Path(name), digest) for name, digest in {
            **old['reusedTranslationObjectsSHA256'], **old['builtTranslationObjectsSHA256']}.items()}
        for name, digest in manifest['translationUnits'].items():
            assert sha(prepared / 'prepared' / name) == digest
            path, expected = cached[Path(name).stem]
            assert sha(path) == expected
            r['reusedTranslationObjectsSHA256'][str(path)] = expected
        assert not r['builtTranslationObjectsSHA256']
        phase = out / 'phase-checks'
        assert sha(prior / 'phase-checks') == old['artifactSHA256']['phase-checks']
        subprocess.run(['cp', '-c', prior / 'phase-checks', phase], check=True)
        previous = next(c for c in old['commands'] if Path(c[0]).name == 'phase-checks')
        r['optimizedFunctionChecks'] = json.loads(run([phase, *previous[1:]], 'phase-checks'))
        assert r['optimizedFunctionChecks'] == old['optimizedFunctionChecks']
        vm = BASE / 'virtual-memory-v4'
        vm_receipt = read(vm / 'receipt.json')
        assert sha(vm / 'receipt.json') == r['virtualMemoryQualificationSHA256']
        assert sha(vm / 'guards') == vm_receipt['artifactSHA256']['guards']
        r['optimizedGuardChecks'] = json.loads(run([vm / 'guards'], 'core-guards'))
        assert r['optimizedGuardChecks'] == old['optimizedGuardChecks']
        previous = next(c for c in old['commands'] if '-o' in c and Path(c[c.index('-o') + 1]).name == 'owned-startup')
        command = []
        for arg in previous:
            if arg.startswith(str(prior) + '/'):
                arg = str(out / Path(arg).relative_to(prior))
            if arg == str(prior):
                arg = str(out)
            command.append(arg)
        # Object paths in the previous command may live inside prior. Keep
        # those references unchanged; only host and source-copy paths change.
        for index, arg in enumerate(previous):
            if arg in r['reusedTranslationObjectsSHA256']:
                command[index] = arg
        assert command[command.index('-o') + 1] == str(out / 'owned-startup')
        assert str(host) in command
        assert command.count('-DJN_PREPARED_MAC_STARTUP_VM_2G=1') == 1
        run(command, 'host-build')
        r['hostSHA256'] = sha(out / 'owned-startup')
        assert all(sha(ROOT / name) == digest for name, digest in r['sourceSHA256'].items())
        r['status'] = 'RUNNING_ORIGINAL_GTA_CONSTRUCTOR_DEPENDENCIES'
        store()
        previous = next(c for c in old['commands'] if Path(c[0]).name == 'caffeinate')
        assert previous[-2:] == ['1000000', str(0x1108)]
        native = json.loads(run([*previous[:2], out / 'owned-startup', *previous[3:]], 'reentry', r['processDeadlineSeconds']))
        r['result'] = native
        r['finishedUTC'] = stamp()
        store()
        assert native['nativeInstructions'] <= r['instructionCeiling']
        if native['observationWallLimitReached']:
            r['status'] = 'ORIGINAL_GTA_CONSTRUCTOR_DEPENDENCIES_WALL_BOUND_NOT_GAMEPLAY'
        else:
            r['comparison'] = compare(inputs, r, host.read_text())
            r['nativeBudgetDelta'] = native['nativeInstructions'] - old['result']['nativeInstructions']
            r['apiDispatchDelta'] = native['apiCalls'] - old['result']['apiCalls']
            assert r['nativeBudgetDelta'] == r['apiDispatchDelta'] == 0
            r['status'] = 'ORIGINAL_GTA_CONSTRUCTOR_DEPENDENCIES_CAPTURED_SAME_EXECUTION_BOUNDARY_NOT_GAMEPLAY'
        assert sha(original) == r['gameSHA256']
        assert all(sha(ROOT / name) == digest for name, digest in r['sourceSHA256'].items())
        r['stage'] = 'complete'
    except BaseException as error:
        r['status'] = 'INCOMPLETE'
        r['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        r['finishedUTC'] = stamp()
        r['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*')
                               if p.is_file() and p.name != 'receipt.json'}
        store()
        with lane.open('a') as log:
            log.write('JSNOW GTA CONSTRUCTOR DEPENDENCIES DONE ' + r['status'] + ' lane released\n')
    print(json.dumps({k: r.get(k) for k in ('status', 'nativeBudgetDelta', 'apiDispatchDelta', 'reentryElapsedSeconds')}))


if __name__ == '__main__':
    main()
