#!/usr/bin/env python3
"""Run normal original Wine process initialization under host sanitizers."""
import argparse,hashlib,json,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,default=ROOT/'Reports/local/wine-fresh-20261005')
args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
subprocess.run(['python3',str(ROOT/'Scripts/make_jit_free_wine_fresh_fixture.py')],check=True,stdout=subprocess.DEVNULL)
engine=ROOT/'ThirdParty/build/unicorn-tci-current-mac'
sources=[ROOT/'RuntimeDeviceProbe'/name for name in ('JitFreeModuleBridge.c','JitFreeMetalBridge.c','JitFreeGuestMemory.c',
    'JitFreeProcessEnvironment.c','JitFreeFileSystem.c','JitFreePEImage.c','JitFreeWineBridge.c','JitFreeWineClockProvider.c')]
sources += [ROOT/'Tests/JitFreeNativeClock.c',ROOT/'Tests/JitFreeWineFreshProcessProbe.c']
binary=out/'fresh-process-host'
with (out/'build.log').open('w') as log:
    subprocess.run(['xcrun','clang','-target','x86_64-apple-macos14.8','-std=c11','-Wall','-Wextra','-Werror',
        '-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-DPC_JF_NT_TRACE=1',
        '-I'+str(ROOT/'RuntimeDeviceProbe'),'-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
        *map(str,sources),str(engine/'libunicorn.a'),'-lpthread','-o',str(binary)],check=True,stdout=log,stderr=subprocess.STDOUT)
start=time.monotonic()
result=subprocess.run([str(binary),str(ROOT/'PCGameRuntime/Fixtures/jit-free-wine-fresh'),
    str(ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls'),str(out/'result.json')],capture_output=True,text=True,timeout=30)
(out/'execution.log').write_text(result.stdout+result.stderr)
if result.returncode:raise SystemExit(result.stdout+result.stderr)
report=json.loads((out/'result.json').read_text())
exit_cases=[]
for executable in ('fresh-exit.exe','fresh-nt-exit.exe'):
    destination=out/(executable+'.json')
    case=subprocess.run([str(binary),str(ROOT/'PCGameRuntime/Fixtures/jit-free-wine-fresh'),
        str(ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls'),str(destination),executable],capture_output=True,text=True,timeout=30)
    (out/(executable+'.log')).write_text(case.stdout+case.stderr)
    if case.returncode:raise SystemExit(case.stdout+case.stderr)
    exit_cases.append(json.loads(destination.read_text()))
report['processExitCases']=exit_cases
report['passed']=report['passed'] and all(case['passed'] for case in exit_cases)
report.update(runMilliseconds=(time.monotonic()-start)*1000,addressSanitizer=True,undefinedBehaviorSanitizer=True,
    hostExecutableAllocationRequested=False,physicalIPhoneTested=False,
    sourceSHA256={str(path.relative_to(ROOT)):hashlib.sha256(path.read_bytes()).hexdigest() for path in sources+
        [ROOT/'RuntimeDeviceProbe/JitFreeWineLoaderKernel.inc',ROOT/'RuntimeDeviceProbe/JitFreeThreadKernel.inc',
         ROOT/'RuntimeDeviceProbe/JitFreeWineBridge.h',ROOT/'Tests/Fixtures/JitFreeWineContext.inc',
         ROOT/'RuntimeDeviceProbe/JitFreeWin32Syscalls.h',
         ROOT/'RuntimeDeviceProbe/JitFreeCallbackKernel.inc',ROOT/'RuntimeDeviceProbe/JitFreeWin32Kernel.inc',
         ROOT/'RuntimeDeviceProbe/JitFreeWin32KernelTypes.h',
         ROOT/'RuntimeDeviceProbe/JitFreeProcessEnvironment.h',ROOT/'RuntimeDeviceProbe/JitFreeGuestMemory.h',
         ROOT/'RuntimeDeviceProbe/JitFreeFileSystem.h',ROOT/'RuntimeDeviceProbe/JitFreePEImage.h',
         ROOT/'Tests/Fixtures/JitFreeWineStaticTLS.inc',ROOT/'Tests/Fixtures/JitFreeWineFreshProcess.c',
         ROOT/'Tests/Fixtures/JitFreeWineExitProcess.c',
         ROOT/'Scripts/make_jit_free_wine_fresh_fixture.py']})
(out/'result.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
if not report['passed']:raise SystemExit('Normal Wine initialization failed; inspect NT trace/fault before extending it.')
