#!/usr/bin/env python3
"""Replay the captured three-word initializer with the qualified 235-record comparison."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time
from compare_jsnow_vm_progress import compare_prefix

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
def read(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def stamp(): return datetime.now(timezone.utc).isoformat()


def verify(folder, record):
    for n, d in record.get('artifactSHA256', {}).items(): assert sha(folder / n) == d, n
    for n, d in record['sourceSHA256'].items():
        if sha(ROOT / n) == d: continue
        assert n == 'Scripts/replay_jsnow_vm_forwarder.py', n
        frozen = BASE / 'vm-forwarder-driver-before-v2'
        index = read(frozen / 'manifest.json')
        assert index['captureReceiptSHA256'] == sha(BASE / 'gta-vm-forwarder-startup-v1/receipt.json')
        assert index['filesSHA256'][n] == sha(frozen / n) == d
        assert sha(folder / 'sources' / n) == d, n


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('prepared', 'comparison-checks', 'output'):
        p.add_argument('--' + name, type=Path, required=True)
    a = p.parse_args()
    prior = BASE / 'gta-vm-forwarder-startup-v1'
    old_path = prior / 'receipt.json'
    old = read(old_path)
    analysis_path = BASE / 'vm-forwarder-investigation-v1.json'
    analysis = read(analysis_path)
    baseline_path = BASE / 'gta-cpuid-startup-v1/receipt.json'
    baseline = read(baseline_path)
    prepared = a.prepared.resolve()
    recipe = read(prepared / 'receipt.json')
    manifest = read(prepared / 'prepared/manifest.json')
    old_manifest_path = BASE / 'gta-vm-forwarder-code-v2/prepared/manifest.json'
    old_manifest = read(old_manifest_path)
    comparison = read(a.comparison_checks)
    assert old['status'] == 'INCOMPLETE' and old['failure'] == "KeyError: 'finishedUTC'"
    assert read(prior / 'reentry.stdout') == old['result']
    assert analysis['status'] == 'ACTUAL_GTA_SECOND_VM_ALLOCATION_AND_PRIOR_CONSUMER_STATE_VERIFIED_NOT_GAMEPLAY'
    assert analysis['captureReceiptSHA256'] == sha(old_path)
    assert recipe['status'] == 'ACTUAL_GTA_THREE_WORD_ZERO_INITIALIZER_PREPARED_NOT_EXECUTED'
    assert recipe['captureReceiptSHA256'] == sha(old_path) and recipe['analysisSHA256'] == sha(analysis_path)
    assert recipe['manifestSHA256'] == sha(prepared / 'prepared/manifest.json')
    assert recipe['priorSupportedOperationsIdentical'] and recipe['entryRootsUnchanged']
    assert not recipe['runtimeChanged'] and not recipe['compilerChanged']
    assert manifest['binaryAssets'] == old_manifest['binaryAssets']
    assert manifest['preparedInstructionGuardVersion'] == 2 and not manifest['runtimeCodeGeneration']
    for n, op in old_manifest['operations'].items():
        current = manifest['operations'][n]
        if current != op:
            assert int(n) == 0x1407d7380 - 0x140000000
            assert op['control'] == 'unsupported' and op['codeWindowRequired']
            assert current['bytes'] == current['guardExpectedBytes'] == '33c0'
    assert comparison['status'] == 'VM_235_RECORD_COMPARISON_QUALIFIED_NOT_GAMEPLAY'
    assert comparison['captureReceiptSHA256'] == sha(old_path)
    assert comparison['captureAnalysisSHA256'] == sha(analysis_path)
    assert comparison['baselineReceiptSHA256'] == sha(baseline_path)
    assert comparison['manifestSHA256'] == sha(prepared / 'prepared/manifest.json')
    assert len(comparison['alteredEvidenceRejected']) == 14
    for folder, record in ((prior, old), (prepared, recipe), (analysis_path.parent, analysis),
                           (a.comparison_checks.parent, comparison)):
        verify(folder, record)
    assert compare_prefix(baseline, old, old, manifest) == comparison['identityComparison']
    original = Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == old['gameSHA256']
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out = a.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(old['sourceSHA256']) | set(recipe['sourceSHA256']) | set(comparison['sourceSHA256']) | {
        'Scripts/replay_jsnow_zero_initializer.py'}
    r = {k: old[k] for k in ('ownerHeapWordReads', 'ownerPrimaryModulePath', 'ownerRawCommandLine',
        'ownerSelectedExtraArguments', 'ownerEnvironment', 'ownerEnvironmentUTF16Hex', 'ownerAnsiCodePage',
        'explicitOwnerNlsProfile', 'ownerCPUProfile', 'instructionCeiling', 'nativeWallSeconds',
        'processDeadlineSeconds', 'targetFollowupInstructions', 'localInputBinding')}
    r.update(status='BUILDING_ORIGINAL_GTA_ZERO_INITIALIZER', startedUTC=stamp(),
        previousStartupReceiptSHA256=sha(old_path), previousRawReportingAssertionRetained=old['failure'],
        previousAnalysisSHA256=sha(analysis_path), qualifiedPrefixAnchorSHA256=sha(baseline_path),
        preparedReceiptSHA256=sha(prepared / 'receipt.json'), comparisonChecksSHA256=sha(a.comparison_checks),
        virtualMemoryQualificationSHA256=old['virtualMemoryQualificationSHA256'],
        gameSHA256=old['gameSHA256'], manifestSHA256=sha(prepared / 'prepared/manifest.json'),
        sourceSHA256={n: sha(ROOT / n) for n in sorted(names)}, commands=[],
        reusedTranslationObjectsSHA256={}, builtTranslationObjectsSHA256={},
        runtimeCSourcesUnchanged=True, compilerUnchanged=True, cpuProfileUnchanged=True,
        originalEntryRestarted=True, originalGuestInstructionsSkipped=0, guestCheckpointRestored=False,
        originalGamePatched=False, liveByteGuardsRequired=True,
        projectionQualificationEvidenceReusedNotRerun=True, startupComplete=False, graphicsInitialized=False,
        gameFrameProduced=False, gameplayQualified=False, phoneUsed=False, fps120Qualified=False,
        phone10PercentQualified=False, fiveHourHeatQualified=False)
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    def store(): (out / 'receipt.json').write_text(json.dumps(r, indent=2) + '\n')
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
    with lane.open('a') as f: f.write('\nJSNOW GTA ZERO INITIALIZER sole build/run lane ' + out.name + '\n')
    try:
        for n in sorted(names):
            dest = out / 'sources' / n
            dest.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(['cp', '-c', ROOT / n, dest], check=True)
        (out / 'reference-profile.h').write_bytes((prior / 'reference-profile.h').read_bytes())
        host_source = out / 'OwnedStartupConsumer.c'
        assert sha(prior / host_source.name) == old['harnessSHA256']
        harness = (prior / host_source.name).read_text()
        replacements = {
            'const uint64_t addresses[6]={last.ip,result.stop_target,last.reg[0],last.reg[3],UINT64_C(0x141f19190),UINT64_C(0x142f7660c)};':
            'const uint64_t addresses[7]={last.ip,result.stop_target,last.reg[0],last.reg[3],UINT64_C(0x141f19190),UINT64_C(0x142f7660c),UINT64_C(0x141f19168)};',
            'const size_t sizes[6]={4096,4096,512,256,1024,4};':
            'const size_t sizes[7]={4096,4096,512,256,1024,4,24};',
            'JNTerminalImageObservation terminal[6];int admitted[6];':
            'JNTerminalImageObservation terminal[7];int admitted[7];',
            'for(unsigned i=0;i<6;i++)': 'for(unsigned i=0;i<7;i++)',
        }
        for before, after in replacements.items():
            assert harness.count(before) == (2 if before.startswith('for(') else 1), before
            harness = harness.replace(before, after)
        host_source.write_text(harness)
        r['harnessSHA256'] = sha(host_source)
        r['harnessUnchanged'] = False
        r['harnessChange'] = dict(postStopReadOnlyAdditionalAddress='0x141f19168', bytes=24,
            originalInvocationUnchanged=True, guestMutation=False,
            cpuResultAndSessionSnapshotInvarianceRequired=True)
        flags = ['-std=c11', '-O3', '-flto=thin', '-Wall', '-Wextra', '-Werror',
                 '-I', out / 'sources/jsnow/Windows', '-I', out / 'sources/Tests', '-I', out]
        cached = {Path(n).stem: (Path(n), d) for n, d in {
            **old['reusedTranslationObjectsSHA256'], **old['builtTranslationObjectsSHA256']}.items()}
        objects = []
        for n, d in manifest['translationUnits'].items():
            source = prepared / 'prepared' / n
            assert sha(source) == d, n
            candidate = cached.get(source.stem)
            if candidate and old_manifest['translationUnits'].get(n) == d:
                path, expected = candidate
                assert sha(path) == expected
                r['reusedTranslationObjectsSHA256'][str(path)] = expected
            else:
                path = out / (source.stem + '.o')
                run(['xcrun', 'clang', *flags, '-Djn_prepared_budget=jn_startup_observed_budget',
                     '-c', source, '-o', path], source.stem + '-build')
                r['builtTranslationObjectsSHA256'][str(path)] = sha(path)
            objects.append(path)
        phase = out / 'phase-checks'
        run(['xcrun', 'clang', *flags, out / 'sources/Tests/PreparedStartupPhaseChecks.c', *objects, '-o', phase], 'phase-build')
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
        command, inserted = [], False
        old_objects = {str(v[0]) for v in cached.values()}
        for arg in previous:
            if arg in old_objects:
                if not inserted:
                    command.extend(map(str, objects))
                    inserted = True
                continue
            if arg.startswith(str(prior) + '/'):
                arg = str(out / Path(arg).relative_to(prior))
            if arg == str(prior): arg = str(out)
            command.append(arg)
        assert inserted and str(host_source) in command
        command[command.index('-o') + 1] = str(out / 'owned-startup')
        run(command, 'host-build')
        r['hostSHA256'] = sha(out / 'owned-startup')
        assert all(sha(ROOT / n) == d for n, d in r['sourceSHA256'].items())
        r['status'] = 'RUNNING_ORIGINAL_GTA_ZERO_INITIALIZER'
        store()
        previous = next(c for c in old['commands'] if Path(c[0]).name == 'caffeinate')
        native = json.loads(run([*previous[:2], out / 'owned-startup', *previous[3:]], 'reentry', r['processDeadlineSeconds']))
        r['result'] = native
        r['finishedUTC'] = stamp()
        store()
        assert native['nativeInstructions'] <= r['instructionCeiling']
        assert not native['interpreterInstructions'] and not native['apiTraceTruncated']
        if native['observationWallLimitReached']:
            r['status'] = 'ORIGINAL_GTA_ZERO_INITIALIZER_WALL_BOUND_NOT_GAMEPLAY'
        else:
            r['comparison'] = compare_prefix(baseline, old, r, manifest)
            r['nativeBudgetDelta'] = native['nativeInstructions'] - old['result']['nativeInstructions']
            r['apiDispatchDelta'] = native['apiCalls'] - old['result']['apiCalls']
            r['newBackendRecords'] = native['apiTrace'][235:]
            r['status'] = 'ORIGINAL_GTA_ZERO_INITIALIZER_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
        assert sha(original) == r['gameSHA256']
        assert all(sha(ROOT / n) == d for n, d in r['sourceSHA256'].items())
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
        with lane.open('a') as f: f.write('JSNOW GTA ZERO INITIALIZER DONE ' + r['status'] + ' lane released\n')
    print(json.dumps({k: r.get(k) for k in ('status', 'nativeBudgetDelta', 'apiDispatchDelta', 'reentryElapsedSeconds')}))


if __name__ == '__main__': main()
