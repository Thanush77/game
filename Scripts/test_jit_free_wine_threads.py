#!/usr/bin/env python3
"""Run genuine Wine threads/loader on TCI under ASan/UBSan, without device actions."""
from pathlib import Path
import argparse,subprocess,json,hashlib
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,default=ROOT/'Reports/local/wine-threads-20261004')
args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
fixtures=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-threads'
subprocess.run(['python3',str(ROOT/'Scripts/make_jit_free_wine_thread_fixture.py')],check=True,stdout=subprocess.DEVNULL)
engine=ROOT/'ThirdParty/build/unicorn-tci-current-mac';objects=[]
clock=out/'host-clock.c'
clock.write_text((ROOT/'Tests/JitFreeNativeClock.c').read_text())
with (out/'host-build.log').open('w') as log:
    for file in [ROOT/'RuntimeDeviceProbe'/name for name in ('JitFreeModuleBridge.c','JitFreeMetalBridge.c','JitFreeGuestMemory.c','JitFreeProcessEnvironment.c','JitFreeFileSystem.c','JitFreePEImage.c','JitFreeWineBridge.c','JitFreeWineClockProvider.c')]+[clock]:
        obj=out/(file.stem+'.o')
        subprocess.run(['xcrun','clang','-target','x86_64-apple-macos14.8','-std=c11','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-DPC_JF_NT_TRACE=1',
            '-I'+str(ROOT/'RuntimeDeviceProbe'),'-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),'-c',str(file),'-o',str(obj)],check=True,stdout=log,stderr=subprocess.STDOUT)
        objects.append(str(obj))
    subprocess.run(['swift','build','--jobs','2','--target','RuntimeCore'],check=True,stdout=log,stderr=subprocess.STDOUT,cwd=ROOT)
    core=ROOT/'.build/x86_64-apple-macosx/debug'
    host=out/'LoaderHostMain.swift'
    host.write_text('''import Foundation
@main struct LoaderHostMain {
 static func main() throws {
  var r=try JitFreeWineThreadCheck.run(folder:URL(fileURLWithPath:CommandLine.arguments[1]),dllFolder:URL(fileURLWithPath:CommandLine.arguments[2]),nlsFolder:URL(fileURLWithPath:CommandLine.arguments[3]))
  r["scope"]="MAC WINE THREAD PROBE — not GTA startup"
  r["physicalIPhoneTested"]=false
  try JSONSerialization.data(withJSONObject:r,options:[.prettyPrinted,.sortedKeys]).write(to:URL(fileURLWithPath:CommandLine.arguments[4]))
  print("Actual Wine threads/loader passed: \\(r["passed"] ?? false)")
 }
}
''')
    binary=out/'loader-host'
    subprocess.run(['xcrun','swiftc','-target','x86_64-apple-macos14.8','-O','-sanitize=address','-D','PC_JIT_FREE_BRIDGE','-Xcc','-DPC_JIT_FREE_BRIDGE=1','-import-objc-header',str(ROOT/'RuntimeDeviceProbe/ExecutionProbe.h'),'-I',str(core/'Modules'),
        *[str(ROOT/'PCGameRuntime/App'/name) for name in ('JitFreeWineModuleCheck.swift','JitFreeWineProcessContext.swift','JitFreeWineProcessCheck.swift')],str(ROOT/'PCGameRuntime/App/JitFreeWineThreadCheck.swift'),str(host),*objects,*sorted(str(p) for p in (core/'RuntimeCore.build').glob('*.o')),str(engine/'libunicorn.a'),'-framework','CoreGraphics','-o',str(binary)],check=True,stdout=log,stderr=subprocess.STDOUT)
result=subprocess.run([str(binary),str(fixtures),str(ROOT/'PCGameRuntime/Fixtures/jit-free-wine-process'),str(ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls'),str(out/'host-result.json')],capture_output=True,text=True,timeout=90)
(out/'host-execution.log').write_text(result.stdout+result.stderr)
if result.returncode: raise SystemExit(result.stdout+result.stderr)
report=json.loads((out/'host-result.json').read_text())
print(json.dumps(dict(passed=report['passed'],cases=[{k:c[k] for k in ('mainLoadBase','adapterStatus','engineError','returnValue','faultInstructionPointer','faultAddress','lastNtSyscall','lastNtStatus','ntUnimplementedCalls')} for c in report['cases']],physicalIPhoneTested=False,gtaVTested=False),indent=2))

sources=['RuntimeDeviceProbe/JitFreeModuleBridge.c','RuntimeDeviceProbe/JitFreeThreadKernel.inc',
    'RuntimeDeviceProbe/JitFreeWineBridge.h','RuntimeDeviceProbe/JitFreeGuestMemory.c',
    'RuntimeDeviceProbe/JitFreeProcessEnvironment.c','RuntimeDeviceProbe/Guest/WineThreadStart.c',
    'PCGameRuntime/App/JitFreeWineThreadCheck.swift','PCGameRuntime/App/JitFreeWineProcessContext.swift',
    'Tests/Fixtures/JitFreeWineThreads.c','Tests/Fixtures/JitFreeThreadImageDLL.c',
    'RuntimeDeviceProbe/JitFreeGuestMemory.h','RuntimeDeviceProbe/JitFreeProcessEnvironment.h',
    'Tests/Fixtures/JitFreeWineStaticTLS.inc','Tests/Fixtures/JitFreeDynamicTLS.c',
    'Tests/JitFreeNativeClock.c','Scripts/make_jit_free_wine_thread_fixture.py']
report.update(sourceSHA256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in sources},
    addressSanitizer=True,undefinedBehaviorSanitizer=True,
    executableSHA256=hashlib.sha256((fixtures/'threads-main.exe').read_bytes()).hexdigest(),
    hostClockProvider='Real Mach monotonic and realtime clocks',engineLibraryInstrumented=False)
(out/'host-result.json').write_text(json.dumps(report,indent=2)+'\n')
if report.get('passed') is not True: raise SystemExit('Original Wine worker/loader workload failed; inspect host-result.json')
