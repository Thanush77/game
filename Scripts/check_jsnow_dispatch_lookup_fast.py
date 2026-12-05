#!/usr/bin/env python3
"""Independently check the lookup-only change and execute its actual C routes."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess
import check_jsnow_constructor_batch_model as core

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def model(m):
    old,new,r=m['old'],m['new'],m['recipe'];groups=m['groups']
    assert len(groups)==21 and len(groups[-1])==153
    owners={a:g for g,items in enumerate(groups)for a in items};targets=sorted(owners)
    extra=groups[-1];lo=min(extra)+0x140000000;hi=max(extra)+0x140000000
    original='        switch(jn_prepared_target_groups[low]) {'
    changed=(f'        size_t group;\n        if(cpu->ip>UINT64_C({hi}))group=(low-{len(extra)})/512;\n'
        f'        else if(cpu->ip<UINT64_C({lo}))group=low/512;\n'
        '        else group=jn_prepared_target_groups[low];\n        switch(group) {')
    assert r['exactDispatchChange']==dict(old=original,new=changed)
    assert m['entry']==m['oldEntry'].replace(original,changed)and m['oldEntry'].count(original)==1
    assert m['program']==m['oldProgram'].replace(original,changed)and m['oldProgram'].count(original)==1
    assert new['operations']==old['operations']and new['binaryAssets']==old['binaryAssets']
    mutable={'nativeDispatchLayout','generatedSourceSHA256','translationUnits'}
    assert set(new)==set(old)
    for k in set(old)-mutable:assert old[k]==new[k],k
    assert new['nativeDispatchLayout']==dict(old['nativeDispatchLayout'],outsideAppendedRangeFastPath=dict(minimum=lo,maximum=hi,appendedCount=len(extra)))
    assert {k:v for k,v in new['translationUnits'].items()if k!='PreparedEntry.c'}=={k:v for k,v in old['translationUnits'].items()if k!='PreparedEntry.c'}
    assert set(m['groupHashes'])==set(range(21))and m['groupHashes']==m['oldGroupHashes']
    for index,at in enumerate(targets):
        address=at+0x140000000
        if address>hi:
            # Count old targets independently; this must equal low - all new.
            prior=sum(1 for x in extra if x<at);assert prior==len(extra)
            assert (index-prior)//512==owners[at]
        elif address<lo:assert index//512==owners[at]
        else:assert owners[at]in range(21)
    return dict(targetRoutesProven=len(targets),allInstructionGroupsUnchanged=21,
        onlyGroupLookupChanged=True,nativeSpeedImprovementNotEstablished=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(parents=True,exist_ok=False)
    names=('Scripts/check_jsnow_dispatch_lookup_fast.py','Scripts/prepare_jsnow_dispatch_lookup_fast.py')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},checks=[],alteredEvidenceRejected=[],
        ownedStubsOnly=True,originalGameExecuted=False,phoneUsed=False,gameFrameProduced=False,nativePerformanceGainUnmeasured=True)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    try:
        parent=BASE/'gta-indexed-vtable-stable-code-v1';folder=BASE/'gta-dispatch-lookup-fast-code-v1'
        oldrecipe=read(parent/'receipt.json');recipe=read(folder/'receipt.json');core.verify_files(parent,oldrecipe);core.verify_files(folder,recipe)
        m=dict(old=read(parent/'prepared/manifest.json'),new=read(folder/'prepared/manifest.json'),recipe=recipe,groups=read(parent/'layout.json')['groups'],
            oldEntry=(parent/'prepared/PreparedEntry.c').read_text(),entry=(folder/'prepared/PreparedEntry.c').read_text(),
            oldProgram=(parent/'prepared/PreparedProgram.c').read_text(),program=(folder/'prepared/PreparedProgram.c').read_text(),
            groupHashes={g:sha(folder/'prepared'/f'PreparedGroup-{g}.c')for g in range(21)},oldGroupHashes={g:sha(parent/'prepared'/f'PreparedGroup-{g}.c')for g in range(21)})
        r.update(proof=model(m),preparationReceiptSHA256=sha(folder/'receipt.json'),manifestSHA256=sha(folder/'prepared/manifest.json'))
        for label,mutate in {
            'wrongBias':lambda x:x.update(entry=x['entry'].replace('(low-153)','(low-154)')),
            'upperEdgeWrong':lambda x:x.update(entry=x['entry'].replace('cpu->ip>UINT64_C','cpu->ip>=UINT64_C')),
            'lowerEdgeWrong':lambda x:x.update(entry=x['entry'].replace('cpu->ip<UINT64_C','cpu->ip<=UINT64_C')),
            'oldGroupChanged':lambda x:x['groupHashes'].__setitem__(17,'0'*64),
            'instructionChanged':lambda x:x['new']['operations'][str(0x130c)].update(length=1),
        }.items():
            bad=copy.deepcopy(m);mutate(bad)
            try:model(bad)
            except(AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Corrupt lookup accepted:'+label)
        fixture_source=BASE/'stable-indexed-layout-qualified-v2/DispatchRouting.c';fixture=out/'DispatchRouting.c';fixture.write_bytes(fixture_source.read_bytes())
        header=ROOT/'jsnow/Windows/PreparedPE.h';r['nativeInputSHA256']={str(p.relative_to(ROOT)):sha(p)for p in(folder/'prepared/PreparedEntry.c',fixture_source,header)}
        busy={'clang','clang++','ld','make','xcodebuild','owned-startup'}
        assert not any(Path(row.strip()).name in busy for row in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
        with lane.open('a')as f:f.write('\nJSNOW FAST DISPATCH LOOKUP sole routing qualification lane '+out.name+'\n')
        for opt in('O1','O3'):
            binary=out/('routing-'+opt);command=['xcrun','clang','-std=c11','-'+opt,'-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-Wall','-Wextra','-Werror',
                '-I',str(header.parent),str(folder/'prepared/PreparedEntry.c'),str(fixture),'-o',str(binary)]
            with(out/(opt+'-build.stdout')).open('w')as so,(out/(opt+'-build.stderr')).open('w')as se:subprocess.run(command,stdout=so,stderr=se,check=True,timeout=180)
            with(out/(opt+'.stdout')).open('w')as so,(out/(opt+'.stderr')).open('w')as se:subprocess.run([binary],stdout=so,stderr=se,check=True,timeout=30)
            result=read(out/(opt+'.stdout'));assert result==dict(routeCases=10264,groups=21,ownedStubsOnly=True)
            r['checks'].append(dict(optimization=opt,result=result,command=command))
        r['status']='OUTSIDE_COLD_RANGE_LOOKUP_AND_ACTUAL_C_ROUTING_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW FAST DISPATCH LOOKUP DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=r['checks'],rejections=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()
