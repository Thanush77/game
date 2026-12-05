#!/usr/bin/env python3
"""Build an ordinary Win64 render-clear process, preserving original DLLs."""
from pathlib import Path
import hashlib,json,shutil,subprocess
ROOT=Path(__file__).resolve().parents[1]
folder=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-render'
system=folder/'windows/system32';system.mkdir(parents=True,exist_ok=True)
tools=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin'
wine=ROOT/'ThirdParty/build/wine-interpreter-x64'
include=ROOT/'ThirdParty/build/wine-interpreter-x64-src/include'
wm=ROOT/'ThirdParty/downloads/madeira/research/dxmt/src/winemetal'
metal=ROOT/'Reports/local/jit-free-metal-20261004/fixtures'
fresh=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-fresh'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
pins={'ntdll.dll':'2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b',
    'kernelbase.dll':'acb4bdc3f3c66c1649499d266aab0999feb90c19bc0b828287815d5bceebc129',
    'kernel32.dll':'9945c365c703447cc283dc35afe9ae16bec80d67862f1368c984282e664519b5',
    'ucrtbase.dll':'045b3fb34e8293e40b9dc7dcd48c39cfebfb52345c0bb98239085fa97598aa52',
    'winemetal.dll':'57ad153bddba19a7afbcafb3ae0771db6266876fa72e9182c35d2873036cf2f1'}
for name,pin in pins.items():
    source=metal/name
    if sha(source)!=pin:raise RuntimeError('Original reviewed DLL changed: '+name)
    shutil.copy2(source,system/name)
schema=fresh/'apiset.bin'
if sha(schema)!='bb69d005b4f071f78fe70e218591f8682ba4ea7ee659b1d3bf69acebdaf877b9':
    raise RuntimeError('Original API-set data changed')
shutil.copy2(schema,folder/'apiset.bin')
subprocess.run([str(tools/'x86_64-w64-mingw32-clang'),'-O2','-std=gnu2x','-nostdlib',
    '-D__WINE_PE_BUILD','-D__WINESRC__','-D_MSVCR_VER=140','-I'+str(include/'msvcrt'),
    '-I'+str(include),'-I'+str(wm),'-include','stdarg.h',
    '-Wl,--subsystem,windows','-Wl,--entry,FreshProcessMain','-Wl,--image-base,0x140000000','-Wl,--no-insert-timestamp',
    str(ROOT/'Tests/Fixtures/JitFreeWineRenderProcess.c'),str(metal/'libwinemetal.a'),
    str(wine/'dlls/ntdll/x86_64-windows/libntdll.a'),'-lkernel32',
    '-o',str(folder/'render-main.exe')],check=True)
shutil.copy2(include.parent/'COPYING.LIB',folder/'WINE-COPYING.LIB')
report=dict(scope='Normal original Wine loader to original AMD64 DXMT wrappers; clear only',
    gtaVTested=False,physicalIPhoneTested=False,gameplayBuildChanged=False,
    sha256={str(p.relative_to(folder)):sha(p) for p in [folder/'render-main.exe',folder/'apiset.bin',*(system/name for name in pins)]},
    sourceSHA256={str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),ROOT/'Tests/Fixtures/JitFreeWineRenderProcess.c',wm/'winemetal.h']})
(folder/'expected.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
