#!/usr/bin/env python3
"""Verify unchanged-prefix comparison and explicit rejection of altered evidence."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from compare_jsnow_initializer_progress import compare_prefix

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    path=BASE/'gta-cpuid-startup-v1/receipt.json';old=read(path)
    manifest_path=BASE/'gta-cpuid-code-v1/prepared/manifest.json';manifest=read(manifest_path)
    proof_path=BASE/'terminal-comparison-v1.json';proof=read(proof_path)
    assert proof['captureReceiptSHA256']==sha(path)and proof['manifestSHA256']==sha(manifest_path)
    assert len(proof['changedEvidenceRejected'])==12
    self_result=compare_prefix(old,old,manifest);rejected=[]
    for label in ('decodeInput','decodeOutput','encodingCarry','heapAllocation','unrelatedApi','error',
                  'cpuProfile','instructionCeiling','guestCheckpoint','earlyMemory','earlyRegister','caller'):
        bad=copy.deepcopy(old);result=bad['result']
        if label=='decodeInput':result['apiTrace'][217]['arguments'][0]='0x0'
        elif label=='decodeOutput':result['apiTrace'][218]['raxAfter']='0x0'
        elif label=='encodingCarry':result['apiTrace'][221]['raxBefore']='0x0'
        elif label=='heapAllocation':result['apiTrace'][212]['raxAfter']='0x72002268'
        elif label=='unrelatedApi':result['apiTrace'][219]['raxAfter']='0x0'
        elif label=='error':result['apiTrace'][217]['lastErrorAfter']=5
        elif label=='cpuProfile':bad['ownerCPUProfile']['leaf1'][2]^=1
        elif label=='instructionCeiling':bad['instructionCeiling']+=1
        elif label=='guestCheckpoint':bad['guestCheckpointRestored']=True
        elif label=='earlyMemory':
            m=result['sliceSamples'][0]['stackMemory'];raw=bytearray.fromhex(m['hex']);raw[0]^=1;m['hex']=raw.hex()
        elif label=='earlyRegister':result['sliceSamples'][0]['registers'][0]='0x1'
        else:result['apiTrace'][217]['ip']='0x1417f7ffe'
        try:compare_prefix(old,bad,manifest)
        except AssertionError:rejected.append(label)
        else:raise AssertionError('Changed startup prefix admitted '+label)
    for n,d in proof['sourceSHA256'].items():assert sha(ROOT/n)==d,n
    names=set(proof['sourceSHA256'])|{'Scripts/compare_jsnow_initializer_progress.py','Scripts/check_jsnow_initializer_progress_comparison.py'}
    record=dict(status='INITIALIZER_PREFIX_COMPARISON_QUALIFIED_OTHER_FIELDS_STRICT_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(path),terminalComparisonChecksSHA256=sha(proof_path),
        manifestSHA256=sha(manifest_path),selfComparison=self_result,changedEvidenceRejected=rejected,
        sourceSHA256={n:sha(ROOT/n)for n in names},nativeRunRepeated=False,gameplayQualified=False,phoneUsed=False)
    with a.output.open('x')as f:f.write(json.dumps(record,indent=2)+'\n')
    print(json.dumps(dict(status=record['status'],rejections=len(rejected))))

if __name__=='__main__':main()
