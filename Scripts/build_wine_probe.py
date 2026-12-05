#!/usr/bin/env python3
"""Compile the optional iPhone Wine probe host; never installs or runs it.

The generated Xcode target compiles these same sources directly. This smaller
audit catches host errors while the native runtime or graphics build proceeds.
It cannot establish that Wine links, starts, or executes a Windows program.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / 'ThirdParty/downloads/madeira'
OUT = ROOT / 'ThirdParty/build/wine-probe-host'
REPORT = ROOT / 'Reports/wine-probe-host-build.json'
PIN = '8c050d03f4d89096e1e2e2c8bb44479fffd86619'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def capture(*args, cwd=ROOT):
    return subprocess.check_output(args, cwd=cwd, text=True).strip()


if capture('git', 'rev-parse', 'HEAD', cwd=CANDIDATE) != PIN:
    raise SystemExit('Unexpected Madeira pin.')
extractor = CANDIDATE / 'app/Madeira/PrefixExtractor.c'
extractor_header = extractor.with_suffix('.h')
for source in [extractor, extractor_header]:
    relative = source.relative_to(CANDIDATE)
    expected = subprocess.check_output(['git', 'show', f'HEAD:{relative}'], cwd=CANDIDATE)
    if source.read_bytes() != expected:
        raise SystemExit(f'Prefix extractor differs from pinned source: {relative}')

OUT.mkdir(parents=True, exist_ok=True)
(ROOT / 'Reports/local').mkdir(parents=True, exist_ok=True)
sdk = capture('xcrun', '--sdk', 'iphoneos', '--show-sdk-path')
compiler = capture('xcrun', '--sdk', 'iphoneos', '--find', 'clang')
flags = ['-target', 'arm64-apple-ios18.0', '-isysroot', sdk, '-std=gnu11',
         '-O1', '-g', '-Wall', '-Wextra', '-Werror', '-fblocks',
         '-I' + str(ROOT / 'ThirdParty/Compat'), '-I' + str(extractor.parent)]
record = {
    'checkedAtUTC': datetime.now(timezone.utc).isoformat(),
    'status': 'COMPILING',
    'scope': 'Optional Wine probe host compilation for physical iPhone ARM64',
    'candidateCommit': PIN,
    'sdkVersion': capture('xcrun', '--sdk', 'iphoneos', '--show-sdk-version'),
    'target': 'arm64-apple-ios18.0',
    'compilerVersion': capture(compiler, '--version').splitlines()[0],
    'warningsAreErrors': True,
    'linked': False, 'installed': False, 'executed': False,
    'requiredRuntimeReport': 'Reports/wine-ios-native-link.json',
    'requiredBundleReport': 'Reports/wine-probe-bundle.json',
    'headers': [{'path': str(path.relative_to(ROOT)), 'sha256': sha(path)} for path in [
        ROOT / 'RuntimeDeviceProbe/WineProbe.h',
        ROOT / 'RuntimeDeviceProbe/ExecutionProbe.h',
        ROOT / 'ThirdParty/Compat/WineIOSLifecycle.h', extractor_header]],
    'objects': [],
}
for source in [ROOT / 'RuntimeDeviceProbe/WineProbe.m', extractor]:
    obj = OUT / (source.stem + '.o')
    obj.unlink(missing_ok=True)
    log = ROOT / 'Reports/local' / (source.stem + '-iphone-compile.log')
    command = [compiler, *flags]
    if source.suffix == '.m':
        command.append('-fobjc-arc')
    command += ['-c', str(source), '-o', str(obj)]
    result = subprocess.run(command, capture_output=True, text=True)
    log.write_text(result.stdout + result.stderr)
    entry = dict(source=str(source.relative_to(ROOT)), sourceSHA256=sha(source),
                 object=str(obj.relative_to(ROOT)), exitCode=result.returncode,
                 log=str(log.relative_to(ROOT)))
    if result.returncode == 0:
        entry['objectSHA256'] = sha(obj)
    record['objects'].append(entry)
    if result.returncode:
        record['status'] = 'COMPILE_BLOCKED'
        REPORT.write_text(json.dumps(record, indent=2) + '\n')
        raise SystemExit(f'Compilation failed; inspect {log.relative_to(ROOT)}')
record['status'] = 'COMPILED_NOT_LINKED_OR_EXECUTED'
record['runtimeEntry'] = '__wine_main'
record['fixture'] = 'PCGameRuntime/Fixtures/hello-x64.exe'
record['fixtureSHA256'] = sha(ROOT / record['fixture'])
record['launchArguments'] = ['--run-wine-probe', '--wine-fixture=console']
record['debuggerPreparationBytes'] = 128 * 1024 * 1024
record['debuggerMustDetachBeforeStart'] = True
REPORT.write_text(json.dumps(record, indent=2) + '\n')
print('Compiled Wine probe host and pinned prefix extractor for iPhone; execution not implied.')
