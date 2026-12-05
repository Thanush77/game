#!/usr/bin/env python3
"""Build an ordinary authored Win64 program for the original Wine loader."""
from pathlib import Path
import hashlib,json,shutil,struct,subprocess
ROOT=Path(__file__).resolve().parents[1]
folder=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-fresh'
system=folder/'windows/system32';system.mkdir(parents=True,exist_ok=True)
tools=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin'
build=ROOT/'ThirdParty/build/wine-fresh-fixture';build.mkdir(parents=True,exist_ok=True)
# This import library names the real Windows contract. Wine must resolve it
# through its original namespace; the fixture has no replacement Heap APIs.
contract='api-ms-win-core-heap-l1-1-0'
definition=build/'heap.def'
definition.write_text('LIBRARY '+contract+'.dll\nEXPORTS\nGetProcessHeap\nHeapAlloc\nHeapFree\n')
library=build/'heap-contract.a'
subprocess.run([str(tools/'llvm-dlltool'),'-m','i386:x86-64','-d',str(definition),'-l',str(library)],check=True)
subprocess.run([str(tools/'x86_64-w64-mingw32-clang'),'-O2','-nostdlib',
    '-I'+str(ROOT/'ThirdParty/build/wine-interpreter-x64-src/include'),
    '-Wl,--subsystem,windows','-Wl,--entry,FreshProcessMain','-Wl,--image-base,0x140000000','-Wl,--no-insert-timestamp',
    str(ROOT/'Tests/Fixtures/JitFreeWineFreshProcess.c'),
    str(ROOT/'ThirdParty/build/wine-interpreter-x64/dlls/ntdll/x86_64-windows/libntdll.a'),
    str(library),'-lkernel32','-o',str(folder/'fresh-main.exe')],check=True)
for name,extra in [('fresh-exit.exe',[]),('fresh-nt-exit.exe',['-DPC_DIRECT_NT_EXIT=1'])]:
    subprocess.run([str(tools/'x86_64-w64-mingw32-clang'),'-O2','-nostdlib',*extra,
        '-I'+str(ROOT/'ThirdParty/build/wine-interpreter-x64-src/include'),
        '-Wl,--subsystem,windows','-Wl,--entry,FreshProcessMain','-Wl,--image-base,0x140000000','-Wl,--no-insert-timestamp',
        str(ROOT/'Tests/Fixtures/JitFreeWineExitProcess.c'),
        str(ROOT/'ThirdParty/build/wine-interpreter-x64/dlls/ntdll/x86_64-windows/libntdll.a'),
        '-lkernel32','-o',str(folder/name)],check=True)
schema_source=ROOT/'ThirdParty/downloads/madeira/app/Madeira/arm64ec-windows/apisetschema.dll'
schema_pin='515f37514dd996b39deb86393ea5fd0c93bcf411e7d591351cc448d6221334b4'
data=schema_source.read_bytes()
if hashlib.sha256(data).hexdigest()!=schema_pin:raise RuntimeError('Original API-set module changed')
pe=struct.unpack_from('<I',data,60)[0]
sections=struct.unpack_from('<H',data,pe+6)[0];optional=struct.unpack_from('<H',data,pe+20)[0]
schema=None
for index in range(sections):
    offset=pe+24+optional+index*40
    if data[offset:offset+8].rstrip(b'\0')!=b'.apiset':continue
    virtual_size,_,raw_size,raw_offset=struct.unpack_from('<IIII',data,offset+8)
    payload=data[raw_offset:raw_offset+min(virtual_size,raw_size)]
    if len(payload)<28:raise RuntimeError('Truncated original API-set section')
    size=struct.unpack_from('<I',payload,4)[0]
    if size<28 or size>len(payload) or schema is not None:raise RuntimeError('Invalid original API-set namespace')
    schema=payload[:size]
if schema is None:raise RuntimeError('Original API-set namespace missing')
# The namespace contains offsets and UTF-16 names only. No ARM64EC code or
# loader instructions are used by the AMD64 runtime.
(folder/'apiset.bin').write_bytes(schema)
(folder/'fixture-data.txt').write_text('Wine original file access\n')
pins={
    'ntdll.dll':'2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b',
    'kernelbase.dll':'acb4bdc3f3c66c1649499d266aab0999feb90c19bc0b828287815d5bceebc129',
    'kernel32.dll':'9945c365c703447cc283dc35afe9ae16bec80d67862f1368c984282e664519b5'}
for name,pin in pins.items():
    source=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-process'/name
    if hashlib.sha256(source.read_bytes()).hexdigest()!=pin:raise RuntimeError('Wine binary changed: '+name)
    shutil.copy2(source,system/name)
shutil.copy2(ROOT/'ThirdParty/build/wine-interpreter-x64-src/COPYING.LIB',folder/'WINE-COPYING.LIB')
report=dict(scope='Ordinary authored Win64 executable; original Wine owns startup',
    sha256={str(file.relative_to(folder)):hashlib.sha256(file.read_bytes()).hexdigest()
        for file in [folder/'fresh-main.exe',folder/'fresh-exit.exe',folder/'fresh-nt-exit.exe',folder/'apiset.bin',folder/'fixture-data.txt',*(system/name for name in pins)]},
    apiSetDataSource=dict(path=str(schema_source.relative_to(ROOT)),sha256=schema_pin,dataOnly=True),gtaVTested=False)
(folder/'expected.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
