#!/usr/bin/env python3
"""Prepare the actually reached helper from its new checked live-byte capture.

Only offline captured-code coverage changes. Preserve original bytes, runtime,
ISA emitters, all earlier scalar bodies and the same selected constructor roots.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from compare_jsnow_constructor_batch_progress import ROOT,BASE,load_inputs,compare,read,sha
from prepare_jsnow_constructor_batch_aligned import merge_windows
from prepare_jsnow_compact_state import BLOCK
from jsnow_btr_provenance import verify


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    inputs=load_inputs();parent=BASE/'gta-constructor-batch-code-v3';recipe=inputs['evidence']['recipe'];old=inputs['evidence']['manifest']
    prior=BASE/'gta-constructor-batch-startup-v1';capture=read(prior/'receipt.json');verify(prior,capture)
    assert capture['status']=='ORIGINAL_GTA_CONSTRUCTOR_BATCH_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert capture['result']==read(prior/'reentry.stdout')
    assert compare(inputs,capture,old,(prior/'OwnedStartupConsumer.c').read_text())==capture['comparison']
    investigation_path=BASE/'constructor-batch-progress-investigation-v1.json';investigation=read(investigation_path)
    assert investigation['captureReceiptSHA256']==sha(prior/'receipt.json')and investigation['findings']['nativeBudgetDelta']==454
    assert capture['result']['status']==10 and capture['result']['resumeAddress']==capture['result']['stopTarget']=='0x1418a0070'
    original=Path(capture['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==old['inputSHA256']
    sys.path.insert(0,str(ROOT/'jsnow/Compiler'));from PreparePE import PE
    pe=PE(original.read_bytes(),backend_imports=True,large_image=True,allow_exports=False)
    windows=read(parent/'execution-windows.json');sources=[(w['rva'],bytes.fromhex(w['hex']))for w in windows]
    added=[]
    for index,view in enumerate(capture['result']['terminalImageObservation']['windows']):
        window=view['window']
        if int(window['address'],16)!=0x1418a0070:continue
        assert view['requestAdmitted']and window['readable']and window['bytes']==4096
        raw=bytes.fromhex(window['hex']);assert len(raw)==4096 and raw[:13].hex()=='4533c0baa00f0000e95369f7ff'
        pe.read(0x18a0070,len(raw),5)
        sources.append((0x18a0070,raw))
        added.append(dict(observationIndex=index,rva=0x18a0070,bytes=len(raw),hex=raw.hex(),sha256=hashlib.sha256(raw).hexdigest()))
    assert len(added)==2 and added[0]['hex']==added[1]['hex']
    out=args.output.resolve();out.relative_to(BASE);out.mkdir(parents=True,exist_ok=False)
    ledger=dict(schema='jsnow.reached-constructor-lock-helper/1',priorPreparationReceiptSHA256=sha(parent/'receipt.json'),
        captureReceiptSHA256=sha(prior/'receipt.json'),investigationSHA256=sha(investigation_path),
        originalInputSHA256=sha(original),priorWindowsSHA256=sha(parent/'execution-windows.json'),
        addedActualCheckedCodeReads=added,originalEncryptedCodeSubstituted=False)
    ledger_path=out/'code-provenance.json';ledger_path.write_text(json.dumps(ledger,indent=2)+'\n')
    windows=merge_windows(sources,old['operations'],sha(ledger_path));roots=read(parent/'execution-entry-roots.json')
    total=sum(len(bytes.fromhex(w['hex']))for w in windows)
    options=dict(backend_imports=True,partial=True,maximum_instructions=65536,large_image=True,entry_startup=True,
        constructor_intake_profile=True,execution_windows=windows,execution_entry_roots=roots,execution_window_byte_limit=total)
    for name,value in [('execution-windows.json',windows),('execution-entry-roots.json',roots),('options.json',options)]:
        (out/name).write_text(json.dumps(value,indent=2)+'\n')
    record=dict(status='INCOMPLETE',previousPreparationReceiptSHA256=sha(parent/'receipt.json'),
        captureReceiptSHA256=sha(prior/'receipt.json'),codeProvenanceSHA256=sha(ledger_path),
        activeCompilerChanged=False,candidateCompilerValidationProfileChanged=True,decoderAndInstructionEmittersUnchanged=True,
        runtimeChanged=False,nativeExecutionBoundsChanged=False,originalGamePatched=False,liveByteGuardsRequired=True,
        sameEntryRoots=True,onlyNewEntryRootsAdded=[],windows=len(windows),capturedBytes=total,
        projectionFunctions=recipe['projectionFunctions'],projectionQualification=recipe['projectionQualification'],
        projectionParentPath=recipe['projectionParentPath'],sourceSHA256={name:sha(ROOT/name)for name in (
            'Scripts/prepare_jsnow_constructor_lock_helper.py','Scripts/compare_jsnow_constructor_batch_progress.py',
            'Scripts/prepare_jsnow_constructor_batch_aligned.py','jsnow/Compiler/PreparePE.py')},
        priorPreconditionFailureSourceSHA256=sha(BASE/'constructor-lock-helper-preparer-before-v2/manifest.json'),
        actualNewContinuationExecuted=False,phoneUsed=False,gameFrameProduced=False)
    try:
        candidate=BASE/'constructor-static-profile-design-v1/compiler-tree/jsnow/Compiler'
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        program=('import json,sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);from PreparePE import prepare;'
            'prepare(Path(sys.argv[2]),Path(sys.argv[3]),Path(sys.argv[4]),**json.loads(Path(sys.argv[5]).read_bytes()))')
        command=[sys.executable,'-c',program,str(candidate),str(original),str(decoder),str(out/'prepared'),str(out/'options.json')]
        record['command']=command
        with(out/'prepare.stdout').open('w')as so,(out/'prepare.stderr').open('w')as se:
            subprocess.run(command,stdout=so,stderr=se,check=True,timeout=300)
        new=read(out/'prepared/manifest.json');assert new['sourceSHA256']==old['sourceSHA256']and new['binaryAssets']==old['binaryAssets']
        semantic=lambda op:{k:v for k,v in op.items()if k!='codeWindowSHA256'}
        changed=[]
        for address,op in old['operations'].items():
            current=new['operations'][address]
            if semantic(op)==semantic(current):continue
            assert op.get('control')=='unsupported'and(op.get('codeWindowRequired')or op.get('codeWindowBoundary')),address
            assert 'guardExpectedBytes'in current
            if op.get('codeWindowBoundary'):assert current['guardExpectedBytes'].startswith(op['guardExpectedBytes'])
            changed.append(address)
        assert str(0x18a0070)in changed
        raw_parent=Path(recipe['projectionParentPath'])
        raw_functions={m[1]:m[0]for m in BLOCK.finditer((raw_parent/'prepared/PreparedProgram.c').read_text())}
        previous={m[1]:m[0]for m in BLOCK.finditer((parent/'prepared/PreparedProgram.c').read_text())}
        inherited={v['function']for v in recipe['projectionFunctions']};seen=set();full=set()
        def inherit(match):
            if match[1]in inherited:
                assert match[0]==raw_functions[match[1]];seen.add(match[1]);return previous[match[1]]
            full.add(match[1]);return match[0]
        for source in[out/'prepared/PreparedProgram.c',*(out/'prepared').glob('PreparedGroup-*.c')]:
            source.write_text(BLOCK.sub(inherit,source.read_text()))
        assert seen==inherited
        current={m[1]:m[0]for m in BLOCK.finditer((out/'prepared/PreparedProgram.c').read_text())}
        assert all(current.get(name)==body for name,body in previous.items())
        new['nativeStateProjection']=dict(old['nativeStateProjection'],parentReceiptSHA256=sha(parent/'receipt.json'),
            inheritedByteIdenticalFunctions=True,newFunctionBodiesUseOriginalFullStateCopy=sorted(full))
        new['generatedSourceSHA256']=sha(out/'prepared/PreparedProgram.c')
        new['translationUnits']={name:sha(out/'prepared'/name)for name in new['translationUnits']}
        (out/'prepared/manifest.json').write_text(json.dumps(new,indent=2)+'\n')
        for name,digest in new['binaryAssets'].items():
            assert sha(parent/'prepared'/name)==sha(out/'prepared'/name)==digest
            target=out/'prepared'/name;temp=target.with_name(target.name+'.clone');subprocess.run(['cp','-c',parent/'prepared'/name,temp],check=True);temp.replace(target)
        record.update(status='ACTUAL_REACHED_CONSTRUCTOR_LOCK_HELPER_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'),preparedInstructions=new['reachableInstructions'],
            replacedLiveCoverageStops=changed,allPriorScalarBodiesByteIdentical=len(previous),explicitUnsupportedStops=new['unsupportedInstructions'])
        assert sha(original)==old['inputSHA256']
    except BaseException as error:record['failure']=type(error).__name__+': '+str(error);raise
    finally:
        record['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps({k:record[k]for k in ('status','preparedInstructions','windows','capturedBytes','replacedLiveCoverageStops')}))


if __name__=='__main__':main()
