#!/usr/bin/env python3
"""Run a real original AMD64 DXMT load/device diagnostic under an interpreter.

Actual failures remain recorded, and this report never qualifies rendering or
GTA from a device-creation return code alone. Uses genuine host Metal access.
"""
import argparse,hashlib,json,os,re,subprocess,time
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--backend',choices=('tci','blink'),default='tci')
parser.add_argument('--output',type=Path,default=ROOT/'Reports/local/dxmt-interpreter-x64-20261005/host')
args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
engine=ROOT/'ThirdParty/build/unicorn-tci-current-mac'
if '#define CONFIG_TCG_INTERPRETER 1' not in (engine/'config-host.h').read_text():raise RuntimeError('TCI required')
folder=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-d3d'
expected=json.loads((folder/'expected.json').read_text())
if any(digest(folder/p)!=sha for p,sha in expected['sha256'].items()):raise RuntimeError('Changed staged original DLL/fixture')
sources=[ROOT/'RuntimeDeviceProbe'/name for name in ('JitFreeModuleBridge.c','JitFreeMetalBridge.c','JitFreeGuestMemory.c',
    'JitFreeProcessEnvironment.c','JitFreeFileSystem.c','JitFreePEImage.c','JitFreeWineBridge.c','JitFreeWineClockProvider.c')]
sources += [ROOT/'Tests/JitFreeNativeClock.c',ROOT/'Tests/JitFreeWineD3DProcessProbe.c',ROOT/'Tests/JitFreeMetalHostProvider.m']
archive=engine/'libunicorn.a';extra=[];revision=None
if args.backend=='blink':
    core=ROOT/'ThirdParty/downloads/blink-interpreter'
    revision=subprocess.check_output(['git','-C',str(core),'rev-parse','HEAD'],text=True).strip()
    if revision!='f006a4fc6f9b8de9272504fdff0dbbe5ce5dc580' or '\n#define DISABLE_JIT\n' not in (core/'config.h').read_text():
        raise RuntimeError('Pinned interpreter-only Blink required')
    sources.append(ROOT/'Tests/BlinkUnicornAdapter.c');archive=core/'o/opt/blink/blink.a'
    extra=['-iquote',str(core),'-I'+str(ROOT/'Tests')]
tracked=sources+[ROOT/'RuntimeDeviceProbe'/name for name in ('JitFreeWineLoaderKernel.inc','JitFreeThreadKernel.inc',
    'JitFreeCallbackKernel.inc','JitFreeWin32Kernel.inc','JitFreeWin32KernelTypes.h','JitFreeWineBridge.h',
    'JitFreeMetalBridge.h','JitFreeFileSystem.h','JitFreeGuestMemory.h','JitFreeProcessEnvironment.h','JitFreePEImage.h','JitFreeWin32Syscalls.h')]
tracked += [ROOT/'Tests/Fixtures/JitFreeWineD3DProcess.c',ROOT/'Scripts/make_jit_free_wine_d3d_fixture.py',Path(__file__)]
if args.backend=='blink':tracked.append(ROOT/'Tests/BlinkFloat80.h')
binary=out/'d3d-process-host';env=dict(os.environ,CLANG_MODULE_CACHE_PATH=str(out/'module-cache'))
with (out/'build.log').open('w') as log:
    subprocess.run(['xcrun','clang','-target','x86_64-apple-macos14.8','-std=c11','-Wall','-Wextra','-Werror',
        '-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-DPC_JF_NT_TRACE=1','-DPC_JF_METAL_DIAGNOSTIC_TRACE=1',
        '-DPC_JF_METAL_TEST_PROVIDER=pc_jf_metal_host_provider',
        '-I'+str(ROOT/'RuntimeDeviceProbe'),'-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
        *extra,*map(str,sources),str(archive),'-lpthread','-lm','-framework','Foundation','-framework','Metal',
        '-o',str(binary)],check=True,stdout=log,stderr=subprocess.STDOUT,env=env)
start=time.monotonic()
run=subprocess.run([str(binary),str(folder),str(ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls'),str(out/'result.json')],
    capture_output=True,text=True,timeout=30,env=env)
(out/'execution.log').write_text(run.stdout+run.stderr)
if run.returncode:raise RuntimeError('Diagnostic harness failed: '+str(run.returncode)+' '+run.stderr[-1600:])
report=json.loads((out/'result.json').read_text())
api_names=ROOT/'ThirdParty/downloads/madeira/research/dxmt/src/winemetal/wmt_api_names.h'
names=re.findall(r'^\s+"([^"]+)"',api_names.read_text(),re.M)
counts=Counter(map(int,re.findall(r'\[interpreted-metal-unsupported\] (\d+)',run.stderr)))
report['unsupportedMetalOperations']=[dict(code=k,name=names[k] if k<len(names) else 'Unknown',calls=v) for k,v in sorted(counts.items())]
report['metalAPINamesSHA256']=digest(api_names)
report['deviceReturnValuesQualified']=False # Unsupported methods can leave original wrapper outputs uninitialized.
report.update(runMilliseconds=(time.monotonic()-start)*1000,addressSanitizer=True,undefinedBehaviorSanitizer=True,
    cpuBackend=args.backend,jitEnabled=False,blinkRevision=revision,
    hostExecutableAllocationRequested=False,originalDLLSHA256=expected['sha256'],
    sourceSHA256={str(p.relative_to(ROOT)):digest(p) for p in tracked},cpuArchiveSHA256=digest(archive))
(out/'result.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ('D3DProcessStage','D3DProcessChecks','D3DProcessError','adapterStatus',
    'engineError','imagesMapped','metalNativeCalls','metalUnsupportedCalls','fullDirect3DQualified')},indent=2))
