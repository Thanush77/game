#!/usr/bin/env python3
"""Prepare an ordered, captured initializer batch without changing the runtime."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import check_jsnow_constructor_batch_model as core
from prepare_jsnow_stable_indexed_layout import layout_functions
from prepare_jsnow_compact_state import BLOCK

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
PARENT=BASE/'gta-pool-accessor-code-v1'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    plan_folder=a.plan.resolve();plan=read(plan_folder/'receipt.json');core.verify_files(plan_folder,plan)
    assert plan['status']=='BOUNDED_REMAINING_LIVE_INITIALIZER_ROOTS_GRAPH_PLANNED_NOT_EXECUTED' and not plan.get('failure')
    assert plan['priorPreparationReceiptSHA256']==sha(PARENT/'receipt.json')
    old=read(PARENT/'prepared/manifest.json');prior=read(PARENT/'receipt.json');core.verify_files(PARENT,prior)
    capture=BASE/'gta-pool-accessor-startup-v1';captured=read(capture/'receipt.json');core.verify_files(capture,captured)
    assert plan['captureReceiptSHA256']==sha(capture/'receipt.json') and captured['preparedReceiptSHA256']==sha(PARENT/'receipt.json')
    roots=read(plan_folder/'execution-entry-roots.json');windows=read(plan_folder/'execution-windows.json')
    assert roots[:138]==old['executionEntryRoots'] and len(roots)==plan['rootCount']<=8192
    assert [r['rva']for r in roots[138:]]==[int(r['target'],16)-0x140000000 for r in plan['table'][:plan['selectedRemainingEntries']]]
    assert all(r['provenanceSHA256']==plan['captureReceiptSHA256']for r in roots[138:])
    old_windows=read(PARENT/'execution-windows.json')
    sources=[(w['rva'],bytes.fromhex(w['hex']))for w in old_windows]
    merge=core.validate_merge(sources,old['operations'],windows,plan['captureReceiptSHA256'])
    assert merge['capturedBytes']==plan['capturedBytes']
    original=Path(captured['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==old['inputSHA256']
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    r=dict(status='INCOMPLETE',previousPreparationReceiptSHA256=sha(PARENT/'receipt.json'),
        planReceiptSHA256=sha(plan_folder/'receipt.json'),planPath=str(plan_folder),captureReceiptSHA256=sha(capture/'receipt.json'),
        activeCompilerChanged=False,instructionEmittersChanged=False,runtimeChanged=False,executionBoundsChanged=False,
        isolatedCompilerLayoutChanged=True,originalGamePatched=False,liveByteGuardsRequired=True,
        onlyNewEntryRootsAdded=roots[138:],replacedLiveCoverageStops=[],priorSupportedOperationsIdentical=False,
        originalGameExecuted=False,actualNewContinuationExecuted=False,phoneUsed=False,gameFrameProduced=False,
        sourceSHA256={n:sha(ROOT/n)for n in('Scripts/prepare_jsnow_remaining_initializers.py',
            'Scripts/prepare_jsnow_stable_indexed_layout.py','Scripts/prepare_jsnow_dispatch_lookup_fast.py',
            'Scripts/compare_jsnow_stable_indexed_progress.py')})
    try:
        options=dict(backend_imports=True,partial=True,maximum_instructions=65536,large_image=True,entry_startup=True,
            constructor_intake_profile=True,execution_windows=windows,execution_entry_roots=roots,execution_window_byte_limit=merge['capturedBytes'])
        for name,obj in(('options.json',options),('execution-windows.json',windows),('execution-entry-roots.json',roots)):
            (out/name).write_text(json.dumps(obj,indent=2)+'\n')
        candidate=BASE/'constructor-static-profile-design-v1/compiler-tree/jsnow/Compiler';sys.path.insert(0,str(candidate));import PreparePE
        assert sha(candidate/'PreparePE.py')==plan['candidateSHA256']==old['sourceSHA256']['jsnow/Compiler/PreparePE.py']
        fixed=read(BASE/'gta-constructor-lock-helper-code-v2/prepared/manifest.json');fixed_addresses=set(map(int,fixed['operations']))
        prior_groups=read(PARENT/'layout.json')['groups'];state={}
        planned=read(plan_folder/'discovered-operations.json')
        def partition(body,ops,base,chunk_size=512):
            assert {str(k):v for k,v in ops.items()}==planned
            new_addresses=sorted(set(ops)-set(map(int,old['operations'])))
            groups=prior_groups+[new_addresses[i:i+512]for i in range(0,len(new_addresses),512)]
            fn,units,_=layout_functions(groups);newbody,count=fn(body,ops,base,chunk_size)
            extra=sorted(set(ops)-fixed_addresses);lo,hi=min(extra)+base,max(extra)+base
            key='        switch(jn_prepared_target_groups[low]) {'
            value=(f'        size_t group;\n        if(cpu->ip>UINT64_C({hi}))group=(low-{len(extra)})/512;\n'
                f'        else if(cpu->ip<UINT64_C({lo}))group=low/512;\n'
                '        else group=jn_prepared_target_groups[low];\n        switch(group) {')
            assert newbody.count(key)==1;at=newbody.index(key);newbody[at:at+1]=value.splitlines()
            owners={at:g for g,items in enumerate(groups)for at in items}
            for i,at in enumerate(sorted(ops)):
                expected=(i-len(extra))//512 if at+base>hi else i//512 if at+base<lo else owners[at]
                assert expected==owners[at]
            state.update(groups=groups,units=units,minimum=lo,maximum=hi,appendedCount=len(extra),newAddresses=new_addresses)
            return newbody,count
        def units(*args,**kwargs):return state['units'](*args,**kwargs)
        PreparePE.partition_dispatch=partition;PreparePE.translation_units=units
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe';assert sha(decoder)==plan['decoderSHA256']
        new=PreparePE.prepare(original,decoder,out/'prepared',**options);new['operations']={str(k):v for k,v in new['operations'].items()}
        assert new['binaryAssets']==old['binaryAssets'] and new['sourceSHA256']==old['sourceSHA256']
        hash_changes=[];upgrades=[]
        for at,op in old['operations'].items():
            current=new['operations'][at]
            if {k:v for k,v in op.items()if k!='codeWindowSHA256'}!={k:v for k,v in current.items()if k!='codeWindowSHA256'}:
                assert op.get('control')=='unsupported' and op.get('codeWindowBoundary'),at
                assert current.get('guardExpectedBytes','').startswith(op['guardExpectedBytes']) and current.get('codeWindowSHA256'),at
                upgrades.append(at)
            elif op!=current:hash_changes.append(at)
        raw_recipe=read(BASE/'gta-indexed-vtable-code-v2/receipt.json')
        raw_parent=Path(raw_recipe['projectionParentPath'])
        raw_functions=core.functions((raw_parent/'prepared/PreparedProgram.c').read_text())
        old_functions=core.functions((PARENT/'prepared/PreparedProgram.c').read_text())
        inherited={v['function']for v in raw_recipe['projectionFunctions']};seen=set();full=set()
        def inherit(m):
            if m[1]in inherited:
                assert m[0]==raw_functions[m[1]];seen.add(m[1]);return old_functions[m[1]]
            full.add(m[1]);return m[0]
        for path in[out/'prepared/PreparedProgram.c',*(out/'prepared').glob('PreparedGroup-*.c')]:path.write_text(BLOCK.sub(inherit,path.read_text()))
        assert seen==inherited
        functions=core.functions((out/'prepared/PreparedProgram.c').read_text())
        assert all(functions.get(k)==v for k,v in old_functions.items()),'Prior scalar body changed'
        unchanged=[];changed=[]
        for g in range(len(prior_groups)):
            if sha(out/'prepared'/f'PreparedGroup-{g}.c')==sha(PARENT/'prepared'/f'PreparedGroup-{g}.c'):unchanged.append(g)
            else:changed.append(g)
        assert not changed,'Prior generated group changed: '+str(changed)
        (out/'layout.json').write_text(json.dumps(dict(schema='jsnow.stable-prepared-layout/1',groups=state['groups']),indent=2)+'\n')
        new['nativeStateProjection']=dict(old['nativeStateProjection'],parentReceiptSHA256=r['previousPreparationReceiptSHA256'],
            inheritedByteIdenticalFunctions=True,newFunctionBodiesUseOriginalFullStateCopy=sorted(full))
        new['nativeDispatchLayout']=dict(schema='jsnow.appended-initializer-layout/1',layoutSHA256=sha(out/'layout.json'),
            basePreparationReceiptSHA256=r['previousPreparationReceiptSHA256'],oldGroupsByteIdentical=True,
            unchangedPriorGroups=unchanged,firstNewGroup=len(prior_groups),
            outsideAppendedRangeFastPath={k:state[k]for k in('minimum','maximum','appendedCount')})
        new['generatedSourceSHA256']=sha(out/'prepared/PreparedProgram.c');new['translationUnits']={n:sha(out/'prepared'/n)for n in new['translationUnits']}
        (out/'prepared/manifest.json').write_text(json.dumps(new,indent=2)+'\n')
        for name,digest in new['binaryAssets'].items():
            dest=out/'prepared'/name;assert sha(dest)==digest;temp=dest.with_name(dest.name+'.clone')
            subprocess.run(['cp','-c',PARENT/'prepared'/name,temp],check=True);temp.replace(dest)
        r.update(status='CAPTURED_ORDERED_INITIALIZER_BATCH_PREPARED_NOT_EXECUTED',manifestSHA256=sha(out/'prepared/manifest.json'),
            projectionFunctions=raw_recipe['projectionFunctions'],projectionQualification=raw_recipe['projectionQualification'],
            projectionParentPath=raw_recipe['projectionParentPath'],preparedInstructions=new['reachableInstructions'],
            windows=merge['windows'],capturedBytes=merge['capturedBytes'],selectedRemainingEntries=plan['selectedRemainingEntries'],
            rootCount=len(roots),priorScalarBodiesPreserved=len(old_functions),unchangedPriorGroups=unchanged,
            newOperationRVAs=state['newAddresses'],replacedLiveCoverageStops=upgrades,oldWindowHashOnlyChanges=hash_changes,
            explicitUnsupportedStops=new['unsupportedInstructions'],priorSupportedOperationsIdentical=not hash_changes and not upgrades)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in r['sourceSHA256']:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in('status','selectedRemainingEntries','preparedInstructions','windows','capturedBytes','rootCount','unchangedPriorGroups')}))


if __name__=='__main__':main()
