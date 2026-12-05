#!/usr/bin/env python3
"""Run the production JIT-free Wine process checker on the Mac, not GTA."""
import argparse
import json
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'Reports/local/jit-free-process-20261004')
    parser.add_argument('--files',action='store_true',help='Run the original Win32 file workload with a read-only local root.')
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    engine=ROOT/'ThirdParty/build/unicorn-tci-current-mac'
    assert '#define CONFIG_TCG_INTERPRETER 1' in (engine/'config-host.h').read_text()
    clock=out/'host-clock-fixture.c'
    clock.write_text('#include <stdint.h>\nint32_t NtQueryPerformanceCounter(int64_t *v,int64_t *f){*v=12345;if(f)*f=10000000;return 0;}\nint32_t NtQuerySystemTime(int64_t *v){*v=134039664000000000LL;return 0;}\n')
    objects=[]
    with (out/'host-build.log').open('w') as log:
        for source in [ROOT/'RuntimeDeviceProbe'/name for name in (
            'JitFreeModuleBridge.c','JitFreeMetalBridge.c','JitFreeGuestMemory.c','JitFreeProcessEnvironment.c','JitFreeFileSystem.c','JitFreePEImage.c',
            'JitFreeWineBridge.c','JitFreeWineClockProvider.c')]+[clock]:
            obj=out/(source.stem+'.o')
            subprocess.run(['xcrun','clang','-target','x86_64-apple-macos14.8','-std=c11',
                '-Wall','-Wextra','-Werror','-g','-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer',
                *(['-DPC_JF_FILE_TRACE=1'] if args.files else []),
                '-I'+str(ROOT/'RuntimeDeviceProbe'),
                '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
                '-c',str(source),'-o',str(obj)],stdout=log,stderr=subprocess.STDOUT,check=True)
            objects.append(str(obj))
        subprocess.run(['swift','build','--jobs','2','--target','RuntimeCore'],cwd=ROOT,
                       stdout=log,stderr=subprocess.STDOUT,check=True)
        core=ROOT/'.build/x86_64-apple-macosx/debug'
        host=out/'WineProcessHostMain.swift'
        host.write_text('''import Foundation
@main struct WineProcessHostMain {
 static func main() throws {
  var report=try JitFreeWineProcessCheck.run(folder:URL(fileURLWithPath:CommandLine.arguments[1]),nlsFolder:URL(fileURLWithPath:CommandLine.arguments[2]))
  report["scope"]="MAC TEST — original Windows client through real Wine DLL startup and TCI"
  report["physicalIPhoneTested"]=false
  report["hostClockProvider"]="deterministic host fixture only"
  let data=try JSONSerialization.data(withJSONObject:report,options:[.prettyPrinted,.sortedKeys])
  try data.write(to:URL(fileURLWithPath:CommandLine.arguments[3]))
  print(String(data:data,encoding:.utf8)!)
  if report["passed"] as? Bool != true { exit(1) }
 }
}
''')
        if args.files:
            host.write_text(host.read_text().replace('JitFreeWineProcessCheck.run(folder:URL(fileURLWithPath:CommandLine.arguments[1]),nlsFolder:',
                'JitFreeWineFileCheck.run(folder:URL(fileURLWithPath:CommandLine.arguments[4]),dllFolder:URL(fileURLWithPath:CommandLine.arguments[1]),nlsFolder:'))
        binary=out/'wine-process-host'
        subprocess.run(['xcrun','swiftc','-target','x86_64-apple-macos14.8','-O','-sanitize=address',
            '-D','PC_JIT_FREE_BRIDGE','-Xcc','-DPC_JIT_FREE_BRIDGE=1','-import-objc-header',
            str(ROOT/'RuntimeDeviceProbe/ExecutionProbe.h'),'-I',str(core/'Modules'),
            *[str(ROOT/'PCGameRuntime/App'/name) for name in ('JitFreeWineModuleCheck.swift',
                'JitFreeWineProcessContext.swift','JitFreeWineProcessCheck.swift','JitFreeWineFileCheck.swift')],str(host),*objects,
            *sorted(str(p) for p in (core/'RuntimeCore.build').glob('*.o')),
            str(engine/'libunicorn.a'),'-framework','CoreGraphics','-o',str(binary)],
            stdout=log,stderr=subprocess.STDOUT,check=True)
    result=subprocess.run([str(binary),str(ROOT/'PCGameRuntime/Fixtures/jit-free-wine-process'),
        str(ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls'),str(out/'host-result.json'),
        str(ROOT/'PCGameRuntime/Fixtures/jit-free-wine-files')],capture_output=True,text=True)
    (out/'host-execution.log').write_text(result.stdout+result.stderr)
    if result.returncode: raise SystemExit(result.stdout+result.stderr)
    report=json.loads((out/'host-result.json').read_text())
    print(json.dumps(dict(passed=report['passed'],cases=len(report['cases']),
        milliseconds=[round(c['prepareAndRunMilliseconds'],2) for c in report['cases']],
        unsupportedNTCalls=[c['ntUnimplementedCalls'] for c in report['cases']],
        physicalIPhoneTested=False,gtaVTested=False),indent=2))


if __name__=='__main__': main()
