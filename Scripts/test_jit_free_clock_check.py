#!/usr/bin/env python3
"""Exercise the production Swift fixture/PE/report path on the Mac.

The real Wine clock function bodies are compiled unchanged from the pinned
source for the host. This is not a full Wine process or physical iPhone test.
"""
import hashlib
import argparse
import json
import plistlib
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--output', type=Path, default=ROOT/'Reports/local/jit-free-wine-20261003')
args = parser.parse_args()
OUT = args.output.resolve()
OUT.mkdir(parents=True, exist_ok=True)


def function(source, name):
    match = re.search(r'^(?:static inline ULONGLONG|NTSTATUS WINAPI) '+name+r'\s*\(', source, re.M)
    if not match:
        raise RuntimeError('Wine source function missing: '+name)
    start = source.index('{', match.start())
    depth = 0
    for i in range(start, len(source)):
        if source[i] == '{': depth += 1
        elif source[i] == '}':
            depth -= 1
            if depth == 0: return source[match.start():i+1]
    raise RuntimeError('Unterminated Wine source function: '+name)


sync_path = ROOT/'ThirdParty/downloads/madeira/wine/dlls/ntdll/unix/sync.c'
private_path = sync_path.parent/'unix_private.h'
sync, private = sync_path.read_text(), private_path.read_text()
excerpts = {name: function(source, name) for source, name in [
    (private, 'ticks_from_time_t'), (sync, 'monotonic_counter'),
    (sync, 'NtQueryPerformanceCounter'), (sync, 'NtQuerySystemTime')]}
