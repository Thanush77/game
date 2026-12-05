#!/usr/bin/env python3
"""Prepare a checked fast route for addresses outside the new cold-code range.

Only global group selection changes. Existing target admission/search, groups,
instruction bodies, memory permissions and byte guards stay byte-identical.
"""
import argparse
import json
from pathlib import Path
import subprocess
import check_jsnow_constructor_batch_model as core

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    parent=BASE/'gta-indexed-vtable-stable-code-v1';recipe=read(parent/'receipt.json');core.verify_files(parent,recipe)
    manifest=read(parent/'prepared/manifest.json');layout=read(parent/'layout.json');groups=layout['groups']
    assert len(groups)==21 and len(groups[-1])==153 and max(groups[-1])==0x12e0dc0
    added=groups[-1];lo=min(added)+0x140000000;hi=max(added)+0x140000000
    owners={at:g for g,items in enumerate(groups)for at in items};targets=sorted(owners)
    rows=[]
    for index,at in enumerate(targets):
        ip=at+0x140000000
        group=(index-len(added))//512 if ip>hi else index//512 if ip<lo else owners[at]
        assert group==owners[at]
        rows.append(dict(target=hex(ip),sortedIndex=index,expectedGroup=owners[at],fastGroup=group))
    old='        switch(jn_prepared_target_groups[low]) {'
    new=(f'        size_t group;\n        if(cpu->ip>UINT64_C({hi}))group=(low-{len(added)})/512;\n'
         f'        else if(cpu->ip<UINT64_C({lo}))group=low/512;\n'
         '        else group=jn_prepared_target_groups[low];\n        switch(group) {')
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(parents=True,exist_ok=False)
    r=dict(status='INCOMPLETE',parentPreparationReceiptSHA256=sha(parent/'receipt.json'),
        sourceSHA256={'Scripts/prepare_jsnow_dispatch_lookup_fast.py':sha(__file__)},
        exactDispatchChange=dict(old=old,new=new),newCodeRange=[hex(lo),hex(hi)],newCodeCount=len(added),
        nativeExecutionPerformed=False,originalGamePatched=False,guardsChanged=False,phoneUsed=False,gameFrameProduced=False)
    try:
        for source in parent.rglob('*'):
            if not source.is_file()or source.name=='receipt.json':continue
            dest=out/source.relative_to(parent);dest.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run(['cp','-c',source,dest],check=True)
        for name in('PreparedProgram.c','PreparedEntry.c'):
            path=out/'prepared'/name;text=path.read_text();assert text.count(old)==1
            path.write_text(text.replace(old,new))
        for name,digest in manifest['translationUnits'].items():
            if name!='PreparedEntry.c':assert sha(out/'prepared'/name)==digest
        manifest['generatedSourceSHA256']=sha(out/'prepared/PreparedProgram.c')
        manifest['translationUnits']['PreparedEntry.c']=sha(out/'prepared/PreparedEntry.c')
        manifest['nativeDispatchLayout']['outsideAppendedRangeFastPath']=dict(minimum=lo,maximum=hi,appendedCount=len(added))
        (out/'prepared/manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
        (out/'route-proof.json').write_text(json.dumps(rows,indent=2)+'\n')
        r.update(status='OUTSIDE_COLD_RANGE_GROUP_LOOKUP_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'),allTargetRoutesCompared=len(rows),
            instructionGroupSourcesUnchanged=21,nativePerformanceGainUnmeasured=True)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in('status','allTargetRoutesCompared','instructionGroupSourcesUnchanged','nativePerformanceGainUnmeasured')}))


if __name__=='__main__':main()
