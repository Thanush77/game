#!/usr/bin/env python3
"""Check genuine Wine GDI shared-table interoperability and owned object lifetimes."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--gdi32', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
pin = '26ff29c6ed3481edf6d1ec4b9ed00366926dc0d716c0b262a5691607179fa26c'
if hashlib.sha256(args.gdi32.read_bytes()).hexdigest() != pin:
    raise SystemExit('Review changed original GDI before qualification')
out = args.output.resolve()
out.mkdir(parents=True, exist_ok=True)
sources = [ROOT/'RuntimeDeviceProbe'/name for name in ('JitFreeMetalBridge.c', 'JitFreeGuestMemory.c',
    'JitFreeProcessEnvironment.c', 'JitFreeFileSystem.c', 'JitFreePEImage.c')]
sources.append(ROOT/'Tests/JitFreeGdiKernelTests.c')
binary = out/'gdi-host'
with (out/'build.log').open('w') as log:
    subprocess.run(['xcrun', 'clang', '-target', 'x86_64-apple-macos14.8', '-std=c11',
        '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-fsanitize=address,undefined',
        '-fno-omit-frame-pointer', '-I'+str(ROOT/'RuntimeDeviceProbe'),
        '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
        *map(str, sources), str(ROOT/'ThirdParty/build/unicorn-tci-current-mac/libunicorn.a'),
        '-lpthread', '-o', str(binary)], check=True, stdout=log, stderr=subprocess.STDOUT)
result = subprocess.run([str(binary), str(args.gdi32.resolve())], capture_output=True, text=True, timeout=30)
(out/'execution.log').write_text(result.stdout+result.stderr)
if result.returncode:
    raise SystemExit(result.stdout+result.stderr)
report = json.loads(result.stdout)
tracked = sources + list((ROOT/'RuntimeDeviceProbe').glob('JitFree*Kernel.inc')) + [
    ROOT/'RuntimeDeviceProbe/JitFreeModuleBridge.c', ROOT/'RuntimeDeviceProbe/JitFreeProcessEnvironment.h',
    ROOT/'RuntimeDeviceProbe/JitFreeWin32KernelTypes.h', Path(__file__)]
report.update(gdi32SHA256=pin, addressSanitizer=True, undefinedBehaviorSanitizer=True,
    engineLibraryInstrumented=False, physicalIPhoneTested=False, hostExecutableAllocationRequested=False,
    scope='Original Wine logical-object APIs and shared table; not DC rasterization, presentation or GTA startup',
    sourceSHA256={str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in tracked})
(out/'result.json').write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps({k: v for k, v in report.items() if k != 'sourceSHA256'}, indent=2))
