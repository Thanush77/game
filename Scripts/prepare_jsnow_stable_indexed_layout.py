#!/usr/bin/env python3
"""Isolated stable dispatch layout: retain every old group; append new code.

No instruction emitter, runtime, admission, guard or execution-bound change.
The existing generator is privately rebound only at its two layout functions.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import check_jsnow_constructor_batch_model as core
from prepare_jsnow_compact_state import BLOCK

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def layout_functions(groups):
    partition=(ROOT/'jsnow/Compiler/PartitionPrepared.py').read_text()
    units=(ROOT/'jsnow/Compiler/PreparedUnits.py').read_text()
    replacements=[('count=(len(addresses)+chunk_size-1)//chunk_size','count=len(layout)'),
        ('members=addresses[group*chunk_size:(group+1)*chunk_size]','members=layout[group]'),
        ('"int jn_prepared_execute(JNPreparedCPU *cpu) {","    for(;;) {",',
         '"int jn_prepared_execute(JNPreparedCPU *cpu) {",'+
         '"    static const uint16_t jn_prepared_target_groups[]={"+\',\'.join(str(owners[a])for a in addresses)+"};","    for(;;) {",'),
        ('f"        switch(low/{chunk_size}) {{"','"        switch(jn_prepared_target_groups[low]) {"')]
    for old,new in replacements:assert partition.count(old)==1;partition=partition.replace(old,new)
    old='members=addresses[group*chunk_size:(group+1)*chunk_size]';assert units.count(old)==1
    units=units.replace(old,'members=layout[group]')
    owners={a:g for g,members in enumerate(groups)for a in members}
    assert len(owners)==sum(map(len,groups))and all(0<len(g)<=512 for g in groups)
    ns=dict(layout=groups,owners=owners);exec(compile(partition,'<isolated-stable-partition>','exec'),ns)
    us=dict(layout=groups);exec(compile(units,'<isolated-stable-units>','exec'),us)
    return ns['partition_dispatch'],us['translation_units'],dict(partition=partition,units=units)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    parent=BASE/'gta-constructor-lock-helper-code-v2';indexed=BASE/'gta-indexed-vtable-code-v2'
    old_recipe=read(parent/'receipt.json');recipe=read(indexed/'receipt.json')
    core.verify_files(parent,old_recipe);core.verify_files(indexed,recipe)
    old=read(parent/'prepared/manifest.json');new=read(indexed/'prepared/manifest.json')
    assert all(new['operations'][k]==v for k,v in old['operations'].items())
    addresses=sorted(map(int,old['operations']));extra=sorted(set(map(int,new['operations']))-set(addresses))
    groups=[addresses[i:i+512]for i in range(0,len(addresses),512)]+[extra[i:i+512]for i in range(0,len(extra),512)]
    assert len(extra)==153 and len(groups)==21
    partition,units,transformed=layout_functions(groups)
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(parents=True,exist_ok=False)
    for name in('execution-windows.json','execution-entry-roots.json','options.json'):(out/name).write_bytes((indexed/name).read_bytes())
    (out/'layout.json').write_text(json.dumps(dict(schema='jsnow.stable-prepared-layout/1',groups=groups,
        previousPreparationReceiptSHA256=sha(parent/'receipt.json'),indexedPreparationReceiptSHA256=sha(indexed/'receipt.json')),indent=2)+'\n')
    for name,text in transformed.items():(out/(name+'-isolated.py')).write_text(text)
    names=('Scripts/prepare_jsnow_stable_indexed_layout.py','jsnow/Compiler/PartitionPrepared.py','jsnow/Compiler/PreparedUnits.py')
    r=dict(status='INCOMPLETE',parentPreparationReceiptSHA256=sha(indexed/'receipt.json'),
        frozenGroupsPreparationReceiptSHA256=sha(parent/'receipt.json'),layoutSHA256=sha(out/'layout.json'),
        layoutChanged=True,activeCompilerChanged=False,instructionEmittersChanged=False,runtimeChanged=False,
        guardsChanged=False,executionBoundsChanged=False,originalGamePatched=False,originalGameExecuted=False,phoneUsed=False,
        sourceSHA256={n:sha(ROOT/n)for n in names})
    try:
        candidate=BASE/'constructor-static-profile-design-v1/compiler-tree/jsnow/Compiler';sys.path.insert(0,str(candidate))
        import PreparePE
        PreparePE.partition_dispatch=partition;PreparePE.translation_units=units
        capture=read(BASE/'gta-critical-default-startup-v2/receipt.json')
        original=Path(capture['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==old['inputSHA256']
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        prepared=PreparePE.prepare(original,decoder,out/'prepared',**read(out/'options.json'))
        prepared['operations']={str(k):v for k,v in prepared['operations'].items()}
        assert prepared['operations']==new['operations']and prepared['binaryAssets']==new['binaryAssets']
        assert prepared['sourceSHA256']==new['sourceSHA256']
        raw_parent=Path(recipe['projectionParentPath']);raw=core.functions((raw_parent/'prepared/PreparedProgram.c').read_text())
        prior=core.functions((indexed/'prepared/PreparedProgram.c').read_text());inherited={v['function']for v in recipe['projectionFunctions']};seen=set()
        def inherit(m):
            if m[1]in inherited:assert m[0]==raw[m[1]];seen.add(m[1]);return prior[m[1]]
            return m[0]
        for path in[out/'prepared/PreparedProgram.c',*(out/'prepared').glob('PreparedGroup-*.c')]:path.write_text(BLOCK.sub(inherit,path.read_text()))
        assert seen==inherited and core.functions((out/'prepared/PreparedProgram.c').read_text())==prior
        preserved={}
        for index in range(old['nativeDispatchGroups']):
            name=f'PreparedGroup-{index}.c';assert sha(out/'prepared'/name)==sha(parent/'prepared'/name)
            preserved[name]=sha(parent/'prepared'/name)
        prepared['nativeStateProjection']=new['nativeStateProjection']
        prepared['nativeDispatchLayout']=dict(schema='jsnow.stable-prepared-layout/1',layoutSHA256=r['layoutSHA256'],
            basePreparationReceiptSHA256=r['frozenGroupsPreparationReceiptSHA256'],oldGroupsByteIdentical=True)
        prepared['generatedSourceSHA256']=sha(out/'prepared/PreparedProgram.c')
        prepared['translationUnits']={n:sha(out/'prepared'/n)for n in prepared['translationUnits']}
        (out/'prepared/manifest.json').write_text(json.dumps(prepared,indent=2)+'\n')
        for name,digest in prepared['binaryAssets'].items():
            assert sha(out/'prepared'/name)==digest
            dest=out/'prepared'/name;temp=dest.with_name(dest.name+'.clone');subprocess.run(['cp','-c',indexed/'prepared'/name,temp],check=True);temp.replace(dest)
        r.update(status='STABLE_OLD_GROUPS_AND_APPENDED_INDEXED_CODE_PREPARED_NOT_EXECUTED',
            frozenGroupSHA256=preserved,appendedGroups=len(groups)-old['nativeDispatchGroups'],
            manifestSHA256=sha(out/'prepared/manifest.json'),preparedInstructions=prepared['reachableInstructions'],
            scalarBodiesUnchanged=len(prior))
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in('status','preparedInstructions','scalarBodiesUnchanged','appendedGroups')}))


if __name__=='__main__':main()
