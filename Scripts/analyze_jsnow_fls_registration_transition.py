#!/usr/bin/env python3
"""Explain the reached GTA FLS return, caller state and next code-window stop."""
import argparse
import hashlib
import json
from pathlib import Path
from analyze_jsnow_spin_transition import lookup_prefix
from analyze_jsnow_captured_transition import stack_without_clock

def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['before','after','prepared','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();old,new,m=read(a.before),read(a.after),read(a.prepared/'manifest.json')
    assert old['manifestSHA256']==sha(a.prepared/'manifest.json')
    assert old['gameSHA256']==m['inputSHA256']==new['currentLocalInputBinding']['files'][0]['sha256']
    assert new['actualPriorFlsRegistrationHandled'] and not new.get('failure')
    math=[lookup_prefix(r,m['operations'])for r in [old,new]]
    allowed={26:{'outputAfter'},27:{'raxBefore'},29:{'outputAfter'},31:{'raxAfter'},32:{'raxBefore','raxAfter'},33:{'raxBefore'}}
    changes=[]
    for x,y in zip(old['result']['apiTrace'][:76],new['result']['apiTrace'][:76]):
        fields={k for k in x.keys()|y.keys()if x.get(k)!=y.get(k)}
        assert fields<=allowed.get(x['call'],{'raxBefore'}if 35<=x['call']<=62 else set())
        if 'outputAfter'in fields:assert {k:v for k,v in x['outputAfter'].items()if k!='hex'}=={k:v for k,v in y['outputAfter'].items()if k!='hex'}
        if fields:changes.append(dict(call=x['call'],fields=sorted(fields)))
    before=old['result']['sliceSamples'][-1];after=new['result']['sliceSamples'][-1]
    expected=list(map(lambda v:int(v,16),before['registers']));registers=expected.copy();stack=expected[4]
    # The outer helper zeroes EBX (retry counter), keeps count in RBP and
    # size in RSI, then calls the newly reached inner helper.
    for index,value in {0:stack,1:1,2:1144,3:0,4:stack-48,5:1,6:1144,8:0,14:0xffffffff}.items():expected[index]=value
    assert list(map(lambda v:int(v,16),after['registers']))==expected
    assert after['flags']&0x8c5==0x44 and after['xmm']==before['xmm']
    view=after['stackMemory'];data=bytes.fromhex(view['hex']);base=int(view['address'],16)
    writes={stack-48:0x141809aa7,stack:0x14180894e,stack+8:registers[3],stack+16:registers[5],
        stack+24:registers[6],stack+32:registers[7],stack-8:registers[14]}
    for address,value in writes.items():assert int.from_bytes(data[address-base:address-base+8],'little')==value,hex(address)
    left,right=[stack_without_clock(r)for r in [old,new]]
    lo=max(int(left['address'],16),int(right['address'],16));hi=min(int(left['address'],16)+left['bytes'],int(right['address'],16)+right['bytes'])
    x,y=[bytes.fromhex(r['normalizedHex'])for r in [left,right]]
    unexpected=[hex(n)for n in range(lo,hi)if x[n-int(left['address'],16)]!=y[n-int(right['address'],16)]and not any(k<=n<k+8 for k in writes)]
    assert not unexpected,unexpected
    fls=new['result']['apiTrace'][76];assert fls['handled']==1 and fls['raxAfter']=='0x1' and fls['arguments'][0]=='0x141808674'
    result=dict(status='FLS_RETURN_AND_REACHED_ORIGINAL_HELPER_TRANSITION_EXPLAINED_NOT_GAMEPLAY',
        beforeReceiptSHA256=sha(a.before),afterReceiptSHA256=sha(a.after),manifestSHA256=sha(a.prepared/'manifest.json'),
        apiPrefixRecordsCompared=76,lookupArithmetic=math,explainedClockDerivedDifferences=changes,
        allFinalRegistersExplained=True,xmmUnchanged=True,definedLogicalFlagsChecked=True,
        originalReturnTokensAndRegisterSavesChecked=True,unexplainedSharedStackDifferences=unexpected,
        helperArguments=[1,1144,0],capturedHelperAddress=after['ip'],nativeBudgetDelta=22,
        independentWindowsOracle=False,gameplayQualified=False,sourceSHA256={str(Path(__file__)):sha(Path(__file__))})
    with a.output.open('x')as f:f.write(json.dumps(result,indent=2)+'\n')
    print(result['status'])

if __name__=='__main__':main()
