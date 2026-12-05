#!/usr/bin/env python3
"""Check batch dispatch and ARM64 compilation without claiming body equivalence."""
import argparse
import json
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
    args=parser.parse_args()
    out=args.output.resolve();out.relative_to(BASE)
    assert not out.exists()
    folder=args.candidate.resolve();folder.relative_to(BASE)
    recipe=read(folder/'receipt.json');core.verify_files(folder,recipe)
    assert recipe['status']=='CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    audit=args.audit.resolve();audit.relative_to(BASE)
    proof=read(audit)
    assert proof['status']=='BATCH_COVERAGE_PRIOR_SEMANTICS_AND_GUARDED_BYTES_AUDITED_NOT_RUNTIME_QUALIFIED'
    assert proof['evidenceSHA256'][str((folder/'receipt.json').relative_to(ROOT))]==sha(folder/'receipt.json')
    groups=read(folder/'layout.json')['groups']
    owners={a:g for g,addresses in enumerate(groups)for a in addresses}
    assert len(owners)==recipe['preparedInstructions'] and sum(map(len,groups))==len(owners)
    changed=recipe['changedPriorGroups']+recipe['newGroups']
    busy={'owned-startup','clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    lane=ROOT/'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    out.mkdir()
    frozen=BASE/'gta-object-reset-startup-v1/sources/jsnow/Windows'
    headers=('PreparedPE.h','PreparedFloatingPoint.h','PreparedAddressSpace.h')
    report=dict(status='INCOMPLETE',preparationReceiptSHA256=sha(folder/'receipt.json'),
        candidateAuditSHA256=sha(audit),sourceSHA256={str(p.relative_to(ROOT)):sha(p)for p in (Path(__file__),ROOT/'Scripts/check_jsnow_frontier_structure.py')},
        compiledGroupSHA256={str(g):sha(folder/'prepared'/f'PreparedGroup-{g}.c')for g in changed},
        frozenHeaderSHA256={n:sha(frozen/n)for n in headers},
        commands=[],routingChecks=[],arm64GroupsCompiled=[],
        guestExecuted=False,bodyBehaviorIndependentlyQualified=False,
        ownedRoutingStubsOnly=True,gameFrameProduced=False,phoneUsed=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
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
        for g in changed:
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
                 '-isysroot',sdk,'-I',frozen,'-c',folder/'prepared'/f'PreparedGroup-{g}.c',
                 '-o',out/f'group-{g}-arm64.o'],'arm64-'+str(g))
            report['arm64GroupsCompiled'].append(g)
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        assert all(sha(folder/'prepared'/f'PreparedGroup-{g}.c')==h for g,h in report['compiledGroupSHA256'].items())
        report['status']='BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as log:log.write('JSNOW FRONTIER STRUCTURE DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],routingChecks=report['routingChecks'],
                         arm64GroupCount=len(report['arm64GroupsCompiled']))))


if __name__=='__main__':main()
