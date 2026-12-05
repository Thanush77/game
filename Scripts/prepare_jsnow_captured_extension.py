#!/usr/bin/env python3
"""Extend a prepared decoding view with an exact read-only native code capture.

Preserves the original loaded image and all prior candidate windows. A capture
is data for a checked translation, never a replacement written into guest code.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())


def prior_windows(receipt,manifest):
    windows=[]
    for name,digest in receipt['modelReceiptsSHA256'].items():
        p=Path(name);p=p if p.is_absolute()else ROOT/p
        assert sha(p)==digest
        model=read(p)
        assert model['status']=='ACTUAL_NATIVE_REENTRY_WINDOW_MATCHES_INDEPENDENT_RANGE_ARITHMETIC_MODEL_NOT_GAMEPLAY' and not model.get('failure')
        assert model['gameSHA256']==receipt['gameSHA256']
        for n,h in model['artifactsSHA256'].items():assert sha(p.parent/n)==h
        windows.append({'rva':model['result']['targetRVA'],'hex':model['result']['modelWindow'],'provenanceSHA256':digest})
    combined=[]
    for window in sorted(windows,key=lambda w:w['rva']):
        data=bytes.fromhex(window['hex'])
        if combined:
            prior=combined[-1];start=window['rva']-prior['rva'];old=bytes.fromhex(prior['hex'])
            if start<=len(old)and max(len(old),start+len(data))<=4096:
                overlap=min(len(old)-start,len(data));assert old[start:start+overlap]==data[:overlap]
                if start+len(data)>len(old):prior['hex']=(old+data[overlap:]).hex()
                prior['sources'].append(window['provenanceSHA256']);continue
            assert start>=len(old)
        combined.append({**window,'sources':[window['provenanceSHA256']]})
    for w in combined:
        sources=w.pop('sources')
        if len(sources)>1:w['provenanceSHA256']=hashlib.sha256(json.dumps(sources,separators=(',',':')).encode()).hexdigest()
    metadata=[{'rva':w['rva'],'bytes':len(bytes.fromhex(w['hex'])),'sha256':hashlib.sha256(bytes.fromhex(w['hex'])).hexdigest(),
        'provenanceSHA256':w['provenanceSHA256']}for w in combined]
    assert metadata==manifest['executionCodeWindows']
    return combined


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['input','previous','capture','decoder','output']:p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args();previous=read(a.previous);capture=read(a.capture)
    assert previous['status']=='BOUNDED_GTA_CODE_VERSION_SOURCE_PREPARED_WITH_LIVE_BYTE_GUARDS_NOT_EXECUTED' and not previous.get('failure')
    assert capture['status']=='ORIGINAL_SPIN_LOCK_INITIALIZATION_ADVANCED_UNCHANGED_LIMITS_NOT_GAMEPLAY' and not capture.get('failure')
    assert sha(a.input)==previous['gameSHA256']==capture['gameSHA256']
    old_path=a.previous.parent/'prepared/manifest.json';old=read(old_path)
    assert sha(old_path)==previous['manifestSHA256']==capture['manifestSHA256']
    assert sha(a.decoder)==old['decoderSHA256']
    assert sha(old_path.parent/'PreparedProgram.c')==old['generatedSourceSHA256']
    for n,h in old['translationUnits'].items():assert sha(old_path.parent/n)==h
    for n,h in old['binaryAssets'].items():assert sha(old_path.parent/n)==h
    for n,h in capture['sourceSHA256'].items():assert sha(ROOT/n)==h
    for n,h in capture['artifactsSHA256'].items():assert sha(a.capture.parent/n)==h
    observation=capture['result'];assert observation['status']==10 and observation['stopTarget']==observation['resumeAddress']
    address=int(observation['resumeAddress'],16)
    view=observation['finalCodeObservation'];assert int(view['ip'],16)==address
    captured=view['imageProbes'][-1]
    assert captured['readable'] and int(captured['address'],16)==address and captured['bytes']==32
    data=bytes.fromhex(captured['hex']);assert len(data)==32
    windows=prior_windows(previous,old);rva=address-0x140000000
    assert rva>=0 and all(rva+len(data)<=w['rva']or w['rva']+len(bytes.fromhex(w['hex']))<=rva for w in windows)
    windows.append({'rva':rva,'hex':data.hex(),'provenanceSHA256':sha(a.capture)})
    assert len(windows)<=64 and sum(len(bytes.fromhex(w['hex']))for w in windows)<=65536
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    proof={'status':'INCOMPLETE','previousPreparationReceiptSHA256':sha(a.previous),'captureReceiptSHA256':sha(a.capture),
        'gameSHA256':sha(a.input),'decoderSHA256':sha(a.decoder),'sourceSHA256':{str(Path(__file__).relative_to(ROOT)):sha(Path(__file__))},
        'capturedRVA':rva,'actualNewCapturedBytes':len(data),'prior42WindowMetadataIdentical':True,
        'originalImagePatched':False,'guestStateInjected':False,'guestCodeExecuted':False,'phoneUsed':False,'gameplayQualified':False}
    (out/'sources').mkdir();(out/'sources'/Path(__file__).name).write_bytes(Path(__file__).read_bytes())
    try:
        manifest=prepare(a.input.resolve(),a.decoder.resolve(),out/'prepared',backend_imports=True,partial=True,
            maximum_instructions=65536,large_image=True,entry_startup=True,execution_windows=windows)
        assert manifest['binaryAssets']==old['binaryAssets'] and manifest['inputSHA256']==old['inputSHA256']
        assert manifest['preparedInstructionGuardVersion']==2 and not manifest['runtimeCodeGeneration']
        new_ops={str(n):op for n,op in manifest['operations'].items()}
        changes=[]
        for n,op in old['operations'].items():
            if rva<=int(n)<rva+len(data):continue
            assert new_ops[n]==op,n
        for n,op in new_ops.items():
            if old['operations'].get(n)!=op:changes.append({'rva':int(n),'bytes':op['bytes'],'control':op.get('control'),'guardExpectedBytes':op.get('guardExpectedBytes')})
        assert changes and all(rva<=c['rva']<rva+len(data)for c in changes)
        assert new_ops[str(rva)]['guardExpectedBytes']==data[:7].hex()
        proof.update(status='EXACT_CAPTURE_TRANSLATION_PREPARED_ORIGINAL_IMAGE_RETAINED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'),changedOperations=changes,
            allOtherOperationsIdentical=True,initialOriginalBinaryAssetsMatch=True)
    except BaseException as e:proof['failure']=type(e).__name__+': '+str(e);raise
    finally:
        proof['artifactsSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f!=out/'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps({k:proof[k]for k in ['status','capturedRVA','actualNewCapturedBytes']}))


if __name__=='__main__':main()
