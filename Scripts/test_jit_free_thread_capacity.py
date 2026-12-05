#!/usr/bin/env python3
"""Validate original owned thread creation boundaries and retained exit identities."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--thread-limit', type=int, default=16)
parser.add_argument('--mutants',action='store_true',help='Qualify recursive unnamed mutex ownership, waits, abandonment and API boundaries.')
parser.add_argument('--metal-listeners',action='store_true',help='Qualify cooperative DXMT listeners and native event notification ownership.')
parser.add_argument('--process-memory',action='store_true',help='Qualify owned ProcessVmCounters and reservation/commit accounting.')
parser.add_argument('--native-diagnostics',action='store_true',help='Compile the bounded native failure-recording path too.')
args = parser.parse_args()
if sum([args.mutants,args.metal_listeners,args.process_memory])>1:parser.error('Select one fixture')
if not 16 <= args.thread_limit <= 256:
    raise SystemExit('Bounded thread capacity required')
out = args.output.resolve()
out.mkdir(parents=True, exist_ok=True)
sources = [ROOT/'RuntimeDeviceProbe'/name for name in ('JitFreeMetalBridge.c', 'JitFreeGuestMemory.c',
    'JitFreeProcessEnvironment.c', 'JitFreeFileSystem.c', 'JitFreePEImage.c')]
sources.append(ROOT/'Tests'/('JitFreeProcessMemoryTests.c' if args.process_memory else 'JitFreeMetalListenerTests.c' if args.metal_listeners else 'JitFreeMutantKernelTests.c' if args.mutants else 'JitFreeThreadCapacityTests.c'))
binary = out/'thread-capacity-host'
with (out/'build.log').open('w') as log:
    subprocess.run(['xcrun', 'clang', '-target', 'x86_64-apple-macos14.8', '-std=c11',
        '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-fsanitize=address,undefined',
        '-fno-omit-frame-pointer', '-DPC_JF_THREAD_LIMIT='+str(args.thread_limit),
        *(['-DPC_JSNOW_NATIVE_MAIN=1'] if args.native_diagnostics else []),
        '-I'+str(ROOT/'RuntimeDeviceProbe'),
        '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
        *map(str, sources), str(ROOT/'ThirdParty/build/unicorn-tci-current-mac/libunicorn.a'),
        '-lpthread', '-o', str(binary)], check=True, stdout=log, stderr=subprocess.STDOUT)
result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=60)
(out/'execution.log').write_text(result.stdout+result.stderr)
if result.returncode:
    raise SystemExit(result.stdout+result.stderr)
report = json.loads(result.stdout)
tracked = sources + list((ROOT/'RuntimeDeviceProbe').glob('JitFree*Kernel.inc')) + [
    ROOT/'RuntimeDeviceProbe/JitFreeModuleBridge.c', ROOT/'RuntimeDeviceProbe/JitFreeWineBridge.h', Path(__file__)]
report.update(addressSanitizer=True, undefinedBehaviorSanitizer=True,
    engineLibraryInstrumented=False, physicalIPhoneTested=False,
    scope='Native owned guest threads and retained exit handles; no rendering or GTA startup qualification',
    sourceSHA256={str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in tracked})
if args.mutants:report['scope']='Actual NT unnamed mutex ownership, recursive/wait-all contention, abandonment and checked outputs; not GTA startup'
if args.metal_listeners:report['scope']='Cooperative DXMT listener lifecycle and notification capabilities using a controllable native sink; not physical GPU/GTA proof'
if args.process_memory:report['scope']='Actual owned ProcessVmCounters ABI and reservation/commit/private/shared accounting; not GTA startup'
(out/'result.json').write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps({k: v for k, v in report.items() if k != 'sourceSHA256'}, indent=2))
