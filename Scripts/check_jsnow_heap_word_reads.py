#!/usr/bin/env python3
"""Qualify the actual reached aligned heap word-load policy and strict default."""
import argparse
from datetime import datetime, timezone
import difflib
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import prepare


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    prior = BASE / 'gta-heap-observation-v1'
    old = read(prior / 'receipt.json')
    analysis_path = BASE / 'heap-fault-analysis-v1.json'
    analysis = read(analysis_path)
    before = BASE / 'heap-word-before-v1'
    frozen = read(before / 'manifest.json')
    assert old['status'] == 'ACTUAL_ORIGINAL_GTA_CHECKED_READ_FAULT_HEAP_OBSERVED_WITHOUT_RUNTIME_CHANGES_NOT_GAMEPLAY'
    assert frozen['captureReceiptSHA256'] == analysis['captureReceiptSHA256'] == sha(prior / 'receipt.json')
    assert frozen['analysisSHA256'] == sha(analysis_path)
    assert analysis['status'] == 'ACTUAL_GTA_ENVIRONMENT_STRING_WORD_READ_REACHES_PRIVATE_ALLOCATION_PADDING_NOT_GAMEPLAY'
    assert analysis['requestedBytes'] == 21 and analysis['bytesBeyondRequested'] == 3
    assert len(analysis['changedEvidenceRejected']) == 6
    changed = set(frozen['filesSHA256'])
    assert changed == {'jsnow/Windows/PreparedWin32.c', 'jsnow/Windows/PreparedWin32.h'}
    for name, digest in old['artifactSHA256'].items():
        assert sha(prior / name) == digest, name
    for name, digest in old['sourceSHA256'].items():
        assert sha(prior / 'sources' / name) == digest, name
        assert sha(before / name if name in changed else ROOT / name) == digest, name
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(name.strip()).name in busy for name in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(old['sourceSHA256']) | {
        'Scripts/check_jsnow_heap_word_reads.py', 'Scripts/inspect_jsnow_heap_fault.py',
        'Tests/PreparedHeapWordReadChecks.c', 'Tests/Fixtures/JsnowHeapWordRead.c',
        'Tests/PreparedHeapWordReadPEChecks.c', 'Tests/PreparedProcessHeapChecks.c'}
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        priorCaptureSHA256=sha(prior / 'receipt.json'), analysisSHA256=sha(analysis_path),
        beforeManifestSHA256=sha(before / 'manifest.json'), intentionalChangedRuntimeSources=sorted(changed),
        sourceSHA256={name: sha(ROOT / name) for name in sorted(names)}, commands=[], checks=[], peChecks=[], regressions=[],
        policy='Trusted pre-API opt-in: aligned eight-byte read starts inside live process object and ends in its own rounded backing; strict requested-size default, writes, HeapSize, CRT/environment/freed bounds retained.',
        windowsHeapLayoutClaimed=False, originalGameChanged=False, gameExecuted=False,
        phoneUsed=False, gameplayQualified=False,
        references=['https://learn.microsoft.com/en-us/windows/win32/api/heapapi/nf-heapapi-heapalloc',
                    'https://learn.microsoft.com/en-us/windows/win32/api/heapapi/nf-heapapi-heapsize'])
    lane = ROOT / 'Reports/local/wine-pipeline.log'

    def run(command, label):
        command = list(map(str, command))
        report['commands'].append(command)
        with (out / (label + '.stdout')).open('w') as stdout, (out / (label + '.stderr')).open('w') as stderr:
            subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, check=True, timeout=300)
        return (out / (label + '.stdout')).read_text()

    lane.open('a').write('\nJSNOW bounded heap word reads sole build lane ' + out.name + '\n')
    try:
        for name in names:
            p = out / 'sources' / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes((ROOT / name).read_bytes())
        (out / 'intentional.patch').write_text(''.join(''.join(difflib.unified_diff(
            (before / name).read_text().splitlines(True), (ROOT / name).read_text().splitlines(True),
            fromfile='before/' + name, tofile='current/' + name)) for name in sorted(changed)))
        cc = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        flags = ['-std=c11', '-Wall', '-Wextra', '-Werror', '-I', out / 'sources/jsnow/Windows',
                 '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer']
        frameworks = ['-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation', '-pthread']
        fixtures = []
        for mode in range(5):
            pe = out / f'word-{mode}.exe'
            run([cc, '-O0', '-Wall', '-Wextra', '-Werror', '-nostdlib', '-fno-builtin',
                 '-Wl,--entry,WordReadMain', '-Wl,--subsystem,console', '-Wl,--no-insert-timestamp',
                 '-DWORD_BAD=' + str(mode), out / 'sources/Tests/Fixtures/JsnowHeapWordRead.c',
                 '-lkernel32', '-o', pe], f'fixture-{mode}')
            prepared = out / f'word-{mode}-prepared'
            manifest = prepare(pe, decoder, prepared, backend_imports=True, partial=True)
            assert not manifest['unsupportedInstructions'], manifest['unsupportedInstructions']
            fixtures.append((mode, prepared, manifest))
        for level in ('O1', 'O3'):
            common = []
            for name in ['PreparedPE.c', 'PreparedWin32.c', 'PreparedGDI.c', 'PreparedText.m']:
                obj = out / f'{level}-{name}.o'
                run(['xcrun', 'clang', *flags, '-' + level, '-c', out / 'sources/jsnow/Windows' / name, '-o', obj], level + '-' + name)
                common.append(obj)
            direct = out / (level + '-direct')
            run(['xcrun', 'clang', *flags, '-' + level, out / 'sources/Tests/PreparedHeapWordReadChecks.c',
                 *common, *frameworks, '-o', direct], level + '-direct-build')
            data = json.loads(run([direct], level + '-direct-run'))
            assert data['sessions'] == 2 and data['allocationCases'] == 126
            assert data['defaultStrictBoundsRetained'] and data['requestedSizeAndWritesUnchanged'] and data['nonzeroPaddingPreserved']
            report['checks'].append(dict(optimization=level, **data))
            regression = out / (level + '-process-heap')
            run(['xcrun', 'clang', *flags, '-' + level, out / 'sources/Tests/PreparedProcessHeapChecks.c',
                 *common, *frameworks, '-o', regression], level + '-regression-build')
            data = json.loads(run([regression], level + '-regression-run'))
            assert data['sessions'] == 2 and data['requestedSizeBounds'] and data['processIsolation'] and data['foreignBackendRejected']
            report['regressions'].append(dict(optimization=level, **data))
            for mode, prepared, manifest in fixtures:
                binary = out / f'{level}-word-{mode}'
                units = [prepared / name for name in manifest['translationUnits']] or [prepared / 'PreparedProgram.c']
                run(['xcrun', 'clang', *flags, '-' + level, *units, out / 'sources/Tests/PreparedHeapWordReadPEChecks.c',
                     *common, *frameworks, '-o', binary], f'{level}-word-{mode}-build')
                for enabled in (0, 1):
                    result = json.loads(run([binary, enabled], f'{level}-word-{mode}-run-{enabled}'))
                    succeeds = mode == 0 and enabled == 1
                    assert result['status'] == (0 if succeeds else 3), result
                    assert bool(result['exited']) == succeeds and not result['interpreted']
                    assert result['outputBytes'] == (8 if succeeds else 0)
                    if succeeds:
                        assert not result['exitCode'] and result['word'] == '0xa5a5a50000574f4e'
                    report['peChecks'].append(dict(optimization=level, fixture=mode, wordReadsEnabled=enabled, **result))
        guards = BASE / 'file-type-v3/memory-O3'
        guard_proof = read(guards.parent / 'receipt.json')
        assert sha(guards) == guard_proof['artifactSHA256']['memory-O3']
        report['coreGuards'] = json.loads(run([guards], 'unchanged-core-guards'))
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip()
        arm = out / 'PreparedWin32-arm64.o'
        run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-I', out / 'sources/jsnow/Windows',
             '-target', 'arm64-apple-ios18.0', '-isysroot', sdk, '-c', out / 'sources/jsnow/Windows/PreparedWin32.c', '-o', arm], 'arm64-compile')
        report['arm64ObjectSHA256'] = sha(arm)
        assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
        report['status'] = 'EXPLICIT_BOUNDED_ALIGNED_PROCESS_HEAP_WORD_READS_QUALIFIED_WITH_STRICT_DEFAULT_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
        lane.open('a').write('JSNOW bounded heap word reads DONE ' + report['status'] + ' lane released\n')
    print(json.dumps({key: report[key] for key in ['status', 'checks', 'regressions']}))


if __name__ == '__main__':
    main()
