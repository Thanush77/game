#!/usr/bin/env python3
"""Inspect actual GTA VM calls, shared page state and the next real boundary."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from compare_jsnow_initializer_progress import compare_prefix
from inspect_jsnow_initializer_images import decode_prefix

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def inspect(before,after,manifest):
    a,b=before['result'],after['result']
    assert a['resumeAddress']=='0x1412e9c30'and a['status']==10
    assert not b['interpreterInstructions']and not b['apiTraceTruncated']and not b['observationWallLimitReached']
    assert b['nativeInstructions']>a['nativeInstructions']and b['apiCalls']>a['apiCalls']
    trace=b['apiTrace'];assert len(trace)>=226 and trace[223]==a['apiTrace'][223]
    allocation,protection=trace[224:226]
    for call,ip,name in ((allocation,'0x1412e9c6b','VirtualAlloc'),(protection,'0x1412e9c8d','VirtualProtect')):
        assert call['ip']==ip and call['function']==name and call['library']=='kernel32.dll'and call['handled']==1
        op=manifest['operations'][str(int(ip,16)-0x140000000)]
        assert op['bytes']==op['guardExpectedBytes']and manifest['imports'][str(op['importSlot'])]['name']==name
        assert call['lastErrorBefore']==call['lastErrorAfter']==0
    assert allocation['call']==225 and allocation['arguments']==['0x0','0x1d201000','0x3000','0x4']
    address=int(allocation['raxAfter'],16);assert address==0x3000000000
    assert protection['call']==226 and protection['arguments'][:3]==[hex(address+0x1d200000),'0x1000','0x1']
    assert protection['raxAfter']=='0x1'
    old=protection['outputAfter'];assert old['readable']and old['bytes']==4 and old['hex']=='04000000'
    assert old['address']==protection['arguments'][3]
    vm=b['virtualMemoryAtStop']['observedAllocations'];first=vm[0]
    assert first['call']==225 and first['address']==hex(address)and first['requestedBytes']==0x1d201000
    q,tail=first['queries']
    assert q==dict(valid=True,base=hex(address),allocation=hex(address),bytes=0x1d200000,
                   initial=4,state=0x1000,protection=4,type=0x20000)
    assert tail==dict(valid=True,base=hex(address+0x1d200000),allocation=hex(address),bytes=4096,
                      initial=4,state=0x1000,protection=1,type=0x20000)
    windows=first['sampleWindows'];assert len(windows)==3
    for w,wanted in zip(windows,[address,address+0x1d200000-32,address+0x1d200000],strict=True):
        assert w['address']==hex(wanted)and w['bytes']==32
        assert len(bytes.fromhex(w['hex']))==(32 if w['readable']else 0)
    assert windows[0]['readable']and windows[1]['readable']and not windows[2]['readable']and not windows[2]['hex']
    assert b['terminalImageObservation']['cpuResultAndSnapshotUnchanged']
    return dict(actualAllocation=allocation,actualProtection=protection,actualSharedMemoryAtStop=first,
        priorCriticalSectionRecord224Compared=True,successfulActualVmCalls=True,
        nativeBudgetDelta=b['nativeInstructions']-a['nativeInstructions'],apiDispatchDelta=b['apiCalls']-a['apiCalls'],
        terminalMemorySamplesAreInitialContentOracle=False,windowsExecutionOracle=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    after=read(a.capture);before=read(BASE/'gta-live-initializer-startup-v2/receipt.json')
    prepared=BASE/'gta-vm-wrapper-code-v1';recipe=read(prepared/'receipt.json');manifest=read(prepared/'prepared/manifest.json')
    proof_path=BASE/'virtual-memory-v4/receipt.json';proof=read(proof_path)
    assert after['status']=='ORIGINAL_GTA_INITIALIZER_GUARDED_CONTINUATION_OBSERVED_NOT_GAMEPLAY'and not after.get('failure')
    assert after['virtualMemoryQualificationSHA256']==recipe['virtualMemoryQualificationSHA256']==sha(proof_path)
    assert after['preparedReceiptSHA256']==sha(prepared/'receipt.json')and after['manifestSHA256']==sha(prepared/'prepared/manifest.json')
    for folder,record in ((a.capture.parent,after),(prepared,recipe),(proof_path.parent,proof)):
        for n,d in record['artifactSHA256'].items():assert sha(folder/n)==d,n
        for n,d in record['sourceSHA256'].items():assert sha(ROOT/n)==d,n
    assert read(a.capture.parent/'reentry.stdout')==after['result']
    baseline=read(BASE/'gta-cpuid-startup-v1/receipt.json');assert compare_prefix(baseline,after,manifest)==after['comparison']
    findings=inspect(before,after,manifest);rejected=[]
    for label in ('wrongAllocationSize','falseAllocation','wrongProtectedAddress','falseProtection',
                  'wrongOldProtection','wrongQueryState','readableGuard','changedPriorCall'):
        bad=copy.deepcopy(after);r=bad['result'];calls=r['apiTrace'];vm=r['virtualMemoryAtStop']['observedAllocations'][0]
        if label=='wrongAllocationSize':calls[224]['arguments'][1]='0x1000'
        elif label=='falseAllocation':calls[224]['raxAfter']='0x0'
        elif label=='wrongProtectedAddress':calls[225]['arguments'][0]='0x3000000000'
        elif label=='falseProtection':calls[225]['raxAfter']='0x0'
        elif label=='wrongOldProtection':calls[225]['outputAfter']['hex']='01000000'
        elif label=='wrongQueryState':vm['queries'][0]['state']=0x2000
        elif label=='readableGuard':vm['sampleWindows'][2]['readable']=True
        else:calls[223]['handled']=0
        try:inspect(before,bad,manifest)
        except AssertionError:rejected.append(label)
        else:raise AssertionError('Altered VM evidence admitted: '+label)
    result=after['result'];next_code=[]
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe';assert sha(decoder)==manifest['decoderSHA256']
    window=result['terminalImageObservation']['windows'][0]
    if window['requestAdmitted']and window['window']['readable']:
        v=window['window'];next_code=decode_prefix(decoder,int(v['address'],16),bytes.fromhex(v['hex']))
    report=dict(status='ACTUAL_GTA_VM_ALLOCATION_AND_NOACCESS_TAIL_VERIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(a.capture),previousReceiptSHA256=sha(BASE/'gta-live-initializer-startup-v2/receipt.json'),
        virtualMemoryQualificationSHA256=sha(proof_path),findings=findings,changedEvidenceRejected=rejected,
        nextStatus=result['status'],nextAddress=result['resumeAddress'],nextTarget=result['stopTarget'],
        nextMissingFunction=result['missingFunction'],nextCapturedInstructions=next_code,
        originalGamePatched=False,startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,
        gameplayQualified=False,phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False,
        sourceSHA256={**after['sourceSHA256'],'Scripts/inspect_jsnow_vm_startup.py':sha(Path(__file__).resolve())})
    with a.output.open('x')as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ('status','nextStatus','nextAddress','nextTarget','nextMissingFunction')}))

if __name__=='__main__':main()
