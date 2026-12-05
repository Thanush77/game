#!/usr/bin/env python3
"""Stage an original imported/relocated DLL workload, never a game patch."""
import hashlib, json, shutil, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
folder=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-threads'
assets=folder/'assets';assets.mkdir(parents=True,exist_ok=True)
tools=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin'
ntdll=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-process/ntdll.dll'
pin='2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b'
if hashlib.sha256(ntdll.read_bytes()).hexdigest()!=pin: raise RuntimeError('Review the changed Wine loader binary')
symbols=subprocess.check_output([str(tools/'llvm-nm'),'--defined-only',str(ntdll)],text=True)
for symbol in ('170035f20 t alloc_module','17009e420 d hash_table','17009e628 d node_kernel32','17009e640 d node_ntdll','170069a60 T version_init','17009cb80 D __wine_unix_call_dispatcher','17009e410 d tls_dirs','17009c2b8 d tls_module_count'):
    if symbol not in symbols: raise RuntimeError('Review changed Wine initialization metadata')
common=[str(tools/'x86_64-w64-mingw32-clang'),'-O2','-nostdlib','-Wl,--subsystem,windows','-Wl,--no-insert-timestamp']
subprocess.run(common+['-I'+str(ROOT/'ThirdParty/build/wine-interpreter-x64-src/include'),
    '-Wl,--entry,ThreadsMain','-Wl,--image-base,0x140000000',str(ROOT/'Tests/Fixtures/JitFreeWineThreads.c'),
    str(ROOT/'ThirdParty/build/wine-interpreter-x64/dlls/ntdll/x86_64-windows/libntdll.a'),'-lkernel32','-o',str(folder/'threads-main.exe')],check=True)
subprocess.run(common+['-shared','-Wl,--entry,ThreadImageDllMain','-Wl,--image-base,0x190000000',
    str(ROOT/'Tests/Fixtures/JitFreeThreadImageDLL.c'),'-lkernel32','-o',str(assets/'image.dll')],check=True)
subprocess.run(common+['-I'+str(ROOT/'ThirdParty/build/wine-interpreter-x64-src/include'),
    '-shared','-Wl,--entry,TLSDllMain','-Wl,--image-base,0x1a0000000',str(ROOT/'Tests/Fixtures/JitFreeDynamicTLS.c'),
    '-lkernel32','-o',str(assets/'thread-tls.dll')],check=True)
shutil.copy2(ROOT/'ThirdParty/build/wine-interpreter-x64-src/COPYING.LIB',folder/'WINE-COPYING.LIB')
hashes={name:hashlib.sha256((folder/name).read_bytes()).hexdigest() for name in ('threads-main.exe','assets/image.dll','assets/thread-tls.dll')}
report=dict(sha256=hashes,ntdllSHA256=pin,threadChecks=63,scope='Original Wine dynamic loader, worker threads and synchronization',gtaVTested=False)
(folder/'expected.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
