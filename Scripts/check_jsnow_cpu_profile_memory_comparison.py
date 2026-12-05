#!/usr/bin/env python3
"""Check exact known SYSTEM_INFO copies; reject adjacent and malformed state."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from compare_jsnow_cpu_profile_memory import compare_prefix
from compare_jsnow_cpu_profile import system_info

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(path):return json.loads(path.read_bytes())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    capture=BASE/'gta-initializer-register-startup-v1/receipt.json';old=read(capture)
    checks_path=BASE/'cpuid-v2/receipt.json';checks=read(checks_path)
    assert checks['status']=='BOUNDED_CPUID_AND_EXPLICIT_MAC_REFERENCE_PROFILE_QUALIFIED_NOT_COMPLETE_ISA_OR_GAMEPLAY'
    assert checks['captureReceiptSHA256']==sha(capture)
    m=read(BASE/'gta-cpuid-code-v1/prepared/manifest.json');profile=checks['referenceProfile']
    new=copy.deepcopy(old);new['ownerCPUProfile']=profile
    new['result']['apiTrace'][0]['outputAfter']['hex']=system_info(profile).hex()
    for sample in new['result']['sliceSamples'][:8]:
        memory=sample['stackMemory'];data=bytearray.fromhex(memory['hex']);offset=0x7000fd80-int(memory['address'],16)
        assert data[offset:offset+48]==system_info(None)
        data[offset:offset+48]=system_info(profile);memory['hex']=data.hex()
    result=compare_prefix(old,new,m,profile)
    assert result['backendPrefixRecordsCompared']==215 and len(result['declaredCpuIdentitySnapshotProofs'])==8
    rejected=[]
    for label in ('wrongIdentity','otherRecordByte','adjacentByte','wrongAddress','wrongInstructionCount',
                  'truncatedRecord','missingSample','otherRegister','apiOutput','differentProfile'):
        bad=copy.deepcopy(new);sample=bad['result']['sliceSamples'][0];mem=sample['stackMemory']
        data=bytearray.fromhex(mem['hex']);offset=0x7000fd80-int(mem['address'],16)
        if label in ('wrongIdentity','otherRecordByte','adjacentByte'):
            data[offset+{'wrongIdentity':46,'otherRecordByte':4,'adjacentByte':48}[label]]^=1;mem['hex']=data.hex()
        elif label=='wrongAddress':mem['address']=hex(int(mem['address'],16)+1)
        elif label=='wrongInstructionCount':sample['instructions']+=1
        elif label=='truncatedRecord':mem['hex']=data[:offset+47].hex();mem['bytes']=len(bytes.fromhex(mem['hex']))
        elif label=='missingSample':del bad['result']['sliceSamples'][0]
        elif label=='otherRegister':sample['registers'][12]='0x1'
        elif label=='apiOutput':bad['result']['apiTrace'][212]['raxAfter']='0x0'
        else:bad['ownerCPUProfile']['leaf1'][2]^=1
        try:compare_prefix(old,bad,m,profile)
        except (AssertionError,KeyError,IndexError):rejected.append(label)
        else:raise AssertionError('Invalid profile memory evidence admitted '+label)
    names=['Scripts/check_jsnow_cpu_profile_memory_comparison.py','Scripts/compare_jsnow_cpu_profile_memory.py',
           'Scripts/compare_jsnow_cpu_profile.py','Scripts/compare_jsnow_pointer_encoding.py',
           'Scripts/compare_jsnow_global_cookie_startup.py','Scripts/replay_jsnow_startup_window.py',
           'Scripts/analyze_jsnow_spin_transition.py']
    report=dict(status='EXACT_COMPLETE_CPU_IDENTITY_STACK_COPIES_QUALIFIED_OTHER_MEMORY_STRICT_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(capture),checksReceiptSHA256=sha(checks_path),
        manifestSHA256=sha(BASE/'gta-cpuid-code-v1/prepared/manifest.json'),
        controls=['synthetic declared profile with actual eight complete output locations',*['rejected '+s for s in rejected]],
        actualSecondProcessCompared=False,rawEvidenceModified=False,runtimeChanged=False,phoneUsed=False,
        gameFrameProduced=False,proofs=result['declaredCpuIdentitySnapshotProofs'],
        sourceSHA256={n:sha(ROOT/n) for n in names})
    a.output.mkdir(parents=True,exist_ok=False)
    (a.output/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],controls=len(report['controls']))))

if __name__=='__main__':main()
