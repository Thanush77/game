#!/usr/bin/env python3
"""Qualify the original inactive reset and tail, with bounded external handoffs."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
FOLDER=BASE/'gta-inactive-reset-code-v1';PARENT=BASE/'gta-scalar-setting-code-v1'
RANGES=((0x19f374,97),(0x19f6e0,60))
HANDOFFS={0x1e60c,0x2bf54c,0x1578dc,0x16dab0}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    out=p.parse_args().output.resolve();out.relative_to(BASE)
    recipe=read(FOLDER/'receipt.json');core.verify_files(FOLDER,recipe)
    assert recipe['status']=='ACTUAL_MATCHED_INACTIVE_RESET_PREPARED_NOT_EXECUTED'
    old,new=read(PARENT/'prepared/manifest.json'),read(FOLDER/'prepared/manifest.json')
    capture=read(BASE/'gta-scalar-setting-startup-v1/reentry.stdout')
    assert recipe['captureReceiptSHA256']==sha(BASE/'gta-scalar-setting-startup-v1/receipt.json')
    assert old['binaryAssets']==new['binaryAssets'] and old['sourceSHA256']==new['sourceSHA256']
    assert read(FOLDER/'execution-entry-roots.json')==read(PARENT/'execution-entry-roots.json')
    semantic=lambda op:{k:v for k,v in op.items()if k!='codeWindowSHA256'}
    changes=[at for at,op in old['operations'].items()if semantic(op)!=semantic(new['operations'][at])]
    assert changes==[str(0x19f374)] and recipe['replacedLiveCoverageStops']==changes
    groups=read(FOLDER/'layout.json')['groups'];prior_groups=read(PARENT/'layout.json')['groups']
    assert groups[:-1]==prior_groups and groups[-1]==recipe['onlyNewOperationRVAs']
    assert len(groups)==138 and len(groups[-1])==45
    selected=sorted(at for at in map(int,new['operations'])if any(lo<=at<lo+n for lo,n in RANGES))
    assert len(selected)==43
    added=set(map(int,new['operations']))-set(map(int,old['operations']));outside=added-set(selected)
    assert outside=={0x1578dc,0x16dab0,0x2bf54c} and all(new['operations'][str(at)].get('codeWindowRequired')for at in outside)
    for g in range(len(prior_groups)):
        left,right=PARENT/'prepared'/f'PreparedGroup-{g}.c',FOLDER/'prepared'/f'PreparedGroup-{g}.c'
        if g!=29:assert sha(left)==sha(right),g
        else:
            a,b=sections(left.read_text()),sections(right.read_text())
            assert a.keys()==b.keys() and {at for at in a if a[at]!=b[at]}=={0x19f374}
    source_texts=[(FOLDER/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in (29,137)]
    bodies={};functions={}
    for text in source_texts:bodies.update(sections(text));functions.update(core.functions(text))
    actual=[]
    for lo,n in RANGES:
        instructions=[at for at in selected if lo<=at<lo+n]
        raw=b''.join(bytes.fromhex(new['operations'][str(at)]['bytes'])for at in instructions)
        assert len(raw)==n
        page=next(x for x in capture['postStopCodeBand']['pages']if int(x['first']['address'],16)<=0x140000000+lo and 0x140000000+lo+n<=int(x['first']['address'],16)+4096)
        assert page['first']==page['second'] and page['first']['readable'];w=page['first']
        offset=0x140000000+lo-int(w['address'],16)
        assert raw==bytes.fromhex(w['hex'])[offset:offset+n]
        actual.append(raw)
        for at in instructions:
            op=new['operations'][str(at)]
            assert op['guardExpectedBytes']==op['bytes'] and 'jn_prepared_instruction_guard_expected'in bodies[at]
            assert 'jn_prepared_budget'in bodies[at]
            assert {int(t,16)for t in re.findall(r'goto prepared_([0-9a-f]+);',bodies[at])}<=set(selected)|HANDOFFS
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir(exist_ok=False);lane=ROOT/'Reports/local/wine-pipeline.log'
    names=('Scripts/check_jsnow_inactive_reset.py','Tests/PreparedCapturedInactiveResetChecks.c')
    r=dict(status='INCOMPLETE',preparationReceiptSHA256=sha(FOLDER/'receipt.json'),
        manifestSHA256=sha(FOLDER/'prepared/manifest.json'),actualInvestigationSHA256=sha(BASE/'scalar-setting-next-reset-investigation-v1.json'),
        sourceSHA256={n:sha(ROOT/n)for n in names},commands=[],checks=[],gameFrameProduced=False,phoneUsed=False,
        originalInstructions=43,onlyNewCaptureBytes=157,
        originalGamePatched=False,runtimeChanged=False,externalCalleeResultsNotInvented=True)
    def run(command,label):
        command=list(map(str,command));r['commands'].append(command)
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=180)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW INACTIVE RESET sole qualification lane '+out.name+'\n')
    try:
        header='#include <stdint.h>\n#define OBJECT_CODE_ADDRESS UINT64_C(0x14019f374)\n#define OBJECT_CODE_END UINT64_C(0x14019f3d5)\n#define OBJECT_TAIL_ADDRESS UINT64_C(0x14019f6e0)\n'
        header+='static uint8_t object_code[]={'+','.join(map(str,actual[0]))+'};\n'
        header+='static uint8_t object_tail[]={'+','.join(map(str,actual[1]))+'};\n'
        (out/'CapturedInactiveResetInputs.h').write_text(header)
        wanted=set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(',bodies[at]))for at in selected))
        preamble=source_texts[1][:BLOCK.search(source_texts[1]).start()]
        program=preamble+'\n'.join(functions[n]for n in sorted(wanted))+'\nint captured_inactive_reset_execute(JNPreparedCPU *cpu){\nprepared_dispatch:\nif(jn_prepared_has_exited(cpu))return 1;switch(cpu->ip){\n'
        program+=''.join(f'case UINT64_C({at+0x140000000}):goto prepared_{at:x};\n'for at in selected)
        program+=''.join(f'case UINT64_C({target+0x140000000}):return 1; /* bounded external handoff */\n'for target in sorted(HANDOFFS))+'default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip); }\n'
        external_labels=set().union(*({int(t,16)for t in re.findall(r'goto prepared_([0-9a-f]+);',bodies[at])}for at in selected))-set(selected)
        assert external_labels<=HANDOFFS
        program+='\n'.join(f'prepared_{at:x}: {{\n'+bodies[at]for at in selected)+'\n'+''.join(f'prepared_{target:x}: return 1; /* no callee executed or returned */\n'for target in sorted(external_labels))+'}\n'
        source=out/'CapturedInactiveResetProgram.c';source.write_text(program)
        owners={at:g for g,group in enumerate(groups)for at in group};order=sorted(owners)
        routing=(BASE/'scalar-setting-qualified-v3/DispatchRouting.c').read_text()
        routing,n=re.subn(r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n','',routing);assert n==137
        at=routing.index('static const uint64_t targets[]=')
        routing=routing[:at]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n'for g in range(138))+routing[at:]
        routing,n=re.subn(r'static const uint64_t targets\[\]=\{[^}]+\};','static const uint64_t targets[]={'+','.join(str(at+0x140000000)+'ULL'for at in order)+'};',routing);assert n==1
        routing,n=re.subn(r'static const unsigned expected\[\]=\{[^}]+\};','static const unsigned expected[]={'+','.join(str(owners[at])for at in order)+'};',routing);assert n==1
        routing=routing.replace(r'\"groups\":137',r'\"groups\":138');route=out/'DispatchRouting.c';route.write_text(routing)
        for opt in ('O1','O3'):
            flags=['xcrun','clang','-std=c11','-'+opt,'-g','-mno-red-zone','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',ROOT/'jsnow/Windows','-I',out]
            binary=out/('functional-'+opt)
            run([*flags,source,ROOT/'Tests/PreparedCapturedInactiveResetChecks.c','-o',binary],opt+'-build')
            result=json.loads(run([binary],opt+'-run'));assert result==dict(positiveIntelClosedBranchCases=128,boundedExternalHandoffCases=48,rejectedCases=12,matchedResetAndTailInstructions=43,unknownCalleeExecuted=False,gameplay=False)
            binary=out/('routes-'+opt);run([*flags,FOLDER/'prepared/PreparedEntry.c',route,'-o',binary],opt+'-routes-build')
            routes=json.loads(run([binary],opt+'-routes-run'));assert routes==dict(routeCases=len(order)+15,groups=138,ownedStubsOnly=True)
            r['checks'].append(dict(optimization=opt,functional=result,routing=routes))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,'-I',ROOT/'jsnow/Windows','-c',FOLDER/'prepared/PreparedGroup-137.c','-o',out/'inactive-reset-arm64.o'],'arm64')
        r.update(status='ORIGINAL_INACTIVE_RESET_AND_TAIL_INTEL_AND_BOUNDED_HANDOFFS_QUALIFIED_NOT_GAMEPLAY',arm64CompilationOnly=True)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW INACTIVE RESET DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=r['checks'])))


if __name__=='__main__':main()
