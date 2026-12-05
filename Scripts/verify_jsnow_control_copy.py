#!/usr/bin/env python3
"""Validate the changed copy-loop contract and build an optional iOS component."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--profile',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    profile=args.profile.resolve();live=json.loads(profile.read_text());code=None
    for process in live['processes']:
        if process['processID']==2:
            code=next(b['code']for b in process['profile']['blocks']if b['address']==0x1432c9a76)
    expected='488b4500488b55080fb600880283451001488345000148834508018b45108b55403bc20f82d7ffffff'
    if code!=expected:raise ValueError('Exact captured loop identity required')
    registry=ROOT/'Reports/local/jsnow-20261022/signed-compiler-v7/generated/SignedBlocks.c'
    old=json.loads(registry.with_name('manifest.json').read_text())
    if sha(registry)!=old['generatedSourceSHA256']:raise ValueError('Retained registry changed')
    sources=[ROOT/'Tests/BlinkUnicornAdapter.c',ROOT/'Tests/BlinkControlCopyTests.c',ROOT/'Tests/BlinkFrameCopyTests.c',
        ROOT/'Tests/BlinkUnicornAdapter.h',ROOT/'jsnow/Tests/ControlCopyBench.c',registry,profile,Path(__file__).resolve()]
    sources+=sorted((ROOT/'Tests').glob('Blink*.inc'));sources+=[ROOT/'Tests/AotBlockReplay.h',ROOT/'jsnow/Compiler/SignedBlocks.h']
    sources+=[ROOT/'RuntimeDeviceProbe'/n for n in ['JitFreeModuleBridge.c','JitFreeProcessLifecycle.h','JitFreeWineBridge.h']]
    sources+=[ROOT/'Tests/JitFreeGtaStartupProbe.c']
    before={str(f):sha(f)for f in sources}
    receipt={'scope':'Changed copy-control alias semantics; authored inputs with actual captured code bytes',
        'startedUTC':datetime.now(timezone.utc).isoformat(),'status':'INCOMPLETE','sourcesSHA256':before,'commands':[],
        'actualGameExecutedByThisVerifier':False,'phoneUsed':False,'gameFPSQualified':False,'phoneBudgetQualified':False}
    def run(command,name,timeout=180):
        receipt['commands'].append(list(map(str,command)))
        r=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=timeout,
            env=dict(os.environ,ASAN_OPTIONS='halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
        (out/(name+'.log')).write_text(r.stdout+r.stderr);r.check_returncode();return r.stdout
    inc=['-I'+str(ROOT/'Tests'),'-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
         '-iquote',str(ROOT/'ThirdParty/downloads/blink-interpreter')]
    core=ROOT/'ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a'
    common=['xcrun','clang','-std=c11','-Wall','-Wextra','-Werror',*inc,'-DPC_BLINK_BULK_FRAME_COPY=1']
    try:
        binary=out/'control-copy-contract'
        run(common+['-DPC_BLINK_ALIAS_FRAME_COPY=1','-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer',
            str(ROOT/'Tests/BlinkControlCopyTests.c'),str(ROOT/'Tests/BlinkUnicornAdapter.c'),str(core),'-pthread','-lm','-o',str(binary)],'contract-build')
        answer=run([str(binary)],'contract')
        receipt['checks']=json.loads(answer.splitlines()[-1])
        variants={}
        for mode in ['off','on']:
            exe=out/('copy-'+mode);defines=['-DPC_BLINK_ALIAS_FRAME_COPY=1']if mode=='on'else[]
            run(common+defines+['-O3',str(ROOT/'jsnow/Tests/ControlCopyBench.c'),str(ROOT/'Tests/BlinkUnicornAdapter.c'),
                str(core),'-pthread','-lm','-o',str(exe)],'release-'+mode);variants[mode]=exe
        rows=[]
        for trial in range(6):
            for mode in (['off','on']if trial%2==0 else ['on','off']):
                dest=out/f'timing-{trial}-{mode}.json';run([str(variants[mode]),str(dest)],f'timing-{trial}-{mode}')
                for row in json.loads(dest.read_text())['cases']:rows.append(dict(row,trial=trial,feature=mode))
        (out/'timing-samples.json').write_text(json.dumps(rows,indent=2)+'\n')
        receipt['localTimingSummary']=[]
        for case in range(3):
            med={m:statistics.median(r['cpuNanoseconds']/r['calls']for r in rows if r['mode']==case and r['feature']==m)for m in ['off','on']}
            receipt['localTimingSummary'].append({'case':case,'medianThreadCPUNanosecondsPerCall':med,'localRatio':med['off']/med['on']})
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        ios=['xcrun','clang','-target','arm64-apple-ios18.0','-isysroot',sdk,'-std=c11','-O3','-Wall','-Wextra','-Werror',*inc,
             '-iquote',str(ROOT/'ThirdParty/build/blink-interpreter-ios')]
        defines=['-DPC_BLINK_AOT_BLOCKS=1','-DPC_JSNOW_SIGNED_BLOCKS=1','-DPC_BLINK_BULK_FRAME_COPY=1',
                 '-DPC_BLINK_ALIAS_FRAME_COPY=1','-DPC_JSNOW_NATIVE_MAIN=1','-DPC_JSNOW_NATIVE_MEMORY_PROFILE=1',
                 '-DPC_BLINK_LARGE_GAME_MAPPING_BUDGET=1']
        objects=[]
        for name,source,flags in [('adapter',ROOT/'Tests/BlinkUnicornAdapter.c',defines),
            ('original',ROOT/'jsnow/CPU/Precompiled/CompiledBlocks.c',[]),('signed',registry,[])]:
            obj=out/(name+'-ios.o');run(ios+flags+['-c',str(source),'-o',str(obj)],'ios-'+name);objects.append(str(obj))
        # Check the new metric through its actual bridge/snapshot/JSON users.
        for name,source in [('bridge',ROOT/'RuntimeDeviceProbe/JitFreeModuleBridge.c'),
                            ('probe',ROOT/'Tests/JitFreeGtaStartupProbe.c')]:
            extra=['-DPC_JF_METAL_TEST_PROVIDER=pc_jf_metal_host_provider']if name=='probe'else[]
            run(ios+extra+['-I'+str(ROOT/'RuntimeDeviceProbe'),'-DPC_JF_API_BACKING=1','-c',str(source),
                '-o',str(out/(name+'-ios.o'))], 'ios-'+name)
        archive=out/'libjsnow-cpu-control-copy.a';ioscore=ROOT/'ThirdParty/build/blink-interpreter-ios/libblink-nojit.a'
        run(['xcrun','libtool','-static','-o',str(archive),*objects,str(ioscore)],'archive')
        receipt['archive']={'path':str(archive),'sha256':sha(archive),'cpuCoreSHA256':sha(ioscore),'installed':False,'appLinked':False}
        receipt['changedInputs']=[name for name,digest in before.items()if sha(Path(name))!=digest]
        if receipt['changedInputs']:raise ValueError('Verification inputs changed')
        receipt['status']='PASS_ORDERED_CONTROL_COPY_COMPONENT_ONLY'
    finally:
        receipt['completedUTC']=datetime.now(timezone.utc).isoformat();(out/'result.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({'status':receipt['status'],'localTimingSummary':receipt.get('localTimingSummary'),'checks':receipt.get('checks')}))

if __name__=='__main__':main()
