#!/usr/bin/env python3
"""Prepare and compile the original reached Bink export, without executing it."""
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
from PrepareInstructions import special_instruction


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qualification',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--prior-static-cap-receipt',type=Path,help='Matching static discovery rejection permits doubling the offline cap, up to the existing 65536 hard bound')
    parser.add_argument('--prior-original-export-receipt',type=Path,help='Preserve the previously compiled original graph while admitting the separately qualified RIP XADD')
    parser.add_argument('--rip-xadd-qualification',type=Path)
    parser.add_argument('--environment-qualification',type=Path)
    args=parser.parse_args();out=args.output.resolve();qualified=args.qualification.resolve()
    if out.parent!=BASE or out.exists():raise ValueError('Fresh private intake directory required')
    qualified.relative_to(BASE);q=json.loads(qualified.read_bytes())
    if q['status']!='SELECTED_ORIGINAL_EXPORTS_GUEST_INIT_CALLS_AND_UNSELECTED_REJECTION_VERIFIED_NOT_GTA':
        raise ValueError('Selected original export qualification required')
    sources={**q['sourceSHA256'],'Scripts/prepare_jsnow_gta_bink_export.py':sha(Path(__file__))}
    if any(sha(ROOT/n)!=h for n,h in sources.items()):raise ValueError('Qualified source changed')
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    if sha(decoder)!=q['decoderSHA256']:raise ValueError('Qualified decoder changed')
    live=BASE/'middleware-live-v3/receipt.json';live_data=json.loads(live.read_bytes())
    if live_data['status']!='CURRENT_TELEGRAM_GTA_MIDDLEWARE_RECOVERED_AND_BOUND_FOR_MAC_PREPARATION_NOT_GAMEPLAY':
        raise ValueError('Current Telegram input receipt required')
    path=live.parent/'Source/bink2w64.dll'
    selected=[row for row in live_data['files'] if row['path']=='bink2w64.dll']
    if len(selected)!=1 or selected[0]['sha256']!=sha(path) or selected[0]['bytes']!=path.stat().st_size:
        raise ValueError('Current original Bink input identity mismatch')
    prior=BASE/'middleware-entries-partial-v1/bink2w64-prepared/manifest.json'
    old=json.loads(prior.read_bytes());old_receipt=prior.parent.parent/'receipt.json'
    old_proof=json.loads(old_receipt.read_bytes())
    old_row=next(row for row in old_proof['libraries'] if row['path']=='bink2w64.dll')
    if sha(prior)!=old_row['manifestSHA256'] or old['inputSHA256']!=sha(path):
        raise ValueError('Prior original entry graph identity mismatch')
    boundary=BASE/'gta-vtable-object-startup-v1/receipt.json'
    if sha(boundary)!='fa1d441d0c5779800bac8ee7feb8e10d4302090306ed9e05615f01495addd601':
        raise ValueError('Original reached game boundary changed')
    reached=json.loads(boundary.read_bytes())['result']
    if (reached['missingLibrary'],reached['missingFunction'],reached['stopAddress'])!=('bink2w64.dll','BinkStartAsyncThread','0x140dbb7a2'):
        raise ValueError('Expected reached game call required')
    cap=8192;cap_proof=None
    extension=None;prior_export=None
    extension_args=(args.prior_original_export_receipt,args.rip_xadd_qualification,args.environment_qualification)
    if any(p is not None for p in extension_args):
        if not all(p is not None for p in extension_args) or args.prior_static_cap_receipt is not None:
            raise ValueError('Complete separate instruction/environment evidence and prior graph required')
        prior_path,atomic_path,environment_path=(p.resolve() for p in extension_args)
        for p in (prior_path,atomic_path,environment_path):p.relative_to(BASE)
        prior_export=json.loads(prior_path.read_bytes());atomic=json.loads(atomic_path.read_bytes());environment=json.loads(environment_path.read_bytes())
        if (prior_export['status']!='ORIGINAL_REACHED_BINK_EXPORT_AND_ENTRY_GRAPHS_COMPILED_NOT_LINKED_INITIALIZED_OR_EXECUTED' or
                atomic['status']!='ORIGINAL_BINK_RIP_XADD_MATCHES_INTEL_AND_GUARDED_OWNED_PE_NOT_ORIGINAL_DLL_EXECUTION' or
                environment['status']!='CONFIGURED_ASCII_ENVIRONMENT_QUERY_AND_UTF16_SNAPSHOT_REGRESSION_QUALIFIED_NOT_ORIGINAL_DLL_EXECUTION' or
                prior_export['inputSHA256']!=sha(path) or atomic['originalInputSHA256']!=sha(path) or environment['originalInputSHA256']!=sha(path) or
                atomic['originalExportReceiptSHA256']!=sha(prior_path)):
            raise ValueError('Matching original graph and component qualifications required')
        for receipt,data in ((prior_path,prior_export),(atomic_path,atomic),(environment_path,environment)):
            if not all(sha(receipt.parent/n)==h for n,h in data['artifactSHA256'].items()):
                raise ValueError('Component evidence artifacts changed')
        # Win32 query work followed the atomic test. Those two backend files
        # and this preparation driver were not compiled by the atomic proof;
        # all its actual emitter/core/test sources must still match.
        unused_by_atomic={'jsnow/Windows/PreparedWin32.c','jsnow/Windows/PreparedWin32.h','Scripts/prepare_jsnow_gta_bink_export.py',
            'Scripts/check_jsnow_image_namespace.py','Tests/Fixtures/JsnowLoaderLibrary.c','Tests/PreparedImageNamespaceChecks.c'}
        namespace_compiler={'jsnow/Compiler/PreparePE.py'}
        if not all(row.get('ripAtomicInBothActualLoadedLibraries') for row in q['runs']):
            raise ValueError('Actual loaded-library RIP atomic namespace regression required')
        if any(sha(ROOT/n)!=h for n,h in atomic['sourceSHA256'].items() if n not in unused_by_atomic|namespace_compiler):
            raise ValueError('Qualified atomic implementation changed')
        if any(sha(ROOT/n)!=h for n,h in environment['sourceSHA256'].items()):
            raise ValueError('Qualified environment implementation changed')
        previous_manifest_path=prior_path.parent/'prepared/manifest.json'
        if sha(previous_manifest_path)!=prior_export['manifestSHA256']:raise ValueError('Prior original graph changed')
        prior_export=json.loads(previous_manifest_path.read_bytes())
        if not 8192<prior_export['reachableInstructions']<65536:raise ValueError('Bounded measured original graph required')
        cap=1<<prior_export['reachableInstructions'].bit_length()
        extension=dict(priorOriginalExportReceiptSHA256=sha(prior_path),ripXaddQualificationSHA256=sha(atomic_path),
            environmentQualificationSHA256=sha(environment_path),atomicProofUnusedHistoricalSourceChanges=sorted(
                n for n in unused_by_atomic if n in atomic['sourceSHA256'] and sha(ROOT/n)!=atomic['sourceSHA256'][n]),
            priorOriginalGraphInstructions=prior_export['reachableInstructions'],guestExecutionLimitsChanged=False)
    if args.prior_static_cap_receipt is not None:
        cap_proof=args.prior_static_cap_receipt.resolve();cap_proof.relative_to(BASE)
        previous=json.loads(cap_proof.read_bytes())
        if (previous['status']!='INCOMPLETE' or previous.get('failure')!='ValueError: Reachable code exceeds M3 limit' or
                previous['maximumStaticInstructions'] not in (8192,16384,32768) or previous['inputSHA256']!=sha(path) or
                previous['qualificationSHA256']!=sha(qualified) or previous['decoderSHA256']!=sha(decoder) or
                any(previous['sourceSHA256'].get(n)!=h for n,h in q['sourceSHA256'].items())):
            raise ValueError('Matching measured static discovery cap rejection required')
        cap=previous['maximumStaticInstructions']*2
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):
        raise ValueError('Sole preparation/build lane required')
    out.mkdir(mode=0o700)
    proof=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),sourceSHA256=sources,
        qualificationSHA256=sha(qualified),inputSHA256=sha(path),inputBytes=path.stat().st_size,
        currentTelegramReceiptSHA256=sha(live),priorEntryManifestSHA256=sha(prior),
        priorEntryReceiptSHA256=sha(old_receipt),originalStartupBoundarySHA256=sha(boundary),
        reachedCaller=reached['stopAddress'],selectedExport='BinkStartAsyncThread',decoderSHA256=sha(decoder),
        maximumStaticInstructions=cap,commands=[],originalDLLCodeExecuted=False,originalGameExecuted=False,
        librariesLinked=False,librariesInitialized=False,phoneUsed=False,newLiveTelegramRequest=False,
        gameplayQualified=False,fps120Qualified=False,phone10PercentQualified=False,sixHourHeatQualified=False)
    proof.update(compilationOptimization='O0',compilationIsNotBehaviorOrPerformanceQualification=True,
        ownedSemanticQualificationOptimizationLevels=['O1','O3'])
    if cap_proof is not None:
        proof['measuredStaticCapRejectionSHA256']=sha(cap_proof)
        proof['guestExecutionLimitsChanged']=False
    if extension is not None:proof['qualifiedOriginalGraphExtension']=extension
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW ORIGINAL REACHED BINK EXPORT sole sequential lane '+out.name+'\n')
    def run(command,label):
        command=list(map(str,command));proof['commands'].append(command)
        result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=120)
        (out/(label+'.log')).write_text(result.stdout+result.stderr);result.check_returncode();return result.stdout
    try:
        for name in sources:
            destination=out/'sources'/name;destination.parent.mkdir(parents=True,exist_ok=True)
            destination.write_bytes((ROOT/name).read_bytes())
        if extension is not None:
            # The root atomic proof used ordinary, non-namespaced preparation.
            # Prove that current emission for its exact owned input is still
            # byte-identical, while the new namespace proof covers DLL bounds.
            atomic_manifest=atomic_path.parent/'prepared/manifest.json'
            if sha(atomic_manifest)!=atomic['ownedManifestSHA256']:raise ValueError('Atomic owned graph changed')
            before_atomic=json.loads(atomic_manifest.read_bytes())
            current_atomic=prepare(atomic_path.parent/'owned.exe',decoder,out/'owned-root-emission-regression',backend_imports=True,partial=True)
            if current_atomic['generatedSourceSHA256']!=before_atomic['generatedSourceSHA256']:
                raise ValueError('Root atomic test code emission changed')
            proof['qualifiedOriginalGraphExtension']['ownedAtomicRootEmissionByteIdentical']=True
            proof['qualifiedOriginalGraphExtension']['namespaceCompilerRequalifiedByLoadedLibraryRuns']=True
        folder=out/'prepared'
        manifest=prepare(path,decoder,folder,backend_imports=True,partial=True,maximum_instructions=cap,
            entry_startup=True,allow_exports=True,program_namespace='jn_bink',loaded_module_name='bink2w64.dll',
            preserve_delay_import_metadata=True,preserve_chained_unwind_metadata=True,
            preserve_v2_unwind_metadata=True,preserve_xfg_fallback_metadata=True,
            selected_export_roots=['BinkStartAsyncThread'])
        old_ops=old['operations'];ops={str(rva):op for rva,op in manifest['operations'].items()}
        if not all(ops.get(rva)==op for rva,op in old_ops.items()):raise ValueError('Prior entry graph changed')
        if prior_export is not None:
            changed=[]
            for rva,op in prior_export['operations'].items():
                if ops.get(rva)==op:continue
                body=special_instruction(op,0x180000000+int(rva))
                if op.get('control')!='unsupported' or not op['bytes'].startswith('f00fc11d') or not body:
                    raise ValueError('Previously prepared original operation changed outside qualified RIP XADD')
                expected={key:value for key,value in op.items() if key!='control'}
                expected.update(special=body,successors=[int(rva)+op['length']])
                if ops.get(rva)!=expected:raise ValueError('Unexpected RIP XADD lowering')
                changed.append(int(rva))
            if changed!=[0x4d3b4]:raise ValueError('Exact original Bink atomic admission required')
            proof['qualifiedOriginalGraphExtension'].update(changedPriorOperations=changed,
                addedOperations=len(set(ops)-set(prior_export['operations'])),allOtherPriorOperationsPreserved=True)
        roots=manifest['selectedExportRoots']
        if len(roots)!=1 or roots[0]['rva']!=0x22890:raise ValueError('Unexpected original export identity')
        added={rva:op for rva,op in ops.items() if rva not in old_ops}
        imports=manifest['imports'];calls=[]
        for rva,op in sorted(added.items(),key=lambda pair:int(pair[0])):
            if 'importSlot' in op:
                calls.append(dict(rva=int(rva),bytes=op['bytes'],importSlot=op['importSlot'],
                    **{key:imports[op['importSlot']][key] for key in ('library','name')}))
        proof.update(manifestSHA256=sha(folder/'manifest.json'),staticRootPolicy=manifest['staticRootPolicy'],
            selectedExportRoots=roots,reachableInstructions=manifest['reachableInstructions'],
            retainedEntryInstructions=len(old_ops),priorEntryGraphPreserved=True,addedInstructions=len(added),
            addedStaticImportCalls=calls,unsupportedInstructions=manifest['unsupportedInstructions'],
            addedUnsupportedInstructions=[row for row in manifest['unsupportedInstructions'] if str(row['rva']) in added],
            interpreterFallbackAvailable=manifest['interpreterFallbackAvailable'],runtimeCodeGeneration=manifest['runtimeCodeGeneration'])
        mac_sdk=run(['xcrun','--sdk','macosx','--show-sdk-path'],'mac-sdk').strip()
        ios_sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'ios-sdk').strip()
        units=list(manifest['translationUnits']) or ['PreparedProgram.c']
        # This stage only checks that the original graph compiles for both
        # architectures. Optimizing unlinked/unexecuted library units is not a
        # runtime test. The separately run owned semantics remain O1/O3.
        for target,sdk,extra in [('mac',mac_sdk,['-O0']),
                                 ('arm64',ios_sdk,['-O0','-target','arm64-apple-ios18.0'])]:
            objects=[]
            for i,name in enumerate(units):
                obj=out/(target+'-'+str(i)+'.o');objects.append(obj)
                run(['xcrun','clang','-std=c11','-Wall','-Wextra','-Werror',*extra,'-isysroot',sdk,
                    '-I',ROOT/'jsnow/Windows','-c',folder/name,'-o',obj],target+'-'+str(i))
            archive=out/('libOriginalBink-'+target+'.a')
            run(['xcrun','libtool','-static','-o',archive,*objects],target+'-archive')
            proof[target+'ArchiveSHA256']=sha(archive)
        if sha(path)!=proof['inputSHA256'] or any(sha(ROOT/n)!=h for n,h in sources.items()):
            raise ValueError('Original input or qualified source changed')
        proof.update(nativeCompilationPerformed=True,arm64CompilationOnly=True,
            status='ORIGINAL_REACHED_BINK_EXPORT_AND_ENTRY_GRAPHS_COMPILED_NOT_LINKED_INITIALIZED_OR_EXECUTED')
    except BaseException as error:
        proof['failure']=type(error).__name__+': '+str(error);raise
    finally:
        proof['finishedUTC']=datetime.now(timezone.utc).isoformat()
        proof['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW ORIGINAL REACHED BINK EXPORT DONE '+proof['status']+' lane released\n')
    print(json.dumps({key:proof[key] for key in ('status','reachableInstructions','addedInstructions','addedStaticImportCalls','addedUnsupportedInstructions')}))


if __name__=='__main__':main()
