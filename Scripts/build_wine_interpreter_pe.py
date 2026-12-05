#!/usr/bin/env python3
"""Build genuine x64 Wine PE modules in isolation for the TCI backend.

Does not replace ARM64EC gameplay modules, change game files, install an app,
or claim Windows/game execution. Shares read-only host tools with the existing
Wine build; configure and PE objects live in a separate build directory.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import shlex
import struct
import subprocess

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'ThirdParty/downloads/madeira/wine'
TOOLS=SOURCE/'build-arm64ec'
INTERPRETER_SOURCE=ROOT/'ThirdParty/build/wine-interpreter-x64-src'
BUILD=ROOT/'ThirdParty/build/wine-interpreter-x64'
TC=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin'
PIN='723d1bf5132768276cea9bc35ab59c83557bb5fb'


def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--modules',nargs='+',default=['ntdll','kernelbase','kernel32'])
    parser.add_argument('--output',type=Path,default=ROOT/'Reports/local/wine-interpreter-x64-20261004')
    args=parser.parse_args(); out=args.output.resolve(); out.mkdir(parents=True,exist_ok=True)
    # Real windowing DLL closure: user32 needs gdi32/sechost/advapi32/win32u,
    # the generated x64 build adds ucrtbase, and its attach loads imm32.
    # IME activation can load ole32/combase, whose closure includes rpcrt4,
    # oleaut32 and coml2. Import-only libraries (for example uuid) have no DLL.
    allowed={'ntdll','kernelbase','kernel32','win32u','user32','gdi32',
             'advapi32','sechost','imm32','msvcrt','ucrtbase',
             'ole32','combase','oleaut32','rpcrt4','coml2',
             # Genuine Windows library closure needed by the unchanged GTA PE.
             # These remain interpreted AMD64 libraries, not native fast paths.
             'version','dsound','wininet','winmm','psapi','mf','mfplat','msdmo',
             'mfreadwrite','propsys','ws2_32','crypt32','wintrust','wtsapi32',
             'd3d9','dinput8','bcrypt','iphlpapi','shlwapi','shell32',
             'comctl32','hid','setupapi','cfgmgr32','dnsapi','nsi','mpr',
             'msacm32','opengl32','rtworkq','shcore','wined3d'}
    if not args.modules or any(name not in allowed for name in args.modules): parser.error('Unsupported module selection')
    observed=subprocess.check_output(['git','-C',str(SOURCE),'rev-parse','HEAD'],text=True).strip()
    if observed!=PIN: raise RuntimeError('Wine source pin changed')
    if not (TOOLS/'tools/winebuild/winebuild').is_file(): raise RuntimeError('Existing host Wine tools missing')
    # Keep architecture fixes outside the source used by the installed app.
    if not INTERPRETER_SOURCE.exists():
        subprocess.run(['git','-C',str(SOURCE),'worktree','add','--detach',str(INTERPRETER_SOURCE),PIN],check=True)
    if subprocess.check_output(['git','-C',str(INTERPRETER_SOURCE),'rev-parse','HEAD'],text=True).strip()!=PIN:
        raise RuntimeError('Preserve differing interpreter source worktree')
    # The pinned loader references this repository-owned compatibility helper,
    # which is intentionally untracked in the original Wine checkout.
    helper=ROOT/'ThirdParty/Compat/arm64ec_x64_export_iat.c'
    target=INTERPRETER_SOURCE/'dlls/ntdll/arm64ec_x64_export_iat.c'
    if target.exists() and target.read_bytes()!=helper.read_bytes():
        raise RuntimeError('Preserve differing helper in the interpreter worktree')
    if not target.exists(): target.write_bytes(helper.read_bytes())
    # Madeira's Unix sources normally sit beside its outer build directory.
    # Relocate the real shared header into this worktree's include directory;
    # do not manufacture a configuration or alter the gameplay checkout.
    cfg=SOURCE.parent/'build/madeira_cfg.h'
    cfg_target=INTERPRETER_SOURCE/'include/madeira_cfg.h'
    if cfg_target.exists() and cfg_target.read_bytes()!=cfg.read_bytes():
        raise RuntimeError('Preserve differing Madeira configuration header')
    if not cfg_target.exists(): cfg_target.write_bytes(cfg.read_bytes())
    include_makefile=INTERPRETER_SOURCE/'include/Makefile.in'
    include_text=include_makefile.read_text()
    header_entry='\tmadeira_cfg.h \\\n'
    if header_entry not in include_text:
        source_marker='SOURCES = \\\n'
        if include_text.count(source_marker)!=1:
            raise RuntimeError('Wine include source list changed; preserve it for review')
        include_makefile.write_text(include_text.replace(source_marker,source_marker+header_entry,1))
    for name in ('sync.c','system.c'):
        unix_source=INTERPRETER_SOURCE/'dlls/ntdll/unix'/name
        before='#include "../../../../build/madeira_cfg.h"'
        after='#include "madeira_cfg.h"'
        source_text=unix_source.read_text()
        if after not in source_text:
            if source_text.count(before)!=1:
                raise RuntimeError('Madeira header include changed; preserve it for review')
            source_text=source_text.replace(before,after)
        lines=source_text.splitlines(keepends=True)
        cfg_lines=[line for line in lines if line.startswith(after)]
        config_marker='#include "config.h"\n'
        if len(cfg_lines)!=1 or source_text.count(config_marker)!=1:
            raise RuntimeError('Wine configuration include order changed; preserve it for review')
        source_text=source_text.replace(cfg_lines[0],'',1)
        source_text=source_text.replace(config_marker,config_marker+after+'\n',1)
        if source_text!=unix_source.read_text(): unix_source.write_text(source_text)
    sync=INTERPRETER_SOURCE/'dlls/ntdll/sync.c'
    text=sync.read_text()
    fixes=[('    __asm__ __volatile__( "mrs %0, cntvct_el0" : "=r"(v) );',
            '#if defined(__aarch64__) || defined(__arm64ec__)\n    __asm__ __volatile__( "mrs %0, cntvct_el0" : "=r"(v) );\n#else\n    LARGE_INTEGER counter;\n    NtQueryPerformanceCounter( &counter, NULL );\n    v = counter.QuadPart;\n#endif'),
           ('        __asm__ __volatile__( "mrs %0, cntfrq_el0" : "=r"(f) );',
            '#if defined(__aarch64__) || defined(__arm64ec__)\n        __asm__ __volatile__( "mrs %0, cntfrq_el0" : "=r"(f) );\n#else\n        LARGE_INTEGER counter, frequency;\n        NtQueryPerformanceCounter( &counter, &frequency );\n        f = frequency.QuadPart;\n#endif')]
    for before,after in fixes:
        if after not in text:
            if text.count(before)!=1: raise RuntimeError('Wine profiling source changed; preserve it for review')
            text=text.replace(before,after)
    if text!=sync.read_text(): sync.write_text(text)
    # The IAT diagnostic also examines ARM64EC executable-pool aliases.
    # A pure x64 image has one guest view, so examine the original slot there.
    loader=INTERPRETER_SOURCE/'dlls/ntdll/loader.c'
    loader_text=loader.read_text()
    loader_fixes=[
        ('static void iat_life_sweep( const char *when )\n{\n    extern void *xlate_ios_jit( void *ptr );',
         'static void iat_life_sweep( const char *when )\n{\n#ifdef __arm64ec__\n    extern void *xlate_ios_jit( void *ptr );\n#endif'),
        ('                pslot = xlate_ios_jit( slot );',
         '#ifdef __arm64ec__\n                pslot = xlate_ios_jit( slot );\n#else\n                pslot = slot;\n#endif')]
    for before,after in loader_fixes:
        if after not in loader_text:
            if loader_text.count(before)!=1:
                raise RuntimeError('Wine IAT diagnostic changed; preserve it for review')
            loader_text=loader_text.replace(before,after)
    if loader_text!=loader.read_text(): loader.write_text(loader_text)
    source_patch=subprocess.check_output(['git','-C',str(INTERPRETER_SOURCE),'diff','--binary','HEAD'])
    (out/'x64-portability.patch').write_bytes(source_patch)
    report={'checkedAtUTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'status':'BUILDING',
        'sourceCommit':PIN,'sourcePatchSHA256':hashlib.sha256(source_patch).hexdigest(),
        'loaderHelperSHA256':digest(helper),'madeiraConfigSHA256':digest(cfg),
        'scope':'Isolated pure x64 Wine PE compilation; no Windows or GTA execution',
        'modules':args.modules,'installed':False,'gameFilesChanged':False,'gameplayBuildChanged':False,
        'physicalIPhoneTested':False,'gtaVTested':False,'buildPath':str(BUILD.relative_to(ROOT))}
    def save(): (out/'build.json').write_text(json.dumps(report,indent=2)+'\n')
    BUILD.mkdir(exist_ok=True)
    options=['--enable-archs=x86_64','--without-x','--disable-tests','--with-wine-tools='+str(TOOLS)]
    environment=os.environ.copy(); bison=ROOT/'ThirdParty/build/bison/bin/bison'
    environment['PATH']=os.pathsep.join([str(TC),str(bison.parent),environment['PATH']])
    environment['BISON']=str(bison)
    report['configureOptions']=options; save()
    try:
        with (out/'build.log').open('w') as log:
            if (BUILD/'config.status').exists():
                previous=shlex.split(subprocess.check_output([str(BUILD/'config.status'),'--config'],text=True))
                if previous!=options: raise RuntimeError('Preserve differing interpreter build configuration')
                commands=[['./config.status']]
            else: commands=[[str(INTERPRETER_SOURCE/'configure'),*options]]
            commands.append(['make','-j2',*[f'dlls/{name}/x86_64-windows/{name}.dll' for name in args.modules]])
            for command in commands:
                report['stage']=command[0]; save(); print('Running '+command[0]+': '+str(out/'build.log'),flush=True)
                subprocess.run(command,cwd=BUILD,env=environment,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1800)
        binaries=[]
        for name in args.modules:
            path=BUILD/f'dlls/{name}/x86_64-windows/{name}.dll'; data=path.read_bytes()
            pe=struct.unpack_from('<I',data,0x3c)[0]
            if data[pe:pe+4]!=b'PE\0\0' or struct.unpack_from('<H',data,pe+4)[0]!=0x8664:
                raise RuntimeError('Expected pure x64 PE module: '+name)
            binaries.append({'path':str(path.relative_to(ROOT)),'bytes':len(data),'sha256':digest(path),'machine':'0x8664'})
        report.update(status='PE_CORE_BUILT_NOT_EXECUTED',binaries=binaries)
    except Exception as error:
        report.update(status='BUILD_FAILED',error=str(error)); save(); raise
    save(); print(json.dumps({'status':report['status'],'modules':args.modules}))


if __name__=='__main__': main()
