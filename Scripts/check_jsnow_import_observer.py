#!/usr/bin/env python3
"""Qualify opt-in terminal import observation; optionally observe one original DLL."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--original',choices=['asiloader','launc'])
    p.add_argument('--modern-critical-profile',action='store_true',
        help='Use the already qualified modern lock profile for the original-DLL diagnostic only')
    args=p.parse_args();out=args.output.resolve()
    if args.modern_critical_profile and not args.original:raise ValueError('Original-library diagnostic required for this profile')
    if out.parent!=BASE or out.exists():raise ValueError('Fresh private output required')
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):
        raise ValueError('Sole build lane occupied')
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    if sha(decoder)!='b6cd58a90511c0785a804caf12f860600c4bb7c37f6e9c69312483fe415ecf5d':raise ValueError('Qualified decoder required')
    names={'Scripts/check_jsnow_import_observer.py','Tests/Fixtures/JsnowImportObserver.c','Tests/PreparedImportObserverChecks.c'}
    names|={str(f.relative_to(ROOT)) for f in (ROOT/'Experiments/JSNOWImportObserver').glob('*') if f.suffix in ('.c','.h')}
    names|={str(f.relative_to(ROOT)) for f in (ROOT/'jsnow/Windows').glob('*') if f.suffix in ('.c','.h','.inc','.m')}
    names|={str(f.relative_to(ROOT)) for f in (ROOT/'jsnow/Compiler').glob('*.py')}
    out.mkdir(mode=0o700)
    r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),sourceSHA256={n:sha(ROOT/n) for n in sorted(names)},
        decoderSHA256=sha(decoder),commands=[],checks=[],diagnosticOnly=True,productionLoaderChanged=False,
        originalGameExecuted=False,phoneUsed=False,gameplayQualified=False,fps120Qualified=False,
        phone10PercentQualified=False,sixHourHeatQualified=False,originalDLLInitializationQualifiedForGTA=False,
        diagnosticModernCriticalProfile=args.modern_critical_profile)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW TERMINAL IMPORT OBSERVATION sole sequential lane '+out.name+'\n')
    def run(command,label,timeout=180):
        command=list(map(str,command));r['commands'].append(command)
        a=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=timeout)
        (out/(label+'.stdout')).write_text(a.stdout);(out/(label+'.stderr')).write_text(a.stderr)
        a.check_returncode();return a.stdout
    try:
        for name in names:
            f=out/'sources'/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes((ROOT/name).read_bytes())
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        sdk=run(['xcrun','--sdk','macosx','--show-sdk-path'],'mac-sdk').strip()
        inc=['-I',ROOT/'jsnow/Windows','-I',ROOT/'Experiments/JSNOWImportObserver']
        flags=['-std=c11','-Wall','-Wextra','-Werror','-isysroot',sdk,'-fsanitize=address,undefined',
            '-fno-sanitize-recover=all','-fno-omit-frame-pointer',*inc]
        shared=[]
        for name in ['PreparedWin32.c','PreparedGDI.c','PreparedText.m']:
            obj=out/(Path(name).stem+'.o');shared.append(obj)
            run(['xcrun','clang',*flags,'-O1','-c',ROOT/'jsnow/Windows'/name,'-o',obj],name+'-build')
        observer=out/'observer.o'
        run(['xcrun','clang',*flags,'-O1','-c',ROOT/'Experiments/JSNOWImportObserver/DiagnosticImports.c','-o',observer],'observer-build')
        shared.append(observer)
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation']
        source=ROOT/'Tests/Fixtures/JsnowImportObserver.c';exe=out/'observer-root.exe'
        common=['-O0','-nostdlib','-fno-builtin','-Wl,--no-insert-timestamp']
        run([cc,*common,'-Wl,--entry,ObserverRoot',source,'-lkernel32','-o',exe],'owned-root-windows')
        root=out/'root-prepared';root_m=prepare(exe,decoder,root,backend_imports=True,partial=True)
        assert not root_m['unsupportedInstructions']
        definition=out/'observer.def';definition.write_text('EXPORTS\n ObserverRecord DATA\n')
        dll=out/'observer.dll'
        run([cc,*common,'-shared','-DJN_OBSERVER_DLL=1','-Wl,--entry,ObserverEntry',source,definition,'-lkernel32','-o',dll],'owned-dll-windows')
        prepared=out/'owned-prepared';m=prepare(dll,decoder,prepared,backend_imports=True,partial=True,
            entry_startup=True,allow_exports=True,program_namespace='jn_observer')
        assert not m['unsupportedInstructions']
        export=next(e for e in m['exports']['entries'] if 'ObserverRecord' in e['names'])
        # The generated immutable descriptor supplies its actual preferred base.
        sys.path.insert(0,str(ROOT/'jsnow/Compiler'));from PreparePE import PE
        address=PE(dll.read_bytes(),True,allow_exports=True).base+export['rva']
        units=[root/n for n in (root_m['translationUnits'] or {'PreparedProgram.c':None})]
        owned_units=[prepared/n for n in (m['translationUnits'] or {'PreparedProgram.c':None})]
        for level in ['O1','O3']:
            binary=out/('owned-'+level)
            run(['xcrun','clang',*flags,'-'+level,'-DOBSERVER_RECORD='+hex(address),*units,*owned_units,
                ROOT/'Tests/PreparedImportObserverChecks.c',*shared,*frameworks,'-o',binary],'owned-'+level+'-build')
            check=json.loads(run([binary],'owned-'+level+'-check'))
            assert all(check[k] for k in ['strictLinkRejectsUnknown','unusedTerminalImportNeverCalled',
                'actualDLLInitializerExecuted','realKnownAPIExecuted','unknownAPIStoppedBeforeOutputOrSuccess'])
            r['checks'].append(dict(optimization=level,**check))
        r['ownedQualificationPassed']=True
        if args.original:
            original=BASE/'middleware-dependencies-phone-v1/Source'/(args.original+'.dll')
            historical=BASE/'middleware-dependencies-phone-v1/receipt.json'
            h=json.loads(historical.read_bytes());r['originalIntakeReceiptSHA256']=sha(historical)
            candidates=[row for row in h['files'] if row['path']==args.original+'.dll']
            assert len(candidates)==1 and candidates[0]['sha256']==sha(original)
            r['originalInputSHA256']=sha(original);r['originalName']=original.name
            original_prepared=out/'original-prepared'
            profile=dict(backend_imports=True,partial=True,entry_startup=True,allow_exports=True,
                program_namespace='jn_original_probe',loaded_module_name=original.name,
                preserve_delay_import_metadata=True,preserve_chained_unwind_metadata=True,
                preserve_v2_unwind_metadata=True,preserve_xfg_fallback_metadata=True,
                maximum_instructions=16384 if args.original=='launc' else 8192)
            actual=prepare(original,decoder,original_prepared,**profile)
            r['originalManifestSHA256']=sha(original_prepared/'manifest.json')
            r['originalStaticInstructionCount']=actual['reachableInstructions']
            r['originalStaticUnsupportedCount']=len(actual['unsupportedInstructions'])
            objects=[]
            for i,n in enumerate(actual['translationUnits'] or {'PreparedProgram.c':None}):
                obj=out/('original-'+str(i)+'.o');objects.append(obj)
                run(['xcrun','clang',*flags,'-O0','-c',original_prepared/n,'-o',obj],'original-'+str(i)+'-build')
            binary=out/'original-probe'
            run(['xcrun','clang',*flags,'-O1','-DJN_ORIGINAL_PROGRAM=jn_original_probe_program',
                '-DJN_DIAGNOSTIC_MODERN_CRITICAL='+str(int(args.modern_critical_profile)),*units,*objects,
                ROOT/'Experiments/JSNOWImportObserver/OriginalLibraryProbe.c',*shared,*frameworks,'-o',binary],'original-link')
            result=json.loads(run([binary],'original-observation',timeout=30));r['originalObservation']=result
            assert result['mapped']==0 and result['linked']==0 and result['scheduled']==0
            assert sha(original)==r['originalInputSHA256']
            r['originalDLLInvestigatedInOwnedProcess']=True
        ios=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'ios-sdk').strip()
        for i,f in enumerate([ROOT/'Experiments/JSNOWImportObserver/DiagnosticImports.c',*owned_units,*units]):
            run(['xcrun','clang','-std=c11','-O1','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
                '-isysroot',ios,*inc,'-c',f,'-o',out/('arm64-'+str(i)+'.o')],'arm64-'+str(i))
        r['arm64CompilationOnly']=True
        assert all(sha(ROOT/n)==v for n,v in r['sourceSHA256'].items())
        r['status']='TERMINAL_IMPORT_OBSERVER_QUALIFIED_AND_ORIGINAL_DLL_BOUNDARY_RECORDED_NOT_GTA' if args.original else 'TERMINAL_IMPORT_OBSERVER_QUALIFIED_NOT_ORIGINAL_GAMEPLAY'
    except BaseException as e:
        r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['artifactSHA256']={str(f.relative_to(out)):sha(f) for f in out.rglob('*') if f.is_file() and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2,sort_keys=True)+'\n')
        with lane.open('a')as f:f.write('JSNOW TERMINAL IMPORT OBSERVATION DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k] for k in ['status','checks','originalObservation'] if k in r}))

if __name__=='__main__':main()
