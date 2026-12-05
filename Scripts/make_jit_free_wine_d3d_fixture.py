#!/usr/bin/env python3
"""Stage original AMD64 DXMT and a Win64 loader/device diagnostic.

No game DLLs or the working renderer are replaced. Original Wine must load
the complete C++ DLLs and execute their actual CRT/DllMain/TLS paths.
"""
import argparse,hashlib,json,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--build-report',type=Path,default=ROOT/'Reports/local/dxmt-interpreter-x64-20261005/build.json')
parser.add_argument('--output',type=Path,default=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-d3d')
args=parser.parse_args();digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
report=json.loads(args.build_report.read_text())
if report['status']!='AMD64_PE_BUILT_NOT_EXECUTED':raise RuntimeError('Completed original AMD64 DXMT build required')
for group in ('sources','generatedInputs','wineInputs'):
    if any(digest(ROOT/p)!=sha for p,sha in report[group].items()):raise RuntimeError('Changed DXMT/Wine source or input')
for entry in report['binaries']:
    if digest(ROOT/entry['path'])!=entry['sha256']:raise RuntimeError('Changed original DXMT binary')
window=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-window'
expected=json.loads((window/'expected.json').read_text())
if any(digest(window/p)!=sha for p,sha in expected['sha256'].items()):raise RuntimeError('Changed original Wine USER closure')
out=args.output.resolve();system=out/'windows/system32';system.mkdir(parents=True,exist_ok=True)
source=ROOT/'Tests/Fixtures/JitFreeWineD3DProcess.c'
compiler=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
subprocess.run([str(compiler),'-O2','-Wall','-Wextra','-Werror','-nostdlib',
    '-Wl,--entry,D3DProcessMain','-Wl,--image-base,0x140000000','-Wl,--no-insert-timestamp',
    str(source),'-lkernel32','-o',str(out/'d3d-main.exe')],check=True)
for path in (window/'windows/system32').glob('*.dll'):shutil.copy2(path,system/path.name)
for entry in report['binaries']:
    path=ROOT/entry['path'];shutil.copy2(path,system/path.name)
for name in ('apiset.bin','WINE-COPYING.LIB'):shutil.copy2(window/name,out/name)
shutil.copy2(ROOT/'ThirdParty/downloads/madeira/research/dxmt/COPYING.GPL-3.0',out/'DXMT-COPYING.GPL-3.0')
paths=[out/'d3d-main.exe',out/'apiset.bin',out/'WINE-COPYING.LIB',out/'DXMT-COPYING.GPL-3.0',*system.glob('*.dll')]
result=dict(scope='Original AMD64 Wine/DXMT DLL load and device diagnostic; no pixels/GTA qualification',
    sourceSHA256=digest(source),scriptSHA256=digest(Path(__file__)),compilerSHA256=digest(compiler),
    dxmtBuildReportSHA256=digest(args.build_report),originalWineFixtureSHA256=digest(window/'expected.json'),
    sha256={str(p.relative_to(out)):digest(p) for p in paths},diagnosticOnly=True,
    fullDirect3DQualified=False,physicalIPhoneTested=False,gtaVTested=False,
    stages={'1':'Load original dxgi.dll/CRT','2':'Load original d3d11.dll/CRT','3':'Create real DXGI factory',
            '4':'Create real D3D11 device at level10.0','5':'release/shutdown'},
    success=dict(returnValue=0,D3DProcessChecks=31,D3DProcessStage=5))
(out/'expected.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(dict(status='STAGED_NOT_EXECUTED',files=len(paths),noGameFilesChanged=True)))
