#!/usr/bin/env python3
"""Qualify the real SDK nine-argument comparison adapter and affected services."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
B7 = ROOT / 'Reports/local/jsnow-m6-20261107'
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import prepare


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def exports(text):
    return {re.search(r'Name: (\w+)', b).group(1): tuple(int(re.search(k + r': (\w+)', b).group(1), 0)
            for k in ('Ordinal', 'RVA')) for b in re.findall(r'Export \{(.*?)\}', text, re.S)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--decoder', type=Path, required=True)
    parser.add_argument('--collation-checks', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    assert not any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    core = json.loads(args.collation_checks.read_text())
    assert not core.get('failure') and core['status'] == 'BOUNDED_PINNED_NATIVE_WEIGHTED_COMPARISON_VERIFIED_NOT_GUEST_API_OR_WINDOWS_OR_GTA_QUALIFICATION'
    for n, h in core['sourceSHA256'].items():
        assert sha(ROOT / n) == h, n
    for n, h in core['artifactsSHA256'].items():
        assert sha(args.collation_checks.parent / n) == h, n
    boundary = B7 / 'gta-locale-startup-v1/receipt.json'
    original = json.loads(boundary.read_text())
    assert not original.get('failure') and bytes.fromhex(original['result']['apiTrace'][-1]['inputString']['hex']) == b'CompareStringEx\0'
    old = B7 / 'locales-v1'
    old_record = json.loads((old / 'receipt.json').read_text())
    assert len(old_record['checks']) == 2 and len(old_record['legacyRegressions']) == 30
    for n, h in old_record['artifactsSHA256'].items():
        assert sha(old / n) == h
    decoder = args.decoder.resolve()
    assert sha(decoder) == old_record['decoderSHA256']
    regressions = [c for c in old_record['commands'] if '-o' in c and any(a.endswith('/Tests/PreparedLocaleChecks.c') for a in c)]
    assert len(regressions) == 2
    for n in ('Tests/PreparedLocaleChecks.c', 'jsnow/Windows/PreparedGDI.c', 'jsnow/Windows/PreparedText.m'):
        assert sha(ROOT / n) == old_record['sourceSHA256'][n]
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = ['Scripts/check_jsnow_comparison.py', 'Tests/Fixtures/JsnowComparison.c',
             'Tests/PreparedComparisonChecks.c', 'Tests/ComparisonReferenceVectors.h',
             'Tests/PreparedLocaleChecks.c', 'Tests/PreparedSemaphoreChecks.c', 'Tests/PreparedSemaphorePEChecks.c']
    names += [str(p.relative_to(ROOT)) for folder in ('jsnow/Windows', 'jsnow/Compiler')
              for p in (ROOT / folder).rglob('*') if p.is_file() and p.suffix in ('.py', '.c', '.h', '.inc', '.m')]
    names = sorted(set(names) | set(core['sourceSHA256']))
    proof = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
             'sourceSHA256': {n: sha(ROOT / n) for n in names}, 'commands': [], 'checks': [], 'legacyRegressions': [],
             'decoderSHA256': sha(decoder), 'collationReceiptSHA256': sha(args.collation_checks),
             'originalBoundaryReceiptSHA256': sha(boundary), 'windowsOracleExecuted': False,
             'phoneUsed': False, 'gameplayQualified': False, 'fpsQualified': False, 'longSessionHeatQualified': False}
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW COMPARISON sole sequential lane ' + out.name + '\n')

    def run(command, label):
        command = list(map(str, command))
        proof['commands'].append(command)
        p = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=300)
        (out / (label + '.log')).write_text(p.stdout + p.stderr)
        p.check_returncode()
        return p.stdout

    try:
        for n in names:
            p = out / 'sources' / n
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes((ROOT / n).read_bytes())
        cc = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        exe = out / 'comparison.exe'
        run([cc, '-O0', '-nostdlib', '-fno-builtin', '-Wl,--entry,ComparisonMain', '-Wl,--subsystem,console',
             '-Wl,--no-insert-timestamp', ROOT / 'Tests/Fixtures/JsnowComparison.c', '-lkernel32', '-o', exe], 'windows')
        symbols = {}
        for line in run([cc.parent / 'llvm-nm', '-n', exe], 'symbols').splitlines():
            fields = line.split()
            if len(fields) == 3 and fields[2].startswith('Comparison'):
                symbols[fields[2]] = int(fields[0], 16)
        defines = ['-D' + re.sub(r'(?<!^)(?=[A-Z])', '_', n).upper() + '=' + hex(v) for n, v in symbols.items()]
        prepared = out / 'prepared'
        manifest = prepare(exe, decoder, prepared, backend_imports=True, partial=True)
        assert not manifest['unsupportedInstructions'], manifest['unsupportedInstructions']
        proof['inputSHA256'] = sha(exe)
        proof['manifestSHA256'] = sha(prepared / 'manifest.json')
        units = [prepared / n for n in manifest['translationUnits']] or [prepared / 'PreparedProgram.c']
        flags = ['-std=c11', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined',
                 '-fno-omit-frame-pointer', '-I', ROOT / 'jsnow/Windows']
        graphics = []
        for n in ('PreparedGDI.c', 'PreparedText.m'):
            obj = out / (Path(n).stem + '.o')
            run(['xcrun', 'clang', *flags, '-O1', '-c', ROOT / 'jsnow/Windows' / n, '-o', obj], n + '-build')
            graphics.append(obj)
        previous = exports(run([cc.parent / 'llvm-readobj', '--coff-exports', old / 'kernel32-O1.dll'], 'previous-exports'))
        for level in ('O1', 'O3'):
            binary, module = out / ('comparison-' + level), out / ('kernel32-' + level + '.dll')
            run(['xcrun', 'clang', *flags, '-' + level, *defines, *units, ROOT / 'Tests/PreparedComparisonChecks.c', *graphics,
                 '-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation', '-o', binary], level + '-build')
            result = json.loads(run([binary, module], level + '-run'))
            assert result['sdkImportedAndResolvedCases'] == 86
            assert all(v for k, v in result.items() if k not in ('gameplay', 'phoneUsed'))
            current = exports(run([cc.parent / 'llvm-readobj', '--coff-exports', module], level + '-exports'))
            assert len(previous) == 57 and len(current) == 58 and current['CompareStringEx'] == (58, 0x1390)
            assert all(current[n] == v for n, v in previous.items())
            proof['checks'].append({'optimization': level, 'prior57ExportsStable': True, **result})
        for i, command in enumerate(regressions):
            command = list(command)
            binary = out / ('locale-regression-' + str(i))
            command[command.index('-o') + 1] = str(binary)
            for j, v in enumerate(command):
                if Path(v).name in ('PreparedGDI.o', 'PreparedText.o'):
                    command[j] = str(out / Path(v).name)
            run(command, 'locale-regression-' + str(i) + '-build')
            result = json.loads(run([binary, out / ('locale-module-' + str(i) + '.dll')], 'locale-regression-' + str(i) + '-run'))
            proof['legacyRegressions'].append({'predecessor': 'locales-v1', 'currentCoreAndBackendRecompiled': True, 'result': result})
        # Rebuild the older six-argument semaphore fixture with the actual
        # current core/backend; no prior runtime objects are reused.
        sem = ROOT / 'Reports/local/jsnow-m6-20261105/semaphore-v5'
        sem_record = json.loads((sem / 'receipt.json').read_text())
        assert not sem_record.get('failure')
        for n, h in sem_record['artifactsSHA256'].items():
            assert sha(sem / n) == h
        for level in ('O1', 'O3'):
            binary = out / ('semaphore-' + level)
            run(['xcrun', 'clang', *flags, '-' + level, sem / 'valid-prepared/PreparedProgram.c',
                 ROOT / 'jsnow/Windows/PreparedPE.c', ROOT / 'jsnow/Windows/PreparedWin32.c',
                 ROOT / 'Tests/PreparedSemaphorePEChecks.c', *graphics,
                 '-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation', '-pthread', '-o', binary], level + '-semaphore-build')
            result = json.loads(run([binary], level + '-semaphore-run'))
            proof['legacyRegressions'].append({'predecessor': 'semaphore-v5', 'optimization': level, 'currentCoreAndBackendRecompiled': True, 'result': result})
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip()
        objects = []
        for i, source in enumerate([ROOT / 'jsnow/Windows/PreparedPE.c', ROOT / 'jsnow/Windows/PreparedWin32.c', *units]):
            obj = out / ('arm64-' + str(i) + '.o')
            run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-target', 'arm64-apple-ios18.0',
                 '-isysroot', sdk, '-I', ROOT / 'jsnow/Windows', '-c', source, '-o', obj], 'arm64-' + str(i))
            objects.append(obj)
        archive = out / 'libJsnowComparison-arm64.a'
        run(['xcrun', 'libtool', '-static', '-o', archive, *objects], 'arm64-archive')
        proof['arm64ArchiveInfo'] = run(['xcrun', 'lipo', '-info', archive], 'arm64-info').strip()
        proof['arm64CompilationOnly'] = True
        assert all(sha(ROOT / n) == h for n, h in proof['sourceSHA256'].items())
        proof['status'] = 'REAL_SDK_NINE_ARGUMENT_WEIGHTED_COMPARISON_AND_REJECTIONS_VERIFIED_NOT_WINDOWS_OR_GTA_QUALIFICATION'
    except BaseException as e:
        proof['failure'] = type(e).__name__ + ': ' + str(e)
        raise
    finally:
        proof['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        proof['artifactsSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as f:
            f.write('JSNOW COMPARISON DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({'status': proof['status'], 'checks': len(proof['checks']), 'regressions': len(proof['legacyRegressions'])}))


if __name__ == '__main__':
    main()
