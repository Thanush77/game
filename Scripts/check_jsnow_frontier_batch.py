#!/usr/bin/env python3
"""Check batch dispatch and ARM64 compilation without claiming body equivalence."""
import argparse
import json
import mmap
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode=True
import check_jsnow_constructor_batch_model as core
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--audit',type=Path,required=True)
    parser.add_argument('--reuse',type=Path)
    args=parser.parse_args()
    out=args.output.resolve();folder=args.candidate.resolve();audit=args.audit.resolve()
    for p in (out,folder,audit):p.relative_to(BASE)
    assert not out.exists()
    recipe=read(folder/'receipt.json');core.verify_files(folder,recipe)
    assert recipe['status']=='CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    proof=read(audit)
    assert proof['status']=='BATCH_COVERAGE_PRIOR_SEMANTICS_AND_GUARDED_BYTES_AUDITED_NOT_RUNTIME_QUALIFIED'
    assert proof['evidenceSHA256'][str((folder/'receipt.json').relative_to(ROOT))]==sha(folder/'receipt.json')
    groups=read(folder/'layout.json')['groups']
    owners={a:g for g,addresses in enumerate(groups)for a in addresses}
    assert len(owners)==recipe['preparedInstructions'] and sum(map(len,groups))==len(owners)
    changed=recipe['changedPriorGroups']+recipe['newGroups']
    busy={'owned-startup','clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir()
    frozen=BASE/'gta-object-reset-startup-v1/sources/jsnow/Windows'
    headers=('PreparedPE.h','PreparedFloatingPoint.h','PreparedAddressSpace.h')
    with (folder/'prepared/manifest.json').open('rb')as stream,mmap.mmap(stream.fileno(),0,access=mmap.ACCESS_READ)as mapped:
        token=b'"sourceSHA256": {';at=mapped.find(token);assert at>=0
        start=at+len(token)-1
        expected_sources,_=json.JSONDecoder().raw_decode(mapped[start:start+1048576].decode())
    assert all(sha(frozen/n)==expected_sources['jsnow/Windows/'+n]for n in headers)
    prior=None;reuse=None
    if args.reuse:
        reuse=args.reuse.resolve();reuse.relative_to(BASE)
        prior=read(reuse/'receipt.json');core.verify_files(reuse,prior)
        assert prior['status']=='BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    report=dict(status='INCOMPLETE',preparationReceiptSHA256=sha(folder/'receipt.json'),
        candidateAuditSHA256=sha(audit),sourceSHA256={str(Path(__file__).relative_to(ROOT)):sha(Path(__file__))},
        compiledGroupSHA256={str(g):sha(folder/'prepared'/f'PreparedGroup-{g}.c')for g in changed},
        frozenHeaderSHA256={n:sha(frozen/n)for n in headers},
        commands=[],routingChecks=[],arm64GroupsCompiled=[],arm64GroupsReused=[],fileOperations=[],
        guestExecuted=False,bodyBehaviorIndependentlyQualified=False,
        ownedRoutingStubsOnly=True,gameFrameProduced=False,phoneUsed=False)
    if prior:
        report['reusedStructureReceiptSHA256']=sha(reuse/'receipt.json')
        report['reusedStructureDirectory']=str(reuse)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    with lane.open('a')as log:log.write('\nJSNOW FRONTIER STRUCTURE sole build lane '+out.name+'\n')
    def run(command,label):
        cmd=list(map(str,command));report['commands'].append(cmd)
        result=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=180)
        (out/(label+'.stdout')).write_text(result.stdout)
        (out/(label+'.stderr')).write_text(result.stderr)
        assert result.returncode==0,(label,result.returncode,result.stderr[-1200:])
        return result.stdout
    try:
        template=BASE/'leap-year-qualified-v1/DispatchRouting.c'
        report['routingTemplateSHA256']=sha(template)
        routing=template.read_text()
        routing,count=re.subn(r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n','',routing)
        assert count==read(BASE/'leap-year-qualified-v1/receipt.json')['checks'][0]['routing']['groups']
        index=routing.index('static const uint64_t targets[]=')
        routing=routing[:index]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n'for g in range(len(groups)))+routing[index:]
        order=sorted(owners)
        for pattern,value in (
            (r'static const uint64_t targets\[\]=\{[^}]+\};','static const uint64_t targets[]={'+','.join(str(a+0x140000000)+'ULL'for a in order)+'};'),
            (r'static const unsigned expected\[\]=\{[^}]+\};','static const unsigned expected[]={'+','.join(str(owners[a])for a in order)+'};')):
            routing,count=re.subn(pattern,value,routing);assert count==1
        routing,count=re.subn(r'groups\\":\d+',lambda m:'groups\\":'+str(len(groups)),routing);assert count==1
        route=out/'DispatchRouting.c';route.write_text(routing)
        for level in ('O1','O3'):
            binary=out/('routes-'+level)
            run(['xcrun','clang','-std=c11','-'+level,'-g','-mno-red-zone','-Wall','-Wextra','-Werror',
                 '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',frozen,
                 folder/'prepared/PreparedEntry.c',route,'-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'))
            assert result==dict(routeCases=len(order)+15,groups=len(groups),ownedStubsOnly=True)
            report['routingChecks'].append(dict(optimization=level,result=result))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        compiler=Path(run(['xcrun','--find','clang'],'compiler').strip())
        report['currentCompilerSHA256']=sha(compiler)
        report['reusedCompilerBinaryIdentityKnown']=False
        for g in changed:
            command=['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
                 '-isysroot',sdk,'-I',frozen,'-c',folder/'prepared'/f'PreparedGroup-{g}.c',
                 '-o',out/f'group-{g}-arm64.o']
            old_object=reuse/f'group-{g}-arm64.o'if reuse else None
            old_command=None
            if prior and prior['compiledGroupSHA256'].get(str(g))==report['compiledGroupSHA256'][str(g)] and prior['frozenHeaderSHA256']==report['frozenHeaderSHA256']:
                for c in prior['commands']:
                    if '-c'in c and Path(c[c.index('-c')+1]).name==f'PreparedGroup-{g}.c':old_command=c
                if old_command:
                    adjusted=old_command.copy()
                    adjusted[adjusted.index('-c')+1]=str(command[command.index('-c')+1])
                    adjusted[adjusted.index('-o')+1]=str(command[command.index('-o')+1])
                    assert adjusted==list(map(str,command))
                    assert sha(old_object)==prior['artifactSHA256'][old_object.name]
                    with old_object.open('rb')as stream:header=stream.read(8)
                    assert header==bytes.fromhex('cffaedfe0c000001')
                    operation=['cp','-pc',str(old_object),str(out/old_object.name)]
                    subprocess.run(operation,check=True)
                    report['fileOperations'].append(operation)
                    assert sha(out/old_object.name)==prior['artifactSHA256'][old_object.name]
                    report['arm64GroupsReused'].append(g)
                    continue
            run(command,'arm64-'+str(g))
            report['arm64GroupsCompiled'].append(g)
        assert sorted(report['arm64GroupsCompiled']+report['arm64GroupsReused'])==sorted(changed)
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        assert all(sha(folder/'prepared'/f'PreparedGroup-{g}.c')==h for g,h in report['compiledGroupSHA256'].items())
        if prior:assert sha(reuse/'receipt.json')==report['reusedStructureReceiptSHA256']
        report['status']='BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as log:log.write('JSNOW FRONTIER STRUCTURE DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],routingChecks=report['routingChecks'],
                         arm64GroupCount=len(report['arm64GroupsCompiled']),reusedGroupCount=len(report['arm64GroupsReused']))))


if __name__=='__main__':main()
