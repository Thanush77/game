#!/usr/bin/env python3
"""Check generated routing/guards, original leaf selector and iOS compilation.

DIV ECX/EBP has a separate Intel proof. The whole insertion/rehash algorithms
are not claimed to have an independent Windows oracle in this check.
"""
import argparse,json,re,subprocess
from pathlib import Path
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    out=p.parse_args().output.resolve();out.relative_to(BASE)
    folder=BASE/'gta-hash-insert-code-v3';recipe=read(folder/'receipt.json');core.verify_files(folder,recipe)
    assert recipe['status']=='REACHED_CURRENT_INSERTION_HELPERS_WITH_CHECKED_DIV32_PREPARED_NOT_EXECUTED'
    a=read(BASE/'hash-insert-investigation-v1.json');assert sha(BASE/'hash-insert-investigation-v1.json')==recipe['investigationSHA256']
    m=read(folder/'prepared/manifest.json');assert sha(folder/'prepared/manifest.json')==recipe['manifestSHA256']
    groups=read(folder/'layout.json')['groups'];owners={a:g for g,items in enumerate(groups) for a in items}
    selected={i['rva']:i for f in a['functions'] for i in f['instructions']}
    texts=[(folder/'prepared'/f'PreparedGroup-{g}.c').read_text() for g in sorted({owners[v] for v in selected})]
    bodies={};functions={}
    for text in texts:bodies.update(sections(text));functions.update(core.functions(text))
    for address,item in selected.items():
        op=m['operations'][str(address)];assert op['bytes']==op['guardExpectedBytes']==item['hex']
        assert op.get('control')!='unsupported' and 'jn_prepared_budget(cpu,1)' in bodies[address]
        assert 'jn_prepared_instruction_guard_expected' in bodies[address]
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir(exist_ok=False)
    names=['Scripts/check_jsnow_hash_insert.py','Tests/PreparedHashSelectorChecks.c','Tests/PreparedInitializerNative.S','Tests/PreparedVirtualMethodNative.S']
    frozen=BASE/'gta-object-reset-startup-v1/sources';headers=['jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedFloatingPoint.h','jsnow/Windows/PreparedAddressSpace.h']
    report={'status':'INCOMPLETE','preparationReceiptSHA256':sha(folder/'receipt.json'),'manifestSHA256':sha(folder/'prepared/manifest.json'),
            'sourceSHA256':{n:sha(ROOT/n) for n in names},'commands':[],'checks':[],'wholeInsertionAlgorithmOracled':False,
            'ownedGuardScaffoldingNotNewRealCoreQualification':True,'gameFrameProduced':False,'phoneUsed':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(cmd,label):
        cmd=list(map(str,cmd));report['commands'].append(cmd)
        with (out/(label+'.stdout')).open('w') as so,(out/(label+'.stderr')).open('w') as se:
            subprocess.run(cmd,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=180)
        return (out/(label+'.stdout')).read_text()
    with lane.open('a') as f:f.write('\nJSNOW INSERTION sole qualification lane '+out.name+'\n')
    try:
        for n in names+headers:
            src=frozen/n if n in headers else ROOT/n
            target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(src.read_bytes())
        fn=next(f for f in a['functions'] if f['address']=='0x14130f844');leaf={i['rva'] for i in fn['instructions']}
        (out/'HashSelectorInputs.h').write_text('static const uint8_t original_code[]={'+','.join(str(v) for v in bytes.fromhex(fn['hex']))+'};\n')
        prefix=next(t[:BLOCK.search(t).start()] for t in texts if BLOCK.search(t))
        wanted=set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(',bodies[v])) for v in leaf))
        program=prefix+'\n'+'\n'.join(functions[n] for n in sorted(wanted))+'\n'
        program+='int captured_hash_selector_execute(JNPreparedCPU *cpu){\nprepared_dispatch:\nif(jn_prepared_has_exited(cpu))return 1;switch(cpu->ip){\n'
        program+=''.join(f'case UINT64_C({0x140000000+v}):goto prepared_{v:x};\n' for v in sorted(leaf))
        program+='default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);}\n'
        program+=''.join(f'prepared_{v:x}: {{\n'+bodies[v]+'\n' for v in sorted(leaf))+'}\n'
        source=out/'HashSelectorProgram.c';source.write_text(program)
        routing=(BASE/'conditional-lock-qualified-v1/DispatchRouting.c').read_text()
        routing,n=re.subn(r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n','',routing);assert n==len(groups)-1
        at=routing.index('static const uint64_t targets[]=')
        routing=routing[:at]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n' for g in range(len(groups)))+routing[at:]
        order=sorted(owners)
        for pattern,value in [(r'static const uint64_t targets\[\]=\{[^}]+\};','static const uint64_t targets[]={'+','.join(str(v+0x140000000)+'ULL' for v in order)+'};'),
                              (r'static const unsigned expected\[\]=\{[^}]+\};','static const unsigned expected[]={'+','.join(str(owners[v]) for v in order)+'};')]:
            routing,n=re.subn(pattern,value,routing);assert n==1
        routing,n=re.subn(r'groups\\":\d+',lambda m:'groups\\":'+str(len(groups)),routing);assert n==1
        route=out/'DispatchRouting.c';route.write_text(routing)
        for level in ['O1','O3']:
            flags=['xcrun','clang','-std=c11','-'+level,'-g','-mno-red-zone','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',out/'sources/jsnow/Windows','-I',out]
            binary=out/('selector-'+level)
            run([*flags,source,out/'sources/Tests/PreparedHashSelectorChecks.c',out/'sources/Tests/PreparedInitializerNative.S',out/'sources/Tests/PreparedVirtualMethodNative.S','-o',binary],level+'-build')
            functional=json.loads(run([binary],level+'-run'));assert functional['originalIntelSelectorCases']==65536 and functional['rejections']==6
            binary=out/('routes-'+level)
            run([*flags,folder/'prepared/PreparedEntry.c',route,'-o',binary],level+'-routes-build')
            routes=json.loads(run([binary],level+'-routes-run'));assert routes==dict(routeCases=len(order)+15,groups=len(groups),ownedStubsOnly=True)
            report['checks'].append(dict(optimization=level,selector=functional,routing=routes))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        for group in recipe['changedPriorGroups']+recipe['newGroups']:
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
                 '-I',out/'sources/jsnow/Windows','-c',folder/'prepared'/f'PreparedGroup-{group}.c','-o',out/f'insert-{group}-arm64.o'],'arm64-'+str(group))
        assert all(sha(ROOT/n)==v for n,v in report['sourceSHA256'].items())
        report['status']='CURRENT_INSERTION_GUARDS_ROUTING_ORIGINAL_SELECTOR_AND_ARM64_COMPILE_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW INSERTION DONE '+report['status']+' lane released\n')
    print(report['status'])


if __name__=='__main__':main()
