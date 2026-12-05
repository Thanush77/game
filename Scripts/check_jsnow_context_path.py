#!/usr/bin/env python3
"""Independent trace-conditioned x64 model of the reached context passage.

Known stack bytes, literal instruction encodings and recorded API results are
checked. Unsampled image/thread reads are explicit conditions, not observations.
This is not an independent Windows game execution oracle.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
MASK=(1<<64)-1
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def model(before,after,manifest):
    a,b=before['result'],after['result']
    assert a['resumeAddress']=='0x1417fa93c' and b['resumeAddress']=='0x14180ff71'
    assert a['status']==10 and b['status']==9 and b['missingFunction']=='GetACP'
    assert b['nativeInstructions']-a['nativeInstructions']==66 and b['apiCalls']-a['apiCalls']==4
    old,new=a['sliceSamples'][-1],b['sliceSamples'][-1]
    reg=[int(x,16)for x in old['registers']];flags=old['flags'];steps=[]
    view=a['finalCodeObservation']['stackMemory'];assert view['readable']
    stack={int(view['address'],16)+i:v for i,v in enumerate(bytes.fromhex(view['hex']))}
    qpc_a,qpc_b=[r['apiTrace'][28]['outputAfter']for r in [a,b]]
    assert qpc_a['address']==qpc_b['address'] and qpc_a['bytes']==qpc_b['bytes']==8
    qpc=int(qpc_a['address'],16)
    if all(qpc+i in stack for i in range(8)):
        assert bytes(stack[qpc+i]for i in range(8))==bytes.fromhex(qpc_a['hex'])
        stack.update({qpc+i:v for i,v in enumerate(bytes.fromhex(qpc_b['hex']))})
    def op(address,expected):
        item=manifest['operations'][str(address-0x140000000)]
        assert item['bytes']==item['guardExpectedBytes']==expected
        steps.append(hex(address))
    def write(address,value,width=8):stack.update({address+i:v for i,v in enumerate((value&((1<<(width*8))-1)).to_bytes(width,'little'))})
    def load(address):return int.from_bytes(bytes(stack[address+i]for i in range(8)),'little')
    def push(value):reg[4]-=8;write(reg[4],value)
    def pop(index):reg[index]=load(reg[4]);reg[4]+=8
    def arithmetic(left,right,width,subtract=False,add=False):
        nonlocal flags
        mask=(1<<(width*8))-1;left&=mask;right&=mask
        value=(left-right if subtract else left+right if add else left&right)&mask
        sign=1<<(width*8-1)
        cf=left<right if subtract else left+right>mask if add else False
        of=bool(((left^right)&(left^value))&sign)if subtract else bool((~(left^right)&(left^value))&sign)if add else False
        af=bool((left^right^value)&16)if subtract or add else False
        bits=int(cf)|((int(value&255).bit_count()%2==0)<<2)|(int(af)<<4)|(int(value==0)<<6)|(int(bool(value&sign))<<7)|(int(of)<<11)
        flags=(flags&~0x8d5)|bits
        return value
    def reserve(amount):reg[4]=arithmetic(reg[4],amount,8,subtract=True)
    def release(amount):reg[4]=arithmetic(reg[4],amount,8,add=True)
    calls=b['apiTrace'][len(a['apiTrace']):];assert [c['function']for c in calls]==['GetLastError','FlsGetValue','SetLastError']
    def service(number,ip,return_address,name,argument=None,tail=False):
        call=calls[number]
        if not tail:push(return_address)
        assert call['ip']==hex(ip) and call['function']==name and call['handled']==1
        assert call['stackPointer']==hex(reg[4]) and call['raxBefore']==hex(reg[0])
        if argument is not None:assert int(call['arguments'][0],16)==reg[1]==argument
        assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
        assert call['lastErrorBefore']==call['lastErrorAfter']==0
        reg[0]=int(call['raxAfter'],16)
        assert load(reg[4])==return_address;reg[4]+=8
    op(0x1417fa93c,'4053');push(reg[3])
    op(0x1417fa93e,'4883ec20');reserve(32)
    op(0x1417fa942,'488bd9');reg[3]=reg[1]
    op(0x1417fa945,'c6411800');write(reg[1]+24,0,1)
    op(0x1417fa949,'4885d2');arithmetic(reg[2],reg[2],8)
    op(0x1417fa94c,'0f8582000000');assert flags&64
    op(0x1417fa952,'e851de0000');push(0x1417fa957)
    op(0x1418087a8,'4053');push(reg[3])
    op(0x1418087aa,'4883ec20');reserve(32)
    op(0x1418087ae,'e819000000');push(0x1418087b3)
    op(0x1418087cc,'48895c2408');write(reg[4]+8,reg[3])
    op(0x1418087d1,'57');push(reg[7])
    op(0x1418087d2,'4883ec20');reserve(32)
    op(0x1418087d6,'ff15e0bb0c00');service(0,0x1418087d6,0x1418087dc,'GetLastError')
    op(0x1418087dc,'8b0db24b6700');reg[1]=1 # unsampled FLS index, trace-conditioned
    op(0x1418087e2,'8bf8');reg[7]=reg[0]&0xffffffff
    op(0x1418087e4,'e8afe10000');push(0x1418087e9)
    op(0x141816998,'488b0511567701') # encoded-pointer/cookie reads not independently sampled
    op(0x14181699f,'483305da6c6600');reg[0]=int(calls[1]['target'],16);arithmetic(reg[0],reg[0],8)
    op(0x1418169a6,'7403');assert not flags&64
    op(0x1418169a8,'48ffe0');service(1,0x1418169a8,0x1418087e9,'FlsGetValue',1,tail=True)
    op(0x1418087e9,'488bd8');reg[3]=reg[0]
    op(0x1418087ec,'4885c0');arithmetic(reg[0],reg[0],8)
    op(0x1418087ef,'7547');assert not flags&64
    op(0x141808838,'8bcf');reg[1]=reg[7]&0xffffffff
    op(0x14180883a,'ff1514b90c00');service(2,0x14180883a,0x141808840,'SetLastError',0)
    op(0x141808840,'488bc3');reg[0]=reg[3]
    op(0x141808843,'488b5c2430');reg[3]=load(reg[4]+48)
    op(0x141808848,'4883c420');release(32)
    op(0x14180884c,'5f');pop(7)
    op(0x14180884d,'c3');assert load(reg[4])==0x1418087b3;reg[4]+=8
    op(0x1418087b3,'488bd8');reg[3]=reg[0]
    op(0x1418087b6,'4885c0');arithmetic(reg[0],reg[0],8)
    op(0x1418087b9,'7508');assert not flags&64
    op(0x1418087c3,'488bc3');reg[0]=reg[3]
    op(0x1418087c6,'4883c420');release(32)
    op(0x1418087ca,'5b');pop(3)
    op(0x1418087cb,'c3');assert load(reg[4])==0x1417fa957;reg[4]+=8
    op(0x1417fa957,'48894310');write(reg[3]+16,reg[0]);assert reg[0]==0x72001000
    op(0x1417fa95b,'488b90c0000000');reg[2]=0x141e7df80 # conditional unsampled thread field
    op(0x1417fa962,'488913');write(reg[3],reg[2])
    op(0x1417fa965,'488b88b8000000');reg[1]=0x141e7da80 # conditional unsampled thread field
    op(0x1417fa96c,'48894b08');write(reg[3]+8,reg[1])
    op(0x1417fa970,'483b15f9356800');arithmetic(reg[2],reg[2],8,subtract=True) # conditional equal global
    op(0x1417fa977,'7416');assert flags&64
    op(0x1417fa98f,'488b05e22f6800');reg[0]=0x141e7da80 # conditional equal global
    op(0x1417fa996,'48394308');arithmetic(load(reg[3]+8),reg[0],8,subtract=True)
    op(0x1417fa99a,'741b');assert flags&64
    op(0x1417fa9b7,'488b4b10');reg[1]=load(reg[3]+16)
    op(0x1417fa9bb,'8b81c8000000');reg[0]=1 # conditional thread flag, not a captured heap view
    op(0x1417fa9c1,'a802');arithmetic(reg[0],2,1)
    op(0x1417fa9c3,'7516');assert flags&64
    op(0x1417fa9c5,'83c802');reg[0]|=2 # subsequent ADD overwrites these flags
    op(0x1417fa9c8,'8981c8000000') # inferred write thread flag3, no independent final heap sample
    op(0x1417fa9ce,'c6431801');write(reg[3]+24,1,1)
    op(0x1417fa9d2,'eb07')
    op(0x1417fa9db,'488bc3');reg[0]=reg[3]
    op(0x1417fa9de,'4883c420');release(32)
    op(0x1417fa9e2,'5b');pop(3)
    op(0x1417fa9e3,'c3');assert load(reg[4])==0x14180ff44;reg[4]+=8
    op(0x14180ff44,'83252169760100') # AND global with0, flags overwritten by CMP
    op(0x14180ff4b,'83fbfe');arithmetic(reg[3],0xfffffffe,4,subtract=True)
    op(0x14180ff4e,'7512');assert not flags&64
    op(0x14180ff62,'83fbfd');arithmetic(reg[3],0xfffffffd,4,subtract=True)
    op(0x14180ff65,'7514');assert flags&64
    op(0x14180ff67,'c705fb68760101000000') # original image store, no fabricated sampled value
    op(0x14180ff71,'ff1595410c00');push(0x14180ff77) # original rejected import retains call frame
    # Sixty-six instructions complete. The final imported CALL also pushes a
    # return frame, but rejects before jn_prepared_account: it is an attempted,
    # uncompleted instruction, not a missing or executed additional budget unit.
    assert len(steps)==67 and new['registers']==[hex(v)for v in reg]
    assert new['flags']==flags and old['xmm']==new['xmm']
    final=b['finalCodeObservation']['stackMemory'];assert final['readable']
    memory={int(final['address'],16)+i:v for i,v in enumerate(bytes.fromhex(final['hex']))}
    known={n:v for n,v in stack.items()if n in memory}
    assert known and all(memory[n]==v for n,v in known.items())
    return dict(status='CONTEXT66_COMPLETED_PLUS_REJECTED_CALL_CONDITIONAL_MODEL_MATCHES_NOT_GAMEPLAY',
        instructionAddresses=steps,completedInstructions=66,finalRejectedCallAccounted=False,
        finalRejectedCallFramePushObserved=True,all16FinalRegistersMatch=True,finalFlags=flags,xmmUnchanged=True,
        knownStackBytesCompared=len(known),conditionedQpcBytes=8,
        unobservedReadConditions=['FLS index1','encoded pointer/cookie resolve to recorded FLS target',
            'thread C0/ B8 fields equal recorded context pointers','global context pointers compare equal',
            'thread flag C8 equals1 before the inferred write'],
        imageAndHeapReadsIndependentlyCaptured=False,finalHeapFlagWriteIndependentlyCaptured=False,
        qualifiedJsnowServicePreservationUsed=True,independentWindowsExecutionOracle=False,
        startupComplete=False,gameplayQualified=False,phoneUsed=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ['before','capture','manifest','output']:parser.add_argument('--'+n,type=Path,required=True)
    args=parser.parse_args();before,after,manifest=[read(p)for p in [args.before,args.capture,args.manifest]]
    assert after['previousStartupReceiptSHA256']==sha(args.before) and sha(args.manifest)==after['manifestSHA256']
    for p,r in [(args.before,before),(args.capture,after)]:
        for n,h in r['artifactSHA256'].items():assert sha(p.parent/n)==h,n
    assert read(args.capture.parent/'reentry.stdout')==after['result']
    report=model(before,after,manifest);rejected=[]
    for name in ['register','flags','returnToken','contextFlag','delta']:
        changed=copy.deepcopy(after);r=changed['result']
        if name=='register':r['sliceSamples'][-1]['registers'][1]='0x0'
        elif name=='flags':r['sliceSamples'][-1]['flags']^=0x40
        elif name=='delta':r['nativeInstructions']+=1
        else:
            memory=r['finalCodeObservation']['stackMemory']
            address=0x7000fe98 if name=='returnToken' else 0x7000fed8
            index=(address-int(memory['address'],16))*2
            memory['hex']=memory['hex'][:index]+'00'+memory['hex'][index+2:]
        try:model(before,changed,manifest)
        except AssertionError:rejected.append(name)
        else:raise AssertionError('Altered context evidence accepted: '+name)
    report.update(beforeReceiptSHA256=sha(args.before),captureReceiptSHA256=sha(args.capture),
        manifestSHA256=sha(args.manifest),changedEvidenceRejected=rejected,
        sourceSHA256={str(Path(__file__).resolve().relative_to(ROOT)):sha(__file__)},rawEvidenceModified=False)
    with args.output.open('x')as stream:stream.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ['status','knownStackBytesCompared','changedEvidenceRejected']}))


if __name__=='__main__':main()
