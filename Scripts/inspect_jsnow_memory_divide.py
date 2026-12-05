#!/usr/bin/env python3
"""Check actual allocation-helper results against its captured original inputs.

Checks this bounded prefix, not whole-Windows equivalence. Thread-local counter
bytes are not independently sampled by the current observer; do not claim them.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
from compare_jsnow_vm_progress import compare_prefix
from inspect_jsnow_zero_initializer import word
from prepare_jsnow_memory_divide import verify

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def object_bytes(result):
    observation=result['terminalImageObservation']
    assert observation['cpuResultAndSnapshotUnchanged'] and len(observation['windows'])==12
    data=[]
    for n,view in enumerate(observation['windows'][8:]):
        w=view['window'];assert view['requestAdmitted'] and w['readable']
        assert w['address']==hex(0x141f1b4d0+n*4096) and w['bytes']==4096
        raw=bytes.fromhex(w['hex']);assert len(raw)==4096;data.append(raw)
    return b''.join(data)

def establish(baseline,anchor,before,after,manifest):
    prefix=compare_prefix(baseline,anchor,after,manifest)
    a,b=before['result'],after['result']
    assert a['resumeAddress']==a['stopTarget']=='0x1412e3ce4' and a['status']==10
    assert b['resumeAddress']==b['stopTarget']=='0x1412e3e26' and b['status']==10
    assert not b['interpreterInstructions'] and not b['observationWallLimitReached'] and not b['apiTraceTruncated']
    assert b['apiCalls']==a['apiCalls']+4 and len(b['apiTrace'])==239
    # Path expected from the observed zero slot and successful allocations.
    # These are inferred addresses, not an independently recorded step trace.
    branches={0x12e3d0a:False,0x12e3d24:False,0x12e3d34:True,0x12e3da8:True,
        0x12e3d68:False,0x12e3d7a:True,0x12e3e0b:False}
    path=[];at=0x12e3ce4
    while at!=0x12e3e26:
        op=manifest['operations'][str(at)];path.append(at)
        following=at+op['length']
        if branches.get(at):following+=op['displacement']
        at=following;assert len(path)<=54
    wrapper=[int(n)for n in manifest['operations']if 0x12e9c30<=int(n)<=0x12e9ca0]
    assert len(path)==54 and len(wrapper)==27
    assert b['nativeInstructions']-a['nativeInstructions']==len(path)+2*len(wrapper)==108
    assert after['instructionCeiling']==before['instructionCeiling']
    assert after['nativeWallSeconds']==before['nativeWallSeconds']
    assert after['processDeadlineSeconds']==before['processDeadlineSeconds']
    calls=b['apiTrace'][235:]
    input_object=object_bytes(a);options,divisor=struct.unpack_from('<QQ',input_object,0x1e0)
    assert options==0x10000000 and divisor==8192
    quotient,remainder=divmod(options,divisor)
    assert (quotient,remainder)==(32768,0)
    metadata=((quotient+0x13b)*13)&~4095
    assert metadata==0x68000
    allocation_sizes=(metadata+4096,options+4096)
    previous_maps=a['virtualMemoryAtStop']['observedAllocations']
    maps=b['virtualMemoryAtStop']['observedAllocations']
    assert len(previous_maps)==2 and len(maps)==4 and maps[:2]==previous_maps
    pointers=[]
    for i,size in enumerate(allocation_sizes):
        alloc,protect=calls[i*2:i*2+2]
        assert alloc['function']=='VirtualAlloc' and protect['function']=='VirtualProtect'
        for offset,call in enumerate((alloc,protect)):
            assert call['call']==236+i*2+offset and call['library']=='kernel32.dll'
            assert call['handled']==1 and call['nameSource']=='import'
            assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
            assert call['lastErrorAfter']==0
            assert call['ip']==('0x1412e9c6b'if not offset else'0x1412e9c8d')
        assert alloc['arguments']==['0x0',hex(size),'0x3000','0x4']
        pointer=int(alloc['raxAfter'],16);assert pointer and pointer%65536==0
        assert all(pointer!=int(v['address'],16)for v in maps[:2+i])
        pointers.append(pointer)
        assert protect['arguments'][:3]==[hex(pointer+size-4096),'0x1000','0x1']
        assert protect['raxAfter']=='0x1'
        assert protect['outputAfter']==dict(address=protect['arguments'][3],bytes=4,readable=True,hex='04000000')
        m=maps[2+i];assert m['call']==alloc['call'] and m['address']==hex(pointer) and m['requestedBytes']==size
        for n,q in enumerate(m['queries']):
            assert q==dict(valid=True,base=hex(pointer+(size-4096 if n else 0)),allocation=hex(pointer),
                bytes=4096 if n else size-4096,initial=4,state=4096,protection=1 if n else 4,type=131072)
        assert m['sampleWindows'][0]==dict(address=hex(pointer),bytes=32,readable=True,hex='00'*32)
        assert m['sampleWindows'][1]==dict(address=hex(pointer+size-4128),bytes=32,readable=True,hex='00'*32)
        assert m['sampleWindows'][2]==dict(address=hex(pointer+size-4096),bytes=32,readable=False,hex='')
    wanted=bytearray(input_object)
    struct.pack_into('<Q',wanted,0x3df8,pointers[0]);struct.pack_into('<Q',wanted,0x3ef8,pointers[1])
    assert object_bytes(b)==wanted
    views=b['terminalImageObservation']['windows']
    assert views[6]==a['terminalImageObservation']['windows'][6]
    assert views[7]==a['terminalImageObservation']['windows'][7]
    incoming,final=a['sliceSamples'][-1],b['sliceSamples'][-1]
    regs=[int(v,16)for v in incoming['registers']];expected=regs[:]
    expected[0]=options;expected[1]=regs[3]+0x1f8;expected[2]=0
    expected[4]=regs[4]-56;expected[5]=0;expected[6]=0;expected[7]=options
    expected[8]=divisor;expected[9]=int(calls[-1]['arguments'][3],16)
    expected[10]=pointers[0];expected[11]=0;expected[14]=0x198
    assert [int(v,16)for v in final['registers']]==expected
    assert final['flags']&0x8c5==0x44 and final['xmm']==incoming['xmm']
    saved=[(regs[4],0x1412de03d),(regs[4]+8,regs[3]),(regs[4]+16,regs[5]),
        (regs[4]+24,regs[6]),(regs[4]+32,regs[7]),(regs[4]-8,regs[14]),
        (expected[4]+32,pointers[0])]
    for address,value in saved:assert word(final['stackMemory'],address)==value
    return dict(prefix=prefix,nativeBudgetDelta=b['nativeInstructions']-a['nativeInstructions'],
        apiDispatchDelta=4,allocationSizes=list(allocation_sizes),allocationPointers=list(map(hex,pointers)),
        expectedMemoryDivisionQuotient=quotient,expectedMemoryDivisionRemainder=remainder,
        actualAllocationSizesAndStoredPointersChecked=True,whole16KiBObjectCompared=True,
        earlierAllocationsAndInitializerUnchanged=True,allFinalGeneralRegistersChecked=True,
        definedFinalFlagsChecked=True,xmmPreserved=True,
        savedStackWords=[dict(address=hex(at),value=hex(v))for at,v in saved],
        nextActualStop=b['resumeAddress'],tlsIndexObservedInFinalRBP=0,
        inferredHelperInstructionAddresses=[hex(0x140000000+n)for n in path],
        tlsCounterMemoryIndependentlySampled=False,independentInstructionTraceRecorded=False,
        windowsExecutionOracle=False,helperReturned=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();after=read(a.capture)
    previous=BASE/'gta-adjacent-constructors-startup-v1/receipt.json';before=read(previous)
    anchor=read(BASE/'gta-vm-forwarder-startup-v1/receipt.json')
    baseline=read(BASE/'gta-cpuid-startup-v1/receipt.json')
    prepared=BASE/'gta-memory-divide-code-v2';recipe=read(prepared/'receipt.json')
    manifest=read(prepared/'prepared/manifest.json')
    assert after['status']=='ORIGINAL_GTA_MEMORY_DIVIDE_CONTINUATION_OBSERVED_NOT_GAMEPLAY' and not after.get('failure')
    assert after['previousStartupReceiptSHA256']==sha(previous)
    assert after['preparedReceiptSHA256']==sha(prepared/'receipt.json')
    assert after['manifestSHA256']==sha(prepared/'prepared/manifest.json')
    assert read(a.capture.parent/'reentry.stdout')==after['result']
    for folder,record in ((a.capture.parent,after),(previous.parent,before),(prepared,recipe)):verify(folder,record)
    findings=establish(baseline,anchor,before,after,manifest)
    rejected=[]
    for label in ('wrongEarlierAPI','wrongMetadataSize','wrongDataSize','wrongProtectResult',
                  'wrongOldProtection','wrongRegister','wrongReturn','wrongMetadataPointer',
                  'wrongDataPointer','wrongUnwrittenByte','wrongGuardPage','changedEarlierVM'):
        bad=copy.deepcopy(after);r=bad['result'];final=r['sliceSamples'][-1]
        if label=='wrongEarlierAPI':r['apiTrace'][234]['raxAfter']='0x0'
        elif label=='wrongMetadataSize':r['apiTrace'][235]['arguments'][1]='0x1000'
        elif label=='wrongDataSize':r['apiTrace'][237]['arguments'][1]='0x1000'
        elif label=='wrongProtectResult':r['apiTrace'][238]['raxAfter']='0x0'
        elif label=='wrongOldProtection':r['apiTrace'][238]['outputAfter']['hex']='02000000'
        elif label=='wrongRegister':final['registers'][10]='0x0'
        elif label=='wrongReturn':
            w=final['stackMemory'];data=bytearray.fromhex(w['hex']);data[0x7000fec8-int(w['address'],16)]^=1;w['hex']=data.hex()
        elif label=='wrongGuardPage':r['virtualMemoryAtStop']['observedAllocations'][3]['queries'][1]['protection']=4
        elif label=='changedEarlierVM':r['virtualMemoryAtStop']['observedAllocations'][0]['queries'][0]['protection']=2
        else:
            offset={'wrongMetadataPointer':0x3df8,'wrongDataPointer':0x3ef8,'wrongUnwrittenByte':0x100}[label]
            w=r['terminalImageObservation']['windows'][8+offset//4096]['window']
            data=bytearray.fromhex(w['hex']);data[offset%4096]^=1;w['hex']=data.hex()
        try:establish(baseline,anchor,before,bad,manifest)
        except AssertionError:rejected.append(label)
        else:raise AssertionError('Changed allocation-helper evidence admitted: '+label)
    r=dict(status='ACTUAL_GTA_MEMORY_DIVIDE_ALLOCATION_RESULTS_AND_TABLE_STORES_VERIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(a.capture),previousReceiptSHA256=sha(previous),
        preparationReceiptSHA256=sha(prepared/'receipt.json'),findings=findings,
        alteredEvidenceRejected=rejected,rawEvidenceModified=False,originalGamePatched=False,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False,
        sourceSHA256={**after['sourceSHA256'],'Scripts/inspect_jsnow_memory_divide.py':sha(Path(__file__))})
    with a.output.open('x')as f:f.write(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],**{k:findings[k]for k in ('nativeBudgetDelta','apiDispatchDelta','nextActualStop')})))

if __name__=='__main__':main()
