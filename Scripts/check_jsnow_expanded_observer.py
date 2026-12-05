#!/usr/bin/env python3
"""Qualify a versioned 1024-call observer without changing the guest runtime."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    prior=BASE/'gta-repeat-return-startup-v1';record=read(prior/'receipt.json')
    analysis=BASE/'repeat-return-transition-v1.json'
    assert read(analysis)['captureReceiptSHA256']==sha(prior/'receipt.json')
    assert read(analysis)['status']=='ACTUAL_ORIGINAL_GTA_RETURN_PROGRESS_WITH_TRACE_GAP_NOT_GAMEPLAY'
    for n,h in record['artifactSHA256'].items():assert sha(prior/n)==h,n
    for n,h in record['sourceSHA256'].items():assert sha(ROOT/n)==sha(prior/'sources'/n)==h,n
    header=ROOT/'Tests/PreparedStartupObserver.h';source=ROOT/'Tests/PreparedStartupObserver.c'
    expanded_header=ROOT/'Tests/PreparedStartupObserverExpanded.h';expanded_source=ROOT/'Tests/PreparedStartupObserverExpanded.c'
    assert expanded_header.read_text()==header.read_text().replace('#define JN_STARTUP_API_LIMIT 128U','#define JN_STARTUP_API_LIMIT 1024U')
    assert expanded_source.read_text()==source.read_text().replace('#include "PreparedStartupObserver.h"','#include "PreparedStartupObserverExpanded.h"')
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names={str(p.relative_to(ROOT))for p in [Path(__file__).resolve(),header,source,expanded_header,expanded_source,
        ROOT/'Tests/PreparedStartupObserverChecks.c',ROOT/'Tests/PreparedNativeObservationChecks.c',
        ROOT/'jsnow/Windows/PreparedPE.h',ROOT/'jsnow/Windows/PreparedAddressSpace.h']}
    r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        priorCaptureSHA256=sha(prior/'receipt.json'),priorAnalysisSHA256=sha(analysis),
        defaultCapacity=128,expandedCapacity=1024,onlyCapacityAndIncludeChanged=True,
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},checks=[],commands=[],
        guestRuntimeChanged=False,gameExecuted=False,phoneUsed=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(cmd,label):
        cmd=list(map(str,cmd));r['commands'].append(cmd)
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:
            subprocess.run(cmd,cwd=ROOT,stdout=stdout,stderr=stderr,check=True,timeout=120)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW expanded observer sole build lane '+out.name+'\n')
    try:
        for n in names:
            p=out/'sources'/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/n).read_bytes())
        for level in ['O1','O3']:
            for test in ['PreparedStartupObserverChecks','PreparedNativeObservationChecks']:
                observed={}
                for version in ['default','expanded']:
                    label=level+'-'+test+'-'+version;binary=out/label
                    extra=[] if version=='default'else['-include',out/'sources/Tests/PreparedStartupObserverExpanded.h']
                    observer='PreparedStartupObserver'+('Expanded'if version=='expanded'else'')+'.c'
                    run(['xcrun','clang','-std=c11','-'+level,'-Wall','-Wextra','-Werror',
                        '-fsanitize=address,undefined','-fno-sanitize-recover=all',
                        '-I',out/'sources/jsnow/Windows',*extra,
                        out/('sources/Tests/'+test+'.c'),out/('sources/Tests/'+observer),'-o',binary],label+'-build')
                    observed[version]=[json.loads(line)for line in run([binary],label+'-run').splitlines()]
                assert observed['default']==observed['expanded']
                assert len(observed['expanded'])==2
                flags=observed['expanded'][0];assert all(v is True for k,v in flags.items()if k!='guestCodeExecuted')
                if 'guestCodeExecuted'in flags:assert flags['guestCodeExecuted']is False
                assert not observed['expanded'][1]['apiTraceTruncated']
                r['checks'].append(dict(optimization=level,test=test,baselineAndExpandedResultsIdentical=True,
                    overflowStillDispatchesAndBarrierRetained=True,**flags))
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        r['status']='EXPANDED_READ_ONLY_OBSERVER_PRESERVES_BASELINE_RESULTS_AND_LIMITS'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW expanded observer DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k]for k in ['status','expandedCapacity','checks']}))

if __name__=='__main__':main()
