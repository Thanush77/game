#!/usr/bin/env python3
"""Check exact root/window repairs and original Intel/model semantics before replay."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
PARENT=BASE/'gta-companion-object-code-v1'
FOLDER=BASE/'gta-captured-root-repairs-code-v2'
RANGES=((0x1976fb4,7),(0x197efb4,7),(0x1987fb8,2),(0x19ae000,25))
REPAIRS={str(at) for at,_ in RANGES[:3]}
HANDOFFS={at+n for at,n in RANGES[:3]}


def validate(old,new,roots,parent_roots,windows,parent_windows,ledger):
    semantic=lambda op:{k:v for k,v in op.items()if k!='codeWindowSHA256'}
    assert new['inputSHA256']==old['inputSHA256'] and new['binaryAssets']==old['binaryAssets']
    assert new['sourceSHA256']==old['sourceSHA256'] and new['constructorIntakeStaticProfile']==old['constructorIntakeStaticProfile']
    changed={at for at,op in old['operations'].items()if semantic(op)!=semantic(new['operations'][at])}
    assert changed==REPAIRS
    assert roots[:-1]==parent_roots and roots[-1]==dict(rva=0x19ae000,provenanceSHA256=ledger['sha256'])
    assert len(roots)==8089 and len({x['rva']for x in roots})==len(roots)
    sources=[(w['rva'],bytes.fromhex(w['hex']))for w in parent_windows]
    merged=core.validate_merge(sources,old['operations'],windows,ledger['sha256'])
    for at,n in RANGES:
        op=new['operations'][str(at)]
        assert op.get('control')!='unsupported' and op['bytes']==op['guardExpectedBytes']
        assert op['length']==(5 if at==0x19ae000 else n)
    for at in set(new['operations'])-set(old['operations']):
        op=new['operations'][at]
        assert op.get('control')=='unsupported' or op.get('guardExpectedBytes')==op['bytes']
    return dict(priorSupportedSemanticsUnchanged=True,changedBoundaryStops=sorted(map(int,changed)),
                newEntryRoots=[0x19ae000],newOperations=len(new['operations'])-len(old['operations']),
                exactByteUnionUnchanged=True,merge=merged)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    out=p.parse_args().output.resolve();out.relative_to(BASE)
    recipe=read(FOLDER/'receipt.json');core.verify_files(FOLDER,recipe)
    assert recipe['status']=='MATCHED_CAPTURED_ROOT_AND_THREE_WINDOW_REPAIRS_PREPARED_NOT_EXECUTED'
    assert recipe['previousPreparationReceiptSHA256']==sha(PARENT/'receipt.json')
    cqpath=BASE/'companion-object-qualified-v2/receipt.json';cq=read(cqpath);core.verify_files(cqpath.parent,cq)
    assert cq['status']=='ORIGINAL_COMPANION_OBJECT_INTEL_AND_MODEL_QUALIFIED_NOT_GAMEPLAY'
    assert cq['preparationReceiptSHA256']==sha(PARENT/'receipt.json')
    priorqpath=BASE/'captured-startup-qualified-v1/receipt.json';priorq=read(priorqpath);core.verify_files(priorqpath.parent,priorq)
    assert priorq['status']=='CAPTURED_STARTUP_PROVENANCE_ROUTES_AND_ARM64_COMPILES_QUALIFIED_NOT_GAMEPLAY'
    old,new=read(PARENT/'prepared/manifest.json'),read(FOLDER/'prepared/manifest.json')
    roots,parent_roots=read(FOLDER/'execution-entry-roots.json'),read(PARENT/'execution-entry-roots.json')
    windows,parent_windows=read(FOLDER/'execution-windows.json'),read(PARENT/'execution-windows.json')
    ledger=read(FOLDER/'code-provenance.json');ledger['sha256']=sha(FOLDER/'code-provenance.json')
    assert ledger['sha256']==recipe['codeProvenanceSHA256']
    assert ledger['root']['rva']==0x19ae000 and ledger['root']['bytes']==3072
    # Re-read independent captures, not only the preparation's copied ledger.
    fragments=[];all_pages=[]
    for item in ledger['captures']:
        folder=Path(item['folder']);receipt=read(folder/'receipt.json');core.verify_files(folder,receipt)
        assert sha(folder/'receipt.json')==item['receiptSHA256']
        result=receipt['result'];assert result==read(folder/'reentry.stdout')
        assert result['constructorIntakeCPUResultAndSnapshotUnchanged'] and result['constructorDependencyIntakeCPUResultAndSnapshotUnchanged']
        view=result['constructorDependencyIntakeAtStop']['batches'][1]['constructorIntakeAtStop']['windows'][61]
        w=view['window'];assert view['requestAdmitted'] and w['readable'] and w['address']=='0x1419ae000' and w['bytes']==3072
        fragments.append(bytes.fromhex(w['hex']));pages=[]
        for entry in ledger['repairs']:
            view=result['constructorIntakeAtStop']['windows'][entry['captureWindow']];w=view['window']
            assert view['requestAdmitted'] and w['readable'] and w['bytes']==4096
            raw=bytes.fromhex(w['hex']);offset=entry['rva']+0x140000000-int(w['address'],16)
            assert raw[offset:offset+len(bytes.fromhex(entry['hex']))].hex()==entry['hex'];pages.append(raw)
        all_pages.append(pages)
        table=next(v for v in result['constructorIntakeAtStop']['windows']if v['requestAdmitted']and v['window']['readable']and int(v['window']['address'],16)<=0x1419bb948<int(v['window']['address'],16)+v['window']['bytes'])['window']
        at=0x1419bb948-int(table['address'],16)
        assert int.from_bytes(bytes.fromhex(table['hex'])[at:at+8],'little')==0x1419ae000
    assert len(fragments)==3 and fragments[0]==fragments[1]==fragments[2]
    assert all_pages[0]==all_pages[1]==all_pages[2]
    assert core.digest(fragments[0])==ledger['root']['sha256']
    proof=validate(old,new,roots,parent_roots,windows,parent_windows,ledger)
    groups,parent_groups=read(FOLDER/'layout.json')['groups'],read(PARENT/'layout.json')['groups']
    assert len(groups)==273 and groups[:-1]==parent_groups and len(groups[-1])==26
    changed_groups=[]
    for g in range(len(parent_groups)):
        a,b=PARENT/'prepared'/f'PreparedGroup-{g}.c',FOLDER/'prepared'/f'PreparedGroup-{g}.c'
        if sha(a)!=sha(b):
            before,after=sections(a.read_text()),sections(b.read_text())
            assert before.keys()==after.keys() and {at for at in before if before[at]!=after[at]}<=set(map(int,REPAIRS))
            changed_groups.append(g)
    assert changed_groups==[191,202,218]
    owners={at:g for g,values in enumerate(groups)for at in values};order=sorted(owners)
    assert len(order)==sum(map(len,groups))==len(new['operations'])
    selected=sorted(at for at in order if any(lo<=at<lo+n for lo,n in RANGES));assert len(selected)==10
    texts=[(FOLDER/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in sorted({owners[at]for at in selected})]
    bodies,functions={},{}
    for text in texts:bodies.update(sections(text));functions.update(core.functions(text))
    sources=[(w['rva'],bytes.fromhex(w['hex']))for w in windows]
    actual=[core.span_bytes(sources,lo,n)for lo,n in RANGES]
    assert actual[:3]==[bytes.fromhex(s)for s in ('488b05fdbc2d01','488d0d29890200','33c9')]
    assert actual[3]==fragments[0][:25]
    for at in selected:
        assert 'jn_prepared_instruction_guard_expected'in bodies[at] and 'jn_prepared_budget'in bodies[at]
        assert {int(v,16)for v in re.findall(r'goto prepared_([0-9a-f]+);',bodies[at])}<=set(selected)|HANDOFFS
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir(exist_ok=False);lane=ROOT/'Reports/local/wine-pipeline.log'
    names=('Scripts/check_jsnow_captured_root_repairs.py','Tests/PreparedCapturedRootRepairChecks.c')
    r=dict(status='INCOMPLETE',preparationReceiptSHA256=sha(FOLDER/'receipt.json'),manifestSHA256=sha(FOLDER/'prepared/manifest.json'),
           sourceSHA256={n:sha(ROOT/n)for n in names},companionQualificationSHA256=sha(cqpath),
           inheritedCompilationQualificationSHA256=sha(priorqpath),proof=proof,commands=[],checks=[],alteredEvidenceRejected=[],
           originalGamePatched=False,runtimeChanged=False,gameFrameProduced=False,phoneUsed=False,wholeWindowsOracle=False)
    def run(command,label):
        command=list(map(str,command));r['commands'].append(command)
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=180)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW ROOT REPAIRS sole qualification lane '+out.name+'\n')
    try:
        for label in ('wrong-root','changed-supported-op','wrong-guard','changed-window-byte','missing-window-byte'):
            bad=dict(new);bad_roots=list(roots);bad_windows=list(windows)
            if label=='wrong-root':bad_roots[-1]=dict(bad_roots[-1],rva=0)
            if label in ('changed-supported-op','wrong-guard'):
                ops=dict(new['operations']);key=str(0x333e70 if label=='changed-supported-op'else 0x1976fb4)
                ops[key]=dict(ops[key],bytes='00');bad['operations']=ops
            if label=='changed-window-byte':bad_windows[0]=dict(bad_windows[0],hex='00'+bad_windows[0]['hex'][2:])
            if label=='missing-window-byte':bad_windows[0]=dict(bad_windows[0],hex=bad_windows[0]['hex'][:-2])
            try:validate(old,bad,bad_roots,parent_roots,bad_windows,parent_windows,ledger)
            except(AssertionError,ValueError,KeyError):r['alteredEvidenceRejected'].append(label)
            else:raise AssertionError('Corrupted evidence accepted: '+label)
        header='#include <stdint.h>\n#include <stddef.h>\n'
        for i,raw in enumerate(actual):header+=f'static uint8_t code_{i}[]={{'+','.join(map(str,raw))+'};\n'
        header+='static const struct{uint64_t address;size_t bytes;uint8_t *data;}code_segments[]={'+','.join('{UINT64_C(%d),sizeof(code_%d),code_%d}'%(lo+0x140000000,i,i)for i,(lo,n)in enumerate(RANGES))+'};\n'
        (out/'CapturedRootRepairInputs.h').write_text(header)
        wanted=set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(',bodies[at]))for at in selected))
        marker=BLOCK.search(texts[-1]) or re.search(r'^int prepared_group_\d+\(',texts[-1],re.M);assert marker
        program=texts[-1][:marker.start()]+'\n'.join(functions[n]for n in sorted(wanted))+'\n'
        program+='int captured_root_repairs_execute(JNPreparedCPU *cpu){\nprepared_dispatch:\nif(jn_prepared_has_exited(cpu))return 1;switch(cpu->ip){\n'
        program+=''.join(f'case UINT64_C({at+0x140000000}):goto prepared_{at:x};\n'for at in selected)
        program+=''.join(f'case UINT64_C({at+0x140000000}):return 1;\n'for at in sorted(HANDOFFS))+'default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);}\n'
        program+='\n'.join(f'prepared_{at:x}: {{\n'+bodies[at]for at in selected)
        directed=set().union(*({int(v,16)for v in re.findall(r'goto prepared_([0-9a-f]+);',bodies[at])}for at in selected))-set(selected)
        assert directed<=HANDOFFS
        program+='\n'+''.join(f'prepared_{at:x}:return 1;\n'for at in sorted(directed))+'}\n'
        fixture=out/'CapturedRootRepairProgram.c';fixture.write_text(program)
        routing=(BASE/'companion-object-qualified-v2/DispatchRouting.c').read_text()
        routing,n=re.subn(r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n','',routing);assert n==272
        at=routing.index('static const uint64_t targets[]=')
        routing=routing[:at]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n'for g in range(len(groups)))+routing[at:]
        routing,n=re.subn(r'static const uint64_t targets\[\]=\{[^}]+\};','static const uint64_t targets[]={'+','.join(str(at+0x140000000)+'ULL'for at in order)+'};',routing);assert n==1
        routing,n=re.subn(r'static const unsigned expected\[\]=\{[^}]+\};','static const unsigned expected[]={'+','.join(str(owners[at])for at in order)+'};',routing);assert n==1
        routing=routing.replace(r'\"groups\":272',r'\"groups\":273');route=out/'DispatchRouting.c';route.write_text(routing)
        for opt in ('O1','O3'):
            flags=['xcrun','clang','-std=c11','-'+opt,'-g','-mno-red-zone','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',ROOT/'jsnow/Windows','-I',out]
            binary=out/('functional-'+opt);run([*flags,fixture,ROOT/'Tests/PreparedCapturedRootRepairChecks.c','-o',binary],opt+'-build')
            functional=json.loads(run([binary],opt+'-run'));assert functional==dict(originalIntelAndOwnedModelCases=256,rejectedCases=22,originalBytes=41,rootLoopIterations=4,gameplay=False)
            binary=out/('routes-'+opt);run([*flags,FOLDER/'prepared/PreparedEntry.c',route,'-o',binary],opt+'-routes-build')
            routed=json.loads(run([binary],opt+'-routes-run'));assert routed==dict(routeCases=len(order)+15,groups=273,ownedStubsOnly=True)
            r['checks'].append(dict(optimization=opt,functional=functional,routing=routed))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        for g in [*changed_groups,272]:
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,'-I',ROOT/'jsnow/Windows','-c',FOLDER/'prepared'/f'PreparedGroup-{g}.c','-o',out/f'group-{g}-arm64.o'],f'arm64-{g}')
        r.update(status='CAPTURED_ROOT_AND_BOUNDARY_REPAIRS_INTEL_MODEL_AND_ROUTES_QUALIFIED_NOT_GAMEPLAY',arm64GroupsCompiled=4,arm64CompilationOnly=True)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW ROOT REPAIRS DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k)for k in ('status','proof','checks','arm64GroupsCompiled')}))


if __name__=='__main__':main()
