#!/usr/bin/env python3
"""Qualify evidence comparison for exactly the reached VM-profile allocation change."""
import argparse,copy,hashlib,json
from pathlib import Path
from compare_jsnow_vm_profile_progress_v2 import compare_prefix
from jsnow_profile_provenance import verify
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    capture=BASE/'gta-second-pool-startup-v1/receipt.json';before=read(capture);verify(capture.parent,before)
    baseline=read(BASE/'gta-cpuid-startup-v1/receipt.json');anchor=read(BASE/'gta-vm-forwarder-startup-v1/receipt.json')
    foundation=read(BASE/'gta-allocation-helper-startup-v1/receipt.json');oldpool=read(BASE/'gta-metadata-list-startup-v1/receipt.json')
    m=read(BASE/'gta-metadata-list-code-v1/prepared/manifest.json');after=copy.deepcopy(before)
    after['guestVMProfile']=dict(name='mac-startup-2g',defaultBytes=0x40000000,bytes=0x80000000,macOnly=True,
        phoneProfileChanged=False,allocationAlgorithmChanged=False)
    command=next(c for c in after['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup');command.insert(2,'-DJN_PREPARED_MAC_STARTUP_VM_2G=1')
    b=after['result'];b['nativeInstructions']+=100;b['sliceSamples'][-1]['instructions']=b['nativeInstructions'];b['apiCalls']+=1
    c=b['apiTrace'][264];c['raxAfter']='0x303db20000';c['lastErrorAfter']=0
    protect=copy.deepcopy(b['apiTrace'][256]);slot=hex(int(c['stackPointer'],16)+64)
    protect.update(call=266,arguments=['0x3048720000','0x1000','0x1',slot],outputAfter=dict(address=slot,bytes=4,readable=True,hex='04000000'))
    b['apiTrace'].insert(265,protect);b['apiTrace'][266]['call']=267
    b['virtualMemoryAtStop']['observedAllocations'].append(dict(call=265,address='0x303db20000',requestedBytes=0xac01000,queries=[
        dict(valid=True,base='0x303db20000',allocation='0x303db20000',bytes=0xac00000,initial=4,state=0x1000,protection=4,type=0x20000),
        dict(valid=True,base='0x3048720000',allocation='0x303db20000',bytes=4096,initial=4,state=0x1000,protection=1,type=0x20000)]))
    valid=compare_prefix(baseline,anchor,foundation,oldpool,before,after,m);rejected=[]
    for label in ('wrongCompilerFlagPosition','wrongLimit','notMacOnly','phoneProfileChanged','allocationAlgorithmChanged','flagMissing','wrongTarget',
                  'noExecutionAdvance','oldAPIMutated','wrongCallback','wrongDecode','wrongEncode','wrongHeapSize',
                  'wrongAllocationSize','fakeNullSuccess','lostLastError','changedGuard','wrongGuardOutput','wrongGuardPointer'):
        bad=copy.deepcopy(after);r=bad['result'];t=r['apiTrace']
        if label=='wrongCompilerFlagPosition':
            c=next(c for c in bad['commands']if '-DJN_PREPARED_MAC_STARTUP_VM_2G=1'in c);c.remove('-DJN_PREPARED_MAC_STARTUP_VM_2G=1');c.insert(1,'-DJN_PREPARED_MAC_STARTUP_VM_2G=1')
        elif label=='wrongLimit':bad['guestVMProfile']['bytes']+=1
        elif label=='notMacOnly':bad['guestVMProfile']['macOnly']=False
        elif label=='phoneProfileChanged':bad['guestVMProfile']['phoneProfileChanged']=True
        elif label=='allocationAlgorithmChanged':bad['guestVMProfile']['allocationAlgorithmChanged']=True
        elif label=='flagMissing':next(c for c in bad['commands']if '-DJN_PREPARED_MAC_STARTUP_VM_2G=1'in c).remove('-DJN_PREPARED_MAC_STARTUP_VM_2G=1')
        elif label=='wrongTarget':r['targetInstructions']+=1
        elif label=='noExecutionAdvance':r['nativeInstructions']=before['result']['nativeInstructions'];r['sliceSamples'][-1]['instructions']=r['nativeInstructions']
        elif label=='oldAPIMutated':t[0]['raxAfter']='0x0'
        elif label=='wrongCallback':t[261]['arguments'][0]='0x0'
        elif label=='wrongDecode':t[259]['arguments'][0]='0x0'
        elif label=='wrongEncode':t[262]['raxAfter']='0x0'
        elif label=='wrongHeapSize':t[260]['raxAfter']='0x0'
        elif label=='wrongAllocationSize':t[264]['arguments'][1]='0x1000'
        elif label=='fakeNullSuccess':t[264]['raxAfter']='0x0'
        elif label=='lostLastError':t[264]['lastErrorAfter']=8
        elif label=='changedGuard':r['virtualMemoryAtStop']['observedAllocations'][-1]['queries'][1]['protection']=4
        elif label=='wrongGuardOutput':t[265]['outputAfter']['hex']='01000000'
        else:t[265]['arguments'][3]='0x0'
        try:compare_prefix(baseline,anchor,foundation,oldpool,before,bad,m)
        except AssertionError:rejected.append(label)
        else:raise AssertionError('Corrupt VM-profile comparison accepted: '+label)
    record=dict(status='REACHED_VM_PROFILE_CHANGE_AND_264_RECORD_PREFIX_COMPARISON_QUALIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(capture),comparisonOnlyFixtureNotActualNewAllocation=True,validComparison=valid,
        alteredEvidenceRejected=rejected,rawEvidenceModified=False,sourceSHA256={n:sha(ROOT/n)for n in(
            'Scripts/check_jsnow_vm_profile_comparison_v2.py','Scripts/compare_jsnow_vm_profile_progress.py','Scripts/compare_jsnow_vm_profile_progress_v2.py','Scripts/jsnow_profile_provenance.py')})
    with a.output.open('x')as f:f.write(json.dumps(record,indent=2)+'\n')
    print(json.dumps(dict(status=record['status'],alteredEvidenceRejected=len(rejected))))
if __name__=='__main__':main()
