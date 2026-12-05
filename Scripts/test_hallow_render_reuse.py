#!/usr/bin/env python3
"""Qualify the local reuse prototype; never installs or accesses an account."""
from __future__ import annotations
import argparse
from datetime import datetime,timezone
import hashlib
import json
import math
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'CloudGaming/renderReuse'
CORE=[BASE/'RenderReuse.h',BASE/'RenderReuse.cpp',BASE/'reuse_tests.cpp']
SOURCES=[*CORE,BASE/'reuse_metal_probe.mm',Path(__file__).resolve()]

def sha(path:Path)->str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main()->None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--core-receipt',type=Path,help='Reuse only a passing unchanged source-bound core-control receipt')
    parser.add_argument('--resident',action='store_true',help='Test executor-owned resident output binding with a bounded preallocated texture pool')
    args=parser.parse_args()
    commands=subprocess.check_output(['ps','-Ao','comm'],text=True).splitlines()
    busy={'xcodebuild','swift-frontend','swiftc','clang','clang++','cmake','make','ld'}
    if any(Path(command.strip()).name in busy for command in commands):
        raise SystemExit('Build lane occupied')
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    pipeline=ROOT/'Reports/local/wine-pipeline.log'
    pipeline.parent.mkdir(parents=True,exist_ok=True)
    inputs={str(p.relative_to(ROOT)):sha(p) for p in SOURCES}
    report={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
        'sourceSHA256':inputs,'commands':[],'executionScope':'Mac development component experiment only',
        'gameExecuted':False,'telegramExecution':False,'phoneUsed':False,
        'gameplay120Qualified':False,'hypothesisQualifiedOnRealGame':False,
        'automaticPCDependencyInterceptionImplemented':False,'noveltyEstablished':False}
    def run(command:list[str],log:str,timeout:int=120)->None:
        report['commands'].append(command)
        with (out/log).open('w') as f:
            subprocess.run(command,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=timeout)
    with pipeline.open('a') as f:f.write('\nHALLOW RENDER REUSE '+report['startedUTC']+' sole sequential clang++ local Metal '+out.name+'\n')
    try:
        if args.core_receipt:
            receipt_path=args.core_receipt.resolve();previous=json.loads(receipt_path.read_text())
            if previous.get('status')!='PASS_CORE_CONTROLS_ONLY':raise RuntimeError('Core receipt is not passing')
            if any(previous['sourceSHA256'].get(str(p.relative_to(ROOT)))!=sha(p) for p in CORE):
                raise RuntimeError('Core sources changed; run fresh controls')
            report['coreControls']={'status':'PASS_UNCHANGED_CORE_CONTROLS','receipt':str(receipt_path),
                'receiptSHA256':sha(receipt_path),'result':previous['result'],'sourceIdentityVerified':True}
        else:
            binary=out/'reuse-core-tests'
            run(['xcrun','clang++','-std=c++17','-Wall','-Wextra','-Werror','-O1','-g',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer',str(BASE/'RenderReuse.cpp'),
                str(BASE/'reuse_tests.cpp'),'-o',str(binary)],'core-build.log')
            run([str(binary)],'core-controls.log',30)
            # The executable logs PASS names to stderr before the final JSON line.
            result=json.loads((out/'core-controls.log').read_text().splitlines()[-1])
            if result.get('status')!='PASS_CORE_CONTROLS_ONLY':raise RuntimeError('Core controls failed')
            report['coreControls']={'status':result['status'],'result':result,'binarySHA256':sha(binary)}
        (out/'core-receipt.json').write_text(json.dumps({
            'status':'PASS_CORE_CONTROLS_ONLY',
            'sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in CORE},
            'result':report['coreControls']['result'],
            'evidence':report['coreControls'],
            'scope':'Core stage only; independent of later Metal/performance outcome',
        },indent=2)+'\n')
        binary=out/'reuse-metal-probe'
        run(['xcrun','clang++','-std=c++17','-Wall','-Wextra','-Werror','-O2','-fobjc-arc',
            str(BASE/'RenderReuse.cpp'),str(BASE/'reuse_metal_probe.mm'),'-framework','Foundation',
            '-framework','Metal','-framework','AppKit','-o',str(binary)],'metal-build.log')
        report['metalBinarySHA256']=sha(binary)
        run([str(binary),str(out/'metal-result.json')]+(['--resident'] if args.resident else []),'metal-run.log',120)
        metal=json.loads((out/'metal-result.json').read_text())
        if metal.get('status')!='PASS_METAL_FIXTURE_CORRECTNESS_ONLY' or metal['pixelMismatches']!=0:
            raise RuntimeError('Actual Metal output comparison did not pass')
        # Recompute published statistics from raw observations in Python, rather
        # than treating the producer's summary as an independent measurement.
        for trial in metal['trials']:
            for raw_name,summary_name in [('baselineGPUMs','baselineGPU'),('optimizedGPUMs','optimizedGPU'),
                    ('baselineWallMs','baselineWall'),('optimizedWallMs','optimizedWall')]:
                values=trial['timingSeries'][raw_name];ordered=sorted(values);summary=trial[summary_name]
                if len(values)!=trial['framesPerMode'] or not all(math.isfinite(v) and v>0 for v in values):
                    raise RuntimeError('Invalid raw GPU/wall timing series')
                expected={'totalMs':math.fsum(values),'meanMs':math.fsum(values)/len(values),
                    **{name:ordered[int((len(values)-1)*q)] for name,q in [('p50Ms',.5),('p95Ms',.95),('p99Ms',.99)]}}
                if any(not math.isclose(summary[k],value,rel_tol=1e-10,abs_tol=1e-10) for k,value in expected.items()):
                    raise RuntimeError('Raw timing observations disagree with producer summary')
            reduction=(1-trial['optimizedGPU']['totalMs']/trial['baselineGPU']['totalMs'])*100
            if not math.isclose(reduction,trial['gpuServiceReductionPercent'],rel_tol=1e-10):
                raise RuntimeError('GPU reduction disagrees with raw timing series')
        negative=metal['untrackedWriteNegativeControl']
        if not negative['staleOutputDetected'] or negative['expectedDifferingBytes']<=0 or not negative['invalidationRepairExact']:
            raise RuntimeError('Missing actual GPU negative/repair control')
        report['rawTimingStatisticsIndependentlyRecomputed']=True
        report['metalResult']=metal
        if any(sha(ROOT/p)!=digest for p,digest in inputs.items()):raise RuntimeError('Source changed during experiment')
        reductions=[v['gpuServiceReductionPercent'] for v in metal['trials']]
        report['fixtureGPUServiceReductionPercent']={'minimum':min(reductions),'maximum':max(reductions)}
        report['status']='PASS_LOCAL_REUSE_COMPONENTS_ONLY'
    except Exception as error:
        report['error']=str(error)
        for name in ['core-build.log','core-controls.log','metal-build.log','metal-run.log']:
            p=out/name
            if p.exists():print(name+'\n'+'\n'.join(p.read_text(errors='replace').splitlines()[-15:]))
        raise
    finally:
        report['completedUTC']=datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with pipeline.open('a') as f:f.write('HALLOW RENDER REUSE DONE '+report['status']+' '+out.name+' lane released\n')
    print(json.dumps({'status':report['status'],'coreTests':report['coreControls']['result']['tests'],
        'metalComparedBytes':report['metalResult']['comparedBytes'],'gpuServiceReductionPercent':report['fixtureGPUServiceReductionPercent'],
        'receipt':str(out/'receipt.json'),'gameplay120Qualified':False},indent=2))

if __name__=='__main__':main()
