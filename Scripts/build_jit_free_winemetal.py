#!/usr/bin/env python3
"""Build original AMD64 DXMT wrappers and a client for the JIT-free bridge.

Does not replace ARM64EC gameplay DLLs, modify game files or drive a device.
The C-only DLL uses its genuine DllMain directly; no constructors are skipped.
"""
import argparse,hashlib,json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TC=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin'
DX=ROOT/'ThirdParty/downloads/madeira/research/dxmt'
WINE=ROOT/'ThirdParty/build/wine-interpreter-x64-src'
BUILD=ROOT/'ThirdParty/build/wine-interpreter-x64'

def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'Reports/local/jit-free-metal-20261004/fixtures')
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    wm=DX/'src/winemetal'
    sources=[wm/'main.c',wm/'winemetal_thunks.c',wm/'wmt_api_census.c']
    abi_headers=[wm/'winemetal_thunks.h',wm/'winemetal.h',wm/'wineunixlib.h',wm/'wmt_api_names.h']
    # This isolated C subset has no global constructors, CRT table or TLS.
    # Native Airconv shader conversion wrappers are not part of this fixture.
    common=[str(TC/'x86_64-w64-mingw32-clang'),'-O2','-std=gnu2x','-nostdlib','-DNDEBUG',
        '-D__WINE_PE_BUILD','-D__WINESRC__','-D_MSVCR_VER=140',
        '-I'+str(WINE/'include/msvcrt'),'-I'+str(WINE/'include'),'-I'+str(wm),'-include','stdarg.h',
        '-Wl,--subsystem,windows','-Wl,--no-insert-timestamp']
    ntdll=BUILD/'dlls/ntdll/x86_64-windows/libntdll.a'
    crt=BUILD/'libs/winecrt0/x86_64-windows/libwinecrt0.a'
    # Resolve the original wrappers against actual Wine UCRT exports, avoiding
    # the toolchain's api-ms forwarding DLLs or a substitute CRT implementation.
    exports=subprocess.check_output([str(TC/'llvm-readobj'),'--coff-exports',
        str(BUILD/'dlls/ucrtbase/x86_64-windows/ucrtbase.dll')],text=True)
    names=re.findall(r'^  Name: (.+)$',exports,re.M)
    if not names or any(not re.fullmatch(r'[A-Za-z_?@$][A-Za-z0-9_?@$]*',name) for name in names):
        raise RuntimeError('Unexpected Wine UCRT exports')
    definition=out/'ucrtbase.def'
    definition.write_text('LIBRARY ucrtbase.dll\nEXPORTS\n'+'\n'.join(names)+'\n')
    import_library=out/'libucrtbase-original.a'
    subprocess.run([str(TC/'llvm-dlltool'),'-m','i386:x86-64','-d',str(definition),'-l',str(import_library)],check=True)
    with (out/'build.log').open('w') as log:
        subprocess.run(common+['-shared','-Wl,--entry,DllMain','-Wl,--image-base,0x190000000',
            '-Wl,--out-implib,'+str(out/'libwinemetal.a'),*[str(p) for p in sources],
            str(crt),str(ntdll),'-lkernel32',str(import_library),'-o',str(out/'winemetal.dll')],
            stdout=log,stderr=subprocess.STDOUT,check=True)
        subprocess.run(common+['-Wl,--entry,MetalMain','-Wl,--image-base,0x140000000',
            str(ROOT/'Tests/Fixtures/JitFreeWineMetal.c'),str(out/'libwinemetal.a'),str(ntdll),
            '-lkernel32',str(TC.parent/'lib/clang/22/lib/windows/libclang_rt.builtins-x86_64.a'),
            '-o',str(out/'metal-main.exe')],stdout=log,stderr=subprocess.STDOUT,check=True)
        subprocess.run(common+['-DPC_JF_QUEUE_FIXTURE=1','-Wl,--entry,MetalQueueMain','-Wl,--image-base,0x140000000',
            str(ROOT/'Tests/Fixtures/JitFreeWineMetal.c'),str(out/'libwinemetal.a'),str(ntdll),
            '-lkernel32',str(TC.parent/'lib/clang/22/lib/windows/libclang_rt.builtins-x86_64.a'),
            '-o',str(out/'metal-queue.exe')],stdout=log,stderr=subprocess.STDOUT,check=True)
    for name in ('ntdll','kernelbase','kernel32','ucrtbase'):
        source=BUILD/f'dlls/{name}/x86_64-windows/{name}.dll'
        (out/(name+'.dll')).write_bytes(source.read_bytes())
    headers=subprocess.check_output([str(TC/'llvm-readobj'),'--coff-imports','--sections',str(out/'winemetal.dll')],text=True)
    (out/'winemetal-pe-audit.txt').write_text(headers)
    if 'api-ms-win-crt-' in headers or '\n    Name: .CRT' in headers or '\n    Name: .tls' in headers:
        raise RuntimeError('Unexpected CRT/TLS module; review original initialization')
    symbols=subprocess.check_output([str(TC/'llvm-nm'),'-n',str(out/'ntdll.dll')],text=True)
    expected_rvas={'version_init':0x69a60,'alloc_module':0x35f20,'hash_table':0x9e420,
        'node_kernel32':0x9e628,'node_ntdll':0x9e640,'__wine_unix_call_dispatcher':0x9cb80}
    found={name:int(address,16)-0x170000000 for address,_,name in
        re.findall(r'^([0-9a-fA-F]+) ([A-Za-z]) (\S+)$',symbols,re.M) if name in expected_rvas}
    if found!=expected_rvas: raise RuntimeError('Original NTDLL private ABI offsets changed; review checker before staging')
    report=dict(status='BUILT_NOT_EXECUTED',scope='Original Wine/DXMT device enumeration only',
        gtaVTested=False,physicalIPhoneTested=False,gameplayBuildChanged=False,
        entryPoint='Original DXMT C-only DllMain',
        wineCommit=subprocess.check_output(['git','-C',str(WINE),'rev-parse','HEAD'],text=True).strip(),
        dxmtCommit=subprocess.check_output(['git','-C',str(DX),'rev-parse','HEAD'],text=True).strip(),
        originalSources={str(p.relative_to(ROOT)):digest(p) for p in sources},
        abiHeaders={str(p.relative_to(ROOT)):digest(p) for p in abi_headers},
        clientSourceSHA256=digest(ROOT/'Tests/Fixtures/JitFreeWineMetal.c'),
        buildScriptSHA256=digest(Path(__file__)),
        compilerSHA256=digest(TC/'x86_64-w64-mingw32-clang'),
        ntdllPrivateSymbolRVAs=expected_rvas,
        binaries={name:digest(out/name) for name in ('ntdll.dll','kernelbase.dll','kernel32.dll','ucrtbase.dll','winemetal.dll','metal-main.exe','metal-queue.exe')})
    (out/'expected.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],binaries=list(report['binaries']))))
if __name__=='__main__':main()
