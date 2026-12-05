#!/usr/bin/env python3
"""Explain only exact clock-output/address pairs in the shared snapshots.

Read-only evidence coupling, not a proof of every intervening memory write or
Windows equivalence. No blanket clock/cookie mask and no raw evidence changes.
"""
import sys
sys.dont_write_bytecode=True
import copy,json
from pathlib import Path
import check_jsnow_constructor_batch_model as core
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha

def check(a,b):
    from compare_jsnow_nullable_slot_progress import index
    left,right=index(a['sliceSamples']),index(b['sliceSamples']);common=sorted(set(left)&set(right))
    explained=[];identical=0
    for key in common:
        x,y=left[key],right[key]
        assert {k:v for k,v in x.items()if k!='stackMemory'}=={k:v for k,v in y.items()if k!='stackMemory'}
        u,v=x['stackMemory'],y['stackMemory']
        assert {k:w for k,w in u.items()if k!='hex'}=={k:w for k,w in v.items()if k!='hex'}
        if u==v:identical+=1;continue
        assert u['readable'] is True
        ub,vb=bytes.fromhex(u['hex']),bytes.fromhex(v['hex']);assert len(ub)==len(vb)==u['bytes']
        for off in sorted({(i//8)*8 for i,(p,q)in enumerate(zip(ub,vb,strict=True))if p!=q}):
            address=int(u['address'],16)+off;before_hex,after_hex=ub[off:off+8].hex(),vb[off:off+8].hex()
            assert len(before_hex)==len(after_hex)==16
            matches=[]
            for c,d in zip(a['apiTrace'],b['apiTrace']):
                if c['function']!='QueryPerformanceCounter' or d['function']!='QueryPerformanceCounter':continue
                if c['outputAfter']['hex']!=before_hex or d['outputAfter']['hex']!=after_hex:continue
                assert c['call']==d['call']<=key[1]
                for r,h in ((c,before_hex),(d,after_hex)):
                    assert r['handled']==1 and r['raxAfter']=='0x1'
                    assert int(r['arguments'][0],16)==int(r['outputAfter']['address'],16)==address
                    assert r['outputAfter']['readable'] is True and r['outputAfter']['bytes']==8
                    assert int.from_bytes(bytes.fromhex(h),'little')>0
                matches.append(c['call'])
            assert len(matches)==1,(hex(address),matches)
            explained.append(dict(nativeUnits=key[0],apiDispatches=key[1],address=hex(address),
                recordedCall=matches[0],beforeHex=before_hex,afterHex=after_hex,
                kind='exactOwnRunQueryPerformanceCounterOutputAtSameAddress'))
    assert common
    return dict(commonCheckpoints=len(common),byteIdenticalSnapshots=identical,explainedChangedWords=explained)

def main():
    paths=[BASE/n/'reentry.stdout'for n in ('gta-owner-buffers-reset-startup-retry-v1','gta-nullable-slot-reset-startup-v2')]
    comparison=BASE/'nullable-slot-reset-progress-comparison-v1.json';run=BASE/'gta-nullable-slot-reset-startup-v2/receipt.json'
    out=BASE/'nullable-slot-reset-snapshot-differences-qualified-v1.json';assert not out.exists()
    names=('Scripts/qualify_jsnow_nullable_snapshot_differences.py','Scripts/compare_jsnow_nullable_slot_progress.py')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},
        evidenceSHA256={str(p.relative_to(ROOT)):sha(p)for p in [*paths,comparison,run]},
        rawEvidenceModified=False,blanketClockMask=False,wholeWindowsOracle=False,
        exactLastWriterOrFullInterveningInstructionTraceProved=False,gameFrameProduced=False,phoneUsed=False)
    try:
        receipt=read(run);assert receipt['stage']=='complete' and receipt['comparison']['priorAPIRecordsCompared']==33103
        assert receipt['comparison']['allPriorAPIRecordsCompared']
        a,b=map(read,paths);assert receipt['result']==b
        proof=check(a,b);assert proof['commonCheckpoints']==37 and proof['byteIdenticalSnapshots']==34
        assert {v['recordedCall']for v in proof['explainedChangedWords']}=={29,29610}
        rejected=[]
        for name in ('unrelated-stack-word','register','flags','clock-value','clock-address','clock-readable','clock-result','clock-handled'):
            bad=dict(b)
            if name in ('unrelated-stack-word','register','flags'):
                bad['sliceSamples']=b['sliceSamples'].copy();s=copy.deepcopy(b['sliceSamples'][-2]);bad['sliceSamples'][-2]=s
                if name=='unrelated-stack-word':
                    raw=bytearray.fromhex(s['stackMemory']['hex']);raw[0]^=1;s['stackMemory']['hex']=raw.hex()
                elif name=='register':s['registers'][3]='0x0'
                else:s['flags']^=1
            else:
                bad['apiTrace']=b['apiTrace'].copy();c=copy.deepcopy(b['apiTrace'][28]);bad['apiTrace'][28]=c
                if name=='clock-value':c['outputAfter']['hex']='00'*8
                elif name=='clock-address':c['arguments'][0]='0x0'
                elif name=='clock-readable':c['outputAfter']['readable']=False
                elif name=='clock-result':c['raxAfter']='0x0'
                else:c['handled']=0
            try:check(a,bad)
            except (AssertionError,ValueError,KeyError,TypeError):rejected.append(name)
            else:raise AssertionError('unexplained change admitted:'+name)
        r.update(status='COMMON_STARTUP_SAMPLES_CHECKED_WITH_ONLY_EXACT_RECORDED_CLOCK_OUTPUT_DIFFERENCES_NOT_GAMEPLAY',
            proof=proof,rejectedControls=rejected,rawComparisonRetained=True,
            allCommonRegistersFlagsVectorsImageProbesByteEqual=True,
            newFinalBoundaryIsDifferentProgramPoint=True)
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        assert all(sha(ROOT/n)==h for n,h in r['evidenceSHA256'].items())
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:out.write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],commonCheckpoints=r['proof']['commonCheckpoints'],rejectedControls=len(r['rejectedControls']))))

if __name__=='__main__':main()
