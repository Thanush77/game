#!/usr/bin/env python3
"""Fresh original-entry replay with only five paired post-stop observations added."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import time
from jsnow_object_dependencies import ROOT, BASE, BUILD, PRIOR, PLAN, sha, read, load_plan, derive, validate_capture
import check_jsnow_constructor_batch_model as core
from compare_jsnow_object_reset_progress import load_inputs, compare


def stamp(): return datetime.now(timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve(); out.relative_to(BASE)
    plan = load_plan(); plan_sha = sha(PLAN)
    prior = read(PRIOR / 'receipt.json'); core.verify_files(PRIOR, prior)
    build = read(BUILD / 'receipt.json')
    assert prior['status'] == 'ORIGINAL_GTA_OBJECT_RESET_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert prior['comparison']['all27027PriorAPIRecordsCompared']
    assert sha(BUILD / 'owned-startup') == prior['hostSHA256']
    for name, digest in prior['compiledRuntimeSourceSHA256'].items(): assert sha(BUILD / 'sources' / name) == digest
    assert sha(BUILD / 'OwnedStartupConsumer.c') == prior['harnessSHA256']
    qp = BASE / 'object-dependencies-qualified-v1/receipt.json'; qualification = read(qp)
    core.verify_files(qp.parent, qualification)
    assert qualification['status'] == 'EXACT_TEN_READS_EXISTING_READER_PERMISSIONS_AND_PAIRED_VALIDATION_QUALIFIED_NOT_GAMEPLAY'
    assert qualification['planSHA256'] == plan_sha and len(qualification['checks']) == 2
    source = derive((BUILD / 'OwnedStartupConsumer.c').read_text(), plan, plan_sha)
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out.mkdir(exist_ok=False)
    excluded = {'result', 'commands', 'comparison', 'sourceSHA256', 'artifactSHA256', 'failure',
                'additionalBackendRecords', 'nativeBudgetDelta', 'apiDispatchDelta', 'buildProvenanceSHA256'}
    report = {k: v for k, v in prior.items() if k not in excluded and not k.endswith('ElapsedSeconds')}
    report.update(status='BUILDING_ORIGINAL_GTA_OBJECT_DEPENDENCY_CAPTURE', stage='host-build',
        startedUTC=stamp(), finishedUTC=None, previousStartupReceiptSHA256=sha(PRIOR / 'receipt.json'),
        qualifiedReadPlanSHA256=plan_sha, observationQualificationSHA256=sha(qp), commands=[],
        buildReusedWithoutRecompilation=False, hostBuildExecuted=True,
        harnessUnchanged=False, harnessUnchangedFromPrevious=False,
        harnessChange=dict(kind='five-paired-read-only-post-stop-dependency-ranges',
            previousHarnessSHA256=prior['harnessSHA256'], insideExistingFullCPUResultSnapshotCheck=True),
        actualCompiledSourceRoot=str(BUILD / 'sources'), compiledRuntimeChanged=False,
        guestExecutionCoverageChanged=False, newExecutionProgress=False,
        sourceSHA256={n: sha(ROOT / n) for n in ('Scripts/jsnow_object_dependencies.py',
            'Scripts/check_jsnow_object_dependencies.py', 'Scripts/capture_jsnow_object_dependencies.py')})
    lane = ROOT / 'Reports/local/wine-pipeline.log'; awake = None
    def store(): (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    def run(command, label, timeout):
        command = list(map(str, command)); report['commands'].append(command); report['stage'] = label; store()
        started = time.monotonic()
        with (out / (label + '.stdout')).open('w') as so, (out / (label + '.stderr')).open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, timeout=timeout, check=True)
        report[label + 'ElapsedSeconds'] = time.monotonic() - started; store()
    with lane.open('a') as f: f.write('\nJSNOW OBJECT DEPENDENCIES sole build/run lane ' + out.name + '\n')
    try:
        power = subprocess.check_output(['pmset', '-g', 'batt'], text=True)
        report['hostPowerSourceObservation'] = power
        command = ['/usr/bin/caffeinate', '-d', '-i', *(['-s'] if 'AC Power' in power else []), '-w', str(os.getpid())]
        awake = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        report['hostPowerAssertionCommand'] = command
        (out / 'OwnedStartupConsumer.c').write_text(source)
        report['harnessSHA256'] = sha(out / 'OwnedStartupConsumer.c')
        assert report['harnessSHA256'] == qualification['expectedHarnessSHA256']
        # All prepared objects, backend and runtime sources remain the sealed
        # original build inputs. Only the host observer consumer is recompiled.
        old_command = next(c for c in build['commands'] if '-o' in c and Path(c[c.index('-o') + 1]).name == 'owned-startup')
        command = list(old_command)
        command[command.index(str(BUILD / 'OwnedStartupConsumer.c'))] = str(out / 'OwnedStartupConsumer.c')
        command[command.index('-o') + 1] = str(out / 'owned-startup')
        changes = [(a, b) for a, b in zip(old_command, command, strict=True) if a != b]
        assert changes == [(str(BUILD / 'OwnedStartupConsumer.c'), str(out / 'OwnedStartupConsumer.c')),
                           (str(BUILD / 'owned-startup'), str(out / 'owned-startup'))]
        run(command, 'host-build', report['hostBuildDeadlineSeconds'])
        report['hostSHA256'] = sha(out / 'owned-startup')
        report['status'] = 'RUNNING_ORIGINAL_GTA_OBJECT_DEPENDENCY_CAPTURE'; store()
        command = list(prior['commands'][-1]); assert Path(command[0]).name == 'caffeinate'
        command[2] = str(out / 'owned-startup')
        run(command, 'reentry', report['processDeadlineSeconds'])
        raw = read(out / 'reentry.stdout'); report['result'] = raw; store()
        assert not raw['observationWallLimitReached'], 'Uninterrupted execution deadline required for this capture'
        for key in ('status', 'nativeInstructions', 'interpreterInstructions', 'apiCalls', 'resumeAddress',
                    'stopAddress', 'stopTarget', 'missingLibrary', 'missingFunction', 'exited', 'exitCode',
                    'instructionCeiling', 'apiTraceTruncated'):
            assert raw[key] == prior['result'][key], key
        report['matchedDependencyRanges'] = validate_capture(raw['objectResetDependenciesAtStop'], plan, plan_sha)
        assert raw['postStopCodeBandCPUResultAndSnapshotUnchanged']
        inputs = load_inputs()
        # The addition and its new bytes are validated independently above.
        # Historical comparators receive a disclosed observer-metadata view;
        # all actual API records and CPU/memory observations are retained.
        result_view = {k: v for k, v in raw.items() if k != 'objectResetDependenciesAtStop'}
        view = dict(report, result=result_view)
        for key in ('previousStartupReceiptSHA256', 'harnessSHA256', 'harnessChange',
                    'harnessUnchanged', 'harnessUnchangedFromPrevious'):
            view[key] = prior[key]
        proof = compare(inputs, view, inputs['manifest'], (BUILD / 'OwnedStartupConsumer.c').read_text())
        report['comparison'] = dict(**proof, observerMetadataViewDisclosed=True,
            rawStateOrAPIRecordsModified=False, postStopRangeAdditionSeparatelyValidated=True)
        report.update(status='ORIGINAL_GTA_PAIRED_OBJECT_DEPENDENCIES_CAPTURED_NOT_GAMEPLAY',
            nativeBudgetDelta=0, apiDispatchDelta=0, newExecutionProgress=False, stage='complete')
        original = Path(report['localInputBinding']['files'][0]['localPreparationFile'])
        assert sha(original) == report['gameSHA256']
        for name, digest in report['compiledRuntimeSourceSHA256'].items(): assert sha(BUILD / 'sources' / name) == digest
        for name, digest in report['sourceSHA256'].items(): assert sha(ROOT / name) == digest
    except BaseException as error:
        report['status'] = 'INCOMPLETE'; report['failure'] = type(error).__name__ + ': ' + str(error); raise
    finally:
        if awake is not None and awake.poll() is None: awake.terminate(); awake.wait(timeout=10)
        report['hostPowerAssertionReleased'] = True; report['finishedUTC'] = stamp()
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        store()
        with lane.open('a') as f: f.write('JSNOW OBJECT DEPENDENCIES DONE ' + report['status'] + ' lane released\n')
    print(json.dumps({k: report.get(k) for k in ('status', 'matchedDependencyRanges', 'host-buildElapsedSeconds', 'reentryElapsedSeconds')}), flush=True)


if __name__ == '__main__':
    main()
    import sys
    sys.stdout.flush(); sys.stderr.flush(); os._exit(0)
