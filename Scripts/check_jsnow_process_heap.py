#!/usr/bin/env python3
"""Qualify the bounded process heap with SDK PE calls and real-core rejection checks."""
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
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--decoder', type=Path, required=True)
    p.add_argument('--prior-run', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()):
        raise ValueError('Sole build/execution lane occupied')
    prior = json.loads((a.prior_run / 'receipt.json').read_text())
    old = a.prior_run / 'sources/jsnow/Windows/PreparedWin32.c'
    if sha(old) != prior['sourceSHA256']['jsnow/Windows/PreparedWin32.c']:
        raise ValueError('Prior actual backend changed')
    out = a.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = ['Scripts/check_jsnow_process_heap.py', 'Tests/Fixtures/JsnowProcessHeap.c',
             'Tests/PreparedProcessHeapChecks.c', 'Tests/PreparedProcessHeapPEChecks.c', 'jsnow/Compiler/PreparePE.py',
             *['jsnow/Windows/' + n for n in ['PreparedPE.c', 'PreparedPE.h', 'PreparedWin32.c', 'PreparedWin32.h',
                'PreparedAddressSpace.h', 'PreparedGDI.c', 'PreparedGDI.h', 'PreparedText.m']]]
    proof = {'status': 'INCOMPLETE', 'sourceSHA256': {n: sha(ROOT / n) for n in names},
             'priorNativeReceiptSHA256': sha(a.prior_run / 'receipt.json'), 'decoderSHA256': sha(a.decoder),
             'commands': [], 'cases': [], 'gameUsed': False, 'phoneUsed': False, 'gameplayQualified': False,
             'scope': 'one serialized session-owned default heap; shared backing 4MiB/256 records; CRT allocations retain distinct ownership',
             'rejectionPolicy': 'invalid/stale/foreign pointers and unsupported flags stop; not claimed as Windows-defined invalid-pointer results',
             'references': ['https://learn.microsoft.com/en-us/windows/win32/api/heapapi/nf-heapapi-' + n
                            for n in ['getprocessheap', 'heapalloc', 'heaprealloc', 'heapfree', 'heapsize']]}
    for n in names:
        copy = out / 'sources' / n
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes((ROOT / n).read_bytes())
    (out / 'PriorPreparedWin32.c').write_bytes(old.read_bytes())
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW PROCESS HEAP sole sequential lane ' + out.name + '\n')

    def run(command, name):
        command = list(map(str, command))
        proof['commands'].append(command)
        r = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=120)
        (out / (name + '.log')).write_text(r.stdout + r.stderr)
        r.check_returncode()
        return r.stdout

    try:
        compiler = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        common = [ROOT / 'jsnow/Windows' / n for n in ['PreparedPE.c', 'PreparedGDI.c', 'PreparedText.m']]
        flags = ['-std=c11', '-O1', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                 '-fno-sanitize-recover=undefined', '-I', ROOT / 'jsnow/Windows']
        frameworks = ['-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation', '-pthread']
        objects = []
        for source in [*common, ROOT / 'jsnow/Windows/PreparedWin32.c', out / 'PriorPreparedWin32.c']:
            obj = out / (source.stem + '.o')
            run(['xcrun', 'clang', *flags, '-c', source, '-o', obj], source.stem + '-build')
            objects.append(obj)
        common_objects, current_backend, old_backend = objects[:3], objects[3], objects[4]
        direct = out / 'direct-native'
        run(['xcrun', 'clang', *flags, ROOT / 'Tests/PreparedProcessHeapChecks.c', *common_objects,
             current_backend, *frameworks, '-o', direct], 'direct-build')
        proof['coreChecks'] = json.loads(run([direct], 'direct-run'))
        cases = [('old-unsupported', None, 9), ('valid', None, 0)]
        cases += [(name, n, 3 if n <= 3 else 9) for n, name in enumerate([
            'past-requested', 'use-after-free', 'past-shrunk-size', 'exception-mode', 'no-serialize',
            'wrong-handle', 'interior-free', 'double-free', 'null-realloc'], 1)]
        for name, mode, expected in cases:
            pe = out / (name + '.exe')
            run([compiler, '-O0', '-fno-builtin', '-nostdlib', '-Wl,--entry,ProcessHeapMain',
                 '-Wl,--subsystem,console', '-Wl,--no-insert-timestamp', *([f'-DJN_HEAP_BAD={mode}'] if mode else []),
                 ROOT / 'Tests/Fixtures/JsnowProcessHeap.c', '-lkernel32', '-o', pe], name + '-pe')
            folder = out / (name + '-prepared')
            prepare(pe, a.decoder.resolve(), folder, backend_imports=True, partial=True)
            binary = out / (name + '-native')
            run(['xcrun', 'clang', *flags, folder / 'PreparedProgram.c', *common_objects,
                 old_backend if name == 'old-unsupported' else current_backend,
                 ROOT / 'Tests/PreparedProcessHeapPEChecks.c', *frameworks, '-o', binary], name + '-build')
            result = json.loads(run([binary], name + '-run'))
            for session in result['sessions']:
                if session['status'] != expected or session['interpreted'] or bool(session['exited']) != (expected == 0):
                    raise ValueError('Incorrect process-heap result: ' + name + ': ' + str(session))
                if expected == 0 and (session['exitCode'] or session['outputBytes'] != 32):
                    raise ValueError('Valid heap fixture did not finish')
                if expected and session['outputBytes']:
                    raise ValueError('Rejected request reached subsequent program output')
            proof['cases'].append({'name': name, 'inputSHA256': sha(pe), 'manifestSHA256': sha(folder / 'manifest.json'), **result})
        if proof['cases'][0]['inputSHA256'] != proof['cases'][1]['inputSHA256']:
            raise ValueError('Old/new heap fixture changed')
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip()
        arm = out / 'PreparedWin32-arm64.o'
        run(['xcrun', 'clang', '-target', 'arm64-apple-ios18.0', '-isysroot', sdk, '-std=c11', '-O1',
             '-Wall', '-Wextra', '-Werror', '-I', ROOT / 'jsnow/Windows', '-c', ROOT / 'jsnow/Windows/PreparedWin32.c', '-o', arm], 'arm64-build')
        proof['arm64CompileOnly'] = {'objectSHA256': sha(arm), 'phoneDeployment': False}
        if any(sha(ROOT / n) != h for n, h in proof['sourceSHA256'].items()):
            raise ValueError('Heap sources changed during qualification')
        proof['status'] = 'BOUNDED_PROCESS_HEAP_DATA_SIZE_OWNERSHIP_AND_REJECTIONS_VERIFIED_NOT_GAMEPLAY'
        proof['artifactsSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as f:
            f.write('JSNOW PROCESS HEAP DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({'status': proof['status'], 'cases': len(proof['cases']), 'sessions': 2 * len(proof['cases'])}))


if __name__ == '__main__':
    main()
