#!/usr/bin/env python3
"""Restart original GTA with qualified arithmetic and unchanged safety limits.

No saved guest state is restored. Historical receipts remain immutable; their
old compiler hash resolves to its frozen pre-change snapshot.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time
from compare_jsnow_initializer_progress import compare_prefix

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'


def read(path): return json.loads(path.read_bytes())
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def stamp(): return datetime.now(timezone.utc).isoformat()


def verify(folder, record):
    for name, digest in record['artifactSHA256'].items():
        assert sha(folder / name) == digest, name


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('prepared', 'qualification', 'output'):
        p.add_argument('--' + name, type=Path, required=True)
    a = p.parse_args()
    prior = BASE / 'gta-vm-wrapper-startup-v1'
    old = read(prior / 'receipt.json')
    prepared = a.prepared.resolve()
    recipe = read(prepared / 'receipt.json')
    manifest = read(prepared / 'prepared/manifest.json')
    old_manifest = read(BASE / 'gta-vm-wrapper-code-v1/prepared/manifest.json')
    qualification = read(a.qualification)
    frozen = BASE / 'consumer-arithmetic-before-v1'
    changed = 'jsnow/Compiler/PrepareInstructions.py'
    assert old['stage'] == 'complete' and not old.get('failure')
    assert qualification['status'] == 'CONSUMER_BSR64_IDIV32_INTEL_AND_PREPARED_PE_QUALIFIED_NOT_GAMEPLAY'
    assert not qualification.get('failure')
    assert recipe['status'] == 'ACTUAL_GTA_CONSUMER_ARITHMETIC_PREPARED_NOT_EXECUTED'
    assert recipe['arithmeticQualificationSHA256'] == sha(a.qualification)
    assert recipe['actualLatestCaptureSHA256'] == sha(prior / 'receipt.json')
    assert recipe['manifestSHA256'] == sha(prepared / 'prepared/manifest.json')
    assert recipe['allPriorSupportedOperationsIdentical'] and recipe['windowsAndRootsUnchanged']
    assert manifest['binaryAssets'] == old_manifest['binaryAssets']
    assert manifest['preparedInstructionGuardVersion'] == 2 and not manifest['runtimeCodeGeneration']
    coverage_changes = []
    for name, op in old_manifest['operations'].items():
        if manifest['operations'][name] != op:
            assert int(name) == 19812632 and op['control'] == 'unsupported' and op['codeWindowRequired']
            assert manifest['operations'][name]['bytes'] == '48895c2408'
            coverage_changes.append(name)
    assert coverage_changes == ['19812632']
    parent = BASE / 'gta-vm-consumer-code-v1'
    assert recipe['previousPreparationReceiptSHA256'] == sha(parent / 'receipt.json')
    assert read(parent / 'receipt.json')['priorOperationsIdentical']
    for folder, record in ((prior, old), (prepared, recipe), (a.qualification.parent, qualification)):
        verify(folder, record)
        for name, digest in record['sourceSHA256'].items():
            source = frozen / name if folder == prior and name == changed else ROOT / name
            assert sha(source) == digest, name
    assert read(frozen / 'manifest.json')['priorReceiptSHA256'] == sha(prior / 'receipt.json')
    original = Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == old['gameSHA256']
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out = a.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(recipe['sourceSHA256']) | set(old['sourceSHA256']) | {
        'Scripts/replay_jsnow_consumer_arithmetic.py', 'Scripts/compare_jsnow_initializer_progress.py'}
    r = {k: old[k] for k in ('ownerHeapWordReads', 'ownerPrimaryModulePath', 'ownerRawCommandLine',
        'ownerSelectedExtraArguments', 'ownerEnvironment', 'ownerEnvironmentUTF16Hex', 'ownerAnsiCodePage',
        'explicitOwnerNlsProfile', 'ownerCPUProfile', 'instructionCeiling', 'nativeWallSeconds',
        'processDeadlineSeconds', 'targetFollowupInstructions', 'localInputBinding')}
    r.update(status='BUILDING_ORIGINAL_GTA_CONSUMER_ARITHMETIC', startedUTC=stamp(),
        previousStartupReceiptSHA256=sha(prior / 'receipt.json'),
        preparedReceiptSHA256=sha(prepared / 'receipt.json'), arithmeticQualificationSHA256=sha(a.qualification),
        arithmeticSourceBeforeManifestSHA256=sha(frozen / 'manifest.json'),
        virtualMemoryQualificationSHA256=old['virtualMemoryQualificationSHA256'],
        gameSHA256=old['gameSHA256'], manifestSHA256=sha(prepared / 'prepared/manifest.json'),
        sourceSHA256={n: sha(ROOT / n) for n in sorted(names)}, commands=[],
        reusedTranslationObjectsSHA256={}, builtTranslationObjectsSHA256={},
        runtimeCSourcesUnchanged=True, intentionalCompilerChangedSources=[changed], cpuProfileUnchanged=True,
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
        started = time.monotonic()
        with (out / (label + '.stdout')).open('w') as so, (out / (label + '.stderr')).open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=timeout)
        r[label + 'ElapsedSeconds'] = time.monotonic() - started
        store()
        return (out / (label + '.stdout')).read_text()

    with lane.open('a') as f:
        f.write('\nJSNOW GTA CONSUMER ARITHMETIC sole build/run lane ' + out.name + '\n')
    try:
        for name in sorted(names):
            dest = out / 'sources' / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(['cp', '-c', ROOT / name, dest], check=True)
        (out / 'reference-profile.h').write_bytes((prior / 'reference-profile.h').read_bytes())
        harness = (prior / 'OwnedStartupLiveInitializer.c').read_text()
        assert sha(prior / 'OwnedStartupLiveInitializer.c') == old['harnessSHA256']
        anchor = 'const uint64_t addresses[4]={last.ip,result.stop_target,last.reg[0],last.reg[3]};'
        assert harness.count(anchor) == 1
        harness = harness.replace(anchor, 'const uint64_t addresses[6]={last.ip,result.stop_target,last.reg[0],last.reg[3],UINT64_C(0x141f19190),UINT64_C(0x142f7660c)};')
        anchor = 'const size_t sizes[4]={4096,4096,512,256};'
        assert harness.count(anchor) == 1
        harness = harness.replace(anchor, 'const size_t sizes[6]={4096,4096,512,256,1024,4};')
        harness = harness.replace('JNTerminalImageObservation terminal[4];int admitted[4];',
                                  'JNTerminalImageObservation terminal[6];int admitted[6];')
        assert harness.count('for(unsigned i=0;i<4;i++)') == 2
        harness = harness.replace('for(unsigned i=0;i<4;i++)', 'for(unsigned i=0;i<6;i++)')
        host_source = out / 'OwnedStartupConsumer.c'
        host_source.write_text(harness)
        r['harnessSHA256'] = sha(host_source)
        r['postStopCaptureOnlyChanges'] = {'objectAddress': '0x141f19190', 'objectBytes': 1024,
                                         'memoryClearBranchAddress': '0x142f7660c', 'branchBytes': 4}
        flags = ['-std=c11', '-O3', '-flto=thin', '-Wall', '-Wextra', '-Werror',
                 '-I', out / 'sources/jsnow/Windows', '-I', out / 'sources/Tests', '-I', out]
        cached = {Path(n).stem: (Path(n), d) for n, d in {
            **old['reusedTranslationObjectsSHA256'], **old['builtTranslationObjectsSHA256']}.items()}
        objects = []
        for name, digest in manifest['translationUnits'].items():
            source = prepared / 'prepared' / name
            assert sha(source) == digest, name
            candidate = cached.get(source.stem)
            if candidate and old_manifest['translationUnits'].get(name) == digest:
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
        run(['xcrun', 'clang', *flags, out / 'sources/Tests/PreparedStartupPhaseChecks.c',
             *objects, '-o', phase], 'phase-build')
        invocation = next(c for c in old['commands'] if Path(c[0]).name == 'phase-checks')
        r['optimizedFunctionChecks'] = json.loads(run([phase, *invocation[1:]], 'phase-checks'))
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
            if arg.startswith(str(prior / 'sources') + '/'):
                arg = str(out / 'sources' / Path(arg).relative_to(prior / 'sources'))
            if arg == str(prior / 'OwnedStartupLiveInitializer.c'):
                arg = str(host_source)
            if arg == str(prior): arg = str(out)
            command.append(arg)
        assert inserted and str(host_source) in command
        command[command.index('-o') + 1] = str(out / 'owned-startup')
        run(command, 'host-build')
        r['hostSHA256'] = sha(out / 'owned-startup')
        assert all(sha(ROOT / n) == d for n, d in r['sourceSHA256'].items())
        r['status'] = 'RUNNING_ORIGINAL_GTA_CONSUMER_ARITHMETIC'
        store()
        invocation = next(c for c in old['commands'] if Path(c[0]).name == 'caffeinate')
        native = json.loads(run([*invocation[:2], out / 'owned-startup', *invocation[3:]],
                                'reentry', r['processDeadlineSeconds']))
        r['result'] = native
        r['finishedUTC'] = stamp()
        store()
        assert native['nativeInstructions'] <= r['instructionCeiling']
        assert not native['interpreterInstructions'] and not native['apiTraceTruncated']
        if native['observationWallLimitReached']:
            r['status'] = 'ORIGINAL_GTA_CONSUMER_ARITHMETIC_WALL_BOUND_NOT_GAMEPLAY'
        else:
            r['comparison'] = compare_prefix(old, r, manifest)
            for index in range(223, 226):
                assert native['apiTrace'][index] == old['result']['apiTrace'][index], index + 1
            r['priorRecords224Through226Compared'] = True
            r['priorVirtualMemoryAtStopCompared'] = native['virtualMemoryAtStop'] == old['result']['virtualMemoryAtStop']
            r['nativeBudgetDelta'] = native['nativeInstructions'] - old['result']['nativeInstructions']
            r['apiDispatchDelta'] = native['apiCalls'] - old['result']['apiCalls']
            r['newBackendRecords'] = native['apiTrace'][226:]
            r['status'] = 'ORIGINAL_GTA_CONSUMER_ARITHMETIC_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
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
        with lane.open('a') as f:
            f.write('JSNOW GTA CONSUMER ARITHMETIC DONE ' + r['status'] + ' lane released\n')
    print(json.dumps({k: r.get(k) for k in ('status', 'nativeBudgetDelta', 'apiDispatchDelta', 'reentryElapsedSeconds')}))


if __name__ == '__main__': main()
