#!/usr/bin/env python3
"""Build platform-specific shader clients of original AMD64 Wine/DXMT.

Only isolated fixtures are produced. Existing gameplay/runtime files are not
changed, and an iOS library is never substituted as a successful Mac library.
"""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TC=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin'
WINE=ROOT/'ThirdParty/build/wine-interpreter-x64-src'
BUILD=ROOT/'ThirdParty/build/wine-interpreter-x64'
WM=ROOT/'ThirdParty/downloads/madeira/research/dxmt/src/winemetal'
ORIGINAL=ROOT/'Reports/local/jit-free-metal-20261004/fixtures'
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--compute',action='store_true',help='Separate original-wrapper compute-pipeline lifetime fixture; no dispatch.')
    args=parser.parse_args()
    out=(args.output or ROOT/('Reports/local/jit-free-compute-20261005/fixtures' if args.compute else
                            'Reports/local/jit-free-shaders-20261005/fixtures')).resolve()
    out.mkdir(parents=True,exist_ok=True)
    main_name='metal-compute.exe' if args.compute else 'metal-shader.exe'
    expected=json.loads((ORIGINAL/'expected.json').read_text())
    files=('ntdll.dll','kernelbase.dll','kernel32.dll','ucrtbase.dll','winemetal.dll')
    if any(digest(ORIGINAL/p)!=expected['binaries'][p] for p in files):raise RuntimeError('Original Wine fixture changed')
    source=out/'shader.metal'
    source.write_text('#include <metal_stdlib>\nusing namespace metal;\nkernel void independentAdd(device uint *values [[buffer(0)]], uint index [[thread_position_in_grid]]) { values[index]+=7; }\n')
    for platform,sdk,target in [('ios','iphoneos','air64-apple-ios18.0'),('mac','macosx','air64-apple-macos14.0')]:
        folder=out/platform;folder.mkdir(exist_ok=True)
        air=folder/'shader.air';library=folder/'shader.metallib';header=folder/'fixture_shader.h'
        with (folder/'build.log').open('w') as log:
            standard='ios-metal2.3' if platform=='ios' else 'macos-metal2.3'
            subprocess.run(['xcrun','-sdk',sdk,'metal','-std='+standard,'--target='+target,'-c',str(source),'-o',str(air)],check=True,stdout=log,stderr=subprocess.STDOUT)
            subprocess.run(['xcrun','-sdk',sdk,'metallib',str(air),'-o',str(library)],check=True,stdout=log,stderr=subprocess.STDOUT)
            header.write_text('static const unsigned char shader_bytes[]={'+','.join(str(b) for b in library.read_bytes())+'};\n')
            subprocess.run([str(TC/'x86_64-w64-mingw32-clang'),'-O2','-std=gnu2x','-nostdlib','-DNDEBUG',
                '-D__WINE_PE_BUILD','-D__WINESRC__','-D_MSVCR_VER=140',
                *(['-DPC_JF_COMPUTE_PIPELINE_TEST=1'] if args.compute else []),
                '-I'+str(WINE/'include/msvcrt'),'-I'+str(WINE/'include'),'-I'+str(WM),'-I'+str(folder),'-include','stdarg.h',
                '-Wl,--subsystem,windows','-Wl,--no-insert-timestamp','-Wl,--entry,MetalShaderMain','-Wl,--image-base,0x140000000',
                str(ROOT/'Tests/Fixtures/JitFreeWineShader.c'),str(ORIGINAL/'libwinemetal.a'),
                str(BUILD/'dlls/ntdll/x86_64-windows/libntdll.a'),'-lkernel32',
                str(TC.parent/'lib/clang/22/lib/windows/libclang_rt.builtins-x86_64.a'),'-o',str(folder/main_name)],
                check=True,stdout=log,stderr=subprocess.STDOUT)
        for name in files:(folder/name).write_bytes((ORIGINAL/name).read_bytes())
        record=dict(status='BUILT_NOT_EXECUTED',scope='Original AMD64 Wine/DXMT to genuine '+platform+' Metal library',
            gtaVTested=False,physicalIPhoneTested=False,cpuExecutableAllocationRequested=False,
            metalPlatform=platform,metalTarget=target,
            computePipelineFixture=args.compute,gpuDispatchTested=False,
            binaries={n:digest(folder/n) for n in (*files,main_name)},
            sourceSHA256={str(p.relative_to(ROOT)):digest(p) for p in (Path(__file__),ROOT/'Tests/Fixtures/JitFreeWineShader.c',ROOT/'Tests/Fixtures/JitFreeWineMetal.c',source)},
            metalLibrarySHA256=digest(library),metalLibraryBytes=library.stat().st_size)
        (folder/'expected.json').write_text(json.dumps(record,indent=2)+'\n')
        print(json.dumps(dict(platform=platform,mainName=main_name,mainSHA256=record['binaries'][main_name],libraryBytes=record['metalLibraryBytes'])))
if __name__=='__main__':main()
