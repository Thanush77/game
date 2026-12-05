#!/usr/bin/env python3
"""Qualify real normal-loader GPU clear and record windowing integration gaps."""
import argparse,hashlib,json,os,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,default=ROOT/'Reports/local/wine-render-20261005/host')
parser.add_argument('--window',action='store_true',help='Also record genuine user32 process diagnostics; failure is not a rendering pass.')
parser.add_argument('--run-only',action='store_true',help='Reuse the already compiled test after validating its source hashes.')
parser.add_argument('--compile-only',action='store_true',help='Compile without requesting Metal GPU access.')
args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
engine=ROOT/'ThirdParty/build/unicorn-tci-current-mac'
if '#define CONFIG_TCG_INTERPRETER 1' not in (engine/'config-host.h').read_text():raise RuntimeError('TCI required')
sources=[ROOT/'RuntimeDeviceProbe'/name for name in ('JitFreeModuleBridge.c','JitFreeMetalBridge.c','JitFreeGuestMemory.c',
    'JitFreeProcessEnvironment.c','JitFreeFileSystem.c','JitFreePEImage.c','JitFreeWineBridge.c','JitFreeWineClockProvider.c')]
sources += [ROOT/'Tests/JitFreeNativeClock.c',ROOT/'Tests/JitFreeWineFreshProcessProbe.c',ROOT/'Tests/JitFreeMetalHostProvider.m']
tracked=sources+[ROOT/'RuntimeDeviceProbe'/name for name in ('JitFreeWineLoaderKernel.inc','JitFreeThreadKernel.inc',
    'JitFreeWineBridge.h','JitFreeMetalBridge.h','JitFreeFileSystem.h','JitFreeGuestMemory.h','JitFreeProcessEnvironment.h','JitFreePEImage.h',
    'JitFreeWin32Syscalls.h','JitFreeMetalProvider.m','JitFreeCallbackKernel.inc','JitFreeWin32Kernel.inc','JitFreeWin32KernelTypes.h')]
tracked += [ROOT/'Tests/Fixtures/JitFreeWineRenderProcess.c',ROOT/'Scripts/make_jit_free_wine_render_fixture.py']
tracked += [ROOT/'Tests/Fixtures/JitFreeWineWindowProcess.c',ROOT/'Scripts/make_jit_free_wine_window_fixture.py']
environment=dict(os.environ,CLANG_MODULE_CACHE_PATH=str(out/'module-cache'))
binary=out/'render-process-host'
hashes={str(path.relative_to(ROOT)):hashlib.sha256(path.read_bytes()).hexdigest() for path in tracked}
compiled=out/'compiled.json'
if args.run_only:
    previous=json.loads(compiled.read_text())
    if previous['sourceSHA256']!=hashes or previous['binarySHA256']!=hashlib.sha256(binary.read_bytes()).hexdigest():
        raise RuntimeError('Compiled source/binary changed; rebuild before executing')
else:
  with (out/'build.log').open('w') as log:
    subprocess.run(['xcrun','clang','-target','x86_64-apple-macos14.8','-std=c11','-Wall','-Wextra','-Werror',
        '-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-DPC_JF_NT_TRACE=1',
        '-DPC_JF_METAL_PROBE=1','-DPC_JF_METAL_TEST_PROVIDER=pc_jf_metal_host_provider',
        '-I'+str(ROOT/'RuntimeDeviceProbe'),'-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
        *map(str,sources),str(engine/'libunicorn.a'),'-lpthread','-framework','Foundation','-framework','Metal',
        '-o',str(binary)],check=True,stdout=log,stderr=subprocess.STDOUT,env=environment)
  compiled.write_text(json.dumps(dict(sourceSHA256=hashes,binarySHA256=hashlib.sha256(binary.read_bytes()).hexdigest()),indent=2)+'\n')
if args.compile_only:
    print('Compiled checked normal-loader render probe; hardware execution pending.')
    raise SystemExit(0)
