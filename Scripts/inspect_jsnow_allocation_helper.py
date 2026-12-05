#!/usr/bin/env python3
"""Verify the original helper's next call and index guarded read-only frontiers."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
from compare_jsnow_vm_progress import compare_prefix
from inspect_jsnow_memory_divide import object_bytes
from inspect_jsnow_zero_initializer import word
from prepare_jsnow_allocation_helper import verify

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def legacy_object(result):
    # The original twelve requests keep their positions and contracts.
    view=dict(result);observation=dict(result['terminalImageObservation'])
    view['terminalImageObservation']=observation;observation['windows']=observation['windows'][:12]
    return object_bytes(view)

def establish(baseline,anchor,before,after,manifest):
    prefix=compare_prefix(baseline,anchor,after,manifest)
    a,b=before['result'],after['result']
    assert a['resumeAddress']==a['stopTarget']=='0x1412e3e26' and a['status']==10
    assert b['resumeAddress']==b['stopTarget']=='0x1412dde88' and b['status']==10
    assert b['nativeInstructions']-a['nativeInstructions']==4
    assert b['apiCalls']==a['apiCalls']==242 and len(b['apiTrace'])==239
    assert b['apiTrace'][235:]==a['apiTrace'][235:]
    assert b['virtualMemoryAtStop']==a['virtualMemoryAtStop']
    assert not b['interpreterInstructions'] and not b['observationWallLimitReached'] and not b['apiTraceTruncated']
    assert legacy_object(b)==legacy_object(a)
    incoming,final=a['sliceSamples'][-1],b['sliceSamples'][-1]
    regs=[int(v,16)for v in incoming['registers']];expected=regs[:]
    divisor=struct.unpack_from('<Q',legacy_object(a),0x1e8)[0]
    data=struct.unpack_from('<Q',legacy_object(a),0x3ef8)[0]
    quotient,remainder=divmod((regs[2]<<64)|regs[0],regs[8])
    assert divisor==regs[8]==8192 and (quotient,remainder)==(32768,0)
    expected[0]=quotient;expected[2]=data;expected[9]=quotient;expected[4]-=8
    assert [int(v,16)for v in final['registers']]==expected
    # DIV's arithmetic flags are undefined. This checks JSNOW's stated
    # preservation policy, not independent equivalence to Intel flags.
    assert final['flags']==incoming['flags'] and final['xmm']==incoming['xmm']
    assert word(final['stackMemory'],expected[4])==0x1412e3e39
    metadata=struct.unpack_from('<Q',legacy_object(a),0x3df8)[0]
    assert word(final['stackMemory'],expected[4]+40)==metadata==regs[10]
    call=manifest['operations'][str(0x12e3e34)]
    assert call['control']=='call' and call['callTarget']==0x12dde88 and call['bytes']==call['guardExpectedBytes']
    observation=b['terminalImageObservation'];requests=after['harnessChange']['postStopReadOnlyFrontierRequests']
    assert observation['cpuResultAndSnapshotUnchanged'] and after['harnessChange']['originalFirst12RequestsPreserved']
    assert len(requests)==64 and len(observation['windows'])==12+len(requests)
    catalog=[]
    for request,view in zip(requests,observation['windows'][12:],strict=True):
        w=view['window'];assert w['address']==request['address'] and w['bytes']==request['bytes']==4096
        raw=bytes.fromhex(w['hex'])
        if w['readable']:assert view['requestAdmitted'] and len(raw)==4096
        else:assert not raw
        catalog.append(dict(address=w['address'],bytes=w['bytes'],requestAdmitted=view['requestAdmitted'],
            readable=w['readable'],sha256=hashlib.sha256(raw).hexdigest()if raw else None))
    actual=next(v for v in observation['windows'][12:]if v['window']['address']==b['resumeAddress'])
    assert actual==observation['windows'][0]==observation['windows'][1]
    assert actual['requestAdmitted'] and actual['window']['readable']
    assert observation['windows'][6:12]==a['terminalImageObservation']['windows'][6:12]
    return dict(prefix=prefix,nativeBudgetDelta=4,apiDispatchDelta=0,
        registerDivideQuotientObserved=quotient,registerDivideRemainderBeforeArgumentMove=remainder,
        allFinalGeneralRegistersChecked=True,declaredUndefinedFlagPolicyChecked=True,xmmPreserved=True,
        unchangedWhole16KiBObjectAndVM=True,savedCallReturn='0x1412e3e39',
        nextActualStop=b['resumeAddress'],nextCallArguments=list(map(hex,(expected[1],expected[2],expected[8],expected[9],metadata))),
        frontierCatalog=catalog,readableFrontiers=sum(v['readable']for v in catalog),
        extraFrontierCodeExecuted=False,helperReturned=False,tlsCounterMemoryIndependentlySampled=False,
        independentInstructionTraceRecorded=False,windowsExecutionOracle=False)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--capture',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();after=read(a.capture)
    previous=BASE/'gta-memory-divide-startup-v1/receipt.json';before=read(previous)
    anchor=read(BASE/'gta-vm-forwarder-startup-v1/receipt.json')
    baseline=read(BASE/'gta-cpuid-startup-v1/receipt.json')
    prepared=BASE/'gta-allocation-helper-code-v2';recipe=read(prepared/'receipt.json')
    manifest=read(prepared/'prepared/manifest.json')
    assert after['status']=='ORIGINAL_GTA_ALLOCATION_HELPER_CONTINUATION_OBSERVED_NOT_GAMEPLAY' and not after.get('failure')
    assert after['previousStartupReceiptSHA256']==sha(previous)
    assert after['preparedReceiptSHA256']==sha(prepared/'receipt.json')
    assert after['manifestSHA256']==sha(prepared/'prepared/manifest.json')
    assert read(a.capture.parent/'reentry.stdout')==after['result']
    for folder,record in ((a.capture.parent,after),(previous.parent,before),(prepared,recipe)):verify(folder,record)
    findings=establish(baseline,anchor,before,after,manifest)
    rejected=[]
    for label in ('wrongUnits','wrongEarlierAPI','wrongFourthCall','wrongQuotient','wrongDataArgument',
                  'wrongStackReturn','changedObject','changedVM','wrongFrontierAddress','shortFrontierBytes',
                  'missingFrontier','changedMatchingTarget'):
        bad=copy.deepcopy(after);r=bad['result'];final=r['sliceSamples'][-1]
        if label=='wrongUnits':r['nativeInstructions']+=1
        elif label=='wrongEarlierAPI':r['apiTrace'][234]['raxAfter']='0x0'
        elif label=='wrongFourthCall':r['apiTrace'][238]['raxAfter']='0x0'
        elif label=='wrongQuotient':final['registers'][9]='0x8001'
        elif label=='wrongDataArgument':final['registers'][2]='0x0'
        elif label=='wrongStackReturn':
            w=final['stackMemory'];data=bytearray.fromhex(w['hex']);data[0x7000fe88-int(w['address'],16)]^=1;w['hex']=data.hex()
        elif label=='changedObject':
            w=r['terminalImageObservation']['windows'][8]['window'];w['hex']='ff'+w['hex'][2:]
        elif label=='changedVM':r['virtualMemoryAtStop']['observedAllocations'][3]['queries'][1]['protection']=4
        elif label=='wrongFrontierAddress':r['terminalImageObservation']['windows'][12]['window']['address']='0x0'
        elif label=='shortFrontierBytes':
            target=next(v for v in r['terminalImageObservation']['windows'][12:]if v['window']['address']=='0x1412dde88')
            target['window']['hex']=''
        elif label=='missingFrontier':r['terminalImageObservation']['windows'].pop()
        else:r['terminalImageObservation']['windows'][0]['window']['hex']='00'+r['terminalImageObservation']['windows'][0]['window']['hex'][2:]
        try:establish(baseline,anchor,before,bad,manifest)
        except AssertionError:rejected.append(label)
        else:raise AssertionError('Changed helper/frontier evidence admitted: '+label)
    record=dict(status='ACTUAL_GTA_ALLOCATION_HELPER_NEXT_CALL_AND_CODE_FRONTIERS_VERIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(a.capture),previousReceiptSHA256=sha(previous),
        preparationReceiptSHA256=sha(prepared/'receipt.json'),findings=findings,alteredEvidenceRejected=rejected,
        rawEvidenceModified=False,originalGamePatched=False,startupComplete=False,graphicsInitialized=False,
        gameFrameProduced=False,gameplayQualified=False,phoneUsed=False,fps120Qualified=False,
        phone10PercentQualified=False,fiveHourHeatQualified=False,
        sourceSHA256={**after['sourceSHA256'],'Scripts/inspect_jsnow_allocation_helper.py':sha(Path(__file__))})
    with a.output.open('x')as f:f.write(json.dumps(record,indent=2)+'\n')
    print(json.dumps(dict(status=record['status'],nextActualStop=findings['nextActualStop'],
        readableFrontiers=findings['readableFrontiers'],nativeBudgetDelta=4)))

if __name__=='__main__':main()
