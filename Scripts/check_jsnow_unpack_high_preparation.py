#!/usr/bin/env python3
"""Verify scoped GTA vector coverage, guards, stable routes and rejected changes."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from jsnow_unpack_high import emit

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
FOLDER=BASE/'gta-unpack-high-code-v2'
PARENT=BASE/'gta-indirect-helper-code-v1'


def load_model():
    recipe=read(FOLDER/'receipt.json');core.verify_files(FOLDER,recipe)
    old=read(PARENT/'prepared/manifest.json');new=read(FOLDER/'prepared/manifest.json')
    groups=read(FOLDER/'layout.json')['groups'];prior=read(PARENT/'layout.json')['groups']
    paths=[FOLDER/'prepared'/f'PreparedGroup-{i}.c'for i in range(len(groups))]
    return dict(recipe=recipe,old=old,new=new,groups=groups,prior=prior,
        oldFunctions=core.functions((PARENT/'prepared/PreparedProgram.c').read_text()),
        functions=core.functions((FOLDER/'prepared/PreparedProgram.c').read_text()),
        sections=sections((FOLDER/'prepared/PreparedProgram.c').read_text()),
        oldSections=sections((PARENT/'prepared/PreparedProgram.c').read_text()),
        groupHashes={i:sha(p)for i,p in enumerate(paths)},
        priorGroupHashes={i:sha(PARENT/'prepared'/f'PreparedGroup-{i}.c')for i in range(len(prior))},
        unitSections=[sections(p.read_text())for p in paths],
        entry=(FOLDER/'prepared/PreparedEntry.c').read_text())


def model(m):
    r,old,new=m['recipe'],m['old'],m['new'];ops=new['operations']
    assert r['status']=='ACTUAL_REACHED_REGISTER_UNPCKHPS_AND_CAPTURED_SUCCESSORS_PREPARED_NOT_EXECUTED'
    assert r['runtimeChanged']is False and r['executionBoundsChanged']is False and r['liveByteGuardsRequired']is True
    assert new['sourceSHA256']==old['sourceSHA256']and new['binaryAssets']==old['binaryAssets']
    for key in('executionCodeWindows','executionEntryRoots','decoderSHA256','inputSHA256','maximumStaticInstructions','executionWindowByteLimit','preparedInstructionGuardVersion'):
        assert new[key]==old[key],key
    assert not new['runtimeCodeGeneration']and not new['interpreterFallbackAvailable']
    assert new['offlineCompilerExtension']['sha256']==sha(ROOT/'Scripts/jsnow_unpack_high.py')
    assert new['offlineCompilerExtension']['inheritedExtension']==old['offlineCompilerExtension']
    changed=[]
    for at,op in old['operations'].items():
        if ops[at]==op:continue
        assert op.get('control')=='unsupported'and emit(op,int(at)+0x140000000)is not None
        assert ops[at]['special']==emit(op,int(at)+0x140000000)
        assert ops[at]['bytes']==ops[at]['guardExpectedBytes']==op['bytes']==op['guardExpectedBytes']
        changed.append(at)
    assert changed==r['replacedUnsupportedInstructions']and str(0x1364ebb)in changed
    added=sorted(set(map(int,ops))-set(map(int,old['operations'])))
    assert added==r['onlyNewOperationRVAs']and m['groups']==m['prior']+[added]
    assert all(m['functions'][k]==v for k,v in m['oldFunctions'].items())
    for g in r['unchangedPriorGroups']:assert m['groupHashes'][g]==m['priorGroupHashes'][g]
    for g,items in enumerate(m['groups']):
        assert set(m['unitSections'][g])==set(items)
        for at,section in m['unitSections'][g].items():
            assert section==m['sections'][at]
            for target in re.findall(r'goto prepared_([0-9a-f]+);',section):assert int(target,16)in items
    for at in changed:
        body=m['sections'][int(at)]
        assert 'jn_prepared_instruction_guard' in body and 'jn_prepared_budget' in body
        assert body.index('jn_prepared_instruction_guard')<body.index('uint8_t unpacked_high')
    for at,body in m['oldSections'].items():
        if str(at)not in changed:assert m['sections'][at]==body
    assert 'if(!jn_prepared_finish_gate(cpu))return 0;continue;'in m['entry']
    assert 'JN_PREPARED_CONTROL' in m['entry']
    return dict(priorOperationsPreserved=len(old['operations'])-len(changed),supportedStopsReplaced=changed,
        appendedInstructions=len(added),priorScalarBodiesPreserved=len(m['oldFunctions']),
        unchangedPriorGroups=len(r['unchangedPriorGroups']),groups=len(m['groups']),
        guardsRuntimeAndBoundsPreserved=True,wholeProgramWindowsOracle=False)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    names=('Scripts/check_jsnow_unpack_high_preparation.py','Scripts/jsnow_unpack_high.py')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},checks=[],alteredEvidenceRejected=[],
        preparationReceiptSHA256=sha(FOLDER/'receipt.json'),originalGameExecuted=False,gameFrameProduced=False,phoneUsed=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    try:
        m=load_model();r['proof']=model(m)
        cases={
            'wrong-original-bytes':lambda x:x['new']['operations'][str(0x1364ebb)].update(bytes='909090'),
            'wrong-unpack-lanes':lambda x:x['new']['operations'][str(0x1364ebb)]['special'].__setitem__(1,'    memset(cpu->xmm[1],0,16);'),
            'old-operation':lambda x:x['new']['operations'][str(0x130c)].update(displacement=63),
            'original-assets':lambda x:x['new']['binaryAssets'].update({'PreparedImage.bin':'0'*64}),
            'extra-root':lambda x:x['new']['executionEntryRoots'].append(dict(rva=1)),
            'original-function':lambda x:x['functions'].__setitem__(next(iter(x['oldFunctions'])),'changed'),
            'extension-binding':lambda x:x['new']['offlineCompilerExtension'].update(sha256='0'*64),
            'guard-removed':lambda x:x['sections'].__setitem__(0x1364ebb,x['sections'][0x1364ebb].replace('jn_prepared_instruction_guard','wrong_guard')),
            'gate-denial-ignored':lambda x:x.update(entry=x['entry'].replace('if(!jn_prepared_finish_gate(cpu))return 0;continue;','if(!jn_prepared_finish_gate(cpu))return 1;continue;')),
            'scope-lie':lambda x:x['recipe'].update(liveByteGuardsRequired=False),
        }
        for label,mutate in cases.items():
            bad=copy.deepcopy(m);mutate(bad)
            try:model(bad)
            except(AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Changed preparation accepted: '+label)
        groups=m['groups'];owners={at:g for g,items in enumerate(groups)for at in items};order=sorted(owners)
        code=(BASE/'indirect-helper-qualified-v3/DispatchRouting.c').read_text()
        pattern=r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n'
        code,n=re.subn(pattern,'',code);assert n==134
        at=code.index('static const uint64_t targets[]=')
        code=code[:at]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n'for g in range(len(groups)))+code[at:]
        code,n=re.subn(r'static const uint64_t targets\[\]=\{[^}]+\};','static const uint64_t targets[]={'+','.join(str(at+0x140000000)+'ULL'for at in order)+'};',code);assert n==1
        code,n=re.subn(r'static const unsigned expected\[\]=\{[^}]+\};','static const unsigned expected[]={'+','.join(str(owners[at])for at in order)+'};',code);assert n==1
        assert code.count(r'\"groups\":134')==1;code=code.replace(r'\"groups\":134',r'\"groups\":'+str(len(groups)))
        fixture=out/'DispatchRouting.c';fixture.write_text(code)
        busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
        assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
        with lane.open('a')as f:f.write('\nJSNOW UNPCKHPS preparation sole qualification '+out.name+'\n')
        def run(command,label):
            result=subprocess.run(list(map(str,command)),cwd=ROOT,capture_output=True,text=True,timeout=180)
            (out/(label+'.stdout')).write_text(result.stdout);(out/(label+'.stderr')).write_text(result.stderr)
            result.check_returncode();return result.stdout
        for opt in('O1','O3'):
            binary=out/('routing-'+opt)
            run(['xcrun','clang','-std=c11','-'+opt,'-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                 '-fno-sanitize-recover=undefined','-I',ROOT/'jsnow/Windows',FOLDER/'prepared/PreparedEntry.c',fixture,'-o',binary],opt+'-build')
            result=json.loads(run([binary],opt+'-check'));assert result==dict(routeCases=len(order)+15,groups=len(groups),ownedStubsOnly=True)
            r['checks'].append(dict(optimization=opt,**result))
        guards=BASE/'virtual-memory-v4/guards';g=read(guards.parent/'receipt.json')
        assert sha(guards)==g['artifactSHA256']['guards'];r['coreGuardBinarySHA256']=sha(guards)
        r['coreGuards']=json.loads(run([guards],'core-guards'))
        r['status']='REACHED_UNPACK_HIGH_PREPARATION_WITH_GUARDS_ROUTES_AND_REJECTIONS_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW UNPCKHPS preparation DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],proof=r['proof'],checks=r['checks'],rejections=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()
