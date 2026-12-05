#!/usr/bin/env python3
"""Original Wine processes through owned resumable no-JIT CPU engines."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--child-process',action='store_true')
    parser.add_argument('--exceptions',action='store_true',help='Original Wine exception dispatch, access repair/retry, and unhandled faults.')
    parser.add_argument('--fault-diagnostics',action='store_true',help='Exercise bounded execute-fault read-only diagnostics.')
    parser.add_argument('--mutants',action='store_true',help='Original Wine CreateMutex/ReleaseMutex, recursive contention and thread-exit abandonment.')
    parser.add_argument('--nt-trace',action='store_true')
    parser.add_argument('--fair-scheduling',action='store_true',help='Real Wine QPC polling must yield to a runnable worker before exhausting its NT budget.')
    parser.add_argument('--native-memory',action='store_true',help='Exercise isolated per-child native memory and Metal provider ownership.')
    parser.add_argument('--winsock',action='store_true',help='Exercise isolated child Winsock ownership without network access.')
    parser.add_argument('--crypt32',action='store_true',help='Exercise isolated child Crypt32 provider ownership with a host mock.')
    parser.add_argument('--two-roots',action='store_true',help='C: owns Wine and the parent; the child exists only in independently owned D:.')
    parser.add_argument('--block-dispatch',action='store_true',help='Exercise explicit experimental decoded-data CPU blocks.')
    parser.add_argument('--pause-yield',type=int,default=0,help='End a top-level thread slice after this many PAUSE instructions; 0 disables.')
    parser.add_argument('--thread-limit',type=int,default=16,help='Explicit compiled owned thread capacity for identity/collision regression.')
    parser.add_argument('--slice-instructions',type=int,default=20000,help='Child-session test slice; does not extend the absolute deadline.')
    args=parser.parse_args();out=args.output.resolve()
    if args.exceptions and (args.child_process or args.fair_scheduling):raise RuntimeError('Exception fixture uses its own independent processes')
    if args.mutants and (args.child_process or args.exceptions or args.fair_scheduling):raise RuntimeError('Mutex fixture uses independent original Wine processes')
    if not 16<=args.thread_limit<=256:raise RuntimeError('Bounded thread capacity required')
    if not 0<=args.pause_yield<=4096 or (args.pause_yield and not args.block_dispatch):raise RuntimeError('PAUSE yield requires block dispatch and a threshold 1..4096')
    if not 1 <= args.slice_instructions <= 10000000:raise RuntimeError('Bounded test slice required')
    if args.two_roots and not args.child_process:raise RuntimeError('Two-root ownership requires the original child-process fixture')
    if out.exists(): raise RuntimeError('Use a fresh result folder')
    out.mkdir(parents=True)
    sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    original=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-fresh'
    pins=json.loads((original/'expected.json').read_text())['sha256']
    for name,digest in pins.items():
        if sha(original/name)!=digest:raise RuntimeError('Changed original fixture: '+name)
    fixture=out/'root';shutil.copytree(original,fixture)
    core=ROOT/'ThirdParty/downloads/blink-interpreter'
    revision=subprocess.check_output(['git','-C',str(core),'rev-parse','HEAD'],text=True).strip()
    if revision!='f006a4fc6f9b8de9272504fdff0dbbe5ce5dc580' or '\n#define DISABLE_JIT\n' not in (core/'config.h').read_text():
        raise RuntimeError('Pinned compile-time no-JIT CPU required')
    env=dict(os.environ,ASAN_OPTIONS='halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
    def run(command,label,timeout=90):
        result=subprocess.run(list(map(str,command)),capture_output=True,text=True,env=env,timeout=timeout)
        (out/label).write_text(result.stdout+result.stderr)
        if result.returncode:raise RuntimeError(label+': '+str(result.returncode)+'\n'+result.stderr[-3000:])
        return result
    compiler=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
    run([compiler,'-O2','-nostdlib','-Wl,--subsystem,windows','-Wl,--entry,LifecycleMain',
         '-Wl,--image-base,0x140000000','-Wl,--no-insert-timestamp',
         *(['-DPC_JF_TEST_FAIR_SCHEDULING=1'] if args.fair_scheduling else []),
         *(['-DPC_JF_TEST_MUTANTS=1'] if args.mutants else []),
         ROOT/'Tests/Fixtures/JitFreeWineLifecycleProcess.c','-lkernel32','-o',fixture/'lifecycle-main.exe'],'fixture-build.log')
    if args.exceptions:
        run([compiler,'-O2','-nostdlib','-Wl,--subsystem,windows','-Wl,--entry,ExceptionMain',
             '-Wl,--image-base,0x140000000','-Wl,--no-insert-timestamp',
             ROOT/'Tests/Fixtures/JitFreeWineExceptionProcess.c','-lkernel32','-o',fixture/'exception-main.exe'],'exception-fixture-build.log')
    if args.child_process:
        for kind,entry in [('Parent','ParentMain'),('Child','ChildMain')]:
            run([compiler,'-O2','-nostdlib','-Wl,--subsystem,windows','-Wl,--entry,'+entry,
                '-Wl,--image-base,0x140000000','-Wl,--no-insert-timestamp',
                '-DPC_JF_TEST_THREAD_STRIDE='+str(args.thread_limit),
                *(['-DPC_JF_TWO_ROOTS=1'] if args.two_roots else []),
                ROOT/('Tests/Fixtures/JitFreeWine'+kind+'Process.c'),'-lkernel32','-o',fixture/(kind.lower()+'-main.exe')],kind.lower()+'-fixture-build.log')
    game_root=out/'game-root'
    if args.two_roots:
        game_root.mkdir()
        shutil.move(fixture/'child-main.exe',game_root/'child-main.exe')
    sources=[ROOT/'RuntimeDeviceProbe'/name for name in ('JitFreeModuleBridge.c','JitFreeMetalBridge.c',
        'JitFreeGuestMemory.c','JitFreeProcessEnvironment.c','JitFreeFileSystem.c','JitFreePEImage.c',
        'JitFreeWineBridge.c','JitFreeWineClockProvider.c')]
    test_name='JitFreeChildProcessTests.c' if args.child_process else 'JitFreeProcessLifecycleTests.c'
    if args.exceptions:test_name='JitFreeExceptionProcessTests.c'
    sources += [ROOT/'Tests/JitFreeNativeClock.c',ROOT/'Tests'/test_name,ROOT/'Tests/BlinkUnicornAdapter.c']
    if args.native_memory:sources.append(ROOT/'Tests/JitFreeNativeMemoryProbe.c')
    if args.winsock:sources.append(ROOT/'RuntimeDeviceProbe/JitFreeWinsockBridge.c')
    if args.crypt32:sources.append(ROOT/'RuntimeDeviceProbe/JitFreeCrypt32Bridge.c')
    common=['xcrun','clang','-target','x86_64-apple-macos14.8','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-omit-frame-pointer','-DPC_JF_API_BACKING=1',
        '-I'+str(ROOT/'RuntimeDeviceProbe'),'-I'+str(ROOT/'Tests'),
        '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),'-iquote',str(core)]
    if args.nt_trace:common+=['-DPC_JF_NT_TRACE=1']
    if args.fault_diagnostics:common+=['-DPC_JF_FAULT_DIAGNOSTIC=1']
    if args.fair_scheduling:common+=['-DPC_JF_TEST_FAIR_SCHEDULING=1']
    if args.native_memory:common+=['-DPC_JF_NATIVE_MEMORY=1','-DPC_JF_CHILD_PROVIDER_TEST=1']
    if args.winsock:common+=['-DPC_JF_WINSOCK=1']
    if args.crypt32:common+=['-DPC_JF_CRYPT32=1']
    if args.two_roots:common+=['-DPC_JF_TWO_ROOTS=1']
    if args.block_dispatch:common+=['-DPC_JF_BLOCK_DISPATCH=1']
    if args.pause_yield:common+=['-DPC_BLINK_PAUSE_YIELD='+str(args.pause_yield)]
    common+=['-DPC_JF_TEST_SLICE_INSTRUCTIONS='+str(args.slice_instructions)]
    common+=['-DPC_JF_THREAD_LIMIT='+str(args.thread_limit)]
    binary=out/'process-lifecycle-test'
    run(common+sources+[core/'o/opt/blink/blink.a','-pthread','-lm','-o',binary],'host-build.log')
    began=time.monotonic()
    run([binary,fixture,ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls',out/'result.json',
         *([game_root] if args.two_roots else [])],'execution.log')
    report=json.loads((out/'result.json').read_text())
    tracked=sources+[ROOT/'RuntimeDeviceProbe/JitFreeProcessLifecycle.h',ROOT/'RuntimeDeviceProbe/JitFreeSession.h',ROOT/'RuntimeDeviceProbe/JitFreeWineBridge.h',
        ROOT/'Tests/Fixtures/JitFreeWineLifecycleProcess.c',Path(__file__).resolve()]
    tracked.append(ROOT/'Tests/JitFreeProcessTestSupport.h')
    if args.exceptions:tracked.append(ROOT/'Tests/Fixtures/JitFreeWineExceptionProcess.c')
    if args.native_memory:tracked.append(ROOT/'Tests/JitFreeNativeMemoryProbe.h')
    if args.child_process:tracked += [ROOT/'Tests/Fixtures/JitFreeWineParentProcess.c',ROOT/'Tests/Fixtures/JitFreeWineChildProcess.c']
    tracked+=list((ROOT/'RuntimeDeviceProbe').glob('JitFree*Kernel.inc'))
    tracked.append(ROOT/'RuntimeDeviceProbe/JitFreeWineChildLoader.inc')
    report.update(scope='HOST: original Wine CreateProcess/resume/handles/wait/exit chain' if args.child_process else 'HOST: independent original Wine normal-loader process lifetimes; not Windows child creation',
        hostRunMilliseconds=(time.monotonic()-began)*1000,addressSanitizer=True,undefinedBehaviorSanitizer=True,
        engineArchiveInstrumented=False,jitEnabled=False,blinkRevision=revision,
        sourceSha256={str(path.relative_to(ROOT)):sha(path) for path in tracked},
        originalFixtureSha256=pins,fixtureExecutableSha256=sha(fixture/'lifecycle-main.exe'),
        archiveSha256=sha(core/'o/opt/blink/blink.a'))
    report.update(experimentalBlockDispatchEnabled=args.block_dispatch,pauseYieldThreshold=args.pause_yield,sliceInstructionBudget=args.slice_instructions,twoReadOnlyRootsTested=args.two_roots,
        originalWineMutexTested=args.mutants,
        originalWineExceptionDispatchTested=args.exceptions,
        exceptionFixtureSha256=sha(fixture/'exception-main.exe') if args.exceptions else None,
        threadSlotLimitPerProcess=args.thread_limit,
        childExistsOnlyInGameRoot=args.two_roots,
        childExecutableSha256=sha((game_root if args.two_roots else fixture)/'child-main.exe') if args.child_process else None)
    if args.exceptions:report['scope']='HOST: original Wine first-chance VEH, read/write/execute repair and retry, unhandled and repeated faults'
    (out/'qualification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({key:report[key] for key in ('passed','checks','steps','blockedSteps','independentProcesses','childProcessesCreated','hostRunMilliseconds') if key in report},indent=2))
    if not report['passed']:raise SystemExit(1)

if __name__=='__main__':main()
