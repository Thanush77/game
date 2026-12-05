#!/usr/bin/env python3
"""Check unchanged instruction bodies and actual dispatcher with owned stubs."""
import argparse
import copy
import json
from pathlib import Path
import subprocess
from compare_jsnow_stable_indexed_progress import ROOT,BASE,read,sha,load_inputs,model_check,compare


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--reuse-routing',type=Path);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(parents=True,exist_ok=False)
    names=('Scripts/check_jsnow_stable_indexed_layout.py','Scripts/compare_jsnow_stable_indexed_progress.py','Scripts/prepare_jsnow_stable_indexed_layout.py')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},checks=[],alteredEvidenceRejected=[],
        originalGameExecuted=False,ownedStubGroupsDoNotExecuteGameInstructions=True,phoneUsed=False,gameFrameProduced=False,
        priorFailedQualificationSHA256=sha(BASE/'stable-indexed-layout-qualified-v1/receipt.json'))
    lane=ROOT/'Reports/local/wine-pipeline.log'
    try:
        inputs=load_inputs();e=inputs['evidence'];m=e['model'];r.update(preparationReceiptSHA256=e['recipeSHA256'],proof=e['proof'])
        def reject(label,call):
            try:call()
            except(AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Corrupt layout accepted:'+label)
        for label,mutate in {
            'duplicateMember':lambda x:x['layout']['groups'][-1].append(x['layout']['groups'][0][0]),
            'oldGroupMoved':lambda x:x['layout']['groups'][0].reverse(),
            'priorGroupChanged':lambda x:x['groupSHA256'].__setitem__('17','0'*64),
            'scalarChanged':lambda x:x['functions'].__setitem__(next(iter(x['functions'])),'changed'),
            'compiledScalarChanged':lambda x:x['unitFunctions'].__setitem__(next(iter(x['unitFunctions'])),'changed'),
            'routeMapChanged':lambda x:x.update(entry=x['entry'].replace('jn_prepared_target_groups[]={0,','jn_prepared_target_groups[]={1,',1)),
            'oldRoutingRestored':lambda x:x.update(entry=x['entry'].replace('switch(jn_prepared_target_groups[low])','switch(low/512)')),
            'groupSourceChanged':lambda x:x['unitTexts'].__setitem__(20,x['unitTexts'][20].replace('jn_prepared_budget(cpu,1)','jn_prepared_budget(cpu,2)',1)),
        }.items():
            bad=copy.deepcopy(m);mutate(bad);reject(label,lambda:model_check(bad))
        good=copy.deepcopy(e['before']);good.update(preparedReceiptSHA256=e['recipeSHA256'],manifestSHA256=e['manifestSHA256'],
            previousStartupReceiptSHA256=e['beforeSHA256'],stableDispatchQualificationSHA256=inputs['checksSHA256'],
            indexedVtableQualificationSHA256=inputs['parent']['checksSHA256'],dispatchLayoutChanged=True,
            runtimeCSourcesUnchanged=True,preparedDispatchUnchanged=False,onlyNewEntryRootsAdded=inputs['addedRoots'],
            compilerUnchanged=False,activeCompilerUnchanged=True,candidateCompilerLayoutChanged=True)
        good['result']['nativeInstructions']+=1;good['result']['sliceSamples'][-1]['instructions']+=1
        r['positiveComparisonSyntheticNotNewExecution']=compare(inputs,good,e['manifest'],inputs['expectedHarness'])
        for label,mutate in {
            'wrongQualification':lambda x:x.update(stableDispatchQualificationSHA256='0'*64),
            'layoutChangeHidden':lambda x:x.update(dispatchLayoutChanged=False),
            'wrongManifest':lambda x:x.update(manifestSHA256='0'*64),
            'instructionsSkipped':lambda x:x.update(originalGuestInstructionsSkipped=1),
            'priorRecord336Changed':lambda x:x['result']['apiTrace'][335].update(raxAfter='0x0'),
            'compilerLayoutChangeHidden':lambda x:x.update(compilerUnchanged=True),
            'activeCompilerChanged':lambda x:x.update(activeCompilerUnchanged=False),
        }.items():
            bad=copy.deepcopy(good);mutate(bad);reject(label,lambda:compare(inputs,bad,e['manifest'],inputs['expectedHarness']))
        # Compile the actual generated global executor. Group stubs check only
        # routing/return protocol; they never stand in for GTA instruction tests.
        groups=m['layout']['groups'];owners={a:g for g,items in enumerate(groups)for a in items};order=sorted(owners)
        code='''#include "PreparedPE.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
const uint8_t jn_prepared_original[1]={0},jn_prepared_image[1]={0};
static unsigned wanted,visits,chain,early,transfer,gate,done=1,reason;
static uint64_t next_target,stop_target;
int jn_prepared_has_exited(JNPreparedCPU *cpu){(void)cpu;return early;}
int jn_prepared_dispatch_transfer(JNPreparedCPU *cpu){(void)cpu;return transfer;}
int jn_prepared_finish_gate(JNPreparedCPU *cpu){if(!gate)return 0;cpu->ip=next_target;return 1;}
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned why,uint64_t target){(void)cpu;reason=why;stop_target=target;return 0;}
static int group(JNPreparedCPU *cpu,unsigned id){assert(id==wanted);visits++;if(chain&&visits==1){cpu->ip=next_target;wanted=20;return 2;}return (int)done;}
'''
        code+='\n'.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}'for g in range(len(groups)))+'\n'
        code+='static const uint64_t targets[]={'+','.join(str(a+0x140000000)+'ULL'for a in order)+'};\n'
        code+='static const unsigned expected[]={'+','.join(str(owners[a])for a in order)+'};\n'
        code+='''int main(void){JNPreparedCPU cpu;memset(&cpu,0,sizeof(cpu));unsigned cases=0;
for(unsigned i=0;i<sizeof(targets)/sizeof(targets[0]);i++){cpu.ip=targets[i];wanted=expected[i];visits=0;assert(jn_prepared_execute(&cpu)==1&&visits==1);cases++;}
uint64_t invalid[]={0,UINT64_MAX,0x140000001ULL};
for(unsigned i=0;i<3;i++){cpu.ip=invalid[i];reason=0;visits=0;assert(jn_prepared_execute(&cpu)==0&&reason==JN_PREPARED_CONTROL&&stop_target==invalid[i]&&!visits);cases++;}
for(unsigned i=0;i<4;i++){cpu.ip=0x7ffd00000000ULL+(uint64_t)i*8;visits=0;gate=0;assert(jn_prepared_execute(&cpu)==0&&!visits);cases++;gate=1;next_target=targets[0];wanted=expected[0];assert(jn_prepared_execute(&cpu)==1&&visits==1);cases++;}
cpu.ip=targets[0];early=1;visits=0;assert(jn_prepared_execute(&cpu)==1&&!visits);early=0;cases++;
transfer=1;assert(jn_prepared_execute(&cpu)==2&&!visits);transfer=0;cases++;
done=0;assert(jn_prepared_execute(&cpu)==0&&visits==1);done=1;cases++;
cpu.ip=targets[0];wanted=expected[0];visits=0;chain=1;next_target=0;
for(unsigned i=0;i<sizeof(targets)/sizeof(targets[0]);i++)if(expected[i]==20){next_target=targets[i];break;}
assert(next_target&&jn_prepared_execute(&cpu)==1&&visits==2);cases++;
printf("{\\"routeCases\\":%u,\\"groups\\":21,\\"ownedStubsOnly\\":true}\\n",cases);return 0;}
'''
        fixture=out/'DispatchRouting.c';fixture.write_text(code)
        prepared=BASE/'gta-indexed-vtable-stable-code-v1/prepared'
        if a.reuse_routing:
            prior_folder=a.reuse_routing.resolve();prior_folder.relative_to(BASE);prior=read(prior_folder/'receipt.json')
            assert prior['status']=='STABLE_DISPATCH_SOURCE_AND_ALL_TARGET_ROUTING_QUALIFIED_NOT_GAME_EXECUTION'
            assert prior['preparationReceiptSHA256']==e['recipeSHA256']and sha(fixture)==sha(prior_folder/'DispatchRouting.c')
            for name,digest in prior['artifactSHA256'].items():assert sha(prior_folder/name)==digest
            for name,digest in prior['sourceSHA256'].items():assert sha(prior_folder/'sources'/name)==digest
            assert sha(ROOT/'jsnow/Windows/PreparedPE.h')==inputs['checks']['sourceSHA256']['jsnow/Windows/PreparedPE.h']
            r['checks']=prior['checks'];r['nativeRoutingQualificationReused']=dict(receiptSHA256=sha(prior_folder/'receipt.json'),
                preparedSourceAndOwnedFixtureUnchanged=True,headerSHA256=sha(ROOT/'jsnow/Windows/PreparedPE.h'),nativeChecksRerun=False)
            r['status']='STABLE_DISPATCH_SOURCE_AND_ALL_TARGET_ROUTING_QUALIFIED_NOT_GAME_EXECUTION'
            return
        busy={'clang','clang++','ld','xcodebuild','make','owned-startup'}
        assert not any(Path(row.strip()).name in busy for row in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
        with lane.open('a')as f:f.write('\nJSNOW STABLE INDEXED DISPATCH sole routing qualification lane '+out.name+'\n')
        for opt in('O1','O3'):
            binary=out/('routing-'+opt)
            command=['xcrun','clang','-std=c11','-'+opt,'-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-Wall','-Wextra','-Werror',
                '-I',str(ROOT/'jsnow/Windows'),str(prepared/'PreparedEntry.c'),str(fixture),'-o',str(binary)]
            with(out/(opt+'-build.stdout')).open('w')as so,(out/(opt+'-build.stderr')).open('w')as se:subprocess.run(command,stdout=so,stderr=se,check=True,timeout=180)
            with(out/(opt+'.stdout')).open('w')as so,(out/(opt+'.stderr')).open('w')as se:subprocess.run([binary],stdout=so,stderr=se,check=True,timeout=30)
            result=read(out/(opt+'.stdout'));assert result==dict(routeCases=len(order)+15,groups=21,ownedStubsOnly=True)
            r['checks'].append(dict(optimization=opt,result=result,command=command))
        r['status']='STABLE_DISPATCH_SOURCE_AND_ALL_TARGET_ROUTING_QUALIFIED_NOT_GAME_EXECUTION'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW STABLE INDEXED DISPATCH DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=r['checks'],rejections=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()
