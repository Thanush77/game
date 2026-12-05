#!/usr/bin/env python3
"""Restart original GTA with independently qualified bounded word reads.

Only the declared guest heap read policy changes. Original bytes, translated
instructions, execute/stale-code checks, writes and safety budgets are retained.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time

from compare_jsnow_global_cookie_startup import compare_prefix

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['checks', 'analysis', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    checks, analysis = read(args.checks), read(args.analysis)
    prior = BASE / 'gta-heap-observation-v1'
    old = read(prior / 'receipt.json')
    base = BASE / 'gta-argument-cleanup-startup-v1'
    initial = read(base / 'receipt.json')
    assert checks['status'] == 'EXPLICIT_BOUNDED_ALIGNED_PROCESS_HEAP_WORD_READS_QUALIFIED_WITH_STRICT_DEFAULT_NOT_GAMEPLAY'
    assert checks['priorCaptureSHA256'] == analysis['captureReceiptSHA256'] == sha(prior / 'receipt.json')
    assert checks['analysisSHA256'] == sha(args.analysis)
    assert analysis['unchangedOriginalBoundary'] and analysis['nulIsInsideRequestedObject']
    assert old['status'] == 'ACTUAL_ORIGINAL_GTA_CHECKED_READ_FAULT_HEAP_OBSERVED_WITHOUT_RUNTIME_CHANGES_NOT_GAMEPLAY'
    assert old['sameOriginalExecutionBoundary'] and old['previousStartupReceiptSHA256'] == sha(base / 'receipt.json')
    assert len(checks['peChecks']) == 20 and len(checks['checks']) == len(checks['regressions']) == 2
    for name, digest in checks['artifactSHA256'].items():
        assert sha(args.checks.parent / name) == digest, name
    for name, digest in checks['sourceSHA256'].items():
        assert sha(ROOT / name) == digest, name
    changed = set(checks['intentionalChangedRuntimeSources'])
    assert changed == {'jsnow/Windows/PreparedWin32.c', 'jsnow/Windows/PreparedWin32.h'}
    before = BASE / 'heap-word-before-v1'
    assert sha(before / 'manifest.json') == checks['beforeManifestSHA256']
    for directory, record in [(prior, old), (base, initial)]:
        for name, digest in record['artifactSHA256'].items():
            assert sha(directory / name) == digest, name
        for name, digest in record['sourceSHA256'].items():
            assert sha(directory / 'sources' / name) == digest, name
            assert sha(before / name if name in changed else ROOT / name) == digest, name
    recipe_path = BASE / 'gta-argument-cleanup-code-v1/receipt.json'
    recipe = read(recipe_path)
    manifest = read(recipe_path.parent / 'prepared/manifest.json')
    assert sha(recipe_path) == old['preparedReceiptSHA256'] == initial['preparedReceiptSHA256']
    assert sha(recipe_path.parent / 'prepared/manifest.json') == old['manifestSHA256']
    assert manifest['preparedInstructionGuardVersion'] == 2 and not manifest['runtimeCodeGeneration']
    for name, digest in recipe['artifactSHA256'].items():
        assert sha(recipe_path.parent / name) == digest, name
    original = Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == old['gameSHA256'] == manifest['inputSHA256']
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(name.strip()).name in busy for name in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(checks['sourceSHA256']) | {str(Path(__file__).resolve().relative_to(ROOT))}
    report = dict(status='BUILDING_ORIGINAL_GTA_BOUNDED_HEAP_WORD_READS', stage='freeze',
        startedUTC=datetime.now(timezone.utc).isoformat(), previousStartupReceiptSHA256=sha(prior / 'receipt.json'),
        previousVerifiedAnalysisSHA256=sha(args.analysis), qualificationSHA256=sha(args.checks),
        preparedReceiptSHA256=sha(recipe_path), manifestSHA256=old['manifestSHA256'], gameSHA256=old['gameSHA256'],
        localInputBinding=old['localInputBinding'], sourceSHA256={name: sha(ROOT / name) for name in sorted(names)},
        commands=[], intentionalChangedRuntimeSources=sorted(changed), ownerHeapWordReads=True,
        previousOwnerHeapWordReads=False, boundedReadPolicyChangedExplicitly=True, requestedSizeAndWritesUnchanged=True,
        reusedTranslationObjectsSHA256={**initial['reusedTranslationObjectsSHA256'], **initial.get('builtTranslationObjectsSHA256', {})},
        originalEntryRestarted=True, originalGuestInstructionsSkipped=0, guestCheckpointRestored=False,
        originalGamePatched=False, liveByteGuardsRequired=True, runtimeCSourcesUnchanged=False,
        executeAndCodePermissionsUnchanged=True, instructionCeiling=old['instructionCeiling'],
        nativeWallSeconds=old['nativeWallSeconds'], processDeadlineSeconds=old['processDeadlineSeconds'],
        targetFollowupInstructions=old['targetFollowupInstructions'], phoneUsed=False, startupComplete=False,
        graphicsInitialized=False, gameplayQualified=False, fps120Qualified=False, phone10PercentQualified=False,
        fiveHourHeatQualified=False)
    for name in ['ownerPrimaryModulePath', 'ownerRawCommandLine', 'ownerSelectedExtraArguments', 'ownerEnvironment',
                 'ownerEnvironmentUTF16Hex', 'ownerAnsiCodePage', 'explicitOwnerNlsProfile']:
        report[name] = old[name]
    lane = ROOT / 'Reports/local/wine-pipeline.log'

    def store():
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')

    def run(command, label, timeout=300):
        command = list(map(str, command))
        report['commands'].append(command)
        report['stage'] = label
        store()
        started = time.monotonic()
        with (out / (label + '.stdout')).open('w') as stdout, (out / (label + '.stderr')).open('w') as stderr:
            subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, check=True, timeout=timeout)
        report[label + 'ElapsedSeconds'] = time.monotonic() - started
        store()
        return (out / (label + '.stdout')).read_text()

    lane.open('a').write('\nJSNOW GTA bounded heap word reads sole build/run lane ' + out.name + '\n')
    try:
        for name in names:
            p = out / 'sources' / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes((ROOT / name).read_bytes())
        for path, digest in report['reusedTranslationObjectsSHA256'].items():
            assert sha(path) == digest, path
        original_harness = (base / 'OwnedStartupProfile.c').read_text()
        assert sha(base / 'OwnedStartupProfile.c') == initial['copiedHarnessSHA256']
        anchor = '    if(!jn_prepared_win32_configure_ansi_code_page(windows,1252))return 3;\n'
        assert original_harness.count(anchor) == 1
        harness = out / 'OwnedStartupHeapWordReads.c'
        harness.write_text(original_harness.replace(anchor, anchor + '    if(!jn_prepared_win32_configure_heap_word_reads(windows,1))return 3;\n', 1))
        report['previousCopiedHarnessSHA256'] = initial['copiedHarnessSHA256']
        report['copiedHarnessSHA256'] = sha(harness)
        previous = next(c for c in initial['commands'] if '-o' in c and Path(c[c.index('-o') + 1]).name == 'owned-startup')
        command = []
        for value in previous:
            if value.startswith(str(base / 'sources') + '/'):
                value = str(out / 'sources' / Path(value).relative_to(base / 'sources'))
            if value == str(base / 'OwnedStartupProfile.c'):
                value = str(harness)
            command.append(value)
        command[command.index('-o') + 1] = str(out / 'owned-startup')
        run(command, 'host-build')
        report['hostSHA256'] = sha(out / 'owned-startup')
        assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
        previous_run = next(c for c in initial['commands'] if Path(c[0]).name == 'caffeinate')
        assert previous_run[1] == '-i' and Path(previous_run[2]).name == 'owned-startup'
        command = [*previous_run[:2], str(out / 'owned-startup'), *previous_run[3:]]
        report['status'] = 'RUNNING_ORIGINAL_GTA_BOUNDED_HEAP_WORD_READS'
        store()
        result = json.loads(run(command, 'reentry', old['processDeadlineSeconds']))
        report['result'] = result
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        assert result['nativeInstructions'] <= old['instructionCeiling'] and not result['interpreterInstructions'] and not result['apiTraceTruncated']
        report['prefixComparison'] = compare_prefix(old, report, manifest)
        report['newBackendRecords'] = result['apiTrace'][len(old['result']['apiTrace']):]
        report['nativeBudgetDelta'] = result['nativeInstructions'] - old['result']['nativeInstructions']
        report['apiDispatchDelta'] = result['apiCalls'] - old['result']['apiCalls']
        report['previousFaultAdvanced'] = report['nativeBudgetDelta'] > 0 and result['resumeAddress'] != old['result']['resumeAddress']
        report['status'] = ('ORIGINAL_GTA_BOUNDED_HEAP_WORD_READ_REPLAY_WALL_BOUND_NOT_GAMEPLAY' if result['observationWallLimitReached']
                            else 'ORIGINAL_GTA_BOUNDED_HEAP_WORD_READ_REPLAY_OBSERVED_NOT_GAMEPLAY')
        assert sha(original) == old['gameSHA256'] and all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
        report['stage'] = 'complete'
    except BaseException as error:
        report['status'] = 'INCOMPLETE'
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        store()
        lane.open('a').write('JSNOW GTA bounded heap word reads DONE ' + report['status'] + ' lane released\n')
    print(json.dumps({key: report.get(key) for key in ['status', 'previousFaultAdvanced', 'nativeBudgetDelta', 'apiDispatchDelta', 'reentryElapsedSeconds']}))


if __name__ == '__main__':
    main()
