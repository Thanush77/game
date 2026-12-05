#!/usr/bin/env python3
"""Prove the narrowed search and execute every target/adjacent non-target route."""
import argparse
import bisect
import copy
import json
from pathlib import Path
import subprocess
import check_jsnow_constructor_batch_model as core

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
PARENT=BASE/'gta-remaining-initializers-code-v1'
FOLDER=BASE/'gta-hot-search-code-v1'


def model(m):
    old,new,r=m['old'],m['new'],m['recipe'];change=r['change']
    addresses=sorted(int(at)+0x140000000 for at in old['operations'])
    hi=old['nativeDispatchLayout']['outsideAppendedRangeFastPath']['maximum'];first=bisect.bisect_right(addresses,hi)
    line='        size_t low=0,high=jn_prepared_code_target_count;'
    expected=line+f'\n        if(cpu->ip>UINT64_C({hi}))low={first};'
    assert change==dict(old=line,new=expected,whenIPGreaterThan=hi,firstPossibleTargetIndex=first)
    assert 0<first<len(addresses) and all(a<=hi for a in addresses[:first]) and all(a>hi for a in addresses[first:])
    assert m['entry']==m['oldEntry'].replace(line,expected) and m['oldEntry'].count(line)==1
    assert m['program']==m['oldProgram'].replace(line,expected) and m['oldProgram'].count(line)==1
    reduced=copy.deepcopy(new);assert reduced['nativeDispatchLayout'].pop('hotSearchLowerBound')==dict(whenIPGreaterThan=hi,firstPossibleTargetIndex=first)
    reduced['generatedSourceSHA256']=old['generatedSourceSHA256'];reduced['translationUnits']['PreparedEntry.c']=old['translationUnits']['PreparedEntry.c']
    assert reduced==old
    assert m['groupHashes']==m['oldGroupHashes'] and len(m['groupHashes'])==117
    assert not any(r[k]for k in('activeCompilerChanged','runtimeChanged','instructionsChanged','originalGamePatched','executionBoundsChanged'))
    values=set(addresses);missing=sorted(({a+d for a in addresses for d in(-1,1)}|{0,2**64-1,hi-1,hi,hi+1})-values)
    for value in addresses+missing:
        assert bisect.bisect_left(addresses,value)==bisect.bisect_left(addresses,value,lo=first if value>hi else 0)
    return dict(universalExcludedRangeProof=True,allTargets=len(addresses),adjacentAndExtremeNonTargets=len(missing),
        removedImpossibleHotSearchEntries=first,remainingHotSearchEntries=len(addresses)-first,
        gatesAndInstructionBodiesUnchanged=True),missing


