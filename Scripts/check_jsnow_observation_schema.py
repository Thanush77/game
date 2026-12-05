#!/usr/bin/env python3
"""Prove that only named diagnostic additions are omitted from legacy comparisons."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def clone(value):return json.loads(json.dumps(value))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['captured','reference','output']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();source=ROOT/'Scripts/check_jsnow_owned_startup_optimized.py'
    spec=importlib.util.spec_from_file_location('optimized_observation',source)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    captured=json.loads(args.captured.read_text());reference=json.loads(args.reference.read_text())
    captured.pop('finalCodeObservation')
    for sample in captured['sliceSamples']:sample.pop('xmm',None)
    assert module.legacy_api_observation(captured)==reference
    saved=clone(captured);module.legacy_api_observation(captured);assert captured==saved
    mutations=['raxAfter','handled','ip','arguments','outputAfter']
    for field in mutations:
        altered=clone(captured);altered['apiTrace'][0][field]='must remain compared'
        assert module.legacy_api_observation(altered)!=reference
    for field in sorted(module.ADDED_API_OBSERVATION_FIELDS):
        altered=clone(captured);del altered['apiTrace'][0][field]
        try:module.legacy_api_observation(altered)
        except ValueError:pass
        else:raise AssertionError('Partial diagnostic schema accepted')
    altered=clone(captured);altered['apiTrace'][0]['unknownFutureField']='must remain compared'
    assert module.legacy_api_observation(altered)!=reference
    altered=clone(captured);altered['sliceSamples'][0]['flags']^=1
    assert module.legacy_api_observation(altered)!=reference
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    report={'status':'ALL_ORIGINAL_FIELDS_COMPARE_ADDED_SCHEMA_EXPLICIT_AND_PARTIAL_SCHEMA_REJECTED',
            'existingFieldMutationsRejected':len(mutations),'partialSchemaMutationsRejected':len(module.ADDED_API_OBSERVATION_FIELDS),
            'unknownFieldPreserved':True,'guestFlagsMutationStillDetected':True,'inputUnmodified':True,
            'capturedSHA256':sha(args.captured),'referenceSHA256':sha(args.reference),
            'sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in [source,Path(__file__).resolve()]}}
    for name in report['sourceSHA256']:
        target=out/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/name).read_bytes())
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))

if __name__=='__main__':main()
