#!/usr/bin/env python3
"""Prepare the captured allocation helper without expanding any safety bound."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare
from prepare_jsnow_compact_state import BLOCK

def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def verify(folder,record):
    for n,d in record.get('artifactSHA256',{}).items():assert sha(folder/n)==d,n
    for n,d in record['sourceSHA256'].items():
        if sha(ROOT/n)==d:continue
        if n=='jsnow/Compiler/PrepareInstructions.py':
            frozen=BASE/'memory-divide-before-v1';index=read(frozen/'manifest.json')
            assert index['priorCaptureSHA256']==sha(BASE/'gta-adjacent-constructors-startup-v1/receipt.json')
        else:
            assert n=='Scripts/replay_jsnow_vm_forwarder.py',n
            frozen=BASE/'vm-forwarder-driver-before-v2';index=read(frozen/'manifest.json')
            assert index['captureReceiptSHA256']==sha(BASE/'gta-vm-forwarder-startup-v1/receipt.json')
        assert index['filesSHA256'][n]==sha(frozen/n)==d,n
        # Source-carrying receipts must contain the identical historical file.
        if (folder/'sources'/n).exists():assert sha(folder/'sources'/n)==d,n

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    capture_path=BASE/'gta-adjacent-constructors-startup-v1/receipt.json';capture=read(capture_path)
    analysis_path=BASE/'adjacent-constructors-investigation-v1.json';analysis=read(analysis_path)
    parent=BASE/'gta-adjacent-constructors-code-v2';recipe=read(parent/'receipt.json')
    old=read(parent/'prepared/manifest.json')
    qualification_path=BASE/'memory-divide-v3/receipt.json';qualification=read(qualification_path)
    assert capture['status']=='ORIGINAL_GTA_ADJACENT_CONSTRUCTORS_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert analysis['status']=='ACTUAL_GTA_CONSTRUCTOR_TABLE_WRITES_VERIFIED_NEXT_HELPER_CAPTURED_NOT_GAMEPLAY'
    assert analysis['captureReceiptSHA256']==qualification['captureReceiptSHA256']==sha(capture_path)
    assert qualification['status']=='DIV_RBX_DISP32_INTEL_CHECKED_MEMORY_AND_OWNED_PE_QUALIFIED_NOT_GAMEPLAY'
    assert analysis['findings']['object']['explicitWrittenBytesCompared']==2120
    assert len(analysis['alteredEvidenceRejected'])==12
    assert capture['preparedReceiptSHA256']==sha(parent/'receipt.json')
    assert recipe['manifestSHA256']==sha(parent/'prepared/manifest.json')
    for folder,record in ((capture_path.parent,capture),(analysis_path.parent,analysis),
                          (parent,recipe),(qualification_path.parent,qualification)):
        verify(folder,record)
    window=capture['result']['terminalImageObservation']['windows'][0]
    assert window['requestAdmitted'] and window['window']['readable']
    assert window['window']['address']=='0x1412e3ce4'
    live=bytes.fromhex(window['window']['hex'])
    # The 371-byte helper exceeds the 322 bytes remaining in this capture set.
    # Keep an instruction-aligned prefix; every external edge remains a guard.
    code=live[:322]
    assert code[90:97].hex()=='48f7b3e8010000'
    assert code[242]==0xc3 and code[243:252].hex()=='65488b042558000000'
    assert code[-5:].hex()=='4c89542420'
    windows=read(parent/'execution-windows.json')
    windows.append(dict(rva=0x12e3ce4,hex=code.hex(),provenanceSHA256=sha(capture_path)))
    assert len(windows)==60 and sum(len(bytes.fromhex(w['hex']))for w in windows)==65536
    roots=read(parent/'execution-entry-roots.json')
    original=Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==capture['gameSHA256']==old['inputSHA256']
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder)==qualification['decoderSHA256']==old['decoderSHA256']
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(recipe['sourceSHA256'])|set(qualification['sourceSHA256'])|{'Scripts/prepare_jsnow_memory_divide.py'}
    r=dict(status='INCOMPLETE',captureReceiptSHA256=sha(capture_path),analysisSHA256=sha(analysis_path),
        previousPreparationReceiptSHA256=sha(parent/'receipt.json'),
        memoryDivideQualificationSHA256=sha(qualification_path),
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},compilerChanged=True,runtimeChanged=False,
        originalGamePatched=False,guestStateInjected=False,liveByteGuardsRequired=True,
        gameFrameProduced=False,gameplayQualified=False,phoneUsed=False,actualHelperExecuted=False)
    try:
        for n in sorted(names):
            dst=out/'sources'/n;dst.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run(['cp','-c',ROOT/n,dst],check=True)
        (out/'execution-windows.json').write_text(json.dumps(windows,indent=2)+'\n')
        (out/'execution-entry-roots.json').write_bytes((parent/'execution-entry-roots.json').read_bytes())
        new=prepare(original,decoder,out/'prepared',backend_imports=True,partial=True,
            maximum_instructions=65536,large_image=True,entry_startup=True,
            execution_windows=windows,execution_entry_roots=roots)
        assert new['binaryAssets']==old['binaryAssets'] and new['executionEntryRoots']==old['executionEntryRoots']
        assert not new['runtimeCodeGeneration']
        replaced=[]
        for n,op in old['operations'].items():
            current=new['operations'][int(n)]
            if current!=op:
                assert int(n)==0x12e3ce4 and op['control']=='unsupported' and op['codeWindowRequired']
                assert current['bytes']==current['guardExpectedBytes']=='488bc4'
                replaced.append(n)
        assert replaced==[str(0x12e3ce4)]
        assert new['operations'][0x12e3d3e]['bytes']=='48f7b3e8010000'
        assert new['operations'][0x12e3d3e].get('control')!='unsupported'
        assert new['operations'][0x12e3e26]['control']=='unsupported'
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
        for n in new['binaryAssets']:
            source,target=parent/'prepared'/n,out/'prepared'/n
            assert sha(source)==sha(target);temp=target.with_name(target.name+'.clone')
            subprocess.run(['cp','-c',source,temp],check=True);assert sha(temp)==sha(target);temp.replace(target)
        r.update(status='ACTUAL_GTA_MEMORY_DIVIDE_HELPER_PREFIX_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'),priorSupportedOperationsIdentical=True,
            onlyUncoveredStopReplaced=replaced,originalBinaryAssetsUnchanged=True,
            preparedInstructions=new['reachableInstructions'],windows=len(windows),capturedBytes=65536,
            newWindowBytes=len(code),entryRootsUnchanged=True,inheritedProjectedFunctions=len(seen),
            projectionFunctions=recipe['projectionFunctions'],projectionQualification=recipe['projectionQualification'],
            projectionParentPath=str(raw_parent),explicitUnsupportedStops=new['unsupportedInstructions'],
            helperEntry='0x1412e3ce4',preparedEndExclusive='0x1412e3e26',
            nextSuccessEdgeRequiresCoverage='0x1412e3e26',wholeHelperBytes=371,
            fullHelperPrepared=False,executionBoundsChanged=False,codeCaptureBoundsChanged=False)
        assert all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items())
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in ('status','preparedInstructions','windows','capturedBytes','newWindowBytes')}))

if __name__=='__main__':main()
