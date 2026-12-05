#!/usr/bin/env python3
"""Qualify initial stack-guarantee query and explicit rejection of unsupported reservations."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import prepare


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['decoder', 'prior-run', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()):
        raise ValueError('Sole build/execution lane occupied')
    prior = json.loads((args.prior_run / 'receipt.json').read_text())
    old = args.prior_run / 'sources/jsnow/Windows/PreparedWin32.c'
    if prior.get('failure') or sha(old) != prior['sourceSHA256']['jsnow/Windows/PreparedWin32.c']:
        raise ValueError('Prior source changed')
    output = args.output.resolve()
    output.relative_to(ROOT / 'Reports/local')
    output.mkdir(parents=True, exist_ok=False)
    sources = ['Scripts/check_jsnow_stack_guarantee.py', 'Tests/Fixtures/JsnowStackGuarantee.c',
               'Tests/PreparedStackGuaranteeChecks.c', 'Tests/PreparedModuleExportChecks.c', 'jsnow/Compiler/PreparePE.py',
               *['jsnow/Windows/' + n for n in ['PreparedPE.c', 'PreparedPE.h', 'PreparedWin32.c', 'PreparedWin32.h',
                                               'PreparedAddressSpace.h', 'PreparedGDI.c', 'PreparedGDI.h', 'PreparedText.m']]]
    proof = {'status': 'INCOMPLETE', 'sourceSHA256': {n: sha(ROOT / n) for n in sources}, 'commands': [], 'cases': [],
             'priorActualReceiptSHA256': sha(args.prior_run / 'receipt.json'), 'decoderSHA256': sha(args.decoder),
             'scope': 'Only zero-ULONG initial reservation query for one serialized thread; all nonzero sizes stop without mutation; no overflow/SEH support',
             'overflowHandlingClaimed': False, 'gameplayQualified': False, 'phoneUsed': False,
             'directWindowsOraclePerformed': False,
             'references': ['https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-setthreadstackguarantee',
                            'https://github.com/wine-mirror/wine/blob/723d1bf5132768276cea9bc35ab59c83557bb5fb/dlls/kernel32/tests/thread.c']}
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as stream:
        stream.write('\nJSNOW STACK GUARANTEE QUERY sole sequential lane ' + output.name + '\n')

    def run(command, name):
        command = list(map(str, command))
        proof['commands'].append(command)
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=120)
        (output / (name + '.log')).write_text(result.stdout + result.stderr)
        result.check_returncode()
        return result.stdout

    try:
        for name in sources:
            target = output / 'sources' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        (output / 'PriorPreparedWin32.c').write_bytes(old.read_bytes())
        compiler = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        flags = ['-std=c11', '-O1', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                 '-fno-sanitize-recover=undefined', '-I', ROOT / 'jsnow/Windows']
        frameworks = ['-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation', '-pthread']
        objects = []
        for source in [*[ROOT / 'jsnow/Windows' / n for n in ['PreparedPE.c', 'PreparedGDI.c', 'PreparedText.m', 'PreparedWin32.c']], output / 'PriorPreparedWin32.c']:
            obj = output / (source.stem + '.o')
            run(['xcrun', 'clang', *flags, '-c', source, '-o', obj], source.stem + '-build')
            objects.append(obj)
        common, current, previous = objects[:3], objects[3], objects[4]
        direct = output / 'stack-guarantee-core'
        run(['xcrun', 'clang', *flags, ROOT / 'Tests/PreparedStackGuaranteeChecks.c', *common, current, *frameworks, '-o', direct], 'core-build')
        proof['coreChecks'] = json.loads(run([direct], 'core-run'))
        for mode, name in enumerate(['valid-query', 'positive-reservation', 'null-pointer', 'readonly-output', 'overflow-pointer', 'imported-positive']):
            pe = output / (name + '.exe')
            run([compiler, '-O0', '-fno-builtin', '-nostdlib', '-Wl,--entry,StackGuaranteeMain', '-Wl,--subsystem,console',
                 '-Wl,--no-insert-timestamp', '-DJN_STACK_GUARANTEE_MODE=' + str(mode), ROOT / 'Tests/Fixtures/JsnowStackGuarantee.c', '-lkernel32', '-o', pe], name + '-pe')
            folder = output / (name + '-prepared')
            prepare(pe, args.decoder.resolve(), folder, backend_imports=True, partial=True)
            expected = 0 if not mode else 4 if mode <= 4 else 9
            for label, backend, status in [('current', current, expected), *([('prior', previous, 9)] if not mode else [])]:
                binary = output / (name + '-' + label)
                run(['xcrun', 'clang', *flags, folder / 'PreparedProgram.c', *common, backend,
                     ROOT / 'Tests/PreparedModuleExportChecks.c', *frameworks, '-o', binary], name + '-' + label + '-build')
                result = json.loads(run([binary], name + '-' + label + '-run'))
                for session in result['sessions']:
                    if session['status'] != status or bool(session['exited']) != (status == 0) or session['interpreted'] or (not status and (session['exitCode'] or session['outputBytes'] != 4)) or (status and session['outputBytes']):
                        raise ValueError('Wrong stack guarantee result ' + name + ' ' + label + ': ' + str(session))
                proof['cases'].append({'name': name, 'backend': label, 'inputSHA256': sha(pe), 'manifestSHA256': sha(folder / 'manifest.json'), **result})
        if any(sha(ROOT / n) != h for n, h in proof['sourceSHA256'].items()):
            raise ValueError('Stack guarantee sources changed')
        proof['status'] = 'INITIAL_STACK_GUARANTEE_QUERY_AND_NONZERO_REJECTIONS_VERIFIED_NOT_OVERFLOW_OR_SEH'
        proof['indirectNativeRejectionStatus'] = 4
        proof['importedServiceRejectionStatus'] = 9
        proof['artifactsSHA256'] = {str(path.relative_to(output)): sha(path) for path in output.rglob('*') if path.is_file()}
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        (output / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as stream:
            stream.write('JSNOW STACK GUARANTEE QUERY DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({'status': proof['status'], 'cases': len(proof['cases']), 'coreChecks': proof.get('coreChecks')}))


if __name__ == '__main__':
    main()
