#!/usr/bin/env python3
"""Qualify the diagnosed observation extension against real-core slice state."""
import argparse
import json
from pathlib import Path
import subprocess
import check_jsnow_constructor_batch_model as core
from jsnow_initializer_followup_policy import ROOT,BASE,BUILD,PRIOR,read,sha,header,harness


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    out=parser.parse_args().output.resolve();out.relative_to(BASE)
    prior=read(PRIOR/'receipt.json');core.verify_files(PRIOR,prior)
    proof_path=BASE/'initializer-iterator-budget-v1/analysis.json';proof=read(proof_path)
    assert proof['status']=='ACTUAL_SUPPORTED_NESTED_ITERATOR_STATE_AND_REMAINING_FIXED_WORK_EXPLAIN_DIAGNOSTIC_BUDGET_NOT_GAMEPLAY'
    for name,digest in proof['evidenceSHA256'].items():assert sha(ROOT/name)==digest
    for name,digest in proof['sourceSHA256'].items():assert sha(ROOT/name)==digest
    assert proof['actualStateProof']['remainingInstructionsThroughRegistrationHandoff']==415131
    assert proof['proposal']['proposedPostAnchorUnits']==4000000 and len(proof['corruptedEvidenceRejected'])==21
    old_header=(BUILD/'sources/Tests/PreparedStartupRngWindow.h').read_text()
    old_harness=(PRIOR/'OwnedStartupConsumer.c').read_text()
    assert sha(PRIOR/'OwnedStartupConsumer.c')==prior['harnessSHA256']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir(exist_ok=False)
    names=('Scripts/jsnow_initializer_followup_policy.py','Scripts/check_jsnow_initializer_followup_policy.py',
           'Tests/PreparedStartupStagesChecks.c')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},
        previousStartupReceiptSHA256=sha(PRIOR/'receipt.json'),justificationSHA256=sha(proof_path),
        commands=[],checks=[],globalCeilingAndDeadlinesUnchanged=True,
        compiledGameCodeChanged=False,runtimeChanged=False,gameExecuted=False,phoneUsed=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(command,label):
        command=list(map(str,command));r['commands'].append(command)
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=180)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW INITIALIZER FOLLOWUP POLICY sole qualification lane '+out.name+'\n')
    try:
        for folder in ('jsnow/Windows','Tests'):
            for p in (BUILD/'sources'/folder).glob('Prepared*'):
                if p.is_file():
                    dest=out/'sources'/folder/p.name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes())
        stage=out/'sources/Tests/PreparedStartupRngWindow.h';stage.write_text(header(old_header))
        hp=out/'OwnedStartupConsumer.c';hp.write_text(harness(old_harness))
        r.update(candidateHarnessSHA256=sha(hp),candidateStageHeaderSHA256=sha(stage),
            originalHarnessSHA256=sha(PRIOR/'OwnedStartupConsumer.c'),originalStageHeaderSHA256=sha(BUILD/'sources/Tests/PreparedStartupRngWindow.h'),
            candidateHarnessDiff='one argv maximum literal: 2000000 to4000000',
            oldOneMillionCheckpointRetained=True,oldTwoMillionBoundaryRetainedAsCheckpoint=True)
        assert hp.read_text().replace('value>4000000','value>2000000')==old_harness
        test=(ROOT/'Tests/PreparedStartupStagesChecks.c').read_text()
        test=test.replace('#include "PreparedStartupStages.h"','#include "PreparedStartupRngWindow.h"')
        test=test.replace('mode<4','mode<5').replace('unsigned followup=mode==1 ? 5:100;','unsigned followup=mode==4 ? 4000000:mode==1 ? 5:100;')
        test=test.replace('jn_startup_stages_quota(&stages,units,quota)','jn_rng_window_quota(&stages,units,quota)')
        test=test.replace('100,1000001','100,4000001')
        at=test.index('    printf("{')
        extra='''    assert(jn_startup_stages_begin(&s,prefix,anchor,18000000000ULL,4000000));
    s.anchor_hit=1;s.anchor_units=100;JNStartupStages saved=s;
    for(unsigned n=1;n<=2;n++) {
        assert(jn_rng_window_quota(&s,100+n*1000000-3,1024)==3);
        assert(jn_rng_window_checkpoint(&s,100+n*1000000));
        assert(!jn_rng_window_checkpoint(&s,100+n*1000000-1));
        assert(!jn_rng_window_checkpoint(&s,100+n*1000000+1));
        assert(jn_rng_window_quota(&s,100+n*1000000,1024)==1024);
    }
    assert(jn_rng_window_quota(&s,100+3999997,1024)==3);
    assert(!jn_rng_window_quota(&s,100+4000000,1024));
    assert(!jn_rng_window_quota(&s,99,1024));
    assert(!jn_rng_window_quota(&s,100,0));
    assert(!jn_rng_window_quota(&s,100,JN_PREPARED_MAX_SLICE+1));
    assert(!memcmp(&saved,&s,sizeof(s)));
    for(unsigned limit=1;limit<=4000000;limit=limit==1 ? 2000000:4000000) {
        assert(jn_startup_stages_begin(&s,prefix,anchor,18000000000ULL,limit));
        s.anchor_hit=1;s.anchor_units=100;
        assert(!jn_rng_window_quota(&s,100+limit,1024));
        if(limit==4000000)break;
    }
'''
        test=test[:at]+extra+test[at:]
        tp=out/'sources/Tests/InitializerFollowupChecks.c';tp.write_text(test)
        fixture=BASE/'rng-window-qualified-v1';fr=read(fixture/'receipt.json');core.verify_files(fixture,fr)
        fm=read(fixture/'prepared/manifest.json')
        units=[fixture/'prepared'/n for n in fm['translationUnits']]or[fixture/'prepared/PreparedProgram.c']
        for n in ('jsnow/Windows/PreparedPE.c','jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedAddressSpace.h'):
            assert sha(out/'sources'/n)==prior['compiledRuntimeSourceSHA256'][n]
        for level in ('O1','O3'):
            flags=['-std=c11','-'+level,'-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all',
                '-I',out/'sources/jsnow/Windows','-I',out/'sources/Tests']
            objects=[]
            for i,unit in enumerate(units):
                obj=out/f'{level}-{i}.o';run(['xcrun','clang',*flags,'-Djn_prepared_budget=jn_staged_fixture_budget','-c',unit,'-o',obj],f'{level}-unit-{i}');objects.append(obj)
            binary=out/('stages-'+level)
            run(['xcrun','clang',*flags,tp,*objects,out/'sources/jsnow/Windows/PreparedPE.c',out/'sources/Tests/PreparedStartupObserverExpanded.c','-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'));assert result['ownedPreparedPECases']==10
            assert all(v is True for k,v in result.items()if k not in ('ownedPreparedPECases','gameExecuted'))and result['gameExecuted']is False
            r['checks'].append(dict(optimization=level,result=result,realFrozenCore=True,oneAndTwoMillionCheckpoints=True,
                exactFourMillionEnd=True,rejectsLargerPolicy=True))
        r['status']='MEASURED_INITIALIZER_FOUR_MILLION_OBSERVATION_POLICY_WITH_PRIOR_CHECKPOINTS_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW INITIALIZER FOLLOWUP POLICY DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=r['checks'])))


if __name__=='__main__':main()
