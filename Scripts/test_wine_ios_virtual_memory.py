#!/usr/bin/env python3
"""Host sanitizer test and strict iOS cross-compile; no device execution."""
from pathlib import Path
import hashlib
import json
import subprocess
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'Reports/local'
OUT.mkdir(parents=True, exist_ok=True)
SOURCE = ROOT / 'Scripts/test_wine_ios_virtual_memory.c'
HOST = OUT / 'wine-virtual-memory-test'
IOS = OUT / 'wine-virtual-memory-ios.o'
REPORT = ROOT / 'Reports/wine-ios-virtual-memory-test.json'
report = dict(checkedAtUTC=datetime.now(timezone.utc).isoformat(), status='RUNNING',
              scope='Host public-VM semantics and iOS compile only', phoneExecuted=False,
              usesExecutableMappings=False, sanitizers=['address', 'undefined'])

def save():
    REPORT.write_text(json.dumps(report, indent=2) + '\n')

def run(command):
    result = subprocess.run(command, capture_output=True, text=True, timeout=90)
    if result.returncode:
        raise RuntimeError(result.stderr[-4000:] or result.stdout[-4000:])
    return result.stdout

save()
try:
    flags = ['-Wall', '-Wextra', '-Werror']
    run(['clang', *flags, '-fsanitize=address,undefined', str(SOURCE), '-o', str(HOST)])
    host = json.loads(run([str(HOST)]))
    if host['result'] != 'PASS':
        raise RuntimeError('Host test did not pass.')
    sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path']).strip()
    run(['xcrun', '--sdk', 'iphoneos', 'clang', '-target', 'arm64-apple-ios17.0',
         '-isysroot', sdk, *flags, '-c', str(SOURCE), '-o', str(IOS)])
    symbols = run(['xcrun', 'nm', '-u', str(IOS)])
    if '_mach_vm_' in symbols:
        raise RuntimeError('Unsupported memory symbol remains in the iOS object.')
    report.update(status='PASS', hostResult=host, iosARM64Compiled=True,
                  unsupportedMachVMImports=False,
                  publicVMImports=[s.strip() for s in symbols.splitlines() if s.strip().startswith('_vm_')],
                  files=[])
    for path in [SOURCE, ROOT / 'ThirdParty/Compat/WineIOSVirtualMemory.h',
                 ROOT / 'ThirdParty/Compat/WineIOSMemoryRead.h', IOS]:
        report['files'].append(dict(path=str(path.relative_to(ROOT)),
                                   sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    save()
    print('PASS: %s host checks with ASan/UBSan; strict iOS ARM64 object compiled.' % host['checks'])
except Exception as exc:
    report.update(status='FAILED', error=str(exc))
    save()
    raise
