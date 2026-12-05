#!/usr/bin/env python3
"""Prepare the observed post-allocation consumer with the qualified VM runtime.

Keep the original indirect-root observation as the baseline input contract for
the sealed replay driver, and separately bind every later observation/analysis.
No receipt, original input, state or prior executable translation is rewritten.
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

def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('previous','capture','analysis','vm-proof','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();previous=a.previous.resolve();capture=read(a.capture);analysis=read(a.analysis)
    old=read(previous/'prepared/manifest.json');recipe=read(previous/'receipt.json')
    vm=read(a.vm_proof);frozen=BASE/'virtual-memory-before-v1';before=read(frozen/'manifest.json')
    assert vm['status']=='PROCESS_SHARED_DATA_VM_QUALIFIED_WITH_EXACT_GTA_CANDIDATE_SIZE_NOT_GAMEPLAY'and not vm.get('failure')
    assert vm['sourceBeforeManifestSHA256']==sha(frozen/'manifest.json')
    verify_artifacts(a.vm_proof.parent,vm)
    for n,d in vm['sourceSHA256'].items():assert sha(ROOT/n)==d,n
    assert capture['status']=='ORIGINAL_GTA_INITIALIZER_GUARDED_CONTINUATION_OBSERVED_NOT_GAMEPLAY'and not capture.get('failure')
    assert analysis['status']=='ACTUAL_GTA_VM_ALLOCATION_AND_NOACCESS_TAIL_VERIFIED_NOT_GAMEPLAY'
    assert analysis['captureReceiptSHA256']==sha(a.capture)and len(analysis['changedEvidenceRejected'])==8
    # The investigation binds the exact capture receipt, whose own manifest
    # digest is checked here; it does not duplicate that field at its top level.
    assert capture['manifestSHA256']==sha(previous/'prepared/manifest.json')
    assert capture['preparedReceiptSHA256']==sha(previous/'receipt.json')
    verify_artifacts(previous,recipe);verify_artifacts(a.capture.parent,capture)
    for n,d in analysis['sourceSHA256'].items():assert sha(ROOT/n)==d,n
    baseline_capture=BASE/'gta-initializer-image-observation-v1/receipt.json'
    baseline_analysis=BASE/'initializer-live-images-investigation-v1.json'
    assert recipe['captureReceiptSHA256']==sha(baseline_capture)and recipe['analysisSHA256']==sha(baseline_analysis)
    original=Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==capture['gameSHA256']==old['inputSHA256']
    result=capture['result'];assert result['status']==10 and result['stopTarget']==result['resumeAddress']
    terminal=result['terminalImageObservation'];assert terminal['cpuResultAndSnapshotUnchanged']
    observed=terminal['windows'][0];assert observed['requestAdmitted']
    window=observed['window'];assert window['address']==result['resumeAddress']and window['bytes']==4096 and window['readable']
    captured=bytes.fromhex(window['hex']);assert len(captured)==4096
    raw=captured[:512] # Explicit observed prefix, within the unchanged total code-window budget.
    rva=int(window['address'],16)-0x140000000
    stopped=old['operations'][str(rva)];assert stopped['codeWindowRequired']and stopped['bytes']!=raw[:stopped['length']].hex()
    windows=read(previous/'execution-windows.json');roots=read(previous/'execution-entry-roots.json')
    metadata=[dict(rva=w['rva'],bytes=len(bytes.fromhex(w['hex'])),sha256=hashlib.sha256(bytes.fromhex(w['hex'])).hexdigest(),
        provenanceSHA256=w['provenanceSHA256'])for w in windows]
    assert metadata==old['executionCodeWindows']and roots==old['executionEntryRoots']
    assert all(rva+len(raw)<=w['rva']or w['rva']+len(bytes.fromhex(w['hex']))<=rva for w in windows)
    add_window(windows,dict(rva=rva,hex=raw.hex(),provenanceSHA256=sha(a.capture)))
    assert len(windows)<=64 and sum(len(bytes.fromhex(w['hex']))for w in windows)<=65536
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe';assert sha(decoder)==old['decoderSHA256']
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(analysis['sourceSHA256'])|set(vm['sourceSHA256'])|{'Scripts/prepare_jsnow_vm_consumer.py'}
    record=dict(status='INCOMPLETE',captureReceiptSHA256=sha(baseline_capture),analysisSHA256=sha(baseline_analysis),
        additionalObservedStepReceiptSHA256=sha(a.capture),additionalObservedStepAnalysisSHA256=sha(a.analysis),
        virtualMemoryQualificationSHA256=sha(a.vm_proof),sourceBeforeManifestSHA256=sha(frozen/'manifest.json'),
        previousPreparationReceiptSHA256=sha(previous/'receipt.json'),gameSHA256=capture['gameSHA256'],
        sourceSHA256={n:sha(ROOT/n)for n in names},addedActualCodeWindow=dict(rva=rva,bytes=len(raw),capturedBytes=len(captured),admittedPrefixBytes=512),
        originalIndirectEntryRootObservationRetained=True,additionalIndirectRootAdded=False,
        originalGamePatched=False,guestStateInjected=False,runtimeChanged=True,liveByteGuardsRequired=True,
        phoneUsed=False,gameplayQualified=False,gameFrameProduced=False)
    try:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        (out/'execution-windows.json').write_text(json.dumps(windows,indent=2)+'\n')
        (out/'execution-entry-roots.json').write_text(json.dumps(roots,indent=2)+'\n')
        new=prepare(original,decoder,out/'prepared',backend_imports=True,partial=True,maximum_instructions=65536,
                    large_image=True,entry_startup=True,execution_windows=windows,execution_entry_roots=roots)
        assert new['binaryAssets']==old['binaryAssets']and new['preparedInstructionGuardVersion']==2 and not new['runtimeCodeGeneration']
        operations={str(n):op for n,op in new['operations'].items()};replaced=[]
        for address,op in old['operations'].items():
            if not rva<=int(address)<rva+len(raw):assert operations[address]==op,address
            else:
                assert op.get('codeWindowRequired')and op['control']=='unsupported',address
                replaced.append(int(address))
        baseline=read(BASE/'gta-cpuid-code-v1/prepared/manifest.json')
        for address,op in baseline['operations'].items():assert operations[address]==op,address
        assert operations[str(rva)]['guardExpectedBytes']==raw[:operations[str(rva)]['length']].hex()
        raw_parent=Path(recipe['projectionParentPath'])
        raw_functions={m[1]:m[0]for m in BLOCK.finditer((raw_parent/'prepared/PreparedProgram.c').read_text())}
        prior_functions={m[1]:m[0]for m in BLOCK.finditer((previous/'prepared/PreparedProgram.c').read_text())}
        inherited={v['function']for v in recipe['projectionFunctions']};seen=set();full=set()
        def inherit(match):
            name=match[1]
            if name in inherited:
                assert match[0]==raw_functions[name],name
                seen.add(name);return prior_functions[name]
            full.add(name);return match[0]
        for path in [out/'prepared/PreparedProgram.c',*(out/'prepared').glob('PreparedGroup-*.c')]:
            path.write_text(BLOCK.sub(inherit,path.read_text()))
        assert seen==inherited and len(seen)==old['nativeStateProjection']['functions']
        new['nativeStateProjection']={**old['nativeStateProjection'],'inheritedByteIdenticalFunctions':True,
            'parentReceiptSHA256':sha(previous/'receipt.json'),'newFunctionBodiesUseOriginalFullStateCopy':sorted(full)}
        new['generatedSourceSHA256']=sha(out/'prepared/PreparedProgram.c')
        for n in new['translationUnits']:new['translationUnits'][n]=sha(out/'prepared'/n)
        (out/'prepared/manifest.json').write_text(json.dumps(new,indent=2)+'\n')
        record.update(status='ACTUAL_GTA_INITIALIZER_LIVE_WINDOWS_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'),priorOperationsIdentical=True,
            outsideNewWindowPriorOperationsIdentical=True,onlyPreviouslyUncoveredStopOperationsReplaced=replaced,
            cpuidBaselineOperationsIdentical=True,originalBinaryAssetsUnchanged=True,
            preparedInstructions=new['reachableInstructions'],inheritedProjectedFunctions=len(seen),
            projectionFunctions=recipe['projectionFunctions'],projectionQualification=recipe['projectionQualification'],
            projectionParentPath=str(raw_parent),projectionQualificationEvidenceReusedNotRerun=True,
            explicitUnsupportedStops=new['unsupportedInstructions'],
            targetWindowUnsupportedStops=[v for v in new['unsupportedInstructions']if rva<=v['rva']<rva+len(raw)])
        assert all(sha(ROOT/n)==d for n,d in record['sourceSHA256'].items())
    except BaseException as error:record['failure']=type(error).__name__+': '+str(error);raise
    finally:
        record['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps({k:record.get(k)for k in ('status','preparedInstructions','onlyPreviouslyUncoveredStopOperationsReplaced','targetWindowUnsupportedStops')}))

if __name__=='__main__':main()
