#!/usr/bin/env python3
"""Prepare the reached insertion routine and captured current helper bodies.

Uses retained emitters plus independently checked DIV ECX/EBP. Original image,
real callees, entry roots, byte/permission guards and run limits stay intact.
"""
import argparse,json,subprocess,sys
from pathlib import Path
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK
from prepare_jsnow_stable_indexed_layout import layout_functions

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    out=p.parse_args().output.resolve();out.relative_to(BASE)
    parent=BASE/'gta-conditional-lock-code-v1';capture=BASE/'gta-conditional-lock-startup-v2'
    old=read(parent/'prepared/manifest.json');recipe=read(parent/'receipt.json');prior=read(capture/'receipt.json')
    core.verify_files(parent,recipe);core.verify_files(capture,prior)
    assert prior['stage']=='complete' and prior['comparison']['all31864PriorAPIRecordsCompared']
    assert prior['result']['status']==10 and prior['result']['resumeAddress']=='0x1405e797c'
    analysis_path=BASE/'hash-insert-investigation-v1.json';analysis=read(analysis_path)
    assert analysis['captureReceiptSHA256']==sha(capture/'receipt.json')
    assert analysis['manifestSHA256']==sha(parent/'prepared/manifest.json')==recipe['manifestSHA256']
    qp=BASE/'unsigned-div32-qualified-v2/receipt.json';proof=read(qp);core.verify_files(qp.parent,proof)
    assert proof['status']=='DIV_ECX_EBP_INTEL_AND_REJECTED_FORMS_QUALIFIED_NOT_TITLE_INTEGRATION'
    original=Path(prior['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==old['inputSHA256']==analysis['originalSHA256']
    from jsnow_post_stop_requests import DECODER
    assert sha(DECODER)==old['decoderSHA256']==analysis['decoderSHA256']
    selected={i['rva']:i for f in analysis['functions'] for i in f['instructions']}
    assert len(selected)==200
    names=['Scripts/prepare_jsnow_hash_insert.py','Scripts/jsnow_unsigned_div32.py','Scripts/jsnow_packed_float_int.py',
           'Scripts/jsnow_packed_int_float.py','Scripts/jsnow_unpack_low.py','Scripts/jsnow_unpack_high.py',
           'Scripts/prepare_jsnow_stable_indexed_layout.py','Scripts/prepare_jsnow_compact_state.py',
           'Scripts/compare_jsnow_stable_indexed_progress.py','Scripts/check_jsnow_constructor_batch_model.py']
    report={'status':'INCOMPLETE','previousPreparationReceiptSHA256':sha(parent/'receipt.json'),
            'captureReceiptSHA256':sha(capture/'receipt.json'),'investigationSHA256':sha(analysis_path),
            'instructionQualificationSHA256':sha(qp),'sourceSHA256':{n:sha(ROOT/n) for n in names},
            'runtimeChanged':False,'originalGamePatched':False,'executionBoundsChanged':False,
            'entryRootsChanged':False,'liveByteGuardsRequired':True,'fullRoutineIndependentlyQualified':False,
            'gameFrameProduced':False,'phoneUsed':False,'calleeModelsLinkedIntoGame':False}
    out.mkdir(exist_ok=False)
    for n in names:
        target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/n).read_bytes())
    for n in ['execution-windows.json','execution-entry-roots.json','options.json']:
        subprocess.run(['cp','-pc',parent/n,out/n],check=True)
    windows=read(out/'execution-windows.json');reused_windows=[];new_window_bytes=0
    for f in analysis['functions']:
        start,size=f['rva'],f['bytes']
        overlaps=[w for w in windows if w['rva']<start+size and start<w['rva']+len(bytes.fromhex(w['hex']))]
        if overlaps:
            # The size selector is already inside a retained page. Reuse it
            # only when the entire newly captured body is byte-identical.
            assert len(overlaps)==1
            w=overlaps[0];raw=bytes.fromhex(w['hex']);delta=start-w['rva']
            assert 0<=delta<=len(raw)-size and raw[delta:delta+size]==bytes.fromhex(f['hex'])
            reused_windows.append(f['address']);continue
        windows.append({'rva':start,'hex':f['hex'],'provenanceSHA256':sha(analysis_path)})
        new_window_bytes+=size
    options=read(out/'options.json');options['execution_windows']=windows
    options['execution_window_byte_limit']=sum(len(bytes.fromhex(w['hex'])) for w in windows)
    assert options['execution_window_byte_limit']==old['executionWindowByteLimit']+new_window_bytes
    assert new_window_bytes==491 and reused_windows==['0x14130f844']
    (out/'options.json').write_text(json.dumps(options,indent=2)+'\n')
    (out/'execution-windows.json').write_text(json.dumps(windows,indent=2)+'\n')
    try:
        compiler=BASE/'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
        sys.path.insert(0,str(compiler));import PreparePE;import PrepareInstructions as pi
        from jsnow_unpack_low import install
        from jsnow_unpack_high import install as install_high
        from jsnow_packed_int_float import install as install_int_float
        from jsnow_packed_float_int import install as install_float_int
        from jsnow_unsigned_div32 import install as install_div32
        install(pi);install_high(pi);install_int_float(pi,frozenset({0x140da65bf}))
        install_float_int(pi,frozenset(old['offlineCompilerExtension']['admittedAddresses']))
        previous_special=install_div32(pi,{0x1405e79df,0x1407f69d0})
        # PreparePE imports this entry point by value. Its existing floating
        # extensions replace nested hooks; this new whole-instruction wrapper
        # must also update the already-bound compiler entry point explicitly.
        assert PreparePE.special_instruction is previous_special
        PreparePE.special_instruction=pi.special_instruction
        fixed=set(map(int,read(BASE/'gta-constructor-lock-helper-code-v2/prepared/manifest.json')['operations']))
        old_groups=read(parent/'layout.json')['groups'];state={}
        def partition(body,operations,base,chunk_size=512):
            extra=sorted(set(operations)-fixed);added=sorted(set(operations)-set(map(int,old['operations'])))
            assert added and set(added)<=set(selected)
            groups=old_groups+[added];p,units,_=layout_functions(groups);result,count=p(body,operations,base,chunk_size)
            lo,hi=min(extra)+base,max(extra)+base
            key='        switch(jn_prepared_target_groups[low]) {'
            replacement=(f'        size_t group;\n        if(cpu->ip>UINT64_C({hi}))group=(low-{len(extra)})/512;\n'
                         f'        else if(cpu->ip<UINT64_C({lo}))group=low/512;\n'
                         '        else group=jn_prepared_target_groups[low];\n        switch(group) {')
            assert result.count(key)==1;index=result.index(key);result[index:index+1]=replacement.splitlines()
            owners={a:g for g,values in enumerate(groups) for a in values}
            for index,address in enumerate(sorted(operations)):
                assert ((index-len(extra))//512 if address+base>hi else index//512 if address+base<lo else owners[address])==owners[address]
            state.update(groups=groups,units=units,minimum=lo,maximum=hi,appendedCount=len(extra),added=added)
            return result,count
        PreparePE.partition_dispatch=partition
        PreparePE.translation_units=lambda *a,**k:state['units'](*a,**k)
        new=PreparePE.prepare(original,DECODER,out/'prepared',**read(out/'options.json'))
        new['operations']={str(k):v for k,v in new['operations'].items()}
        assert new['sourceSHA256']==old['sourceSHA256'] and new['binaryAssets']==old['binaryAssets']
        assert new['executionEntryRoots']==old['executionEntryRoots']
        semantic=lambda op:{k:v for k,v in op.items() if k!='codeWindowSHA256'}
        changed=[int(a) for a,op in old['operations'].items() if semantic(new['operations'][a])!=semantic(op)]
        assert changed and set(changed)<=set(selected)
        assert all(old['operations'][str(a)].get('control')=='unsupported' for a in changed)
        for address,item in selected.items():
            op=new['operations'][str(address)]
            assert op['bytes']==op['guardExpectedBytes']==item['hex'] and op.get('control')!='unsupported',hex(address)
        projection=read(BASE/'gta-indexed-vtable-code-v2/receipt.json')
        baseline=core.functions((Path(projection['projectionParentPath'])/'prepared/PreparedProgram.c').read_text())
        previous=core.functions((parent/'prepared/PreparedProgram.c').read_text())
        inherited={v['function'] for v in projection['projectionFunctions']};seen=set()
        def preserve(match):
            name=match[1]
            if name in previous:
                if match[0]!=previous[name]:assert name in inherited and match[0]==baseline[name]
                seen.add(name);return previous[name]
            return match[0]
        for path in [out/'prepared/PreparedProgram.c',*(out/'prepared').glob('PreparedGroup-*.c')]:
            path.write_text(BLOCK.sub(preserve,path.read_text()))
        assert seen==set(previous)
        unchanged,changed_groups=[],[]
        for group in range(len(old_groups)):
            a,b=parent/'prepared'/f'PreparedGroup-{group}.c',out/'prepared'/f'PreparedGroup-{group}.c'
            if sha(a)==sha(b):unchanged.append(group)
            else:
                left,right=sections(a.read_text()),sections(b.read_text())
                assert set(left)==set(right)==set(old_groups[group])
                assert {a for a in left if left[a]!=right[a]}<=set(selected)
                changed_groups.append(group)
        (out/'layout.json').write_text(json.dumps({'schema':'jsnow.stable-prepared-layout/1','groups':state['groups']},indent=2)+'\n')
        new['offlineCompilerExtension']=old['offlineCompilerExtension']
        new['unsignedDiv32Extension']={'sourceSHA256':sha(ROOT/'Scripts/jsnow_unsigned_div32.py'),'admittedAddresses':[0x1405e79df,0x1407f69d0],'qualificationSHA256':sha(qp)}
        new['nativeStateProjection']=dict(old['nativeStateProjection'],parentReceiptSHA256=report['previousPreparationReceiptSHA256'],inheritedByteIdenticalFunctions=True)
        new['nativeDispatchLayout']={'schema':'jsnow.appended-current-insertion-layout/1','layoutSHA256':sha(out/'layout.json'),
            'oldGroupMembershipUnchanged':True,'changedPriorGroups':changed_groups,'newGroups':[len(old_groups)],
            'outsideAppendedRangeFastPath':{k:state[k] for k in ['minimum','maximum','appendedCount']}}
        new['generatedSourceSHA256']=sha(out/'prepared/PreparedProgram.c')
        new['translationUnits']={n:sha(out/'prepared'/n) for n in new['translationUnits']}
        (out/'prepared/manifest.json').write_text(json.dumps(new,indent=2)+'\n')
        for name,digest in {**new['binaryAssets'],**{n:d for n,d in new['translationUnits'].items() if old['translationUnits'].get(n)==d}}.items():
            destination=out/'prepared'/name;assert sha(destination)==digest
            temp=destination.with_name(destination.name+'.clone');subprocess.run(['cp','-pc',parent/'prepared'/name,temp],check=True);temp.replace(destination)
        assert all(sha(ROOT/n)==v for n,v in report['sourceSHA256'].items())
        report.update(status='REACHED_CURRENT_INSERTION_HELPERS_WITH_CHECKED_DIV32_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'),preparedInstructions=new['reachableInstructions'],
            windows=len(new['executionCodeWindows']),capturedBytes=new['executionWindowByteLimit'],
            replacedUnsupportedStops=changed,selectedInstructions=200,selectedCurrentBytes=680,
            newWindowBytes=new_window_bytes,reusedByteIdenticalWindows=reused_windows,
            changedPriorGroups=changed_groups,unchangedPriorGroups=unchanged,newGroups=[len(old_groups)],
            newOperationRVAs=state['added'],actualExistingCalleesUnchanged=True)
    except BaseException as e:report['failure']=type(e).__name__+': '+str(e);raise
    finally:
        report['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report.get(k) for k in ['status','preparedInstructions','changedPriorGroups','newGroups']}))


if __name__=='__main__':main()
