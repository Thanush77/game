#!/usr/bin/env python3
"""Qualify real guest link state, provider reads and the reached Windows API."""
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


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exports(output):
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
    assert not prior.get('failure') and prior.get('finishedUTC')
    call = prior['result']['apiTrace'][-1]
    assert call['function'] == 'GetProcAddress' and not call['handled']
    assert bytes.fromhex(call['inputString']['hex']) == b'CreateSymbolicLinkW\0'
    assert call['ip'] == '0x141816c84'
    decoder_reference = json.loads((ROOT / 'Reports/local/jsnow-m6-20261107/processor-topology-v1/receipt.json').read_text())
    if sha(args.decoder) != decoder_reference['decoderSHA256']:
        raise ValueError('Use the qualified current decoder, not the older signed-block protocol')
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    assert not any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = ['Scripts/check_jsnow_symbolic_links.py', 'Tests/Fixtures/JsnowSymbolicLinks.c',
             'Tests/PreparedFilesChecks.c', 'Tests/PreparedSymbolicLinksChecks.c']
    names += [p.relative_to(ROOT).as_posix() for folder in ('jsnow/Compiler', 'jsnow/Windows')
              for p in (ROOT / folder).rglob('*') if p.is_file() and p.suffix in ('.py', '.c', '.h', '.inc', '.m')]
    proof = {'status': 'INCOMPLETE', 'sourceSHA256': {n: sha(ROOT / n) for n in names},
             'originalBoundaryReceiptSHA256': sha(args.original_boundary), 'decoderSHA256': sha(args.decoder),
             'commands': [], 'checks': [], 'phoneUsed': False, 'liveTelegram': False, 'gameplayQualified': False,
             'fpsQualified': False, 'longSessionHeatQualified': False,
             'pathScope': 'ASCII C: DOS paths under MAX_PATH; no host files/UNC/devices/Unicode',
             'defaultGuestPolicy': 'Private writable empty C: volume, guest link privilege, no Developer Mode; no host OS privilege',
             'providerScope': 'Immutable file IDs/sizes and exact synchronous bounded read callback; account/checksums owned by provider, no live TDLib attachment here'}
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW SYMBOLIC LINKS sole sequential lane ' + out.name + '\n')

    def run(command, label, timeout=180):
        command = list(map(str, command));proof['commands'].append(command)
        p = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        (out / (label + '.log')).write_text(p.stdout + p.stderr)
        p.check_returncode()
        return p.stdout

    try:
        for name in names:
            target = out / 'sources' / name
            target.parent.mkdir(parents=True, exist_ok=True);target.write_bytes((ROOT / name).read_bytes())
        flags = ['-std=c11', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                 '-fno-sanitize-recover=undefined', '-fno-omit-frame-pointer', '-pthread', '-I', ROOT / 'jsnow/Windows']
        for level in ('O1', 'O3'):
            binary = out / ('files-' + level)
            run(['xcrun', 'clang', *flags, '-' + level, ROOT / 'Tests/PreparedFilesChecks.c', '-o', binary], 'files-' + level + '-build')
            result = json.loads(run([binary], 'files-' + level + '-run'))
            assert all(v for k, v in result.items() if k not in ('hostFilesWritten', 'liveTelegram', 'gameExecuted'))
            assert not any(result[k] for k in ('hostFilesWritten', 'liveTelegram', 'gameExecuted'))
            proof['checks'].append({'scope': 'shared-filesystem', 'optimization': level, **result})
        cc = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        pe = out / 'links.exe'
        run([cc, '-O0', '-fno-builtin', '-nostdlib', '-Wl,--entry,LinksMain', '-Wl,--subsystem,console',
             '-Wl,--no-insert-timestamp', ROOT / 'Tests/Fixtures/JsnowSymbolicLinks.c', '-lkernel32', '-o', pe], 'windows')
        wanted = ('LinksReady', 'LinksRelease', 'LinksHeartbeat', 'LinksDone', 'LinksMode')
        symbols = {}
        for line in run([cc.parent / 'llvm-nm', '-n', pe], 'symbols').splitlines():
            fields = line.split()
            if len(fields) == 3 and fields[2] in wanted:
                symbols[fields[2]] = int(fields[0], 16)
        assert len(symbols) == len(wanted)
        defines = ['-D' + macro + '=' + hex(symbols[name]) for macro, name in
                   (('LINKS_READY', 'LinksReady'), ('LINKS_RELEASE', 'LinksRelease'), ('LINKS_HEARTBEAT', 'LinksHeartbeat'),
                    ('LINKS_DONE', 'LinksDone'), ('LINKS_MODE', 'LinksMode'))]
        prepared = out / 'prepared'
        manifest = prepare(pe, args.decoder.resolve(), prepared, backend_imports=True, partial=True)
        assert not manifest['unsupportedInstructions']
        proof['inputSHA256'] = sha(pe);proof['manifestSHA256'] = sha(prepared / 'manifest.json')
        units = [prepared / n for n in manifest['translationUnits']] or [prepared / 'PreparedProgram.c']
        graphics = []
        for name in ('PreparedGDI.c', 'PreparedText.m'):
            obj = out / (Path(name).stem + '.o')
            run(['xcrun', 'clang', *flags, '-O1', '-c', ROOT / 'jsnow/Windows' / name, '-o', obj], name + '-build');graphics.append(obj)
        prior_dir = ROOT / 'Reports/local/jsnow-m6-20261107/processor-topology-v1'
        old = json.loads((prior_dir / 'receipt.json').read_text());old_module = prior_dir / 'kernel32-O1.dll'
        assert sha(old_module) == old['artifactsSHA256'][old_module.name]
        previous = exports(run([cc.parent / 'llvm-readobj', '--coff-exports', old_module], 'prior-exports'))
        assert len(previous) == 54
        for level in ('O1', 'O3'):
            binary = out / ('api-' + level)
            run(['xcrun', 'clang', *flags, '-' + level, *defines, *units, ROOT / 'Tests/PreparedSymbolicLinksChecks.c', *graphics,
                 '-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation', '-o', binary], level + '-build')
            module = out / ('kernel32-' + level + '.dll')
            result = json.loads(run([binary, module], level + '-run'))
            assert all(v for k, v in result.items() if k not in ('hostSymlinksCreated', 'liveTelegram', 'gameExecuted'))
            assert not any(result[k] for k in ('hostSymlinksCreated', 'liveTelegram', 'gameExecuted'))
            current = exports(run([cc.parent / 'llvm-readobj', '--coff-exports', module], level + '-exports'))
            assert len(current) == 55 and current['CreateSymbolicLinkW'] == (55, 0x1360)
            assert all(current[k] == v for k, v in previous.items())
            proof['checks'].append({'scope': 'actual-Windows-API', 'optimization': level, 'prior54ExportOrdinalsAndRVAsUnchanged': True, **result})
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip();objects = []
        for i, source in enumerate([ROOT / 'jsnow/Windows/PreparedPE.c', ROOT / 'jsnow/Windows/PreparedWin32.c', *units]):
            obj = out / ('arm64-' + str(i) + '.o')
            run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-target', 'arm64-apple-ios18.0',
                 '-isysroot', sdk, '-I', ROOT / 'jsnow/Windows', '-c', source, '-o', obj], 'arm64-' + str(i));objects.append(obj)
        archive = out / 'libJsnowSymbolicLinks-arm64.a'
        run(['xcrun', 'libtool', '-static', '-o', archive, *objects], 'arm64-archive')
        proof['arm64ArchiveInfo'] = run(['xcrun', 'lipo', '-info', archive], 'arm64-info').strip()
        proof['arm64CompilationOnly'] = True
        assert all(sha(ROOT / n) == digest for n, digest in proof['sourceSHA256'].items())
        proof['status'] = 'REAL_WINDOWS_SYMBOLIC_LINK_STATE_AND_EXACT_PROVIDER_READS_VERIFIED_NOT_GTA_OR_LIVE_TELEGRAM'
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        proof['artifactsSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as f:
            f.write('JSNOW SYMBOLIC LINKS DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({'status': proof['status'], 'checks': len(proof['checks'])}))


if __name__ == '__main__':
    main()
