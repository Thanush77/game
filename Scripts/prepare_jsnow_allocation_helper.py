#!/usr/bin/env python3
"""Admit the byte-identical qualified preparation policy and full captured helper."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from prepare_jsnow_compact_state import BLOCK

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def verify(folder,record):
    for n,d in record.get('artifactSHA256',{}).items():assert sha(folder/n)==d,n
    for n,d in record['sourceSHA256'].items():
        if sha(ROOT/n)==d:continue
        choices={'jsnow/Compiler/PreparePE.py':'code-window-capacity-before-v1',
            'jsnow/Compiler/PrepareInstructions.py':'memory-divide-before-v1',
            'Scripts/replay_jsnow_vm_forwarder.py':'vm-forwarder-driver-before-v2'}
        assert n in choices,n
        frozen=BASE/choices[n];index=read(frozen/'manifest.json')
        assert index['filesSHA256'][n]==sha(frozen/n)==d,n
        if n.endswith('PreparePE.py'):
            assert index['priorCaptureSHA256']==sha(BASE/'gta-memory-divide-startup-v1/receipt.json')
        if (folder/'sources'/n).exists():assert sha(folder/'sources'/n)==d,n

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    parent=BASE/'gta-memory-divide-code-v2';recipe=read(parent/'receipt.json')
    old=read(parent/'prepared/manifest.json')
    capture_path=BASE/'gta-memory-divide-startup-v1/receipt.json';capture=read(capture_path)
    analysis_path=BASE/'memory-divide-investigation-v1.json';analysis=read(analysis_path)
    candidate=BASE/'code-window-capacity-candidate-v1';qualification=read(candidate/'receipt.json')
    draft=BASE/'code-window-capacity-design-v1';design=read(draft/'design.json')
    assert capture['status']=='ORIGINAL_GTA_MEMORY_DIVIDE_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert analysis['status']=='ACTUAL_GTA_MEMORY_DIVIDE_ALLOCATION_RESULTS_AND_TABLE_STORES_VERIFIED_NOT_GAMEPLAY'
    assert analysis['captureReceiptSHA256']==sha(capture_path) and len(analysis['alteredEvidenceRejected'])==12
    assert qualification['status']=='EXPLICIT_49_BYTE_CAPTURE_EXTENSION_CANDIDATE_PREPARES_ORIGINAL_HELPER_NOT_EXECUTED'
    assert len(qualification['controls'])==11
    assert qualification['priorPreparationSHA256']==sha(parent/'receipt.json')
    assert qualification['candidateSHA256']==design['candidateSHA256']==sha(ROOT/'jsnow/Compiler/PreparePE.py')
    assert sha(draft/'PreparePE.candidate.py')==design['candidateSHA256']
    for folder,record in ((parent,recipe),(capture_path.parent,capture),(analysis_path.parent,analysis),(candidate,qualification)):
        verify(folder,record)
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(recipe['sourceSHA256'])|set(capture['sourceSHA256'])|{'Scripts/prepare_jsnow_allocation_helper.py',
        'Scripts/check_jsnow_code_window_capacity.py','Scripts/inspect_jsnow_memory_divide.py'}
    r=dict(status='INCOMPLETE',captureReceiptSHA256=sha(capture_path),analysisSHA256=sha(analysis_path),
        previousPreparationReceiptSHA256=sha(parent/'receipt.json'),
        capacityQualificationSHA256=sha(candidate/'receipt.json'),sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},
        originalGamePatched=False,runtimeChanged=False,compilerChanged=True,actualHelperReturned=False,
        gameFrameProduced=False,gameplayQualified=False,phoneUsed=False,executionBoundsChanged=False,
        defaultPreparationBoundChanged=False,explicitPreparationByteLimit=65585,
        qualificationReusedNotRerun=True,candidateFunctionIdenticalToAppliedCompiler=True)
    try:
        for n in sorted(names):
            dst=out/'sources'/n;dst.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run(['cp','-c',ROOT/n,dst],check=True)
        subprocess.run(['cp','-cR',candidate/'prepared',out/'prepared'],check=True)
        windows=read(parent/'execution-windows.json')
        prior_capture=read(BASE/'gta-adjacent-constructors-startup-v1/receipt.json')
        live=bytes.fromhex(prior_capture['result']['terminalImageObservation']['windows'][0]['window']['hex'])
        assert live[:322]==bytes.fromhex(windows[-1]['hex'])
        windows[-1]={**windows[-1],'hex':live[:371].hex()}
        assert sum(len(bytes.fromhex(w['hex']))for w in windows)==65585
        (out/'execution-windows.json').write_text(json.dumps(windows,indent=2)+'\n')
        (out/'execution-entry-roots.json').write_bytes((parent/'execution-entry-roots.json').read_bytes())
        new=read(out/'prepared/manifest.json')
        assert new['executionWindowByteLimit']==65585 and new['binaryAssets']==old['binaryAssets']
        assert new['executionEntryRoots']==old['executionEntryRoots']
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
        new['nativeStateProjection']={**old['nativeStateProjection'],
            'parentReceiptSHA256':sha(parent/'receipt.json'),'inheritedByteIdenticalFunctions':True,
            'newFunctionBodiesUseOriginalFullStateCopy':sorted(full)}
        new['generatedSourceSHA256']=sha(out/'prepared/PreparedProgram.c')
        for n in new['translationUnits']:new['translationUnits'][n]=sha(out/'prepared'/n)
        (out/'prepared/manifest.json').write_text(json.dumps(new,indent=2)+'\n')
        changed=[];hash_only=[]
        for n,op in old['operations'].items():
            current=new['operations'][n]
            if current==op:continue
            if {k:v for k,v in op.items()if k!='codeWindowSHA256'}=={k:v for k,v in current.items()if k!='codeWindowSHA256'}:
                assert 0x12e3ce4<=int(n)<0x12e3e26;hash_only.append(n);continue
            assert op['control']=='unsupported' and op['codeWindowRequired']
            assert int(n)in(0x12e3e26,0x12e3e39);changed.append(n)
        assert len(changed)==2
        r.update(status='ACTUAL_GTA_COMPLETE_CAPTURED_ALLOCATION_HELPER_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'),priorSupportedOperationsIdentical=True,
            onlyUncoveredStopReplaced=changed,earlierWindowDigestOnlyChanges=len(hash_only),
            originalBinaryAssetsUnchanged=True,preparedInstructions=new['reachableInstructions'],windows=len(windows),
            capturedBytes=65585,newWindowBytes=371,entryRootsUnchanged=True,inheritedProjectedFunctions=len(seen),
            projectionFunctions=recipe['projectionFunctions'],projectionQualification=recipe['projectionQualification'],
            projectionParentPath=str(raw_parent),explicitUnsupportedStops=new['unsupportedInstructions'],
            nextDirectCallee='0x1412dde88',nextDirectCalleeCovered=False,fullCapturedHelperPrepared=True)
        assert all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items())
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in ('status','preparedInstructions','windows','capturedBytes')}))

if __name__=='__main__':main()
