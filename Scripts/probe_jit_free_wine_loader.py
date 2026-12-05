#!/usr/bin/env python3
"""Probe the genuine Wine dynamic loader on the Mac; preserve failure evidence.

Does not drive the iPhone, replace bundled fixtures or modify game files.
"""
from pathlib import Path
import argparse, hashlib, json, subprocess

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,default=ROOT/'Reports/local/jit-free-loader-20261004')
parser.add_argument('--imported-image',action='store_true',help='Use an original DLL which calls genuine kernel32 heap/process APIs.')
parser.add_argument('--relocate-image',action='store_true',help='Reserve the DLL preferred address so Wine must relocate it.')
parser.add_argument('--production-checker',action='store_true',help='Run the app checker and its pinned imported DLL fixture.')
args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
if args.production_checker: args.imported_image=True;args.relocate_image=True
fixtures=out/'fixtures';fixtures.mkdir(exist_ok=True)
tools=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin'
subprocess.run([str(tools/'x86_64-w64-mingw32-clang'),'-O2','-nostdlib',
    '-I'+str(ROOT/'ThirdParty/build/wine-interpreter-x64-src/include'),
    '-Wl,--entry,LoaderMain','-Wl,--image-base,0x140000000','-Wl,--subsystem,windows','-Wl,--no-insert-timestamp',
    str(ROOT/'Tests/Fixtures/JitFreeWineLoader.c'),
    str(ROOT/'ThirdParty/build/wine-interpreter-x64/dlls/ntdll/x86_64-windows/libntdll.a'),
    '-lkernel32','-o',str(fixtures/'loader-main.exe')],check=True)
source=(ROOT/'PCGameRuntime/App/JitFreeWineFileCheck.swift').read_text()
source=source.replace('enum JitFreeWineFileCheck','enum JitFreeWineLoaderCheck')
source=source.replace('file-main.exe','loader-main.exe').replace('jit-free-wine-files','fixtures')
original='3a34f7bb6a01059b161ff7bf78856cc11d6d7be384364beafe7d18c2512025ee'
source=source.replace(original,hashlib.sha256((fixtures/'loader-main.exe').read_bytes()).hexdigest())
# Use a separate original client with the original image fixture; the mapped
# DLL is deliberately not a statically prelinked dependency.
assets=fixtures/'assets';assets.mkdir(exist_ok=True)
for name in ('image.dll','sample.bin','旅行🎮.bin'):
    (assets/name).write_bytes((ROOT/'PCGameRuntime/Fixtures/jit-free-wine-files/assets'/name).read_bytes())
if args.imported_image:
    subprocess.run([str(tools/'x86_64-w64-mingw32-clang'),'-O2','-nostdlib','-shared',
        '-Wl,--entry,ImageDllMain','-Wl,--image-base,0x190000000','-Wl,--subsystem,windows','-Wl,--no-insert-timestamp',
        str(ROOT/'Tests/Fixtures/JitFreeLoaderImageDLL.c'),'-lkernel32','-o',str(assets/'image.dll')],check=True)
source=source.replace('8dad6ec811fc8771d0ef7272a38e8667eb218d66b7dc111c3a6163f65bb094af',hashlib.sha256((assets/'image.dll').read_bytes()).hexdigest())
source=source.replace('        let expectedImageSize=try PEInspector.inspect(data:Data(contentsOf:folder.appendingPathComponent("assets/image.dll"))).imageSize\n','')
source=source.replace('exportRVA("FileChecks")','exportRVA("LoaderChecks")')
source=source.replace('exportRVA("SectionChecks")','exportRVA("LoaderChecks")')
source=source.replace('exportRVA("ImageChecks")','exportRVA("LoaderChecks")')
source=source.replace('exportRVA("ImageMappedSize")','exportRVA("LoaderError")')
initialization='''            let internalSymbols:[String:UInt64]=["WineAllocateModule":0x35f20,"WineModuleHash":0x9e420,"WineKernel32Node":0x9e628,"WineNtdllNode":0x9e640]
            for (name,rva) in internalSymbols {
                buffers[process.mainIndex].image.storeBytes(of:(process.modules[0].image.loadBase+rva).littleEndian,toByteOffset:Int(try exportRVA(name)),as:UInt64.self)
            }
'''
if args.relocate_image:
    initialization+='''            buffers[process.mainIndex].image.storeBytes(of:UInt32(1).littleEndian,toByteOffset:Int(try exportRVA("LoaderForceRelocation")),as:UInt32.self)
'''
source=source.replace('            context.config.bootstrap_entry=',initialization+'            context.config.bootstrap_entry=')
# Refuse stale/private addresses: both symbol positions and the complete DLL
# hash must remain those reviewed in this exact source build.
symbols=subprocess.check_output([str(tools/'llvm-nm'),'--defined-only',str(ROOT/'PCGameRuntime/Fixtures/jit-free-wine-process/ntdll.dll')],text=True)
for item in ('170035f20 t alloc_module','17009e420 d hash_table','17009e628 d node_kernel32','17009e640 d node_ntdll'):
    if item not in symbols: raise RuntimeError('Wine loader initialization metadata changed')
