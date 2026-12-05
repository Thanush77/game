#!/usr/bin/env python3
"""Run Claude's original Windows memory-status workload under the no-JIT loader."""
import argparse,hashlib,json,os,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
out=p.parse_args().output.resolve();out.mkdir(parents=True,exist_ok=False)
original=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-fresh';fixture=out/'root'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
pins=json.loads((original/'expected.json').read_text())['sha256']
for n,h in pins.items():
    if sha(original/n)!=h:raise RuntimeError('Original closure changed: '+n)
env=dict(os.environ,ASAN_OPTIONS='halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
def run(cmd,label,timeout=90):
    r=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,env=env,timeout=timeout)
    (out/label).write_text(r.stdout+r.stderr)
    if r.returncode:raise RuntimeError(label+': '+str(r.returncode)+'\n'+r.stderr[-2500:])
    return r
run(['cp','-cR',original,fixture],'stage.log')
compiler=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
source=ROOT/'Tests/Fixtures/JitFreeWineMemoryStatusProcess.c'
run([compiler,'-O2','-Wall','-Wextra','-Werror','-nostdlib','-Wl,--subsystem,windows',
     '-Wl,--entry,MemoryStatusMain','-Wl,--image-base,0x140000000','-Wl,--no-insert-timestamp',source,
     '-lkernel32','-o',fixture/'memory-status.exe'],'windows-build.log')
core=ROOT/'ThirdParty/downloads/blink-interpreter'
revision=subprocess.check_output(['git','-C',str(core),'rev-parse','HEAD'],text=True).strip()
if revision!='f006a4fc6f9b8de9272504fdff0dbbe5ce5dc580' or '\n#define DISABLE_JIT\n' not in (core/'config.h').read_text():
    raise RuntimeError('Expected pinned no-JIT CPU')
sources=[ROOT/'RuntimeDeviceProbe'/n for n in ('JitFreeModuleBridge.c','JitFreeMetalBridge.c',
    'JitFreeGuestMemory.c','JitFreeProcessEnvironment.c','JitFreeFileSystem.c','JitFreePEImage.c',
    'JitFreeWineBridge.c','JitFreeWineClockProvider.c')]
sources += [ROOT/'Tests/JitFreeNativeClock.c',ROOT/'Tests/JitFreeWineFreshProcessProbe.c',ROOT/'Tests/BlinkUnicornAdapter.c']
tracked=sources+[source,Path(__file__)]+list((ROOT/'RuntimeDeviceProbe').glob('JitFree*.inc'))+list((ROOT/'RuntimeDeviceProbe').glob('JitFree*.h'))
before={str(n.relative_to(ROOT)):sha(n) for n in tracked}
binary=out/'memory-status-host'
run(['xcrun','clang','-target','x86_64-apple-macos14.8','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
     '-fsanitize=address,undefined','-fno-omit-frame-pointer','-DPC_JF_NT_TRACE=1',
     '-I'+str(ROOT/'RuntimeDeviceProbe'),'-I'+str(ROOT/'Tests'),
     '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
     '-iquote',core,*sources,core/'o/opt/blink/blink.a','-pthread','-lm','-o',binary],'host-build.log',180)
run([binary,fixture,ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls',out/'result.json','memory-status.exe'],'execution.log')
r=json.loads((out/'result.json').read_text())
r['passed']=r['passed'] and r.get('MemoryStatusStage')==16 and r.get('MemoryStatusFailedStage')==0
r.update(scope='Independent ordinary Windows GlobalMemoryStatusEx/PSAPI/VM_COUNTERS through unchanged Wine and no-JIT Blink; not GTA proof',
    originalClosureSHA256=pins,sourceSHA256=before,sourceTreeUnchanged=before=={str(n.relative_to(ROOT)):sha(n) for n in tracked},
    executableSHA256=sha(fixture/'memory-status.exe'),addressSanitizer=True,undefinedBehaviorSanitizer=True,physicalIPhoneTested=False)
(out/'result.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({k:r[k] for k in ('passed','checks','returnValue','MemoryStatusStage','MemoryStatusFailedStage','MemoryStatusDetail')}))
if not r['passed'] or not r['sourceTreeUnchanged']:raise SystemExit(1)
