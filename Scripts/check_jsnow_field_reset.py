#!/usr/bin/env python3
"""Qualify the reached original field-reset body and bounded unknown-call edges.

Original Intel bytes and the generated body receive owned objects/stack data.
Unknown helpers are nonreturning observation gates, never substitute results.
Guard/access rejection callbacks are owned scaffolding, not real-core tests.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
FOLDER=BASE/'gta-field-reset-code-v1'
PARENT=BASE/'gta-initializer-code-v1'
CAPTURE=BASE/'gta-initializer-followup-v1'
ANALYSIS=BASE/'reached-field-reset-investigation-v1/analysis.json'
START=0x35d0c4
UNKNOWN=frozenset({0x12d18d0,0x1e60c})


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    out=parser.parse_args().output.resolve();out.relative_to(BASE)
    recipe=read(FOLDER/'receipt.json');core.verify_files(FOLDER,recipe)
    assert recipe['status']=='MATCHED_ORIGINAL_FIELD_RESET_PREPARED_WITH_UNKNOWN_CALLEE_STOPS_NOT_EXECUTED'
    assert recipe['previousPreparationReceiptSHA256']==sha(PARENT/'receipt.json')
    assert recipe['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')
    assert recipe['actualParentInvestigationSHA256']==sha(ANALYSIS)
    manifest=read(FOLDER/'prepared/manifest.json');old=read(PARENT/'prepared/manifest.json')
    assert sha(FOLDER/'prepared/manifest.json')==recipe['manifestSHA256']
    analysis=read(ANALYSIS)
    assert analysis['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')
    assert analysis['captureStdoutSHA256']==sha(CAPTURE/'reentry.stdout')
    assert analysis['priorManifestSHA256']==sha(PARENT/'prepared/manifest.json')
    assert analysis['unknownInstructionLowerings']==[]
    selected=analysis['selectedOriginalCode'];assert len(selected)==1 and selected[0]['rva']==START
    original=bytes.fromhex(selected[0]['hex']);assert len(original)==252
    instructions={op['rva']:op['hex']for op in analysis['decodedFunction']['instructions']}
    assert len(instructions)==65 and b''.join(bytes.fromhex(v)for v in instructions.values())==original
    ledger=read(FOLDER/'code-provenance.json');assert sha(FOLDER/'code-provenance.json')==recipe['codeProvenanceSHA256']
    records=ledger['addedCheckedCaptures'];assert len(records)==2
    assert all(record['rva']==START and bytes.fromhex(record['hex'])==original for record in records)
    assert recipe['selectedOriginalBytes']==252 and recipe['selectedOriginalInstructions']==65
    assert recipe['onlyNewEntryRootsAdded']==[] and set(recipe['unknownDirectCalleesStillExplicitStops'])==UNKNOWN
    semantic=lambda operation:{k:v for k,v in operation.items()if k!='codeWindowSHA256'}
    assert [at for at,op in old['operations'].items()if semantic(op)!=semantic(manifest['operations'][at])]==[str(START)]
    assert recipe['replacedLiveCoverageStops']==[str(START)]
    for target in UNKNOWN:
        operation=manifest['operations'][str(target)]
        assert operation==old['operations'][str(target)]
        assert operation.get('codeWindowRequired')and operation['control']=='unsupported'
    groups=read(FOLDER/'layout.json')['groups'];previous=read(PARENT/'layout.json')['groups']
    assert groups[:len(previous)]==previous
    for group in recipe['unchangedPriorGroups']:
        assert sha(FOLDER/'prepared'/f'PreparedGroup-{group}.c')==sha(PARENT/'prepared'/f'PreparedGroup-{group}.c')
    owners={at:g for g,members in enumerate(groups)for at in members}
    chosen=sorted({owners[at]for at in instructions})
    texts=[(FOLDER/'prepared'/f'PreparedGroup-{group}.c').read_text()for group in chosen]
    bodies,functions={},{}
    for text in texts:bodies.update(sections(text));functions.update(core.functions(text))
    reached_unknown=set();unknown_call_sites=[]
    for at,data in instructions.items():
        operation=manifest['operations'][str(at)]
        assert operation['bytes']==operation['guardExpectedBytes']==data and operation.get('control')!='unsupported'
        assert 'jn_prepared_budget(cpu,1)'in bodies[at]and 'jn_prepared_instruction_guard_expected'in bodies[at]
        targets={int(target,16)for target in re.findall(r'goto prepared_([0-9a-f]+);',bodies[at])}
        assert targets<=set(instructions)|UNKNOWN
        if operation.get('control')=='call':
            target=operation['callTarget'];assert target in UNKNOWN
            raw=bytes.fromhex(data)
            assert len(raw)==5 and raw[0]==0xe8
            assert at+5+int.from_bytes(raw[1:],'little',signed=True)==target
            next_rva=at+len(raw);assert set(operation['successors'])=={target,next_rva}
            calls=re.findall(r'jn_prepared_stack_call\(cpu,UINT64_C\((\d+)\),UINT64_C\((\d+)\)\)',bodies[at])
            assert calls==[(str(0x140000000+target),str(0x140000000+next_rva))]
            # A cross-group direct call publishes its real target/return slot
            # then yields2 after one accounted CALL. Its owned fixture stops
            # at that handoff, without executing a callee or supplying a return.
            call_at=bodies[at].index('jn_prepared_stack_call(')
            account_at=bodies[at].index('if(!jn_prepared_account(cpu,1))return 0;',call_at)
            assert account_at>call_at and bodies[at][account_at:].lstrip().startswith(
                'if(!jn_prepared_account(cpu,1))return 0;\n    return 2;')
            reached_unknown.add(target);unknown_call_sites.append(at)
    assert reached_unknown==UNKNOWN and unknown_call_sites==[0x35d120,0x35d130,0x35d15b]
    actual=read(CAPTURE/'receipt.json');frozen=Path(actual['actualCompiledSourceRoot'])
    headers=('jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedFloatingPoint.h','jsnow/Windows/PreparedAddressSpace.h')
    frozen_headers={name:sha(frozen/name)for name in headers}
    assert all(digest==actual['compiledRuntimeSourceSHA256'][name]==manifest['sourceSHA256'][name]
               for name,digest in frozen_headers.items())
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(name.strip()).name in busy for name in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir(exist_ok=False)
    names=('Scripts/check_jsnow_field_reset.py','Tests/PreparedCapturedFieldResetChecks.c',
           'Tests/PreparedInitializerNative.S','Tests/PreparedVirtualMethodNative.S')
    report=dict(status='INCOMPLETE',preparationReceiptSHA256=sha(FOLDER/'receipt.json'),
        manifestSHA256=sha(FOLDER/'prepared/manifest.json'),investigationSHA256=sha(ANALYSIS),
        captureReceiptSHA256=sha(CAPTURE/'receipt.json'),sourceSHA256={name:sha(ROOT/name)for name in names},
        frozenHeaderSourceRoot=str(frozen),frozenHeaderSHA256=frozen_headers,checks=[],commands=[],
        originalInstructions=65,originalBytes=252,unknownNestedCalleesImplemented=False,
        unknownResultsInvented=False,originalGamePatched=False,runtimeChanged=False,
        gameFrameProduced=False,phoneUsed=False,ownedGuardScaffoldingNotRealCorePermissionQualification=True,
        undefinedAuxiliaryFlagAtUnknownHandoffsExcluded=True,completeReturnAllDefinedFlagsCompared=True,
        actualFloatBitsOneRetainedAsOwnedVector=True)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(command,label):
        command=list(map(str,command));report['commands'].append(command)
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=180)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as stream:stream.write('\nJSNOW FIELD RESET sole qualification lane '+out.name+'\n')
    try:
        for name in names:
            destination=out/'sources'/name;destination.parent.mkdir(parents=True,exist_ok=True)
            destination.write_bytes((ROOT/name).read_bytes())
        for name in headers:
            destination=out/'sources'/name;destination.parent.mkdir(parents=True,exist_ok=True)
            destination.write_bytes((frozen/name).read_bytes())
        header=['#include <stdint.h>','#include <stddef.h>',
            'typedef struct {uint64_t address;size_t bytes;const uint8_t *data;} JNCapturedFieldResetSegment;',
            'static const uint8_t original_body[]={'+','.join(map(str,original))+'};',
            'static const JNCapturedFieldResetSegment segments[]={{UINT64_C('+str(0x140000000+START)+'),252,original_body}};',
            'static const unsigned segment_count=1;']
        (out/'CapturedFieldResetInputs.h').write_text('\n'.join(header)+'\n')
        assert any(BLOCK.search(text)for text in texts)
        prefix=next(text[:BLOCK.search(text).start()]for text in texts if BLOCK.search(text))
        wanted=set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(',bodies[at]))for at in instructions))
        program=prefix+'\n'.join(functions[name]for name in sorted(wanted))+'\n'
        program+='int captured_field_reset_execute(JNPreparedCPU *cpu){\nprepared_dispatch:\nif(jn_prepared_has_exited(cpu))return 1;switch(cpu->ip){\n'
        program+=''.join(f'case UINT64_C({0x140000000+at}):goto prepared_{at:x};\n'for at in sorted(instructions))
        program+='default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);}\n'
        for at in sorted(instructions):
            body=bodies[at]
            for target in UNKNOWN:
                body=body.replace(f'goto prepared_{target:x};','return 1; /* Owned nonreturning observation at unknown original callee. */')
            program+=f'prepared_{at:x}: {{\n'+body+'\n'
        program+='}\n';source=out/'CapturedFieldResetProgram.c';source.write_text(program)
        routing=(BASE/'initializer-qualified-v1/DispatchRouting.c').read_text()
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
            run([*flags,source,out/'sources/Tests/PreparedCapturedFieldResetChecks.c',
                out/'sources/Tests/PreparedInitializerNative.S',out/'sources/Tests/PreparedVirtualMethodNative.S','-o',binary],optimization+'-build')
            functional=json.loads(run([binary],optimization+'-run'))
            assert functional==dict(originalIntelCompleteReturnCases=256,originalIntelUnknownHandoffCases=1536,
                rejectedCheckedCases=10,completePathInstructions=83,originalBodies=1,originalInstructions=65,
                originalBytes=252,allGeneralRegistersXMMFlagsMXCSRAndObjectStackCompared=True,
                actualUnknownCalleeExecuted=False,unknownGameReturnsInvented=False,gameplay=False)
            binary=out/('routes-'+optimization)
            run([*flags,FOLDER/'prepared/PreparedEntry.c',route,'-o',binary],optimization+'-routes-build')
            routes=json.loads(run([binary],optimization+'-routes-run'))
            assert routes==dict(routeCases=len(order)+15,groups=len(groups),ownedStubsOnly=True)
            report['checks'].append(dict(optimization=optimization,functional=functional,routing=routes))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        for group in sorted(set(recipe['changedPriorGroups'])|set(range(len(previous),len(groups)))):
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
                '-isysroot',sdk,'-I',out/'sources/jsnow/Windows','-c',FOLDER/'prepared'/f'PreparedGroup-{group}.c',
                '-o',out/f'field-reset-{group}-arm64.o'],f'arm64-{group}')
        assert all(sha(ROOT/name)==digest for name,digest in report['sourceSHA256'].items())
        assert all(sha(frozen/name)==digest for name,digest in frozen_headers.items())
        report.update(status='ORIGINAL_FIELD_RESET_INTEL_RETURNS_BOUNDED_HANDOFFS_AND_OWNED_GUARDS_QUALIFIED_NOT_GAMEPLAY',
            arm64CompilationOnly=True)
    except BaseException as error:report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['artifactSHA256']={str(path.relative_to(out)):sha(path)for path in out.rglob('*')if path.is_file()and path.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as stream:stream.write('JSNOW FIELD RESET DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],checks=report['checks'])))


if __name__=='__main__':main()
