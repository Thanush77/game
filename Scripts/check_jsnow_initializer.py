#!/usr/bin/env python3
"""Qualify four original initializer bodies with bounded unknown-call handoffs."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
FOLDER=BASE/'gta-initializer-code-v1'
PARENT=BASE/'gta-virtual-range-code-v1'
UNKNOWN=0x13772a8


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    out=p.parse_args().output.resolve();out.relative_to(BASE)
    recipe=read(FOLDER/'receipt.json');core.verify_files(FOLDER,recipe)
    assert recipe['status']=='MATCHED_ORIGINAL_INITIALIZER_AND_EXACT_CONVERSION_PREPARED_NOT_EXECUTED'
    manifest=read(FOLDER/'prepared/manifest.json');old=read(PARENT/'prepared/manifest.json')
    assert sha(FOLDER/'prepared/manifest.json')==recipe['manifestSHA256']
    ledger=read(FOLDER/'code-provenance.json');assert len(ledger['addedCheckedCaptures'])==4
    records=ledger['addedCheckedCaptures'];assert sum(len(bytes.fromhex(v['hex']))for v in records)==330
    instructions={}
    first=read(BASE/'range-next-initializer-investigation-v1.json')
    second=read(BASE/'initializer-dependency-investigation-v1.json')
    for fn in first['functions']:
        for op in fn['instructions']:instructions[op['rva']]=op['hex']
    for op in second['sharedHelperInstructions']:instructions[op['rva']]=op['hex']
    assert len(instructions)==85
    semantic=lambda op:{k:v for k,v in op.items()if k!='codeWindowSHA256'}
    assert [at for at,op in old['operations'].items()if semantic(op)!=semantic(manifest['operations'][at])]==[str(0xd9f92c)]
    assert recipe['replacedLiveCoverageStops']==[str(0xd9f92c)]
    assert manifest['operations'][str(UNKNOWN)].get('codeWindowRequired')
    assert manifest['operations'][str(UNKNOWN)]['control']=='unsupported'
    groups=read(FOLDER/'layout.json')['groups'];previous=read(PARENT/'layout.json')['groups']
    assert groups[:len(previous)]==previous
    for group in recipe['unchangedPriorGroups']:
        assert sha(FOLDER/'prepared'/f'PreparedGroup-{group}.c')==sha(PARENT/'prepared'/f'PreparedGroup-{group}.c')
    owners={at:g for g,members in enumerate(groups)for at in members}
    chosen=sorted({owners[at]for at in instructions});texts=[(FOLDER/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in chosen]
    bodies,functions={},{}
    for text in texts:bodies.update(sections(text));functions.update(core.functions(text))
    for at,data in instructions.items():
        op=manifest['operations'][str(at)]
        assert op['bytes']==op['guardExpectedBytes']==data and op.get('control')!='unsupported'
        assert 'jn_prepared_budget(cpu,1)'in bodies[at] and 'jn_prepared_instruction_guard_expected'in bodies[at]
        targets={int(t,16)for t in re.findall(r'goto prepared_([0-9a-f]+);',bodies[at])}
        assert targets<=set(instructions)|{UNKNOWN}
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir(exist_ok=False)
    names=('Scripts/check_jsnow_initializer.py','Tests/PreparedCapturedInitializerChecks.c',
           'Tests/PreparedInitializerNative.S','Tests/PreparedVirtualMethodNative.S')
    r=dict(status='INCOMPLETE',preparationReceiptSHA256=sha(FOLDER/'receipt.json'),manifestSHA256=sha(FOLDER/'prepared/manifest.json'),
           sourceSHA256={n:sha(ROOT/n)for n in names},checks=[],commands=[],originalInstructions=85,originalBytes=330,
           unknownNestedCalleeImplemented=False,unknownResultsInvented=False,ownedContinuationInputsNotActualReturns=True,
           originalGamePatched=False,runtimeChanged=False,gameFrameProduced=False,phoneUsed=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(command,label):
        command=list(map(str,command));r['commands'].append(command)
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=180)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as log:log.write('\nJSNOW INITIALIZER sole qualification lane '+out.name+'\n')
    try:
        header=['#include <stdint.h>','#include <stddef.h>',
                'typedef struct {uint64_t address;size_t bytes;const uint8_t *data;} JNCapturedInitializerSegment;']
        for i,item in enumerate(records):
            header.append('static const uint8_t original_'+str(i)+'[]={'+','.join(map(str,bytes.fromhex(item['hex'])))+'};')
        header.append('static const JNCapturedInitializerSegment segments[]={'+','.join(
            '{UINT64_C('+str(0x140000000+item['rva'])+'),'+str(len(bytes.fromhex(item['hex'])))+',original_'+str(i)+'}'for i,item in enumerate(records))+'};')
        header.append('static const unsigned segment_count=4;')
        (out/'CapturedInitializerInputs.h').write_text('\n'.join(header)+'\n')
        marker=next((BLOCK.search(text)for text in texts if BLOCK.search(text)),None);assert marker
        prefix=next(text[:BLOCK.search(text).start()]for text in texts if BLOCK.search(text))
        wanted=set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(',bodies[at]))for at in instructions))
        program=prefix+'\n'.join(functions[n]for n in sorted(wanted))+'\n'
        program+='int captured_initializer_execute(JNPreparedCPU *cpu){\nprepared_dispatch:\nif(jn_prepared_has_exited(cpu))return 1;switch(cpu->ip){\n'
        program+=''.join(f'case UINT64_C({0x140000000+at}):goto prepared_{at:x};\n'for at in sorted(instructions))
        program+='default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);}\n'
        for at in sorted(instructions):
            body=bodies[at]
            if f'goto prepared_{UNKNOWN:x};'in body:body=body.replace(f'goto prepared_{UNKNOWN:x};','return 1; /* Bounded nonreturning observation at unknown callee entry. */')
            program+=f'prepared_{at:x}: {{\n'+body+'\n'
        program+='}\n';source=out/'CapturedInitializerProgram.c';source.write_text(program)
        routing=(BASE/'virtual-range-qualified-v1/DispatchRouting.c').read_text()
        routing,count=re.subn(r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n','',routing)
        assert count==len(previous)
        at=routing.index('static const uint64_t targets[]=')
        routing=routing[:at]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n'for g in range(len(groups)))+routing[at:]
        order=sorted(owners)
        routing,count=re.subn(r'static const uint64_t targets\[\]=\{[^}]+\};','static const uint64_t targets[]={'+','.join(str(at+0x140000000)+'ULL'for at in order)+'};',routing);assert count==1
        routing,count=re.subn(r'static const unsigned expected\[\]=\{[^}]+\};','static const unsigned expected[]={'+','.join(str(owners[at])for at in order)+'};',routing);assert count==1
        routing,count=re.subn(r'groups\\":\d+',lambda m:'groups\\":'+str(len(groups)),routing);assert count==1
        route=out/'DispatchRouting.c';route.write_text(routing)
        for level in ('O1','O3'):
            flags=['xcrun','clang','-std=c11','-'+level,'-g','-mno-red-zone','-Wall','-Wextra','-Werror',
                   '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',ROOT/'jsnow/Windows','-I',out]
            binary=out/('functional-'+level)
            run([*flags,source,ROOT/'Tests/PreparedCapturedInitializerChecks.c',ROOT/'Tests/PreparedInitializerNative.S',ROOT/'Tests/PreparedVirtualMethodNative.S','-o',binary],level+'-build')
            functional=json.loads(run([binary],level+'-run'))
            assert functional==dict(originalIntelCompleteReturnCases=256,originalIntelUnknownHandoffCases=256,
                ownedSuppliedReturnContinuationCases=1536,rejectedCheckedCases=16,originalBodies=4,
                originalInstructions=85,originalBytes=330,allGeneralRegistersXMMFlagsMXCSRAndObjectStackCompared=True,
                actualUnknownCalleeExecuted=False,unknownGameReturnsInvented=False,gameplay=False)
            binary=out/('routes-'+level)
            run([*flags,FOLDER/'prepared/PreparedEntry.c',route,'-o',binary],level+'-routes-build')
            routes=json.loads(run([binary],level+'-routes-run'));assert routes==dict(routeCases=len(order)+15,groups=len(groups),ownedStubsOnly=True)
            r['checks'].append(dict(optimization=level,functional=functional,routing=routes))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        for g in sorted(set(recipe['changedPriorGroups'])|set(range(len(previous),len(groups)))):
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
                 '-I',ROOT/'jsnow/Windows','-c',FOLDER/'prepared'/f'PreparedGroup-{g}.c','-o',out/f'initializer-{g}-arm64.o'],f'arm64-{g}')
        r.update(status='ORIGINAL_INITIALIZER_AND_HELPERS_INTEL_RETURNS_BOUNDED_HANDOFFS_AND_GUARDS_QUALIFIED_NOT_GAMEPLAY',arm64CompilationOnly=True)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as log:log.write('JSNOW INITIALIZER DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=r['checks'])))


if __name__=='__main__':main()
