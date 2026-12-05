#!/usr/bin/env python3
"""Admit the reached indexed forwarding entry and one guarded static dependency."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys
import check_jsnow_constructor_batch_model as core
import compare_jsnow_critical_default_progress as previous
from prepare_jsnow_compact_state import BLOCK

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def reached_evidence(capture, manifest, windows, image):
    result=capture['result'];last=result['sliceSamples'][-1]
    assert result['status']==6 and result['resumeAddress']==result['stopAddress']==last['ip']=='0x14000130c'
    assert result['stopTarget']=='0x1412df684' and last['registers'][0]=='0x141b4b9f0'
    assert last['registers'][1]=='0x141f1f4d0' and last['registers'][9]=='0x0'
    caller=manifest['operations'][str(0x130c)]
    assert caller['control']=='indirect-jump' and caller['bytes']==caller['guardExpectedBytes']=='48ff6040'
    assert caller['base']==0 and caller['index']==-1 and caller['displacement']==64
    views=result['terminalImageObservation']['windows'];table=views[2]
    assert table['requestAdmitted'] and table['window']['readable'] and table['window']['address']=='0x141b4b9f0'
    assert struct.unpack_from('<Q',bytes.fromhex(table['window']['hex']),64)[0]==0x1412df684
    target=views[1];assert target['requestAdmitted'] and target['window']['readable'] and target['window']['address']=='0x1412df684'
    spans=[(w['rva'],bytes.fromhex(w['hex']))for w in windows]
    prefix='4963c1488b4cc108488b0148ff6040'
    prefix_bytes=bytes.fromhex(prefix)
    assert core.span_bytes(spans,0x12df684,len(prefix_bytes))==prefix_bytes
    live=bytes.fromhex(target['window']['hex']);assert live[:len(prefix_bytes)]==prefix_bytes
    containing=next((lo,raw)for lo,raw in spans if lo<=0x12df684<lo+len(raw))
    size=min(len(live),containing[0]+len(containing[1])-0x12df684)
    assert size>=len(prefix_bytes) and core.span_bytes(spans,0x12df684,size)==live[:size]
    descriptor=views[4]
    assert descriptor['requestAdmitted'] and descriptor['window']['readable'] and descriptor['window']['address']=='0x141f19190'
    assert struct.unpack_from('<Q',bytes.fromhex(descriptor['window']['hex']))[0]==0x141b4b1e0
    slot=0x141b4b1e0+64
    with image.open('rb')as f:f.seek(slot-0x140000000);raw=f.read(8)
    assert raw.hex()=='f0f72d4101000000' and struct.unpack('<Q',raw)[0]==0x1412df7f0
    assert core.span_bytes(spans,0x12df7f0,20).hex()=='48895c240848896c24104889742418574883ec20'
    assert all(str(a)not in manifest['operations']for a in(0x12df684,0x12df7f0))
    return dict(actualCallsite='0x14000130c',actualTarget='0x1412df684',actualLiveSlot='0x141b4ba30',
        actualTargetPrefix=prefix,actualCapturedTargetBytesCompared=size,
        currentOwnerRegister='0x141f1f4d0',currentIndexRegister='0x0',currentOwnerPlus8IndependentlyCaptured=False,
        observedDescriptor='0x141f19190',observedDescriptorVtable='0x141b4b1e0',
        staticDependentSlot=hex(slot),staticDependentSlotBytes=raw.hex(),staticDependentTarget='0x1412df7f0',
        staticDependentSlotCapturedLive=False,dependentCallObserved=False,livePointerAndTargetAndByteGuardsRetained=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    inputs=previous.load_inputs();parent=BASE/'gta-constructor-lock-helper-code-v2';recipe=read(parent/'receipt.json')
    old=read(parent/'prepared/manifest.json');folder=BASE/'gta-critical-default-startup-v2';capture=read(folder/'receipt.json')
    core.verify_files(folder,capture)
    assert capture['status']=='ORIGINAL_GTA_CRITICAL_DEFAULT_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert capture['result']==read(folder/'reentry.stdout')
    assert previous.compare(inputs,capture,old,(folder/'OwnedStartupConsumer.c').read_text())==capture['comparison']
    windows=read(parent/'execution-windows.json');proof=reached_evidence(capture,old,windows,parent/'prepared/PreparedImage.bin')
    added=[dict(rva=rva,provenanceSHA256=sha(folder/'receipt.json'))for rva in(0x12df684,0x12df7f0)]
    roots=[*old['executionEntryRoots'],*added];total=old['executionWindowByteLimit']
    original=Path(capture['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==old['inputSHA256']
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(parents=True,exist_ok=False)
    options=dict(backend_imports=True,partial=True,maximum_instructions=65536,large_image=True,entry_startup=True,
        constructor_intake_profile=True,execution_windows=windows,execution_entry_roots=roots,execution_window_byte_limit=total)
    for name,value in [('execution-windows.json',windows),('execution-entry-roots.json',roots),('options.json',options)]:
        (out/name).write_text(json.dumps(value,indent=2)+'\n')
    names=('Scripts/prepare_jsnow_indexed_vtable.py','Scripts/compare_jsnow_critical_default_progress.py','jsnow/Compiler/PreparePE.py')
    r=dict(status='INCOMPLETE',previousPreparationReceiptSHA256=sha(parent/'receipt.json'),captureReceiptSHA256=sha(folder/'receipt.json'),
        targetAdmissionEvidence=proof,onlyNewEntryRootsAdded=added,existingEntryRootsPreserved=True,executionWindowsUnchanged=True,
        activeCompilerChanged=False,candidateCompilerValidationProfileChanged=False,runtimeChanged=False,executionBoundsChanged=False,
        originalGamePatched=False,liveByteGuardsRequired=True,actualNewContinuationExecuted=False,phoneUsed=False,gameFrameProduced=False,
        projectionFunctions=recipe['projectionFunctions'],projectionQualification=recipe['projectionQualification'],
        projectionParentPath=recipe['projectionParentPath'],sourceSHA256={n:sha(ROOT/n)for n in names},
        priorPreflightFailureSHA256=sha(BASE/'indexed-vtable-preparer-before-v2/manifest.json'))
    try:
        candidate=BASE/'constructor-static-profile-design-v1/compiler-tree/jsnow/Compiler'
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        assert sha(decoder)==old['decoderSHA256']
        program=('import json,sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);from PreparePE import prepare;'
            'prepare(Path(sys.argv[2]),Path(sys.argv[3]),Path(sys.argv[4]),**json.loads(Path(sys.argv[5]).read_bytes()))')
        command=[sys.executable,'-c',program,str(candidate),str(original),str(decoder),str(out/'prepared'),str(out/'options.json')];r['command']=command
        with(out/'prepare.stdout').open('w')as so,(out/'prepare.stderr').open('w')as se:
            subprocess.run(command,stdout=so,stderr=se,check=True,timeout=300)
        new=read(out/'prepared/manifest.json')
        assert new['sourceSHA256']==old['sourceSHA256'] and new['binaryAssets']==old['binaryAssets']
        assert new['executionCodeWindows']==old['executionCodeWindows'] and new['executionEntryRoots']==roots
        assert all(new['operations'][at]==op for at,op in old['operations'].items())
        raw_parent=Path(recipe['projectionParentPath'])
        raw=core.functions((raw_parent/'prepared/PreparedProgram.c').read_text());prior=core.functions((parent/'prepared/PreparedProgram.c').read_text())
        inherited={v['function']for v in recipe['projectionFunctions']};seen=set();full=set()
        def inherit(m):
            if m[1]in inherited:assert m[0]==raw[m[1]];seen.add(m[1]);return prior[m[1]]
            full.add(m[1]);return m[0]
        for file in[out/'prepared/PreparedProgram.c',*(out/'prepared').glob('PreparedGroup-*.c')]:file.write_text(BLOCK.sub(inherit,file.read_text()))
        current=core.functions((out/'prepared/PreparedProgram.c').read_text())
        assert seen==inherited and all(current.get(k)==v for k,v in prior.items())
        new['nativeStateProjection']=dict(old['nativeStateProjection'],parentReceiptSHA256=sha(parent/'receipt.json'),
            inheritedByteIdenticalFunctions=True,newFunctionBodiesUseOriginalFullStateCopy=sorted(full))
        new['generatedSourceSHA256']=sha(out/'prepared/PreparedProgram.c')
        new['translationUnits']={name:sha(out/'prepared'/name)for name in new['translationUnits']}
        (out/'prepared/manifest.json').write_text(json.dumps(new,indent=2)+'\n')
        for name,digest in new['binaryAssets'].items():
            assert sha(parent/'prepared'/name)==sha(out/'prepared'/name)==digest
            dest=out/'prepared'/name;temp=dest.with_name(dest.name+'.clone');subprocess.run(['cp','-c',parent/'prepared'/name,temp],check=True);temp.replace(dest)
        r.update(status='REACHED_INDEXED_VTABLE_AND_STATIC_DEPENDENCY_PREPARED_NOT_EXECUTED',manifestSHA256=sha(out/'prepared/manifest.json'),
            preparedInstructions=new['reachableInstructions'],windows=len(windows),capturedBytes=total,
            priorSupportedOperationsIdentical=True,allPriorScalarBodiesByteIdentical=len(prior),
            newOperationRVAs=sorted(set(new['operations'])-set(old['operations']),key=int),explicitUnsupportedStops=new['unsupportedInstructions'])
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in('status','preparedInstructions','windows','capturedBytes','onlyNewEntryRootsAdded')}))


if __name__=='__main__':main()
