#!/usr/bin/env python3
"""Qualify the matched original object page and exact reached field routine."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
FOLDER=BASE/'gta-object-page-code-v2';PARENT=BASE/'gta-captured-root-repairs-code-v2'
RANGES=((0x333fd0,7),)
HANDOFFS=set()



def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    out=p.parse_args().output.resolve();out.relative_to(BASE)
    recipe=read(FOLDER/'receipt.json');core.verify_files(FOLDER,recipe)
    assert recipe['status']=='MATCHED_ORIGINAL_OBJECT_PAGE_PREPARED_NOT_EXECUTED'
    old,new=read(PARENT/'prepared/manifest.json'),read(FOLDER/'prepared/manifest.json')
    capture=read(BASE/'gta-root-repaired-startup-v1/reentry.stdout')
    assert recipe['captureReceiptSHA256']==sha(BASE/'gta-root-repaired-startup-v1/receipt.json')
    assert old['binaryAssets']==new['binaryAssets'] and old['sourceSHA256']==new['sourceSHA256']
    assert read(FOLDER/'execution-entry-roots.json')==read(PARENT/'execution-entry-roots.json')
    previous=read(BASE/'gta-byte-flags-startup-v1/reentry.stdout')
    page=next(x for x in capture['postStopCodeBand']['pages']if x['first']['address']=='0x140333000')
    earlier=next(x for x in previous['postStopCodeBand']['pages']if x['first']['address']=='0x140333000')
    assert page['requestAdmitted']and page['first']['readable']and page['first']==page['second']==earlier['first']==earlier['second']
    assert next(w['hex']for w in read(FOLDER/'execution-windows.json')if w['rva']==0x333000)==page['first']['hex']

    semantic=lambda op:{k:v for k,v in op.items()if k!='codeWindowSHA256'}
    changes=[at for at,op in old['operations'].items()if semantic(op)!=semantic(new['operations'][at])]
    assert str(0x333fd0)in changes and recipe['replacedLiveCoverageStops']==changes
    groups=read(FOLDER/'layout.json')['groups'];prior_groups=read(PARENT/'layout.json')['groups']
    assert groups[:len(prior_groups)]==prior_groups
    assert [at for members in groups[len(prior_groups):]for at in members]==recipe['onlyNewOperationRVAs']
    assert all(old['operations'][at].get('control')=='unsupported'and 0x333000<=int(at)<0x334000 for at in changes)
    assert len(groups)>len(prior_groups)
    assert all(0<len(members)<=512 for members in groups[len(prior_groups):])
    selected=sorted(at for at in map(int,new['operations'])if any(lo<=at<lo+n for lo,n in RANGES))
    assert len(selected)==3
    added=set(map(int,new['operations']))-set(map(int,old['operations']));outside=added-set(selected)
    assert all(0x333000<=at<0x334000 or new['operations'][str(at)].get('codeWindowRequired')for at in outside)
    changed_groups=[]
    for g in range(len(prior_groups)):
        left,right=PARENT/'prepared'/f'PreparedGroup-{g}.c',FOLDER/'prepared'/f'PreparedGroup-{g}.c'
        if sha(left)!=sha(right):
            a,b=sections(left.read_text()),sections(right.read_text())
            assert a.keys()==b.keys() and {at for at in a if a[at]!=b[at]}<=set(map(int,changes))
            changed_groups.append(g)
    owners={at:g for g,group in enumerate(groups)for at in group}
    source_texts=[(FOLDER/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in sorted({owners[at]for at in selected})]
    bodies={};functions={}
    for text in source_texts:bodies.update(sections(text));functions.update(core.functions(text))
    actual=[]
    for lo,n in RANGES:
        instructions=[at for at in selected if lo<=at<lo+n]
        window=next(w for w in read(FOLDER/'execution-windows.json')if w['rva']<=lo and lo+n<=w['rva']+len(bytes.fromhex(w['hex'])))
        raw=bytes.fromhex(window['hex'])[lo-window['rva']:lo-window['rva']+n]
        assert len(raw)==n
        if True:
            page=next(x for x in capture['postStopCodeBand']['pages']if int(x['first']['address'],16)<=0x140000000+lo and 0x140000000+lo+n<=int(x['first']['address'],16)+4096)
            assert page['first']==page['second'] and page['first']['readable'];w=page['first']
            offset=0x140000000+lo-int(w['address'],16)
            assert raw==bytes.fromhex(w['hex'])[offset:offset+n]
        else:
            prior=next(w for w in read(PARENT/'execution-windows.json')if w['rva']<=lo and lo+n<=w['rva']+len(bytes.fromhex(w['hex'])))
            assert raw==bytes.fromhex(prior['hex'])[lo-prior['rva']:lo-prior['rva']+n]
        actual.append(raw)
        for at in instructions:
            op=new['operations'][str(at)]
            assert op['guardExpectedBytes']==op['bytes'] and 'jn_prepared_instruction_guard_expected'in bodies[at]
            assert 'jn_prepared_budget'in bodies[at]
            assert {int(t,16)for t in re.findall(r'goto prepared_([0-9a-f]+);',bodies[at])}<=set(selected)|HANDOFFS
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir(exist_ok=False);lane=ROOT/'Reports/local/wine-pipeline.log'
    names=('Scripts/check_jsnow_object_page.py','Tests/PreparedCapturedObjectFieldChecks.c')
    r=dict(status='INCOMPLETE',preparationReceiptSHA256=sha(FOLDER/'receipt.json'),
        manifestSHA256=sha(FOLDER/'prepared/manifest.json'),actualInvestigationSHA256=sha(BASE/'object-page-investigation-v1.json'),
        sourceSHA256={n:sha(ROOT/n)for n in names},commands=[],checks=[],gameFrameProduced=False,phoneUsed=False,
        originalInstructions=3,admittedOriginalPageBytes=4096,undefinedAuxiliaryFlagNotAsserted=True,originalPageBytesPreserved=True,
        originalGamePatched=False,runtimeChanged=False,externalCalleeResultsNotInvented=True)
    def run(command,label):
        command=list(map(str,command));r['commands'].append(command)
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=180)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW OBJECT PAGE sole qualification lane '+out.name+'\n')
    try:
        header='#include <stdint.h>\n#define CODE_ADDRESS UINT64_C(0x140333fd0)\nstatic uint8_t code_data[]={'+','.join(map(str,actual[0]))+'};\n'
        (out/'CapturedObjectFieldInputs.h').write_text(header)
        wanted=set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(',bodies[at]))for at in selected))
        marker=BLOCK.search(source_texts[-1]) or re.search(r'^int prepared_group_\d+\(',source_texts[-1],re.M)
        assert marker is not None
        preamble=source_texts[-1][:marker.start()]
        program=preamble+'\n'.join(functions[n]for n in sorted(wanted))+'\n'
        def fixture(name,chosen,terminal):
            text='int '+name+'(JNPreparedCPU *cpu){\nprepared_dispatch:\nif(jn_prepared_has_exited(cpu))return 1;switch(cpu->ip){\n'
            text+=''.join(f'case UINT64_C({at+0x140000000}):goto prepared_{at:x};\n'for at in chosen)
            text+=''.join(f'case UINT64_C({at+0x140000000}):return 1;\n'for at in sorted(terminal))+'default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip); }\n'
            external=set().union(*({int(t,16)for t in re.findall(r'goto prepared_([0-9a-f]+);',bodies[at])}for at in chosen))-set(chosen)
            assert external<=terminal
            text+='\n'.join(f'prepared_{at:x}: {{\n'+bodies[at]for at in chosen)
            text+='\n'+''.join(f'prepared_{at:x}: return 1;\n'for at in sorted(external))+'}\n'
            if 'goto prepared_dispatch' not in text:text=text.replace('prepared_dispatch:\n','')
            return text
        program+=fixture('captured_object_field_execute',selected,HANDOFFS)
        source=out/'CapturedObjectFieldProgram.c';source.write_text(program)
        owners={at:g for g,group in enumerate(groups)for at in group};order=sorted(owners)
        routing=(BASE/'captured-root-repairs-qualified-v2/DispatchRouting.c').read_text()
        routing,n=re.subn(r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n','',routing);assert n==len(prior_groups)
        at=routing.index('static const uint64_t targets[]=')
        routing=routing[:at]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n'for g in range(len(groups)))+routing[at:]
        routing,n=re.subn(r'static const uint64_t targets\[\]=\{[^}]+\};','static const uint64_t targets[]={'+','.join(str(at+0x140000000)+'ULL'for at in order)+'};',routing);assert n==1
        routing,n=re.subn(r'static const unsigned expected\[\]=\{[^}]+\};','static const unsigned expected[]={'+','.join(str(owners[at])for at in order)+'};',routing);assert n==1
        routing,n=re.subn(r'groups\\":\d+',lambda m:'groups\\":'+str(len(groups)),routing);assert n==1
        route=out/'DispatchRouting.c';route.write_text(routing)
        for opt in ('O1','O3'):
            flags=['xcrun','clang','-std=c11','-'+opt,'-g','-mno-red-zone','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',ROOT/'jsnow/Windows','-I',out]
            binary=out/('functional-'+opt)
            run([*flags,source,ROOT/'Tests/PreparedCapturedObjectFieldChecks.c','-o',binary],opt+'-build')
            result=json.loads(run([binary],opt+'-run'));assert result==dict(completeOriginalIntelAndOwnedModelCases=4096,rejectedCases=13,originalInstructions=3,originalBytes=7,gameplay=False)
            binary=out/('routes-'+opt);run([*flags,FOLDER/'prepared/PreparedEntry.c',route,'-o',binary],opt+'-routes-build')
            routes=json.loads(run([binary],opt+'-routes-run'));assert routes==dict(routeCases=len(order)+15,groups=len(groups),ownedStubsOnly=True)
            r['checks'].append(dict(optimization=opt,functional=result,routing=routes))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        for group in changed_groups+list(range(len(prior_groups),len(groups))):
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,'-I',ROOT/'jsnow/Windows','-c',FOLDER/'prepared'/f'PreparedGroup-{group}.c','-o',out/f'object-page-{group}-arm64.o'],f'arm64-{group}')
        r.update(status='ORIGINAL_OBJECT_PAGE_GUARDS_ROUTES_AND_REACHED_FIELD_INTEL_MODEL_QUALIFIED_NOT_GAMEPLAY',arm64CompilationOnly=True)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW OBJECT PAGE DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=r['checks'])))


if __name__=='__main__':main()
