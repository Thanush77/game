#!/usr/bin/env python3
"""Qualify the actual nine-byte accessor,338 records and unchanged prior groups."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess
from compare_jsnow_pool_accessor_progress import ROOT,BASE,read,sha,load_inputs,preparation_model,compare


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(parents=True,exist_ok=False)
    names=('Scripts/check_jsnow_pool_accessor.py','Scripts/compare_jsnow_pool_accessor_progress.py','Scripts/prepare_jsnow_pool_accessor.py')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},alteredEvidenceRejected=[],checks=[],
        originalGameExecuted=False,ownedRoutingStubsOnly=True,positiveComparisonSynthetic=True,phoneUsed=False,gameFrameProduced=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    try:
        inputs=load_inputs();e=inputs['evidence'];m=e['model'];r.update(preparationReceiptSHA256=e['recipeSHA256'],captureReceiptSHA256=e['beforeSHA256'],proof=e['proof'])
        def reject(label,call):
            try:call()
            except(AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Corrupt pool-accessor evidence accepted:'+label)
        for label,mutate in {
            'actualCaptureByteChanged':lambda x:x['added'][0].update(hex='90'+x['added'][0]['hex'][2:]),
            'duplicateCaptureOmitted':lambda x:x['added'].pop(),
            'originalAssetChanged':lambda x:x['new']['binaryAssets'].update({'PreparedImage.bin':'0'*64}),
            'supportedOldInstructionChanged':lambda x:x['new']['operations'][str(0x130c)].update(displacement=63),
            'allocatorGuardChanged':lambda x:x['new']['operations'][str(0x12e1efc)].update(guardExpectedBytes='90'*3),
            'oldScalarBodyChanged':lambda x:x['newFunctions'].__setitem__(next(iter(x['oldFunctions'])),'changed'),
            'compiledScalarChanged':lambda x:x['unitFunctions'].__setitem__(next(iter(x['newFunctions'])),'changed'),
            'hotGroupChanged':lambda x:x['newGroupHashes'].__setitem__(17,'0'*64),
            'oldGroupsChanged':lambda x:x['recipe'].update(unchangedPriorGroups=[]),
            'fastLookupBiasWrong':lambda x:x.update(entry=x['entry'].replace(f"group=(low-{x['new']['nativeDispatchLayout']['outsideAppendedRangeFastPath']['appendedCount']})/512",'group=(low-0)/512')),
            'globalGateFailureHidden':lambda x:x.update(entry=x['entry'].replace('if(!jn_prepared_finish_gate(cpu))return 0;continue;','if(!jn_prepared_finish_gate(cpu))return 1;continue;')),
            'oldCompiledSectionChanged':lambda x:x.update(program=x['program'].replace('prepared_130c: {','prepared_130c: {\n cpu->ip=0;',1)),
        }.items():
            bad=copy.deepcopy(m);mutate(bad);reject(label,lambda:preparation_model(bad))
        good=copy.deepcopy(e['before']);good.update(previousStartupReceiptSHA256=e['beforeSHA256'],preparedReceiptSHA256=e['recipeSHA256'],
            manifestSHA256=e['manifestSHA256'],poolAccessorQualificationSHA256=inputs['checksSHA256'],
            onlyMissingPlaceholderReplaced=e['recipe']['replacedLiveCoverageStops'],onlyNewEntryRootsAdded=e['recipe']['onlyNewEntryRootsAdded'],
            capturedCodeWindowsUnchanged=False,priorSupportedOperationsIdentical=True)
        good['result']['nativeInstructions']+=1;good['result']['sliceSamples'][-1]['instructions']+=1
        r['syntheticPositiveComparisonNotExecution']=compare(inputs,good,e['manifest'],inputs['expectedHarness'])
        for label,mutate in {
            'wrongQualification':lambda x:x.update(poolAccessorQualificationSHA256='0'*64),
            'record338Changed':lambda x:x['result']['apiTrace'][337]['arguments'].__setitem__(0,'0x0'),
            'record338Unhandled':lambda x:x['result']['apiTrace'][337].update(handled=0),
            'coverageChangeHidden':lambda x:x.update(capturedCodeWindowsUnchanged=True),
            'entryRootHidden':lambda x:x.update(onlyNewEntryRootsAdded=[]),
            'runtimeSourceChanged':lambda x:x['compiledRuntimeSourceSHA256'].update({'jsnow/Windows/PreparedWin32.c':'0'*64}),
            'originalInstructionsSkipped':lambda x:x.update(originalGuestInstructionsSkipped=1),
            'nativeCeilingRaised':lambda x:x.update(instructionCeiling=x['instructionCeiling']+1),
        }.items():
            bad=copy.deepcopy(good);mutate(bad);reject(label,lambda:compare(inputs,bad,e['manifest'],inputs['expectedHarness']))
        groups=m['groups'];owners={at:g for g,items in enumerate(groups)for at in items};order=sorted(owners);n=len(groups)
        template=BASE/'stable-indexed-layout-qualified-v2/DispatchRouting.c';code=template.read_text()
        pattern=r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n'
        assert len(re.findall(pattern,code))==21
        code=re.sub(pattern,'',code);at=code.index('static const uint64_t targets[]=')
        code=code[:at]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n'for g in range(n))+code[at:]
        code,count=re.subn(r'static const uint64_t targets\[\]=\{[^}]+\};','static const uint64_t targets[]={'+','.join(str(at+0x140000000)+'ULL'for at in order)+'};',code);assert count==1
        code,count=re.subn(r'static const unsigned expected\[\]=\{[^}]+\};','static const unsigned expected[]={'+','.join(str(owners[at])for at in order)+'};',code);assert count==1
        old=r'\"groups\":21';assert code.count(old)==1;code=code.replace(old,r'\"groups\":'+str(n))
        fixture=out/'DispatchRouting.c';fixture.write_text(code);prepared=BASE/'gta-pool-accessor-code-v1/prepared'
        r['routingFixtureTemplateSHA256']=sha(template);r['nativeInputSHA256']={str(p.relative_to(ROOT)):sha(p)for p in(prepared/'PreparedEntry.c',ROOT/'jsnow/Windows/PreparedPE.h')}
        busy={'clang','clang++','ld','make','xcodebuild','owned-startup'}
        assert not any(Path(row.strip()).name in busy for row in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
        with lane.open('a')as f:f.write('\nJSNOW POOL ACCESSOR sole routing qualification lane '+out.name+'\n')
        for opt in('O1','O3'):
            binary=out/('routing-'+opt);command=['xcrun','clang','-std=c11','-'+opt,'-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-Wall','-Wextra','-Werror',
                '-I',str(ROOT/'jsnow/Windows'),str(prepared/'PreparedEntry.c'),str(fixture),'-o',str(binary)]
            with(out/(opt+'-build.stdout')).open('w')as so,(out/(opt+'-build.stderr')).open('w')as se:subprocess.run(command,stdout=so,stderr=se,check=True,timeout=180)
            with(out/(opt+'.stdout')).open('w')as so,(out/(opt+'.stderr')).open('w')as se:subprocess.run([binary],stdout=so,stderr=se,check=True,timeout=30)
            result=read(out/(opt+'.stdout'));assert result==dict(routeCases=len(order)+15,groups=n,ownedStubsOnly=True)
            r['checks'].append(dict(optimization=opt,result=result,command=command))
        r['status']='LIVE_POOL_ACCESSOR_AND_338_PREFIX_AND_ALL_ROUTE_DISPATCH_QUALIFIED_NOT_GAME_EXECUTION'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW POOL ACCESSOR DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=r['checks'],rejections=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()
