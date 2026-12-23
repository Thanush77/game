#!/usr/bin/env python3
"""Qualify real locale callbacks and legacy native callback/loader regressions."""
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


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exports(text):
    result = {}
    for body in re.findall(r'Export \{(.*?)\}', text, re.S):
        name = re.search(r'Name: (\w+)', body).group(1)
        result[name] = tuple(int(re.search(key + r': (\w+)', body).group(1), 0) for key in ('Ordinal', 'RVA'))
    return result


def digest(records, flags=0, stop=0):
    value = 14695981039346656037;count = 0
    for row in records:
        if flags and not (row['flags'] & flags):
            continue
        data = (row['name'] + '\0').encode('utf-16le') + row['flags'].to_bytes(4, 'little')
        for byte in data:
            value = ((value ^ byte) * 1099511628211) & 0xffffffffffffffff
        count += 1
        if stop and count == stop:
            break
    return count, value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--decoder', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--resume-checks', type=Path,
                        help='Retain sealed successful checks from this exact cross-receipt bookkeeping stop')
    args = parser.parse_args()
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    assert not any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    decoder = json.loads((B7 / 'processor-topology-v1/receipt.json').read_text())
    assert sha(args.decoder) == decoder['decoderSHA256']
    boundary = B7 / 'gta-dll-search-startup-v1/receipt.json';original = json.loads(boundary.read_text())
    assert not original.get('failure') and bytes.fromhex(original['result']['apiTrace'][-1]['inputString']['hex']) == b'EnumSystemLocalesEx\0'
    inventory = B7 / 'locale-data-inventory-v1.json'
    assert sha(inventory) == '69c6038515d84ded4c3322086ae89dd87b4e85840227779b1827129cae57d7aa'
    data = json.loads(inventory.read_text())
    for name, expected in data['sourceSHA256'].items():
        assert sha(ROOT / name) == expected
    out = args.output.resolve();out.relative_to(ROOT / 'Reports/local');out.mkdir(parents=True, exist_ok=False)
    regression_folders = ('callback-export-v2', 'static-tls-v2', 'namespace-v1', 'unload-v1', 'dll-search-v4')
    regressions = [];test_sources = set()
    for folder in regression_folders:
        receipt = B7 / folder / 'receipt.json';record = json.loads(receipt.read_text());assert not record.get('failure')
        for command in record['commands']:
            checks = [Path(a) for a in command if a.endswith('Checks.c') and '/Tests/' in a]
            if '-o' not in command or not checks or not ('-O1' in command or '-O3' in command):
                continue
            for source in checks:
                name = source.relative_to(ROOT).as_posix();assert sha(source) == record['sourceSHA256'][name];test_sources.add(name)
            regressions.append((folder, record, command))
    names = ['Scripts/check_jsnow_locales.py', 'Scripts/build_jsnow_locale_names.py', 'Scripts/inspect_jsnow_nls_data.py',
             'Tests/Fixtures/JsnowLocales.c', 'Tests/PreparedLocaleChecks.c', *sorted(test_sources)]
    names += [p.relative_to(ROOT).as_posix() for folder in ('jsnow/Compiler', 'jsnow/Windows', 'ThirdParty/licenses/jsnow-locale-data')
              for p in (ROOT / folder).rglob('*') if p.is_file() and (folder.startswith('ThirdParty') or p.suffix in ('.py', '.c', '.h', '.inc', '.m'))]
    reused = None
    if args.resume_checks:
        parent = args.resume_checks.resolve();parent.relative_to(ROOT / 'Reports/local')
        reused = json.loads((parent / 'receipt.json').read_text())
        expected_failure = "ValueError: '" + str(B7 / 'symbolic-links-v3/prepared/PreparedProgram.c') + "' is not in the subpath of '" + str(B7 / 'dll-search-v4') + "'"
        assert reused['status'] == 'INCOMPLETE' and reused.get('failure') == expected_failure
        assert len(reused['checks']) == 2 and len(reused['legacyRegressions']) == 30
        assert reused['originalBoundaryReceiptSHA256'] == sha(boundary) and reused['inventorySHA256'] == sha(inventory)
        assert reused['decoderSHA256'] == sha(args.decoder)
        for name, expected in reused['sourceSHA256'].items():
            assert sha(parent / 'sources' / name) == expected
            if name != 'Scripts/check_jsnow_locales.py':
                assert sha(ROOT / name) == expected
        for name, expected in reused['artifactsSHA256'].items():
            assert sha(parent / name) == expected
    proof = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
             'sourceSHA256': {n: sha(ROOT / n) for n in names}, 'decoderSHA256': sha(args.decoder),
             'originalBoundaryReceiptSHA256': sha(boundary), 'inventorySHA256': sha(inventory),
             'commands': [], 'checks': [], 'legacyRegressions': [], 'localeCount': len(data['records']),
             'datasetEqualsSpecificWindowsInstallation': False, 'newWindowsOracleExecuted': False,
             'phoneUsed': False, 'liveTelegram': False, 'gameplayQualified': False,
             'fpsQualified': False, 'longSessionHeatQualified': False}
    if reused:
        proof['reusedQualificationReceiptSHA256'] = sha(parent / 'receipt.json')
        proof['reusedQualificationPath'] = str(parent.relative_to(ROOT))
        proof['checks'] = reused['checks'].copy()
        proof['legacyRegressions'] = reused['legacyRegressions'].copy()
        proof['unchangedRuntimeAndTestSourcesAndSealedArtifactsVerified'] = True
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW LOCALES sole sequential lane ' + out.name + '\n')

    def run(command, label, timeout=240):
        command = list(map(str, command));proof['commands'].append(command)
        p = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        (out / (label + '.log')).write_text(p.stdout + p.stderr);p.check_returncode();return p.stdout

    try:
        for name in names:
            p = out / 'sources' / name;p.parent.mkdir(parents=True, exist_ok=True);p.write_bytes((ROOT / name).read_bytes())
        generated = out / 'regenerated-locale-data.inc'
        run(['python3', ROOT / 'Scripts/build_jsnow_locale_names.py', '--inventory', inventory, '--output', generated], 'regenerate')
        assert generated.read_bytes() == (ROOT / 'jsnow/Windows/PreparedLocaleData.inc').read_bytes()
        rows = data['records'];expected = []
        for flags in range(0x38):
            if not flags & ~0x37:
                expected.append((flags, 0, *digest(rows, flags)))
        for stop in (1, 64, 65, 500, 1001):
            expected.append((0, stop, *digest(rows, 0, stop)))
        header = 'typedef struct { uint32_t flags;uint64_t stop,count,hash; } ExpectedLocale;\nstatic const ExpectedLocale expected_locales[]={\n'
        header += ''.join('    {%d,%d,%d,UINT64_C(%d)},\n' % row for row in expected) + '};\n'
        for name, flags, stop in (('ALL', 0, 0), ('NEUTRAL', 16, 0), ('FIRST_THREE', 0, 3)):
            count, value = digest(rows, flags, stop)
            header += '#define EXPECTED_' + name + '_COUNT ' + str(count) + '\n#define EXPECTED_' + name + '_HASH UINT64_C(' + str(value) + ')\n'
        (out / 'ExpectedLocales.h').write_text(header)
        cc = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        exe = out / 'locales.exe'
        run([cc, '-O0', '-nostdlib', '-fno-builtin', '-Wl,--entry,LocaleMain', '-Wl,--subsystem,console',
             '-Wl,--no-insert-timestamp', ROOT / 'Tests/Fixtures/JsnowLocales.c', '-lkernel32', '-o', exe], 'windows')
        symbols = {}
        for line in run([cc.parent / 'llvm-nm', '-n', exe], 'symbols').splitlines():
            parts = line.split()
            if len(parts) == 3 and parts[2].startswith('Locale'):
                symbols[parts[2]] = int(parts[0], 16)
        defines = ['-D' + re.sub(r'(?<!^)(?=[A-Z])', '_', name).upper() + '=' + hex(value) for name, value in symbols.items()]
        prepared = out / 'prepared';manifest = prepare(exe, args.decoder.resolve(), prepared, backend_imports=True, partial=True)
        assert not manifest['unsupportedInstructions'], manifest['unsupportedInstructions']
        proof['inputSHA256'] = sha(exe);proof['manifestSHA256'] = sha(prepared / 'manifest.json')
        units = [prepared / n for n in manifest['translationUnits']] or [prepared / 'PreparedProgram.c']
        flags = ['-std=c11', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined',
                 '-fno-omit-frame-pointer', '-I', ROOT / 'jsnow/Windows', '-I', out]
        graphics = []
        for name in ('PreparedGDI.c', 'PreparedText.m'):
            obj = out / (Path(name).stem + '.o')
            run(['xcrun', 'clang', *flags, '-O1', '-c', ROOT / 'jsnow/Windows' / name, '-o', obj], name + '-build');graphics.append(obj)
        old = B7 / 'dll-search-v4';old_receipt = json.loads((old / 'receipt.json').read_text())
        assert sha(old / 'kernel32-O1.dll') == old_receipt['artifactsSHA256']['kernel32-O1.dll']
        previous = exports(run([cc.parent / 'llvm-readobj', '--coff-exports', old / 'kernel32-O1.dll'], 'prior-exports'))
        for level in (() if reused else ('O1', 'O3')):
            binary = out / ('locales-' + level);module = out / ('kernel32-' + level + '.dll')
            run(['xcrun', 'clang', *flags, '-' + level, *defines, *units, ROOT / 'Tests/PreparedLocaleChecks.c', *graphics,
                 '-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation', '-o', binary], level + '-build')
            result = json.loads(run([binary, module], level + '-run'))
            assert result['sdkFlagAndEarlyStopCases'] == len(expected)
            assert all(v for k, v in result.items() if k not in ('liveTelegram', 'phoneUsed', 'gameplay'))
            assert not any(result[k] for k in ('liveTelegram', 'phoneUsed', 'gameplay'))
            current = exports(run([cc.parent / 'llvm-readobj', '--coff-exports', module], level + '-exports'))
            assert len(previous) == 56 and len(current) == 57 and current['EnumSystemLocalesEx'] == (57, 0x1380)
            assert all(current[k] == v for k, v in previous.items())
            proof['checks'].append({'optimization': level, 'prior56ExportsStable': True, **result})
        for index, (folder, record, old_command) in enumerate(regressions):
            if index < len(proof['legacyRegressions']):
                continue
            command = list(old_command);old_binary = command[command.index('-o') + 1];binary = out / ('legacy-' + str(index))
            command[command.index('-o') + 1] = str(binary)
            for i, item in enumerate(command):
                path = Path(item)
                if path.name in ('PreparedGDI.o', 'PreparedText.o'):
                    command[i] = str(out / path.name)
                elif item.startswith(str(ROOT / 'Reports/local')) and path.suffix in ('.c', '.S'):
                    owner = B7 / path.relative_to(B7).parts[0]
                    assert owner.name in (*regression_folders, 'symbolic-links-v3')
                    artifact_record = record if owner.name == folder else json.loads((owner / 'receipt.json').read_text())
                    assert not artifact_record.get('failure')
                    key = str(path.relative_to(owner))
                    assert sha(path) == artifact_record['artifactsSHA256'][key]
            run(command, 'legacy-' + str(index) + '-build')
            old_run = next(c for c in record['commands'] if c and c[0] == old_binary)
            run_args = [binary, *[out / ('legacy-' + str(index) + '-' + Path(p).name) for p in old_run[1:]]]
            result = json.loads(run(run_args, 'legacy-' + str(index) + '-run'))
            proof['legacyRegressions'].append({'predecessor': folder, 'receiptSHA256': sha(B7 / folder / 'receipt.json'),
                                               'optimization': 'O1' if '-O1' in command else 'O3', 'result': result})
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip();objects = []
        for i, source in enumerate([ROOT / 'jsnow/Windows/PreparedPE.c', ROOT / 'jsnow/Windows/PreparedWin32.c', *units]):
            obj = out / ('arm64-' + str(i) + '.o')
            run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-target', 'arm64-apple-ios18.0',
                 '-isysroot', sdk, '-I', ROOT / 'jsnow/Windows', '-c', source, '-o', obj], 'arm64-' + str(i));objects.append(obj)
        archive = out / 'libJsnowLocales-arm64.a';run(['xcrun', 'libtool', '-static', '-o', archive, *objects], 'arm64-archive')
        proof['arm64ArchiveInfo'] = run(['xcrun', 'lipo', '-info', archive], 'arm64-info').strip();proof['arm64CompilationOnly'] = True
        assert all(sha(ROOT / n) == h for n, h in proof['sourceSHA256'].items())
        proof['status'] = 'REAL_1001_LOCALE_BOOL_CALLBACK_ITERATION_AND_LIFETIME_VERIFIED_NOT_GTA_OR_WINDOWS_INSTALLATION_EQUIVALENCE'
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        proof['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        proof['artifactsSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as f:
            f.write('JSNOW LOCALES DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({'status': proof['status'], 'checks': len(proof['checks']), 'legacyRegressions': len(proof['legacyRegressions'])}))


if __name__ == '__main__':
    main()
