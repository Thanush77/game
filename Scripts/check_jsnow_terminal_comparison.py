#!/usr/bin/env python3
"""Qualify terminal comparison using preserved actual GTA evidence and corruptions."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from compare_jsnow_terminal_observation import compare

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    capture=BASE/'gta-cpuid-startup-v1/receipt.json';old=read(capture)
    verified=BASE/'cpuid-startup-transition-v1.json';analysis=read(verified)
    assert analysis['captureReceiptSHA256']==sha(capture)
    assert analysis['status']=='ORIGINAL_GTA_CPU_QUERY_CONTINUATION_VERIFIED_WITH_DECLARED_MODEL_CHANGE_NOT_GAMEPLAY'
    manifest_path=BASE/'gta-cpuid-code-v1/prepared/manifest.json';manifest=read(manifest_path)
    assert sha(manifest_path)==old['manifestSHA256']
    accepted=compare(old,old,manifest);rejected=[]
    for label in ('decodeInput','decodeResult','encodingCarry','terminalRegister','terminalClock','terminalOtherMemory',
                  'finalTargetBytes','cookieWitness','cpuProfile','instructionLimit','differentBoundary','changedOtherApi'):
        bad=copy.deepcopy(old);result=bad['result']
        if label=='decodeInput':result['apiTrace'][217]['arguments'][0]='0x0'
        elif label=='decodeResult':result['apiTrace'][218]['raxAfter']='0x0'
        elif label=='encodingCarry':result['apiTrace'][221]['raxBefore']='0x0'
        elif label=='terminalRegister':result['sliceSamples'][-1]['registers'][10]='0x2'
        elif label=='terminalClock':
            memory=result['sliceSamples'][-1]['stackMemory'];raw=bytearray.fromhex(memory['hex'])
            raw[0x7000ffc0-int(memory['address'],16)]^=1;memory['hex']=raw.hex()
        elif label=='terminalOtherMemory':
            memory=result['finalCodeObservation']['stackMemory'];raw=bytearray.fromhex(memory['hex']);raw[0]^=1;memory['hex']=raw.hex()
        elif label=='finalTargetBytes':result['finalCodeObservation']['imageProbes'][0]['hex']='00'*32
        elif label=='cookieWitness':result['textCookieWitnessesAtStop'][0]['hex']='00'*8
        elif label=='cpuProfile':bad['ownerCPUProfile']['leaf1'][2]^=1
        elif label=='instructionLimit':bad['instructionCeiling']+=1
        elif label=='differentBoundary':result['nativeInstructions']+=1
        else:result['apiTrace'][219]['raxAfter']='0x0'
        try:compare(old,bad,manifest)
        except AssertionError:rejected.append(label)
        else:raise AssertionError('Altered terminal evidence admitted: '+label)
    names=set(analysis['sourceSHA256'])|{'Scripts/compare_jsnow_terminal_observation.py','Scripts/check_jsnow_terminal_comparison.py'}
    for n,d in analysis['sourceSHA256'].items():assert sha(ROOT/n)==d,n
    r=dict(status='SAME_PROFILE_TERMINAL_COMPARISON_QUALIFIED_WITH_RELATIONSHIPS_OTHER_STATE_STRICT_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(capture),analysisSHA256=sha(verified),manifestSHA256=sha(manifest_path),
        sourceSHA256={n:sha(ROOT/n)for n in names},selfComparison=accepted,changedEvidenceRejected=rejected,
        nativeGameReplayed=False,gameplayQualified=False,phoneUsed=False)
    with a.output.open('x')as f:f.write(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],changedEvidenceRejections=len(rejected))))

if __name__=='__main__':main()
