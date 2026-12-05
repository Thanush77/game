#!/usr/bin/env python3
"""Check actual object setup and derive the captured, not-yet-executed VM request."""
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
    assert a['resumeAddress']=='0x1412de060'and b['status']==10 and b['resumeAddress']==b['stopTarget']=='0x1412e9c30'
    assert b['nativeInstructions']-a['nativeInstructions']==93 and b['apiCalls']-a['apiCalls']==1
    assert not b['interpreterInstructions']and not b['observationWallLimitReached']and not b['apiTraceTruncated']
    assert len(a['apiTrace'])==223 and len(b['apiTrace'])==224
    call=b['apiTrace'][223]
    assert call['call']==224 and call['ip']=='0x1412de0f3'and call['function']=='InitializeCriticalSectionAndSpinCount'
    assert call['library']=='kernel32.dll'and call['handled']==1 and call['raxAfter']=='0x1'
    assert call['arguments'][:2]==['0x141f1b498','0x3e8']and call['lastErrorBefore']==call['lastErrorAfter']==0
    for name,data in (('outputBefore',bytes(40)),('outputAfter',b'\xff'*12+bytes(28))):
        view=call[name];assert view['address']=='0x141f1b498'and view['readable']and view['bytes']==40
        assert bytes.fromhex(view['hex'])==data
    assert after['ownerCPUProfile']['leaf1'][1]>>16==1 # Declared single-processor guest.
    final=b['sliceSamples'][-1];regs=list(map(lambda v:int(v,16),final['registers']))
    assert regs==[1,0x1d200000,0,0x141f19190,0x7000fec8,1,0x1d200000,1,0x2004,1,1,0x141f19490,0,0,0,0]
    assert final['flags']&0x8c5==0x44
    memory=final['stackMemory'];raw=bytes.fromhex(memory['hex']);assert memory['readable']and len(raw)==memory['bytes']
    saved=[]
    for address,value in ((0x7000fec8,0x1412de11c),(0x7000fef0,0),(0x7000fef8,0x14000109c),
                          (0x7000ff00,0x1419b0ee0),(0x7000ff08,0),(0x7000ff10,0),
                          (0x7000ff18,0x1419c0ac8),(0x7000ff38,0x14194df5d)):
        offset=address-int(memory['address'],16);assert 0<=offset<=len(raw)-8
        assert int.from_bytes(raw[offset:offset+8],'little')==value
        saved.append(dict(address=hex(address),value=hex(value)))
    terminal=b['terminalImageObservation'];assert terminal['cpuResultAndSnapshotUnchanged']
    entries=terminal['windows'];assert entries[0]==entries[1]
    code=entries[0];assert code['requestAdmitted']and code['window']['readable']and code['window']['bytes']==4096
    assert code['window']['address']==b['resumeAddress']
    captured=bytes.fromhex(code['window']['hex']);assert len(captured)==4096
    assert captured[:65].hex()=='48895c2408574883ec20488db9ff0f0000b800f0ffff41b9040000004823f8f6da451bc0488d970010000033c94181e0000020004181c800300000ff1583a95e00'
    object_view=entries[3];assert object_view['requestAdmitted']and object_view['window']['readable']
    assert int(object_view['window']['address'],16)==regs[3]and object_view['window']['bytes']==256
    installed=int.from_bytes(bytes.fromhex(object_view['window']['hex'])[:8],'little')
    op=manifest['operations'][str(0x12de079)]
    assert op['bytes']==op['guardExpectedBytes']=='488d0560d18600'
    assert installed==0x1412de079+op['length']+op['displacement']==0x141b4b1e0
    # Request arithmetic is derived from captured machine code and the actual
    # wrapper-entry inputs, not from an observed VirtualAlloc API invocation.
    rounded=(regs[1]+4095)&0xfffff000
    flags=((-int((regs[2]&255)!=0))&0x200000)|0x3000
    assert rounded==0x1d200000 and flags==0x3000
    return dict(actualNewApiCall=call,stackWords=saved,allFinalGeneralRegistersChecked=True,
        definedArithmeticFlagsChecked=True,installedOriginalImagePointer=hex(installed),installedPointerTypeIndependentlyVerified=False,
        nextActualStop=b['resumeAddress'],nextLiveBytes=len(captured),
        derivedCandidateVirtualAlloc=dict(address='0x0',bytes=rounded+4096,allocationType=hex(flags),protection='0x4'),
        derivedCandidateGuardPage=dict(offsetFromSuccessfulAllocation=rounded,bytes=4096,protection='0x1'),
        candidateApiRequestsActuallyExecuted=False,virtualAllocationPerformed=False,
        completeObjectStateVerified=False,windowsExecutionOracle=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('capture','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();after=read(a.capture);previous=BASE/'gta-live-initializer-startup-v1/receipt.json';before=read(previous)
    baseline=read(BASE/'gta-cpuid-startup-v1/receipt.json')
    prepared=BASE/'gta-live-initializer-code-v2';recipe=read(prepared/'receipt.json');manifest=read(prepared/'prepared/manifest.json')
    assert after['status']=='ORIGINAL_GTA_INITIALIZER_GUARDED_CONTINUATION_OBSERVED_NOT_GAMEPLAY'and not after.get('failure')
    assert recipe['additionalObservedStepReceiptSHA256']==sha(previous)
    assert after['preparedReceiptSHA256']==sha(prepared/'receipt.json')and after['manifestSHA256']==sha(prepared/'prepared/manifest.json')
    for directory,record in ((a.capture.parent,after),(prepared,recipe)):
        for n,d in record['artifactSHA256'].items():assert sha(directory/n)==d,n
        for n,d in record['sourceSHA256'].items():assert sha(ROOT/n)==d,n
    assert read(a.capture.parent/'reentry.stdout')==after['result']
    assert compare_prefix(baseline,after,manifest)==after['comparison']
    findings=inspect(before,after,manifest);rejected=[]
    for label in ('wrongSpinInput','falseApiSuccess','wrongObjectOutput','wrongRegister','wrongReturn',
                  'changedCapturedWrapper','changedObjectPointer','changedCount'):
        bad=copy.deepcopy(after);result=bad['result']
        if label=='wrongSpinInput':result['apiTrace'][223]['arguments'][1]='0x0'
        elif label=='falseApiSuccess':result['apiTrace'][223]['handled']=0
        elif label=='wrongObjectOutput':result['apiTrace'][223]['outputAfter']['hex']='00'*40
        elif label=='wrongRegister':result['sliceSamples'][-1]['registers'][1]='0x0'
        elif label=='wrongReturn':
            m=result['sliceSamples'][-1]['stackMemory'];raw=bytearray.fromhex(m['hex']);raw[0x7000fec8-int(m['address'],16)]^=1;m['hex']=raw.hex()
        elif label=='changedCapturedWrapper':result['terminalImageObservation']['windows'][0]['window']['hex']='90'*4096
        elif label=='changedObjectPointer':
            m=result['terminalImageObservation']['windows'][3]['window'];m['hex']='00'*8+m['hex'][16:]
        else:result['nativeInstructions']+=1
        try:inspect(before,bad,manifest)
        except AssertionError:rejected.append(label)
        else:raise AssertionError('Changed constructor evidence admitted '+label)
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe';assert sha(decoder)==manifest['decoderSHA256']
    v=after['result']['terminalImageObservation']['windows'][0]['window']
    candidate=decode_prefix(decoder,int(v['address'],16),bytes.fromhex(v['hex']))
    imports=[]
    for item in candidate:
        op=item['decoded']
        if op['opcode']==255 and op['ripRelative']:
            slot=int(item['address'],16)-0x140000000+op['length']+op['displacement']
            imports.append(dict(address=item['address'],bytes=item['bytes'],slotRVA=slot,entry=manifest['imports'][str(slot)]))
    assert [v['entry']['name']for v in imports]==['VirtualAlloc','VirtualProtect']
    report=dict(status='ACTUAL_GTA_OBJECT_SETUP_AND_LOCK_VERIFIED_NEXT_VM_WRAPPER_CAPTURED_NOT_EXECUTED',
        previousReceiptSHA256=sha(previous),captureReceiptSHA256=sha(a.capture),manifestSHA256=after['manifestSHA256'],
        findings=findings,candidateWrapperInstructions=candidate,candidateImports=imports,changedEvidenceRejected=rejected,
        nativeBudgetDeltaFromPrevious=93,apiDispatchDeltaFromPrevious=1,nativeBudgetDeltaFromCpuidBaseline=109,
        rawEvidenceModified=False,originalGamePatched=False,runtimeChanged=False,startupComplete=False,
        graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,phoneUsed=False,
        fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False,
        primaryReferences=['https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-initializecriticalsectionandspincount',
                           'https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualalloc'],
        sourceSHA256={**after['sourceSHA256'],'Scripts/inspect_jsnow_initializer_memory_boundary.py':sha(Path(__file__).resolve())})
    with a.output.open('x')as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],nextAddress=findings['nextActualStop'],candidateVirtualAlloc=findings['derivedCandidateVirtualAlloc'])))

if __name__=='__main__':main()
