#!/usr/bin/env python3
"""Check reached callback registrations, second allocations and the bounded loop stop."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
from inspect_jsnow_zero_initializer import word
from compare_jsnow_pointer_encoding import rol17
from prepare_jsnow_allocation_helper import verify

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def establish(record,manifest):
    r=record['result'];trace=r['apiTrace'];assert len(trace)==257 and r['apiCalls']==260
    assert r['status']==5 and r['resumeAddress']=='0x1412e40ad' and r['stopTarget']=='0x0'
    assert r['nativeInstructions']==14501559494 and r['targetInstructions']==14500559494
    assert r['nativeInstructions']-r['targetInstructions']==r['followupInstructionLimit']==1000000
    assert not r['interpreterInstructions'] and not r['apiTraceTruncated'] and not r['observationWallLimitReached']
    seed=int(trace[30]['raxAfter'],16)
    names=['EnterCriticalSection','DecodePointer','DecodePointer','HeapSize','EncodePointer','EncodePointer','LeaveCriticalSection']
    ips=['0x141809e69','0x1417f7ffd','0x1417f800d','0x141803612','0x1417f809b','0x1417f80a8','0x14180a025']
    proofs=[]
    for offset,callback,end,next_end,owner in (
        (239,0x141998bac,0x72002270,0x72002278,0x141f1b4d0),
        (246,0x141998bd0,0x72002278,0x72002280,0x141f1f4d0)):
        calls=trace[offset:offset+7]
        for i,(call,name,ip)in enumerate(zip(calls,names,ips,strict=True)):
            assert call['call']==offset+i+1 and call['function']==name and call['ip']==ip
            assert call['library']=='kernel32.dll' and call['nameSource']=='import' and call['handled']==1
            assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
            assert call['lastErrorBefore']==call['lastErrorAfter']==0
            op=manifest['operations'][str(int(ip,16)-0x140000000)]
            assert op['bytes']==op['guardExpectedBytes'] and manifest['imports'][str(op['importSlot'])]['name']==name
            assert call['outputBefore']==call['outputAfter']==dict(address='0x0',bytes=0,readable=False,hex='')
        assert calls[0]['arguments'][0]==calls[6]['arguments'][0]=='0x142f76700'
        assert int(calls[0]['raxBefore'],16)==int(calls[0]['raxAfter'],16)==owner
        assert calls[6]['raxBefore']==calls[6]['raxAfter'] # Existing void-API preservation policy.
        for index,address in ((1,0x72002260),(2,end)):
            assert int(calls[index]['arguments'][0],16)==seed^rol17(address)
            assert int(calls[index]['raxAfter'],16)==address
            assert calls[index]['raxBefore']==calls[index-1]['raxAfter']
        assert calls[3]['arguments'][:3]==['0x600000000010','0x0','0x72002260']
        assert calls[3]['raxAfter']=='0x100'
        for index,address in ((4,callback),(5,next_end)):
            assert int(calls[index]['arguments'][0],16)==address
            assert int(calls[index]['raxAfter'],16)==seed^rol17(address)
        assert calls[5]['raxBefore']==calls[4]['raxAfter']
        proofs.append(dict(firstCall=offset+1,ownerConstructorResult=hex(owner),callback=hex(callback),
                           decodedOldEnd=hex(end),encodedNewEnd=hex(next_end)))
    for number,address,size,body,old_before in (
        (254,0x302daa0000,0x69000,0x68000,'00000000'),
        (256,0x302db10000,0x10001000,0x10000000,'04000000')):
        alloc,protect=trace[number-1:number+1]
        assert alloc['call']==number and alloc['function']=='VirtualAlloc' and alloc['ip']=='0x1412e9c6b'
        assert alloc['arguments']==['0x0',hex(size),'0x3000','0x4'] and alloc['raxAfter']==hex(address)
        assert protect['call']==number+1 and protect['function']=='VirtualProtect' and protect['ip']=='0x1412e9c8d'
        assert protect['arguments']==[hex(address+body),'0x1000','0x1','0x7000fe98'] and protect['raxAfter']=='0x1'
        for c in (alloc,protect):
            assert c['handled']==1 and c['lastErrorBeforeReadable'] and c['lastErrorAfterReadable']
            assert c['lastErrorBefore']==c['lastErrorAfter']==0
        assert protect['raxBefore']==hex(address)
        assert protect['outputBefore']==dict(address='0x7000fe98',bytes=4,readable=True,hex=old_before)
        assert protect['outputAfter']==dict(address='0x7000fe98',bytes=4,readable=True,hex='04000000')
        allocation=next(a for a in r['virtualMemoryAtStop']['observedAllocations']if a['call']==number)
        assert allocation['address']==hex(address) and allocation['requestedBytes']==size
        assert allocation['queries']==[
            dict(valid=True,base=hex(address),allocation=hex(address),bytes=body,initial=4,state=0x1000,protection=4,type=0x20000),
            dict(valid=True,base=hex(address+body),allocation=hex(address),bytes=4096,initial=4,state=0x1000,protection=1,type=0x20000)]
        row=struct.pack('<IIHHB',0xfffffffe,0xfffffffe,0x18,0xffff,0xff)
        expected_first=(row*3)[:32] if number==254 else bytes(32)
        assert allocation['sampleWindows']==[
            dict(address=hex(address),bytes=32,readable=True,hex=expected_first.hex()),
            dict(address=hex(address+body-32),bytes=32,readable=True,hex=bytes(32).hex()),
            dict(address=hex(address+body),bytes=32,readable=False,hex='')]
    final=r['sliceSamples'][-1];regs=list(map(lambda v:int(v,16),final['registers']))
    expected={0:0x302daa0000,1:13096*13,2:24,3:0,4:0x7000fe20,6:8192,
              7:0x141f1f740,8:13097,9:0xf01f,10:0xfffffffe,14:32767}
    assert all(regs[i]==value for i,value in expected.items())
    assert final['flags']&0x8c5==4
    assert word(final['stackMemory'],regs[4]+56)==0x1412ddee4
    assert word(final['stackMemory'],regs[4]+104)==0x1412e3e39
    flags=r['terminalImageObservation']['windows'][7]['window']
    assert flags==dict(address='0x141f1b4c0',bytes=4,readable=True,hex='2d000000')
    op=manifest['operations'][str(0x12e40ad)]
    assert op['bytes']==op['guardExpectedBytes']=='6644214c0108' and op.get('control')!='unsupported'
    assert op['base']==1 and op['index']==0 and op['displacement']==8 and op['reg']==9
    return dict(newCallbackRegistrationPaths=proofs,newActualAllocationCalls=[254,256],
        newActualProtectionCalls=[255,257],newBackendRecordsChecked=18,
        secondPoolBlockBytes=0x10000000,secondPoolRequestedMetadataRecords=32767,
        secondPoolLoopCounterConsistentCompletedIterations=13096,currentRowOffset=13096*13,
        currentRowFullMemoryNotCaptured=True,knownFinalRegistersChecked=sorted(expected),
        finalDefinedLogicalFlagsChecked=True,sharedConstructorFlag=45,
        stopIsExactFollowupObservationBudget=True,nextInstructionAlreadySupported=True,
        defaultVMQuotaNotReachedInThisRun=True,secondPoolInitializerReturned=False,
        allSecondPoolMetadataBytesVerified=False,independentWindowsExecutionOracle=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();record=read(args.capture)
    proof_path=BASE/'metadata-list-investigation-v1.json';proof=read(proof_path)
    assert proof['status']=='ACTUAL_GTA_FIRST_POOL_LIST_PARTITIONS_AND_RETURN_STORES_VERIFIED_NOT_GAMEPLAY'
    assert proof['captureReceiptSHA256']==sha(args.capture) and len(proof['alteredEvidenceRejected'])==8
    verify(args.capture.parent,record);verify(proof_path.parent,proof)
    prepared=BASE/'gta-metadata-list-code-v1/prepared/manifest.json';manifest=read(prepared)
    assert record['manifestSHA256']==sha(prepared)
    findings=establish(record,manifest);rejected=[]
    for label in ('wrongCallback','wrongEncodedEnd','wrongDecodedEnd','wrongHeapSize','wrongAllocationSize',
                  'wrongProtectionOutput','removedGuard','wrongMetadataSample','wrongLoopIndex','wrongRowOffset',
                  'wrongFlags','wrongConstructorFlag','wrongBudget'):
        bad=copy.deepcopy(record);r=bad['result'];trace=r['apiTrace'];final=r['sliceSamples'][-1]
        if label=='wrongCallback':trace[243]['arguments'][0]='0x0'
        elif label=='wrongEncodedEnd':trace[251]['raxAfter']='0x0'
        elif label=='wrongDecodedEnd':trace[248]['raxAfter']='0x0'
        elif label=='wrongHeapSize':trace[249]['raxAfter']='0x0'
        elif label=='wrongAllocationSize':trace[255]['arguments'][1]='0x40001000'
        elif label=='wrongProtectionOutput':trace[256]['outputAfter']['hex']='01000000'
        elif label=='removedGuard':r['virtualMemoryAtStop']['observedAllocations'][5]['queries'][1]['protection']=4
        elif label=='wrongMetadataSample':r['virtualMemoryAtStop']['observedAllocations'][4]['sampleWindows'][0]['hex']='00'*32
        elif label=='wrongLoopIndex':final['registers'][8]='0x3328'
        elif label=='wrongRowOffset':final['registers'][1]='0x0'
        elif label=='wrongFlags':final['flags']^=1
        elif label=='wrongConstructorFlag':r['terminalImageObservation']['windows'][7]['window']['hex']='05000000'
        else:r['nativeInstructions']+=1
        try:establish(bad,manifest)
        except AssertionError:rejected.append(label)
        else:raise AssertionError('Corrupt second-pool evidence accepted: '+label)
    out=dict(status='ACTUAL_GTA_CALLBACKS_SECOND_ALLOCATIONS_AND_EXACT_OBSERVATION_STOP_VERIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(args.capture),firstPoolInvestigationSHA256=sha(proof_path),findings=findings,
        alteredEvidenceRejected=rejected,rawEvidenceModified=False,originalGamePatched=False,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False,
        sourceSHA256={**record['sourceSHA256'],'Scripts/inspect_jsnow_second_pool.py':sha(Path(__file__))})
    with args.output.open('x')as f:f.write(json.dumps(out,indent=2)+'\n')
    print(json.dumps(dict(status=out['status'],newAPIRecordsChecked=18,nextInstruction=record['result']['resumeAddress'])))


if __name__=='__main__':main()
