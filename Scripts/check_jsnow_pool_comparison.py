#!/usr/bin/env python3
"""Reject altered two-stage observation and established-record comparison evidence."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from compare_jsnow_pool_observation import compare_prefix,POLICY
from prepare_jsnow_allocation_helper import verify
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    prior=BASE/'gta-metadata-list-startup-v1';before=read(prior/'receipt.json');verify(prior,before)
    prepared=BASE/'gta-metadata-list-code-v1/prepared/manifest.json';m=read(prepared)
    baseline=read(BASE/'gta-cpuid-startup-v1/receipt.json');anchor=read(BASE/'gta-vm-forwarder-startup-v1/receipt.json')
    foundation=read(BASE/'gta-allocation-helper-startup-v1/receipt.json')
    after=copy.deepcopy(before);after['stagedObservationChange']=copy.deepcopy(POLICY);r=after['result']
    c=next(c for c in after['commands']if Path(c[0]).name=='caffeinate');c.append(str(0x1108))
    # Explicit comparison-only fixture, not a measured new GTA return snapshot.
    r.update(orderedObservationStages=True,prefixTargetReached=True,prefixTargetInstructions=r['targetInstructions'],followupAnchorRVA='0x1108')
    r['targetInstructions']+=725000;r['nativeInstructions']=r['targetInstructions']+1000000
    r['sliceSamples'][-1]['instructions']=r['nativeInstructions']
    sample=copy.deepcopy(r['sliceSamples'][-2]);sample.update(instructions=r['targetInstructions'],ip='0x140001108',apiCalls=242)
    sample['registers'][0]='0x141f1b4d0';r['sliceSamples'].insert(-1,sample)
    valid=compare_prefix(baseline,anchor,foundation,before,after,m);rejected=[]
    labels=('wrongAnchorRVA','wrongAnchorCommand','wrongPrefixCounter','wrongAnchorCounter','missingPrefixSample',
        'wrongAnchorOwner','wrongAnchorCallCount','wrongFollowup','changedGlobal','changedWall','changedCPU',
        'skippedInstructions','changedFirstAPI','changedFirstPoolVM','wrongCallback','wrongEncodedEnd',
        'wrongDecodedArgument','wrongHeapSize','changedLastVM','changedProtectionOutput','changedReason','wrongFinalCount')
    for label in labels:
        bad=copy.deepcopy(after);b=bad['result'];cmd=next(c for c in bad['commands']if Path(c[0]).name=='caffeinate')
        if label=='wrongAnchorRVA':b['followupAnchorRVA']='0x0'
        elif label=='wrongAnchorCommand':cmd[-1]='0'
        elif label=='wrongPrefixCounter':b['prefixTargetInstructions']+=1
        elif label=='wrongAnchorCounter':b['targetInstructions']+=1
        elif label=='missingPrefixSample':b['sliceSamples'].pop(33)
        elif label=='wrongAnchorOwner':b['sliceSamples'][-2]['registers'][0]='0x0'
        elif label=='wrongAnchorCallCount':b['sliceSamples'][-2]['apiCalls']=243
        elif label=='wrongFollowup':b['followupInstructionLimit']+=1
        elif label=='changedGlobal':bad['instructionCeiling']+=1
        elif label=='changedWall':bad['nativeWallSeconds']+=1
        elif label=='changedCPU':bad['ownerCPUProfile']={}
        elif label=='skippedInstructions':bad['originalGuestInstructionsSkipped']=1
        elif label=='changedFirstAPI':b['apiTrace'][0]['raxAfter']='0x0'
        elif label=='changedFirstPoolVM':b['apiTrace'][238]['raxAfter']='0x0'
        elif label=='wrongCallback':b['apiTrace'][243]['arguments'][0]='0x0'
        elif label=='wrongEncodedEnd':b['apiTrace'][251]['raxAfter']='0x0'
        elif label=='wrongDecodedArgument':b['apiTrace'][247]['arguments'][0]='0x0'
        elif label=='wrongHeapSize':b['apiTrace'][249]['raxAfter']='0x0'
        elif label=='changedLastVM':b['apiTrace'][255]['arguments'][1]='0x40001000'
        elif label=='changedProtectionOutput':b['apiTrace'][256]['outputAfter']['hex']='01000000'
        elif label=='changedReason':bad['stagedObservationChange']['reason']='claim progress'
        else:b['sliceSamples'][-1]['instructions']-=1
        try:compare_prefix(baseline,anchor,foundation,before,bad,m)
        except AssertionError:rejected.append(label)
        else:raise AssertionError('Altered evidence accepted: '+label)
    out=dict(status='TWO_STAGE_OBSERVATION_AND_257_RECORD_COMPARISON_QUALIFIED_NOT_GAMEPLAY',captureReceiptSHA256=sha(prior/'receipt.json'),
        manifestSHA256=sha(prepared),comparisonOnlyFixtureNotNewExecution=True,rawEvidenceModified=False,
        validComparison=valid,alteredEvidenceRejected=rejected,sourceSHA256={n:sha(ROOT/n)for n in (
            'Scripts/check_jsnow_pool_comparison.py','Scripts/compare_jsnow_pool_observation.py')})
    with a.output.open('x')as f:f.write(json.dumps(out,indent=2)+'\n')
    print(json.dumps(dict(status=out['status'],alteredEvidenceRejected=len(rejected))))
if __name__=='__main__':main()
