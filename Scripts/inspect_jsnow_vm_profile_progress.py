#!/usr/bin/env python3
"""Independently check the real formerly failing allocation and its next code boundary."""
import argparse,copy,hashlib,json,struct
from pathlib import Path
from compare_jsnow_vm_profile_progress_v2 import compare_prefix
from compare_jsnow_pointer_encoding import rol17
from inspect_jsnow_zero_initializer import word
from jsnow_profile_provenance import verify
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def establish(baseline,anchor,foundation,oldpool,before,after,m):
    proof=compare_prefix(baseline,anchor,foundation,oldpool,before,after,m)
    a,b=before['result'],after['result'];t=b['apiTrace']
    assert b['status']==10 and b['stopAddress']==b['stopTarget']==b['resumeAddress']=='0x1412e6dbc'
    assert b['nativeInstructions']==14501973870 and b['apiCalls']==277 and len(t)==274
    assert not b['observationWallLimitReached']and not b['apiTraceTruncated']and not b['interpreterInstructions']
    assert b['nativeInstructions']-a['nativeInstructions']==117
    assert b['apiCalls']-a['apiCalls']==8
    for field in ('allocationMetadataAtStop','secondAllocationMetadataAtStop','secondPoolObjectAtStop'):
        assert b[field]==a[field],field
    windows=b['terminalImageObservation']['windows'];old=a['terminalImageObservation']['windows']
    assert b['terminalImageObservation']['cpuResultAndSnapshotUnchanged']and len(windows)==len(old)==76
    assert windows[4:]==old[4:]
    assert b['virtualMemoryAtStop']['observedAllocations'][:6]==a['virtualMemoryAtStop']['observedAllocations']
    v=b['virtualMemoryAtStop']['observedAllocations'][6];assert len(b['virtualMemoryAtStop']['observedAllocations'])==7
    # Actual original MOV [RCX],ECX and MOV [RCX+4],EAX store the low address
    # word and usable bytes. This describes their exact bytes, not a full
    # independent validation of the allocator's packed-pointer convention.
    for rva,encoding in ((0x12e51ea,'216908'),(0x12e51ed,'21690c'),(0x12e51f0,'48216918'),
                         (0x12e51f4,'48216910'),(0x12e51fd,'8d46f0'),(0x12e5205,'894104'),(0x12e5208,'8909')):
        op=m['operations'][str(rva)];assert op['bytes']==op['guardExpectedBytes']==encoding and op.get('control')!='unsupported'
    header=bytes(16)+struct.pack('<II',(0x303db20000+16)&0xffffffff,0xac00000-32)+bytes(8)
    assert v['sampleWindows']==[
        dict(address='0x303db20000',bytes=32,readable=True,hex=header.hex()),
        dict(address='0x304871ffe0',bytes=32,readable=True,hex=bytes(32).hex()),
        dict(address='0x3048720000',bytes=32,readable=False,hex='')]
    critical=t[266];previous=copy.deepcopy(a['apiTrace'][265]);previous['call']=267
    previous['lastErrorBefore']=previous['lastErrorAfter']=0
    assert critical==previous
    seed=int(t[30]['raxAfter'],16);calls=t[267:274]
    names=['EnterCriticalSection','DecodePointer','DecodePointer','HeapSize','EncodePointer','EncodePointer','LeaveCriticalSection']
    ips=['0x141809e69','0x1417f7ffd','0x1417f800d','0x141803612','0x1417f809b','0x1417f80a8','0x14180a025']
    for i,(call,name,ip)in enumerate(zip(calls,names,ips,strict=True)):
        assert call['call']==268+i and call['function']==name and call['ip']==ip and call['handled']==1
        assert call['library']=='kernel32.dll'and call['nameSource']=='import'
        assert call['lastErrorBeforeReadable']and call['lastErrorAfterReadable']and call['lastErrorBefore']==call['lastErrorAfter']==0
        op=m['operations'][str(int(ip,16)-0x140000000)]
        assert op['bytes']==op['guardExpectedBytes']and m['imports'][str(op['importSlot'])]['name']==name
        assert call['outputBefore']==call['outputAfter']==dict(address='0x0',bytes=0,readable=False,hex='')
    assert calls[0]['raxBefore']==calls[0]['raxAfter']=='0x141f23520'
    assert calls[0]['arguments'][0]==calls[6]['arguments'][0]=='0x142f76700'
    for i,address in ((1,0x72002260),(2,0x72002288)):
        assert int(calls[i]['arguments'][0],16)==seed^rol17(address)and int(calls[i]['raxAfter'],16)==address
        assert calls[i]['raxBefore']==calls[i-1]['raxAfter']
    assert calls[3]['arguments'][:3]==['0x600000000010','0x0','0x72002260']and calls[3]['raxAfter']=='0x100'
    for i,address in ((4,0x141998bb8),(5,0x72002290)):
        assert int(calls[i]['arguments'][0],16)==address and int(calls[i]['raxAfter'],16)==seed^rol17(address)
    assert calls[5]['raxBefore']==calls[4]['raxAfter']and calls[6]['raxBefore']==calls[6]['raxAfter']=='0x141e7d410'
    final=b['sliceSamples'][-1];regs=[int(v,16)for v in final['registers']]
    assert regs[1]==regs[5]==0x141f23520 and regs[2]==0 and regs[4]==0x7000fef8
    assert word(final['stackMemory'],regs[4])==0x14000120b
    for rva,encoding in ((0x1201,'33d2'),(0x1203,'488bcd'),(0x1206,'e8b15b2e01')):
        op=m['operations'][str(rva)];assert op['bytes']==op['guardExpectedBytes']==encoding
    assert m['operations'][str(0x1206)]['callTarget']==0x12e6dbc
    assert final['flags']&0x8c5==0x44
    op=m['operations'][str(0x12e6dbc)]
    assert op==dict(opcode=0,kind=0,length=1,bytes='c3',control='unsupported',successors=[],codeWindowRequired=True)
    assert not any(w['rva']<=0x12e6dbc<w['rva']+w['bytes']for w in m['executionCodeWindows'])
    view=windows[0];assert view['requestAdmitted']and view['window']['readable']and view['window']['address']=='0x1412e6dbc'
    raw=bytes.fromhex(view['window']['hex']);assert len(raw)==4096 and raw[:33].hex()=='448a8904230000458ac1418ac14432c224014180e0014532c144888104230000c3'
    assert windows[0]==windows[1]
    return dict(prefix=proof,actualPreviouslyFailedAllocationNowMapped=True,allocationCall=265,protectionCall=266,
        actualAllocatedBytes=0xac01000,guestBase='0x303db20000',guardPage='0x3048720000',
        first32DataBytesMatchOriginalStores=True,firstTwoPoolsAndSixEarlierVMGuardsUnchanged=True,
        criticalSectionCall=267,returnedThirdConstructorOwner='0x141f23520',thirdConstructorWholeObjectCaptured=False,
        followingCallback='0x141998bb8',followingCallbackCalls=list(range(268,275)),
        knownFinalRegistersChecked=[1,2,4,5],definedLogicalFlagsChecked=True,actualReturnWord='0x14000120b',
        actualNextStop='0x1412e6dbc',nextStatus=10,missingAdmittedLiveWindow=True,
        previouslyAdmittedInstructionMutatedAtStopProved=False,nextCapturedRoutineBytes=33,
        guardsKeptStrict=True,originalInstructionsSkipped=0,independentWindowsWholeProgramOracle=False)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--capture',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    before_path=BASE/'gta-second-pool-startup-v1/receipt.json';before=read(before_path);after=read(a.capture)
    proof_path=BASE/'second-pool-completion-investigation-v1.json';proof=read(proof_path)
    assert proof['captureReceiptSHA256']==sha(before_path)and len(proof['alteredEvidenceRejected'])==30
    assert proof['findings']['secondPoolConstructorReturned']
    assert after['previousStartupReceiptSHA256']==sha(before_path)and read(a.capture.parent/'reentry.stdout')==after['result']
    for folder,record in ((a.capture.parent,after),(before_path.parent,before),(BASE,proof)):verify(folder,record)
    m=read(BASE/'gta-metadata-list-code-v1/prepared/manifest.json')
    inputs=[read(BASE/name)for name in ('gta-cpuid-startup-v1/receipt.json','gta-vm-forwarder-startup-v1/receipt.json',
         'gta-allocation-helper-startup-v1/receipt.json','gta-metadata-list-startup-v1/receipt.json')]
    findings=establish(*inputs,before,after,m);rejected=[]
    for label in ('wrongOldAPI','wrongAllocation','wrongGuard','wrongAllocationHeader','oldPoolChanged','secondPoolChanged',
        'criticalOutput','wrongCallbackOwner','wrongCallback','wrongDecodedEnd','wrongEncodedEnd','wrongError',
        'wrongFinalOwner','wrongReturn','wrongLiveCode','wrongStop'):
        bad=copy.deepcopy(after);r=bad['result'];t=r['apiTrace']
        if label=='wrongOldAPI':t[0]['raxAfter']='0x0'
        elif label=='wrongAllocation':t[264]['raxAfter']='0x0'
        elif label=='wrongGuard':r['virtualMemoryAtStop']['observedAllocations'][6]['queries'][1]['protection']=4
        elif label=='wrongAllocationHeader':r['virtualMemoryAtStop']['observedAllocations'][6]['sampleWindows'][0]['hex']='00'*32
        elif label=='oldPoolChanged':r['allocationMetadataAtStop']['hex']='00'+r['allocationMetadataAtStop']['hex'][2:]
        elif label=='secondPoolChanged':r['secondAllocationMetadataAtStop']['hex']='00'+r['secondAllocationMetadataAtStop']['hex'][2:]
        elif label=='criticalOutput':t[266]['outputAfter']['hex']='00'*40
        elif label=='wrongCallbackOwner':t[267]['raxAfter']='0x0'
        elif label=='wrongCallback':t[271]['arguments'][0]='0x0'
        elif label=='wrongDecodedEnd':t[269]['raxAfter']='0x0'
        elif label=='wrongEncodedEnd':t[272]['raxAfter']='0x0'
        elif label=='wrongError':t[273]['lastErrorAfter']=8
        elif label=='wrongFinalOwner':r['sliceSamples'][-1]['registers'][1]='0x0'
        elif label=='wrongReturn':
            w=r['sliceSamples'][-1]['stackMemory'];raw=bytearray.fromhex(w['hex']);raw[0x7000fef8-int(w['address'],16)]^=1;w['hex']=raw.hex()
        elif label=='wrongLiveCode':r['terminalImageObservation']['windows'][0]['window']['hex']='c3'+r['terminalImageObservation']['windows'][0]['window']['hex'][2:]
        else:r['resumeAddress']='0x1412e6ddd'
        try:establish(*inputs,before,bad,m)
        except AssertionError:rejected.append(label)
        else:raise AssertionError('Altered profile progress accepted: '+label)
    sources={**after['sourceSHA256'],'Scripts/inspect_jsnow_vm_profile_progress.py':sha(Path(__file__))}
    record=dict(status='ACTUAL_GTA_REACHED_ALLOCATION_AND_THIRD_CONSTRUCTOR_RETURN_VERIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(a.capture),previousInvestigationSHA256=sha(proof_path),findings=findings,
        alteredEvidenceRejected=rejected,rawEvidenceModified=False,sourceSHA256=sources,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    with a.output.open('x')as f:f.write(json.dumps(record,indent=2)+'\n')
    print(json.dumps(dict(status=record['status'],alteredEvidenceRejected=len(rejected),nextActualStop=findings['actualNextStop'])))
if __name__=='__main__':main()
