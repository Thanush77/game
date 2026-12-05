#!/usr/bin/env python3
"""Build an original Win32 read/seek/error workload; no game files involved."""
import hashlib
import json
import subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
folder=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-files'
folder.mkdir(exist_ok=True)
tools=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin'
ntdll=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-process/ntdll.dll'
if hashlib.sha256(ntdll.read_bytes()).hexdigest()!='2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b':
    raise RuntimeError('Review changed Wine initialization metadata')
symbols=subprocess.check_output([str(tools/'llvm-nm'),'--defined-only',str(ntdll)],text=True)
if '170069a60 T version_init' not in symbols: raise RuntimeError('Review changed Wine version_init entry')
subprocess.run([str(tools/'x86_64-w64-mingw32-clang'),'-O2','-nostdlib',
    '-I'+str(ROOT/'ThirdParty/build/wine-interpreter-x64-src/include'),
    '-Wl,--entry,FileMain','-Wl,--image-base,0x140000000','-Wl,--subsystem,windows','-Wl,--no-insert-timestamp',
    str(ROOT/'Tests/Fixtures/JitFreeWineFiles.c'),
    str(ROOT/'ThirdParty/build/wine-interpreter-x64/dlls/ntdll/x86_64-windows/libntdll.a'),
    '-lkernel32','-o',str(folder/'file-main.exe')],check=True)
assets=folder/'assets';assets.mkdir(exist_ok=True)
subprocess.run([str(tools/'x86_64-w64-mingw32-clang'),'-O2','-nostdlib','-shared',
    '-Wl,--entry,ImageDllMain','-Wl,--image-base,0x190000000','-Wl,--subsystem,windows','-Wl,--no-insert-timestamp',
    str(ROOT/'Tests/Fixtures/JitFreeImageDLL.c'),'-o',str(assets/'image.dll')],check=True)
for name in ['sample.bin','旅行🎮.bin']:
    (assets/name).write_bytes(b'123456789')
report=dict(sha256={str(p.relative_to(folder)):hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in folder.rglob('*') if p.is_file() and p.name!='expected.json'},
            expectedFileChecks=63,expectedSectionChecks=255,expectedImageChecks=511,gtaVTested=False)
report['wineInternalInitialization']={'version_init':{'rva':0x69a60,'ntdllSHA256':hashlib.sha256(ntdll.read_bytes()).hexdigest()}}
(folder/'expected.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
print(json.dumps(report,indent=2,ensure_ascii=False))
