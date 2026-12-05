#!/usr/bin/env python3
"""Run actual TCI call-gate/error/budget tests under host ASan and UBSan."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--output', type=Path, default=ROOT/'Reports/local/jit-free-wine-20261003')
parser.add_argument('--tls', action='store_true', help='Execute original static TLS/callback fixture instead of the clock-only regression suite.')
parser.add_argument('--modules', action='store_true', help='Execute original multi-module/DLL initialization regression suite.')
parser.add_argument('--memory', action='store_true', help='Execute guest PRIVATE memory and original runtime-code workload.')
parser.add_argument('--environment', action='store_true', help='Check guest process metadata and NLS syscall boundaries.')
parser.add_argument('--cpu-topology-host', action='store_true', help='Compile with PC_JF_CPU_TOPOLOGY_HOST so processor answers describe this host.')
parser.add_argument('--files', action='store_true', help='Check NT file access, path confinement, handles and large offsets.')
args = parser.parse_args()
if sum([args.tls,args.modules,args.memory,args.environment,args.files])>1: parser.error('Select only one regression suite')
args.output.mkdir(parents=True, exist_ok=True)
engine = ROOT/'ThirdParty/build/unicorn-tci-current-mac'
assert '#define CONFIG_TCG_INTERPRETER 1' in (engine/'config-host.h').read_text()
label = 'files-host-tests' if args.files else 'environment-host-tests' if args.environment else 'memory-host-tests' if args.memory else 'modules-host-tests' if args.modules else 'tls-host-tests' if args.tls else 'host-tests'
binary = args.output/label
command = ['xcrun', 'clang', '-target', 'x86_64-apple-macos14.8', '-std=c11', '-Wall', '-Wextra', '-Werror', '-g', '-O1',
           '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
           '-I'+str(ROOT/'RuntimeDeviceProbe'),
           '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
           str(ROOT/'RuntimeDeviceProbe/JitFreeWineBridge.c'),
           str(ROOT/'RuntimeDeviceProbe/JitFreeModuleBridge.c'),
           str(ROOT/'RuntimeDeviceProbe/JitFreeMetalBridge.c'),
           str(ROOT/'RuntimeDeviceProbe/JitFreeGuestMemory.c'),
           str(ROOT/'RuntimeDeviceProbe/JitFreeProcessEnvironment.c'),
           str(ROOT/'RuntimeDeviceProbe/JitFreeFileSystem.c'),
           str(ROOT/'RuntimeDeviceProbe/JitFreePEImage.c'),
           str(ROOT/'RuntimeDeviceProbe/JitFreeWineClockProvider.c'),
           str(ROOT/('Tests/JitFreeFileSystemTests.c' if args.files else 'Tests/JitFreeProcessEnvironmentTests.c' if args.environment else 'Tests/JitFreeGuestMemoryTests.c' if args.memory else 'Tests/JitFreeModuleTests.c' if args.modules else 'Tests/JitFreeWineTLSTests.c' if args.tls else 'Tests/JitFreeWineBridgeTests.c')),
           str(engine/'libunicorn.a'), '-lpthread', '-o', str(binary)]
if args.cpu_topology_host: command.insert(2, '-DPC_JF_CPU_TOPOLOGY_HOST=1')
subprocess.run(command, check=True)
fixture = 'jit-free-tls-x64.exe' if args.tls else 'jit-free-clocks-x64.exe'
fixtures = ['jit-free-wine-files/assets/image.dll','jit-free-wine-process/ntdll.dll',
            'jit-free-wine-process/kernelbase.dll','jit-free-wine-process/kernel32.dll'] if args.files else [] if args.environment else ['jit-free-memory/memory-main.exe'] if args.memory else ['jit-free-modules/math.dll','jit-free-modules/forward.dll','jit-free-modules/module-main.exe','jit-free-tls-x64.exe'] if args.modules else [fixture]
result = subprocess.run([str(binary)]+[str(ROOT/'PCGameRuntime/Fixtures'/item) for item in fixtures],
                        capture_output=True, text=True)
if result.returncode:
    raise SystemExit(result.stdout+result.stderr)
report = json.loads(result.stdout)
report.update(scope='Mac x64 TCI and production call-gate tests; native clock provider is deterministic',
              bridgeSHA256=hashlib.sha256((ROOT/'RuntimeDeviceProbe/JitFreeWineBridge.c').read_bytes()).hexdigest(),
              addressSanitizer=True, undefinedBehaviorSanitizer=True,
              engineLibraryInstrumented=False)
report['moduleBridgeSHA256'] = hashlib.sha256((ROOT/'RuntimeDeviceProbe/JitFreeModuleBridge.c').read_bytes()).hexdigest()
report['guestMemorySHA256'] = hashlib.sha256((ROOT/'RuntimeDeviceProbe/JitFreeGuestMemory.c').read_bytes()).hexdigest()
report['processEnvironmentSHA256'] = hashlib.sha256((ROOT/'RuntimeDeviceProbe/JitFreeProcessEnvironment.c').read_bytes()).hexdigest()
report['fileSystemSHA256'] = hashlib.sha256((ROOT/'RuntimeDeviceProbe/JitFreeFileSystem.c').read_bytes()).hexdigest()
report['directoryQuerySHA256'] = hashlib.sha256((ROOT/'RuntimeDeviceProbe/JitFreeDirectoryQuery.inc').read_bytes()).hexdigest()
report['gdiKernelSHA256'] = hashlib.sha256((ROOT/'RuntimeDeviceProbe/JitFreeGdiKernel.inc').read_bytes()).hexdigest()
report['peImageSHA256'] = hashlib.sha256((ROOT/'RuntimeDeviceProbe/JitFreePEImage.c').read_bytes()).hexdigest()
(args.output/(label+'.json')).write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps(report, indent=2))
