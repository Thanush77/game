#!/usr/bin/env python3
"""Qualify real loaded-image lookup; not module reference/unload or GTA."""
import argparse,hashlib,json,subprocess,sys,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare,PE
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--decoder',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--renamed-leaf',action='store_true',help='Qualify explicit loaded identity against an unchanged DLL with a different internal export name')
    parser.add_argument('--relocated-libraries',action='store_true',help='Qualify data-only offline placement of two same-preferred-base DLLs')
    parser.add_argument('--selected-export-roots',action='store_true',help='Qualify exact original exports added to entry/TLS discovery; unselected exports stay unavailable')
    args=parser.parse_args()
    if args.selected_export_roots and (args.renamed_leaf or args.relocated_libraries):
        parser.error('Selected-export qualification is a separate profile')
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=['Scripts/check_jsnow_image_namespace.py','Tests/PreparedImageNamespaceChecks.c','Tests/Fixtures/JsnowNamespaceRoot.c','Tests/Fixtures/JsnowLoaderLibrary.c',
           *['jsnow/Windows/'+n for n in ('PreparedPE.c','PreparedPE.h','PreparedImageLifecycle.inc','PreparedImageNamespace.inc','PreparedSimpleCallbacks.inc','PreparedAddressSpace.h','PreparedWin32.c','PreparedWin32.h','PreparedGDI.c','PreparedGDI.h','PreparedText.m')],
           *['jsnow/Compiler/'+p.name for p in (ROOT/'jsnow/Compiler').glob('*.py')]]
    # Seal local transitive C/header/data includes as well as direct units.
    names=sorted(set(names+['Scripts/generate_aot_block_replay.py']+
        [str(p.relative_to(ROOT)) for p in (ROOT/'jsnow/Windows').rglob('*') if p.is_file() and p.suffix in ('.h','.c','.m','.inc')]))
    proof={'status':'INCOMPLETE','commands':[],'runs':[],'sourceSHA256':{n:sha(ROOT/n)for n in names},'decoderSHA256':sha(args.decoder),
           'borrowedModuleLookupOnly':True,'selectiveUnloadImplemented':False,'referenceAccountingIntegrated':False,
           'threadpoolReleaseExportAdded':False,'originalGTAReplayed':False,'phoneUsed':False,'gameplayQualified':False,'fpsQualified':False,'longSessionHeatQualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW IMAGE NAMESPACE sole sequential lane '+out.name+'\n')
    def run(command,label):
        command=list(map(str,command));proof['commands'].append(command)
        p=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=120)
        (out/(label+'.log')).write_text(p.stdout+p.stderr);p.check_returncode();return p.stdout
    try:
        for n in names:
            p=out/'sources'/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/n).read_bytes())
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        if args.selected_export_roots:
            class NoExportSourceRead:
                def read_bytes(self):raise AssertionError('Invalid selected-export options read source')
            rejected=0;fresh=out/'invalid-selected-exports-must-not-exist'
            def reject_selected(value,source=None,**overrides):
                nonlocal rejected
                options=dict(backend_imports=True,partial=True,entry_startup=True,allow_exports=True,program_namespace='jn_selected_probe')
                options.update(overrides)
                try:prepare(source if source is not None else NoExportSourceRead(),args.decoder.resolve(),fresh,selected_export_roots=value,**options)
                except ValueError:rejected+=1
                else:raise AssertionError('Invalid selected-export request accepted')
                assert not fresh.exists()
            for invalid in (True,False,0,1,'LoaderLeaf',b'LoaderLeaf',{},[],(),[1],[True],[None],[[]],[''],['x\0y'],['has space'],['\u00e9'],['x'*128],['same','same'],['x'+str(i) for i in range(65)]):
                reject_selected(invalid)
            for overrides in (dict(entry_startup=False),dict(partial=False),dict(backend_imports=False),dict(allow_exports=False),dict(program_namespace=None),dict(large_image=True),dict(execution_windows=[]),dict(execution_entry_roots=[])):
                reject_selected(['LoaderLeaf'],**overrides)
            proof['rejectedSelectedExportRequests']=rejected
        if args.renamed_leaf:
            class NoSourceRead:
                def read_bytes(self):raise AssertionError('Rejected identity options read source bytes')
            rejected=0;fresh=out/'invalid-identity-must-not-exist'
            def reject_identity(value,**overrides):
                nonlocal rejected
                options=dict(backend_imports=True,partial=True,allow_exports=True,program_namespace='jn_identity_probe')
                options.update(overrides)
                try:prepare(NoSourceRead(),args.decoder.resolve(),fresh,loaded_module_name=value,**options)
                except ValueError:rejected+=1
                else:raise AssertionError('Invalid loaded identity accepted')
                assert not fresh.exists()
            for invalid in (False,True,0,1,[],{},b'owned.dll','','../owned.dll','C:\\owned.dll',
                            'owned','owned.dll\0tail','\u00e9.dll','\u0130.dll','\u0131.dll','\u017f.dll','\u212a.dll',
                            'a'*124+'.dll','kernel32.dll','KERNEL32.DLL'):
                reject_identity(invalid)
            for overrides in (dict(partial=False),dict(backend_imports=False),dict(allow_exports=False),
                              dict(program_namespace=None),dict(large_image=True)):
                reject_identity('loader-leaf.dll',**overrides)
            proof['rejectedLoadedIdentityOptions']=rejected
        common=['-O0','-nostdlib','-fno-builtin','-Wl,--no-insert-timestamp','-Wl,--no-gc-sections']
        if args.relocated_libraries:common+=['-DJN_DATA_POINTERS=1']
        if args.selected_export_roots:common+=['-DJN_UNSELECTED_EXPORT=1']
        programs=[];defines=[];proof['fixtures']={}
        if args.relocated_libraries:defines+=['-DJN_RELOCATED_LIBRARIES=1']
        if args.selected_export_roots:defines+=['-DJN_SELECTED_EXPORT_ROOTS=1']
        for tag,name in ((1,'leaf'),(2,'upper')):
            dll=out/('loader-'+name+'.dll');definition=out/(name+'.def')
            renamed=args.renamed_leaf and tag==1
            built_dll=out/'internal-leaf.dll' if renamed else dll
            built_import=out/'internal-leaf.lib' if renamed else out/(name+'.lib')
            definition.write_text('EXPORTS\n Loader'+name.title()+'Entry @5\n Loader'+name.title()+' @7\n LoaderRecord @9 DATA\n Forwarded=KERNEL32.GetCurrentProcessId @11\n'+(' LoaderUnselected @13\n LoaderRipCounter @15 DATA\n' if args.selected_export_roots else ''))
            run([cc,*common,'-shared','-DJN_LIBRARY_TAG='+str(tag),'-Wl,--entry,Loader'+name.title()+'Entry',
                 '-Wl,--image-base,'+('0x180000000'if tag==1 or args.relocated_libraries else '0x190000000'),'-Wl,--out-implib,'+str(built_import),
                 ROOT/'Tests/Fixtures/JsnowLoaderLibrary.c',definition,*([out/'leaf.lib']if tag==2 else []),'-lkernel32','-o',built_dll],name+'-windows')
            if renamed:
                shutil.copyfile(built_dll,dll)
                alias=out/'leaf-requested-import.def'
                alias.write_text('LIBRARY loader-leaf.dll\nEXPORTS\n LoaderLeaf @7\n')
                dlltool=cc.parent/'x86_64-w64-mingw32-dlltool'
                run([dlltool,'-m','i386:x86-64','-d',alias,'-l',out/'leaf.lib'],'leaf-requested-import')
                proof['requestedImportToolSHA256']=sha(dlltool)
            loaded_options={'loaded_module_name':'LoAdEr-LeAf.DlL'} if renamed else {}
            if args.relocated_libraries:loaded_options['prepared_load_base']=0x170000000 if tag==1 else 0x190000000
            if args.selected_export_roots:
                loaded_options.update(entry_startup=True,selected_export_roots=['Loader'+name.title()])
            prepared=out/(name+'-prepared');m=prepare(dll,args.decoder.resolve(),prepared,backend_imports=True,partial=True,allow_exports=True,program_namespace='jn_loader_'+name,**loaded_options)
            if args.selected_export_roots:
                original_pe=PE(dll.read_bytes(),True,allow_exports=True)
                selected=next(e for e in original_pe.exports['entries'] if 'Loader'+name.title() in e['names'])
                omitted=next(e for e in original_pe.exports['entries'] if 'LoaderUnselected' in e['names'])
                assert m['selectedExportRoots']==[dict(name='Loader'+name.title(),rva=selected['rva'],ordinal=selected['ordinal'])]
                assert selected['rva'] in m['operations'] and omitted['rva'] not in m['operations']
                assert m['staticRootPolicy']=='entry-and-TLS-only-plus-selected-original-exports'
                baseline_dir=out/(name+'-entry-only')
                baseline=prepare(dll,args.decoder.resolve(),baseline_dir,backend_imports=True,partial=True,entry_startup=True,allow_exports=True,program_namespace='jn_entry_'+name)
                assert 'selectedExportRoots' not in baseline and baseline['staticRootPolicy']=='entry-and-TLS-only'
                assert selected['rva'] not in baseline['operations']
                assert all(m['operations'][rva]==op for rva,op in baseline['operations'].items())
                default_dir=out/(name+'-metadata-default')
                default=prepare(dll,args.decoder.resolve(),default_dir,backend_imports=True,partial=True,allow_exports=True,program_namespace='jn_default_'+name)
                assert default['staticRootPolicy']=='entry-and-metadata' and 'selectedExportRoots' not in default
                assert omitted['rva'] in default['operations']
                assert any(op['bytes']=='cc' for op in default['unsupportedInstructions'])
                for invalid in (['Missing'],['loader'+name.title()],['LoaderRecord'],['Forwarded']):
                    reject_selected(invalid,dll)
                if tag==1:
                    # An intentionally selected unsupported body remains an
                    # explicit stop; selection never converts it into success.
                    stop_dir=out/'selected-trap'
                    stop=prepare(dll,args.decoder.resolve(),stop_dir,backend_imports=True,partial=True,entry_startup=True,allow_exports=True,program_namespace='jn_trap',selected_export_roots=['LoaderUnselected'])
                    assert stop['operations'][omitted['rva']]['control']=='unsupported'
                    assert stop['operations'][omitted['rva']]['bytes']=='cc'
                proof['rejectedSelectedExportRequests']=rejected
                proof['fixtures'][name+'SelectedExports']=dict(selected=m['selectedExportRoots'],unselectedRVA=omitted['rva'],defaultManifestSHA256=sha(default_dir/'manifest.json'),entryOnlyManifestSHA256=sha(baseline_dir/'manifest.json'))
            if renamed:
                assert m['exports']['module'].lower()=='internal-leaf.dll'
                assert m['loadedModuleIdentity']['requestedName']=='LoAdEr-LeAf.DlL'
                assert m['inputSHA256']==sha(built_dll)==sha(dll)
                old_default=out/'leaf-default-prepared'
                default=prepare(dll,args.decoder.resolve(),old_default,backend_imports=True,partial=True,allow_exports=True,program_namespace='jn_default_leaf')
                assert 'loadedModuleIdentity' not in default
                assert '"internal-leaf.dll",jn_default_leaf_original' in (old_default/'PreparedProgram.c').read_text()
                assert default['imports']==m['imports'] and default['exports']==m['exports']
                if not args.relocated_libraries:assert default['operations']==m['operations']
                proof['renamedLeaf']={'originalDLLSHA256':sha(built_dll),'renamedDLLSHA256':sha(dll),
                    'internalExportModuleName':m['exports']['module'],'requestedName':m['loadedModuleIdentity']['requestedName'],
                    'defaultIdentityUnchanged':True,'defaultManifestSHA256':sha(old_default/'manifest.json')}
            assert not m['unsupportedInstructions'];programs.extend(prepared/n for n in (m['translationUnits']or{'PreparedProgram.c':None}))
            pe=PE(dll.read_bytes(),True,allow_exports=True)
            base=m['preparedImagePlacement']['loadBase'] if args.relocated_libraries else pe.base
            exports={label:base+e['rva']for e in m['exports']['entries']for label in e['names']}
            if args.relocated_libraries:
                assert m['preparedImagePlacement']['preferredBase']==0x180000000
                assert m['descriptorVersion']==3 and m['preparedImagePlacement']['records']
                proof['fixtures'][name+'Placement']=m['preparedImagePlacement']
            defines+=['-D'+name.upper()+'_RECORD='+hex(exports['LoaderRecord'])]
            if tag==1:defines+=['-DLEAF_COMPUTE='+hex(exports['LoaderLeaf'])]
            proof['fixtures'][name]={'inputSHA256':sha(dll),'manifestSHA256':sha(prepared/'manifest.json')}
        exe=out/'root.exe';run([cc,*common,'-DJN_LEAF_ORDINAL=7',*(['-DJN_EXPECT_LEAF_BASE=0x170000000ULL'] if args.relocated_libraries else []),'-Wl,--entry,NamespaceRoot',ROOT/'Tests/Fixtures/JsnowNamespaceRoot.c',out/'upper.lib','-lkernel32','-o',exe],'root-windows')
        prepared=out/'root-prepared';m=prepare(exe,args.decoder.resolve(),prepared,backend_imports=True,partial=True)
        assert not m['unsupportedInstructions'];programs.extend(prepared/n for n in (m['translationUnits']or{'PreparedProgram.c':None}))
        symbols={}
        for line in run([cc.parent/'llvm-nm','-n',exe],'root-symbols').splitlines():
            f=line.split()
            if len(f)==3 and f[2]in('NamespaceRecord','LoaderLog'):symbols[f[2]]=int(f[0],16)
        assert len(symbols)==2;defines+=['-DROOT_RECORD='+hex(symbols['NamespaceRecord']),'-DROOT_LOG='+hex(symbols['LoaderLog'])]
        proof['fixtures']['root']={'inputSHA256':sha(exe),'manifestSHA256':sha(prepared/'manifest.json')}
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-fno-omit-frame-pointer','-I',ROOT/'jsnow/Windows']
        graphics=[]
        for name in ('PreparedGDI.c','PreparedText.m'):
            obj=out/(Path(name).stem+'.o');run(['xcrun','clang',*flags,'-O1','-c',ROOT/'jsnow/Windows'/name,'-o',obj],name+'-build');graphics.append(obj)
        for level in ('O1','O3'):
            binary=out/('check-'+level)
            run(['xcrun','clang',*flags,'-'+level,*defines,*programs,ROOT/'Tests/PreparedImageNamespaceChecks.c',*graphics,
                 '-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'));assert all(value for key,value in result.items()if key!='gameplay')
            proof['runs'].append({'optimization':level,**result})
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();objects=[]
        for i,source in enumerate([ROOT/'jsnow/Windows/PreparedPE.c',ROOT/'jsnow/Windows/PreparedWin32.c',*programs]):
            obj=out/('arm64-'+str(i)+'.o')
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,'-I',ROOT/'jsnow/Windows','-c',source,'-o',obj],str(i)+'-arm64');objects.append(obj)
        archive=out/'libJsnowImageNamespace-arm64.a';run(['xcrun','libtool','-static','-o',archive,*objects],'arm64-archive')
        proof['arm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'arm64-info').strip();proof['arm64CompilationOnly']=True
        assert all(sha(ROOT/n)==h for n,h in proof['sourceSHA256'].items())
        proof['status']=('SELECTED_ORIGINAL_EXPORTS_GUEST_INIT_CALLS_AND_UNSELECTED_REJECTION_VERIFIED_NOT_GTA' if args.selected_export_roots else
            'OFFLINE_DATA_RELOCATED_DLLS_REAL_INITIALIZATION_CALLS_AND_REJECTIONS_VERIFIED_NOT_GTA' if args.relocated_libraries else
            'EXPLICIT_LOADED_DLL_IDENTITY_INIT_IMPORTS_AND_LOOKUPS_VERIFIED_ORIGINAL_BYTES_UNCHANGED_NOT_GTA' if args.renamed_leaf else
            'PRELINKED_MODULE_NAMESPACE_AND_REAL_GUEST_EXPORT_LOOKUPS_VERIFIED_NOT_REFERENCE_UNLOAD_OR_GTA')
        proof['artifactsSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()}
    except BaseException as error:proof['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW IMAGE NAMESPACE DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'runs':proof['runs']}))
if __name__=='__main__':main()
