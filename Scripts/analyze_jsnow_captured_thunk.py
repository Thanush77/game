#!/usr/bin/env python3
"""Analyze the actual captured forwarding thunk, separately from executing it."""
import argparse
import hashlib
import json
from pathlib import Path
import struct


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['capture','prepared','output']:p.add_argument('--'+n,required=True,type=Path)
    a=p.parse_args();native=read(a.capture);m=read(a.prepared/'manifest.json')
    assert native['status']=='ORIGINAL_SPIN_LOCK_INITIALIZATION_ADVANCED_UNCHANGED_LIMITS_NOT_GAMEPLAY' and not native.get('failure')
    assert sha(a.prepared/'manifest.json')==native['manifestSHA256']
    observation=native['result']['finalCodeObservation'];address=int(observation['ip'],16)
    memory=observation['imageProbes'][-1];assert memory['readable']and memory['bytes']==32 and int(memory['address'],16)==address
    data=bytes.fromhex(memory['hex']);assert address==0x141816960 and len(data)==32
    assert data[:3]==bytes.fromhex('488b05') and data[7:10]==bytes.fromhex('483305')
    assert data[14:19]==bytes.fromhex('740348ffe0') and data[19:22]==bytes.fromhex('48ff25')
    slot=address+7+struct.unpack_from('<i',data,3)[0]
    cookie=address+14+struct.unpack_from('<i',data,10)[0]
    fallback=address+26+struct.unpack_from('<i',data,22)[0]
    entry=m['imports'][str(fallback-0x140000000)]
    assert cookie==0x141e7d680 and entry['name']=='TlsAlloc' and entry['library']=='kernel32.dll'
    lookups=[c for c in native['result']['apiTrace']if c['function']=='GetProcAddress'and
        bytes.fromhex(c.get('inputString',{}).get('hex',''))==b'FlsAlloc\0']
    assert len(lookups)==1 and lookups[0]['raxAfter']=='0x760011b0' and lookups[0]['handled']==1
    call=lookups[0];start=int(call['ip'],16)-0x140000000+6
    # Argument setup for the following lookup intervenes, preserving RAX.
    for raw in ['488d154b2f3900','488bcb']:
        op=m['operations'][str(start)];assert op['bytes']==op['guardExpectedBytes']==raw
        assert op['reg']!=0 and op['successors']==[start+op['length']]
        start+=op['length']
    op=m['operations'][str(start)]
    assert op['opcode']==0x33 and op['width']==8 and op['bytes']==op['guardExpectedBytes']
    assert 0x140000000+start+op['length']+op['displacement']==cookie
    start+=op['length'];store=m['operations'][str(start)]
    assert store['opcode']==0x89 and store['reg']==0 and store['ripRelative'] and store['bytes']==store['guardExpectedBytes']
    assert 0x140000000+start+store['length']+store['displacement']==slot
    r={'status':'CAPTURED_THUNK_STATIC_TARGET_ANALYSIS_NOT_EXECUTION_OF_NEW_VERSION',
        'captureReceiptSHA256':sha(a.capture),'manifestSHA256':sha(a.prepared/'manifest.json'),'sourceSHA256':sha(Path(__file__)),
        'capturedBytes':32,'completeThunkBytes':26,'functionAddress':hex(address),'encodedLookupSlot':hex(slot),
        'cookieSlot':hex(cookie),'fallbackImportSlot':hex(fallback),'fallbackImportName':entry['name'],
        'observedPriorLookupCall':call['call'],'observedPriorResolvedEntry':call['raxAfter'],
        'storeAndLoadSlotMatch':True,'predictedNextService':'FlsAlloc','nextServiceBodyObserved':False,
        'observedForwardedArgument':native['result']['sliceSamples'][-1]['registers'][1],
        'liveEncodedSlotNotReadBackByThisAnalysis':True,'independentWindowsOracle':False,'gameplayQualified':False,'phoneUsed':False}
    with a.output.open('x')as f:f.write(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in ['status','predictedNextService','fallbackImportName']}))


if __name__=='__main__':main()
