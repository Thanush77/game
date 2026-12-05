#!/usr/bin/env python3
"""Reprepare the actual captured consumer after qualified BSR/IDIV lowering.

Same original bytes/windows/entry roots and all prior supported operations.
Only the independently qualified candidate arithmetic stops may be replaced.
"""
import argparse
import hashlib
import json
from pathlib import Path
import os
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare
from prepare_jsnow_compact_state import BLOCK
from prepare_jsnow_local_gta_code import verify_artifacts
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--qualification',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    parent=BASE/'gta-vm-consumer-code-v1';recipe=read(parent/'receipt.json');old=read(parent/'prepared/manifest.json')
    qualification=read(a.qualification);frozen=BASE/'consumer-arithmetic-before-v1';before=read(frozen/'manifest.json')
    changed='jsnow/Compiler/PrepareInstructions.py'
    assert not qualification.get('failure')
    assert qualification['status']=='CONSUMER_BSR64_IDIV32_INTEL_AND_PREPARED_PE_QUALIFIED_NOT_GAMEPLAY'
    assert qualification['sourceBeforeManifestSHA256']==sha(frozen/'manifest.json')
    assert before['priorConsumerPreparationSHA256']==sha(parent/'receipt.json')
    assert sha(frozen/changed)==recipe['sourceSHA256'][changed]==before['filesSHA256'][changed]
    verify_artifacts(a.qualification.parent,qualification);verify_artifacts(parent,recipe)
    for n,d in qualification['sourceSHA256'].items():assert sha(ROOT/n)==d,n
    for n,d in recipe['sourceSHA256'].items():assert sha(frozen/n if n==changed else ROOT/n)==d,n
    capture=read(BASE/'gta-vm-wrapper-startup-v1/receipt.json')
    original=Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==old['inputSHA256']==capture['gameSHA256']
    windows=read(parent/'execution-windows.json');roots=read(parent/'execution-entry-roots.json')
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder)==old['decoderSHA256']
    assert len(windows)==56 and sum(len(bytes.fromhex(w['hex']))for w in windows)==64996
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(recipe['sourceSHA256'])|set(qualification['sourceSHA256'])|{'Scripts/prepare_jsnow_consumer_arithmetic.py'}
    record=dict(status='INCOMPLETE',previousPreparationReceiptSHA256=sha(parent/'receipt.json'),
        arithmeticQualificationSHA256=sha(a.qualification),arithmeticSourceBeforeManifestSHA256=sha(frozen/'manifest.json'),
        captureReceiptSHA256=recipe['captureReceiptSHA256'],analysisSHA256=recipe['analysisSHA256'],
        actualLatestCaptureSHA256=sha(BASE/'gta-vm-wrapper-startup-v1/receipt.json'),
        virtualMemoryQualificationSHA256=recipe['virtualMemoryQualificationSHA256'],sourceBeforeManifestSHA256=recipe['sourceBeforeManifestSHA256'],
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},originalGamePatched=False,guestStateInjected=False,
        liveByteGuardsRequired=True,runtimeCSourcesUnchanged=True,compilerChanged=True,phoneUsed=False,
        startupComplete=False,gameFrameProduced=False,gameplayQualified=False)
    try:
        for n in names:
            target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True)
            # APFS clones preserve immutable source snapshots without another
            # physical copy of the large constant tables. Never hardlink mutable
            # workspace sources to evidence snapshots.
            subprocess.run(['cp','-c',ROOT/n,target],check=True)
        (out/'execution-windows.json').write_bytes((parent/'execution-windows.json').read_bytes())
        (out/'execution-entry-roots.json').write_bytes((parent/'execution-entry-roots.json').read_bytes())
        new=prepare(original,decoder,out/'prepared',backend_imports=True,partial=True,maximum_instructions=65536,
                    large_image=True,entry_startup=True,execution_windows=windows,execution_entry_roots=roots)
        assert new['binaryAssets']==old['binaryAssets']and new['executionCodeWindows']==old['executionCodeWindows']
        assert new['executionEntryRoots']==old['executionEntryRoots']and not new['runtimeCodeGeneration']
        operations={str(n):op for n,op in new['operations'].items()};replaced=[]
        expected={19812785:'480fbdc3',19812945:'f7f9'}
        for key,op in old['operations'].items():
            if int(key)in expected:
                assert op['bytes']==expected[int(key)]and op['control']=='unsupported'
                current=operations[key];assert current['bytes']==current['guardExpectedBytes']==op['bytes']
                assert current.get('control')!='unsupported'and current.get('special')
                for field,value in op.items():
                    if field not in ('control','successors'):assert current[field]==value,(key,field)
                replaced.append(int(key))
            else:assert operations[key]==op,key
        assert set(replaced)==set(expected)
        raw_parent=Path(recipe['projectionParentPath'])
        raw_functions={m[1]:m[0]for m in BLOCK.finditer((raw_parent/'prepared/PreparedProgram.c').read_text())}
        prior_functions={m[1]:m[0]for m in BLOCK.finditer((parent/'prepared/PreparedProgram.c').read_text())}
        inherited={v['function']for v in recipe['projectionFunctions']};seen=set();full=set()
        def inherit(match):
            name=match[1]
            if name in inherited:
                assert match[0]==raw_functions[name],name
                seen.add(name);return prior_functions[name]
            full.add(name);return match[0]
        for path in [out/'prepared/PreparedProgram.c',*(out/'prepared').glob('PreparedGroup-*.c')]:
            path.write_text(BLOCK.sub(inherit,path.read_text()))
        assert seen==inherited and len(seen)==2825
        new['nativeStateProjection']={**old['nativeStateProjection'],'inheritedByteIdenticalFunctions':True,
            'parentReceiptSHA256':sha(parent/'receipt.json'),'newFunctionBodiesUseOriginalFullStateCopy':sorted(full)}
        new['generatedSourceSHA256']=sha(out/'prepared/PreparedProgram.c')
        for n in new['translationUnits']:new['translationUnits'][n]=sha(out/'prepared'/n)
        (out/'prepared/manifest.json').write_text(json.dumps(new,indent=2)+'\n')
        shared=[]
        for n,asset in new['binaryAssets'].items():
            # Byte-identical immutable binary assets can safely share an inode;
            # original assets are never overwritten during this preparation.
            relative=asset['path']if isinstance(asset,dict)and 'path'in asset else n
            source=parent/'prepared'/relative;target=out/'prepared'/relative
            if source.is_file()and target.is_file()and sha(source)==sha(target):
                target.unlink();os.link(source,target);shared.append(relative)
        record.update(status='ACTUAL_GTA_CONSUMER_ARITHMETIC_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'),allPriorSupportedOperationsIdentical=True,
            onlyQualifiedArithmeticStopsReplaced=replaced,windowsAndRootsUnchanged=True,
            originalBinaryAssetsUnchanged=True,immutableAssetsShared=shared,preparedInstructions=new['reachableInstructions'],
            projectionFunctions=recipe['projectionFunctions'],projectionQualification=recipe['projectionQualification'],
            projectionParentPath=str(raw_parent),inheritedProjectedFunctions=len(seen),explicitUnsupportedStops=new['unsupportedInstructions'])
        assert all(sha(ROOT/n)==d for n,d in record['sourceSHA256'].items())
    except BaseException as e:record['failure']=type(e).__name__+': '+str(e);raise
    finally:
        record['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps({k:record.get(k)for k in ('status','preparedInstructions','onlyQualifiedArithmeticStopsReplaced','explicitUnsupportedStops')}))

if __name__=='__main__':main()
