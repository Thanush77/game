#!/usr/bin/env python3
"""Qualify the reached processor-number API against the serialized guest model."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import prepare


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def export_rows(output):
    result = {}
    for block in re.findall(r'Export \{(.*?)\}', output, re.S):
        name = re.search(r'Name: (\w+)', block).group(1)
        result[name] = (int(re.search(r'Ordinal: (\w+)', block).group(1), 0),
                        int(re.search(r'RVA: (\w+)', block).group(1), 0))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--decoder', type=Path, required=True)
    parser.add_argument('--original-boundary', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    prior = json.loads(args.original_boundary.read_text())
    if (prior.get('failure') or prior['status'] != 'CURRENT_CALLBACK_BACKEND_ORIGINAL_NATIVE_STARTUP_OBSERVED_FOR_INVESTIGATION_NOT_GAMEPLAY' or
            not prior['baselineEntireRecordedStateMatches'] or not prior['first-writeEntireRecordedStateMatches']):
        raise ValueError('Actual current original startup investigation required')
    calls = prior['result']['apiTrace']
    if (calls[-1]['handled'] or calls[-1]['function'] != 'GetProcAddress' or
            bytes.fromhex(calls[-1]['inputString']['hex']) != b'GetCurrentProcessorNumber\0' or
            calls[-2]['handled'] != 1 or calls[-2]['raxAfter'] != '0x76001330'):
        raise ValueError('Reached processor-number lookup after real callback export required')
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    assert not any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = ['Scripts/check_jsnow_processor_number.py', 'Tests/PreparedProcessorNumberChecks.c', 'Tests/Fixtures/JsnowProcessorNumber.c',
             *['jsnow/Windows/' + n for n in ('PreparedPE.c', 'PreparedPE.h', 'PreparedImageLifecycle.inc', 'PreparedImageNamespace.inc',
                                             'PreparedSimpleCallbacks.inc', 'PreparedAddressSpace.h', 'PreparedWin32.c', 'PreparedWin32.h',
                                             'PreparedGDI.c', 'PreparedGDI.h', 'PreparedText.m')],
             *['jsnow/Compiler/' + p.name for p in (ROOT / 'jsnow/Compiler').glob('*.py')]]
    proof = {'status': 'INCOMPLETE', 'sourceSHA256': {n: sha(ROOT / n) for n in names},
             'originalBoundaryReceiptSHA256': sha(args.original_boundary), 'decoderSHA256': sha(args.decoder),
             'commands': [], 'checks': [], 'phoneUsed': False, 'gameplayQualified': False,
             'guestProcessors': 1, 'physicalCPUPerformanceClaimed': False, 'fpsQualified': False, 'longSessionHeatQualified': False}
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW PROCESSOR NUMBER sole sequential lane ' + out.name + '\n')

    def run(command, label, timeout=120):
        command = list(map(str, command))
        proof['commands'].append(command)
        p = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        (out / (label + '.log')).write_text(p.stdout + p.stderr)
        p.check_returncode()
        return p.stdout

    try:
        for name in names:
            target = out / 'sources' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        cc = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        pe = out / 'processor.exe'
        run([cc, '-O0', '-fno-builtin', '-nostdlib', '-Wl,--entry,ProcessorMain', '-Wl,--subsystem,console',
             '-Wl,--no-insert-timestamp', ROOT / 'Tests/Fixtures/JsnowProcessorNumber.c', '-lkernel32', '-o', pe], 'windows')
        symbols = {}
        wanted = ('ProcessorWorker', 'ProcessorRecords', 'ProcessorCount', 'ProcessorMask')
        for line in run([cc.parent / 'llvm-nm', '-n', pe], 'symbols').splitlines():
            fields = line.split()
            if len(fields) == 3 and fields[2] in wanted:
                symbols[fields[2]] = int(fields[0], 16)
        assert len(symbols) == len(wanted)
        prepared = out / 'prepared'
        manifest = prepare(pe, args.decoder.resolve(), prepared, backend_imports=True, partial=True)
        assert not manifest['unsupportedInstructions']
        proof['inputSHA256'] = sha(pe)
        proof['manifestSHA256'] = sha(prepared / 'manifest.json')
        defines = ['-D' + macro + '=' + hex(symbols[name]) for macro, name in
                   (('PROCESSOR_WORKER', 'ProcessorWorker'), ('PROCESSOR_RECORDS', 'ProcessorRecords'),
                    ('PROCESSOR_COUNT', 'ProcessorCount'), ('PROCESSOR_MASK', 'ProcessorMask'))]
        flags = ['-std=c11', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                 '-fno-sanitize-recover=undefined', '-fno-omit-frame-pointer', '-pthread', '-I', ROOT / 'jsnow/Windows']
        graphics = []
        for name in ('PreparedGDI.c', 'PreparedText.m'):
            obj = out / (Path(name).stem + '.o')
            run(['xcrun', 'clang', *flags, '-O1', '-c', ROOT / 'jsnow/Windows' / name, '-o', obj], name + '-build')
            graphics.append(obj)
        baseline = ROOT / 'Reports/local/jsnow-m6-20261107/callback-export-v2'
        baseline_proof = json.loads((baseline / 'receipt.json').read_text())
        old_module = baseline / 'dynamic/kernel32-O1.dll'
        assert sha(old_module) == baseline_proof['artifactsSHA256']['dynamic/kernel32-O1.dll']
        old = export_rows(run([cc.parent / 'llvm-readobj', '--coff-exports', old_module], 'prior-module'))
        assert len(old) == 52
        units = [prepared / n for n in manifest['translationUnits']] or [prepared / 'PreparedProgram.c']
        for level in ('O1', 'O3'):
            binary = out / ('check-' + level)
            run(['xcrun', 'clang', *flags, '-' + level, *defines, *units, ROOT / 'Tests/PreparedProcessorNumberChecks.c',
                 *graphics, '-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation', '-o', binary], level + '-build')
            module = out / ('kernel32-' + level + '.dll')
            result = json.loads(run([binary, module], level + '-run'))
            assert result['guestProcessors'] == 1 and not result['gameExecuted']
            assert all(value for key, value in result.items() if key not in ('guestProcessors', 'gameExecuted'))
            rows = export_rows(run([cc.parent / 'llvm-readobj', '--coff-exports', module], level + '-exports'))
            assert len(rows) == 53 and rows['GetCurrentProcessorNumber'] == (53, 0x1340)
            assert all(rows[name] == value for name, value in old.items())
            proof['checks'].append({'optimization': level, 'prior52OrdinalsAndRVAsUnchanged': True, **result})
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip()
        objects = []
        for index, source in enumerate([ROOT / 'jsnow/Windows/PreparedPE.c', ROOT / 'jsnow/Windows/PreparedWin32.c', *units]):
            obj = out / ('arm64-' + str(index) + '.o')
            run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-target', 'arm64-apple-ios18.0',
                 '-isysroot', sdk, '-I', ROOT / 'jsnow/Windows', '-c', source, '-o', obj], 'arm64-' + str(index))
            objects.append(obj)
        archive = out / 'libJsnowProcessorNumber-arm64.a'
        run(['xcrun', 'libtool', '-static', '-o', archive, *objects], 'arm64-archive')
        proof['arm64ArchiveInfo'] = run(['xcrun', 'lipo', '-info', archive], 'arm64-info').strip()
        proof['arm64CompilationOnly'] = True
        assert all(sha(ROOT / n) == h for n, h in proof['sourceSHA256'].items())
        proof['status'] = 'SINGLE_VIRTUAL_PROCESSOR_NUMBER_MAIN_WORKERS_AND_NATIVE_EXPORT_VERIFIED_NOT_PARALLELISM_OR_GAMEPLAY'
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        proof['artifactsSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as f:
            f.write('JSNOW PROCESSOR NUMBER DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({'status': proof['status'], 'checks': proof['checks']}))


if __name__ == '__main__':
    main()
