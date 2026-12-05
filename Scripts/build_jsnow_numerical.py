#!/usr/bin/env python3
"""Build/check the owned native numerical scene; no phone/account/game access."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CORE = [ROOT/'jsnow/Numerical'/f'{n}.swift' for n in
        ['SnowMath', 'SnowWorld', 'SnowRenderer', 'SnowScene', 'SnowIngestion']]
IMAGES = ROOT/'jsnow/Numerical/SnowImages.swift'
CLI = [ROOT/'jsnow/Numerical'/f'{n}.swift' for n in ['SnowChecks', 'SnowBench', 'SnowCommand']]
INTERACTIVE = ROOT/'jsnow/Numerical/SnowInteractive.swift'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--benchmark', action='store_true')
    parser.add_argument('--interactive-self-test', action='store_true')
    parser.add_argument('--compare-direct-shading', action='store_true')
    args = parser.parse_args()
    if args.compare_direct_shading and not args.benchmark:
        parser.error('--compare-direct-shading requires --benchmark')
    commands = subprocess.check_output(['ps', '-Ao', 'comm'], text=True)
    busy = {'xcodebuild', 'swiftc', 'swift-frontend', 'clang', 'clang++', 'make', 'cmake', 'ld'}
    if any(Path(p.strip()).name in busy for p in commands.splitlines()):
        raise SystemExit('Build lane occupied')
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=False)
    sources = CORE + [IMAGES] + CLI + [INTERACTIVE, Path(__file__).resolve()]
    report = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
              'sources': {}, 'commands': [], 'phoneUsed': False, 'telegramUsed': False,
              'renderer': 'CPU software, native Swift', 'remoteCompute': False,
              'AAAQualified': False, 'fps120Qualified': False, 'phone10PercentQualified': False,
              'fiveHourThermalQualified': False, 'compilerJobs': 1}
    lane = ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f: f.write(f'JSNOW NUMERICAL sole sequential lane {out.name}\n')

    def run(label, command, timeout=120, env=None):
        command = list(map(str, command))
        stage = {'label': label, 'command': command}
        report['commands'].append(stage)
        with (out/(label+'.stdout')).open('w') as stdout, (out/(label+'.stderr')).open('w') as stderr:
            result = subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=timeout, env=env)
        stage['exit'] = result.returncode
        (out/'receipt.json').write_text(json.dumps(report, indent=2)+'\n')
        print(json.dumps({'stage': label, 'exit': result.returncode}), flush=True)
        if result.returncode:
            raise RuntimeError(f'{label} failed; read its retained stdout/stderr')

    try:
        for i, p in enumerate(sources):
            snap = f'source-{i}-{p.name}'; (out/snap).write_bytes(p.read_bytes())
            report['sources'][str(p.relative_to(ROOT))] = {'sha256': sha(p), 'snapshot': snap}
        base = ['xcrun', 'swiftc', '-swift-version', '5', '-warnings-as-errors', '-j', '1', '-num-threads', '1']
        run('checks-build', base+['-Onone', '-g', '-sanitize=address']+CORE+[IMAGES]+CLI+['-o', out/'snow-checks'])
        run('checks-run', [out/'snow-checks', '--checks', out/'checks'],
            env={**os.environ, 'ASAN_OPTIONS': 'halt_on_error=1'})
        report['checks'] = json.loads((out/'checks/receipt.json').read_text())
        run('release-build', base+['-O', '-whole-module-optimization']+CORE+[IMAGES]+CLI+['-o', out/'snow-command'])
        app = out/'JSNOW Numerical Scene.app'; macos = app/'Contents/MacOS'; macos.mkdir(parents=True)
        (app/'Contents/Info.plist').write_bytes(plistlib.dumps({'CFBundleExecutable': 'SnowScene',
            'CFBundleIdentifier': 'local.JSnowNumericalSceneDevelopment', 'CFBundleName': 'JSNOW Numerical Scene',
            'CFBundlePackageType': 'APPL', 'NSHighResolutionCapable': True, 'CFBundleVersion': '1'}))
        run('interactive-build', base+['-O', '-whole-module-optimization']+CORE+[IMAGES, INTERACTIVE, '-o', macos/'SnowScene'])
        sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
        # An object WMO build needs one backend output. A positive -num-threads
        # requests partitioned object outputs; omit that pair for this lane.
        run('ios-core-build', base[:-2]+['-O', '-whole-module-optimization', '-parse-as-library', '-target', 'arm64-apple-ios17.0',
            '-sdk', sdk, '-module-name', 'JSnowNumerical', '-emit-module', '-emit-module-path', out/'JSnowNumerical.swiftmodule',
            '-emit-object']+CORE+[IMAGES, '-o', out/'numerical-arm64.o'])
        report['iosObject'] = subprocess.check_output(['file', str(out/'numerical-arm64.o')], text=True).strip()
        if 'Mach-O 64-bit object arm64' not in report['iosObject']: raise RuntimeError('wrong object architecture')
        if args.benchmark:
            run('benchmark', [out/'snow-command', '--bench', out/'benchmark'], timeout=300)
            report['benchmarkReceipt'] = 'benchmark/receipt.json'
            if args.compare_direct_shading:
                run('benchmark-direct', [out/'snow-command', '--bench-direct', out/'benchmark-direct'], timeout=300)
                report['directShadingBenchmarkReceipt'] = 'benchmark-direct/receipt.json'
        if args.interactive_self_test:
            run('interactive-self-test', [macos/'SnowScene', out/'interactive', '--self-test'], timeout=30)
            report['interactive'] = json.loads((out/'interactive/interactive-receipt.json').read_text())
        report['sourcesUnchanged'] = all(sha(ROOT/p) == d['sha256'] for p,d in report['sources'].items())
        if not report['sourcesUnchanged']: raise RuntimeError('sources changed during verification')
        report['status'] = 'OWNED_NUMERICAL_SCENE_MAC_VERIFIED_AND_IOS_CORE_COMPILED_NOT_AAA_OR_PHONE_QUALIFICATION'
    except BaseException as error:
        report['status'] = 'FAILED_OR_INCOMPLETE'; report['error'] = str(error)
        raise
    finally:
        report['completedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactsSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*')
                                    if p.is_file() and p != out/'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report, indent=2)+'\n')
        with lane.open('a') as f: f.write('JSNOW NUMERICAL DONE '+report['status']+' '+out.name+' lane released\n')
    print(json.dumps({'status': report['status'], 'receipt': str(out/'receipt.json')}))


if __name__ == '__main__':
    main()
