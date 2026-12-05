#!/usr/bin/env python3
"""Extract, synthesize, prove and measure one original GTA arithmetic region."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/MRU'))
from resolution import discover,verify,native_guard,specialized_source,synthesize_high_word_shape


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--solver-python',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();sys.path.insert(0,str(args.solver_python.resolve(strict=True)))
    import z3
    if z3.get_version_string()!='4.13.0':raise ValueError('Pinned offline solver required')
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False);out.chmod(0o700)
    r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),commands=[],
        actualGameExecuted=False,phoneUsed=False,wholeShaderExecuted=False,
        phoneRuntimeEnabled=False,gameplayQualified=False,fps120Qualified=False,
        phoneCPU10PercentQualified=False,sixHourHeatQualified=False,
        scope='Actual original shader pure integer region; controlled native inputs, not a game workload trace')
    names=['Scripts/check_jsnow_mru.py','Scripts/extract_jsnow_mru_workload.mjs',
           'jsnow/MRU/resolution.py','jsnow/MRU/MRU32.h','jsnow/MRU/MRU32.c','jsnow/MRU/MRU32Checks.cpp']
    r['sourceSHA256']={n:sha(ROOT/n) for n in names}
    for n in names:
        target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/n).read_bytes())
    lane=ROOT/'Reports/local/wine-pipeline.log';locked=False
    def run(command,label,timeout=90):
        r['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as so,(out/(label+'.stderr')).open('w') as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,timeout=timeout,check=True)
    try:
        run(['node',str(ROOT/'Scripts/extract_jsnow_mru_workload.mjs'),str(out/'original-region')],'extract')
        workload=json.loads((out/'original-region/workload.json').read_bytes())
        found=discover(workload);(out/'knowledge.json').write_text(json.dumps(found,indent=2,sort_keys=True)+'\n')
        if 'plan' not in found:raise ValueError('No verified MRU candidate; original route retained')
        plan=found['plan'];r['plan']=plan
        (out/'specialized.c').write_text(specialized_source(found))
        high_source,high_proof=synthesize_high_word_shape(found)
        (out/'high-word.c').write_text(high_source)
        (out/'high-word-proof.smt2').write_text(high_proof['query'])
        r['highWordProof']=high_proof
        # Reusable theorem identity is separate from per-game application binding.
        other=dict(workload,shaderSHA256='0'*64)
        shared=discover(other)
        assert shared['knowledgeIdentity']==found['knowledgeIdentity'] and shared['applicationBinding']!=found['applicationBinding']
        wrong=verify(3,1431655766,32)
        assert wrong['solverResult']=='sat' and not wrong['admitted']
        sample=wrong['counterexample'];assert sample['expectedQuotient']!=sample['candidateQuotient']
        assert not native_guard(3,1431655766,32) and native_guard(3,2863311531,33)
        r['incorrectRepresentationRejected']=wrong
        r['proofsReusedAcrossDifferentBindings']=True
        bad=[]
        for field,value in [('profile','float32'),('divisor',0),('divisor',-1),('postShift',32),('divisor',True)]:
            changed=dict(workload);changed[field]=value
            try:discover(changed)
            except ValueError:bad.append([field,value])
            else:raise AssertionError('Unsupported workload accepted')
        r['rejectedWorkloads']=bad
        for i,a in enumerate(found['attempts']):(out/f'proof-{i}.smt2').write_text(a['query'])
        selected=[plan[k] for k in ['abi','operation','divisor','postShift','magic','shift']]
        (out/'SelectedPlan.h').write_text('#define SELECTED_PLAN {'+','.join(str(v)+'u' for v in selected)+'}\n')
        busy={'clang','clang++','swiftc','swift-frontend','xcodebuild','make','cmake','owned-startup'}
        active=subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()
        if any(Path(s.strip()).name in busy for s in active):raise RuntimeError('Build lane busy')
        with lane.open('a') as f:f.write('\nJSNOW MRU original arithmetic sole sequential lane '+out.name+'\n')
        locked=True
        compiler=subprocess.check_output(['xcrun','--find','clang'],text=True).strip()
        cxx=subprocess.check_output(['xcrun','--find','clang++'],text=True).strip()
        macsdk=subprocess.check_output(['xcrun','--sdk','macosx','--show-sdk-path'],text=True).strip()
        for name,flags in [('asan-o1',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer']),('native-o3',['-O3'])]:
            run([compiler,'-isysroot',macsdk,'-std=c11','-Wall','-Wextra','-Werror',*flags,'-I',str(ROOT/'jsnow/MRU'),
                 '-c',str(ROOT/'jsnow/MRU/MRU32.c'),'-o',str(out/(name+'.o'))],name+'-c')
            run([compiler,'-isysroot',macsdk,'-std=c11','-Wall','-Wextra','-Werror',*flags,
                 '-c',str(out/'specialized.c'),'-o',str(out/(name+'-specialized.o'))],name+'-specialized')
            run([compiler,'-isysroot',macsdk,'-std=c11','-Wall','-Wextra','-Werror',*flags,
                 '-c',str(out/'high-word.c'),'-o',str(out/(name+'-high-word.o'))],name+'-high-word')
            run([cxx,'-isysroot',macsdk,'-std=c++17','-Wall','-Wextra','-Werror',*flags,'-I',str(ROOT/'jsnow/MRU'),'-I',str(out),
                 str(ROOT/'jsnow/MRU/MRU32Checks.cpp'),str(out/(name+'.o')),str(out/(name+'-specialized.o')),
                 str(out/(name+'-high-word.o')),
                 '-o',str(out/name)],name+'-link')
            run([str(out/name),*(['--timing'] if name=='native-o3' else [])],name+'-run')
            r[name]=json.loads((out/(name+'-run.stdout')).read_bytes())
        sdk=subprocess.check_output(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
        run([compiler,'-target','arm64-apple-ios18.0','-isysroot',sdk,'-std=c11','-O3','-Wall','-Wextra','-Werror',
             '-c',str(ROOT/'jsnow/MRU/MRU32.c'),'-o',str(out/'mru32-ios-arm64.o')],'ios-object')
        run([compiler,'-target','arm64-apple-ios18.0','-isysroot',sdk,'-std=c11','-O3','-Wall','-Wextra','-Werror',
             '-c',str(out/'specialized.c'),'-o',str(out/'specialized-ios-arm64.o')],'ios-specialized-object')
        run([compiler,'-target','arm64-apple-ios18.0','-isysroot',sdk,'-std=c11','-O3','-Wall','-Wextra','-Werror',
             '-c',str(out/'high-word.c'),'-o',str(out/'high-word-ios-arm64.o')],'ios-high-word-object')
        run([compiler,'-isysroot',macsdk,'-std=c11','-O3','-S',str(ROOT/'jsnow/MRU/MRU32.c'),'-o',str(out/'mru32-native.s')],'native-assembly')
        run([cxx,'-isysroot',macsdk,'-std=c++17','-O3','-I',str(ROOT/'jsnow/MRU'),'-I',str(out),'-S',
             str(ROOT/'jsnow/MRU/MRU32Checks.cpp'),'-o',str(out/'baseline-native.s')],'baseline-assembly')
        run([compiler,'-isysroot',macsdk,'-std=c11','-O3','-S',str(out/'specialized.c'),
             '-o',str(out/'specialized-native.s')],'specialized-assembly')
        run([compiler,'-isysroot',macsdk,'-std=c11','-O3','-S',str(out/'high-word.c'),
             '-o',str(out/'high-word-native.s')],'high-word-assembly')
        samples=r['native-o3']['timings']
        medians={mode:statistics.median(s['elapsedNS']/s['values'] for s in samples if s['mode']==mode)
                 for mode in sorted({s['mode'] for s in samples})}
        r['medianNSPerValue']=medians
        r['mruToCompilerConstantRatio']=medians['mru-guarded-batch']/medians['compiler-constant']
        # A conservative experiment policy, not statistical proof or a phone
        # decision: require >=10% lower time in every paired Mac trial.
        r['pairedRatios']={mode:[next(s['elapsedNS'] for s in samples if s['trial']==t and s['mode']==mode)/
                                 next(s['elapsedNS'] for s in samples if s['trial']==t and s['mode']=='compiler-constant')
                                 for t in range(7)] for mode in ['mru-guarded-batch','mru-specialized','mru-high-word']}
        admitted=[mode for mode,ratios in r['pairedRatios'].items() if max(ratios)<=0.9]
        r['selectedMacPath']=min(admitted,key=lambda m:medians[m]) if admitted else 'compiler-constant'
        r['benchmarkDecision']=('MAC_REGION_CANDIDATE_ONLY_NOT_PHONE_ADMISSION' if admitted else
                                'NO_CLEAR_GAIN_OVER_OPTIMIZED_CONSTANT_BASELINE_KEEP_EXISTING_PATH')
        for n,h in r['sourceSHA256'].items():assert sha(ROOT/n)==h,n
        for n,h in workload['sourceBindings'].items():assert sha(Path(n))==h,n
        r['workloadSHA256']=sha(out/'original-region/workload.json');r['knowledgeSHA256']=sha(out/'knowledge.json')
        r['solverLibrarySHA256']={str(f):sha(f) for f in args.solver_python.resolve().rglob('libz3*') if f.is_file()}
        r['status']='ORIGINAL_GTA_INTEGER_REGION_MRU_SYNTHESIZED_PROVED_AND_MAC_PROFILED_NOT_GAMEPLAY'
    except BaseException as e:
        r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['artifactSHA256']={str(f.relative_to(out)):sha(f) for f in out.rglob('*') if f.is_file() and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2,sort_keys=True)+'\n')
        if locked:
            with lane.open('a') as f:f.write('JSNOW MRU DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k] for k in ['status','plan','medianNSPerValue','mruToCompilerConstantRatio','benchmarkDecision']}))


if __name__=='__main__':main()
