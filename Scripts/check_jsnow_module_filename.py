#!/usr/bin/env python3
"""Qualify the reached primary-module path request, with real SDK call sites."""
import argparse
from datetime import datetime, timezone
import difflib
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import prepare


def read(p): return json.loads(Path(p).read_bytes())
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    prior = BASE / 'gta-locked-xadd-startup-v1'; old = read(prior / 'receipt.json')
    analysis_path = BASE / 'locked-xadd-transition-v1.json'; analysis = read(analysis_path)
    before = BASE / 'module-filename-before-v1'; frozen = read(before / 'manifest.json')
    assert old['status'] == 'LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY' and not old.get('failure')
    assert old['result']['resumeAddress'] == '0x14180901e' and old['result']['missingFunction'] == 'GetModuleFileNameA'
    assert old['result']['finalCodeObservation']['ip'] == '0x14180901e'
    regs = old['result']['sliceSamples'][-1]['registers']
    assert [regs[i] for i in (1, 2, 8)] == frozen['arguments'] == ['0x0', '0x142f764f0', '0x104']
    assert sha(prior / 'receipt.json') == analysis['captureReceiptSHA256'] == frozen['captureReceiptSHA256']
    assert sha(analysis_path) == frozen['analysisSHA256']
    changed = set(frozen['filesSHA256'])
    assert changed == {'jsnow/Windows/PreparedWin32.c', 'jsnow/Windows/PreparedWin32.h'}
    for name, digest in old['artifactSHA256'].items(): assert sha(prior / name) == digest, name
    for name, digest in old['sourceSHA256'].items():
        assert sha(prior / 'sources' / name) == digest, name
        assert sha(before / name if name in changed else ROOT / name) == digest, name
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out = args.output.resolve(); out.relative_to(ROOT / 'Reports/local'); out.mkdir(parents=True, exist_ok=False)
    names = set(old['sourceSHA256']) | {'Scripts/check_jsnow_module_filename.py',
            'Tests/Fixtures/JsnowModuleFileName.c', 'Tests/PreparedModuleFileNameChecks.c'}
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        priorCaptureSHA256=sha(prior / 'receipt.json'), priorAnalysisSHA256=sha(analysis_path),
        beforeManifestSHA256=sha(before / 'manifest.json'), intentionalChangedRuntimeSources=sorted(changed),
        sourceSHA256={name: sha(ROOT / name) for name in sorted(names)}, commands=[], checks=[], regressions=[],
        modulePathProfile='Explicit ASCII C: primary-image identity, case retained; modern nonzero-size copy/truncation only',
        zeroSizeUnknownHandlesUnicodeAndExtendedPathsUnsupported=True, hostPathInferred=False,
        phoneUsed=False, gameExecuted=False, gameplayQualified=False,
        references=['https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getmodulefilenamea',
                    'https://github.com/wine-mirror/wine/blob/master/dlls/kernel32/tests/module.c'])
    lane = ROOT / 'Reports/local/wine-pipeline.log'

    def run(command, label):
        command = list(map(str, command)); report['commands'].append(command)
        with (out / (label + '.stdout')).open('w') as stdout, (out / (label + '.stderr')).open('w') as stderr:
            subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, check=True, timeout=300)
        return (out / (label + '.stdout')).read_text()

    lane.open('a').write('\nJSNOW primary module path sole build lane ' + out.name + '\n')
    try:
        for name in names:
            target = out / 'sources' / name; target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        (out / 'intentional.patch').write_text(''.join(''.join(difflib.unified_diff(
            (before / n).read_text().splitlines(True), (ROOT / n).read_text().splitlines(True),
            fromfile='before/' + n, tofile='current/' + n)) for n in sorted(changed)))
        cc = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        fixture = out / 'module-filename.exe'
        run([cc, '-O0', '-Wall', '-Wextra', '-Werror', '-nostdlib', '-fno-builtin', '-Wl,--entry,ModMain',
             '-Wl,--subsystem,console', '-Wl,--no-insert-timestamp', out / 'sources/Tests/Fixtures/JsnowModuleFileName.c',
             '-lkernel32', '-o', fixture], 'sdk-fixture')
        symbols = {}
        for line in run([cc.parent / 'llvm-nm', '-n', fixture], 'symbols').splitlines():
            fields = line.split()
            if len(fields) == 3 and fields[2].startswith('Mod'): symbols[fields[2]] = int(fields[0], 16)
        defines = ['-D' + re.sub(r'(?<!^)(?=[A-Z])', '_', name).upper() + '=' + hex(value) for name, value in symbols.items()]
        decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        manifest = prepare(fixture, decoder, out / 'prepared', backend_imports=True, partial=True)
        assert not manifest['unsupportedInstructions'], manifest['unsupportedInstructions']
        report['fixtureSHA256'] = sha(fixture); report['fixtureManifestSHA256'] = sha(out / 'prepared/manifest.json')
        units = [out / 'prepared' / n for n in manifest['translationUnits']] or [out / 'prepared/PreparedProgram.c']
        flags = ['-std=c11', '-Wall', '-Wextra', '-Werror', '-I', out / 'sources/jsnow/Windows']
        graphics = [out / 'sources/jsnow/Windows/PreparedGDI.c', out / 'sources/jsnow/Windows/PreparedText.m']
        frameworks = ['-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation', '-pthread']
        for level in ('O1', 'O3'):
            binary = out / level
            run(['xcrun', 'clang', *flags, '-' + level, '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                 '-fno-omit-frame-pointer', *defines, *units, out / 'sources/Tests/PreparedModuleFileNameChecks.c',
                 *graphics, *frameworks, '-o', binary], level + '-build')
            actual = json.loads(run([binary], level + '-run'))
            assert actual['sdkCases'] == 3 and actual['directCases'] == 15
            assert actual['rejectedCases'] == 12 and actual['configurationCases'] == 23, actual
            report['checks'].append(dict(optimization=level, **actual))
        # The existing command-line contract shares process state with the new
        # setter. Recompile its original SDK fixture checks against this runtime.
        regression = BASE / 'command-line-v1'; record = read(regression / 'receipt.json')
        for name, digest in record['artifactSHA256'].items(): assert sha(regression / name) == digest, name
        test = 'Tests/PreparedCommandLineChecks.c'; target = out / 'sources' / test
        target.write_bytes((ROOT / test).read_bytes()); report['sourceSHA256'][test] = sha(ROOT / test)
        command = next(c for c in record['commands'] if '-o' in c and c[c.index('-o') + 1] == str(regression / 'O3'))
        converted = []
        for value in command:
            if value.startswith(str(regression / 'sources') + '/'):
                value = str(out / 'sources' / Path(value).relative_to(regression / 'sources'))
            if value == str(regression / 'O3'): value = str(out / 'command-line-O3')
            converted.append(value)
        run(converted, 'command-line-build')
        actual = json.loads(run([out / 'command-line-O3'], 'command-line-run'))
        assert actual == read(regression / 'O3-run.stdout'); report['regressions'].append(actual)
        guard = BASE / 'file-type-v3/memory-O3'; guard_proof = read(guard.parent / 'receipt.json')
        assert sha(guard) == guard_proof['artifactSHA256']['memory-O3']
        report['coreGuards'] = json.loads(run([guard], 'core-guards')); assert report['coreGuards'] == old['optimizedGuardChecks']
        sdk_path = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip(); objects = []
        for i, source in enumerate([out / 'sources/jsnow/Windows/PreparedPE.c', out / 'sources/jsnow/Windows/PreparedWin32.c', *units]):
            obj = out / f'arm64-{i}.o'
            run(['xcrun', 'clang', *flags, '-O2', '-target', 'arm64-apple-ios18.0', '-isysroot', sdk_path,
                 '-c', source, '-o', obj], f'arm64-{i}'); objects.append(obj)
        archive = out / 'libJsnowModuleFileName-arm64.a'
        run(['xcrun', 'libtool', '-static', '-o', archive, *objects], 'arm64-archive')
        report['partialArm64ArchiveInfo'] = run(['xcrun', 'lipo', '-info', archive], 'arm64-info').strip()
        assert all(sha(ROOT / n) == h for n, h in report['sourceSHA256'].items())
        report['status'] = 'EXPLICIT_PRIMARY_MODULE_ASCII_PATH_AND_TRUNCATION_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
        lane.open('a').write('JSNOW primary module path DONE ' + report['status'] + ' lane released\n')
    print(json.dumps({k: report[k] for k in ('status', 'checks', 'regressions')}))


if __name__ == '__main__': main()
