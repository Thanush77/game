#!/usr/bin/env python3
"""Qualify actual lookup DIV admission, routing, rejects and ARM64 compilation."""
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
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    out=parser.parse_args().output.resolve();out.relative_to(BASE)
    folder=BASE/'gta-hash-lookup-code-v2';parent=BASE/'gta-conditional-unlock-code-v1'
    receipt=read(folder/'receipt.json');core.verify_files(folder,receipt)
    assert receipt['status']=='REACHED_HASH_LOOKUP_WITH_QUALIFIED_DIV32_ADMITTED_NOT_EXECUTED'
    analysis_path=BASE/'hash-lookup-division-investigation-v1.json';analysis=read(analysis_path)
    assert receipt['investigationSHA256']==sha(analysis_path)
    manifest=read(folder/'prepared/manifest.json');old=read(parent/'prepared/manifest.json')
    assert sha(folder/'prepared/manifest.json')==receipt['manifestSHA256']
    assert len(manifest['executionCodeWindows'])==len(old['executionCodeWindows']) and manifest['executionEntryRoots']==old['executionEntryRoots']
    groups=read(folder/'layout.json')['groups'];previous=read(parent/'layout.json')['groups']
    assert groups[:len(previous)]==previous
    owners={a:g for g,addresses in enumerate(groups)for a in addresses}
    selected={a:manifest['operations'][str(a)]['bytes'] for a in [analysis['rva']]+receipt['newOperationRVAs']};assert 1 < len(selected) <= 257
    chosen=sorted({owners[a]for a in selected})
    texts=[(folder/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in chosen]
    bodies,functions={},{}
    for text in texts:bodies.update(sections(text));functions.update(core.functions(text))
    for address,data in selected.items():
        op=manifest['operations'][str(address)]
        assert op['bytes']==op['guardExpectedBytes']==data and op.get('control')!='unsupported'
        assert 'jn_prepared_budget(cpu,1)'in bodies[address]and'jn_prepared_instruction_guard_expected'in bodies[address]
        assert {int(a,16)for a in re.findall(r'goto prepared_([0-9a-f]+);',bodies[address])}<=set(map(int,manifest['operations']))
    frozen=BASE/'gta-object-reset-startup-v1/sources'
    headers=('jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedFloatingPoint.h','jsnow/Windows/PreparedAddressSpace.h')
    assert all(sha(frozen/n)==manifest['sourceSHA256'][n]for n in headers)
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir(exist_ok=False)
    names=('Scripts/check_jsnow_hash_lookup.py','Tests/PreparedUnsignedDiv32Checks.c')
    report=dict(status='INCOMPLETE',preparationReceiptSHA256=sha(folder/'receipt.json'),
        manifestSHA256=sha(folder/'prepared/manifest.json'),investigationSHA256=sha(analysis_path),
        sourceSHA256={n:sha(ROOT/n)for n in names},frozenHeaderSHA256={n:sha(frozen/n)for n in headers},
        checks=[],commands=[],actualOriginalInstruction='f7f1',capturedAddress='0x141303b04',
        gameFrameProduced=False,phoneUsed=False,wholeLookupWindowsOracle=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(command,label):
        command=list(map(str,command));report['commands'].append(command)
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=180)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as log:log.write('\nJSNOW HASH LOOKUP sole qualification lane '+out.name+'\n')
    try:
        for n in names+headers:
            src=frozen/n if n in headers else ROOT/n
            target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(src.read_bytes())
        import sys
        sys.path.insert(0,str(ROOT/'Scripts'))
        from jsnow_unsigned_div32 import install
        import types
        from jsnow_post_stop_requests import _StreamDecoder
        decoder=_StreamDecoder()
        decoded=decoder.one(bytes.fromhex('f7f1'));decoder.close();decoded['bytes']='f7f1'
        module=types.SimpleNamespace(special_instruction=lambda op,address:None)
        install(module,manifest['unsignedDiv32Extension']['admittedAddresses'])
        ip=int(analysis['address'],16)
        emission=module.special_instruction(decoded,ip)
        assert emission==analysis['existingEmission']==manifest['operations'][str(analysis['rva'])]['special']
        assert module.special_instruction(decoded,ip+1) is None
        assert ip not in old['unsignedDiv32Extension']['admittedAddresses']
        (out/'DivECXForms.inc').write_text('int jn_div_ecx_emitted(JNPreparedCPU *cpu){\n'+'\n'.join(emission)+'\nreturn 1;\n}\n')
        report['adjacentUnadmittedAddressRejected']=True
        routing=(BASE/'conditional-unlock-qualified-v2/DispatchRouting.c').read_text()
        routing,count=re.subn(r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n','',routing)
        assert count==len(previous)
        index=routing.index('static const uint64_t targets[]=')
        routing=routing[:index]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n'for g in range(len(groups)))+routing[index:]
        order=sorted(owners)
        for pattern,value in ((r'static const uint64_t targets\[\]=\{[^}]+\};','static const uint64_t targets[]={'+','.join(str(a+0x140000000)+'ULL'for a in order)+'};'),
                              (r'static const unsigned expected\[\]=\{[^}]+\};','static const unsigned expected[]={'+','.join(str(owners[a])for a in order)+'};')):
            routing,count=re.subn(pattern,value,routing);assert count==1
        routing,count=re.subn(r'groups\\":\d+',lambda m:'groups\\":'+str(len(groups)),routing);assert count==1
        route=out/'DispatchRouting.c';route.write_text(routing)
        for level in('O1','O3'):
            flags=['xcrun','clang','-std=c11','-'+level,'-g','-mno-red-zone','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',out/'sources/jsnow/Windows','-I',out]
            binary=out/('functional-'+level)
            run([*flags,'-DJN_DIVISOR_REGISTER=1',out/'sources/Tests/PreparedUnsignedDiv32Checks.c','-o',binary],level+'-build')
            functional=json.loads(run([binary],level+'-run'))
            assert functional==dict(intelCases=8237,faultRejections=32,gameExecuted=False)
            binary=out/('routes-'+level)
            run([*flags,folder/'prepared/PreparedEntry.c',route,'-o',binary],level+'-routes-build')
            routes=json.loads(run([binary],level+'-routes-run'))
            assert routes==dict(routeCases=len(order)+15,groups=len(groups),ownedStubsOnly=True)
            report['checks'].append(dict(optimization=level,functional=functional,routing=routes))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        for group in receipt['changedPriorGroups']+receipt['newGroups']:
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
                 '-isysroot',sdk,'-I',out/'sources/jsnow/Windows','-c',folder/'prepared'/f'PreparedGroup-{group}.c',
                 '-o',out/f'conditional-lock-{group}-arm64.o'],'arm64-'+str(group))
        assert all(sha(ROOT/n)==digest for n,digest in report['sourceSHA256'].items())
        report.update(status='REACHED_HASH_LOOKUP_DIV32_ADMISSION_INTEL_ROUTING_AND_ARM64_QUALIFIED_NOT_GAMEPLAY',arm64CompilationOnly=True)
    except BaseException as error:report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as log:log.write('JSNOW HASH LOOKUP DONE '+report['status']+' lane released\n')
    print(json.dumps({k:report[k]for k in('status','checks')}))


if __name__=='__main__':main()
