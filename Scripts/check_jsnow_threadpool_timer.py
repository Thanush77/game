#!/usr/bin/env python3
"""Qualify never-armed threadpool timer association/lifecycle; reject scheduling explicitly."""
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
    sources = ['Scripts/check_jsnow_threadpool_timer.py', 'Tests/Fixtures/JsnowThreadpoolTimer.c',
               'Tests/PreparedThreadpoolTimerChecks.c', 'Tests/PreparedSemaphorePEChecks.c', 'jsnow/Compiler/PreparePE.py',
               *['jsnow/Windows/' + n for n in ['PreparedPE.c', 'PreparedPE.h', 'PreparedWin32.c', 'PreparedWin32.h',
                                               'PreparedAddressSpace.h', 'PreparedGDI.c', 'PreparedGDI.h', 'PreparedText.m']]]
    proof = {'status': 'INCOMPLETE', 'sourceSHA256': {n: sha(ROOT / n) for n in sources}, 'commands': [], 'cases': [],
             'priorActualReceiptSHA256': sha(args.prior_run / 'receipt.json'), 'decoderSHA256': sha(args.decoder),
             'scope': '32 owned never-armed timer objects; retained callback/context; cancel/empty wait/query/close; every deadline/custom environment stops; global monotonic DWORD identity namespace',
             'workerThreadsImplemented': False, 'timerDeadlinesImplemented': False, 'gameplayQualified': False, 'phoneUsed': False,
             'directWindowsOraclePerformed': False,
             'references': ['https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-'+n for n in
                            ['createthreadpooltimer','setthreadpooltimer','waitforthreadpooltimercallbacks','closethreadpooltimer','isthreadpooltimerset']]}
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as stream:
        stream.write('\nJSNOW UNARMED THREADPOOL TIMER sole sequential lane ' + output.name + '\n')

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
        direct = output / 'threadpool-timer-core'
        run(['xcrun', 'clang', *flags, ROOT / 'Tests/PreparedThreadpoolTimerChecks.c', *common, *frameworks, '-o', direct], 'core-build')
        proof['coreChecks'] = json.loads(run([direct], 'core-run'))
        overlap=output/'timer-namespace-overlap'
        run(['xcrun','clang',*flags,'-DJN_TIMER_OVERLAP_CASE=1',ROOT/'Tests/PreparedThreadpoolTimerChecks.c',
             *common,*frameworks,'-o',overlap],'namespace-overlap-build')
        proof['namespaceOverlapChecks']=json.loads(run([overlap],'namespace-overlap-run'))
        for mode, name in enumerate(['valid', 'arm-immediate', 'custom-environment', 'null-callback', 'stale-object', 'double-close', 'wrong-close-api', 'cancel-parameters', 'imported-arm', 'outside-callback']):
            pe = output / (name + '.exe')
            run([compiler, '-O0', '-fno-builtin', '-nostdlib', '-Wl,--entry,ThreadpoolTimerMain', '-Wl,--subsystem,console',
                 '-Wl,--no-insert-timestamp', '-DJN_TIMER_MODE=' + str(mode), ROOT / 'Tests/Fixtures/JsnowThreadpoolTimer.c', '-lkernel32', '-o', pe], name + '-pe')
            folder = output / (name + '-prepared')
            prepare(pe, args.decoder.resolve(), folder, backend_imports=True, partial=True)
            expected = 0 if not mode else 9 if mode in (6,8) else 4
            for label, backend, status in [('current', current, expected), *([('prior', previous, 9)] if not mode else [])]:
                binary = output / (name + '-' + label)
                run(['xcrun', 'clang', *flags, folder / 'PreparedProgram.c', *common, backend,
                     ROOT / 'Tests/PreparedSemaphorePEChecks.c', *frameworks, '-o', binary], name + '-' + label + '-build')
                result = json.loads(run([binary], name + '-' + label + '-run'))
                for session in result['sessions']:
                    if session['status'] != status or bool(session['exited']) != (status == 0) or session['interpreted'] or (not status and (session['exitCode'] or session['outputBytes'] != 4)) or (status and session['outputBytes']):
                        raise ValueError('Wrong threadpool timer result ' + name + ' ' + label + ': ' + str(session))
                proof['cases'].append({'name': name, 'backend': label, 'inputSHA256': sha(pe), 'manifestSHA256': sha(folder / 'manifest.json'), **result})
        if any(sha(ROOT / n) != h for n, h in proof['sourceSHA256'].items()):
            raise ValueError('Threadpool timer sources changed')
        proof['status'] = 'NEVER_ARMED_THREADPOOL_TIMER_LIFECYCLE_AND_REJECTIONS_VERIFIED_NOT_WORKER_SCHEDULER'
        proof['indirectNativeRejectionStatus'] = 4
        proof['importedServiceRejectionStatus'] = 9
        proof['artifactsSHA256'] = {str(path.relative_to(output)): sha(path) for path in output.rglob('*') if path.is_file()}
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        (output / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as stream:
            stream.write('JSNOW UNARMED THREADPOOL TIMER DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({'status': proof['status'], 'cases': len(proof['cases']), 'coreChecks': proof.get('coreChecks')}))


if __name__ == '__main__':
    main()
