#!/usr/bin/env python3
"""Validate native gate admission, immutable exhaustion and bounded configuration."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
out = args.output.resolve()
out.mkdir(parents=True, exist_ok=True)
sources = [ROOT/'RuntimeDeviceProbe'/name for name in ('JitFreeMetalBridge.c', 'JitFreeGuestMemory.c',
    'JitFreeProcessEnvironment.c', 'JitFreeFileSystem.c', 'JitFreePEImage.c')]
sources.append(ROOT/'Tests/JitFreeNativeCallBudgetTests.c')
binary = out/'native-call-budget-host'
with (out/'build.log').open('w') as log:
    subprocess.run(['xcrun', 'clang', '-target', 'x86_64-apple-macos14.8', '-std=c11',
        '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-fsanitize=address,undefined',
        '-fno-omit-frame-pointer', '-I'+str(ROOT/'RuntimeDeviceProbe'),
        '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
        *map(str, sources), str(ROOT/'ThirdParty/build/unicorn-tci-current-mac/libunicorn.a'),
        '-lpthread', '-o', str(binary)], check=True, stdout=log, stderr=subprocess.STDOUT)
result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=30)
(out/'execution.log').write_text(result.stdout+result.stderr)
if result.returncode:
    raise SystemExit(result.stdout+result.stderr)
report = json.loads(result.stdout)
tracked = sources + list((ROOT/'RuntimeDeviceProbe').glob('JitFree*Kernel.inc')) + [
    ROOT/'RuntimeDeviceProbe/JitFreeModuleBridge.c', ROOT/'RuntimeDeviceProbe/JitFreeWineBridge.h', Path(__file__)]
report.update(addressSanitizer=True, undefinedBehaviorSanitizer=True,
    engineLibraryInstrumented=False, physicalIPhoneTested=False,
    scope='Production native-call budgets; no rendering or GTA startup qualification',
    sourceSHA256={str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in tracked})
(out/'result.json').write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps({k: v for k, v in report.items() if k != 'sourceSHA256'}, indent=2))
