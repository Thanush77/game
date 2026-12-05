#!/usr/bin/env python3
"""Qualify a post-stop private-heap observer without changing the runtime."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    prior=BASE/'gta-argument-cleanup-startup-v1';old=read(prior/'receipt.json')
    assert old['status']=='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY' and not old.get('failure')
    assert old['result']['status']==3 and old['result']['resumeAddress']=='0x1418081f1'
    for n,h in old['artifactSHA256'].items():assert sha(prior/n)==h,n
    for n,h in old['sourceSHA256'].items():assert sha(ROOT/n)==sha(prior/'sources'/n)==h,n
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(old['sourceSHA256'])|{'Tests/GtaHeapObservation.h','Tests/GtaHeapObservation.c',
        'Tests/PreparedProcessHeapChecks.c','Scripts/check_jsnow_heap_observer.py'}
    r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),priorCaptureSHA256=sha(prior/'receipt.json'),
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},commands=[],checks=[],
        runtimeChanged=False,originalGameChanged=False,phoneUsed=False,gameExecuted=False,gameplayQualified=False)
    def run(cmd,label):
        cmd=list(map(str,cmd));r['commands'].append(cmd)
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:
            subprocess.run(cmd,cwd=ROOT,stdout=stdout,stderr=stderr,check=True,timeout=300)
        return(out/(label+'.stdout')).read_text()
    lane=ROOT/'Reports/local/wine-pipeline.log';lane.open('a').write('\nJSNOW read-only heap observer sole build lane '+out.name+'\n')
    try:
        for n in names:
            q=out/'sources'/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes((ROOT/n).read_bytes())
        test=(ROOT/'Tests/PreparedProcessHeapChecks.c').read_text()
        test=test.replace('#include "PreparedWin32.h"','#include "PreparedWin32.h"\n#include "GtaHeapObservation.h"',1)
        helper='''
static void heap_observation_checks(JNPreparedWin32 *owner,const char *path) {
    const uint64_t addresses[]={0x72001000,0x72001003,0x723fffff,UINT64_MAX,0,0x72000800};
    JNHeapObservation result,unchanged;memset(&result,0xa5,sizeof(result));unchanged=result;
    assert(!jn_gta_heap_snapshot(NULL,addresses,6,&result)&&!memcmp(&result,&unchanged,sizeof(result)));
    assert(!jn_gta_heap_snapshot(owner,addresses,7,&result)&&!memcmp(&result,&unchanged,sizeof(result)));
    assert(!jn_gta_heap_snapshot(owner,NULL,1,&result)&&!memcmp(&result,&unchanged,sizeof(result)));
    assert(!jn_gta_heap_snapshot(owner,addresses,6,NULL));
    assert(!jn_gta_heap_snapshot(owner,addresses,6,(JNHeapObservation *)owner));
    void *alias=current.memory(current.context,0x72000800,1,0);assert(alias);
    assert(!jn_gta_heap_snapshot(owner,addresses,6,alias));
    assert(jn_gta_heap_snapshot(owner,addresses,6,&result)&&result.owner_unchanged&&result.ranges==6);
    assert(result.allocations>200&&result.allocations<=256);
    assert(result.range[0].guest_read1&&!result.range[0].guest_read8&&!result.range[0].guest_read32);
    assert(result.range[0].raw_bytes==128&&result.range[0].raw[0]==(scenario?0:0xab));
    assert(!result.range[1].guest_read1&&result.range[1].raw_bytes==128);
    assert(result.range[2].raw_bytes==1&&!result.range[2].guest_read1);
    assert(!result.range[3].raw_bytes&&!result.range[4].raw_bytes);
    assert(result.range[5].guest_read1&&result.range[5].guest_read8&&result.range[5].guest_read32);
    unsigned matched=0;
    for(unsigned i=0;i<result.allocations;i++)if(result.allocation[i].address==0x72001000) {
        const JNHeapObservedAllocation *a=result.allocation+i;
        assert(a->active&&a->requested==3&&a->capacity==32&&a->kind==2);matched++;
    }
    assert(matched==1);unchanged=result;
    assert(jn_gta_heap_snapshot(owner,addresses,6,&result)&&!memcmp(&result,&unchanged,sizeof(result)));
    if(path) {
        assert(jn_gta_heap_write(owner,addresses,6,path));
        assert(!jn_gta_heap_write(owner,addresses,6,path));
        assert(jn_gta_heap_snapshot(owner,addresses,6,&result)&&!memcmp(&result,&unchanged,sizeof(result)));
    }
}
'''
        test=test.replace('int main(void) {',helper+'\nint main(int argc,char **argv) {\n    assert(argc==2);',1)
        needle='assert(result.exited && !result.exit_code);'
        assert test.count(needle)==1
        test=test.replace(needle,needle+'\n        heap_observation_checks(windows[scenario],scenario?NULL:argv[1]);',1)
        generated=out/'sources/Tests/GtaHeapObservationChecks.c';generated.write_text(test)
        for level in ['O1','O3']:
            binary=out/level
            run(['xcrun','clang','-std=c11','-'+level,'-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                '-fno-sanitize-recover=all','-fno-omit-frame-pointer','-I',out/'sources/jsnow/Windows',
                '-I',out/'sources/Tests',generated,out/'sources/jsnow/Windows/PreparedPE.c',
                out/'sources/Tests/GtaHeapObservation.c',out/'sources/jsnow/Windows/PreparedGDI.c',
                out/'sources/jsnow/Windows/PreparedText.m','-framework','CoreGraphics','-framework','CoreText',
                '-framework','CoreFoundation','-pthread','-o',binary],level+'-build')
            data=json.loads(run([binary,out/(level+'-observation.json')],level+'-run'))
            assert data['sessions']==2 and data['requestedSizeBounds'] and data['processIsolation'] and data['foreignBackendRejected']
            snap=read(out/(level+'-observation.json'));assert snap['ownerAndHeapUnchanged'] and not snap['guestPermissionsChanged']
            assert snap['ranges'][0]['guestRead1Allowed'] and not snap['ranges'][0]['guestRead8Allowed']
            assert snap['ranges'][2]['rawBytes']==1 and snap['ranges'][3]['rawBytes']==0
            r['checks'].append(dict(optimization=level,retainedProcessHeapChecks=data,
                snapshotCases=2,rejectedNativeCalls=12,originalBoundsRetained=True,paddingAccessNotGranted=True,wholeOwnerAndHeapMemcmpUnchanged=True,
                exclusiveDiagnosticOutput=True))
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        r['status']='READ_ONLY_HEAP_OBSERVER_PRESERVES_REQUESTED_BOUNDS_AND_OWNER_STATE_NOT_GAMEPLAY'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['artifactSHA256']={str(q.relative_to(out)):sha(q)for q in out.rglob('*')if q.is_file()and q.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        lane.open('a').write('JSNOW read-only heap observer DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k]for k in ['status','checks']}))


if __name__=='__main__':main()
