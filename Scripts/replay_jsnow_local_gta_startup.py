#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay an unchanged, sealed local GTA startup build after an interrupted run.

No build, checkpoint restore, new game bytes or limit change. The Mac's normal
idle-sleep assertion lasts only for this child. Lid closure and thermal policy
remain under macOS control.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qualified-build', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    prior_dir = args.qualified_build.resolve()
    prior = read(prior_dir / 'receipt.json')
    assert prior['status'] == 'LOCAL_GTA_BOUNDED_STARTUP_WALL_LIMIT_NOT_GAMEPLAY'
    assert prior['stage'] == 'complete' and not prior.get('failure')
    assert prior['result']['observationWallLimitReached']
    assert prior['instructionCeiling'] == 18000000000
    assert prior['nativeWallSeconds'] == 1485 and prior['processDeadlineSeconds'] == 1500
    assert prior['targetFollowupInstructions'] == 100000
    assert prior['originalEntryRestarted'] and not prior['guestCheckpointRestored']
    assert not prior['originalGamePatched'] and prior['liveByteGuardsRequired']
    for name, digest in prior['artifactSHA256'].items():
        assert sha(prior_dir / name) == digest, name
    for name, digest in prior['sourceSHA256'].items():
        assert sha(prior_dir / 'sources' / name) == digest, name
        assert sha(ROOT / name) == digest, name
    host = prior_dir / 'owned-startup'
    assert sha(host) == prior['hostSHA256']
    originals = prior['localInputBinding']['files']
    assert originals[0]['path'] == 'GTA5.exe'
    for item in originals:
        assert sha(item['localPreparationFile']) == item['sha256']
    assert originals[0]['sha256'] == prior['gameSHA256']
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    assert not any(Path(line.strip()).name in busy for line in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(prior['sourceSHA256']) | {str(Path(__file__).resolve().relative_to(ROOT))}
    for name in names:
        destination = out / 'sources' / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((ROOT / name).read_bytes())
    report = {key: prior[key] for key in (
        'preparedReceiptSHA256', 'instructionQualificationSHA256', 'previousStartupReceiptSHA256',
        'gameSHA256', 'manifestSHA256', 'localInputBinding', 'instructionCeiling',
        'nativeWallSeconds', 'processDeadlineSeconds', 'targetFollowupInstructions',
        'originalEntryRestarted', 'originalGuestInstructionsSkipped', 'guestCheckpointRestored',
        'originalGamePatched', 'liveByteGuardsRequired', 'qualifiedPrefixEvidenceReused',
        'runtimeCSourcesUnchanged', 'compilerInstructionAddition', 'optimizedFunctionChecks',
        'optimizedGuardChecks', 'copiedHarnessSHA256', 'hostSHA256')}
    report.update(status='RUNNING_LOCAL_GTA_ORIGINAL_STARTUP', stage='reentry',
                  startedUTC=datetime.now(timezone.utc).isoformat(),
                  qualifiedBuildReceiptSHA256=sha(prior_dir / 'receipt.json'),
                  reusedHostPath=str(host), noRecompilation=True,
                  idleSleepAssertion='caffeinate -i; no lid/thermal-policy override',
                  sourceSHA256={name: sha(ROOT / name) for name in sorted(names)},
                  startupComplete=False, graphicsInitialized=False, gameplayQualified=False,
                  phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False,
                  fiveHourHeatQualified=False)
    command = ['/usr/bin/caffeinate', '-i', str(host), 'GTA5.exe', '18000000000',
               '58895291', '58895291', '1485', '100000']
    report['commands'] = [command]

    def store():
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')

    def power(label):
        for mode in ('batt', 'therm', 'assertions'):
            result = subprocess.run(['pmset', '-g', mode], capture_output=True, text=True, check=True)
            (out / (label + '-' + mode + '.txt')).write_text(result.stdout)

    lane = ROOT / 'Reports/local/wine-pipeline.log'
    report['pipelineLogPriorTail'] = lane.read_text().splitlines()[-4:]
    store()
    with lane.open('a') as stream:
        stream.write('\nJSNOW LOCAL GTA sealed replay sole run lane ' + out.name + '\n')
    try:
        power('before')
        # Preserve only relevant power events, not unrelated account/system logs.
        logs = subprocess.check_output(['pmset', '-g', 'log'], text=True)
        start_local = datetime.fromisoformat(prior['startedUTC']).astimezone().strftime('%Y-%m-%d %H:%M:%S')
        finish_local = datetime.fromisoformat(prior['finishedUTC']).astimezone().strftime('%Y-%m-%d %H:%M:%S')
        events = [line for line in logs.splitlines() if start_local <= line[:19] <= finish_local
                  and any(word in line for word in (' Sleep ', ' Wake ', ' DarkWake ', 'Clamshell Sleep', 'Thermal Emergency'))]
        (out / 'previous-run-power-events.txt').write_text('\n'.join(events) + '\n')
        began = time.monotonic()
        with (out / 'reentry.stdout').open('w') as stdout, (out / 'reentry.stderr').open('w') as stderr:
            subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, check=True, timeout=1500)
        report['reentryElapsedSeconds'] = time.monotonic() - began
        result = read(out / 'reentry.stdout')
        report['result'] = result
        assert result['nativeInstructions'] <= 18000000000 and not result['interpreterInstructions']
        assert not result['apiTraceTruncated']
        old_prefix, new_prefix = prior['result']['sliceSamples'][:-1], result['sliceSamples'][:-1]
        common = min(len(old_prefix), len(new_prefix))
        assert new_prefix[:common] == old_prefix[:common]
        report['previousInterruptedPrefixSamplesMatched'] = common
        if result['observationWallLimitReached']:
            report['status'] = 'LOCAL_GTA_BOUNDED_STARTUP_WALL_LIMIT_NOT_GAMEPLAY'
        else:
            # The primary FLS capture is a completed original-entry oracle for
            # representative early states, not a complete Windows/game oracle.
            capture = ROOT / 'Reports/local/jsnow-gta-intake-20261109/gta-local-fls-continuation-v3/receipt.json'
            assert sha(capture) == report['previousStartupReceiptSHA256']
            baseline = read(capture)['result']
            baseline_prefix = baseline['sliceSamples'][:-1]
            assert new_prefix[:len(baseline_prefix)] == baseline_prefix
            fls = result['apiTrace'][76]
            assert fls['function'] == 'FlsAlloc' and fls['handled'] == 1 and fls['raxAfter'] == '0x1'
            report['recordedPrefixSamplesMatched'] = len(baseline_prefix)
            report['previousCodeBoundaryAdvanced'] = (result['nativeInstructions'] > baseline['nativeInstructions']
                                                     and result['resumeAddress'] != baseline['resumeAddress'])
            report['reachedHeapAllocCalls'] = [call for call in result['apiTrace'][77:] if call['function'] == 'HeapAlloc']
            report['status'] = 'LOCAL_GTA_REACHED_HELPER_REPLAY_OBSERVED_NOT_GAMEPLAY'
        assert sha(host) == report['hostSHA256']
        assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
        assert all(sha(item['localPreparationFile']) == item['sha256'] for item in originals)
        report['stage'] = 'complete'
    except BaseException as error:
        report.update(status='INCOMPLETE', failure=type(error).__name__ + ': ' + str(error))
        raise
    finally:
        power('after')
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(path.relative_to(out)): sha(path) for path in out.rglob('*')
                                    if path.is_file() and path.name != 'receipt.json'}
        store()
        with lane.open('a') as stream:
            stream.write('JSNOW LOCAL GTA sealed replay DONE ' + report['status'] + ' lane released\n')
    print(json.dumps({key: report.get(key) for key in ('status', 'previousCodeBoundaryAdvanced', 'reentryElapsedSeconds')}))


if __name__ == '__main__':
    main()
