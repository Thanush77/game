#!/usr/bin/env python3
"""Qualify the measured two-million-unit window and retain the old checkpoint."""
import argparse
import copy
import json
from pathlib import Path
import subprocess
import sys
import jsnow_rng_window_evidence as evidence

ROOT,BASE,read,sha=evidence.ROOT,evidence.BASE,evidence.read,evidence.sha


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    names={'Scripts/check_jsnow_rng_window.py','Scripts/jsnow_rng_window_evidence.py',
        'Tests/PreparedStartupStages.h','Tests/PreparedStartupStagesChecks.c',
        'Tests/PreparedStartupObserverExpanded.c','Tests/PreparedStartupObserverExpanded.h'}
    names|={str(p.relative_to(ROOT))for p in(ROOT/'jsnow/Windows').glob('Prepared*')if p.is_file()}
    names|={str(p.relative_to(ROOT))for p in(ROOT/'jsnow/Compiler').glob('*.py')}
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},
        checks=[],commands=[],alteredEvidenceRejected=[],originalGameExecuted=False,phoneUsed=False,
        gameFrameProduced=False,globalNativeAndWallLimitsChanged=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    busy={'clang','clang++','ld','make','cmake','xcodebuild','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())

    def run(command,label):
        command=list(map(str,command));r['commands'].append(command)
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=180)
        return(out/(label+'.stdout')).read_text()

    with lane.open('a')as f:f.write('\nJSNOW RNG WINDOW sole qualification lane '+out.name+'\n')
    try:
        data=evidence.load_data();r['partialStateProof']=evidence.model(data)
        r['captureReceiptSHA256']=sha(evidence.CAPTURE/'receipt.json')
        for label,mutate in {
            'wrong-word-count':lambda x:x['receipt']['result']['sliceSamples'][-1]['registers'].__setitem__(7,'0x1'),
            'wrong-combined-word':lambda x:x['receipt']['result']['sliceSamples'][-1]['registers'].__setitem__(0,'0x0'),
            'wrong-low-half':lambda x:x['receipt']['result']['sliceSamples'][-1]['registers'].__setitem__(1,'0x0'),
            'wrong-output-pointer':lambda x:x['receipt']['result']['sliceSamples'][-1]['registers'].__setitem__(6,'0x0'),
            'wrong-fls-slot':lambda x:x['receipt']['result']['apiTrace'][990]['arguments'].__setitem__(0,'0x2'),
            'wrong-fls-result':lambda x:x['receipt']['result']['apiTrace'][990].update(raxAfter='0x0'),
            'wrong-error-result':lambda x:x['receipt']['result']['apiTrace'][989].update(raxAfter='0x1'),
            'wrong-restored-error':lambda x:x['receipt']['result']['apiTrace'][991]['arguments'].__setitem__(0,'0x1'),
            'unhandled-api':lambda x:x['receipt']['result']['apiTrace'][989].update(handled=0),
            'changed-native-ceiling':lambda x:x['receipt'].update(instructionCeiling=19000000000),
            'wrong-new-window':lambda x:x.update(newFollowup=3000000),
            'changed-binary':lambda x:x.update(binarySHA256='0'*64),
        }.items():
            bad=copy.deepcopy(data);mutate(bad)
            try:evidence.model(bad)
            except(AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Corrupted partial-table evidence accepted: '+label)
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        captured_header=evidence.CAPTURE/'sources/Tests/PreparedStartupObserverExpanded.h'
        assert sha(captured_header)==data['receipt']['compiledObserverSourceSHA256']['header']
        (out/'sources/Tests/PreparedStartupObserverExpanded.h').write_bytes(captured_header.read_bytes())
        original=(ROOT/'Tests/PreparedStartupStages.h').read_text();assert original.count('followup>1000000')==1
        stage=original.replace('followup>1000000','followup>2000000')
        helpers='''
/* Retain the previous measured boundary as a read-only intermediate sample. */
static inline unsigned jn_rng_window_quota(const JNStartupStages *s,uint64_t units,unsigned requested) {
    unsigned quota=jn_startup_stages_quota(s,units,requested);
    if(quota && s->anchor_hit && units>=s->anchor_units && units-s->anchor_units<1000000) {
        uint64_t remaining=1000000-(units-s->anchor_units);if(remaining<quota)quota=(unsigned)remaining;
    }
    return quota;
}
static inline int jn_rng_window_checkpoint(const JNStartupStages *s,uint64_t units) {
    return s && s->anchor_hit && units>=s->anchor_units && units-s->anchor_units==1000000;
}
'''
        assert stage.endswith('#endif\n');stage=stage[:-7]+helpers+'#endif\n'
        stage_path=out/'sources/Tests/PreparedStartupRngWindow.h';stage_path.write_text(stage)
        harness=(evidence.CAPTURE/'OwnedStartupConsumer.c').read_text()
        changed=harness.replace('#include "PreparedStartupStages.h"','#include "PreparedStartupRngWindow.h"')
        assert changed!=harness and changed.count('value>1000000')==1
        changed=changed.replace('value>1000000','value>2000000')
        needle='jn_startup_stages_quota(&stages,previous,1024)';assert changed.count(needle)==1
        changed=changed.replace(needle,'jn_rng_window_quota(&stages,previous,1024)')
        needle='previous==parsed || jn_startup_observer_target_reached()';assert changed.count(needle)==1
        changed=changed.replace(needle,'previous==parsed || jn_rng_window_checkpoint(&stages,previous) || jn_startup_observer_target_reached()')
        (out/'OwnedStartupConsumer.c').write_text(changed)
        r.update(originalHarnessSHA256=sha(evidence.CAPTURE/'OwnedStartupConsumer.c'),candidateHarnessSHA256=sha(out/'OwnedStartupConsumer.c'),
            candidateStageHeaderSHA256=sha(stage_path),onlyHarnessWindowAndCheckpointChanged=True,
            oldOneMillionBoundaryRetainedAsCheckpoint=True)
        test=(out/'sources/Tests/PreparedStartupStagesChecks.c').read_text()
        test=test.replace('#include "PreparedStartupStages.h"','#include "PreparedStartupRngWindow.h"')
        assert test.count('mode<4')==1;test=test.replace('mode<4','mode<5')
        test=test.replace('unsigned followup=mode==1 ? 5:100;','unsigned followup=mode==4 ? 2000000:mode==1 ? 5:100;')
        test=test.replace('jn_startup_stages_quota(&stages,units,quota)','jn_rng_window_quota(&stages,units,quota)')
        test=test.replace('100,1000001','100,2000001')
        needle='    printf("{';at=test.index(needle)
        extra='''    assert(jn_startup_stages_begin(&s,prefix,anchor,18000000000ULL,2000000));
    s.anchor_hit=1;s.anchor_units=100;JNStartupStages saved=s;
    assert(jn_rng_window_quota(&s,100+999997,1024)==3);
    assert(!jn_rng_window_checkpoint(&s,100+999999));
    assert(jn_rng_window_checkpoint(&s,100+1000000));
    assert(!jn_rng_window_checkpoint(&s,100+1000001));
    assert(jn_rng_window_quota(&s,100+1000000,1024)==1024);
    assert(jn_rng_window_quota(&s,100+1999997,1024)==3);
    assert(!jn_rng_window_quota(&s,100+2000000,1024));
    assert(!jn_rng_window_quota(&s,99,1024));
    assert(!jn_rng_window_quota(&s,100,0));
    assert(!memcmp(&saved,&s,sizeof(s)));
'''
        test=test[:at]+extra+test[at:];(out/'sources/Tests/PreparedStartupStagesChecks.c').write_text(test)
        fixture=out/'fixture.c';fixture.write_text('__declspec(dllimport) __attribute__((noreturn)) void ExitProcess(unsigned);\n__attribute__((noreturn)) void StageMain(void){__asm__ volatile(".rept 24; nop; .endr");ExitProcess(0);}\n')
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        exe=out/'fixture.exe';run([cc,'-O1','-nostdlib','-fno-builtin','-Wl,--entry,StageMain','-Wl,--subsystem,console','-Wl,--no-insert-timestamp',fixture,'-lkernel32','-o',exe],'fixture-build')
        sys.path.insert(0,str(ROOT/'jsnow/Compiler'));from PreparePE import prepare
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        prepared=out/'prepared';manifest=prepare(exe,decoder,prepared,backend_imports=True);assert not manifest['unsupportedInstructions']
        units=[prepared/n for n in manifest['translationUnits']]or[prepared/'PreparedProgram.c']
        for opt in('O1','O3'):
            flags=['-std=c11','-'+opt,'-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all',
                '-I',out/'sources/jsnow/Windows','-I',out/'sources/Tests']
            objects=[]
            for i,unit in enumerate(units):
                obj=out/(opt+'-'+str(i)+'.o');run(['xcrun','clang',*flags,'-Djn_prepared_budget=jn_staged_fixture_budget','-c',unit,'-o',obj],opt+'-unit-'+str(i));objects.append(obj)
            binary=out/('stages-'+opt)
            run(['xcrun','clang',*flags,out/'sources/Tests/PreparedStartupStagesChecks.c',*objects,out/'sources/jsnow/Windows/PreparedPE.c',out/'sources/Tests/PreparedStartupObserverExpanded.c','-o',binary],opt+'-build')
            checked=json.loads(run([binary],opt+'-check'));assert checked['ownedPreparedPECases']==10
            assert all(v is True for k,v in checked.items()if k not in('ownedPreparedPECases','gameExecuted')) and checked['gameExecuted']is False
            r['checks'].append(dict(optimization=opt,checkpointBoundaryCases=10,**checked))
        assert all(sha(ROOT/name)==digest for name,digest in r['sourceSHA256'].items())
        r['status']='MEASURED_PARTIAL_TABLE_AND_TWO_MILLION_WINDOW_WITH_CHECKPOINT_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW RNG WINDOW DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k]for k in('status','partialStateProof','checks')}))


if __name__=='__main__':main()
