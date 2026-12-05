#!/usr/bin/env python3
"""Compile our original Windows process/NLS/heap workload; no game changes."""
import hashlib
import json
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    folder=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-process'
    folder.mkdir(exist_ok=True)
    toolchain=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin'
    dllroot=ROOT/'ThirdParty/build/wine-interpreter-x64/dlls'
    command=[str(toolchain/'x86_64-w64-mingw32-clang'),'-O2',
        '-I'+str(ROOT/'ThirdParty/build/wine-interpreter-x64-src/include'),'-nostdlib',
        '-Wl,--entry,ProcessMain','-Wl,--image-base,0x140000000','-Wl,--subsystem,windows',
        '-Wl,--no-insert-timestamp',str(ROOT/'Tests/Fixtures/JitFreeWineProcess.c'),
        str(dllroot/'ntdll/x86_64-windows/libntdll.a'),'-lkernel32','-o',str(folder/'process-main.exe')]
    subprocess.run(command,check=True)
    pins={'ntdll':'2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b',
          'kernelbase':'acb4bdc3f3c66c1649499d266aab0999feb90c19bc0b828287815d5bceebc129',
          'kernel32':'9945c365c703447cc283dc35afe9ae16bec80d67862f1368c984282e664519b5'}
    for name,pin in pins.items():
        data=(dllroot/f'{name}/x86_64-windows/{name}.dll').read_bytes()
        if hashlib.sha256(data).hexdigest()!=pin: raise RuntimeError('Review changed Wine DLL: '+name)
        target=folder/(name+'.dll')
        if target.exists() and target.read_bytes()!=data: raise RuntimeError('Preserve differing staged DLL: '+name)
        target.write_bytes(data)
    (folder/'WINE-COPYING.LIB').write_bytes((ROOT/'ThirdParty/build/wine-interpreter-x64-src/COPYING.LIB').read_bytes())
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.glob('*') if p.suffix in ('.exe','.dll')}
    report=dict(scope='Original Windows process/NLS/heap workload only',sha256=hashes,
                expectedProcessChecks=31,gtaVTested=False)
    (folder/'expected.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__': main()
