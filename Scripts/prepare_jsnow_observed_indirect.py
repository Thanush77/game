#!/usr/bin/env python3
"""Prepare an observed indirect target or uncovered stop from original DLL bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import PE,prepare


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('source','decoder','parent','observation','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--maximum-static-instructions',type=int,default=8192,
        help='Bounded preparation capacity; does not change runtime execution limits')
    a=parser.parse_args(); source=a.source.resolve(); parent=a.parent.resolve(); observation=a.observation.resolve();out=a.output.resolve()
    for p in (source,parent,observation,out):p.relative_to(ROOT/'Reports/local')
    if out.exists():raise ValueError('Fresh output required')
    old=json.loads((parent/'manifest.json').read_text());receipt=json.loads(observation.read_text());trace=receipt['observation']
    if receipt['status']!='ORIGINAL_LIBRARY_OBSERVATION_RECORDED_NOT_GTA_GAMEPLAY' or receipt['preparedManifestSHA256']!=sha(parent/'manifest.json'):
        raise ValueError('Observation does not bind this prepared parent')
    if receipt['sourceLibrarySHA256']!=sha(source) or old['inputSHA256']!=sha(source):raise ValueError('Source identity mismatch')
    image=PE(source.read_bytes(),True,allow_exports=True,preserve_delay_import_metadata=True,
        preserve_chained_unwind_metadata=True,preserve_v2_unwind_metadata=True,preserve_xfg_fallback_metadata=True)
    call=int(trace['stopAddress'],16)-image.base
    previous=old['operations'];operation=previous.get(str(call));replace_stop=False
    old_limit=old['maximumStaticInstructions'];limit=a.maximum_static_instructions
    if limit<old_limit or limit>16384:raise ValueError('Invalid bounded preparation limit')
    if limit>old_limit and len(previous)<old_limit-128:
        raise ValueError('Preparation limit increase lacks measured capacity evidence')
    if trace['status']==6:
        target=int(trace['stopTarget'],16)-image.base
        if not operation or operation.get('control')!='indirect-call' or str(target) in previous:
            raise ValueError('Expected an observed indirect call to an uncovered target')
    elif trace['status']==9 and operation and operation.get('codeWindowRequired'):
        target=call;replace_stop=True
        if trace.get('observedInstructionBytes')!=image.read(target,15,5).hex():
            raise ValueError('Observed instruction bytes do not match original source')
    else:raise ValueError('Observation is not a supported uncovered-code stop')
    later=sorted(int(k) for k in previous if int(k)>target)
    size=min(4096,later[0]-target if later else 4096)
    if size<=0:raise ValueError('No bounded uncovered range')
    provenance=sha(observation);windows=[]
    for row in old['executionCodeWindows']:
        data=image.read(row['rva'],row['bytes'],5)
        if hashlib.sha256(data).hexdigest()!=row['sha256']:raise ValueError('Existing window differs from source')
        windows.append({'rva':row['rva'],'hex':data.hex(),'provenanceSHA256':row['provenanceSHA256']})
    already_covered=any(w['rva']<=target<w['rva']+len(bytes.fromhex(w['hex'])) for w in windows)
    if not already_covered:
        windows.append({'rva':target,'hex':image.read(target,size,5).hex(),'provenanceSHA256':provenance})
    roots=old['executionEntryRoots']+[{'rva':target,'provenanceSHA256':provenance}]
    result=prepare(source,a.decoder.resolve(),out,backend_imports=True,partial=True,entry_startup=True,
        allow_exports=True,program_namespace='jn_original_probe',loaded_module_name='asiloader.dll',
        preserve_delay_import_metadata=True,preserve_chained_unwind_metadata=True,preserve_v2_unwind_metadata=True,
        preserve_xfg_fallback_metadata=True,maximum_instructions=limit,execution_windows=windows,execution_entry_roots=roots)
    new=json.loads((out/'manifest.json').read_text())
    changed=[k for k,v in previous.items() if new['operations'].get(k)!=v and not (replace_stop and int(k)==target)]
    proof={'status':'OBSERVED_TARGET_PREPARED' if not changed else 'PRIOR_OPERATIONS_CHANGED_REVIEW_REQUIRED',
        'sourceSHA256':sha(source),'parentManifestSHA256':sha(parent/'manifest.json'),'observationSHA256':provenance,
        'newManifestSHA256':sha(out/'manifest.json'),'rootRVA':target,'windowBytes':size,
        'replacedUncoveredStop':replace_stop,
        'reusedExistingWindow':already_covered,
        'previousStaticLimit':old_limit,'newStaticLimit':limit,'runtimeLimitsChanged':False,
        'unchangedPriorOperations':not changed,'changedPriorOperationCount':len(changed),
        'oldOperations':len(previous),'newOperations':len(new['operations']),
        'unsupportedCount':len(result['unsupportedInstructions']),'originalFileModified':False,'gameplay':False}
    (out/'observed-root-proof.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps(proof),flush=True)
    if changed:raise SystemExit('Earlier operation metadata changed; review required')


if __name__=='__main__':main()
