#!/usr/bin/env python3
"""Read-only comparison of retained original-entry snapshots and final boundaries.

No differences are hidden or reinterpreted as Windows equivalence. A changed
sample needs investigation; timer/cookie differences are not automatically
accepted, and new instruction addresses alone are not proof of correct progress.
"""
import sys
sys.dont_write_bytecode=True
import json
from pathlib import Path
import check_jsnow_constructor_batch_model as core
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha

def index(samples):
    result={}
    for sample in samples:
        key=(sample['instructions'],sample['apiCalls'])
        if key in result:raise ValueError('ambiguous observation checkpoint')
        if len(sample['registers'])!=16:raise ValueError('bad register observation')
        result[key]=sample
    return result

def difference(left,right):
    result={}
    for key in sorted(set(left)|set(right)):
        if left.get(key)!=right.get(key):
            if key in ('registers','xmm') and key in left and key in right:
                result[key]=[dict(index=i,previous=a,current=b)for i,(a,b) in enumerate(zip(left[key],right[key]))if a!=b]
                if len(left[key])!=len(right[key]):result[key+'Extent']=dict(previous=len(left[key]),current=len(right[key]))
            else:result[key]=dict(previous=left.get(key),current=right.get(key))
    return result

def main():
    prior=BASE/'gta-owner-buffers-reset-startup-retry-v1';current=BASE/'gta-nullable-slot-reset-startup-v2'
    out=BASE/'nullable-slot-reset-progress-comparison-v1.json';assert not out.exists()
    inputs=(prior/'receipt.json',prior/'reentry.stdout',current/'receipt.json',current/'reentry.stdout',
            BASE/'nullable-slot-reset-qualified-v1/receipt.json',BASE/'nullable-slot-path-inventory-v2.json')
    r=dict(status='INCOMPLETE',sourceSHA256={'Scripts/compare_jsnow_nullable_slot_progress.py':sha(Path(__file__))},
        evidenceSHA256={str(p.relative_to(ROOT)):sha(p)for p in inputs},
        changedAddressesAloneAreCorrectnessProof=False,wholeWindowsOracle=False,gameplay=False,phoneUsed=False)
    try:
        before,after=read(prior/'receipt.json'),read(current/'receipt.json')
        assert before['stage']==after['stage']=='complete'
        assert after['status']=='ORIGINAL_GTA_NULLABLE_SLOT_RESET_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
        assert after['comparison']['allPriorAPIRecordsCompared'] and after['comparison']['priorAPIRecordsCompared']==33103
        assert after['previousStartupReceiptSHA256']==sha(prior/'receipt.json')
        assert before['gameSHA256']==after['gameSHA256']
        assert after['hostBuildExecuted'] and not after['buildReusedNotRerun']
        assert before['result']==read(prior/'reentry.stdout') and after['result']==read(current/'reentry.stdout')
        a,b=before['result'],after['result']
        assert a['status']==10 and a['resumeAddress']=='0x1407d5080'
        assert not b['apiTraceTruncated'] and not b['observationWallLimitReached'] and not b['interpreterInstructions']
        for key in ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions'):
            assert before[key]==after[key]
        left,right=index(a['sliceSamples']),index(b['sliceSamples']);common=sorted(set(left)&set(right))
        matched=[];changed=[]
        for key in common:
            d=difference(left[key],right[key]);entry=dict(nativeUnits=key[0],apiDispatches=key[1])
            if d:changed.append(dict(**entry,differences=d))
            else:matched.append(entry)
        assert common
        final_a,final_b=a['sliceSamples'][-1],b['sliceSamples'][-1]
        r.update(status='ORIGINAL_STARTUP_SAMPLES_COMPARED_WITH_REPORTED_DIFFERENCES_NOT_GAMEPLAY' if changed else
            'ORIGINAL_STARTUP_COMMON_SAMPLES_BYTE_EQUAL_NEW_BOUNDARY_REPORTED_NOT_GAMEPLAY',
            priorReceiptSHA256=sha(prior/'receipt.json'),currentReceiptSHA256=sha(current/'receipt.json'),
            commonCheckpoints=len(common),byteEqualSamples=matched,changedSamples=changed,
            previousOnlyCheckpoints=[list(k)for k in sorted(set(left)-set(right))],
            currentOnlyCheckpoints=[list(k)for k in sorted(set(right)-set(left))],
            finalBoundaryComparison={k:dict(previous=a[k],current=b[k]) for k in ('status','resumeAddress','nativeInstructions','apiCalls','apiTraceTruncated','observationWallLimitReached')},
            finalSnapshotDifferences=difference(final_a,final_b),
            finalSnapshotDifferenceIsDifferentProgramPoint=True,
            additionalBackendRecords=after['additionalBackendRecords'],
            nativeBudgetDelta=after['nativeBudgetDelta'],apiDispatchDelta=after['apiDispatchDelta'],
            independentlyQualifiedBodyNotWholeGame=True,
            executedPerInstructionTraceForNewRoutineAvailable=False,
            startupComplete=after['startupComplete'],graphicsInitialized=after['graphicsInitialized'],
            gameFrameProduced=after['gameFrameProduced'])
        assert all(sha(ROOT/n)==v for n,v in r['evidenceSHA256'].items())
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:out.write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in ('status','commonCheckpoints','nativeBudgetDelta','apiDispatchDelta')}))

if __name__=='__main__':main()
