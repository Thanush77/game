#!/usr/bin/env python3
"""Qualify guest identity and real monotonic-clock startup services."""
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
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()):
        raise ValueError('Sole build/execution lane occupied')
    out = a.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = ['Scripts/check_jsnow_startup_services.py', 'Tests/Fixtures/JsnowStartupServices.c',
             'Tests/PreparedStartupServicesChecks.c', 'jsnow/Compiler/PreparePE.py',
             *['jsnow/Windows/' + n for n in ['PreparedPE.c', 'PreparedPE.h', 'PreparedWin32.c', 'PreparedWin32.h',
                'PreparedAddressSpace.h', 'PreparedGDI.c', 'PreparedGDI.h', 'PreparedText.m']]]
    proof = {'status': 'INCOMPLETE', 'sourceSHA256': {n: sha(ROOT / n) for n in names},
             'commands': [], 'cases': [], 'gameUsed': False, 'phoneUsed': False, 'gameplayQualified': False,
             'counterSource': 'CLOCK_MONOTONIC nanoseconds; 1000000000 counts/second',
             'identityScope': 'one guest process and one serialized guest thread per session; runtime-owned unique DWORD IDs'}
    for n in names:
        copy = out / 'sources' / n
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes((ROOT / n).read_bytes())
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW STARTUP IDENTITY CLOCK sole sequential lane ' + out.name + '\n')
    def run(command, name):
        command = list(map(str, command))
        proof['commands'].append(command)
        r = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=90)
        (out / (name + '.log')).write_text(r.stdout + r.stderr)
        r.check_returncode()
        return r.stdout
    try:
        compiler = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        cases = [('valid', [], 0)]
        cases += [(f'{kind}-{pointer}', [f'-DJN_BAD_CLOCK={mode}', *(['-DJN_FREQUENCY=1'] if kind == 'frequency' else [])], 3)
                  for kind in ['counter', 'frequency'] for pointer, mode in [('null', 1), ('readonly', 2), ('cross-bound', 3)]]
        services = [ROOT / 'jsnow/Windows' / n for n in ['PreparedPE.c', 'PreparedWin32.c', 'PreparedGDI.c', 'PreparedText.m']]
        flags = ['-std=c11', '-O1', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                 '-fno-sanitize-recover=undefined', '-I', ROOT / 'jsnow/Windows']
        frameworks = ['-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation', '-pthread']
        for name, defines, expected in cases:
            pe = out / (name + '.exe')
            run([compiler, '-O0', '-fno-builtin', '-nostdlib', '-Wl,--entry,StartupServicesMain',
                 '-Wl,--subsystem,console', '-Wl,--no-insert-timestamp', *defines,
                 ROOT / 'Tests/Fixtures/JsnowStartupServices.c', '-lkernel32', '-o', pe], name + '-pe')
            folder = out / (name + '-prepared')
            manifest = prepare(pe, a.decoder.resolve(), folder, backend_imports=True, partial=True)
            binary = out / (name + '-native')
            run(['xcrun', 'clang', *flags, folder / 'PreparedProgram.c', *services,
                 ROOT / 'Tests/PreparedStartupServicesChecks.c', *frameworks, '-o', binary], name + '-build')
            result = json.loads(run([binary], name + '-run'))
            for session in result['sessions']:
                if session['status'] != expected or session['interpreted'] or (bool(session['exited']) != (expected == 0)):
                    raise ValueError('Incorrect startup service result: ' + name + ': ' + str(session))
                if expected == 0 and (session['exitCode'] or session['outputBytes'] != 56):
                    raise ValueError('Valid identity/clock fixture did not finish')
                if expected and session['outputBytes']:
                    raise ValueError('Rejected pointer reached subsequent program output')
            proof['cases'].append({'name': name, 'inputSHA256': sha(pe), 'manifestSHA256': sha(folder / 'manifest.json'), **result})
        if any(sha(ROOT / n) != h for n, h in proof['sourceSHA256'].items()):
            raise ValueError('Startup services changed during qualification')
        proof['status'] = 'GUEST_IDENTITY_AND_REAL_MONOTONIC_CLOCK_WITH_POINTER_REJECTIONS_VERIFIED_NOT_GAMEPLAY'
        proof['artifactsSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as f:
            f.write('JSNOW STARTUP IDENTITY CLOCK DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({'status': proof['status'], 'cases': len(proof['cases']), 'sessions': 2 * len(proof['cases'])}))


if __name__ == '__main__':
    main()
