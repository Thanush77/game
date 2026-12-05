#!/usr/bin/env python3
"""Prepare the17 bounded, captured small-copy cases reached by original GTA.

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
import compare_jsnow_string_duplicate_progress as previous
from compare_jsnow_stable_indexed_progress import sections

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    current=BASE/'gta-string-duplicate-code-v2';parent=read(current/'receipt.json');core.verify_files(current,parent)
    old=read(current/'prepared/manifest.json');assert sha(current/'prepared/manifest.json')==parent['manifestSHA256']
    raw_recipe=read(BASE/'gta-indexed-vtable-code-v2/receipt.json');prior=BASE/'gta-string-duplicate-startup-v2'
    capture=read(prior/'receipt.json');core.verify_files(prior,capture)
    assert capture['status']=='ORIGINAL_GTA_STRING_DUPLICATION_OBSERVED_NOT_GAMEPLAY' and capture['result']==read(prior/'reentry.stdout')
    analysis_path=BASE/'string-duplicate-progress-investigation-v1.json';analysis=read(analysis_path);core.verify_files(BASE,analysis)
    assert analysis['captureReceiptSHA256']==sha(prior/'receipt.json') and analysis['findings']['all349PriorAPIRecordsCompared']
    inputs=dict(evidence=dict(recipeSHA256=sha(current/'receipt.json')),checksSHA256=sha(BASE/'string-duplicate-qualified-v1/receipt.json'))
    result=capture['result'];assert result['status']==6 and result['resumeAddress']=='0x1417f81e1' and result['stopTarget']=='0x1417f8300'
    final=result['sliceSamples'][-1];assert final['registers'][8]=='0xd' and final['registers'][9]=='0x140000000'
    assert final['registers'][0]=='0x1417f8300' and final['registers'][1]==final['registers'][10]==final['registers'][11]=='0x300000c040'
    ops=old['operations'];bound=ops[str(0x17f8116)];branch=ops[str(0x17f811a)]
    assert bound['bytes']=='4983f810' and bound['rm']==8 and bound['immediate']==16
    assert branch['bytes']=='0f86a9000000' and branch['opcode']==0x186 and 0x17f81c9 in branch['successors']
    assert ops[str(0x17f81d6)]['bytes']=='438b8481e3817f01' and ops[str(0x17f81d6)]['index']==8 and ops[str(0x17f81d6)]['scale']==2
    assert ops[str(0x17f81de)]['bytes']=='4903c1' and ops[str(0x17f81e1)]['bytes']=='ffe0'
    views=result['terminalImageObservation']['windows'];w=views[0]['window']
    assert views[0]['requestAdmitted'] and w['readable'] and w['address']=='0x1417f81e1' and w['bytes']==4096 and w['hex'].startswith('ffe0')
    import struct
    table=bytes.fromhex(w['hex'])[2:70];targets=list(struct.unpack('<17I',table))
    assert len(set(targets))==17 and targets[13]==0x17f8300 and min(targets)==0x17f8227 and max(targets)==0x17f8359
    original=Path(capture['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==old['inputSHA256']
    windows=read(current/'execution-windows.json');spans=[(x['rva'],bytes.fromhex(x['hex']))for x in windows]
    assert core.span_bytes(spans,0x17f81e3,68)==table
    for target in targets:assert str(target)not in old['operations'];core.span_bytes(spans,target,15)
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(parents=True,exist_ok=False)
    ledger=dict(schema='jsnow.original-bounded-small-copy-table/1',priorPreparationSHA256=inputs['evidence']['recipeSHA256'],
        captureSHA256=sha(prior/'receipt.json'),originalInputSHA256=sha(original),
        boundInstructionRVA=0x17f8116,boundInstructionBytes=bound['bytes'],unsignedBranchRVA=0x17f811a,
        indexedLoadRVA=0x17f81d6,tableRVA=0x17f81e3,entryBytes=4,count=17,relativeBase=0x140000000,
        tableHex=table.hex(),targetRVAs=targets,actualIndex=13,actualTarget=0x1417f8300,newCodeBytesCaptured=False)
    (out/'code-provenance.json').write_text(json.dumps(ledger,indent=2)+'\n');ledger_sha=sha(out/'code-provenance.json')
    total=sum(len(bytes.fromhex(w['hex']))for w in windows)
    new_roots=[dict(rva=target,provenanceSHA256=ledger_sha)for target in targets]
    roots=read(current/'execution-entry-roots.json')+new_roots
    options=dict(backend_imports=True,partial=True,maximum_instructions=65536,large_image=True,entry_startup=True,
        constructor_intake_profile=True,execution_windows=windows,execution_entry_roots=roots,execution_window_byte_limit=total)
    for name,value in(('execution-windows.json',windows),('execution-entry-roots.json',roots),('options.json',options)):(out/name).write_text(json.dumps(value,indent=2)+'\n')
    r=dict(status='INCOMPLETE',previousPreparationReceiptSHA256=inputs['evidence']['recipeSHA256'],captureReceiptSHA256=sha(prior/'receipt.json'),
        codeProvenanceSHA256=ledger_sha,projectionFunctions=raw_recipe['projectionFunctions'],projectionQualification=raw_recipe['projectionQualification'],
        projectionParentPath=raw_recipe['projectionParentPath'],activeCompilerChanged=False,instructionEmittersChanged=False,runtimeChanged=False,
        isolatedCompilerLayoutChanged=True,executionBoundsChanged=False,originalGamePatched=False,liveByteGuardsRequired=True,
        sourceSHA256={n:sha(ROOT/n)for n in('Scripts/prepare_jsnow_small_copy_cases.py','Scripts/prepare_jsnow_stable_indexed_layout.py',
            'Scripts/prepare_jsnow_dispatch_lookup_fast.py','Scripts/compare_jsnow_stable_indexed_progress.py',
            'Scripts/compare_jsnow_allocator_progress.py','Scripts/compare_jsnow_string_duplicate_progress.py')},
        fastLookupQualificationSHA256=sha(BASE/'dispatch-lookup-fast-qualified-v1/receipt.json'),
        onlyNewEntryRootsAdded=new_roots,actualNewContinuationExecuted=False,phoneUsed=False,gameFrameProduced=False,
        parentQualificationSHA256=inputs['checksSHA256'])
    try:
        candidate=BASE/'constructor-static-profile-design-v1/compiler-tree/jsnow/Compiler';sys.path.insert(0,str(candidate));import PreparePE
        fixed=read(BASE/'gta-constructor-lock-helper-code-v2/prepared/manifest.json');fixed_addresses=sorted(map(int,fixed['operations']))
        prior_groups=read(current/'layout.json')['groups'];state={}
        def partition(body,ops,base,chunk_size=512):
            extra=sorted(set(ops)-set(fixed_addresses));new_addresses=sorted(set(ops)-set(map(int,old['operations'])))
            assert new_addresses and all(0x17f8227<=at<0x17f8380 for at in new_addresses)
            groups=prior_groups+[new_addresses]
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
        assert all(new['operations'][at]==op for at,op in old['operations'].items())
        replaced=[]
        raw_parent=Path(raw_recipe['projectionParentPath']);raw_functions=core.functions((raw_parent/'prepared/PreparedProgram.c').read_text())
        old_functions=core.functions((current/'prepared/PreparedProgram.c').read_text());inherited={v['function']for v in raw_recipe['projectionFunctions']};seen=set();full=set()
        def inherit(m):
            if m[1]in inherited:assert m[0]==raw_functions[m[1]];seen.add(m[1]);return old_functions[m[1]]
            full.add(m[1]);return m[0]
        for path in[out/'prepared/PreparedProgram.c',*(out/'prepared').glob('PreparedGroup-*.c')]:path.write_text(BLOCK.sub(inherit,path.read_text()))
        assert seen==inherited
        functions=core.functions((out/'prepared/PreparedProgram.c').read_text());assert all(functions.get(k)==v for k,v in old_functions.items())
        unchanged_groups=[]
        for g in range(len(prior_groups)):
            assert sha(out/'prepared'/f'PreparedGroup-{g}.c')==sha(current/'prepared'/f'PreparedGroup-{g}.c')
            unchanged_groups.append(g)
        (out/'layout.json').write_text(json.dumps(dict(schema='jsnow.stable-prepared-layout/1',groups=state['groups']),indent=2)+'\n')
        new['nativeStateProjection']=dict(old['nativeStateProjection'],parentReceiptSHA256=r['previousPreparationReceiptSHA256'],
            inheritedByteIdenticalFunctions=True,newFunctionBodiesUseOriginalFullStateCopy=sorted(full))
        new['nativeDispatchLayout']=dict(schema='jsnow.appended-small-copy-layout/1',layoutSHA256=sha(out/'layout.json'),
            basePreparationReceiptSHA256=r['previousPreparationReceiptSHA256'],oldGroupsByteIdentical=True,
            unchangedPriorGroups=unchanged_groups,newGroup=len(prior_groups),
            outsideAppendedRangeFastPath={k:state[k]for k in('minimum','maximum','appendedCount')})
        new['generatedSourceSHA256']=sha(out/'prepared/PreparedProgram.c');new['translationUnits']={n:sha(out/'prepared'/n)for n in new['translationUnits']}
        (out/'prepared/manifest.json').write_text(json.dumps(new,indent=2)+'\n')
        for name,digest in new['binaryAssets'].items():
            dest=out/'prepared'/name;assert sha(dest)==digest;temp=dest.with_name(dest.name+'.clone');subprocess.run(['cp','-c',current/'prepared'/name,temp],check=True);temp.replace(dest)
        r.update(status='ACTUAL_BOUNDED_SMALL_COPY_CASES_PREPARED_NOT_EXECUTED',manifestSHA256=sha(out/'prepared/manifest.json'),
            preparedInstructions=new['reachableInstructions'],windows=len(windows),capturedBytes=total,
            replacedLiveCoverageStops=replaced,priorScalarBodiesPreserved=len(old_functions),unchangedPriorGroups=unchanged_groups,
            oldHotGroupsByteIdentical=[17,18,19],onlyNewOperationRVAs=sorted(set(map(int,new['operations']))-set(map(int,old['operations']))),
            explicitUnsupportedStops=new['unsupportedInstructions'])
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'preparer-source.py').write_bytes(Path(__file__).read_bytes())
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in('status','preparedInstructions','windows','capturedBytes','replacedLiveCoverageStops')}))


if __name__=='__main__':main()
