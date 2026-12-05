#!/usr/bin/env python3
"""Build isolated original AMD64 DXMT PE DLLs for the interpreted Wine path.

Uses the reviewed DXMT tree without changing the working ARM64EC build. Only
the authored build recipe selects its existing iOS/headless WSI configuration.
These DLLs still require the complete checked native Metal/Airconv bridge;
successful compilation is not a rendering or GTA startup qualification.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DX = ROOT/'ThirdParty/downloads/madeira/research/dxmt'
TC = ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin'
WINE = ROOT/'ThirdParty/build/wine-interpreter-x64'
WINE_SRC = ROOT/'ThirdParty/build/wine-interpreter-x64-src'
PIN = 'ca8a2516d819e7e1f366981825ad1f0d26f80fdd'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,default=ROOT/'Reports/local/dxmt-interpreter-x64-20261005')
parser.add_argument('--incremental',action='store_true')
parser.add_argument('--preflight-only',action='store_true')
args = parser.parse_args()
out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
build=ROOT/'ThirdParty/build/dxmt-interpreter-x64';build.mkdir(parents=True,exist_ok=True)
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
capture=lambda c:subprocess.check_output(list(map(str,c)),text=True).strip()
if capture(['git','-C',DX,'rev-parse','HEAD'])!=PIN:raise RuntimeError('Review changed DXMT source pin')
patch=ROOT/'ThirdParty/patches/dxmt-ios-local-d3d11.patch'
if subprocess.check_output(['git','-C',str(DX),'diff','HEAD'])!=patch.read_bytes():
    raise RuntimeError('Original DXMT tree differs from its recorded patch')
if capture(['git','-C',WINE_SRC,'rev-parse','HEAD'])!='723d1bf5132768276cea9bc35ab59c83557bb5fb':
    raise RuntimeError('Review changed original Wine build pin')
def sources(folder,variable):
    text=(DX/folder/'meson.build').read_text()
    match=re.search(r'\b'+re.escape(variable)+r'\s*=\s*(?:files\()?\[([\s\S]*?)\]',text)
    if not match:raise RuntimeError('Review changed source list: '+variable)
    values=[]
    for line in match.group(1).splitlines():
        line=line.split('#',1)[0]
        for name in re.findall(r"'([^']+\.(?:c|cpp))'",line):values.append((DX/folder/name).resolve())
    return values
groups={'util':sources('src/util','util_src')+[DX/'src/util'/n for n in
    ('wsi_monitor_headless.cpp','wsi_window_headless.cpp','wsi_platform_win32.cpp')],
    'dxmt':sources('src/dxmt','dxmt_src'),'dxgi':sources('src/dxgi','dxgi_src'),
    'd3d11':sources('src/d3d11','d3d11_src')+sources('src/d3d11','d3d10_src'),
    'DXBCParser':sources('libs/DXBCParser','dxbc_parser_src')}
wm=DX/'src/winemetal'
metal_sources=[wm/n for n in ('main.c','airconv_thunks.c','winemetal_thunks.c','wmt_api_census.c')]
compiler=TC/'x86_64-w64-mingw32-clang++'
recipe_inputs=[Path(__file__),patch,*metal_sources,*sum(groups.values(),[])]
recipe_inputs += [DX/f/'meson.build' for f in ('src/util','src/dxmt','src/dxgi','src/d3d11','libs/DXBCParser')]
record=dict(status='PREFLIGHT',checkedAtUTC=datetime.now(timezone.utc).isoformat(),scope='Original AMD64 DXMT PE build only',
    sourceCommit=PIN,sourcePatchSHA256=digest(patch),compilerSHA256=digest(compiler),
    compilerVersion=capture([compiler,'--version']),scriptSHA256=digest(Path(__file__)),
    target='x86_64-w64-mingw32',defines=['DXMT_IOS=1','DXMT_PAGE_SIZE=4096'],
    sources={str(p.relative_to(ROOT)):digest(p) for p in recipe_inputs},
    noNativeUnixLibraryBuilt=True,mainGameplayBuildChanged=False,physicalIPhoneTested=False,gtaVTested=False,
    completeNativeBridgeAvailable=False,objects=[],binaries=[])
report=out/'build.json'
previous=json.loads(report.read_text()) if args.incremental and report.exists() else {}
def save():report.write_text(json.dumps(record,indent=2)+'\n')
save()
if args.preflight_only:
    print(json.dumps(dict(status=record['status'],sourceFiles=len(record['sources']))));raise SystemExit(0)
record['status']='RUNNING';save()
env=dict(os.environ,CLANG_MODULE_CACHE_PATH=str(build/'module-cache'))
def run(command,log):
    with log.open('w') as stream:
        completed=subprocess.run(list(map(str,command)),cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT)
    if completed.returncode:
        record['status']='FAILED';record['failedCommand']=list(map(str,command));record['failureLog']=str(log.relative_to(ROOT));save()
        raise RuntimeError(log.read_text()[-4000:])
try:
    # Original internal command library must contain iOS Metal code, not the
    # stock Meson macOS-target blob. Keep it separate from all gameplay assets.
    shader=DX/'src/dxmt/dxmt_command.metal'
    air,library,header=[build/('dxmt_command'+ext) for ext in ('.air','.metallib','.h')]
    run(['xcrun','-sdk','iphoneos','metal','-std=metal3.1','--target=air64-apple-ios18.0','-c',shader,'-o',air],out/'shader-compile.log')
    run(['xcrun','-sdk','iphoneos','metallib',air,'-o',library],out/'shader-library.log')
    run(['xxd','-n','dxmt_command','-i',library,header],out/'shader-header.log')
    version=build/'version.h';version.write_text((DX/'version.h.in').read_text().replace('@VCS_TAG@',PIN[:12]))
    record['generatedInputs']={str(p.relative_to(ROOT)):digest(p) for p in (shader,air,library,header,version)}
    # Original Wine UCRT import library for C-only Unix-call wrappers.
    ucrt=WINE/'dlls/ucrtbase/x86_64-windows/ucrtbase.dll'
    exports=capture([TC/'llvm-readobj','--coff-exports',ucrt])
    names=re.findall(r'^  Name: (.+)$',exports,re.M)
    if not names or any(not re.fullmatch(r'[A-Za-z_?@$][A-Za-z0-9_?@$]*',n) for n in names):
        raise RuntimeError('Review original UCRT exports')
    definition=build/'ucrtbase.def';definition.write_text('LIBRARY ucrtbase.dll\nEXPORTS\n'+'\n'.join(names)+'\n')
    ucrtlib=build/'libucrtbase-original.a'
    run([TC/'llvm-dlltool','-m','i386:x86-64','-d',definition,'-l',ucrtlib],out/'ucrt-import.log')
    crt=WINE/'libs/winecrt0/x86_64-windows/libwinecrt0.a'
    ntdll=WINE/'dlls/ntdll/x86_64-windows/libntdll.a'
    record['wineInputs']={str(p.relative_to(ROOT)):digest(p) for p in (ucrt,crt,ntdll)}
    winemetal=build/'winemetal.dll';metal_lib=build/'libwinemetal.a'
    run([TC/'x86_64-w64-mingw32-clang','-O2','-std=gnu2x','-nostdlib','-DNDEBUG',
        '-D__WINE_PE_BUILD','-D__WINESRC__','-D_MSVCR_VER=140','-DDXMT_IOS=1',
        '-I'+str(WINE_SRC/'include/msvcrt'),'-I'+str(WINE_SRC/'include'),'-I'+str(wm),
        '-I'+str(DX/'src/airconv'),'-include','stdarg.h','-shared','-Wl,--entry,DllMain',
        '-Wl,--image-base,0x190000000','-Wl,--no-insert-timestamp','-Wl,--out-implib,'+str(metal_lib),
        *metal_sources,crt,ntdll,'-lkernel32',ucrtlib,'-o',winemetal],out/'winemetal-link.log')
    common=['-O2','-std=c++20','-DNDEBUG','-DNOMINMAX','-D_WIN32_WINNT=0xa00','-DDXMT_IOS=1','-DDXMT_PAGE_SIZE=4096',
        '-fblocks','-Wno-unused-parameter','-Wno-unknown-pragmas','-Wno-extern-c-compat',
        '-I'+str(DX/'include'),'-I'+str(DX/'libs'),'-I'+str(wm),'-I'+str(DX/'src/airconv'),
        '-I'+str(DX/'src/util'),'-I'+str(DX/'src/dxgi'),'-I'+str(DX/'src/dxmt'),'-I'+str(build)]
    archives={};group_objects={}
    for group,paths in groups.items():
        objects=[]
        for source in paths:
            name=group+'-'+source.stem;obj=build/(name+'.o');dep=build/(name+'.d');log=out/(name+'.log')
            flags=common if source.suffix=='.cpp' else [f for f in common if f!='-std=c++20']
            command=[compiler if source.suffix=='.cpp' else TC/'x86_64-w64-mingw32-clang',*flags,'-MMD','-MF',dep,'-c',source,'-o',obj]
            old=next((v for v in previous.get('objects',[]) if v['source']==str(source.relative_to(ROOT))),None)
            reusable=old and obj.exists() and old.get('command')==list(map(str,command)) and digest(obj)==old['sha256'] and \
                all((ROOT/p).exists() and digest(ROOT/p)==sha for p,sha in old['dependencies'].items())
            if reusable:entry=dict(old,reused=True)
            else:
                run(command,log)
                deps=[Path(p).resolve() for p in dep.read_text().replace('\\\n',' ').split(':',1)[1].split()]
                entry=dict(source=str(source.relative_to(ROOT)),object=str(obj.relative_to(ROOT)),sha256=digest(obj),command=list(map(str,command)),
                    dependencies={str(p.relative_to(ROOT)):digest(p) for p in deps})
            objects.append(obj);record['objects'].append(entry);save()
        group_objects[group]=objects
        if group not in ('dxgi','d3d11'):
            archive=build/('lib'+group+'.a')
            run([TC/'llvm-ar','rcs',archive,*objects],out/(group+'-archive.log'));archives[group]=archive
    for name in ('dxgi','d3d11'):
        dll=build/(name+'.dll');implib=build/('lib'+name+'.a');resource=build/(name+'-version.o')
        run([TC/'x86_64-w64-mingw32-windres','-I'+str(build),'-i',DX/'src'/name/'version.rc','-o',resource],out/(name+'-resource.log'))
        libs=[archives['dxmt'],archives['util'],metal_lib]
        if name=='d3d11':libs=[build/'libdxgi.a',archives['DXBCParser'],*libs]
        run([compiler,'-shared','-static','-Wl,--no-insert-timestamp','-Wl,--file-alignment=4096',
            '-Wl,--out-implib,'+str(implib),*group_objects[name],resource,DX/'src'/name/(name+'.def'),
            *libs,'-luser32','-lgdi32','-ladvapi32','-lntdll','-ldxguid','-o',dll],out/(name+'-link.log'))
    for name in ('winemetal','dxgi','d3d11'):
        path=build/(name+'.dll');audit=capture([TC/'llvm-readobj','--file-headers','--coff-imports','--coff-exports',path])
        (out/(name+'-pe-audit.txt')).write_text(audit)
        if 'IMAGE_FILE_MACHINE_AMD64' not in audit:raise RuntimeError('Expected pure AMD64 image: '+name)
        record['binaries'].append(dict(path=str(path.relative_to(ROOT)),sha256=digest(path),bytes=path.stat().st_size))
    record['status']='AMD64_PE_BUILT_NOT_EXECUTED';save()
    print(json.dumps(dict(status=record['status'],objects=len(record['objects']),binaries=record['binaries'])))
except BaseException:
    if record['status']=='RUNNING':record['status']='FAILED';save()
    raise
