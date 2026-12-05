#!/usr/bin/env python3
"""Qualify unchanged Winlator Box64 on the experimental no-native-JIT ABI.

This runs authored x86 Linux programs, not Android, Wine, or a game.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess

from probe_android_arm64 import text_section

ROOT = Path(__file__).resolve().parents[1]
CORE_SOURCE = ROOT / 'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci'
CASES = [('hello', 1), ('loop-simd', 2), ('code-rewrite', 3),
         ('file-read', 4), ('error-propagation', 5)]
MESSAGE = 'HALLOW x86 guest through Box64\n'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources():
    return [ROOT / n for n in ['RuntimeDeviceProbe/AndroidLinuxProcess.c',
            'RuntimeDeviceProbe/AndroidLinuxProcess.h',
            'Tests/Fixtures/AndroidBox64Guest.S',
            'Tests/Fixtures/AndroidLinuxThreads.S',
            'Tests/AndroidLinuxProcessTests.c',
            'Scripts/probe_winlator_userland.py', 'Scripts/probe_android_arm64.py',
            'Scripts/prepare_winlator_userland.py']]


def elf_image(code, machine=62):
    ident = b'\x7fELF\x02\x01\x01' + bytes(9)
    size = 4096 + len(code)
    header = ident + struct.pack('<HHIQQQIHHHHHH', 2, machine, 1, 0x401000,
                                64, 0, 0, 64, 56, 1, 0, 0, 0)
    segment = struct.pack('<IIQQQQQQ', 1, 5, 0, 0x400000, 0x400000,
                          size, size, 4096)
    return (header + segment).ljust(4096, b'\0') + code


def prepare_fixtures(root, output):
    for name, case in CASES:
        obj = output / (name + '.o')
        subprocess.run(['xcrun', 'clang', '-target', 'x86_64-linux-gnu',
                        '-DCASE=' + str(case), '-c',
                        str(ROOT / 'Tests/Fixtures/AndroidBox64Guest.S'),
                        '-o', str(obj)], check=True, capture_output=True)
        path = root / 'usr/local/bin' / ('hallow-x86-' + name)
        path.write_bytes(elf_image(text_section(obj)))
        path.chmod(0o755)
    share = root / 'usr/local/share'
    share.mkdir(parents=True, exist_ok=True)
    (share / 'hallow-test.txt').write_bytes(b'HALLOW-test-data\n')
    for case in range(1, 5):
        obj = output / ('linux-' + str(case) + '.o')
        subprocess.run(['xcrun', 'clang', '-target', 'aarch64-linux-gnu',
                        '-DCASE=' + str(case), '-c',
                        str(ROOT / 'Tests/Fixtures/AndroidLinuxThreads.S'),
                        '-o', str(obj)], check=True, capture_output=True)
        path = root / 'usr/local/bin' / ('hallow-linux-' + str(case))
        path.write_bytes(elf_image(text_section(obj), 183)); path.chmod(0o755)


def process_cases(root):
    result = [{'name': 'version', 'program': '/usr/local/bin/box64', 'arguments': ['-v'],
               'expectedCompleted': True, 'outputContains': 'Box64 arm64 v0.4.4 '}]
    for name, _ in CASES:
        case = {'name': name, 'program': '/usr/local/bin/box64',
                'arguments': ['/usr/local/bin/hallow-x86-' + name],
                'expectedCompleted': True, 'outputSuffix': MESSAGE}
        if name == 'code-rewrite': case['requiresMemorySignal'] = True
        result.append(case)
    for number, name in enumerate(['linux-threads', 'linux-timeout', 'linux-deadlock', 'linux-null-fault'], 1):
        case = {'name': name, 'program': '/usr/local/bin/hallow-linux-' + str(number),
                'arguments': [], 'expectedCompleted': number < 3}
        if number < 3: case['outputSuffix'] = 'HALLOW Linux thread lifecycle\n'
        if number == 1: case['minimumThreads'] = 2
        if number == 3: case['errorContains'] = 'All guest threads are waiting without a supported wake source'
        if number == 4: case['expectedCPUError'] = 7 # UC_ERR_WRITE_UNMAPPED
        result.append(case)
    if (root / 'opt/wine/bin/wine').exists():
        result.append({'name': 'wine-version', 'program': '/usr/local/bin/box64',
                       'arguments': ['/opt/wine/bin/wine', '--version'],
                       'expectedCompleted': True, 'outputSuffix': 'wine-10.10\n', 'minimumThreads': 2})
    return result


def case_passed(case, report, returncode):
    completed = case['expectedCompleted']
    if returncode != (0 if completed else 1) or report['completed'] != completed: return False
    if 'outputSuffix' in case and not report['output'].endswith(case['outputSuffix']): return False
    if 'outputContains' in case and case['outputContains'] not in report['output']: return False
    if 'errorContains' in case and case['errorContains'] not in report['error']: return False
    if 'expectedCPUError' in case and report['cpuError'] != case['expectedCPUError']: return False
    if report['threadsCreated'] < case.get('minimumThreads', 1): return False
    if case.get('requiresMemorySignal') and not (report['memorySignalsDelivered'] and report['signalReturns']): return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core', type=Path, required=True)
    parser.add_argument('--dependencies', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out, core, dependencies = [p.resolve() for p in
                               (args.output, args.core, args.dependencies)]
    if '#define CONFIG_TCG_INTERPRETER 1' not in (core / 'config-host.h').read_text():
        raise RuntimeError('TCI interpreter core required')
    manifest = json.loads((dependencies / 'manifest.json').read_text())
    for name, expected in manifest['files'].items():
        if sha(dependencies / 'root' / name) != expected:
            raise RuntimeError('Winlator dependency hash mismatch: ' + name)
    out.mkdir(parents=True, exist_ok=False)
    root = out / 'root'
    shutil.copytree(dependencies / 'root', root, symlinks=True)
    hashes = {str(p.relative_to(ROOT)): sha(p) for p in sources()}
    for name in hashes:
        destination = out / 'source-snapshot' / name
        destination.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT / name, destination)
    prepare_fixtures(root, out)
    # The ABI must reject a real symlink leading outside the owned root.
    (root / 'usr/local/share/escape').symlink_to('/etc/hosts')
    binary = out / 'linux-process'
    compile_command = ['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra',
                       '-Werror', '-mmacosx-version-min=14.8',
                       '-DPC_ANDROID_LINUX_CLI', '-I' + str(ROOT / 'RuntimeDeviceProbe'),
                       '-I' + str(CORE_SOURCE / 'include'),
                       str(ROOT / 'RuntimeDeviceProbe/AndroidLinuxProcess.c'),
                       str(core / 'libunicorn.a'), '-pthread', '-lm', '-o', str(binary)]
    subprocess.run(compile_command, check=True, capture_output=True)
    abi_binary = out / 'linux-abi-tests'
    abi_command = ['xcrun', 'clang', '-std=c11', '-O1', '-g', '-Wall', '-Wextra',
                   '-Werror', '-fsanitize=address,undefined',
                   '-fno-omit-frame-pointer', '-mmacosx-version-min=14.8',
                   '-I' + str(CORE_SOURCE / 'include'),
                   str(ROOT / 'Tests/AndroidLinuxProcessTests.c'),
                   str(core / 'libunicorn.a'), '-pthread', '-lm', '-o', str(abi_binary)]
    subprocess.run(abi_command, check=True, capture_output=True)
    abi = subprocess.run([str(abi_binary), str(root)], capture_output=True,
                         timeout=25, check=True)
    (out / 'abi.json').write_bytes(abi.stdout)
    (out / 'abi.stderr').write_bytes(abi.stderr)
    abi_result = json.loads(abi.stdout)
    (root / 'usr/local/share/escape').unlink()
    results = []
    cases = process_cases(root)
    for case in cases:
        name = case['name']
        path = out / (name + '.json')
        run = subprocess.run([str(binary), str(root), case['program'],
                              *case['arguments'], str(path)], capture_output=True, timeout=25)
        report = json.loads(path.read_text())
        passed = case_passed(case, report, run.returncode)
        results.append({'name': name, 'passed': bool(passed),
                        'elapsedMs': report['elapsedMs'], 'reportSHA256': sha(path),
                        'reportFile': path.name})
        print(json.dumps(results[-1]), flush=True)
    stable = all(sha(ROOT / n) == h for n, h in hashes.items())
    report = {'scope': 'Unchanged Winlator CPU component plus authored x86 programs',
              'passed': stable and abi_result['passed'] and all(r['passed'] for r in results),
              'abi': abi_result, 'abiResultSHA256': sha(out / 'abi.json'),
              'sourceSHA256': hashes, 'sourcesStable': stable, 'cases': results, 'processCases': cases,
              'rootFiles': {str(p.relative_to(root)): sha(p)
                            for p in root.rglob('*') if p.is_file()},
              'coreSHA256': sha(core / 'libunicorn.a'),
              'coreConfigSHA256': sha(core / 'config-host.h'),
              'dependenciesManifestSHA256': sha(dependencies / 'manifest.json'),
              'compileCommand': compile_command, 'abiCompileCommand': abi_command,
              'physicalIPhoneTested': False,
              'nativeJITSetupRequested': False, 'androidBooted': False,
              'wineExecuted': any(r['name'] == 'wine-version' and r['passed'] for r in results),
              'wineVersionQueryOnly': True, 'windowsProgramExecuted': False,
              'guestGPUAccelerationTested': False,
              'gameplayQualified': False, 'fpsQualified': False}
    (out / 'result.json').write_text(json.dumps(report, indent=2) + '\n')
    if not report['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
