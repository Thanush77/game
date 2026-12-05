#!/usr/bin/env python3
"""Independent read-only recomputation of the storage-compute research records."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics
import struct


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--research',type=Path,required=True)
    parser.add_argument('--equivalence',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    checks=0
    artifacts={}
    def require(condition,description):
        nonlocal checks
        if not condition:raise ValueError(description)
        checks+=1
    def read(path):
        raw=path.read_bytes();artifacts[str(path.resolve())]=hashlib.sha256(raw).hexdigest()
        return json.loads(raw)
    first=read(args.research/'receipt.json');second=read(args.equivalence/'receipt.json')
    for receipt in [first,second]:
        for name,digest in receipt['sourceSHA256'].items():
            require(hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest,'source/input changed')
        for field in ['telegramContacted','gameExecuted','telegramCPUOrGPUExecution','phoneUsed',
                      'game120FPSMeasured','phoneBudgetMeasured']:
            require(receipt[field] is False,'scope claim changed')
    rows=read(args.research/'shader-configurations.json')
    state=read(args.research/'state-configurations.json')
    equivalents=read(args.equivalence/'equivalence-configurations.json')
    dependencies=read(args.research/'shader-dependencies.json')
    plans=read(args.equivalence/'equivalence-plans.json')
    trees=read(args.research/'branch-coverage.json')
    require(len(rows)==first['shaderSweep']['configurations']==1600,'first count')
    require(len(state)==first['stateSweep']['configurations']==640,'state count')
    require(len(equivalents)==second['results']['configurations']==800,'equivalence count')
    require(sum(r['steps'] for r in rows)==204800,'first comparison count')
    require(sum(r['steps'] for r in equivalents)==102400,'equivalence comparison count')
    for group in [rows,state,equivalents]:
        for row in group:
            require(row['hits']+row['misses']==row['steps'],'decision count')
            if row['capacity']==0:require(row['hits']==0,'disabled cache hit')
    baseline={(r['shader'],r['pattern'],r['seed'],r['capacity']):r for r in rows if r['policy']=='dependencies'}
    for row in equivalents:
        require(row['hits']>=baseline[row['shader'],row['pattern'],row['seed'],row['capacity']]['hits'],
                'equivalence regressed hit coverage')
    native_in=(args.research/'native-input.bin').read_bytes()
    native_out=(args.research/'native-output.bin').read_bytes()
    require(hashlib.sha256(native_in).hexdigest()==first['shaderSweep']['nativeInputSHA256'],'native input hash')
    require(hashlib.sha256(native_out).hexdigest()==first['shaderSweep']['nativeOutputSHA256'],'native output hash')
    datasets=list(dict.fromkeys((r['shader'],r['pattern'],r['seed']) for r in rows))
    by_shader={r['shader']:r for r in plans}
    dependency_by_shader={r['shader']:r['fields'] for r in dependencies}
    seen={};cross_checks=0
    for dataset_index,(shader,pattern,seed) in enumerate(datasets):
        plan=by_shader[shader]
        for step in range(128):
            index=dataset_index*128+step
            kind,vertex,*cb=struct.unpack_from('<26I',native_in,index*104)
            representative=vertex
            if plan['kind']=='sole-input-unsigned-remainder':representative=plan['mapping'][vertex%plan['period']]
            elif plan['kind']=='finite-domain-expression-identity':representative=plan['mapping'][vertex]
            values=tuple((representative if field['file']=='inputs' else cb[field['index']])
                         for field in dependency_by_shader[shader])
            key=(shader,values)
            output=native_out[index*32:index*32+(24 if kind==0 else 16)]
            if key in seen:require(seen[key]==output,'equivalence grouped different native outputs');cross_checks+=1
            else:seen[key]=output
    require(len(trees)==6 and sum(r['truncated'] for r in trees)==5,'branch record count')
    for tree in trees:
        require(all(level['uniqueStates']<=10000 for level in tree['levels']),'branch bound')
        require(tree['materializedStates']==1+sum(l['uniqueStates'] for l in tree['levels']),'state total')
        if tree['truncated']:require(tree['levels'][-1]['completeLevel'] is False,'truncation label')
    timed=read(args.equivalence/'local-loop-timings.json')
    require(len(timed)==100,'timing count')
    summary=[]
    for shader in [0,1,18,19,20]:
        medians={}
        subset=[r for r in timed if r['shader']==shader]
        require(len({r['checksum'] for r in subset})==1,'timed output checksums differ')
        for mode in ['original','full','dependencies','equivalence']:
            selected=[r for r in subset if r['mode']==mode]
            require(len(selected)==5 and {r['trial'] for r in selected}==set(range(5)),'paired trials')
            require(all(math.isfinite(r['milliseconds']) and r['milliseconds']>0 and r['invocations']==384 for r in selected),'timing sample')
            medians[mode]=statistics.median(r['milliseconds'] for r in selected)
        summary.append({'shader':shader,'medianLocalLoopMS':medians,
                        'originalToEquivalenceRatio':medians['original']/medians['equivalence']})
    def totals(source,pattern,policy):
        selected=[r for r in source if r['pattern']==pattern and r['policy']==policy and r['capacity']==64]
        return {'hits':sum(r['hits'] for r in selected),'steps':sum(r['steps'] for r in selected)}
    result={'status':'PASS_INDEPENDENT_RECOMPUTATION','checks':checks,
            'nativeEquivalentKeyComparisons':cross_checks,'totalConfigurations':len(rows)+len(state)+len(equivalents),
            'unusedInputChurn':{p:totals(rows,'unused-churn',p) for p in ['full','dependencies']},
            'originalVectors':{'dependencyKeys':totals(rows,'original-vectors','dependencies'),
                               'expressionEquivalence':totals(equivalents,'original-vectors','expression-equivalence')},
            'localTimings':summary,'artifactSHA256':artifacts,
            'gameOrTelegramExecutionProved':False,'phoneBudgetProved':False}
    with args.output.open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ['artifactSHA256','localTimings']},indent=2))


if __name__=='__main__':main()