def run(folder,executable,name):
    expected=json.loads((folder/'expected.json').read_text())
    for file,sha in expected['sha256'].items():
        if hashlib.sha256((folder/file).read_bytes()).hexdigest()!=sha:raise RuntimeError('Changed supplied DLL/fixture: '+file)
    start=time.monotonic()
    result=subprocess.run([str(binary),str(folder),str(ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls'),
        str(out/name),executable],capture_output=True,text=True,timeout=30,env=environment)
    (out/(executable+'.log')).write_text(result.stdout+result.stderr)
    if result.returncode:raise RuntimeError('Harness failed: '+str(result.returncode)+' '+result.stderr[-1200:])
    report=json.loads((out/name).read_text())
    report.update(runMilliseconds=(time.monotonic()-start)*1000,addressSanitizer=True,undefinedBehaviorSanitizer=True,
        hostExecutableAllocationRequested=False,physicalIPhoneTested=False,gtaVTested=False,
        originalDllSHA256=expected['sha256'],TCIArchiveSHA256=hashlib.sha256((engine/'libunicorn.a').read_bytes()).hexdigest(),
        sourceSHA256={str(path.relative_to(ROOT)):hashlib.sha256(path.read_bytes()).hexdigest() for path in tracked})
    (out/name).write_text(json.dumps(report,indent=2)+'\n')
    return report
report=run(ROOT/'PCGameRuntime/Fixtures/jit-free-wine-render','render-main.exe','result.json')
cleanup_cases=[]
for name,nls,destination,expected_code in (
    ('missing-nls',out/'uncreated-nls',out/'unused.json',4),
    ('report-open-failure',ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls',out/'uncreated-parent/result.json',7)):
    absent=nls if name=='missing-nls' else destination.parent
    if absent.exists():raise RuntimeError('Preserve pre-existing cleanup test path: '+str(absent))
    case=subprocess.run([str(binary),str(ROOT/'PCGameRuntime/Fixtures/jit-free-wine-render'),str(nls),str(destination),
        'render-main.exe'],capture_output=True,text=True,timeout=30,env=environment)
    (out/(name+'.log')).write_text(case.stdout+case.stderr)
    passed=case.returncode==expected_code and 'Sanitizer' not in case.stderr
    cleanup_cases.append(dict(name=name,passed=passed,returnCode=case.returncode))
report['harnessCleanupCases']=cleanup_cases
report['passed']=report['passed'] and all(case['passed'] for case in cleanup_cases)
(out/'result.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({key:report[key] for key in ('passed','renderedPixelsVerified','imagesMapped','checks','runMilliseconds')}))
if args.window:
    window=run(ROOT/'PCGameRuntime/Fixtures/jit-free-wine-window','window-main.exe','window-result.json')
    success=json.loads((ROOT/'PCGameRuntime/Fixtures/jit-free-wine-window/expected.json').read_text())['success']
    fields={('checks' if k=='WindowProcessChecks' else k):v for k,v in success.items() if k.startswith('WindowProcess') or k=='returnValue'}
    window['expectedLifecycleFieldsMatched']=all(window.get(k)==v for k,v in fields.items())
    window['passed']=window['passed'] and window['expectedLifecycleFieldsMatched']
    (out/'window-result.json').write_text(json.dumps(window,indent=2)+'\n')
    print(json.dumps({key:window[key] for key in ('passed','imagesMapped','WindowProcessStage','WindowProcessError')}))
    gdi=run(ROOT/'PCGameRuntime/Fixtures/jit-free-wine-window','window-gdi.exe','gdi-diagnostic.json')
    print(json.dumps({key:gdi[key] for key in ('passed','WindowProcessGdiStage','WindowProcessGdiError','gdiPixelsVerified')}))
if not report['passed']:raise SystemExit('Original Wine render-clear integration failed; inspect original syscall/fault evidence.')
