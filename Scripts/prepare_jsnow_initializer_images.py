#!/usr/bin/env python3
"""Prepare the actually reached initializer from sealed live observations.

Only decoding views and one indirect-entry root are added. The original image,
guest state, runtime, prior operations and qualified projected bodies stay exact.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare
from prepare_jsnow_compact_state import BLOCK
from prepare_jsnow_local_gta_code import add_window,verify_artifacts
from inspect_jsnow_initializer_images import establish

def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('capture','analysis','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();capture=read(a.capture);analysis=read(a.analysis)
    assert analysis['status']=='ACTUAL_GTA_INITIALIZER_BODY_AND_TLS_PREFIX_IDENTIFIED_NOT_EXECUTED'
    assert analysis['captureReceiptSHA256']==sha(a.capture)and len(analysis['changedEvidenceRejected'])==7
    prior_capture=BASE/'gta-cpuid-startup-v1/receipt.json';before=read(prior_capture)
    assert capture['priorCaptureSHA256']==analysis['previousCaptureSHA256']==sha(prior_capture)
    previous=BASE/'gta-cpuid-code-v1';recipe=read(previous/'receipt.json');old=read(previous/'prepared/manifest.json')
    assert sha(previous/'receipt.json')==capture['preparedReceiptSHA256']
    assert recipe['manifestSHA256']==analysis['manifestSHA256']==capture['manifestSHA256']==sha(previous/'prepared/manifest.json')
    verify_artifacts(a.capture.parent,capture);verify_artifacts(previous,recipe)
    for n,d in analysis['sourceSHA256'].items():assert sha(ROOT/n)==d,n
    assert establish(before,capture,old)==analysis['findings']
    windows=read(previous/'execution-windows.json');roots=read(previous/'execution-entry-roots.json')
    metadata=[dict(rva=w['rva'],bytes=len(bytes.fromhex(w['hex'])),sha256=hashlib.sha256(bytes.fromhex(w['hex'])).hexdigest(),
        provenanceSHA256=w['provenanceSHA256'])for w in windows]
    assert metadata==old['executionCodeWindows']and roots==old['executionEntryRoots']
    original=Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==capture['gameSHA256']==old['inputSHA256']
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder)==old['decoderSHA256']
    added=[]
    for request,window in zip(capture['observationRequests'],capture['result']['terminalImageObservation']['windows'],strict=True):
        if request['name']not in ('target','directCallee'):continue
        item=dict(rva=request['address']-0x140000000,hex=window['hex'],provenanceSHA256=sha(a.capture))
        add_window(windows,item);added.append(dict(name=request['name'],rva=item['rva'],bytes=window['bytes']))
    target=int(capture['result']['stopTarget'],16)-0x140000000
    roots.append(dict(rva=target,provenanceSHA256=sha(a.capture)))
    assert len(roots)<=64 and len(windows)<=64 and sum(len(bytes.fromhex(w['hex']))for w in windows)<=65536
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(analysis['sourceSHA256'])|{'Scripts/prepare_jsnow_initializer_images.py','Scripts/prepare_jsnow_compact_state.py',
                                    'Scripts/prepare_jsnow_local_gta_code.py'}
    r=dict(status='INCOMPLETE',captureReceiptSHA256=sha(a.capture),analysisSHA256=sha(a.analysis),
        previousPreparationReceiptSHA256=sha(previous/'receipt.json'),gameSHA256=capture['gameSHA256'],
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},addedLiveCodeWindows=added,
        actualIndirectEntryRoot=target,originalGamePatched=False,guestStateInjected=False,runtimeChanged=False,
        liveByteGuardsRequired=True,phoneUsed=False,gameFrameProduced=False,gameplayQualified=False)
    try:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        (out/'execution-windows.json').write_text(json.dumps(windows,indent=2)+'\n')
        (out/'execution-entry-roots.json').write_text(json.dumps(roots,indent=2)+'\n')
        new=prepare(original,decoder,out/'prepared',backend_imports=True,partial=True,maximum_instructions=65536,
            large_image=True,entry_startup=True,execution_windows=windows,execution_entry_roots=roots)
        assert new['binaryAssets']==old['binaryAssets']and new['inputSHA256']==old['inputSHA256']
        assert new['preparedInstructionGuardVersion']==2 and not new['runtimeCodeGeneration']
        operations={str(n):op for n,op in new['operations'].items()}
        for address,operation in old['operations'].items():assert operations[address]==operation,address
        assert operations[str(target)]['guardExpectedBytes']==capture['result']['terminalImageObservation']['windows'][0]['hex'][:operations[str(target)]['length']*2]
        raw_parent=Path(recipe['projectionParentPath'])
        raw={m[1]:m[0]for m in BLOCK.finditer((raw_parent/'prepared/PreparedProgram.c').read_text())}
        prior={m[1]:m[0]for m in BLOCK.finditer((previous/'prepared/PreparedProgram.c').read_text())}
        inherited={v['function']for v in recipe['projectionFunctions']};seen=set();full=set()
        def inherit(match):
            name=match[1]
            if name in inherited:
                assert match[0]==raw[name],name
                seen.add(name);return prior[name]
            full.add(name);return match[0]
        for path in [out/'prepared/PreparedProgram.c',*(out/'prepared').glob('PreparedGroup-*.c')]:
            path.write_text(BLOCK.sub(inherit,path.read_text()))
        assert seen==inherited and len(seen)==old['nativeStateProjection']['functions']
        new['nativeStateProjection']={**old['nativeStateProjection'],'inheritedByteIdenticalFunctions':True,
            'parentReceiptSHA256':sha(previous/'receipt.json'),'newFunctionBodiesUseOriginalFullStateCopy':sorted(full)}
        new['generatedSourceSHA256']=sha(out/'prepared/PreparedProgram.c')
        for n in new['translationUnits']:new['translationUnits'][n]=sha(out/'prepared'/n)
        (out/'prepared/manifest.json').write_text(json.dumps(new,indent=2)+'\n')
        r.update(status='ACTUAL_GTA_INITIALIZER_LIVE_WINDOWS_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'),priorOperationsIdentical=True,
            originalBinaryAssetsUnchanged=True,preparedInstructions=new['reachableInstructions'],
            inheritedProjectedFunctions=len(seen),projectionFunctions=recipe['projectionFunctions'],
            projectionQualification=recipe['projectionQualification'],projectionParentPath=str(raw_parent),
            projectionQualificationEvidenceReusedNotRerun=True,newFullStateFunctions=sorted(full),
            explicitUnsupportedStops=new['unsupportedInstructions'],
            targetWindowUnsupportedStops=[s for s in new['unsupportedInstructions']if any(w['rva']<=s['rva']<w['rva']+w['bytes']for w in added)])
        assert all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items())
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r.get(k)for k in ('status','preparedInstructions','inheritedProjectedFunctions','targetWindowUnsupportedStops')}))

if __name__=='__main__':main()
