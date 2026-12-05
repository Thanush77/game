#!/usr/bin/env python3
"""Independent, trace-conditioned model of the26-instruction startup passage.

Two image reads were not sampled: zero initialization flag and FLS index1.
They are explicit conditions inferred from the reached call/state, not invented
memory observations. The model is not a Windows execution oracle.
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
def flags_sub(flags,left,right):
    value=(left-right)&MASK
    bits=(int(left<right)|((int(value&255).bit_count()%2==0)<<2)|
        (int(bool((left^right^value)&16))<<4)|(int(value==0)<<6)|
        (int(bool(value>>63))<<7)|(int(bool(((left^right)&(left^value))>>63))<<11))
    return (flags&~0x8d5)|bits


def analyze(before,after,manifest):
    a,b=before['result'],after['result'];assert a['resumeAddress']=='0x141809000' and b['resumeAddress']=='0x141816998'
    assert a['status']==b['status']==10 and b['nativeInstructions']-a['nativeInstructions']==26
    assert b['apiCalls']-a['apiCalls']==1 and not after['originalGuestInstructionsSkipped']
    old,new=a['sliceSamples'][-1],b['sliceSamples'][-1]
    reg=[int(v,16)for v in old['registers']];flags=old['flags'];stack={};steps=[]
    prior=a['finalCodeObservation']['stackMemory'];assert prior['readable']
    stack.update({int(prior['address'],16)+i:v for i,v in enumerate(bytes.fromhex(prior['hex']))})
    # Only this actual surviving clock word is conditioned; all other shared
    # stack bytes and every modeled call/prologue write must match exactly.
    old_qpc,new_qpc=[r['apiTrace'][28]['outputAfter']for r in [a,b]]
    assert old_qpc['address']==new_qpc['address'] and old_qpc['bytes']==new_qpc['bytes']==8
    qpc=int(old_qpc['address'],16)
    if all(qpc+i in stack for i in range(8)):
        assert bytes(stack[qpc+i]for i in range(8))==bytes.fromhex(old_qpc['hex'])
        stack.update({qpc+i:v for i,v in enumerate(bytes.fromhex(new_qpc['hex']))})
    def op(address,expected):
        item=manifest['operations'][str(address-0x140000000)]
        assert item['bytes']==expected and item['guardExpectedBytes']==expected
        steps.append(hex(address))
    def write64(address,value):stack.update({address+i:v for i,v in enumerate((value&MASK).to_bytes(8,'little'))})
    def push(value):reg[4]=(reg[4]-8)&MASK;write64(reg[4],value)
    def sub(amount):
        nonlocal flags
        flags=flags_sub(flags,reg[4],amount);reg[4]=(reg[4]-amount)&MASK
    op(0x141809000,'e8036f0000');push(0x141809005)
    op(0x14180ff08,'4883ec28');sub(40)
    op(0x14180ff0c,'833d95c1770100') # condition: initialized flag is zero
    op(0x14180ff13,'7514') # condition: branch not taken
    op(0x14180ff15,'b9fdffffff');reg[1]=0xfffffffd
    op(0x14180ff1a,'e8c1030000');push(0x14180ff1f)
    op(0x1418102e0,'488bc4');reg[0]=reg[4]
    for address,code,offset,index in [(0x1418102e3,'48895808',8,3),(0x1418102e7,'48897010',16,6),
                                    (0x1418102eb,'48897818',24,7),(0x1418102ef,'4c897020',32,14)]:
        op(address,code);write64(reg[0]+offset,reg[index])
    op(0x1418102f3,'4157');push(reg[15])
    op(0x1418102f5,'4883ec30');sub(48)
    op(0x1418102f9,'8bf9');reg[7]=reg[1]&0xffffffff
    op(0x1418102fb,'4183cfff');reg[15]=0xffffffff # later SUB overwrites defined arithmetic flags
    op(0x1418102ff,'e8a484ffff');push(0x141810304)
    op(0x1418087a8,'4053');push(reg[3])
    op(0x1418087aa,'4883ec20');sub(32)
    op(0x1418087ae,'e819000000');push(0x1418087b3)
    op(0x1418087cc,'48895c2408');write64(reg[4]+8,reg[3])
    op(0x1418087d1,'57');push(reg[7])
    op(0x1418087d2,'4883ec20');sub(32)
    op(0x1418087d6,'ff15e0bb0c00');push(0x1418087dc)
    calls=b['apiTrace'][len(a['apiTrace']):];assert len(calls)==1;call=calls[0]
    assert call['function']=='GetLastError' and call['handled']==1 and call['ip']=='0x1418087d6'
    assert int(call['stackPointer'],16)==reg[4] and int(call['raxBefore'],16)==reg[0]
    assert call['lastErrorBeforeReadable'] and call['lastErrorBefore']==0
    assert call['raxAfter']=='0x0' and call['lastErrorAfter']==0
    reg[0]=0;reg[4]+=8 # qualified JSNOW service preserves the other registers/flags
    op(0x1418087dc,'8b0db24b6700');reg[1]=1 # condition: actual FLS index read, not separately sampled
    op(0x1418087e2,'8bf8');reg[7]=reg[0]&0xffffffff
    op(0x1418087e4,'e8afe10000');push(0x1418087e9)
    assert len(steps)==26 and new['registers']==[hex(value)for value in reg]
    assert new['flags']==flags and old['xmm']==new['xmm']
    observed=b['finalCodeObservation']['stackMemory'];assert observed['readable']
    memory={int(observed['address'],16)+i:v for i,v in enumerate(bytes.fromhex(observed['hex']))}
    known={address:value for address,value in stack.items()if address in memory}
    assert known and all(memory[address]==value for address,value in known.items())
    return dict(status='POST_ENVIRONMENT26_STEP_CONDITIONAL_REGISTER_STACK_MODEL_MATCHES_NOT_GAMEPLAY',
        instructionAddresses=steps,all16FinalRegistersMatch=True,finalFlags=flags,xmmUnchanged=True,
        knownStackBytesCompared=len(known),conditionedQpcBytes=8,
        unobservedImageReadConditions=['initialization flag equals zero','FLS index equals one'],
        imageReadValuesIndependentlyCaptured=False,qualifiedJsnowGetLastErrorPreservationUsed=True,
        actualAPIHasNoParametersRawRegistersAreNotArguments=True,
        independentWindowsExecutionOracle=False,startupComplete=False,gameplayQualified=False,phoneUsed=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['before','capture','manifest','output']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();before,after,manifest=[read(p)for p in [args.before,args.capture,args.manifest]]
    assert after['previousStartupReceiptSHA256']==sha(args.before) and sha(args.manifest)==after['manifestSHA256']
    for path,record in [(args.before,before),(args.capture,after)]:
        for name,digest in record['artifactSHA256'].items():assert sha(path.parent/name)==digest,name
    assert read(args.capture.parent/'reentry.stdout')==after['result']
    report=analyze(before,after,manifest);rejected=[]
    for name in ['register','flags','returnToken','delta']:
        changed=copy.deepcopy(after);result=changed['result']
        if name=='register':result['sliceSamples'][-1]['registers'][15]='0xffffffffffffffff'
        elif name=='flags':result['sliceSamples'][-1]['flags']^=0x40
        elif name=='delta':result['nativeInstructions']+=1
        else:
            memory=result['finalCodeObservation']['stackMemory'];offset=(0x7000fe88-int(memory['address'],16))*2
            memory['hex']=memory['hex'][:offset]+'00'+memory['hex'][offset+2:]
        try:analyze(before,changed,manifest)
        except AssertionError:rejected.append(name)
        else:raise AssertionError('Altered state accepted: '+name)
    report.update(beforeReceiptSHA256=sha(args.before),captureReceiptSHA256=sha(args.capture),
        manifestSHA256=sha(args.manifest),sourceSHA256={str(Path(__file__).resolve().relative_to(ROOT)):sha(__file__)},
        changedEvidenceRejected=rejected,rawEvidenceModified=False)
    with args.output.open('x')as stream:stream.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ['status','knownStackBytesCompared','changedEvidenceRejected']}))


if __name__=='__main__':main()
