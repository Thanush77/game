#!/usr/bin/env python3
"""Qualify the CPU-model output comparison before another original replay."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from compare_jsnow_cpu_profile import compare_prefix,system_info
from compare_jsnow_pointer_encoding import compare_prefix as pointer_prefix

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(path):return json.loads(path.read_bytes())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--checks',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    proof=read(a.checks);assert proof['status']=='BOUNDED_CPUID_AND_EXPLICIT_MAC_REFERENCE_PROFILE_QUALIFIED_NOT_COMPLETE_ISA_OR_GAMEPLAY'
    capture=BASE/'gta-initializer-register-startup-v1/receipt.json';before=read(capture)
    m=read(BASE/'gta-cpuid-code-v1/prepared/manifest.json');profile=proof['referenceProfile']
    assert proof['captureReceiptSHA256']==sha(capture)
    assert pointer_prefix(before,before,m)['backendPrefixRecordsCompared']==215
    after=copy.deepcopy(before);after['ownerCPUProfile']=profile
    after['result']['apiTrace'][0]['outputAfter']['hex']=system_info(profile).hex()
    result=compare_prefix(before,after,m,profile)
    assert result['backendPrefixRecordsCompared']==215
    rejected=[]
    for label in ('wrongRevision','changedOtherOutputByte','changedArgument','changedError','unhandled',
                  'changedModelFeature','changedOtherResult','changedMemory'):
        bad=copy.deepcopy(after);call=bad['result']['apiTrace'][0]
        if label in ('wrongRevision','changedOtherOutputByte'):
            data=bytearray.fromhex(call['outputAfter']['hex']);data[46 if label=='wrongRevision' else 4]^=1
            call['outputAfter']['hex']=data.hex()
        elif label=='changedArgument':call['arguments'][1]='0x1'
        elif label=='changedError':call['lastErrorAfter']=1
        elif label=='unhandled':call['handled']=0
        elif label=='changedModelFeature':bad['ownerCPUProfile']['leaf1'][2]^=1
        elif label=='changedOtherResult':bad['result']['apiTrace'][212]['raxAfter']='0x0'
        else:bad['result']['sliceSamples'][0]['stackMemory']['hex']='00'
        try:compare_prefix(before,bad,m,profile)
        except (AssertionError,KeyError):rejected.append(label)
        else:raise AssertionError('Changed evidence admitted '+label)
    names=['Scripts/check_jsnow_cpu_profile_comparison.py','Scripts/compare_jsnow_cpu_profile.py',
           'Scripts/compare_jsnow_pointer_encoding.py','Scripts/compare_jsnow_global_cookie_startup.py',
           'Scripts/replay_jsnow_startup_window.py','Scripts/analyze_jsnow_spin_transition.py']
    report=dict(status='DECLARED_CPU_IDENTITY_OUTPUT_COMPARISON_QUALIFIED_OTHER_STATE_STRICT_NOT_GAMEPLAY',
        checksReceiptSHA256=sha(a.checks),captureReceiptSHA256=sha(capture),
        manifestSHA256=sha(BASE/'gta-cpuid-code-v1/prepared/manifest.json'),
        controls=['actual215record self comparison','synthetic declared profile change only',*['rejected '+s for s in rejected]],
        actualSecondProcessCompared=False,rawEvidenceModified=False,runtimeChanged=False,gameplayQualified=False,
        sourceSHA256={name:sha(ROOT/name) for name in names})
    a.output.mkdir(parents=True,exist_ok=False)
    (a.output/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],controls=len(report['controls']))))

if __name__=='__main__':main()