def load_model():
    oldr,r=read(PARENT/'receipt.json'),read(FOLDER/'receipt.json');core.verify_files(PARENT,oldr);core.verify_files(FOLDER,r)
    assert r['status']=='SAME_CAPTURED_INITIALIZERS_WITH_PROVEN_HOT_SEARCH_RANGE_PREPARED_NOT_EXECUTED'
    assert r['parentPreparationReceiptSHA256']==sha(PARENT/'receipt.json')
    q=BASE/'remaining-initializers-qualified-v1';qualified=read(q/'receipt.json');core.verify_files(q,qualified)
    assert r['parentQualificationSHA256']==sha(q/'receipt.json') and qualified['preparationReceiptSHA256']==sha(PARENT/'receipt.json')
    assert qualified['status']=='ORDERED_LIVE_INITIALIZERS_AND_345_PREFIX_AND_ALL_ROUTE_DISPATCH_QUALIFIED_NOT_GAME_EXECUTION'
    assert len(qualified['alteredEvidenceRejected'])==21
    for name,digest in qualified['nativeInputSHA256'].items():assert sha(ROOT/name)==digest
    old,new=read(PARENT/'prepared/manifest.json'),read(FOLDER/'prepared/manifest.json')
    assert oldr['manifestSHA256']==sha(PARENT/'prepared/manifest.json') and r['manifestSHA256']==sha(FOLDER/'prepared/manifest.json')
    return dict(old=old,new=new,recipe=r,entry=(FOLDER/'prepared/PreparedEntry.c').read_text(),
        oldEntry=(PARENT/'prepared/PreparedEntry.c').read_text(),program=(FOLDER/'prepared/PreparedProgram.c').read_text(),
        oldProgram=(PARENT/'prepared/PreparedProgram.c').read_text(),
        groupHashes=[sha(FOLDER/'prepared'/f'PreparedGroup-{g}.c')for g in range(117)],
        oldGroupHashes=[sha(PARENT/'prepared'/f'PreparedGroup-{g}.c')for g in range(117)])


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    r=dict(status='INCOMPLETE',sourceSHA256={'Scripts/check_jsnow_hot_search_range.py':sha(__file__)},checks=[],alteredEvidenceRejected=[],
        originalGameExecuted=False,ownedRoutingStubsOnly=True,phoneUsed=False,gameFrameProduced=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    try:
        m=load_model();proof,missing=model(m);r.update(proof=proof,preparationReceiptSHA256=sha(FOLDER/'receipt.json'))
        for label,mutate in {
            'first-hot-index-off-one':lambda x:x['recipe']['change'].update(firstPossibleTargetIndex=x['recipe']['change']['firstPossibleTargetIndex']+1),
            'threshold-changed':lambda x:x['recipe']['change'].update(whenIPGreaterThan=x['recipe']['change']['whenIPGreaterThan']+1),
            'unconditional-narrowing':lambda x:x.update(entry=x['entry'].replace('if(cpu->ip>UINT64_C','if(cpu->ip>=UINT64_C',1)),
            'gate-denial-hidden':lambda x:x.update(entry=x['entry'].replace('if(!jn_prepared_finish_gate(cpu))return 0;continue;','if(!jn_prepared_finish_gate(cpu))return 1;continue;')),
            'instruction-guard-changed':lambda x:x['new']['operations'][str(0x195b8b4)].update(guardExpectedBytes='90'*7),
            'group-code-changed':lambda x:x['groupHashes'].__setitem__(17,'0'*64),
            'original-image-changed':lambda x:x['new']['binaryAssets'].update({'PreparedImage.bin':'0'*64}),
            'execution-limit-changed':lambda x:x['new'].update(maximumStaticInstructions=65537),
        }.items():
            bad=copy.deepcopy(m);mutate(bad)
            try:model(bad)
            except (AssertionError,KeyError,ValueError):r['alteredEvidenceRejected'].append(label)
            else:raise AssertionError('Changed hot-search evidence accepted:'+label)
        template=BASE/'remaining-initializers-qualified-v1/DispatchRouting.c';code=template.read_text()
        at=code.index('int main(void)');code=code[:at]+'static const uint64_t missing_targets[]={'+','.join(str(v)+'ULL'for v in missing)+'};\n'+code[at:]
        at=code.index('printf("{\\"routeCases')
        extra=('chain=early=transfer=gate=0;done=1;\n'
            'for(unsigned i=0;i<sizeof(missing_targets)/sizeof(missing_targets[0]);i++){cpu.ip=missing_targets[i];visits=reason=0;'
            'assert(jn_prepared_execute(&cpu)==0&&reason==JN_PREPARED_CONTROL&&stop_target==missing_targets[i]&&!visits);cases++;}\n')
        code=code[:at]+extra+code[at:];fixture=out/'DispatchRouting.c';fixture.write_text(code)
        r.update(nativeInputSHA256={str(p.relative_to(ROOT)):sha(p)for p in(FOLDER/'prepared/PreparedEntry.c',ROOT/'jsnow/Windows/PreparedPE.h')},
            parentQualificationSHA256=sha(BASE/'remaining-initializers-qualified-v1/receipt.json'))
        busy={'clang','clang++','ld','make','xcodebuild','owned-startup'}
        assert not any(Path(row.strip()).name in busy for row in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
        with lane.open('a')as f:f.write('\nJSNOW HOT SEARCH RANGE sole routing qualification lane '+out.name+'\n')
        for opt in('O1','O3'):
            binary=out/('routing-'+opt);cmd=['xcrun','clang','-std=c11','-'+opt,'-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-Wall','-Wextra','-Werror',
                '-I',str(ROOT/'jsnow/Windows'),str(FOLDER/'prepared/PreparedEntry.c'),str(fixture),'-o',str(binary)]
            with(out/(opt+'-build.stdout')).open('w')as so,(out/(opt+'-build.stderr')).open('w')as se:subprocess.run(cmd,stdout=so,stderr=se,check=True,timeout=180)
            with(out/(opt+'.stdout')).open('w')as so,(out/(opt+'.stderr')).open('w')as se:subprocess.run([binary],stdout=so,stderr=se,check=True,timeout=60)
            result=read(out/(opt+'.stdout'));assert result==dict(routeCases=58443+len(missing),groups=117,ownedStubsOnly=True)
            r['checks'].append(dict(optimization=opt,result=result,command=cmd))
        r['status']='SAME_TARGETS_GUARDS_GATES_AND_PROVEN_HOT_SEARCH_RANGE_QUALIFIED_NOT_GAME_EXECUTION'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'checker-source.py').write_bytes(Path(__file__).read_bytes())
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW HOT SEARCH RANGE DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k]for k in('status','proof','checks','alteredEvidenceRejected')}))


if __name__=='__main__':main()
