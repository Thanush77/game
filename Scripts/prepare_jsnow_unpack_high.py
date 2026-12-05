#!/usr/bin/env python3
"""Prepare the reached UNPCKHPS and its captured successors; retain old code."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import check_jsnow_constructor_batch_model as core
from prepare_jsnow_stable_indexed_layout import layout_functions
from prepare_jsnow_compact_state import BLOCK
from compare_jsnow_stable_indexed_progress import sections
from jsnow_unpack_high import emit,install
from jsnow_unpack_low import install as install_low

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
PARENT=BASE/'gta-indirect-helper-code-v1'
CAPTURE=BASE/'gta-critical-registry-startup-v2-separate-object'


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    oldr=read(PARENT/'receipt.json');core.verify_files(PARENT,oldr);old=read(PARENT/'prepared/manifest.json')
    raw=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,raw)
    assert raw['result']==read(CAPTURE/'reentry.stdout')
    assert raw['status']=='ORIGINAL_GTA_CRITICAL_REGISTRY_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert raw['comparison']['all26665SuccessfulPriorAPIRecordsCompared']
    assert raw['comparison']['former65thStopHandledWithRealObjectBytes']
    assert raw['result']['resumeAddress']=='0x141364ebb'and raw['result']['status']==9
    assert all(c['handled']for c in raw['result']['apiTrace'])
    qpath=BASE/'unpack-high-qualified-v1/receipt.json';q=read(qpath);core.verify_files(qpath.parent,q)
    assert q['status']=='REACHED_REGISTER_UNPCKHPS_MATCHES_INTEL_WITH_STATE_AND_PREFIX_REJECTIONS_NOT_GAMEPLAY'
    assert q['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')and len(q['checks'])==2
    original=Path(raw['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==old['inputSHA256']
    windows=read(PARENT/'execution-windows.json');roots=read(PARENT/'execution-entry-roots.json')
    options=read(PARENT/'options.json');assert options['execution_windows']==windows and options['execution_entry_roots']==roots
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    for name in('execution-windows.json','execution-entry-roots.json','options.json'):(out/name).write_bytes((PARENT/name).read_bytes())
    names=('Scripts/prepare_jsnow_unpack_high.py','Scripts/jsnow_unpack_high.py','Scripts/jsnow_unpack_low.py',
           'Scripts/prepare_jsnow_stable_indexed_layout.py','Scripts/prepare_jsnow_compact_state.py',
           'Scripts/compare_jsnow_stable_indexed_progress.py')
    r=dict(status='INCOMPLETE',previousPreparationReceiptSHA256=sha(PARENT/'receipt.json'),
           captureReceiptSHA256=sha(CAPTURE/'receipt.json'),reconciliationSHA256=sha(CAPTURE/'receipt.json'),
           instructionQualificationSHA256=sha(qpath),sourceSHA256={n:sha(ROOT/n)for n in names},
           activeCompilerChanged=False,compilerExtensionChanged=True,runtimeChanged=False,
           executionBoundsChanged=False,originalGamePatched=False,liveByteGuardsRequired=True,
           executionWindowsUnchanged=True,entryRootsUnchanged=True,originalGameExecuted=False,
           gameFrameProduced=False,phoneUsed=False)
    try:
        compiler=BASE/'constructor-static-profile-design-v1/compiler-tree/jsnow/Compiler'
        sys.path.insert(0,str(compiler));import PrepareInstructions;import PreparePE
        install_low(PrepareInstructions)
        install(PrepareInstructions)
        groups=read(PARENT/'layout.json')['groups'];state={}
        fixed=set(map(int,read(BASE/'gta-constructor-lock-helper-code-v2/prepared/manifest.json')['operations']))
        def partition(body,ops,base,chunk_size=512):
            extra=sorted(set(ops)-fixed);added=sorted(set(ops)-set(map(int,old['operations'])))
            assert added and len(added)<=512
            layout=groups+[added];fn,units,_=layout_functions(layout)
            newbody,count=fn(body,ops,base,chunk_size);lo,hi=min(extra)+base,max(extra)+base
            key='        switch(jn_prepared_target_groups[low]) {'
            value=(f'        size_t group;\n        if(cpu->ip>UINT64_C({hi}))group=(low-{len(extra)})/512;\n'
                   f'        else if(cpu->ip<UINT64_C({lo}))group=low/512;\n'
                   '        else group=jn_prepared_target_groups[low];\n        switch(group) {')
            assert newbody.count(key)==1;at=newbody.index(key);newbody[at:at+1]=value.splitlines()
            owners={at:g for g,items in enumerate(layout)for at in items}
            for index,at in enumerate(sorted(ops)):
                assert ((index-len(extra))//512 if at+base>hi else index//512 if at+base<lo else owners[at])==owners[at]
            state.update(groups=layout,units=units,minimum=lo,maximum=hi,appendedCount=len(extra));return newbody,count
        def units(*args,**kwargs):return state['units'](*args,**kwargs)
        PreparePE.partition_dispatch=partition;PreparePE.translation_units=units
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        new=PreparePE.prepare(original,decoder,out/'prepared',**options)
        new['operations']={str(k):v for k,v in new['operations'].items()}
        assert new['sourceSHA256']==old['sourceSHA256']and new['binaryAssets']==old['binaryAssets']
        assert new['executionCodeWindows']==old['executionCodeWindows']and new['executionEntryRoots']==old['executionEntryRoots']
        changed=[]
        for at,op in old['operations'].items():
            candidate=new['operations'][at]
            if candidate==op:continue
            assert op.get('control')=='unsupported'and emit(op,0x140000000+int(at))is not None
            assert candidate['special']==emit(op,0x140000000+int(at))and candidate.get('control')!='unsupported'
            assert candidate['bytes']==candidate['guardExpectedBytes']==op['bytes']==op['guardExpectedBytes']
            changed.append(at)
        assert changed==[str(0x1364ebb)]
        projection=read(BASE/'gta-indexed-vtable-code-v2/receipt.json')
        raw_functions=core.functions((Path(projection['projectionParentPath'])/'prepared/PreparedProgram.c').read_text())
        old_functions=core.functions((PARENT/'prepared/PreparedProgram.c').read_text())
        inherited={v['function']for v in projection['projectionFunctions']};seen=set();full=set()
        def inherit(match):
            if match[1]in inherited:
                assert match[0]==raw_functions[match[1]];seen.add(match[1]);return old_functions[match[1]]
            full.add(match[1]);return match[0]
        for path in[out/'prepared/PreparedProgram.c',*(out/'prepared').glob('PreparedGroup-*.c')]:path.write_text(BLOCK.sub(inherit,path.read_text()))
        assert seen==inherited
        functions=core.functions((out/'prepared/PreparedProgram.c').read_text())
        assert all(functions[k]==v for k,v in old_functions.items())
        unchanged,changed_groups=[],[]
        for g in range(len(groups)):
            left,right=PARENT/'prepared'/f'PreparedGroup-{g}.c',out/'prepared'/f'PreparedGroup-{g}.c'
            if sha(left)==sha(right):unchanged.append(g)
            else:
                x,y=sections(left.read_text()),sections(right.read_text())
                assert set(x)==set(y)and {at for at in x if x[at]!=y[at]}<=set(map(int,changed))
                changed_groups.append(g)
        (out/'layout.json').write_text(json.dumps(dict(schema='jsnow.stable-prepared-layout/1',groups=state['groups']),indent=2)+'\n')
        new['offlineCompilerExtension']=dict(source='Scripts/jsnow_unpack_high.py',sha256=sha(ROOT/'Scripts/jsnow_unpack_high.py'),
            scope='Legacy unprefixed low-bank register UNPCKHPS; only one previously discovered stop changes; original captured successors remain guarded',
            inheritedExtension=old['offlineCompilerExtension'])
        new['nativeStateProjection']=dict(old['nativeStateProjection'],parentReceiptSHA256=r['previousPreparationReceiptSHA256'],
            inheritedByteIdenticalFunctions=True,newFunctionBodiesUseOriginalFullStateCopy=sorted(full))
        new['nativeDispatchLayout']=dict(schema='jsnow.appended-unpack-high-layout/1',layoutSHA256=sha(out/'layout.json'),
            basePreparationReceiptSHA256=r['previousPreparationReceiptSHA256'],oldGroupsByteIdentical=False,
            unchangedPriorGroups=unchanged,changedPriorGroups=changed_groups,newGroup=len(groups),
            outsideAppendedRangeFastPath={k:state[k]for k in('minimum','maximum','appendedCount')})
        new['generatedSourceSHA256']=sha(out/'prepared/PreparedProgram.c')
        new['translationUnits']={n:sha(out/'prepared'/n)for n in new['translationUnits']}
        (out/'prepared/manifest.json').write_text(json.dumps(new,indent=2)+'\n')
        for name,digest in new['binaryAssets'].items():
            dest=out/'prepared'/name;assert sha(dest)==digest;tmp=dest.with_name(dest.name+'.clone')
            subprocess.run(['cp','-c',PARENT/'prepared'/name,tmp],check=True);tmp.replace(dest)
        r.update(status='ACTUAL_REACHED_REGISTER_UNPCKHPS_AND_CAPTURED_SUCCESSORS_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'),replacedUnsupportedInstructions=changed,
            onlyNewOperationRVAs=sorted(set(map(int,new['operations']))-set(map(int,old['operations']))),
            priorScalarBodiesPreserved=len(old_functions),unchangedPriorGroups=unchanged,changedPriorGroups=changed_groups,
            preparedInstructions=new['reachableInstructions'],groups=len(state['groups']),windows=len(windows),
            capturedBytes=sum(len(bytes.fromhex(w['hex']))for w in windows),
            explicitUnsupportedStops=new['unsupportedInstructions'])
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in('status','preparedInstructions','groups','replacedUnsupportedInstructions','onlyNewOperationRVAs')}))


if __name__=='__main__':main()
