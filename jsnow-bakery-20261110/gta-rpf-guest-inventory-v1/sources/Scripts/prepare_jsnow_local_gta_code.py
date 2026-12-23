#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare the reached local GTA code window with original live-byte guards.

Only the first 32 bytes are newly captured. Other bytes in the qualified
arithmetic model remain candidates until each live instruction guard accepts
them. This prepares sources, not a complete game or a playable package.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare
from prepare_jsnow_captured_extension import prior_windows


def read(path):return json.loads(Path(path).read_bytes())
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_artifacts(directory,receipt):
    for name,digest in receipt.get('artifactSHA256',receipt.get('artifactsSHA256',{})).items():
        assert sha(directory/name)==digest,name


def add_window(windows,window):
    """Extend overlapping decoding data only when every shared byte agrees."""
    for index,prior in enumerate(windows):
        left,right=prior['rva'],window['rva'];old,new=bytes.fromhex(prior['hex']),bytes.fromhex(window['hex'])
        if right>=left+len(old) or left>=right+len(new):continue
        low,high=max(left,right),min(left+len(old),right+len(new))
        assert old[low-left:high-left]==new[low-right:high-right]
        first,last=min(left,right),max(left+len(old),right+len(new));assert last-first<=4096
        merged=bytearray(last-first);merged[left-first:left-first+len(old)]=old;merged[right-first:right-first+len(new)]=new
        provenance=hashlib.sha256(json.dumps([prior['provenanceSHA256'],window['provenanceSHA256']],separators=(',',':')).encode()).hexdigest()
        windows.pop(index);add_window(windows,dict(rva=first,hex=merged.hex(),provenanceSHA256=provenance));return
    windows.append(window)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['capture','model','decoder','output']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--instruction-qualification',type=Path)
    p.add_argument('--extra-model',type=Path,action='append',default=[])
    p.add_argument('--extra-capture',type=Path,action='append',default=[])
    a=p.parse_args();capture=read(a.capture);model=read(a.model)
    assert capture['status']=='CURRENT_TELEGRAM_GTA_NATIVE_FLS_STARTUP_ADVANCED_NOT_GAMEPLAY' and not capture.get('failure')
    assert capture['actualPriorFlsRegistrationHandled'] and capture['recordedOriginalPrefixStatesMatch']
    assert capture['instructionCeiling']==18000000000 and capture['nativeWallSeconds']==1485
    assert not capture['originalImagePatched'] and not capture['guestCheckpointRestored']
    local=capture['currentLocalInputBinding'];original=Path(local['files'][0]['localPreparationFile'])
    assert local['files'][0]['path']=='GTA5.exe' and sha(original)==local['files'][0]['sha256']
    verify_artifacts(a.capture.parent,capture);verify_artifacts(a.model.parent,model)
    qualified_sources=dict(capture['sourceSHA256'])
    if a.instruction_qualification:
        qualification=read(a.instruction_qualification)
        assert qualification['status']=='DIV_R64_REGISTER_RESULTS_AND_EXPLICIT_DIVIDE_ERROR_STOPS_VERIFIED_NOT_GAMEPLAY'
        assert not qualification.get('failure') and qualification['priorCaptureSHA256']==sha(a.capture)
        assert qualification['intentionalChangedSources']==['jsnow/Compiler/PrepareInstructions.py']
        verify_artifacts(a.instruction_qualification.parent,qualification)
        frozen=ROOT/'Reports/local/jsnow-gta-intake-20261109/division-before-v1'
        for name,digest in capture['sourceSHA256'].items():
            assert sha(frozen/name if name in qualification['intentionalChangedSources']else ROOT/name)==digest,name
        qualified_sources.update(qualification['sourceSHA256'])
    for name,digest in qualified_sources.items():assert sha(ROOT/name)==digest,name
    result=capture['result'];assert result['status']==10 and result['stopTarget']==result['resumeAddress']
    assert not result['observationWallLimitReached'] and not result['interpreterInstructions']
    rva=int(result['resumeAddress'],16)-0x140000000
    observed=result['finalCodeObservation']['imageProbes'][-1]
    assert observed['readable'] and observed['address']==result['resumeAddress'] and observed['bytes']==32
    actual=bytes.fromhex(observed['hex']);assert len(actual)==32
    assert model['status']=='ACTUAL_NATIVE_REENTRY_WINDOW_MATCHES_INDEPENDENT_RANGE_ARITHMETIC_MODEL_NOT_GAMEPLAY'
    assert model['gameSHA256']==sha(original) and model['result']['targetRVA']==rva
    for name,digest in model['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    candidate=bytes.fromhex(model['result']['modelWindow'])
    assert 32<=len(candidate)<=4096 and candidate[:32]==actual
    base=ROOT/'Reports/local/jsnow-m6-20261107/gta-callback-code-version-v1'
    previous=ROOT/'Reports/local/jsnow-m6-20261108/gta-captured-thunk-version-v2'
    base_proof=read(base/'receipt.json');previous_proof=read(previous/'receipt.json')
    old=read(previous/'prepared/manifest.json')
    assert previous_proof['previousPreparationReceiptSHA256']==sha(base/'receipt.json')
    assert previous_proof['manifestSHA256']==sha(previous/'prepared/manifest.json')
    assert sha(original)==old['inputSHA256']==previous_proof['gameSHA256']
    assert sha(a.decoder)==old['decoderSHA256']
    verify_artifacts(previous,previous_proof)
    windows=prior_windows(base_proof,read(base/'prepared/manifest.json'))
    thunk_path=ROOT/'Reports/local/jsnow-m6-20261108/gta-spin-startup-v1/receipt.json'
    thunk=read(thunk_path);assert sha(thunk_path)==previous_proof['captureReceiptSHA256']
    view=thunk['result']['finalCodeObservation']['imageProbes'][-1]
    assert view['readable'] and view['bytes']==32
    windows.append(dict(rva=int(view['address'],16)-0x140000000,hex=view['hex'],provenanceSHA256=sha(thunk_path)))
    metadata=[dict(rva=w['rva'],bytes=len(bytes.fromhex(w['hex'])),
        sha256=hashlib.sha256(bytes.fromhex(w['hex'])).hexdigest(),provenanceSHA256=w['provenanceSHA256'])for w in windows]
    assert metadata==old['executionCodeWindows']
    assert all(rva+len(candidate)<=w['rva'] or w['rva']+len(bytes.fromhex(w['hex']))<=rva for w in windows)
    provenance=hashlib.sha256((sha(a.capture)+sha(a.model)).encode('ascii')).hexdigest()
    windows.append(dict(rva=rva,hex=candidate.hex(),provenanceSHA256=provenance))
    additional_intervals=[];extra_models=[];extra_captures=[]
    for path in a.extra_model:
        extra=read(path);verify_artifacts(path.parent,extra)
        assert extra['status']=='ACTUAL_NATIVE_REENTRY_WINDOW_MATCHES_INDEPENDENT_RANGE_ARITHMETIC_MODEL_NOT_GAMEPLAY'
        assert extra['gameSHA256']==sha(original) and extra['nativeReentryReceiptSHA256']==model['nativeReentryReceiptSHA256']
        for name,digest in extra['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
        raw=bytes.fromhex(extra['result']['modelWindow']);start=extra['result']['targetRVA'];assert 32<=len(raw)<=4096
        add_window(windows,dict(rva=start,hex=raw.hex(),provenanceSHA256=sha(path)))
        additional_intervals.append((start,start+len(raw)));extra_models.append(dict(path=str(path),sha256=sha(path),candidateBytes=len(raw)))
    for path in a.extra_capture:
        extra=read(path);verify_artifacts(path.parent,extra)
        assert extra['status']=='LOCAL_GTA_REACHED_HELPER_REPLAY_OBSERVED_NOT_GAMEPLAY' and not extra.get('failure')
        assert extra['gameSHA256']==sha(original) and extra['previousCodeBoundaryAdvanced']
        assert extra['instructionCeiling']==18000000000 and extra['nativeWallSeconds']==1485
        # Historic tool versions are sealed in the run's source snapshot.
        # Actual runtime/compiler/test inputs must still match this qualified run.
        for name,digest in extra['sourceSHA256'].items():
            assert sha(path.parent/'sources'/name)==digest,name
            if name.startswith(('jsnow/','Tests/')):assert sha(ROOT/name)==digest,name
        result=extra['result'];view=result['finalCodeObservation']['imageProbes'][-1]
        assert result['status'] in (9,10) and not result['observationWallLimitReached']
        assert view['readable'] and view['bytes']==32 and view['address']==result['resumeAddress']
        raw=bytes.fromhex(view['hex']);start=int(view['address'],16)-0x140000000;assert len(raw)==32
        add_window(windows,dict(rva=start,hex=raw.hex(),provenanceSHA256=sha(path)))
        additional_intervals.append((start,start+len(raw)));extra_captures.append(dict(path=str(path),sha256=sha(path),capturedBytes=32))
    assert len(windows)<=64 and sum(len(bytes.fromhex(w['hex']))for w in windows)<=65536
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    proof=dict(status='INCOMPLETE',captureReceiptSHA256=sha(a.capture),modelReceiptSHA256=sha(a.model),
        previousPreparationReceiptSHA256=sha(previous/'receipt.json'),gameSHA256=sha(original),
        originalLocalInput=local,originalImagePatched=False,guestStateInjected=False,nativeCodeExecuted=False,
        actualCapturedBytes=32,additionalUnexecutedModelCandidateBytes=len(candidate)-32,
        extraModelWindows=extra_models,extraCapturedWindows=extra_captures,
        capturedRVA=rva,windowBytes=len(candidate),liveByteGuardsRequired=True,
        phoneUsed=False,completeGtaBake=False,gameplayQualified=False,canPlay=False,
        sourceSHA256={**qualified_sources,str(Path(__file__).resolve().relative_to(ROOT)):sha(Path(__file__).resolve())})
    if a.instruction_qualification:proof['instructionQualificationSHA256']=sha(a.instruction_qualification)
    try:
        manifest=prepare(original,a.decoder.resolve(),out/'prepared',backend_imports=True,partial=True,
            maximum_instructions=65536,large_image=True,entry_startup=True,execution_windows=windows)
        assert manifest['binaryAssets']==old['binaryAssets'] and manifest['inputSHA256']==old['inputSHA256']
        assert manifest['preparedInstructionGuardVersion']==2 and not manifest['runtimeCodeGeneration']
        new_ops={str(address):op for address,op in manifest['operations'].items()}
        metadata_only=[]
        for address,op in old['operations'].items():
            if not (rva<=int(address)<rva+len(candidate) or any(lo<=int(address)<hi for lo,hi in additional_intervals)):
                # Extending a window changes its provenance digest for earlier
                # operations too. Their exact instruction bytes, guards,
                # operands and edges must remain unchanged.
                revised=new_ops[address]
                assert {k:v for k,v in revised.items()if k!='codeWindowSHA256'}=={k:v for k,v in op.items()if k!='codeWindowSHA256'},address
                if revised!=op:metadata_only.append(int(address))
        start=new_ops[str(rva)]
        assert start['guardExpectedBytes']==candidate[:start['length']].hex()
        proof.update(status='LOCAL_GTA_REACHED_CODE_WINDOW_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'),originalBinaryAssetsUnchanged=True,
            allPriorOperationsOutsideWindowIdentical=not metadata_only,
            allPriorOutsideWindowInstructionSemanticsIdentical=True,extendedWindowMetadataOnlyOperations=metadata_only,
            preparedInstructions=manifest['reachableInstructions'],
            newWindowUnsupportedStops=[s for s in manifest['unsupportedInstructions']if rva<=s['rva']<rva+len(candidate)])
        assert all(sha(ROOT/n)==h for n,h in proof['sourceSHA256'].items())
    except BaseException as error:
        proof['failure']=type(error).__name__+': '+str(error);raise
    finally:
        proof['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps({k:proof[k]for k in ['status','actualCapturedBytes','additionalUnexecutedModelCandidateBytes','newWindowUnsupportedStops']}))


if __name__=='__main__':main()
