#!/usr/bin/env python3
"""Re-run one source-verified library initializer in the existing owned root.

This is a diagnostic, not GTA gameplay. It never changes the source library,
patches instructions, changes execution limits or provides missing API answers.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT/'Reports/local/jsnow-gta-intake-20261109/original-asiloader-observation-v5'
PREPARED = ROOT/'Reports/local/jsnow-library-fls-20261210/original-reprepare-v3'
SOURCE = ROOT/'Reports/local/jsnow-gta-intake-20261109/middleware-dependencies-phone-v1/Source/asiloader.dll'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--owned-command-line', action='store_true',
        help='Configure the explicit owned-root diagnostic command line; never a GTA launch string')
    parser.add_argument('--owned-locale', action='store_true',
        help='Configure en-US for the owned diagnostic, not for GTA')
    parser.add_argument('--owned-module-path', action='store_true',
        help='Configure the owned test root module identity and path')
    parser.add_argument('--mac-reference-cpu', action='store_true',
        help='Use the historical Mac reference CPU profile for this diagnostic only')
    parser.add_argument('--reuse-generated', type=Path,
        help='Reuse generated library objects from a completed local observation')
    parser.add_argument('--reuse-prepared', type=Path,
        help='Preparation used to build the cached objects (default: original preparation)')
    parser.add_argument('--observed-indirect', action='store_true',
        help='Use the source-verified preparation of the previously observed indirect-call target')
    parser.add_argument('--prepared-dir', type=Path, help='A source-verified indirect preparation')
    parser.add_argument('--root-observation', type=Path, help='Observation proving the latest added indirect target')
    args = parser.parse_args()
    if args.owned_module_path and not args.owned_command_line:
        parser.error('--owned-module-path requires the matching --owned-command-line')
    if bool(args.prepared_dir)!=bool(args.root_observation) or (args.prepared_dir and args.observed_indirect):
        parser.error('Specify both --prepared-dir and --root-observation, or --observed-indirect')
    if args.reuse_prepared and not args.reuse_generated:
        parser.error('--reuse-prepared requires --reuse-generated')
    out = args.output.resolve(); out.relative_to(ROOT/'Reports/local')
    history = json.loads((HISTORY/'receipt.json').read_text())
    previous = json.loads((HISTORY/'original-prepared/manifest.json').read_text())
    prepared = args.prepared_dir.resolve() if args.prepared_dir else PREPARED.parent/'original-indirect-v3' if args.observed_indirect else PREPARED
    prepared.relative_to(ROOT/'Reports/local')
    current = json.loads((prepared/'manifest.json').read_text())
    if digest(SOURCE) != history['originalInputSHA256']:
        raise ValueError('Original source does not match the historical receipt')
    if args.observed_indirect or args.prepared_dir:
        proof=json.loads(((prepared/'observed-root-proof.json') if args.prepared_dir else (PREPARED.parent/'indirect-preparation-v3.json')).read_text())
        observed=args.root_observation.resolve() if args.root_observation else PREPARED.parent/'original-observation-v4/receipt.json'
        observed.relative_to(ROOT/'Reports/local')
        if not proof['unchangedPriorOperations'] or proof['sourceSHA256']!=digest(SOURCE) or \
           proof['newManifestSHA256']!=digest(prepared/'manifest.json') or proof['observationSHA256']!=digest(observed):
            raise ValueError('Indirect preparation provenance mismatch')
        old_ops=previous['operations'];new_ops=current['operations']
        if any(new_ops.get(k)!=v for k,v in old_ops.items()): raise ValueError('Prior operations changed')
        if not current['executionEntryRoots'] or current['executionEntryRoots'][-1]!={'rva':proof['rootRVA'],'provenanceSHA256':proof['observationSHA256']}:
            raise ValueError('Unexpected entry roots')
        sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
        from PreparePE import PE
        image=PE(SOURCE.read_bytes(),True,allow_exports=True,preserve_delay_import_metadata=True,
            preserve_chained_unwind_metadata=True,preserve_v2_unwind_metadata=True,preserve_xfg_fallback_metadata=True)
        windows=current['executionCodeWindows']
        if not any(w['rva']<=proof['rootRVA']<w['rva']+w['bytes'] for w in windows):
            raise ValueError('Prepared window does not match observed root')
        for window in windows:
            if hashlib.sha256(image.read(window['rva'],window['bytes'],5)).hexdigest()!=window['sha256']:
                raise ValueError('Prepared window does not match original executable bytes')
    else:
        for key in ('translationUnits', 'reachableInstructions', 'unsupportedInstructions'):
            if current[key] != previous[key]: raise ValueError('Preparation mismatch: '+key)
    for name, expected in current['translationUnits'].items():
        if digest(prepared/name) != expected: raise ValueError('Changed generated unit: '+name)
    retained = ('root-prepared/PreparedProgram.c', 'PreparedGDI.o', 'PreparedText.o', 'observer.o')
    for name in retained:
        if digest(HISTORY/name) != history['artifactSHA256'][name]: raise ValueError('Changed historical fixture: '+name)
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    processes = subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()
    if any(Path(name.strip()).name in busy for name in processes): raise RuntimeError('Build lane occupied')
    out.mkdir(parents=True, exist_ok=False)
    sources = [ROOT/'jsnow/Windows/PreparedPE.c', ROOT/'jsnow/Windows/PreparedPE.h',
        ROOT/'jsnow/Windows/PreparedImageLifecycle.inc', ROOT/'jsnow/Windows/PreparedWin32.c',
        ROOT/'jsnow/Windows/PreparedWin32.h', ROOT/'Experiments/JSNOWImportObserver/OriginalLibraryProbe.c', Path(__file__)]
    report = {'status':'INCOMPLETE', 'priorReceiptSHA256':digest(HISTORY/'receipt.json'),
        'sourceLibrarySHA256':digest(SOURCE), 'preparedManifestSHA256':digest(prepared/'manifest.json'),
        'sourceSHA256':{str(p.relative_to(ROOT)):digest(p) for p in sources}, 'commands':[],
        'scope':'Original library initializer in owned root, not original GTA or gameplay',
        'primaryFlsProfile':True, 'modernCriticalProfile':True,
        'ownedDiagnosticCommandLine':args.owned_command_line, 'ownedDiagnosticLocale':args.owned_locale,
        'ownedDiagnosticModulePath':args.owned_module_path,
        'macReferenceCPU':args.mac_reference_cpu,
        'phoneUsed':False, 'gameplayQualified':False}
    lane = ROOT/'Reports/local/wine-pipeline.log'
    def run(command, label, timeout=180):
        command = list(map(str,command)); report['commands'].append(command)
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        (out/(label+'.log')).write_text(result.stdout+result.stderr)
        result.check_returncode(); return result.stdout
    with lane.open('a') as f: f.write('\n'+datetime.now(timezone.utc).isoformat()+' CODEX CLAIM build lane: original library observation\n')
    try:
        sdk = run(['xcrun','--sdk','macosx','--show-sdk-path'],'sdk').strip()
        flags = ['-std=c11','-Wall','-Wextra','-Werror','-isysroot',sdk,'-fsanitize=address,undefined',
            '-fno-sanitize-recover=all','-fno-omit-frame-pointer','-I',ROOT/'jsnow/Windows',
            '-I',ROOT/'Experiments/JSNOWImportObserver']
        if args.mac_reference_cpu:
            profile_dir=ROOT/'Reports/local/jsnow-gta-intake-20261109/cpuid-v2'
            profile_receipt=json.loads((profile_dir/'receipt.json').read_text())
            if profile_receipt['status']!='BOUNDED_CPUID_AND_EXPLICIT_MAC_REFERENCE_PROFILE_QUALIFIED_NOT_COMPLETE_ISA_OR_GAMEPLAY' or \
               digest(profile_dir/'reference-profile.h')!=profile_receipt['artifactSHA256']['reference-profile.h']:
                raise ValueError('Historical Mac reference CPU profile unavailable or changed')
            report['macReferenceProfileSHA256']=digest(profile_dir/'reference-profile.h')
            flags+=['-I',profile_dir]
        objects = []
        if args.reuse_generated:
            cache=args.reuse_generated.resolve();cache.relative_to(ROOT/'Reports/local')
            cache_prepared=args.reuse_prepared.resolve() if args.reuse_prepared else PREPARED
            cache_prepared.relative_to(ROOT/'Reports/local')
            cache_receipt=json.loads((cache/'receipt.json').read_text())
            if cache_receipt['status']!='ORIGINAL_LIBRARY_OBSERVATION_RECORDED_NOT_GTA_GAMEPLAY' or \
               cache_receipt['preparedManifestSHA256']!=digest(cache_prepared/'manifest.json'):
                raise ValueError('Unqualified generated object cache')
            report['reusedObjectsFromReceiptSHA256']=digest(cache/'receipt.json')
            report['reusedObjectSHA256']={}
            cached_units=json.loads((cache_prepared/'manifest.json').read_text())['translationUnits']
            linked=next((c for c in cache_receipt['commands'] if '-DJN_ORIGINAL_PROGRAM=jn_original_probe_program' in c),None)
            if not linked:raise ValueError('Missing prior object link record')
            for i,name in enumerate(current['translationUnits']):
                if cached_units.get(name)!=current['translationUnits'][name]:
                    obj=out/('original-'+str(i)+'.o')
                    run(['xcrun','clang',*flags,'-O0','-c',prepared/name,'-o',obj], 'unit-'+str(i))
                    print('Rebuilt changed library unit',i+1,flush=True);objects.append(obj);continue
                candidates=[Path(s) for s in linked if Path(s).name=='original-'+str(i)+'.o']
                if len(candidates)!=1:raise ValueError('Missing or ambiguous prior linked object: '+name)
                obj=candidates[0].resolve();obj.relative_to(ROOT/'Reports/local')
                digest_value=digest(obj)
                command=next((c for c in cache_receipt['commands'] if '-c' in c and str(cache_prepared/name) in c),None)
                reused=cache_receipt.get('reusedObjectSHA256',{}).get(name)
                if (command is None or command[command.index('-o')+1]!=str(obj)) and reused!=digest_value:
                    raise ValueError('Missing source-to-object build record: '+name)
                objects.append(obj);report['reusedObjectSHA256'][name]=digest_value
            print('Prepared',len(objects),'library objects; reused',len(report['reusedObjectSHA256']),flush=True)
        else:
            for i,name in enumerate(current['translationUnits']):
                obj = out/('original-'+str(i)+'.o'); objects.append(obj)
                run(['xcrun','clang',*flags,'-O0','-c',prepared/name,'-o',obj], 'unit-'+str(i))
                print('Prepared library unit',i+1,'/',len(current['translationUnits']),flush=True)
        backend = out/'PreparedWin32.o'
        run(['xcrun','clang',*flags,'-O1','-c',ROOT/'jsnow/Windows/PreparedWin32.c','-o',backend],'backend')
        binary = out/'original-probe'
        run(['xcrun','clang',*flags,'-O1','-DJN_ORIGINAL_PROGRAM=jn_original_probe_program',
            '-DJN_DIAGNOSTIC_MODERN_CRITICAL=1','-DJN_DIAGNOSTIC_PRIMARY_FLS=1',
            '-DJN_DIAGNOSTIC_OWNED_COMMAND_LINE='+str(int(args.owned_command_line)),
            '-DJN_DIAGNOSTIC_OWNED_LOCALE='+str(int(args.owned_locale)),
            '-DJN_DIAGNOSTIC_OWNED_MODULE_PATH='+str(int(args.owned_module_path)),
            '-DJN_DIAGNOSTIC_MAC_REFERENCE_CPU='+str(int(args.mac_reference_cpu)),
            HISTORY/'root-prepared/PreparedProgram.c',*objects,
            ROOT/'Experiments/JSNOWImportObserver/OriginalLibraryProbe.c',backend,
            HISTORY/'PreparedGDI.o',HISTORY/'PreparedText.o',HISTORY/'observer.o',
            '-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-o',binary], 'link')
        result = json.loads(run([binary],'observation',timeout=30));report['observation']=result
        if result['mapped'] or result['linked'] or result['scheduled']: raise ValueError('Library was not initialized for observation')
        if digest(SOURCE) != report['sourceLibrarySHA256']: raise ValueError('Source changed during observation')
        if any(digest(p) != report['sourceSHA256'][str(p.relative_to(ROOT))] for p in sources): raise ValueError('Source changed during observation')
        report['status']='ORIGINAL_LIBRARY_OBSERVATION_RECORDED_NOT_GTA_GAMEPLAY'
    except BaseException as error:
        report['failure']=str(error); raise
    finally:
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a') as f:f.write(datetime.now(timezone.utc).isoformat()+' CODEX RELEASE build lane: '+report['status']+'\n')
    obs=report['observation']
    print(json.dumps({'status':report['status'],'nativeBudgetUnits':obs['nativeBudgetUnits'],
        'apiCalls':obs['apiCalls'],'stopAddress':obs['stopAddress'],'resultStatus':obs['status']}))


if __name__ == '__main__': main()
