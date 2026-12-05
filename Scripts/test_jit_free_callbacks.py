#!/usr/bin/env python3
"""Qualify bounded callbacks using the original pinned AMD64 Wine dispatcher."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, default=ROOT/'Reports/local/wine-callbacks-20261005')
parser.add_argument('--nt-trace',action='store_true',help='Exercise bounded read-only USER error diagnostics too.')
args = parser.parse_args()
out = args.output.resolve()
out.mkdir(parents=True, exist_ok=True)
ntdll = ROOT/'PCGameRuntime/Fixtures/jit-free-wine-process/ntdll.dll'
pin = '2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b'
if hashlib.sha256(ntdll.read_bytes()).hexdigest() != pin:
    raise SystemExit('Review changed original NTDLL before callback qualification')
tools = ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin'
fixture = out/'callbacks.dll'
subprocess.run([str(tools/'x86_64-w64-mingw32-clang'), '-O2', '-nostdlib', '-shared',
    '-I'+str(ROOT/'ThirdParty/build/wine-interpreter-x64-src/include'),
    '-Wl,--entry,CallbackDllMain', '-Wl,--image-base,0x190000000', '-Wl,--no-insert-timestamp',
    str(ROOT/'Tests/Fixtures/JitFreeWineCallbacks.c'), '-o', str(fixture)], check=True)
sources = [ROOT/'RuntimeDeviceProbe'/name for name in ('JitFreeMetalBridge.c', 'JitFreeGuestMemory.c',
    'JitFreeProcessEnvironment.c', 'JitFreeFileSystem.c', 'JitFreePEImage.c')]
sources.append(ROOT/'Tests/JitFreeCallbackKernelTests.c')
binary = out/'callback-host'
with (out/'build.log').open('w') as log:
    subprocess.run(['xcrun', 'clang', '-target', 'x86_64-apple-macos14.8', '-std=c11',
        '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-fsanitize=address,undefined',
        '-fno-omit-frame-pointer', '-I'+str(ROOT/'RuntimeDeviceProbe'),
        *(['-DPC_JF_NT_TRACE=1'] if args.nt_trace else []),
        '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
        *map(str, sources), str(ROOT/'ThirdParty/build/unicorn-tci-current-mac/libunicorn.a'),
        '-lpthread', '-o', str(binary)], check=True, stdout=log, stderr=subprocess.STDOUT)
result = subprocess.run([str(binary), str(ntdll), str(fixture)], capture_output=True, text=True, timeout=30)
(out/'execution.log').write_text(result.stdout+result.stderr)
if result.returncode:
    raise SystemExit(result.stdout+result.stderr)
report = json.loads(result.stdout)
tracked = sources + [ROOT/'RuntimeDeviceProbe/JitFreeModuleBridge.c',
    ROOT/'RuntimeDeviceProbe/JitFreeDirectoryQuery.inc',
    ROOT/'RuntimeDeviceProbe/JitFreeGdiKernel.inc',
    ROOT/'RuntimeDeviceProbe/JitFreeCallbackKernel.inc', ROOT/'RuntimeDeviceProbe/JitFreeWineLoaderKernel.inc',
    ROOT/'RuntimeDeviceProbe/JitFreeExceptionKernel.inc',
    ROOT/'RuntimeDeviceProbe/JitFreeThreadKernel.inc', ROOT/'Tests/Fixtures/JitFreeWineCallbacks.c',
    ROOT/'RuntimeDeviceProbe/JitFreeWineBridge.h',ROOT/'RuntimeDeviceProbe/JitFreeWin32Kernel.inc',
    ROOT/'RuntimeDeviceProbe/JitFreeWin32KernelTypes.h',ROOT/'RuntimeDeviceProbe/JitFreeWin32Syscalls.h',
    ROOT/'RuntimeDeviceProbe/JitFreeFileSystem.h',ROOT/'RuntimeDeviceProbe/JitFreeGuestMemory.h',
    ROOT/'RuntimeDeviceProbe/JitFreeProcessEnvironment.h',ROOT/'RuntimeDeviceProbe/JitFreeMetalBridge.h',
    ROOT/'RuntimeDeviceProbe/JitFreePEImage.h',Path(__file__)]
report.update(ntdllSHA256=pin, fixtureSHA256=hashlib.sha256(fixture.read_bytes()).hexdigest(),
    addressSanitizer=True, undefinedBehaviorSanitizer=True, physicalIPhoneTested=False,
    hostExecutableAllocationRequested=False, engineLibraryInstrumented=False,
    scope='Bounded original Wine callback dispatcher; not a Windows GUI or GTA startup',
    sourceSHA256={str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in tracked})
(out/'result.json').write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps(report, indent=2))
