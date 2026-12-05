#!/usr/bin/env python3
"""Collect independent standalone-runtime regressions, without stopping at the first failure.

Runs one compiler/test at a time on the 8 GB Mac. This is host qualification,
not proof of a displayed GTA frame, disconnected launch, or startup latency.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]

def suites():
    result = []
    def add(name, script, report='result.json', *flags):
        result.append((name, ['Scripts/' + script, *flags], report))
    add('cpu-and-original-wine', 'probe_blink_wine_process.py', 'integration.json', '--block-dispatch')
    for name in ('float80_store', 'publication', 'frame_copy', 'memory_search'):
        add('cpu-' + name.replace('_', '-'), 'test_blink_' + name + '.py', 'result.json',
            *(['--block-dispatch'] if name in ('float80_store', 'publication') else []))
    for name in ('memory', 'files', 'environment', 'modules', 'tls'):
        add('windows-' + name, 'test_jit_free_wine_bridge.py', name + '-host-tests.json', '--' + name)
    add('api-sets', 'test_jit_free_api_set.py', 'api-set-host-tests.json')
    add('callbacks-and-system-time', 'test_jit_free_callbacks.py', 'result.json', '--nt-trace')
    add('window-startup', 'test_jit_free_window_startup.py')
    add('gdi', 'test_jit_free_gdi.py', 'result.json', '--gdi32',
        'Reports/local/standalone-start-screen-20261007/inputs-core-assets/root/windows/system32/gdi32.dll')
    add('128-threads', 'test_jit_free_thread_capacity.py', 'result.json', '--thread-limit', '128')
    add('mutex-boundaries', 'test_jit_free_thread_capacity.py', 'result.json', '--mutants')
    add('metal-listeners', 'test_jit_free_thread_capacity.py', 'result.json', '--metal-listeners')
    add('process-memory', 'test_jit_free_thread_capacity.py', 'result.json', '--process-memory')
    add('metal-presentation', 'test_jit_free_metal_surfaces.py', 'result.json', '--presentation')
    add('mutex-original-wine', 'test_jit_free_process_lifecycle.py', 'qualification.json', '--mutants', '--block-dispatch')
    add('native-call-budget', 'test_jit_free_native_call_budget.py')
    add('child-processes', 'test_jit_free_process_lifecycle.py', 'qualification.json',
        '--child-process', '--native-memory', '--winsock', '--crypt32', '--two-roots',
        '--block-dispatch', '--thread-limit', '128', '--slice-instructions', '10000000')
    add('scheduler-fairness', 'test_jit_free_process_lifecycle.py', 'qualification.json',
        '--fair-scheduling', '--block-dispatch', '--thread-limit', '128', '--slice-instructions', '10000000')
    add('exceptions', 'test_jit_free_process_lifecycle.py', 'qualification.json', '--exceptions', '--block-dispatch')
    add('process-snapshots', 'test_jit_free_process_snapshot.py', 'qualification.json')
    for name in ('shader_bridge', 'metal_resources', 'metal_sampler', 'metal_textures', 'metal_render',
                 'metal_blit', 'metal_surfaces'):
        add(name.replace('_', '-'), 'test_jit_free_' + name + '.py')
    add('shader-capacity-8192', 'test_jit_free_shader_bridge.py', 'result.json', '--object-limit', '8192')
    add('shared-memory-tci', 'test_jit_free_shared_memory.py')
    add('shared-memory-blink', 'test_jit_free_shared_memory.py', 'result.json', '--blink')
    return result

def source_hashes():
    extensions = {'.c', '.h', '.inc', '.py', '.swift', '.mm', '.m'}
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for folder in ('RuntimeDeviceProbe', 'Tests', 'Scripts')
            for p in sorted((ROOT / folder).rglob('*')) if p.is_file() and p.suffix in extensions}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--suites', nargs='+', help='Named subset for targeted reruns; the report records all omitted suites.')
    parser.add_argument('--suite-timeout', type=int, default=600)
    args = parser.parse_args()
    all_suites = suites()
    selected = set(args.suites) if args.suites else {x[0] for x in all_suites}
    unknown = selected - {x[0] for x in all_suites}
    if unknown or not 30 <= args.suite_timeout <= 1800:
        parser.error('Unknown suite names or timeout outside 30..1800 seconds: ' + ', '.join(sorted(unknown)))
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    before = source_hashes()
    (out / 'sources.json').write_text(json.dumps(before, indent=2) + '\n')
    summary = dict(scope='Host CPU/Windows/graphics bridge regression matrix; native GPU and GTA startup require device tests',
                   complete=False, passed=False, sourceTreeUnchanged=None, results=[],
                   omittedSuites=[x[0] for x in all_suites if x[0] not in selected],
                   physicalIPhoneTested=False, gtaLoadingFrameVerified=False,
                   disconnectedColdLaunchVerified=False, standaloneGta60SecondsQualified=False)
    def save():
        temporary = out / 'summary.json.tmp'
        temporary.write_text(json.dumps(summary, indent=2) + '\n')
        temporary.replace(out / 'summary.json')
    save()
    for name, arguments, report_name in all_suites:
        if name not in selected:
            continue
        target = out / name
        command = [sys.executable, *arguments, '--output', str(target)]
        start = time.monotonic()
        entry = dict(name=name, command=command, report=str(target / report_name), passed=False)
        print('START ' + name, flush=True)
        with (out / (name + '.log')).open('w') as log:
            process = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                       start_new_session=True)
            try:
                entry['exitCode'] = process.wait(timeout=args.suite_timeout)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                entry['error'] = 'Suite exceeded its bounded deadline'
                entry['exitCode'] = process.returncode
        try:
            report = json.loads((target / report_name).read_text())
            entry['reportPassed'] = report.get('passed') is True
            entry['passed'] = entry['exitCode'] == 0 and entry['reportPassed'] and 'error' not in entry
            entry['checks'] = report.get('checks')
        except (OSError, ValueError, AttributeError) as error:
            entry['error'] = str(error)
        entry['seconds'] = round(time.monotonic() - start, 3)
        summary['results'].append(entry)
        save()
        print(('PASS ' if entry['passed'] else 'FAIL ') + name + ' (' + str(entry['seconds']) + ' s)', flush=True)
    after = source_hashes()
    summary['sourceTreeUnchanged'] = before == after
    summary['changedSources'] = sorted(p for p in before.keys() | after.keys() if before.get(p) != after.get(p))
    summary['complete'] = True
    summary['passed'] = len(summary['results']) == len(selected) and all(x['passed'] for x in summary['results']) and before == after
    save()
    print(json.dumps({k: summary[k] for k in ('complete', 'passed', 'sourceTreeUnchanged', 'changedSources')}), flush=True)
    return 0 if summary['passed'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
