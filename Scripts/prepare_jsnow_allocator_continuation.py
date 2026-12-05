#!/usr/bin/env python3
"""Prepare reached allocator code plus an already captured direct dependency.

Preserve the original20 dispatch groups and use a separately qualified lookup
formula for their hot address range. Newly decoded code stays guarded.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import check_jsnow_constructor_batch_model as core
from prepare_jsnow_constructor_batch_aligned import merge_windows
from prepare_jsnow_stable_indexed_layout import layout_functions
from prepare_jsnow_compact_state import BLOCK
import compare_jsnow_stable_indexed_progress as previous
from compare_jsnow_stable_indexed_progress import sections

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    inputs=previous.load_inputs();current=BASE/'gta-indexed-vtable-stable-code-v1';old=inputs['evidence']['manifest']
    raw_recipe=read(BASE/'gta-indexed-vtable-code-v2/receipt.json');prior=BASE/'gta-stable-indexed-startup-v1'
    capture=read(prior/'receipt.json');core.verify_files(prior,capture)
    assert capture['status']=='ORIGINAL_GTA_STABLE_INDEXED_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert capture['result']==read(prior/'reentry.stdout')
    assert previous.compare(inputs,capture,old,(prior/'OwnedStartupConsumer.c').read_text())==capture['comparison']
    result=capture['result'];assert result['status']==10 and result['resumeAddress']==result['stopTarget']=='0x1412e0dc0'
    assert result['sliceSamples'][-1]['registers'][1]=='0x141f19190'
    assert result['sliceSamples'][-1]['registers'][2]=='0x3ff0'and result['sliceSamples'][-1]['registers'][8]=='0x4000'
    original=Path(capture['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==old['inputSHA256']
    windows=read(current/'execution-windows.json');sources=[(w['rva'],bytes.fromhex(w['hex']))for w in windows];added=[]
    for i,view in enumerate(result['terminalImageObservation']['windows']):
        w=view['window']
        if int(w['address'],16)!=0x1412e0dc0:continue
        assert view['requestAdmitted']and w['readable']and w['bytes']==4096
        raw=bytes.fromhex(w['hex']);assert len(raw)==4096 and raw.startswith(bytes.fromhex('48895c240848896c2410488974241857'))
        sources.append((0x12e0dc0,raw));added.append(dict(receiptSHA256=sha(prior/'receipt.json'),windowIndex=i,rva=0x12e0dc0,hex=raw.hex(),capturedInCurrentRun=True))
    assert len(added)==2 and added[0]['hex']==added[1]['hex']
    dependency_folder=BASE/'gta-memory-btr-startup-v1';dependency=read(dependency_folder/'receipt.json');core.verify_files(dependency_folder,dependency)
    assert dependency['gameSHA256']==capture['gameSHA256']
    view=dependency['result']['terminalImageObservation']['windows'][1];w=view['window']
    assert view['requestAdmitted']and w['readable']and w['address']=='0x1412dfc20'and w['bytes']==4096
    raw=bytes.fromhex(w['hex']);assert raw[0x408:0x408+8].hex()=='488bc44889580848'
    sources.append((0x12dfc20,raw));added.append(dict(receiptSHA256=sha(dependency_folder/'receipt.json'),windowIndex=1,
        rva=0x12dfc20,hex=raw.hex(),capturedInCurrentRun=False,requiredDirectTarget='0x1412e0028',liveGuardsStillRequired=True))
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(parents=True,exist_ok=False)
    ledger=dict(schema='jsnow.original-allocator-captured-code/1',priorPreparationSHA256=inputs['evidence']['recipeSHA256'],
        captureSHA256=sha(prior/'receipt.json'),addedCheckedCaptures=added,originalInputSHA256=sha(original))
    (out/'code-provenance.json').write_text(json.dumps(ledger,indent=2)+'\n');ledger_sha=sha(out/'code-provenance.json')
    windows=merge_windows(sources,old['operations'],ledger_sha);total=sum(len(bytes.fromhex(w['hex']))for w in windows)
    roots=read(current/'execution-entry-roots.json')
    options=dict(backend_imports=True,partial=True,maximum_instructions=65536,large_image=True,entry_startup=True,
        constructor_intake_profile=True,execution_windows=windows,execution_entry_roots=roots,execution_window_byte_limit=total)
    for name,value in(('execution-windows.json',windows),('execution-entry-roots.json',roots),('options.json',options)):(out/name).write_text(json.dumps(value,indent=2)+'\n')
    r=dict(status='INCOMPLETE',previousPreparationReceiptSHA256=inputs['evidence']['recipeSHA256'],captureReceiptSHA256=sha(prior/'receipt.json'),
        codeProvenanceSHA256=ledger_sha,projectionFunctions=raw_recipe['projectionFunctions'],projectionQualification=raw_recipe['projectionQualification'],
        projectionParentPath=raw_recipe['projectionParentPath'],activeCompilerChanged=False,instructionEmittersChanged=False,runtimeChanged=False,
        isolatedCompilerLayoutChanged=True,executionBoundsChanged=False,originalGamePatched=False,liveByteGuardsRequired=True,
        sourceSHA256={n:sha(ROOT/n)for n in('Scripts/prepare_jsnow_allocator_continuation.py','Scripts/prepare_jsnow_stable_indexed_layout.py',
            'Scripts/prepare_jsnow_dispatch_lookup_fast.py','Scripts/compare_jsnow_stable_indexed_progress.py')},
        fastLookupQualificationSHA256=sha(BASE/'dispatch-lookup-fast-qualified-v1/receipt.json'),
        onlyNewEntryRootsAdded=[],actualNewContinuationExecuted=False,phoneUsed=False,gameFrameProduced=False,
        priorPreflightDiagnosticSHA256=sha(BASE/'allocator-preparer-before-v2/manifest.json'),
        priorCoverageScopeFailureSHA256=sha(BASE/'allocator-preparer-before-v3/manifest.json'))
    try:
        candidate=BASE/'constructor-static-profile-design-v1/compiler-tree/jsnow/Compiler';sys.path.insert(0,str(candidate));import PreparePE
        fixed=read(BASE/'gta-constructor-lock-helper-code-v2/prepared/manifest.json');fixed_addresses=sorted(map(int,fixed['operations']))
        fixed_groups=[fixed_addresses[i:i+512]for i in range(0,len(fixed_addresses),512)];state={}
        def partition(body,ops,base,chunk_size=512):
            extra=sorted(set(ops)-set(fixed_addresses));groups=fixed_groups+[extra[i:i+512]for i in range(0,len(extra),512)]
            fn,units,transformed=layout_functions(groups);newbody,count=fn(body,ops,base,chunk_size)
            lo=min(extra)+base;hi=max(extra)+base
            key='        switch(jn_prepared_target_groups[low]) {'
            value=(f'        size_t group;\n        if(cpu->ip>UINT64_C({hi}))group=(low-{len(extra)})/512;\n'
                f'        else if(cpu->ip<UINT64_C({lo}))group=low/512;\n'
                '        else group=jn_prepared_target_groups[low];\n        switch(group) {')
            assert newbody.count(key)==1;newbody[newbody.index(key):newbody.index(key)+1]=value.splitlines()
            owners={at:g for g,members in enumerate(groups)for at in members}
            for index,at in enumerate(sorted(ops)):
                expected=(index-len(extra))//512 if at+base>hi else index//512 if at+base<lo else owners[at]
                assert expected==owners[at]
            state.update(groups=groups,units=units,minimum=lo,maximum=hi,appendedCount=len(extra));return newbody,count
        def units(*args,**kwargs):return state['units'](*args,**kwargs)
        PreparePE.partition_dispatch=partition;PreparePE.translation_units=units
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        new=PreparePE.prepare(original,decoder,out/'prepared',**options);new['operations']={str(k):v for k,v in new['operations'].items()}
        assert new['sourceSHA256']==old['sourceSHA256']and new['binaryAssets']==old['binaryAssets']
        semantic=lambda op:{k:v for k,v in op.items()if k!='codeWindowSHA256'}
        replaced=[]
        for at,op in old['operations'].items():
            current_op=new['operations'][at]
            if semantic(op)==semantic(current_op):continue
            assert op.get('control')=='unsupported'and(op.get('codeWindowRequired')or op.get('codeWindowBoundary')),at
            assert 'guardExpectedBytes'in current_op;replaced.append(at)
        assert str(0x12e0dc0)in replaced
        raw_parent=Path(raw_recipe['projectionParentPath']);raw_functions=core.functions((raw_parent/'prepared/PreparedProgram.c').read_text())
        old_functions=core.functions((current/'prepared/PreparedProgram.c').read_text());inherited={v['function']for v in raw_recipe['projectionFunctions']};seen=set();full=set()
        def inherit(m):
            if m[1]in inherited:assert m[0]==raw_functions[m[1]];seen.add(m[1]);return old_functions[m[1]]
            full.add(m[1]);return m[0]
        for path in[out/'prepared/PreparedProgram.c',*(out/'prepared').glob('PreparedGroup-*.c')]:path.write_text(BLOCK.sub(inherit,path.read_text()))
        assert seen==inherited
        functions=core.functions((out/'prepared/PreparedProgram.c').read_text());assert all(functions.get(k)==v for k,v in old_functions.items())
        fixed_folder=BASE/'gta-constructor-lock-helper-code-v2/prepared'
        unchanged_groups=[];changed_groups=[]
        upgraded_fixed={int(at)for at in replaced if at in fixed['operations']}
        assert upgraded_fixed=={0x12e0254}
        for g in range(20):
            current_source=out/'prepared'/f'PreparedGroup-{g}.c';previous_source=fixed_folder/f'PreparedGroup-{g}.c'
            if sha(current_source)==sha(previous_source):unchanged_groups.append(g);continue
            left,right=sections(previous_source.read_text()),sections(current_source.read_text());assert set(left)==set(right)
            assert {at for at in left if left[at]!=right[at]}==upgraded_fixed.intersection(left)
            changed_groups.append(g)
        assert changed_groups==[1]and all(g in unchanged_groups for g in(17,18,19))
        (out/'layout.json').write_text(json.dumps(dict(schema='jsnow.stable-prepared-layout/1',groups=state['groups']),indent=2)+'\n')
        new['nativeStateProjection']=dict(old['nativeStateProjection'],parentReceiptSHA256=r['previousPreparationReceiptSHA256'],
            inheritedByteIdenticalFunctions=True,newFunctionBodiesUseOriginalFullStateCopy=sorted(full))
        new['nativeDispatchLayout']=dict(schema='jsnow.stable-prepared-layout/1',layoutSHA256=sha(out/'layout.json'),
            basePreparationReceiptSHA256=sha(BASE/'gta-constructor-lock-helper-code-v2/receipt.json'),oldGroupsByteIdentical=False,
            unchangedBaseGroups=unchanged_groups,changedBaseGroups=changed_groups,onlyChangedBaseOperations=sorted(upgraded_fixed),
            outsideAppendedRangeFastPath={k:state[k]for k in('minimum','maximum','appendedCount')})
        new['generatedSourceSHA256']=sha(out/'prepared/PreparedProgram.c');new['translationUnits']={n:sha(out/'prepared'/n)for n in new['translationUnits']}
        (out/'prepared/manifest.json').write_text(json.dumps(new,indent=2)+'\n')
        for name,digest in new['binaryAssets'].items():
            dest=out/'prepared'/name;assert sha(dest)==digest;temp=dest.with_name(dest.name+'.clone');subprocess.run(['cp','-c',current/'prepared'/name,temp],check=True);temp.replace(dest)
        r.update(status='ACTUAL_ALLOCATOR_AND_PRIOR_CAPTURED_DEPENDENCY_PREPARED_NOT_EXECUTED',manifestSHA256=sha(out/'prepared/manifest.json'),
            preparedInstructions=new['reachableInstructions'],windows=len(windows),capturedBytes=total,
            replacedLiveCoverageStops=replaced,priorScalarBodiesPreserved=len(old_functions),unchangedBaseGroups=unchanged_groups,
            changedBaseGroups=changed_groups,onlyChangedBaseOperations=sorted(upgraded_fixed),oldHotGroupsByteIdentical=[17,18,19],
            explicitUnsupportedStops=new['unsupportedInstructions'])
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in('status','preparedInstructions','windows','capturedBytes','replacedLiveCoverageStops')}))


if __name__=='__main__':main()