prelude = '''// LGPL-2.1-or-later; unchanged function bodies from Wine sync.c/unix_private.h.
#include <stdint.h>
#include <sys/time.h>
#include <time.h>
#include <mach/mach_time.h>
typedef uint64_t ULONGLONG;
typedef uint32_t ULONG;
typedef int32_t NTSTATUS;
typedef union { int64_t QuadPart; } LARGE_INTEGER;
#define WINAPI
#define STATUS_SUCCESS 0
#define HAVE_CLOCK_GETTIME 1
#define TICKSPERSEC 10000000
#define SECS_1601_TO_1970 ((369 * 365 + 89) * (ULONGLONG)86400)
static ULONGLONG server_start_time;
volatile long long ios_qpc_syscalls;
'''
clock_source = OUT/'wine-clock-host-source.c'
clock_source.write_text(prelude+'\n\n'.join(excerpts.values())+'\n')
host_app = OUT/'ClockBridgeHost.app'
resources = host_app/'Contents/Resources'
executable = host_app/'Contents/MacOS/ClockBridgeHost'
resources.mkdir(parents=True, exist_ok=True)
executable.parent.mkdir(exist_ok=True)
shutil.copy2(ROOT/'PCGameRuntime/Fixtures/jit-free-clocks-x64.exe', resources)
shutil.copy2(ROOT/'PCGameRuntime/Fixtures/jit-free-tls-x64.exe', resources)
shutil.copytree(ROOT/'PCGameRuntime/Fixtures/jit-free-modules',resources/'jit-free-modules',dirs_exist_ok=True)
shutil.copytree(ROOT/'PCGameRuntime/Fixtures/jit-free-memory',resources/'jit-free-memory',dirs_exist_ok=True)
shutil.copytree(ROOT/'PCGameRuntime/Fixtures/jit-free-wine-core',resources/'jit-free-wine-core',dirs_exist_ok=True)
shutil.copytree(ROOT/'PCGameRuntime/Fixtures/jit-free-wine-process',resources/'jit-free-wine-process',dirs_exist_ok=True)
shutil.copytree(ROOT/'PCGameRuntime/Fixtures/jit-free-wine-files',resources/'jit-free-wine-files',dirs_exist_ok=True)
shutil.copytree(ROOT/'PCGameRuntime/Fixtures/jit-free-wine-loader',resources/'jit-free-wine-loader',dirs_exist_ok=True)
shutil.copytree(ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls',resources/'nls',dirs_exist_ok=True)
(host_app/'Contents/Info.plist').write_bytes(plistlib.dumps({
    'CFBundleExecutable': 'ClockBridgeHost', 'CFBundleIdentifier': 'local.ClockBridgeHost',
    'CFBundlePackageType': 'APPL', 'CFBundleName': 'ClockBridgeHost'}))
main = OUT/'ClockBridgeHostMain.swift'
main.write_text('''import Foundation
@main struct ClockBridgeHostMain {
    static func main() throws {
        let outcome = try JitFreeWineBridgeCheck.run(output: URL(fileURLWithPath: CommandLine.arguments[1]))
        guard outcome.passed else { exit(1) }
    }
}
''')
engine = ROOT/'ThirdParty/build/unicorn-tci-current-mac'
objects = []
for source in [ROOT/'RuntimeDeviceProbe/JitFreeWineBridge.c',
               ROOT/'RuntimeDeviceProbe/JitFreeModuleBridge.c',
               ROOT/'RuntimeDeviceProbe/JitFreeMetalBridge.c',
               ROOT/'RuntimeDeviceProbe/JitFreeGuestMemory.c',
               ROOT/'RuntimeDeviceProbe/JitFreeProcessEnvironment.c',
               ROOT/'RuntimeDeviceProbe/JitFreeFileSystem.c',
               ROOT/'RuntimeDeviceProbe/JitFreePEImage.c',
               ROOT/'RuntimeDeviceProbe/JitFreeWineClockProvider.c',
               ROOT/'RuntimeDeviceProbe/ExecutionProbe.c', clock_source]:
    obj = OUT/(source.stem+'-host.o')
    subprocess.run(['xcrun','clang','-target','x86_64-apple-macos14.8','-O2','-DPC_JIT_FREE_BRIDGE=1',
                    '-I'+str(ROOT/'RuntimeDeviceProbe'),
                    '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
                    '-c',str(source),'-o',str(obj)],check=True)
    objects.append(str(obj))
core = ROOT/'.build/x86_64-apple-macosx/debug'
with (OUT/'host-swift-build.log').open('w') as log:
    subprocess.run(['swift','build','--jobs','2','--target','RuntimeCore'],cwd=ROOT,
                   stdout=log,stderr=subprocess.STDOUT,check=True)
    subprocess.run(['xcrun','swiftc','-target','x86_64-apple-macos14.8','-O','-D','PC_JIT_FREE_BRIDGE',
                    '-Xcc','-DPC_JIT_FREE_BRIDGE=1',
                    '-import-objc-header',str(ROOT/'RuntimeDeviceProbe/ExecutionProbe.h'),
                    '-I',str(core/'Modules'),str(ROOT/'PCGameRuntime/App/JitFreeWineBridgeCheck.swift'),
                    str(ROOT/'PCGameRuntime/App/JitFreeWineTLSCheck.swift'),
                    str(ROOT/'PCGameRuntime/App/JitFreeWineModuleCheck.swift'),
                    str(ROOT/'PCGameRuntime/App/JitFreeWineMemoryCheck.swift'),
                    str(ROOT/'PCGameRuntime/App/JitFreeWineCoreCheck.swift'),
                    str(ROOT/'PCGameRuntime/App/JitFreeWineProcessContext.swift'),
                    str(ROOT/'PCGameRuntime/App/JitFreeWineProcessCheck.swift'),
                    str(ROOT/'PCGameRuntime/App/JitFreeWineFileCheck.swift'),
                    str(ROOT/'PCGameRuntime/App/JitFreeWineLoaderCheck.swift'),
                    str(main)]+objects+sorted(str(o) for o in (core/'RuntimeCore.build').glob('*.o'))+
                   [str(engine/'libunicorn.a'),'-framework','CoreGraphics','-o',str(executable)],
                   cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
report_path = OUT/'host-native-clock-check.json'
subprocess.run([str(executable),str(report_path)],check=True,cwd=ROOT)
report = json.loads(report_path.read_text())
report.update(wineClockFunctionSourceSHA256={name: hashlib.sha256(body.encode()).hexdigest() for name,body in excerpts.items()},
              scope='MAC TEST — production Swift PE loader/checker and unchanged Wine NT clock function bodies',
              fullWineIntegrated=False, physicalIPhoneTested=False, gtaVTested=False)
report_path.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k: report[k] for k in ['passed','scope','counterCalls','systemTimeCalls',
                                       'clockValuesValidated','executionMilliseconds','physicalIPhoneTested','gtaVTested']},indent=2))
