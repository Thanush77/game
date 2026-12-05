#!/usr/bin/env python3
"""Qualify JSNOW's owned mapped kernel32/native-entry module, not a full loader."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['decoder','prior-run','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):raise ValueError('Sole lane occupied')
    prior=json.loads((a.prior_run/'receipt.json').read_text());old=a.prior_run/'sources/jsnow/Windows/PreparedWin32.c'
    if prior.get('failure') or sha(old)!=prior['sourceSHA256']['jsnow/Windows/PreparedWin32.c']:raise ValueError('Prior source changed')
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=['Scripts/check_jsnow_builtin_module.py','Tests/Fixtures/JsnowBuiltinModule.c','Tests/PreparedBuiltinModuleChecks.c',
           'Tests/PreparedModuleExportChecks.c','jsnow/Compiler/PreparePE.py',
           *['jsnow/Windows/'+n for n in ['PreparedPE.c','PreparedPE.h','PreparedWin32.c','PreparedWin32.h',
               'PreparedAddressSpace.h','PreparedGDI.c','PreparedGDI.h','PreparedText.m','PreparedBackendRouter.c','PreparedBackendRouter.h']]]
    proof={'status':'INCOMPLETE','sourceSHA256':{n:sha(ROOT/n) for n in names},'commands':[],'cases':[],
           'priorReceiptSHA256':sha(a.prior_run/'receipt.json'),'decoderSHA256':sha(a.decoder),
           'completeWindowsDLLLoader':False,'gameplayQualified':False,'phoneUsed':False,
           'scope':'owned immutable 12KiB PE view,51 checked native entries; ordinal/forwarder/data/original EXE exports and unknown Windows features stop',
           'builtinExportCount':51,
           'references':['https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getmodulehandlew',
                         'https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getprocaddress',
                         'https://learn.microsoft.com/en-us/windows/win32/debug/pe-format']}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW BUILTIN MODULE sole sequential lane '+out.name+'\n')
    def run(cmd,name):
        cmd=list(map(str,cmd));proof['commands'].append(cmd)
        r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=120)
        (out/(name+'.log')).write_text(r.stdout+r.stderr);r.check_returncode();return r.stdout
    try:
        for n in names:
            t=out/'sources'/n;t.parent.mkdir(parents=True,exist_ok=True);t.write_bytes((ROOT/n).read_bytes())
        (out/'PriorPreparedWin32.c').write_bytes(old.read_bytes())
        toolchain=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin'
        flags=['-std=c11','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-I',ROOT/'jsnow/Windows']
        fw=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        objects=[]
        for source in [*[ROOT/'jsnow/Windows'/n for n in ['PreparedPE.c','PreparedGDI.c','PreparedText.m','PreparedBackendRouter.c','PreparedWin32.c']],out/'PriorPreparedWin32.c']:
            obj=out/(source.stem+'.o');run(['xcrun','clang',*flags,'-c',source,'-o',obj],source.stem+'-build');objects.append(obj)
        common,current_backend,old_backend=objects[:4],objects[4],objects[5]
        direct=out/'module-core'
        run(['xcrun','clang',*flags,ROOT/'Tests/PreparedBuiltinModuleChecks.c',*common,current_backend,*fw,'-o',direct],'core-build')
        proof['coreChecks']=json.loads(run([direct,out/'kernel32-jsnow.dll'],'core-run'))
        proof['independentPEReader']=run([toolchain/'llvm-readobj','--file-headers','--sections','--coff-exports',out/'kernel32-jsnow.dll'],'pe-inspect')
        if proof['independentPEReader'].count('Export {')!=proof['builtinExportCount']:raise ValueError('Independent PE reader export count differs')
        for mode,name,expected in [(0,'mapped-and-callable',0),(1,'unimplemented-export',9),(2,'unknown-feature',9),
                (3,'wrong-case',9),(4,'ordinal',9),(5,'unreadable-name',9),(6,'interior-handle',9),
                (7,'module-write',3),(8,'unsupported-protection',0),(9,'unloaded-module',0),(10,'outside-iat',0)]:
            pe=out/(name+'.exe')
            run([toolchain/'x86_64-w64-mingw32-clang','-O0','-fno-builtin','-nostdlib','-Wl,--entry,BuiltinModuleMain',
                 '-Wl,--subsystem,console','-Wl,--no-insert-timestamp','-DJN_MODULE_MODE='+str(mode),
                 ROOT/'Tests/Fixtures/JsnowBuiltinModule.c','-lkernel32','-o',pe],name+'-pe')
            folder=out/(name+'-prepared');prepare(pe,a.decoder.resolve(),folder,backend_imports=True,partial=True)
            if mode==10:
                manifest=json.loads((folder/'manifest.json').read_text())
                if any(i['name']=='GetSystemInfo' for i in manifest['imports'].values()):raise ValueError('Outside-IAT fixture actually imports target')
            for backend_name,backend,status in [('current',current_backend,expected),*([('prior',old_backend,3 if mode==0 else 9)] if mode in (0,10) else [])]:
                binary=out/(name+'-'+backend_name)
                run(['xcrun','clang',*flags,folder/'PreparedProgram.c',*common,backend,ROOT/'Tests/PreparedModuleExportChecks.c',*fw,'-o',binary],name+'-'+backend_name+'-build')
                result=json.loads(run([binary],name+'-'+backend_name+'-run'))
                for s in result['sessions']:
                    if s['status']!=status or bool(s['exited'])!=(status==0) or s['interpreted'] or (not status and (s['exitCode'] or s['outputBytes']!=4)) or (status and s['outputBytes']):
                        raise ValueError('Wrong builtin module result '+name+' '+backend_name+': '+str(s))
                proof['cases'].append({'name':name,'backend':backend_name,'inputSHA256':sha(pe),'manifestSHA256':sha(folder/'manifest.json'),**result})
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();arm=out/'PreparedWin32-arm64.o'
        run(['xcrun','clang','-target','arm64-apple-ios18.0','-isysroot',sdk,'-std=c11','-O1','-Wall','-Wextra','-Werror',
             '-I',ROOT/'jsnow/Windows','-c',ROOT/'jsnow/Windows/PreparedWin32.c','-o',arm],'arm64')
        proof['arm64CompilationOnlySHA256']=sha(arm)
        if any(sha(ROOT/n)!=h for n,h in proof['sourceSHA256'].items()):raise ValueError('Module sources changed')
        proof['status']='OWNED_MAPPED_KERNEL32_AND_IAT_INDEPENDENT_NATIVE_EXPORTS_VERIFIED_NOT_COMPLETE_LOADER_OR_GAMEPLAY'
        proof['artifactsSHA256']={str(q.relative_to(out)):sha(q) for q in out.rglob('*') if q.is_file()}
    except BaseException as error:proof['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW BUILTIN MODULE DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'cases':len(proof['cases'])}))
if __name__=='__main__':main()
