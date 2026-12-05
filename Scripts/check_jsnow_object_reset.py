#!/usr/bin/env python3
"""Qualify reached object reset, closed DL=0 branch and actual nested-call handoff."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
FOLDER=BASE/'gta-object-reset-code-v2';PARENT=BASE/'gta-unpack-high-code-v2'
START,LOOP,END=0x433110,0x433110,0x43317d


def load_model():
    recipe=read(FOLDER/'receipt.json');core.verify_files(FOLDER,recipe)
    prior=read(PARENT/'receipt.json');core.verify_files(PARENT,prior)
    old=read(PARENT/'prepared/manifest.json');new=read(FOLDER/'prepared/manifest.json')
    ledger=read(FOLDER/'code-provenance.json')
    return dict(recipe=recipe,old=old,new=new,ledger=ledger,
        groups=read(FOLDER/'layout.json')['groups'],priorGroups=read(PARENT/'layout.json')['groups'],
        windows=read(FOLDER/'execution-windows.json'),oldWindows=read(PARENT/'execution-windows.json'),roots=read(FOLDER/'execution-entry-roots.json'),
        oldFunctions=core.functions((PARENT/'prepared/PreparedProgram.c').read_text()),
        newFunctions=core.functions((FOLDER/'prepared/PreparedProgram.c').read_text()),
        program=(FOLDER/'prepared/PreparedProgram.c').read_text(),
        entry=(FOLDER/'prepared/PreparedEntry.c').read_text(),
        unitTexts=[(FOLDER/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in range(new['nativeDispatchGroups'])],
        unitHashes={g:sha(FOLDER/'prepared'/f'PreparedGroup-{g}.c')for g in range(old['nativeDispatchGroups'])},
        oldUnitHashes={g:sha(PARENT/'prepared'/f'PreparedGroup-{g}.c')for g in range(old['nativeDispatchGroups'])})


def model(m):
    r,old,new=m['recipe'],m['old'],m['new']
    assert r['status']=='ACTUAL_MATCHED_OBJECT_RESET_PREPARED_NOT_EXECUTED'
    assert r['runtimeChanged']is False and r['executionBoundsChanged']is False and r['liveByteGuardsRequired']is True
    assert old['sourceSHA256']==new['sourceSHA256']and old['binaryAssets']==new['binaryAssets']
    assert old['offlineCompilerExtension']==new['offlineCompilerExtension']
    assert r['onlyNewEntryRootsAdded']==[]
    assert m['roots']==new['executionEntryRoots']==old['executionEntryRoots']
    assert new['maximumStaticInstructions']==old['maximumStaticInstructions']==65536
    assert not new['runtimeCodeGeneration']and not new['interpreterFallbackAvailable']
    assert new['preparedInstructionGuardVersion']==old['preparedInstructionGuardVersion']==2
    added=m['ledger']['addedCheckedCaptures'];assert len(added)==2 and m['ledger']['exactReachedBytesOnly'] is True
    assert added[0]['hex']==added[1]['hex']and added[0]['rva']==added[1]['rva']==START
    assert len(bytes.fromhex(added[0]['hex']))==109
    selected_ranges=[]
    for i in range(0,len(added),2):
        a,b=added[i:i+2];assert a['hex']==b['hex'] and a['rva']==b['rva']
        data=bytes.fromhex(a['hex']);assert len(data)==a['selectedBytes']==109 and a['capturedBytes']==4096
        selected_ranges.append((a['rva'],data))
    changes=[]
    semantic=lambda v:{k:w for k,w in v.items()if k!='codeWindowSHA256'}
    for at,op in old['operations'].items():
        candidate=new['operations'][at]
        if semantic(candidate)==semantic(op):continue
        assert op.get('codeWindowRequired')and any(lo<=int(at)<lo+len(raw) for lo,raw in selected_ranges)
        changes.append(at)
    assert changes==r['replacedLiveCoverageStops']and str(START) in changes
    assert new['operations'][str(START)]['bytes']==new['operations'][str(START)]['guardExpectedBytes']=='4053'
    for at,op in new['operations'].items():
        for lo,data in selected_ranges:
            if lo<=int(at) and int(at)+op['length']<=lo+len(data):
                offset=int(at)-lo
                assert op['bytes']==data[offset:offset+op['length']].hex()
                if not op.get('codeWindowRequired'):assert op['guardExpectedBytes']==op['bytes']
    assert m['ledger']['declaredIndirectRoots']==[]
    assert [(v['sourceRVA'],v['bytes'],v['targetRVA'])for v in m['ledger']['originalReferences']]==[(0x433133,'e86cc1d6ff',0x19f2a4)]
    for ref in m['ledger']['originalReferences']:
        op=new['operations'][str(ref['sourceRVA'])]
        assert op['bytes']==op['guardExpectedBytes']==ref['bytes']
    current_spans=[(w['rva'],bytes.fromhex(w['hex']))for w in m['windows']]
    for previous in m['oldWindows']:
        data=bytes.fromhex(previous['hex']);lo=previous['rva'];covered=0
        for start,raw in current_spans:
            a=max(lo,start);b=min(lo+len(data),start+len(raw))
            if a<b:
                assert data[a-lo:b-lo]==raw[a-start:b-start]
                covered+=b-a
        assert covered==len(data)
    assert all(m['newFunctions'][k]==v for k,v in m['oldFunctions'].items())
    added_ops=sorted(set(map(int,new['operations']))-set(map(int,old['operations'])))
    assert added_ops==r['onlyNewOperationRVAs']and m['groups']==m['priorGroups']+[added_ops]
    assert len(m['windows'])<=512 and sum(len(bytes.fromhex(w['hex']))for w in m['windows'])<=2097152
    for g in r['unchangedPriorGroups']:assert m['unitHashes'][g]==m['oldUnitHashes'][g]
    bodies=sections(m['program'])
    for g,items in enumerate(m['groups']):
        actual=sections(m['unitTexts'][g]);assert set(actual)==set(items)
        for at,body in actual.items():
            assert body==bodies[at]
            for target in re.findall(r'goto prepared_([0-9a-f]+);',body):assert int(target,16)in items
    selected=sorted(at for at in map(int,new['operations'])if LOOP<=at<END)
    assert len(selected)==29
    for at in selected:assert 'jn_prepared_instruction_guard_expected'in bodies[at]and 'jn_prepared_budget'in bodies[at]
    assert 'if(!jn_prepared_finish_gate(cpu))return 0;continue;'in m['entry']
    data=bytes.fromhex(added[0]['hex'])
    assert sum(new['operations'][str(at)]['length']for at in selected)==109
    for at in selected:
        op=new['operations'][str(at)]
        assert not op.get('codeWindowRequired') and op.get('control')!='unsupported'
        assert op['bytes']==data[at-START:at-START+op['length']].hex()
    assert new['operations'][str(0x433133)]['callTarget']==0x19f2a4
    assert new['operations'][str(0x43312b)]['successors']==[0x433138,0x43312d]
    op=new['operations'][str(0x43312d)]
    assert op['width']==8 and op['rm']==1 and op['registerOperand'] and op['immediate']==24
    assert new['operations'][str(END-1)]['control']=='return'
    return dict(selectedOriginalInstructions=29,priorScalarBodiesPreserved=len(m['oldFunctions']),
        priorOperationsPreserved=len(old['operations'])-len(changes),appendedInstructions=len(added_ops),
        changedPlaceholders=changes,groups=len(m['groups']),unchangedPriorGroups=len(r['unchangedPriorGroups']),
        originalMatchedCodeAndGuardsBound=True,runtimeAndInstructionSemanticsChanged=False,wholeNestedCalleeOracle=False)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    names=('Scripts/check_jsnow_object_reset.py','Tests/PreparedCapturedObjectResetChecks.c')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},checks=[],functionalChecks=[],
        alteredEvidenceRejected=[],preparationReceiptSHA256=sha(FOLDER/'receipt.json'),
        gameFrameProduced=False,phoneUsed=False,originalEntryGameExecuted=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    try:
        m=load_model();r['proof']=model(m)
        cases={
            'capture-byte':lambda x:x['ledger']['addedCheckedCaptures'][0].update(hex='90'+x['ledger']['addedCheckedCaptures'][0]['hex'][2:]),
            'old-operation':lambda x:x['new']['operations'][str(0x130c)].update(displacement=63),
            'guard-byte':lambda x:x['new']['operations'][str(START)].update(guardExpectedBytes='9090'),
            'original-image':lambda x:x['new']['binaryAssets'].update({'PreparedImage.bin':'0'*64}),
            'extra-root':lambda x:x['roots'].append(dict(rva=1)),
            'old-scalar':lambda x:x['newFunctions'].__setitem__(next(iter(x['oldFunctions'])),'changed'),
            'old-group':lambda x:x['unitHashes'].__setitem__(0,'0'*64),
            'operation-width':lambda x:x['new']['operations'][str(0x43312d)].update(width=4),
            'gate-denial':lambda x:x.update(entry=x['entry'].replace('if(!jn_prepared_finish_gate(cpu))return 0;continue;','if(!jn_prepared_finish_gate(cpu))return 1;continue;')),
            'permission-bypass-claim':lambda x:x['recipe'].update(liveByteGuardsRequired=False),
        }
        for label,mutate in cases.items():
            bad=copy.deepcopy(m);mutate(bad)
            try:model(bad)
            except(AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Changed preparation accepted: '+label)
        groups=m['groups'];owners={at:g for g,items in enumerate(groups)for at in items};order=sorted(owners)
        code=(BASE/'unpack-high-preparation-qualified-v1/DispatchRouting.c').read_text()
        pattern=r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n'
        code,n=re.subn(pattern,'',code);assert n==135
        at=code.index('static const uint64_t targets[]=')
        code=code[:at]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n'for g in range(len(groups)))+code[at:]
        code,n=re.subn(r'static const uint64_t targets\[\]=\{[^}]+\};','static const uint64_t targets[]={'+','.join(str(at+0x140000000)+'ULL'for at in order)+'};',code);assert n==1
        code,n=re.subn(r'static const unsigned expected\[\]=\{[^}]+\};','static const unsigned expected[]={'+','.join(str(owners[at])for at in order)+'};',code);assert n==1
        assert code.count(r'\"groups\":135')==1;code=code.replace(r'\"groups\":135',r'\"groups\":'+str(len(groups)))
        fixture=out/'DispatchRouting.c';fixture.write_text(code)
        capture=next(v for v in m['ledger']['addedCheckedCaptures']if v['rva']<=LOOP<END<=v['rva']+v['selectedBytes'])
        data=bytes.fromhex(capture['hex'])[LOOP-capture['rva']:END-capture['rva']]
        assert len(data)==109 and data.hex()==m['ledger']['addedCheckedCaptures'][0]['hex']
        (out/'CapturedObjectResetInputs.h').write_text('#include <stdint.h>\n#define OBJECT_CODE_ADDRESS UINT64_C(0x140433110)\n#define OBJECT_CODE_END UINT64_C(0x14043317d)\n#define OBJECT_INSTRUCTION_COUNT 29\nstatic uint8_t object_code[]={'+','.join(map(str,data))+'};\n')
        selected=sorted(at for at in map(int,m['new']['operations'])if LOOP<=at<END)
        bodies=sections(m['program']);wanted=set()
        for at in selected:
            assert {int(t,16)for t in re.findall(r'goto prepared_([0-9a-f]+);',bodies[at])}<=set(selected)|{END,0x19f2a4}
            wanted.update(re.findall(r'\b(block_prepared_[0-9a-f]+)\(',bodies[at]))
        preamble=m['program'][:BLOCK.search(m['program']).start()]
        scalars='\n'.join(m['newFunctions'][name]for name in sorted(wanted))
        wrapper='int captured_object_reset_execute(JNPreparedCPU *cpu){\nprepared_dispatch:\n    if(jn_prepared_has_exited(cpu))return 1;\n    switch(cpu->ip){\n'+''.join(f'    case UINT64_C({at+0x140000000}):goto prepared_{at:x};\n'for at in selected)+'    case UINT64_C(0x14019f2a4):return 1; /* bounded handoff; callee not executed */\n    default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);\n    }\n'
        # The actual group contains the still-guarded callee placeholder. This
        # isolated fixture stops at its entry, with the real call arguments and
        # return address intact; it neither executes nor returns from it.
        wrapper+='\n'.join(f'prepared_{at:x}: {{\n'+bodies[at]for at in selected)+'\nprepared_19f2a4: return 1; /* bounded handoff only */\n}\n'
        entry=out/'CapturedObjectResetProgram.c';entry.write_text(preamble+scalars+'\n'+wrapper)
        busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
        assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
        with lane.open('a')as f:f.write('\nJSNOW OBJECT RESET sole qualification lane '+out.name+'\n')
        def run(command,label):
            result=subprocess.run(list(map(str,command)),cwd=ROOT,capture_output=True,text=True,timeout=180)
            (out/(label+'.stdout')).write_text(result.stdout);(out/(label+'.stderr')).write_text(result.stderr)
            result.check_returncode();return result.stdout
        for opt in('O1','O3'):
            flags=['xcrun','clang','-std=c11','-'+opt,'-g','-mno-red-zone','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                   '-fno-sanitize-recover=undefined','-I',ROOT/'jsnow/Windows']
            binary=out/('routing-'+opt)
            run([*flags,FOLDER/'prepared/PreparedEntry.c',fixture,'-o',binary],opt+'-route-build')
            result=json.loads(run([binary],opt+'-route-check'));assert result==dict(routeCases=len(order)+15,groups=len(groups),ownedStubsOnly=True)
            r['checks'].append(dict(optimization=opt,**result))
            binary=out/('selector-'+opt)
            run([*flags,'-I',out,entry,ROOT/'Tests/PreparedCapturedObjectResetChecks.c','-o',binary],opt+'-functional-build')
            result=json.loads(run([binary],opt+'-functional-check'))
            assert result==dict(positiveIntelClosedBranchCases=128,boundedNestedHandoffCases=32,rejectedCases=12,originalRoutineInstructions=29,realCalleeExecuted=False,gameplay=False)
            r['functionalChecks'].append(dict(optimization=opt,**result))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
             '-I',ROOT/'jsnow/Windows','-c',FOLDER/'prepared'/f'PreparedGroup-{len(groups)-1}.c','-o',out/'selector-arm64.o'],'arm64')
        r.update(status='MATCHED_OBJECT_RESET_CLOSED_BRANCH_AND_HANDOFF_WITH_GUARDS_QUALIFIED_NOT_GAMEPLAY',
            selectedOriginalInstructions=len(selected),copiedGeneratedScalarFunctions=len(wanted),
            allSelectedInstructionBodiesCopiedLiterally=True,arm64CompilationOnly=True)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW OBJECT RESET DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=r['checks'],functionalChecks=r['functionalChecks'],rejections=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()
