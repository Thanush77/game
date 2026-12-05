#!/usr/bin/env python3
"""Qualify typed SDK simple callback entry/return, deferred cleanup and thread exit."""
import argparse,hashlib,json,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare,PE
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read_export_rows(reader):
    rows={}
    for block in re.findall(r'Export \{(.*?)\}',reader,re.S):
        name=re.search(r'Name: (\w+)',block).group(1)
        rows[name]=(int(re.search(r'Ordinal: (\w+)',block).group(1),0),int(re.search(r'RVA: (\w+)',block).group(1),0))
    return rows
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--decoder',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--public-release',action='store_true',help='Use the actual mapped Windows backend entry, no private service binding')
    args=parser.parse_args();busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=['Scripts/check_jsnow_simple_callbacks.py','Tests/PreparedSimpleCallbackChecks.c','Tests/Fixtures/JsnowLoaderLibrary.c','Tests/Fixtures/JsnowLoaderRoot.c',
           *['jsnow/Windows/'+n for n in ('PreparedPE.c','PreparedPE.h','PreparedImageLifecycle.inc','PreparedImageNamespace.inc','PreparedSimpleCallbacks.inc','PreparedModuleLifetime.c','PreparedModuleLifetime.h','PreparedAddressSpace.h','PreparedWin32.c','PreparedWin32.h','PreparedGDI.c','PreparedGDI.h','PreparedText.m')],
           *['jsnow/Compiler/'+p.name for p in (ROOT/'jsnow/Compiler').glob('*.py')]]
    proof={'status':'INCOMPLETE','commands':[],'runs':[],'sourceSHA256':{n:sha(ROOT/n)for n in names},'decoderSHA256':sha(args.decoder),
           'trustedNativeLoaderOnly':True,'callbackReleaseEntryForNativeTypedInstances':args.public_release,'typedThreadpoolImplemented':False,
           'runtimeImageAdmissionImplemented':False,'originalGTAReplayed':False,'phoneUsed':False,
           'gameplayQualified':False,'fpsQualified':False,'longSessionHeatQualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW SIMPLE CALLBACK sole sequential lane '+out.name+'\n')
    def run(command,label):
        command=list(map(str,command));proof['commands'].append(command)
        p=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=120)
        (out/(label+'.log')).write_text(p.stdout+p.stderr);p.check_returncode();return p.stdout
    try:
        for n in names:
            p=out/'sources'/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/n).read_bytes())
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        if args.public_release:
            old=ROOT/'Reports/local/jsnow-m6-20261105/thread-services-module-v1'
            receipt=json.loads((old/'receipt.json').read_text())
            assert sha(old/'kernel32-jsnow.dll')==receipt['artifactsSHA256']['kernel32-jsnow.dll']
            old_exports=read_export_rows(run([cc.parent/'llvm-readobj','--coff-exports',old/'kernel32-jsnow.dll'],'prior-51-exports'))
            assert len(old_exports)==51
            proof['priorModuleReceiptSHA256']=sha(old/'receipt.json');proof['independentExportComparisons']=[]
        common=['-O0','-nostdlib','-fno-builtin','-Wl,--no-insert-timestamp','-Wl,--no-gc-sections']
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-fno-omit-frame-pointer','-I',ROOT/'jsnow/Windows']
        graphics=[]
        for name in ('PreparedGDI.c','PreparedText.m'):
            obj=out/(Path(name).stem+'.o');run(['xcrun','clang',*flags,'-O1','-c',ROOT/'jsnow/Windows'/name,'-o',obj],name+'-build');graphics.append(obj)
        proof['fixtures']=[];valid_programs=[]
        for static in (0,1):
            folder=out/('static'if static else 'dynamic');folder.mkdir();programs=[];defines=['-DJN_STATIC_TLS='+str(static),'-DJN_PUBLIC_RELEASE='+str(int(args.public_release))]
            windows_flags=['-DJN_STATIC_TLS='+str(static),'-DJN_PUBLIC_RELEASE='+str(int(args.public_release))]
            if static:windows_flags+=['-Wl,--undefined,_tls_used']
            for tag,name in ((1,'leaf'),(2,'upper')):
                dll=folder/('loader-'+name+'.dll');definition=folder/(name+'.def')
                definition.write_text('EXPORTS\n Loader'+name.title()+'Entry\n Loader'+name.title()+'\n LoaderRecord DATA\n')
                run([cc,*common,*windows_flags,'-shared','-DJN_LIBRARY_TAG='+str(tag),'-Wl,--entry,Loader'+name.title()+'Entry',
                     '-Wl,--image-base,'+('0x180000000'if tag==1 else '0x190000000'),'-Wl,--out-implib,'+str(folder/(name+'.lib')),
                     ROOT/'Tests/Fixtures/JsnowLoaderLibrary.c',definition,*([folder/'leaf.lib']if tag==2 else []),'-lkernel32','-o',dll],folder.name+'-'+name+'-windows')
                prepared=folder/(name+'-prepared');m=prepare(dll,args.decoder.resolve(),prepared,backend_imports=True,partial=True,allow_exports=True,program_namespace='jn_loader_'+name)
                assert not m['unsupportedInstructions'];programs.extend(prepared/n for n in (m['translationUnits']or{'PreparedProgram.c':None}))
                pe=PE(dll.read_bytes(),True,allow_exports=True);exports={label:pe.base+e['rva']for e in m['exports']['entries']for label in e['names']}
                defines+=['-D'+name.upper()+'_RECORD='+hex(exports['LoaderRecord'])]
                if tag==2:defines+=['-DUPPER_COMPUTE='+hex(exports['LoaderUpper'])]
                proof['fixtures'].append({'variant':folder.name,'image':name,'inputSHA256':sha(dll),'manifestSHA256':sha(prepared/'manifest.json')})
            exe=folder/'root.exe';run([cc,*common,*windows_flags,'-DJN_SIMPLE_CHECK=1','-Wl,--entry,LoaderRoot',ROOT/'Tests/Fixtures/JsnowLoaderRoot.c',folder/'upper.lib','-lkernel32','-o',exe],folder.name+'-root-windows')
            prepared=folder/'root-prepared';m=prepare(exe,args.decoder.resolve(),prepared,backend_imports=True,partial=True)
            assert not m['unsupportedInstructions'];programs.extend(prepared/n for n in (m['translationUnits']or{'PreparedProgram.c':None}))
            symbols={}
            for line in run([cc.parent/'llvm-nm','-n',exe],folder.name+'-symbols').splitlines():
                f=line.split()
                if len(f)==3 and f[2]in('LoaderRootRecord','LoaderRootCallback','LoaderLog','SimpleRecord','OwnedSimpleCallback','OwnedSimpleWithoutRelease'):symbols[f[2]]=int(f[0],16)
            assert len(symbols)==6;defines+=['-DROOT_RECORD='+hex(symbols['LoaderRootRecord']),'-DROOT_CALLBACK='+hex(symbols['LoaderRootCallback']),'-DROOT_LOG='+hex(symbols['LoaderLog']),'-DSIMPLE_RECORD='+hex(symbols['SimpleRecord']),'-DSIMPLE_ENTRY='+hex(symbols['OwnedSimpleCallback']),'-DSIMPLE_NO_RELEASE='+hex(symbols['OwnedSimpleWithoutRelease'])]
            for level in ('O1','O3'):
                binary=folder/('check-'+level)
                run(['xcrun','clang',*flags,'-'+level,*defines,*programs,ROOT/'Tests/PreparedSimpleCallbackChecks.c',ROOT/'jsnow/Windows/PreparedModuleLifetime.c',*graphics,
                     '-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-o',binary],folder.name+'-'+level+'-build')
                module=folder/('kernel32-'+level+'.dll')
                result=json.loads(run([binary,*([module]if args.public_release else [])],folder.name+'-'+level+'-run'))
                assert all(value for key,value in result.items()if key not in ('defaultKernelReleaseExportAdded','guestQueueAPI','gameplay'))
                assert result['defaultKernelReleaseExportAdded']==args.public_release
                if args.public_release:
                    current=read_export_rows(run([cc.parent/'llvm-readobj','--coff-exports',module],folder.name+'-'+level+'-module-exports'))
                    assert len(current)==52 and all(current[name]==row for name,row in old_exports.items())
                    assert current['FreeLibraryWhenCallbackReturns']==(52,0x1330)
                    proof['independentExportComparisons'].append({'variant':folder.name,'optimization':level,'count':52,'prior51OrdinalsAndRVAsUnchanged':True,'newEntryRVA':'0x1330','moduleSHA256':sha(module)})
                proof['runs'].append({'variant':folder.name,'optimization':level,**result})
            valid_programs=programs
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();objects=[]
        for i,source in enumerate([*[ROOT/'jsnow/Windows'/n for n in ('PreparedPE.c','PreparedWin32.c','PreparedModuleLifetime.c')],*valid_programs]):
            obj=out/('arm64-'+str(i)+'.o')
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,'-I',ROOT/'jsnow/Windows','-c',source,'-o',obj],str(i)+'-arm64');objects.append(obj)
        archive=out/'libJsnowSimpleCallbacks-arm64.a';run(['xcrun','libtool','-static','-o',archive,*objects],'arm64-archive')
        proof['arm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'arm64-info').strip();proof['arm64CompilationOnly']=True
        assert all(sha(ROOT/n)==h for n,h in proof['sourceSHA256'].items())
        proof['status']=('MAPPED_WINDOWS_CALLBACK_RELEASE_ENTRY_AND_REAL_TYPED_LIFETIME_VERIFIED_NOT_GUEST_QUEUE_OR_GTA'if args.public_release else
                         'TYPED_SDK_SIMPLE_CALLBACK_BODY_RETURN_DEFERRED_UNLOAD_AND_THREAD_EXIT_VERIFIED_NOT_GUEST_QUEUE_OR_GTA')
        proof['artifactsSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()}
    except BaseException as error:proof['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW SIMPLE CALLBACK DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'runs':proof['runs']}))
if __name__=='__main__':main()
