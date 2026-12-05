#!/usr/bin/env python3
"""Verify actual changed-thunk execution through the reached FLS rejection."""
import argparse
import hashlib
import json
from pathlib import Path
from analyze_jsnow_spin_transition import lookup_prefix


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())


def stack_without_clock(record):
    result=record['result'];memory=result['sliceSamples'][-1]['stackMemory'];assert memory['readable']
    base=int(memory['address'],16);data=bytearray.fromhex(memory['hex']);assert len(data)==memory['bytes']
    ft,tid,pid,qpc=result['apiTrace'][25:29]
    actual_ft=int.from_bytes(bytes.fromhex(ft['outputAfter']['hex']),'little')
    actual_qpc=int.from_bytes(bytes.fromhex(qpc['outputAfter']['hex']),'little')
    seed=int(ft['arguments'][0],16)-8
    expected=[actual_ft^int(tid['raxAfter'],16)^int(pid['raxAfter'],16),actual_ft,actual_qpc]
    offset=seed-base;assert 0<=offset and offset+24<=len(data)
    for i,value in enumerate(expected):assert int.from_bytes(data[offset+8*i:offset+8*i+8],'little')==value
    data[offset:offset+24]=bytes(24)
    return {'address':memory['address'],'bytes':memory['bytes'],'normalizedHex':data.hex(),'validatedClockSeedAddress':hex(seed)}


def analyze(before,after,manifest):
    assert before['status']=='ORIGINAL_SPIN_LOCK_INITIALIZATION_ADVANCED_UNCHANGED_LIMITS_NOT_GAMEPLAY'
    assert after['status']=='ORIGINAL_CAPTURED_CODE_VERSION_ADVANCED_UNCHANGED_LIMITS_NOT_GAMEPLAY'
    assert not before.get('failure')and not after.get('failure')
    assert before['gameSHA256']==after['gameSHA256']==manifest['inputSHA256']
    a,b=before['result'],after['result'];ops=manifest['operations']
    assert a['sliceSamples'][:-1]==b['sliceSamples'][:-1]
    math=[lookup_prefix(r,ops)for r in [before,after]]
    allowed={26:{'outputAfter'},27:{'raxBefore'},29:{'outputAfter'},31:{'raxAfter'},32:{'raxBefore','raxAfter'},33:{'raxBefore'}}
    changed=[]
    assert len(a['apiTrace'])==a['apiCalls']==76 and len(b['apiTrace'])==b['apiCalls']==77
    for old,new in zip(a['apiTrace'],b['apiTrace'][:76]):
        index=old['call'];assert index==new['call'];fields={k for k in old.keys()|new.keys()if old.get(k)!=new.get(k)}
        assert fields<=allowed.get(index,{'raxBefore'}if 35<=index<=62 else set())
        if 'outputAfter'in fields:assert {k:v for k,v in old['outputAfter'].items()if k!='hex'}=={k:v for k,v in new['outputAfter'].items()if k!='hex'}
        if fields:changed.append({'call':index,'fields':sorted(fields)})
    call=b['apiTrace'][-1];assert call['call']==77 and call['function']=='FlsAlloc' and call['handled']==0
    assert call['nameSource']=='observedGetProcAddress' and call['nativeLookupCall']==34
    assert call['nativeModule']=='0x76000000' and call['target']==b['stopTarget']=='0x760011b0'
    assert call['ip']==b['resumeAddress']=='0x141816970' and call['arguments'][0]=='0x141808674'
    assert call['raxBefore']==call['raxAfter']=='0x760011b0' and call['lastErrorBefore']==call['lastErrorAfter']==0
    assert b['status']==9 and not b['exited'] and b['nativeInstructions']-a['nativeInstructions']==3
    s=b['sliceSamples'][-1];old=a['sliceSamples'][-1]
    assert s['registers'][0]=='0x760011b0' and s['registers'][1:]==old['registers'][1:]
    assert s['registers'][1]==call['arguments'][0] and s['registers'][4]==call['stackPointer']=='0x7000ff68'
    expected=0x760011b0
    flags=(0x80 if expected>>63 else 0)|(0x40 if expected==0 else 0)|(4 if (expected&255).bit_count()%2==0 else 0)
    assert s['flags']&0x8c5==flags and s['xmm']==old['xmm']
    stack=s['stackMemory'];data=bytes.fromhex(stack['hex']);offset=int(call['stackPointer'],16)-int(stack['address'],16)
    assert stack['readable']and offset>=0 and offset+8<=len(data) and int.from_bytes(data[offset:offset+8],'little')==0x141808934
    assert stack_without_clock(before)==stack_without_clock(after)
    for rva,raw in [(0x1816960,'488b0539567701'),(0x1816967,'483305126d6600'),(0x181696e,'7403'),(0x1816970,'48ffe0')]:
        assert ops[str(rva)]['bytes']==ops[str(rva)]['guardExpectedBytes']==raw
    code=b['finalCodeObservation']['imageProbes'][-1]
    assert code['readable']and code['address']==b['resumeAddress']and code['hex'].startswith('48ffe0')
    return {'status':'ACTUAL_CAPTURED_THUNK_REACHES_NONNULL_FLS_REGISTRATION_NOT_GAMEPLAY',
        'apiPrefixRecordsCompared':76,'lookupArithmetic':math,'explainedRawAPIDifferences':changed,
        'allOtherStackBytesIdenticalAfterValidatedClockSeedNormalization':True,'allOtherRegistersAndXMMIdentical':True,
        'originalReturnTokenIntact':True,'definedXorFlagsChecked':True,'nativeInstructionDelta':3,
        'reachedService':'FlsAlloc','resolvedByActualLookup':34,'callbackAddress':call['arguments'][0],
        'callbackBodyCaptured':False,'callbackBodyExecutedByService':False,
        'explicitUnsupportedRegistrationNotABIFailure':True,'startupComplete':False,'gameplayQualified':False,'phoneUsed':False,'independentWindowsOracle':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['before','after','prepared','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();before,after=read(a.before),read(a.after);m=read(a.prepared/'manifest.json')
    assert sha(a.prepared/'manifest.json')==after['manifestSHA256'];r=analyze(before,after,m)
    r.update(beforeReceiptSHA256=sha(a.before),afterReceiptSHA256=sha(a.after),manifestSHA256=after['manifestSHA256'],
        sourceSHA256={str(f):sha(f)for f in [Path(__file__),Path(__file__).with_name('analyze_jsnow_spin_transition.py'),Path(__file__).with_name('analyze_jsnow_callback_transition.py')]})
    with a.output.open('x')as f:f.write(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in ['status','nativeInstructionDelta','reachedService']}))


if __name__=='__main__':main()
