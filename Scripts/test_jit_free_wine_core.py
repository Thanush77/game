#!/usr/bin/env python3
"""Execute genuine Wine NTDLL through production Swift loading and TCI.

No phone, game or gameplay-backend changes. Native clock provider below is a
deterministic host fixture; the tested NTDLL exports execute from the real DLL.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'Reports/local/jit-free-wine-core-20261004')
    args=parser.parse_args(); out=args.output.resolve(); out.mkdir(parents=True,exist_ok=True)
    engine=ROOT/'ThirdParty/build/unicorn-tci-current-mac'
    assert '#define CONFIG_TCG_INTERPRETER 1' in (engine/'config-host.h').read_text()
    fixture=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-core'
    library=ROOT/'ThirdParty/build/wine-interpreter-x64/dlls/ntdll/x86_64-windows/ntdll.dll'
    expected='2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b'
    if hashlib.sha256(library.read_bytes()).hexdigest()!=expected:
        raise RuntimeError('Wine DLL changed; review it before staging')
    destination=fixture/'ntdll.dll'
    if destination.exists() and destination.read_bytes()!=library.read_bytes():
        raise RuntimeError('Preserve differing staged Wine DLL')
    if not destination.exists(): shutil.copy2(library,destination)
    shutil.copy2(ROOT/'ThirdParty/build/wine-interpreter-x64-src/COPYING.LIB',fixture/'WINE-COPYING.LIB')
    clock=out/'host-clock-fixture.c'
    clock.write_text('#include <stdint.h>\nint32_t NtQueryPerformanceCounter(int64_t *v,int64_t *f) { *v=12345; if(f)*f=10000000; return 0; }\nint32_t NtQuerySystemTime(int64_t *v) { *v=134039664000000000LL; return 0; }\n')
    objects=[]
    with (out/'build.log').open('w') as log:
        for source in [ROOT/'RuntimeDeviceProbe/JitFreeModuleBridge.c',
               ROOT/'RuntimeDeviceProbe/JitFreeMetalBridge.c',
                       ROOT/'RuntimeDeviceProbe/JitFreeGuestMemory.c',
                       ROOT/'RuntimeDeviceProbe/JitFreeProcessEnvironment.c',
                       ROOT/'RuntimeDeviceProbe/JitFreeFileSystem.c',
                       ROOT/'RuntimeDeviceProbe/JitFreePEImage.c',
                       ROOT/'RuntimeDeviceProbe/JitFreeWineBridge.c',
                       ROOT/'RuntimeDeviceProbe/JitFreeWineClockProvider.c',clock]:
            obj=out/(source.stem+'.o')
            subprocess.run(['xcrun','clang','-target','x86_64-apple-macos14.8','-std=c11','-Wall','-Wextra','-Werror',
                '-g','-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer',
                '-I'+str(ROOT/'RuntimeDeviceProbe'),
                '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
                '-c',str(source),'-o',str(obj)],stdout=log,stderr=subprocess.STDOUT,check=True)
            objects.append(str(obj))
        subprocess.run(['swift','build','--jobs','2','--target','RuntimeCore'],cwd=ROOT,
            stdout=log,stderr=subprocess.STDOUT,check=True)
        core=ROOT/'.build/x86_64-apple-macosx/debug'
        host=out/'WineCoreHostMain.swift'
        host.write_text('''import Foundation
@main struct WineCoreHostMain {
    static func main() throws {
        var report=try JitFreeWineCoreCheck.run(folder:URL(fileURLWithPath:CommandLine.arguments[1]))
        report["scope"]="MAC TEST — real Wine NTDLL through production loader and TCI"
        report["physicalIPhoneTested"]=false
        let data=try JSONSerialization.data(withJSONObject:report,options:[.prettyPrinted,.sortedKeys])
        try data.write(to:URL(fileURLWithPath:CommandLine.arguments[2]))
        print(String(data:data,encoding:.utf8)!)
        if report["passed"] as? Bool != true { exit(1) }
    }
}
''')
        binary=out/'wine-core-host'
        subprocess.run(['xcrun','swiftc','-target','x86_64-apple-macos14.8','-O','-sanitize=address',
            '-D','PC_JIT_FREE_BRIDGE','-Xcc','-DPC_JIT_FREE_BRIDGE=1',
            '-import-objc-header',str(ROOT/'RuntimeDeviceProbe/ExecutionProbe.h'),
            '-I',str(core/'Modules'),str(ROOT/'PCGameRuntime/App/JitFreeWineModuleCheck.swift'),
            str(ROOT/'PCGameRuntime/App/JitFreeWineCoreCheck.swift'),str(host),*objects,
            *sorted(str(p) for p in (core/'RuntimeCore.build').glob('*.o')),
            str(engine/'libunicorn.a'),'-framework','CoreGraphics','-o',str(binary)],
            stdout=log,stderr=subprocess.STDOUT,check=True)
    result=subprocess.run([str(binary),str(fixture),str(out/'host-result.json')],capture_output=True,text=True)
    (out/'execution.log').write_text(result.stdout+result.stderr)
    print(result.stdout+result.stderr)
    if result.returncode: raise SystemExit(result.returncode)


if __name__=='__main__': main()
