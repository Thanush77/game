#!/usr/bin/env python3
"""Qualify isolated prepared DLL images, not a Windows process DLL loader."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'jsnow/Compiler'),str(ROOT/'Tests')]
from PreparePE import prepare,PE
from PreparedExportChecks import check_exports

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--decoder',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=['Scripts/check_jsnow_library_image.py','Tests/PreparedExportChecks.py','Tests/PreparedLibraryImageChecks.c',
           'Tests/PreparedLibraryRejections.c','Tests/Fixtures/JsnowOwnedLibrary.c','Tests/Fixtures/JsnowOwnedLibrary.def','Tests/Fixtures/JsnowWorker.c',
           *['jsnow/Windows/'+n for n in ('PreparedPE.c','PreparedPE.h','PreparedImageLifecycle.inc','PreparedImageNamespace.inc','PreparedSimpleCallbacks.inc','PreparedAddressSpace.h','PreparedWin32.c','PreparedWin32.h',
             'PreparedModuleLifetime.c','PreparedModuleLifetime.h','PreparedGDI.c','PreparedGDI.h','PreparedText.m')],
           *['jsnow/Compiler/'+p.name for p in (ROOT/'jsnow/Compiler').glob('*.py')]]
    proof={'status':'INCOMPLETE','sourceSHA256':{n:sha(ROOT/n) for n in names},'decoderSHA256':sha(args.decoder),
           'commands':[],'runs':[],'processDLLLoaderImplemented':False,'windowsThreadpoolImplemented':False,
           'guestCallbackReleaseExportImplemented':False,'originalGTAReplayed':False,'phoneUsed':False,
           'gameplayQualified':False,'fpsQualified':False,'longSessionHeatQualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW LIBRARY IMAGE sole sequential lane '+out.name+'\n')
    def run(command,label):
        command=list(map(str,command));proof['commands'].append(command)
        result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=120)
        (out/(label+'.log')).write_text(result.stdout+result.stderr);result.check_returncode();return result.stdout
    try:
        for name in names:
            p=out/'sources'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/name).read_bytes())
        compiler=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined',
               '-fno-omit-frame-pointer','-I',ROOT/'jsnow/Windows']
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation']
        graphics=[]
        for name in ('PreparedGDI.c','PreparedText.m'):
            obj=out/(Path(name).stem+'.o');run(['xcrun','clang',*flags,'-O1','-c',ROOT/'jsnow/Windows'/name,'-o',obj],name+'-build');graphics.append(obj)
        proof['fixtures']=[]
        for fail in (0,1):
            label='failed-attach' if fail else 'valid';dll=out/(label+'.dll')
            run([compiler,'-shared','-O0','-nostdlib','-fno-builtin','-Wl,--entry,OwnedDllMain','-Wl,--image-base,0x180000000',
                 '-Wl,--no-insert-timestamp','-Wl,--no-gc-sections','-DJN_ATTACH_FAIL='+str(fail),
                 ROOT/'Tests/Fixtures/JsnowOwnedLibrary.c',ROOT/'Tests/Fixtures/JsnowOwnedLibrary.def','-lkernel32','-o',dll],label+'-windows')
            llvm=run([compiler.parent/'llvm-readobj','--coff-exports',dll],label+'-llvm-exports')
            metadata=check_exports(dll.read_bytes())
            assert llvm.count('Export {')==metadata['exportCount']
            import re
            oracle=[]
            for body in re.findall(r'Export \{(.*?)\}',llvm,re.S):
                fields=dict(re.findall(r'\s+(Ordinal|Name|RVA|ForwardedTo):([^\n]*)',body))
                oracle.append({'ordinal':int(fields['Ordinal'].strip()),'name':fields['Name'].strip(),
                               **({'forwarder':fields['ForwardedTo'].strip()}if 'ForwardedTo'in fields else {'rva':int(fields['RVA'].strip(),16)})})
            assert len(oracle)==len(metadata['exports'])
            for e,o in zip(metadata['exports'],oracle):
                assert e['ordinal']==o['ordinal'] and e['names']==([o['name']]if o['name']else [])
                assert e.get('forwarder')==o['forwarder'] if 'forwarder'in o else e['rva']==o['rva']
            prepared=out/(label+'-prepared')
            manifest=prepare(dll,args.decoder.resolve(),prepared,backend_imports=True,partial=True,allow_exports=True)
            assert manifest['imageRole']=='dll' and not manifest['unsupportedInstructions']
            exports=manifest['exports']['entries'];pe=PE(dll.read_bytes(),True,allow_exports=True)
            lookup={name:pe.base+e['rva'] for e in exports for name in e['names']}
            ordinal=next(e for e in exports if e['kind']=='code' and not e['names'])
            proof['fixtures'].append({'name':label,'SHA256':sha(dll),'manifestSHA256':sha(prepared/'manifest.json'),'metadata':metadata,'llvmMatches':True})
            defines=['-DLIBRARY_FAIL='+str(fail),'-DLIBRARY_ADD='+hex(lookup['Add']),'-DLIBRARY_WORK='+hex(lookup['OwnedWork']),
                     '-DLIBRARY_DATA='+hex(lookup['OwnedData']),'-DLIBRARY_FORWARDER='+hex(lookup['Forwarded']),
                     '-DLIBRARY_ORDINAL='+hex(pe.base+ordinal['rva'])]
            for level in ('O1','O3'):
                binary=out/(label+'-'+level)
                run(['xcrun','clang',*flags,'-'+level,*defines,prepared/'PreparedProgram.c',ROOT/'Tests/PreparedLibraryImageChecks.c',
                     ROOT/'jsnow/Windows/PreparedModuleLifetime.c',*graphics,*frameworks,'-o',binary],label+'-'+level+'-build')
                result=json.loads(run([binary],label+'-'+level+'-run'))
                assert result['isolatedDLLImage'] and result['actualAttachDetachReturned'] and result['failedAttach']==bool(fail)
                proof['runs'].append({'name':label,'optimization':level,**result})
        for tls in (0,1):
            label='tls-library' if tls else 'executable';exe=out/(label+('.dll'if tls else '.exe'))
            run([compiler,'-O0','-nostdlib','-fno-builtin','-Wl,--entry,WorkerRoot','-Wl,--no-insert-timestamp',
                 *(['-shared','-Wl,--undefined,_tls_used','-DJN_WORKER_TLS=1']if tls else []),
                 ROOT/'Tests/Fixtures/JsnowWorker.c','-lkernel32','-o',exe],label+'-windows')
            prepared=out/(label+'-prepared');prepare(exe,args.decoder.resolve(),prepared,partial=True,allow_exports=True)
            binary=out/(label+'-rejection')
            run(['xcrun','clang',*flags,'-O1','-DLIBRARY_HAS_TLS='+str(tls),prepared/'PreparedProgram.c',
                 ROOT/'jsnow/Windows/PreparedPE.c',ROOT/'Tests/PreparedLibraryRejections.c','-o',binary],label+'-build')
            proof['runs'].append({'name':label,**json.loads(run([binary],label+'-run'))})
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();objects=[]
        for source in [*[ROOT/'jsnow/Windows'/n for n in ('PreparedPE.c','PreparedWin32.c','PreparedModuleLifetime.c')],out/'valid-prepared/PreparedProgram.c']:
            obj=out/(source.stem+'-arm64.o')
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
                 '-I',ROOT/'jsnow/Windows','-c',source,'-o',obj],source.stem+'-arm64');objects.append(obj)
        archive=out/'libJsnowLibraryImage-arm64.a';run(['xcrun','libtool','-static','-o',archive,*objects],'arm64-archive')
        proof['arm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'arm64-info').strip();proof['arm64CompilationOnly']=True
        assert all(sha(ROOT/n)==h for n,h in proof['sourceSHA256'].items())
        proof['status']='ISOLATED_PREPARED_DLL_EXPORTS_ENTRY_AND_LIFETIME_VERIFIED_NOT_PROCESS_LOADER_OR_GTA'
        proof['artifactsSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*')if p.is_file()}
    except BaseException as error:proof['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW LIBRARY IMAGE DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'runs':proof['runs']}))

if __name__=='__main__':main()
