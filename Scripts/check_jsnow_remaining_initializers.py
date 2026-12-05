#!/usr/bin/env python3
"""Qualify the captured batch, rejected evidence,345-record prefix and routing."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess

from compare_jsnow_remaining_initializers_progress import ROOT,BASE,read,sha,FOLDER,load_inputs,preparation_model,compare


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    names=('Scripts/check_jsnow_remaining_initializers.py','Scripts/compare_jsnow_remaining_initializers_progress.py',
        'Scripts/prepare_jsnow_remaining_initializers.py')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},alteredEvidenceRejected=[],checks=[],
        originalGameExecuted=False,ownedRoutingStubsOnly=True,positiveComparisonSynthetic=True,phoneUsed=False,gameFrameProduced=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    try:
        inputs=load_inputs();e=inputs['evidence'];m=e['model']
        r.update(preparationReceiptSHA256=e['recipeSHA256'],captureReceiptSHA256=e['beforeSHA256'],proof=e['proof'])
        def reject(label,call):
            try:call()
            except (AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Corrupt initializer evidence accepted:'+label)
        for label,mutate in {
            'root-reordered':lambda x:x['roots'].__setitem__(138,x['roots'][139]),
            'table-target-changed':lambda x:x['plan']['table'][0].update(target='0x14195b8b5'),
            'new-byte-guard-changed':lambda x:x['new']['operations'][str(0x195b8b4)].update(guardExpectedBytes='90'*7),
            'supported-old-op-changed':lambda x:x['new']['operations'][str(0x130c)].update(displacement=63),
            'original-image-changed':lambda x:x['new']['binaryAssets'].update({'PreparedImage.bin':'0'*64}),
            'prior-scalar-changed':lambda x:x['newFunctions'].__setitem__(next(iter(x['oldFunctions'])),'changed'),
            'compiled-scalar-changed':lambda x:x['unitFunctions'].__setitem__(next(iter(x['newFunctions'])),'changed'),
            'hot-group-changed':lambda x:x['newGroupHashes'].__setitem__(18,'0'*64),
            'guard-failure-hidden':lambda x:x.update(entry=x['entry'].replace('if(!jn_prepared_finish_gate(cpu))return 0;continue;','if(!jn_prepared_finish_gate(cpu))return 1;continue;')),
            'fast-lookup-bias-wrong':lambda x:x.update(entry=x['entry'].replace(f"group=(low-{x['new']['nativeDispatchLayout']['outsideAppendedRangeFastPath']['appendedCount']})/512",'group=(low-0)/512')),
            'old-compiled-section-changed':lambda x:x.update(program=x['program'].replace('prepared_130c: {','prepared_130c: {\n cpu->ip=0;',1)),
            'static-instruction-limit-raised':lambda x:x['new'].update(maximumStaticInstructions=65537),
        }.items():
            bad=copy.deepcopy(m);mutate(bad);reject(label,lambda:preparation_model(bad))
        good=copy.deepcopy(e['before']);good.update(previousStartupReceiptSHA256=e['beforeSHA256'],preparedReceiptSHA256=e['recipeSHA256'],
            manifestSHA256=e['manifestSHA256'],remainingInitializersQualificationSHA256=inputs['checksSHA256'],onlyMissingPlaceholderReplaced=[],
            onlyNewEntryRootsAdded=e['recipe']['onlyNewEntryRootsAdded'],capturedCodeWindowsUnchanged=False,
            priorSupportedOperationsIdentical=e['recipe']['priorSupportedOperationsIdentical'])
        good['result']['nativeInstructions']+=1;good['result']['sliceSamples'][-1]['instructions']+=1
        r['syntheticPositiveComparisonNotExecution']=compare(inputs,good,e['manifest'],inputs['expectedHarness'])
        for label,mutate in {
            'wrong-qualification':lambda x:x.update(remainingInitializersQualificationSHA256='0'*64),
            'record339-changed':lambda x:x['result']['apiTrace'][338]['arguments'].__setitem__(0,'0x0'),
            'record345-unhandled':lambda x:x['result']['apiTrace'][344].update(handled=0),
            'record344-encoding-changed':lambda x:x['result']['apiTrace'][343].update(raxAfter='0x0'),
            'entry-roots-hidden':lambda x:x.update(onlyNewEntryRootsAdded=[]),
            'runtime-changed':lambda x:x['compiledRuntimeSourceSHA256'].update({'jsnow/Windows/PreparedWin32.c':'0'*64}),
            'original-instructions-skipped':lambda x:x.update(originalGuestInstructionsSkipped=1),
            'native-ceiling-raised':lambda x:x.update(instructionCeiling=x['instructionCeiling']+1),
            'native-deadline-raised':lambda x:x.update(processDeadlineSeconds=x['processDeadlineSeconds']+1),
        }.items():
            bad=copy.deepcopy(good);mutate(bad);reject(label,lambda:compare(inputs,bad,e['manifest'],inputs['expectedHarness']))
        groups=m['groups'];owners={at:g for g,items in enumerate(groups)for at in items};order=sorted(owners);n=len(groups)
        template=BASE/'stable-indexed-layout-qualified-v2/DispatchRouting.c';code=template.read_text()
        pattern=r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n'
        assert len(re.findall(pattern,code))==21;code=re.sub(pattern,'',code)
        at=code.index('static const uint64_t targets[]=')
        code=code[:at]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n'for g in range(n))+code[at:]
        code,count=re.subn(r'static const uint64_t targets\[\]=\{[^}]+\};','static const uint64_t targets[]={'+','.join(str(at+0x140000000)+'ULL'for at in order)+'};',code);assert count==1
        code,count=re.subn(r'static const unsigned expected\[\]=\{[^}]+\};','static const unsigned expected[]={'+','.join(str(owners[at])for at in order)+'};',code);assert count==1
        assert code.count(r'\"groups\":21')==1;code=code.replace(r'\"groups\":21',r'\"groups\":'+str(n))
        fixture=out/'DispatchRouting.c';fixture.write_text(code)
        r.update(routingFixtureTemplateSHA256=sha(template),nativeInputSHA256={str(p.relative_to(ROOT)):sha(p)for p in(FOLDER/'prepared/PreparedEntry.c',ROOT/'jsnow/Windows/PreparedPE.h')})
        busy={'clang','clang++','ld','make','xcodebuild','owned-startup'}
        assert not any(Path(row.strip()).name in busy for row in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
        with lane.open('a')as f:f.write('\nJSNOW REMAINING INITIALIZERS sole routing qualification lane '+out.name+'\n')
        for opt in('O1','O3'):
            binary=out/('routing-'+opt)
            command=['xcrun','clang','-std=c11','-'+opt,'-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-Wall','-Wextra','-Werror',
                '-I',str(ROOT/'jsnow/Windows'),str(FOLDER/'prepared/PreparedEntry.c'),str(fixture),'-o',str(binary)]
            with(out/(opt+'-build.stdout')).open('w')as so,(out/(opt+'-build.stderr')).open('w')as se:subprocess.run(command,stdout=so,stderr=se,check=True,timeout=180)
            with(out/(opt+'.stdout')).open('w')as so,(out/(opt+'.stderr')).open('w')as se:subprocess.run([binary],stdout=so,stderr=se,check=True,timeout=30)
            result=read(out/(opt+'.stdout'));assert result==dict(routeCases=len(order)+15,groups=n,ownedStubsOnly=True)
            r['checks'].append(dict(optimization=opt,result=result,command=command))
        r['status']='ORDERED_LIVE_INITIALIZERS_AND_345_PREFIX_AND_ALL_ROUTE_DISPATCH_QUALIFIED_NOT_GAME_EXECUTION'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW REMAINING INITIALIZERS DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=r['checks'],rejections=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()
