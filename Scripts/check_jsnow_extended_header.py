#!/usr/bin/env python3
"""Compare the original extended constructor, vector eraser and exact zero paths with Intel."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
FOLDER=BASE/'gta-extended-header-code-v1'
PARENT=BASE/'gta-header-initializer-code-v1'
CAPTURE=BASE/'gta-header-initializer-startup-v1'
ANALYSIS=BASE/'extended-header-investigation-v1.json'
STARTS=frozenset({0x4f27d8,0x3f6f94})
UNKNOWN=frozenset({0x17fa467,0x1804c48,0x180a190,0x130f5b5,0x12f43b4})

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    out=parser.parse_args().output.resolve();out.relative_to(BASE)
    recipe=read(FOLDER/'receipt.json');core.verify_files(FOLDER,recipe)
    assert recipe['status']=='MATCHED_ORIGINAL_EXTENDED_HEADER_VECTOR_AND_ZERO_BRANCH_PREPARED_NOT_EXECUTED'
    assert recipe['previousPreparationReceiptSHA256']==sha(PARENT/'receipt.json')
    assert recipe['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')
    assert recipe['actualParentInvestigationSHA256']==sha(ANALYSIS)
    manifest=read(FOLDER/'prepared/manifest.json');old=read(PARENT/'prepared/manifest.json')
    assert sha(FOLDER/'prepared/manifest.json')==recipe['manifestSHA256']
    analysis=read(ANALYSIS);core.verify_files(ANALYSIS.parent,analysis)
    assert analysis['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')
    assert analysis['captureStdoutSHA256']==sha(CAPTURE/'reentry.stdout')
    assert analysis['priorManifestSHA256']==sha(PARENT/'prepared/manifest.json')
    records=read(FOLDER/'code-provenance.json')['addedCheckedCaptures']
    assert [(v['rva'],len(bytes.fromhex(v['hex']))) for v in records]==[(0x4f27d8,211),(0x3f6f94,58),(0x12f43ac,8)]
    assert all(v['pairedCodeBand'] for v in records)
    instructions={op['rva']:op['hex']for f in analysis['functions']for op in f['instructions']}
    assert len(instructions)==228
    semantic=lambda op:{k:v for k,v in op.items()if k!='codeWindowSHA256'}
    assert {int(at) for at,op in old['operations'].items()if semantic(op)!=semantic(manifest['operations'][at])}==STARTS
    assert set(map(int,recipe['replacedLiveCoverageStops']))==STARTS
    assert recipe['onlyNewEntryRootsAdded']==[] and recipe['unknownDirectCalleesStillExplicitStops']==[0x12f43b4]
    groups=read(FOLDER/'layout.json')['groups'];previous=read(PARENT/'layout.json')['groups']
    assert groups[:len(previous)]==previous
    for group in recipe['unchangedPriorGroups']:
        assert sha(FOLDER/'prepared'/f'PreparedGroup-{group}.c')==sha(PARENT/'prepared'/f'PreparedGroup-{group}.c')
    owners={at:g for g,members in enumerate(groups)for at in members};chosen=sorted({owners[at]for at in instructions})
    texts=[(FOLDER/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in chosen]
    bodies,functions={},{}
    for text in texts:bodies.update(sections(text));functions.update(core.functions(text))
    for at,data in instructions.items():
        operation=manifest['operations'][str(at)]
        assert operation['bytes']==operation['guardExpectedBytes']==data and operation.get('control')!='unsupported'
        assert 'jn_prepared_budget(cpu,1)'in bodies[at]and 'jn_prepared_instruction_guard_expected'in bodies[at]
        targets={int(value,16)for value in re.findall(r'goto prepared_([0-9a-f]+);',bodies[at])}
        assert targets<=set(instructions)|UNKNOWN
        if operation.get('control')=='call':
            assert operation['callTarget'] in set(instructions)|UNKNOWN
    actual=read(CAPTURE/'receipt.json');frozen=Path(actual['actualCompiledSourceRoot'])
    headers=('jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedFloatingPoint.h','jsnow/Windows/PreparedAddressSpace.h')
    frozen_headers={name:sha(frozen/name)for name in headers}
    assert all(value==actual['compiledRuntimeSourceSHA256'][name]==manifest['sourceSHA256'][name] for name,value in frozen_headers.items())
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(name.strip()).name in busy for name in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir(exist_ok=False)
    names=('Scripts/check_jsnow_extended_header.py','Tests/PreparedCapturedExtendedHeaderChecks.c',
           'Tests/PreparedInitializerNative.S','Tests/PreparedVirtualMethodNative.S')
    report=dict(status='INCOMPLETE',preparationReceiptSHA256=sha(FOLDER/'receipt.json'),
        manifestSHA256=sha(FOLDER/'prepared/manifest.json'),investigationSHA256=sha(ANALYSIS),
        captureReceiptSHA256=sha(CAPTURE/'receipt.json'),sourceSHA256={name:sha(ROOT/name)for name in names},
        frozenHeaderSourceRoot=str(frozen),frozenHeaderSHA256=frozen_headers,checks=[],commands=[],
        originalInstructions=228,originalBytes=922,unknownNestedCalleesImplemented=False,
        unknownResultsInvented=False,originalGamePatched=False,runtimeChanged=False,
        gameFrameProduced=False,phoneUsed=False,ownedGuardScaffoldingNotRealCorePermissionQualification=True,
        undefinedIntelFlagsExcludedWithPathSpecificMasks=True,definedFlagsCompared=True,
        newExternalCalleeResultsInvented=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(command,label):
        command=list(map(str,command));report['commands'].append(command)
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=180)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as stream:stream.write('\nJSNOW EXTENDED HEADER sole qualification lane '+out.name+'\n')
    try:
        for name in names:
            destination=out/'sources'/name;destination.parent.mkdir(parents=True,exist_ok=True)
            destination.write_bytes((ROOT/name).read_bytes())
        for name in headers:
            destination=out/'sources'/name;destination.parent.mkdir(parents=True,exist_ok=True)
            destination.write_bytes((frozen/name).read_bytes())
        header=['#include <stdint.h>','#include <stddef.h>',
            'typedef struct {uint64_t address;size_t bytes;const uint8_t *data;} JNCapturedExtendedHeaderSegment;']
        records=[dict(rva=f['rva'],hex=f['hex'])for f in analysis['functions']]
        for i,record in enumerate(records):
            header.append('static const uint8_t original_'+str(i)+'[]={'+','.join(map(str,bytes.fromhex(record['hex'])))+'};')
        header.append('static const JNCapturedExtendedHeaderSegment segments[]={'+','.join(
            '{UINT64_C('+str(0x140000000+record['rva'])+'),'+str(len(bytes.fromhex(record['hex'])))+',original_'+str(i)+'}'
            for i,record in enumerate(records))+'};')
        header.append('static const unsigned segment_count=8;')
        values=analysis['currentInputs']
        for name,key in (('captured_object','currentObject'),('captured_first_string','firstString'),
                         ('captured_second_string','secondString'),('captured_dword','dword'),('captured_feature','featureDWORD')):
            header.append('static const uint8_t '+name+'[]={'+','.join(map(str,bytes.fromhex(values[key]['hex'])))+'};')
        (out/'CapturedExtendedHeaderInputs.h').write_text('\n'.join(header)+'\n')
        assert any(BLOCK.search(text)for text in texts)
        prefix=next(text[:BLOCK.search(text).start()]for text in texts if BLOCK.search(text))
        wanted=set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(',bodies[at]))for at in instructions))
        program=prefix+'\nint captured_extended_header_handoff(JNPreparedCPU *,uint64_t);\n'+'\n'.join(functions[name]for name in sorted(wanted))+'\n'
        program+='int captured_extended_header_execute(JNPreparedCPU *cpu){\nprepared_dispatch:\nif(jn_prepared_has_exited(cpu))return 1;switch(cpu->ip){\n'
        program+=''.join(f'case UINT64_C({0x140000000+at}):goto prepared_{at:x};\n'for at in sorted(instructions))
        program+='default:if(cpu->ip==UINT64_C(0x1417fa467)||cpu->ip==UINT64_C(0x141804c48)||cpu->ip==UINT64_C(0x14180a190)||cpu->ip==UINT64_C(0x14130f5b5)||cpu->ip==UINT64_C(0x1412f43b4))return captured_extended_header_handoff(cpu,cpu->ip);return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip); }\n'
        for at in sorted(instructions):
            body=bodies[at]
            for target in UNKNOWN:
                body=body.replace(f'goto prepared_{target:x};',f'return captured_extended_header_handoff(cpu,UINT64_C({0x140000000+target}));')
            program+=f'prepared_{at:x}: {{\n'+body+'\n'
        program+='}\n';source=out/'CapturedExtendedHeaderProgram.c';source.write_text(program)
        routing=(BASE/'header-initializer-qualified-v1/DispatchRouting.c').read_text()
        routing,count=re.subn(r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n','',routing)
        assert count==len(previous)
        at=routing.index('static const uint64_t targets[]=')
        routing=routing[:at]+''.join(f'int prepared_group_{group}(JNPreparedCPU *cpu){{return group(cpu,{group});}}\n'
            for group in range(len(groups)))+routing[at:]
        order=sorted(owners)
        routing,count=re.subn(r'static const uint64_t targets\[\]=\{[^}]+\};','static const uint64_t targets[]={'+
            ','.join(str(at+0x140000000)+'ULL'for at in order)+'};',routing);assert count==1
        routing,count=re.subn(r'static const unsigned expected\[\]=\{[^}]+\};','static const unsigned expected[]={'+
            ','.join(str(owners[at])for at in order)+'};',routing);assert count==1
        routing,count=re.subn(r'groups\\":\d+',lambda match:'groups\\":'+str(len(groups)),routing);assert count==1
        route=out/'DispatchRouting.c';route.write_text(routing)
        for optimization in ('O1','O3'):
            flags=['xcrun','clang','-std=c11','-'+optimization,'-g','-mno-red-zone','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',out/'sources/jsnow/Windows','-I',out]
            binary=out/('functional-'+optimization)
            run([*flags,source,out/'sources/Tests/PreparedCapturedExtendedHeaderChecks.c',
                out/'sources/Tests/PreparedInitializerNative.S',out/'sources/Tests/PreparedVirtualMethodNative.S','-o',binary],optimization+'-build')
            functional=json.loads(run([binary],optimization+'-run'))
            assert functional==dict(originalIntelCompleteReturnCases=1310,originalIntelBoundedHandoffs=168,
                rejectedCheckedCases=33,wholeObjectGapsGeneralRegistersXMMDefinedFlagsMXCSRAndStackCompared=True,
                currentObjectWithPriorHeaderLiteralFixtureCompared=True,ownedGuardScaffoldingNotRealCoreQualification=True,
                unknownGameReturnsInvented=False,gameplay=False)
            binary=out/('routes-'+optimization)
            run([*flags,FOLDER/'prepared/PreparedEntry.c',route,'-o',binary],optimization+'-routes-build')
            routes=json.loads(run([binary],optimization+'-routes-run'))
            assert routes==dict(routeCases=len(order)+15,groups=len(groups),ownedStubsOnly=True)
            report['checks'].append(dict(optimization=optimization,functional=functional,routing=routes))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        for group in sorted(set(recipe['changedPriorGroups'])|set(range(len(previous),len(groups)))):
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
                '-isysroot',sdk,'-I',out/'sources/jsnow/Windows','-c',FOLDER/'prepared'/f'PreparedGroup-{group}.c',
                '-o',out/f'extended-header-{group}-arm64.o'],f'arm64-{group}')
        assert all(sha(ROOT/name)==digest for name,digest in report['sourceSHA256'].items())
        assert all(sha(frozen/name)==digest for name,digest in frozen_headers.items())
        report.update(status='ORIGINAL_EXTENDED_HEADER_VECTOR_AND_ZERO_BRANCH_INTEL_STATE_QUALIFIED_NOT_GAMEPLAY',
            arm64CompilationOnly=True)
    except BaseException as error:report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['artifactSHA256']={str(path.relative_to(out)):sha(path)for path in out.rglob('*')if path.is_file()and path.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as stream:stream.write('JSNOW EXTENDED HEADER DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],checks=report['checks'])))


if __name__=='__main__':main()
