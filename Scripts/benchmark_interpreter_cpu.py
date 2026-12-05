#!/usr/bin/env python3
"""Compare two JIT-free CPU cores on original AMD64 Wine leaf functions.

Host-only measurement, with software MMU in both engines. This does not run a
Windows process, GTA, graphics or an iPhone, or change the gameplay runtime.
"""
import argparse
import hashlib
import json
import platform
import statistics
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLINK_PIN = 'f006a4fc6f9b8de9272504fdff0dbbe5ce5dc580'
NTDLL_PIN = '2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'Reports/local/interpreter-cpu-20261005')
    parser.add_argument('--skip-blink-build', action='store_true')
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    blink = ROOT / 'ThirdParty/downloads/blink-interpreter'
    revision = subprocess.check_output(['git', '-C', str(blink), 'rev-parse', 'HEAD'], text=True).strip()
    if revision != BLINK_PIN:
        raise RuntimeError('Unexpected upstream Blink source revision')
    tci = ROOT / 'ThirdParty/build/unicorn-tci-current-mac'
    headers = ROOT / 'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'
    if '#define CONFIG_TCG_INTERPRETER 1' not in (tci / 'config-host.h').read_text():
        raise RuntimeError('Unicorn must be built with the TCG interpreter')
    dll = ROOT / 'ThirdParty/build/wine-interpreter-x64/dlls/ntdll/x86_64-windows/ntdll.dll'
    if digest(dll) != NTDLL_PIN:
        raise RuntimeError('Original NTDLL input changed')
    if not args.skip_blink_build:
        with (out / 'blink-build.log').open('w') as log:
            subprocess.run(['./configure', 'MODE=opt', '--disable-jit', '--disable-sockets', '--disable-fork'],
                           cwd=blink, check=True, stdout=log, stderr=subprocess.STDOUT)
            subprocess.run(['gmake', '-j2', 'o/opt/blink/blink.a'], cwd=blink,
                           check=True, stdout=log, stderr=subprocess.STDOUT)
    config = (blink / 'config.h').read_text()
    if '\n#define DISABLE_JIT\n' not in config:
        raise RuntimeError('Blink must compile out JIT, rather than disable it at run time')
    sources = [ROOT / 'Tests' / name for name in (
        'InterpreterCpuBenchmarkMain.c', 'BlinkCpuBenchmark.c', 'TciCpuBenchmark.c')]
    sources.append(ROOT / 'RuntimeDeviceProbe/JitFreePEImage.c')
    binary = out / 'interpreter-cpu-benchmark'
    objects = []
    compiler = ['xcrun', 'clang']
    target = ['-target', 'x86_64-apple-macos14.8']
    with (out / 'harness-build.log').open('w') as log:
        for source in sources:
            obj = out / (source.stem + '.o')
            command = compiler + target + ['-std=c11', '-O3', '-g', '-DNDEBUG', '-D_DARWIN_C_SOURCE',
                '-Wall', '-Wextra', '-Werror', '-I' + str(ROOT / 'Tests'),
                '-I' + str(ROOT / 'RuntimeDeviceProbe'), '-I' + str(headers)]
            if source.name == 'BlinkCpuBenchmark.c':
                # Use only matching upstream headers/config; no WineGlass fork.
                command += ['-iquote', str(blink), '-pthread']
            subprocess.run(command + ['-c', str(source), '-o', str(obj)],
                           check=True, stdout=log, stderr=subprocess.STDOUT)
            objects.append(str(obj))
        subprocess.run(compiler + target + objects + [str(blink / 'o/opt/blink/blink.a'),
            str(tci / 'libunicorn.a'), '-pthread', '-lm', '-o', str(binary)],
            check=True, stdout=log, stderr=subprocess.STDOUT)
    run = subprocess.run([str(binary), str(dll)], capture_output=True, text=True, timeout=45)
    (out / 'execution.jsonl').write_text(run.stdout)
    (out / 'execution.stderr.log').write_text(run.stderr)
    cases = [json.loads(line) for line in run.stdout.splitlines() if line.startswith('{')]
    groups = []
    for name in ('RtlComputeCrc32', 'RtlCompareMemory'):
        for size in (4096, 65536, 262144):
            group = [case for case in cases if case['function'] == name and case['bytes'] == size]
            if not group:
                continue
            t = statistics.median(case['tci']['milliseconds'] for case in group)
            b = statistics.median(case['blink']['milliseconds'] for case in group)
            groups.append({'function': name, 'bytes': size, 'samples': len(group),
                'passed': all(case['tci']['passed'] and case['blink']['passed'] for case in group),
                'tciMedianMilliseconds': t, 'blinkMedianMilliseconds': b,
                'tciOverBlinkTotalTime': t / b if b else None})
    report = {'scope': 'MAC HOST ONLY: original AMD64 Windows CPU leaf functions',
        'time': datetime.now(timezone.utc).isoformat(), 'host': platform.platform(),
        'passed': run.returncode == 0 and len(cases) == 18 and all(
            case['tci']['passed'] and case['blink']['passed'] for case in cases),
        'gtaVTested': False, 'physicalIPhoneTested': False,
        'fullWindowsIntegrationQualified': False, 'graphicsQualified': False,
        'standaloneGta60SecondsQualified': False, 'jitEnabled': False,
        'softwareMmuBothEngines': True,
        'timing': 'Fresh VM creation, memory mapping/copy and first function call; excludes VM destruction and disk read',
        'instructionCounting': 'Blink loop counter; TCI count unavailable without changing its execution path',
        'limitations': ['Integer leaf functions only: no x87, arbitrary contexts, threads, Windows calls or games',
            'Intel Mac timing does not predict ARM iPhone performance or frame rate',
            'A fresh VM is not a full cold process: source bytes and host allocator/cache are reused'],
        'blinkRevision': revision, 'ntdllSha256': digest(dll),
        'blinkConfig': config, 'blinkArchiveSha256': digest(blink / 'o/opt/blink/blink.a'),
        'tciArchiveSha256': digest(tci / 'libunicorn.a'), 'executableSha256': digest(binary),
        'compiler': subprocess.check_output(compiler + ['--version'], text=True),
        'sourceSha256': {str(p.relative_to(ROOT)): digest(p) for p in sources + [
            ROOT / 'Tests/InterpreterCpuBenchmark.h', Path(__file__).resolve()]},
        'exitCode': run.returncode, 'cases': cases, 'groups': groups}
    (out / 'comparison.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('passed', 'scope', 'groups')}, indent=2))
    if not report['passed']:
        raise SystemExit(1)

if __name__ == '__main__':
    main()
