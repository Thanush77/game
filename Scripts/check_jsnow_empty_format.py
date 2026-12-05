#!/usr/bin/env python3
"""Check the reached empty-format caller; callee models are fixture-only."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    out=parser.parse_args().output.resolve();out.relative_to(BASE)
    folder=BASE/'gta-empty-format-code-v1';parent=BASE/'gta-word-initializer-code-v1'
    receipt=read(folder/'receipt.json');core.verify_files(folder,receipt)
    assert receipt['status']=='MATCHED_CURRENT_EMPTY_FORMAT_PATH_WITH_REAL_HELPERS_PREPARED_NOT_EXECUTED'
    ap=BASE/'empty-format-investigation-v1.json';analysis=read(ap);core.verify_files(BASE,analysis)
    assert receipt['investigationSHA256']==sha(ap)
    manifest=read(folder/'prepared/manifest.json');old=read(parent/'prepared/manifest.json')
    assert sha(folder/'prepared/manifest.json')==receipt['manifestSHA256']
    assert len(manifest['executionCodeWindows'])==len(old['executionCodeWindows'])+3 and manifest['executionEntryRoots']==old['executionEntryRoots']
    groups=read(folder/'layout.json')['groups'];previous=read(parent/'layout.json')['groups']
    assert groups[:len(previous)]==previous
    owners={a:g for g,addresses in enumerate(groups) for a in addresses}
    selected={v['rva']:v['hex'] for v in analysis['instructions']};assert len(selected)==65
    helpers={v['target'] for v in analysis['calls']};excluded=set(analysis['excludedPathRVAs'])
    assert not(selected.keys() & (helpers|excluded))
    texts=[(folder/'prepared'/f'PreparedGroup-{g}.c').read_text() for g in sorted({owners[a] for a in selected})]
    bodies,functions={},{}
    for text in texts:bodies.update(sections(text));functions.update(core.functions(text))
    for address,data in selected.items():
        op=manifest['operations'][str(address)]
        assert op['bytes']==op['guardExpectedBytes']==data and op.get('control')!='unsupported'
        assert 'jn_prepared_budget(cpu,1)' in bodies[address] and 'jn_prepared_instruction_guard_expected' in bodies[address]
        assert {int(a,16) for a in re.findall(r'goto prepared_([0-9a-f]+);',bodies[address])}<=selected.keys()|helpers|excluded
    for target in helpers:
        assert manifest['operations'][str(target)]==old['operations'][str(target)]
    for target in excluded:
        assert manifest['operations'][str(target)]['control']=='unsupported'
    frozen=BASE/'gta-object-reset-startup-v1/sources'
    headers=('jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedFloatingPoint.h','jsnow/Windows/PreparedAddressSpace.h')
    assert all(sha(frozen/n)==manifest['sourceSHA256'][n] for n in headers)
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir(exist_ok=False)
    names=('Scripts/check_jsnow_empty_format.py','Tests/PreparedCapturedEmptyFormatChecks.c',
           'Tests/PreparedEmptyFormatModels.S','Tests/PreparedInitializerNative.S','Tests/PreparedVirtualMethodNative.S')
    report=dict(status='INCOMPLETE',preparationReceiptSHA256=sha(folder/'receipt.json'),
        manifestSHA256=sha(folder/'prepared/manifest.json'),investigationSHA256=sha(ap),
        sourceSHA256={n:sha(ROOT/n) for n in names},frozenHeaderSHA256={n:sha(frozen/n) for n in headers},
        checks=[],commands=[],originalInstructions=65,originalBytes=246,
        ownedGuardScaffoldingNotRealCoreQualification=True,gameFrameProduced=False,phoneUsed=False,
        actualMXCSRNotCaptured=True,fixtureMXCSRVariedIndependently=True,
        actualGameCalleesUnchanged=True,calleeModelsFixtureOnly=True,actualCalleesQualified=False,fullFormatterQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(command,label):
        command=list(map(str,command));report['commands'].append(command)
        with(out/(label+'.stdout')).open('w') as so,(out/(label+'.stderr')).open('w') as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=180)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a') as log:log.write('\nJSNOW EMPTY FORMAT sole qualification lane '+out.name+'\n')
    try:
        for n in names+headers:
            src=frozen/n if n in headers else ROOT/n
            target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(src.read_bytes())
        byte_array=lambda value:'{'+','.join(map(str,bytes.fromhex(value)))+'}'
        h=['typedef struct {uint64_t address;size_t bytes;const uint8_t *data;} JNCapturedEmptyFormatSegment;']
        for i,v in enumerate(analysis['codeRanges']):h.append('static const uint8_t segment_'+str(i)+'[]='+byte_array(v['hex'])+';')
        h.append('static const JNCapturedEmptyFormatSegment segments[]={'+','.join('{'+hex(0x140000000+v['rva'])+'ULL,'+str(v['bytes'])+',segment_'+str(i)+'}' for i,v in enumerate(analysis['codeRanges']))+'};')
        h+=['static const unsigned segment_count=3;',
            'static const uint64_t captured_cookie='+str(int.from_bytes(bytes.fromhex(analysis['currentCookie']['hex']),'little'))+'ULL;',
            'static const uint64_t cookie_address='+analysis['currentCookie']['address']+'ULL;',
            'static const uint64_t captured_reg[16]={'+','.join(v+'ULL' for v in analysis['finalCPUSnapshot']['registers'])+'};',
            'static const uint32_t captured_flags='+str(analysis['finalCPUSnapshot']['flags'])+';',
            'static const uint8_t captured_xmm[16][16]={'+','.join(byte_array(v) for v in analysis['finalCPUSnapshot']['xmm'])+'};',
            'static const uint8_t captured_file[40]='+byte_array(analysis['currentFile']['hex'])+';']
        (out/'CapturedEmptyFormatInputs.h').write_text('\n'.join(h)+'\n')
        prefix=next(text[:BLOCK.search(text).start()] for text in texts if BLOCK.search(text))
        wanted=set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(',bodies[a])) for a in selected))
        program=prefix+'\n'+'\n'.join(functions[n] for n in sorted(wanted))+'\n'
        program+='int captured_empty_format_model_call(JNPreparedCPU*,uint64_t);\n'
        program+='int captured_empty_format_execute(JNPreparedCPU *cpu){\nprepared_dispatch:\nif(jn_prepared_has_exited(cpu))return 1;switch(cpu->ip){\n'
        program+=''.join(f'case UINT64_C({0x140000000+a}):goto prepared_{a:x};\n' for a in sorted(selected.keys()|helpers|excluded))
        program+='default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);}\n'
        program+=''.join(f'prepared_{a:x}: {{\n'+bodies[a]+'\n' for a in sorted(selected))
        program+=''.join(f'prepared_{a:x}:if(!captured_empty_format_model_call(cpu,UINT64_C({0x140000000+a})))return 0;goto prepared_dispatch;\n' for a in sorted(helpers))
        program+=''.join(f'prepared_{a:x}:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,UINT64_C({0x140000000+a}));\n' for a in sorted(excluded))+'}\n'
        source=out/'CapturedEmptyFormatProgram.c';source.write_text(program)
        routing=(BASE/'word-initializer-qualified-v1/DispatchRouting.c').read_text()
        routing,count=re.subn(r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n','',routing)
        assert count==len(previous)
        index=routing.index('static const uint64_t targets[]=')
        routing=routing[:index]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n' for g in range(len(groups)))+routing[index:]
        order=sorted(owners)
        for pattern,value in ((r'static const uint64_t targets\[\]=\{[^}]+\};','static const uint64_t targets[]={'+','.join(str(a+0x140000000)+'ULL' for a in order)+'};'),
                              (r'static const unsigned expected\[\]=\{[^}]+\};','static const unsigned expected[]={'+','.join(str(owners[a]) for a in order)+'};')):
            routing,count=re.subn(pattern,value,routing);assert count==1
        routing,count=re.subn(r'groups\\":\d+',lambda m:'groups\\":'+str(len(groups)),routing);assert count==1
        route=out/'DispatchRouting.c';route.write_text(routing)
        for level in('O1','O3'):
            flags=['xcrun','clang','-std=c11','-'+level,'-g','-mno-red-zone','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',out/'sources/jsnow/Windows','-I',out]
            binary=out/('functional-'+level)
            run([*flags,source,out/'sources/Tests/PreparedCapturedEmptyFormatChecks.c',
                 out/'sources/Tests/PreparedEmptyFormatModels.S',out/'sources/Tests/PreparedInitializerNative.S',
                 out/'sources/Tests/PreparedVirtualMethodNative.S','-o',binary],level+'-build')
            functional=json.loads(run([binary],level+'-run'))
            assert functional==dict(controlledCalleeContractIntelReturnCases=128,checkedRejections=17,
                callerRanges=3,callerInstructions=65,callerBytes=246,localeErrnoCookieModelsFixtureOnly=True,
                actualCalleeImplementationsQualified=False,fullRegistersXMMDefinedFlagsMXCSRFilePTDAndStackCompared=True,gameplay=False)
            binary=out/('routes-'+level)
            run([*flags,folder/'prepared/PreparedEntry.c',route,'-o',binary],level+'-routes-build')
            routes=json.loads(run([binary],level+'-routes-run'))
            assert routes==dict(routeCases=len(order)+15,groups=len(groups),ownedStubsOnly=True)
            report['checks'].append(dict(optimization=level,functional=functional,routing=routes))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        for group in receipt['changedPriorGroups']+receipt['newGroups']:
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
                 '-isysroot',sdk,'-I',out/'sources/jsnow/Windows','-c',folder/'prepared'/f'PreparedGroup-{group}.c',
                 '-o',out/f'empty-format-{group}-arm64.o'],'arm64-'+str(group))
        assert all(sha(ROOT/n)==digest for n,digest in report['sourceSHA256'].items())
        report.update(status='CURRENT_EMPTY_FORMAT_CALLER_WITH_CONTROLLED_CALLEE_CONTRACTS_INTEL_QUALIFIED_NOT_GAMEPLAY',arm64CompilationOnly=True)
    except BaseException as error:report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a') as log:log.write('JSNOW EMPTY FORMAT DONE '+report['status']+' lane released\n')
    print(json.dumps({k:report[k] for k in('status','checks')}))


if __name__=='__main__':main()
