#!/usr/bin/env python3
"""Prepare exact selected GTA DLL entries offline; never run their code."""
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


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inspection',type=Path,required=True)
    parser.add_argument('--decoder',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();inspection=args.inspection.resolve()
    if out.parent!=BASE or out.exists():raise ValueError('Fresh direct private intake output required')
    inspection.relative_to(BASE);evidence=json.loads(inspection.read_bytes())
    if evidence['status']!='CURRENT_PHONE_AUXILIARY_METADATA_AND_OFFLINE_PLACEMENT_PLANS_CHECKED_NOT_ORIGINAL_DLL_EXECUTION':
        raise ValueError('Current qualified original metadata/placement inspection required')
    if not evidence['currentTelegramBinkIdentityMatches']:raise ValueError('Current Bink input identity required')
    for name,digest in evidence['sourceSHA256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Inspected source changed: '+name)
    decoder=args.decoder.resolve()
    if sha(decoder)!='b6cd58a90511c0785a804caf12f860600c4bb7c37f6e9c69312483fe415ecf5d':
        raise ValueError('Existing qualified decoder required')
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(name.strip()).name in busy for name in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):
        raise ValueError('Sole preparation/build lane required')
    inputs={'bink2w64.dll':BASE/'middleware-live-v3/Source/bink2w64.dll',
        'launc.dll':BASE/'middleware-dependencies-phone-v1/Source/launc.dll',
        'asiloader.dll':BASE/'middleware-dependencies-phone-v1/Source/asiloader.dll'}
    rows={r['path']:r for r in evidence['libraries']}
    if set(rows)!=set(inputs):raise ValueError('Exact selected dependency set required')
    for name,path in inputs.items():
        if sha(path)!=rows[name]['inputSHA256']:raise ValueError('Selected original DLL changed: '+name)
    sources={**evidence['sourceSHA256'],'Scripts/prepare_jsnow_gta_middleware.py':sha(Path(__file__))}
    out.mkdir(mode=0o700)
    proof=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        inspectionSHA256=sha(inspection),sourceSHA256=sources,decoderSHA256=sha(decoder),
        libraries=[],entryTLSOnly=True,maximumStaticInstructions=8192,
        originalDLLCodeExecuted=False,originalGameExecuted=False,nativeCompilationPerformed=False,
        librariesLinked=False,librariesInitialized=False,phoneUsed=False,liveTelegram=False,
        gameplayQualified=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW ORIGINAL DLL ENTRY offline sole lane '+out.name+'\n')
    try:
        for name,path in inputs.items():
            row=dict(path=name,inputSHA256=sha(path),prepared=False)
            proof['libraries'].append(row)
            options=dict(backend_imports=True,partial=True,maximum_instructions=8192,entry_startup=True,
                allow_exports=True,program_namespace='jn_'+name.split('.')[0].replace('2w64',''),
                loaded_module_name=name,preserve_delay_import_metadata=True,
                preserve_chained_unwind_metadata=True,preserve_v2_unwind_metadata=True,
                preserve_xfg_fallback_metadata=True)
            if name!='bink2w64.dll':options['prepared_load_base']=rows[name]['offlinePlacementPlan']['loadBase']
            folder=out/name.replace('.dll','-prepared')
            try:manifest=prepare(path,decoder,folder,**options)
            except ValueError as error:
                row['preparationBoundary']=str(error);continue
            row.update(prepared=True,manifestSHA256=sha(folder/'manifest.json'),
                reachableInstructions=manifest['reachableInstructions'],
                unsupportedInstructions=manifest['unsupportedInstructions'],
                descriptorVersion=manifest.get('descriptorVersion',2),
                sourceUnits=len(manifest['translationUnits']) or 1,
                requestedLoadedName=manifest['loadedModuleIdentity']['requestedName'],
                internalExportName=manifest['exports']['module'],
                inputBytesUnchanged=sha(path)==rows[name]['inputSHA256'])
            if 'preparedImagePlacement' in manifest:
                if manifest['preparedImagePlacement']!=rows[name]['offlinePlacementPlan']:
                    raise ValueError('Prepared placement differs from independently inspected plan')
                row['placementMatchesInspection']=True
            row['binkStartAsyncThreadPrepared']=any(
                e['rva'] in map(int,manifest['operations']) for e in manifest['exports']['entries']
                if 'BinkStartAsyncThread' in e['names'])
        if any(sha(path)!=rows[name]['inputSHA256'] for name,path in inputs.items()):raise ValueError('Original changed')
        if any(sha(ROOT/name)!=digest for name,digest in sources.items()):raise ValueError('Source changed')
        proof['status']=('SELECTED_ORIGINAL_DLL_ENTRIES_PARTIALLY_PREPARED_NOT_COMPILED_LINKED_OR_EXECUTED'
            if all(row['prepared'] for row in proof['libraries']) else
            'SELECTED_ORIGINAL_DLL_ENTRY_PREPARATION_BOUNDARIES_RECORDED_NOT_EXECUTED')
    except BaseException as error:
        proof['failure']=type(error).__name__+': '+str(error);raise
    finally:
        proof['finishedUTC']=datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW ORIGINAL DLL ENTRY DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'libraries':proof['libraries']}))


if __name__=='__main__':main()
