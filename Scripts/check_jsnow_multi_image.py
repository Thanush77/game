#!/usr/bin/env python3
"""Qualify fixed-base EXE/two-DLL execution, not an automatic Windows loader."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare,PE
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--decoder',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=['Scripts/check_jsnow_multi_image.py','Tests/PreparedMultiImageChecks.c',
           *['Tests/Fixtures/'+n for n in ('JsnowImageLeaf.c','JsnowImageLeaf.def','JsnowImageUpper.c','JsnowImageUpper.def','JsnowImageRoot.c')],
           *['jsnow/Windows/'+n for n in ('PreparedPE.c','PreparedPE.h','PreparedImageLifecycle.inc','PreparedImageNamespace.inc','PreparedSimpleCallbacks.inc','PreparedAddressSpace.h','PreparedWin32.c','PreparedWin32.h','PreparedGDI.c','PreparedGDI.h','PreparedText.m')],
           *['jsnow/Compiler/'+p.name for p in (ROOT/'jsnow/Compiler').glob('*.py')]]
    proof={'status':'INCOMPLETE','commands':[],'runs':[],'sourceSHA256':{n:sha(ROOT/n)for n in names},'decoderSHA256':sha(args.decoder),
           'fixedPreparedBasesOnly':True,'automaticWindowsLoader':False,'tlsAndThreadNotificationsImplemented':False,
           'selectiveImageUnloadImplemented':False,'windowsThreadpoolImplemented':False,'originalGTAReplayed':False,
           'phoneUsed':False,'gameplayQualified':False,'fpsQualified':False,'longSessionHeatQualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW MULTI IMAGE sole sequential lane '+out.name+'\n')
    def run(command,label):
        command=list(map(str,command));proof['commands'].append(command)
        p=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=120)
        (out/(label+'.log')).write_text(p.stdout+p.stderr);p.check_returncode();return p.stdout
    try:
        for n in names:
            p=out/'sources'/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/n).read_bytes())
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        common=['-O0','-nostdlib','-fno-builtin','-Wl,--no-insert-timestamp','-Wl,--no-gc-sections']
        run([cc,*common,'-DJN_LEAF_PAD=1','-shared','-Wl,--entry,LeafEntry','-Wl,--image-base,0x180000000','-Wl,--out-implib,'+str(out/'leaf.lib'),
             ROOT/'Tests/Fixtures/JsnowImageLeaf.c',ROOT/'Tests/Fixtures/JsnowImageLeaf.def','-lkernel32','-o',out/'leaf.dll'],'leaf-windows')
        run([cc,*common,'-shared','-Wl,--entry,UpperEntry','-Wl,--image-base,0x190000000','-Wl,--out-implib,'+str(out/'upper.lib'),
             ROOT/'Tests/Fixtures/JsnowImageUpper.c',ROOT/'Tests/Fixtures/JsnowImageUpper.def',out/'leaf.lib','-lkernel32','-o',out/'upper.dll'],'upper-windows')
        run([cc,*common,'-Wl,--entry,ImageRoot',ROOT/'Tests/Fixtures/JsnowImageRoot.c',out/'upper.lib',out/'leaf.lib','-lkernel32','-o',out/'root.exe'],'root-windows')
        manifests={};programs=[];defines=[]
        for label in ('leaf','upper','root'):
            src=out/(label+('.exe'if label=='root'else '.dll'));prepared=out/(label+'-prepared')
            m=prepare(src,args.decoder.resolve(),prepared,backend_imports=True,partial=True,allow_exports=label!='root',
                      program_namespace=None if label=='root'else 'jn_'+label)
            assert not m['unsupportedInstructions'];manifests[label]=m
            programs.extend(prepared/n for n in (m['translationUnits'] or {'PreparedProgram.c':None}));pe=PE(src.read_bytes(),True,allow_exports=label!='root')
            if label=='leaf':assert m['nativeDispatchGroups']>1 and len(m['translationUnits'])>1
            if label=='root':
                symbols={}
                for line in run([cc.parent/'llvm-nm','-n',src],label+'-symbols').splitlines():
                    f=line.split()
                    if len(f)==3 and f[2]in('RootRecord','RootCallback'):symbols[f[2]]=int(f[0],16)
                assert len(symbols)==2
                defines+=['-DROOT_RECORD='+hex(symbols['RootRecord']),'-DROOT_CALLBACK='+hex(symbols['RootCallback'])]
            else:
                exports={name:pe.base+e['rva'] for e in m['exports']['entries']for name in e['names']}
                defines+=['-D'+label.upper()+'_COMPUTE='+hex(exports[label.title()+'Compute']),
                          '-D'+label.upper()+'_RECORD='+hex(exports[label.title()+'Record'])]
                if label=='upper':defines+=['-DUPPER_TAIL='+hex(exports['UpperTail'])]
        proof['fixtures']={n:{'inputSHA256':m['inputSHA256'],'instructions':m['reachableInstructions'],
                             'manifestSHA256':sha(out/(n+'-prepared')/'manifest.json')}for n,m in manifests.items()}
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined',
               '-fno-omit-frame-pointer','-I',ROOT/'jsnow/Windows']
        graphics=[]
        for name in ('PreparedGDI.c','PreparedText.m'):
            obj=out/(Path(name).stem+'.o');run(['xcrun','clang',*flags,'-O1','-c',ROOT/'jsnow/Windows'/name,'-o',obj],name+'-build');graphics.append(obj)
        for level in ('O1','O3'):
            binary=out/('check-'+level)
            run(['xcrun','clang',*flags,'-'+level,*defines,*programs,ROOT/'Tests/PreparedMultiImageChecks.c',*graphics,
                 '-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'))
            assert all(result[k]is True for k in ('realExeAndTwoDLLs','crossImageImportsCallsReturnsAndCallback','sameCallerGuestThread',
                       'serializedWorkerCrossImage','linkFailureAtomic','separateProcessImages','nxChangedCodeAndInvalidReturnRejected',
                       'importTailReturned','unsupportedExportsRejected'))
            proof['runs'].append({'optimization':level,**result})
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();objects=[]
        for i,source in enumerate([ROOT/'jsnow/Windows/PreparedPE.c',ROOT/'jsnow/Windows/PreparedWin32.c',*programs]):
            obj=out/('arm64-'+str(i)+'.o')
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
                 '-I',ROOT/'jsnow/Windows','-c',source,'-o',obj],str(i)+'-arm64');objects.append(obj)
        archive=out/'libJsnowMultiImage-arm64.a';run(['xcrun','libtool','-static','-o',archive,*objects],'arm64-archive')
        proof['arm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'arm64-info').strip();proof['arm64CompilationOnly']=True
        assert all(sha(ROOT/n)==h for n,h in proof['sourceSHA256'].items())
        proof['status']='FIXED_BASE_EXE_AND_TWO_DLLS_SHARED_PROCESS_GUARDED_CALLS_VERIFIED_NOT_AUTOMATIC_LOADER_OR_GTA'
        proof['artifactsSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()}
    except BaseException as error:proof['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW MULTI IMAGE DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'runs':proof['runs']}))
if __name__=='__main__':main()
