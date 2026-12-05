#!/usr/bin/env python3
"""Test and compile the original lifecycle bridge; no Windows execution."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'ThirdParty/Compat/WineIOSLifecycle.c'
HEADER = SOURCE.with_suffix('.h')
TEST = ROOT / 'Scripts/test_wine_ios_lifecycle.c'
SHIM = ROOT / 'ThirdParty/downloads/madeira/build/ntdll-unix/shims/wine_ios_exit.h'
OBJ = ROOT / 'ThirdParty/build/wine-ios-support/lifecycle.o'
HOST = ROOT / 'Reports/local/wine-lifecycle-test'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

commands = [
    ['xcrun', 'clang', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
     '-g', str(SOURCE), str(TEST), '-o', str(HOST)],
    [str(HOST)],
]
sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
commands.append(['xcrun', '--sdk', 'iphoneos', 'clang', '-target', 'arm64-apple-ios17.0',
                 '-isysroot', sdk, '-O2', '-Wall', '-Wextra', '-Werror', '-fPIC',
                 '-DPCG_WINE_UIKIT_PHASE_LOGGER=1',
                 '-c', str(SOURCE), '-o', str(OBJ)])
for command, name in zip(commands, ['wine-lifecycle-host-compile.log', 'wine-lifecycle-test.log',
                                    'wine-lifecycle-compile.log']):
    with (ROOT / 'Reports/local' / name).open('w') as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
record = dict(status='HOST_TESTS_AND_IOS_COMPILE_PASSED', checkedAtUTC=datetime.now(timezone.utc).isoformat(),
              scope='Actual pinned Wine exit shim and lifecycle storage; no Windows/guest execution',
              hostSanitizers=['address', 'undefined'], concurrentThreads=8, trappedExits=80,
              normalReturns=80, nestedInvocationRejected=True, fatalErrorPropagated=True,
              source=str(SOURCE.relative_to(ROOT)), sourceSHA256=digest(SOURCE),
              object=str(OBJ.relative_to(ROOT)), objectSHA256=digest(OBJ),
              dependencies={str(p.relative_to(ROOT)): digest(p) for p in [SOURCE, HEADER, SHIM, TEST]},
              deployed=False, windowsExecuted=False)
(ROOT / 'Reports/wine-ios-lifecycle-build.json').write_text(json.dumps(record, indent=2) + '\n')
print('Lifecycle sanitizer tests and strict iOS compilation passed.')
