#!/usr/bin/env python3
"""Test an isolated Blink adapter against real original Wine process startup.

No game, phone, signing, account or production-engine changes. CPU/API boundary
tests run first with sanitizers. Guest failures are recorded as failures, never
inferred from a harness zero exit code. The unmodified upstream core is pinned.
"""
import argparse
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--backend',choices=('blink','tci'),default='blink')
    p.add_argument('--output',type=Path,default=ROOT/'Reports/local/blink-wine-process-20261005/host')
    p.add_argument('--tests-only',action='store_true')
    p.add_argument('--block-dispatch',action='store_true',help='Explicit experimental decoded-data CPU blocks; no emitted host code.')
    p.add_argument('--skip-boundary',action='store_true',help='TCI comparison only: skip experimental adapter conformance; never qualifies those tests.')
    args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    if args.skip_boundary and args.backend!='tci':raise RuntimeError('Blink requires all adapter conformance tests')
    if args.block_dispatch and args.backend!='blink':raise RuntimeError('Block dispatch requires Blink')
    core=ROOT/'ThirdParty/downloads/blink-interpreter'
    revision=subprocess.check_output(['git','-C',str(core),'rev-parse','HEAD'],text=True).strip()
    if revision!='f006a4fc6f9b8de9272504fdff0dbbe5ce5dc580':raise RuntimeError('Unexpected upstream Blink')
    if '\n#define DISABLE_JIT\n' not in (core/'config.h').read_text():raise RuntimeError('JIT must be compiled out')
    headers=ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'
    archive=core/'o/opt/blink/blink.a' if args.backend=='blink' else ROOT/'ThirdParty/build/unicorn-tci-current-mac/libunicorn.a'
    adapter=[ROOT/'Tests/BlinkUnicornAdapter.c'] if args.backend=='blink' else []
    common=['xcrun','clang','-target','x86_64-apple-macos14.8','-std=c11',
        '-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer',
        '-I'+str(ROOT/'RuntimeDeviceProbe'),'-I'+str(ROOT/'Tests'),'-I'+str(headers),'-iquote',str(core)]
    environment=dict(os.environ,ASAN_OPTIONS='halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
    if args.block_dispatch:common+=['-DPC_BLINK_BLOCK_DISPATCH=1','-DPC_JF_BLOCK_DISPATCH=1']
    # Compiles get 300 s (ASan builds of the adapter and runtime on a loaded
    # 2-core Mac exceeded 45 s); executions keep the 45 s hang limit.
    def run(command,name,timeout=None):
        if timeout is None:timeout=300 if name.endswith('-build.log') else 45
        result=subprocess.run(list(map(str,command)),capture_output=True,text=True,env=environment,timeout=timeout)
        (out/name).write_text(result.stdout+result.stderr)
        if result.returncode:raise RuntimeError(name+': '+str(result.returncode)+'\n'+result.stderr[-2500:])
        return result
    tests=out/'boundary-tests'
    if not args.skip_boundary:
        run(common+['-DPC_BLINK_BACKEND='+str(int(args.backend=='blink')),
            ROOT/'Tests/BlinkAdapterBoundaryTests.c',*adapter,archive,'-pthread','-lm','-o',tests],'boundary-build.log')
        run([tests],'boundary-execution.log')
    if args.block_dispatch:
        integer=out/'integer-dispatch-tests'
        run(common+[ROOT/'Tests/BlinkIntegerDispatchTests.c',*adapter,archive,
            '-pthread','-lm','-o',integer],'integer-build.log')
        result=run([integer],'integer-execution.log')
        (out/'integer-result.json').write_text(result.stdout)
    if args.tests_only:
        print((out/'boundary-execution.log').read_text());return
    sources=[ROOT/'RuntimeDeviceProbe'/name for name in ('JitFreeModuleBridge.c','JitFreeMetalBridge.c',
        'JitFreeGuestMemory.c','JitFreeProcessEnvironment.c','JitFreeFileSystem.c','JitFreePEImage.c',
        'JitFreeWineBridge.c','JitFreeWineClockProvider.c')]
    sources += [ROOT/'Tests/JitFreeNativeClock.c',ROOT/'Tests/JitFreeWineFreshProcessProbe.c',*adapter]
    binary=out/'wine-process-test'
    run(common+['-DPC_JF_NT_TRACE=1',*sources,archive,'-pthread','-lm','-o',binary],'process-build.log')
    folder=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-fresh'
    expected=json.loads((folder/'expected.json').read_text())
    for name,digest in expected['sha256'].items():
        if sha(folder/name)!=digest:raise RuntimeError('Changed original Windows fixture: '+name)
    tracked=sources+[ROOT/'Tests/BlinkFloat80.h',ROOT/'Tests/BlinkAdapterBoundaryTests.c']
    if args.block_dispatch:tracked.append(ROOT/'Tests/BlinkIntegerDispatchTests.c')
    tracked += list((ROOT/'RuntimeDeviceProbe').glob('JitFree*Kernel.inc'))
    records=[]
    for executable in ('fresh-main.exe','fresh-exit.exe','fresh-nt-exit.exe'):
        report=out/(executable+'.json');start=time.monotonic()
        result=run([binary,folder,ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls',report,executable],
                   executable+'.execution.log')
        if not report.exists():raise RuntimeError('No guest result')
        r=json.loads(report.read_text());r['hostRunMilliseconds']=(time.monotonic()-start)*1000
        records.append(r)
        # Do not continue to other tests after an integration fault.
        if r.get('passed') is not True:break
    summary={'scope':'MAC HOST ONLY: original Wine process through '+args.backend,
        'passed':len(records)==3 and all(r.get('passed') is True for r in records),
        'backend':args.backend,'blinkRevision':revision,'jitEnabled':False,
        'adapterBoundaryTestsPassed':not args.skip_boundary,
        'physicalIPhoneTested':False,'gtaVTested':False,'fullWindowsIntegrationQualified':False,
        'standaloneGta60SecondsQualified':False,'addressSanitizer':True,'undefinedBehaviorSanitizer':True,
        'windowsProcesses':records,'binarySha256':sha(binary),'archiveSha256':sha(archive),
        'originalDllAndFixtureSha256':expected['sha256'],
        'sourceSha256':{str(file.relative_to(ROOT)):sha(file) for file in tracked},
        'limitations':['Bounded test-only CPU adapter; unsupported instructions fail explicitly',
            'Overlapping caller backing aliases unsupported; unique mapped pointers mirror at call/run boundaries',
            'No Windows games or complete graphics/startup performance qualification']}
    (out/'integration.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({k:summary[k] for k in ('passed','backend','windowsProcesses')},indent=2))
    if not summary['passed']:raise SystemExit(1)

if __name__=='__main__':main()
