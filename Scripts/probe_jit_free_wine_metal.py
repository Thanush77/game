#!/usr/bin/env python3
"""Run original Wine/DXMT Windows wrappers against real Metal on the Mac.

This is a sanitized host component test, not GTA or standalone iPhone startup.
It never drives a device, changes the gameplay DLLs, or modifies game files.
"""
import argparse, hashlib, json, subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'Reports/local/jit-free-metal-20261004')
    parser.add_argument('--queue',action='store_true',help='Submit a genuine native command buffer through original interpreted wrappers; no rendering.')
    parser.add_argument('--shader',action='store_true',help='Load a macOS Metal shader library through original interpreted Windows wrappers; no draw or game.')
    parser.add_argument('--compute',action='store_true',help='Create and release a real compute pipeline through original Windows wrappers; no GPU dispatch.')
    parser.add_argument('--backend',choices=('tci','blink'),default='tci')
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    if sum((args.shader,args.queue,args.compute))>1:raise RuntimeError('Select one component workload')
    fixtures=out/('fixtures/mac' if args.shader or args.compute else 'fixtures')
    expected=json.loads((fixtures/'expected.json').read_text())
    for name,digest in expected['binaries'].items():
        if hashlib.sha256((fixtures/name).read_bytes()).hexdigest()!=digest:
            raise RuntimeError('Changed fixture: '+name)
    engine=ROOT/'ThirdParty/build/unicorn-tci-current-mac'
    if '#define CONFIG_TCG_INTERPRETER 1' not in (engine/'config-host.h').read_text():
        raise RuntimeError('TCI interpreter is required')
    clock=out/'host-clock.c'
    clock.write_text('''#include <stdint.h>
#include <time.h>
#include <mach/mach_time.h>
int32_t NtQueryPerformanceCounter(int64_t*v,int64_t*f){
 mach_timebase_info_data_t t;if(mach_timebase_info(&t)||!t.denom)return (int32_t)0xc0000001;
 *v=(int64_t)(((__uint128_t)mach_absolute_time()*t.numer)/t.denom);
 if(f)*f=1000000000;return 0;
}
int32_t NtQuerySystemTime(int64_t*v){
 struct timespec t;if(clock_gettime(CLOCK_REALTIME,&t))return (int32_t)0xc0000001;
 *v=((int64_t)t.tv_sec+11644473600LL)*10000000LL+t.tv_nsec/100;return 0;
}
''')
    header=out/'metal-host.h'
    header.write_text('#include "'+str(ROOT/'RuntimeDeviceProbe/ExecutionProbe.h')+'"\nPCJitFreeMetalProvider pc_jf_metal_host_provider(void);\n')
    sources=[ROOT/'RuntimeDeviceProbe'/name for name in ('JitFreeModuleBridge.c','JitFreeMetalBridge.c',
        'JitFreeGuestMemory.c','JitFreeProcessEnvironment.c','JitFreeFileSystem.c','JitFreePEImage.c',
        'JitFreeWineBridge.c','JitFreeWineClockProvider.c','ExecutionProbe.c')]+[clock,ROOT/'Tests/JitFreeMetalHostProvider.m']
    archive=engine/'libunicorn.a'
    extra=[]
    if args.backend=='blink':
        core=ROOT/'ThirdParty/downloads/blink-interpreter'
        if subprocess.check_output(['git','-C',str(core),'rev-parse','HEAD'],text=True).strip()!='f006a4fc6f9b8de9272504fdff0dbbe5ce5dc580':
            raise RuntimeError('Unexpected Blink revision')
        if '\n#define DISABLE_JIT\n' not in (core/'config.h').read_text():raise RuntimeError('No-JIT Blink required')
        sources.append(ROOT/'Tests/BlinkUnicornAdapter.c');archive=core/'o/opt/blink/blink.a'
        extra=['-iquote',str(core),'-I'+str(ROOT/'Tests')]
    objects=[]
    with (out/'host-build.log').open('w') as log:
        for file in sources:
            obj=out/(file.stem+'.o')
            subprocess.run(['xcrun','clang','-target','x86_64-apple-macos14.8','-std=c11','-Wall','-Wextra','-Werror',
                '-O1','-g','-DPC_JF_NT_TRACE=1','-fsanitize=address,undefined','-fno-omit-frame-pointer',
                '-I'+str(ROOT/'RuntimeDeviceProbe'),*extra,
                '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
                '-c',str(file),'-o',str(obj)],check=True,stdout=log,stderr=subprocess.STDOUT)
            objects.append(str(obj))
        subprocess.run(['swift','build','--jobs','2','--target','RuntimeCore'],check=True,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
        core=ROOT/'.build/x86_64-apple-macosx/debug'
        host=out/'MetalHostMain.swift'
        host.write_text('''import Foundation
@main struct MetalHostMain {
 static func main() throws {
  var r=try JitFreeWineMetalCheck.run(folder:URL(fileURLWithPath:CommandLine.arguments[1]),
      nlsFolder:URL(fileURLWithPath:CommandLine.arguments[2]),provider:pc_jf_metal_host_provider(),queueSubmission:CommandLine.arguments.contains("--queue"),libraryLoading:CommandLine.arguments.contains("--shader"),computePipelines:CommandLine.arguments.contains("--compute"))
  r["scope"]="MAC TEST: original AMD64 Wine/DXMT wrappers to public Metal enumeration"
  r["physicalIPhoneTested"]=false
  r["nativeProvider"]="Real public Foundation/Metal host adapter; iOS DXMT table not tested here"
  r["hostClockProvider"]="Real public Mach and realtime host clocks"
  try JSONSerialization.data(withJSONObject:r,options:[.prettyPrinted,.sortedKeys]).write(to:URL(fileURLWithPath:CommandLine.arguments[3]))
  print("Wine/DXMT real Metal enumeration passed: \\(r["passed"] ?? false)")
  if r["passed"] as? Bool != true { exit(1) }
 }
}
''')
        binary=out/'wine-metal-host'
        subprocess.run(['xcrun','swiftc','-target','x86_64-apple-macos14.8','-O','-sanitize=address','-D','PC_JIT_FREE_BRIDGE',
            '-Xcc','-DPC_JIT_FREE_BRIDGE=1','-import-objc-header',str(header),'-I',str(core/'Modules'),
            *[str(ROOT/'PCGameRuntime/App'/name) for name in ('JitFreeWineModuleCheck.swift','JitFreeWineProcessContext.swift','JitFreeWineMetalCheck.swift')],
            str(host),*objects,*sorted(str(p) for p in (core/'RuntimeCore.build').glob('*.o')),str(archive),
            '-framework','CoreGraphics','-framework','Foundation','-framework','Metal','-o',str(binary)],check=True,stdout=log,stderr=subprocess.STDOUT)
    result=subprocess.run([str(binary),str(fixtures),str(ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls'),
        str(out/('host-compute-result.json' if args.compute else 'host-shader-result.json' if args.shader else 'host-queue-result.json' if args.queue else 'host-result.json'))]+
        (['--compute'] if args.compute else ['--shader'] if args.shader else ['--queue'] if args.queue else []),capture_output=True,text=True,timeout=120)
    (out/('host-compute-execution.log' if args.compute else 'host-shader-execution.log' if args.shader else 'host-queue-execution.log' if args.queue else 'host-execution.log')).write_text(result.stdout+result.stderr)
    result_path=out/('host-compute-result.json' if args.compute else 'host-shader-result.json' if args.shader else 'host-queue-result.json' if args.queue else 'host-result.json')
    if result_path.exists():
        report=json.loads(result_path.read_text())
        report['cpuBackend']=args.backend;report['jitEnabled']=False
        report['fullWindowsIntegrationQualified']=False;report['standaloneGta60SecondsQualified']=False
        tracked=sources+[ROOT/'PCGameRuntime/App'/name for name in
            ('JitFreeWineModuleCheck.swift','JitFreeWineProcessContext.swift','JitFreeWineMetalCheck.swift')]
        tracked+=list((ROOT/'RuntimeDeviceProbe').glob('JitFree*Kernel.inc'))
        tracked+=list((ROOT/'RuntimeDeviceProbe').glob('JitFree*.h'))
        if args.backend=='blink':tracked+=[ROOT/'Tests/BlinkFloat80.h']
        report['sourceSHA256']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in tracked if p.is_relative_to(ROOT)}
        report['executableSHA256']=hashlib.sha256(binary.read_bytes()).hexdigest()
        report['cpuArchiveSHA256']=hashlib.sha256(archive.read_bytes()).hexdigest()
        result_path.write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps({key:report[key] for key in ('passed','cases','physicalIPhoneTested','gtaVTested')},indent=2))
    if result.returncode: raise SystemExit(result.stdout+result.stderr)

if __name__=='__main__': main()