start=source.index('            let passed=')
end=source.index('            cases.append',start)
source=source[:start]+'''            let passed=result.status==0 && result.engine_error==0 && result.returned==1 && result.return_value==0 && checks==15 && result.outstanding_section_views==0
'''+source[end:]
checker=out/'JitFreeWineLoaderCheck.swift';checker.write_text(source)
if args.production_checker: checker=ROOT/'PCGameRuntime/App/JitFreeWineLoaderCheck.swift'
engine=ROOT/'ThirdParty/build/unicorn-tci-current-mac';objects=[]
clock=out/'host-clock.c'
clock.write_text('#include <stdint.h>\nint32_t NtQueryPerformanceCounter(int64_t*v,int64_t*f){*v=12345;if(f)*f=10000000;return 0;}\nint32_t NtQuerySystemTime(int64_t*v){*v=134039664000000000LL;return 0;}\n')
with (out/'host-build.log').open('w') as log:
    for file in [ROOT/'RuntimeDeviceProbe'/name for name in ('JitFreeModuleBridge.c','JitFreeMetalBridge.c','JitFreeGuestMemory.c','JitFreeProcessEnvironment.c','JitFreeFileSystem.c','JitFreePEImage.c','JitFreeWineBridge.c','JitFreeWineClockProvider.c')]+[clock]:
        obj=out/(file.stem+'.o')
        subprocess.run(['xcrun','clang','-target','x86_64-apple-macos14.8','-std=c11','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-DPC_JF_FILE_TRACE=1',
            '-I'+str(ROOT/'RuntimeDeviceProbe'),'-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),'-c',str(file),'-o',str(obj)],check=True,stdout=log,stderr=subprocess.STDOUT)
        objects.append(str(obj))
    subprocess.run(['swift','build','--jobs','2','--target','RuntimeCore'],check=True,stdout=log,stderr=subprocess.STDOUT,cwd=ROOT)
    core=ROOT/'.build/x86_64-apple-macosx/debug'
    host=out/'LoaderHostMain.swift'
    host.write_text('''import Foundation
@main struct LoaderHostMain {
 static func main() throws {
  var r=try JitFreeWineLoaderCheck.run(folder:URL(fileURLWithPath:CommandLine.arguments[1]),dllFolder:URL(fileURLWithPath:CommandLine.arguments[2]),nlsFolder:URL(fileURLWithPath:CommandLine.arguments[3]))
  r["scope"]="MAC LOADER PROBE — not GTA startup"
  r["physicalIPhoneTested"]=false
  try JSONSerialization.data(withJSONObject:r,options:[.prettyPrinted,.sortedKeys]).write(to:URL(fileURLWithPath:CommandLine.arguments[4]))
  print("Actual Wine dynamic loader passed: \\(r["passed"] ?? false)")
 }
}
''')
    binary=out/'loader-host'
    subprocess.run(['xcrun','swiftc','-target','x86_64-apple-macos14.8','-O','-sanitize=address','-D','PC_JIT_FREE_BRIDGE','-Xcc','-DPC_JIT_FREE_BRIDGE=1','-import-objc-header',str(ROOT/'RuntimeDeviceProbe/ExecutionProbe.h'),'-I',str(core/'Modules'),
        *[str(ROOT/'PCGameRuntime/App'/name) for name in ('JitFreeWineModuleCheck.swift','JitFreeWineProcessContext.swift','JitFreeWineProcessCheck.swift')],str(checker),str(host),*objects,*sorted(str(p) for p in (core/'RuntimeCore.build').glob('*.o')),str(engine/'libunicorn.a'),'-framework','CoreGraphics','-o',str(binary)],check=True,stdout=log,stderr=subprocess.STDOUT)
result=subprocess.run([str(binary),str(fixtures),str(ROOT/'PCGameRuntime/Fixtures/jit-free-wine-process'),str(ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls'),str(out/'host-result.json')],capture_output=True,text=True)
(out/'host-execution.log').write_text(result.stdout+result.stderr)
if result.returncode: raise SystemExit(result.stdout+result.stderr)
report=json.loads((out/'host-result.json').read_text())
print(json.dumps(dict(passed=report['passed'],cases=[{k:c[k] for k in ('mainLoadBase','adapterStatus','engineError','returnValue','faultInstructionPointer','faultAddress','lastNtSyscall','lastNtStatus','ntUnimplementedCalls')} for c in report['cases']],physicalIPhoneTested=False,gtaVTested=False),indent=2))
