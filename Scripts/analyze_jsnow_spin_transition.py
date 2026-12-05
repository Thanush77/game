#!/usr/bin/env python3
"""Check actual GTA lock calls and the following captured changed-code stop."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from analyze_jsnow_callback_transition import inspect


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())


def lookup_prefix(record,ops):
    # inspect() describes only the lookup chain. Keep the sealed full record
    # intact and label the scope of this arithmetic view explicitly.
    view=copy.deepcopy(record);view['result']['apiTrace']=view['result']['apiTrace'][:62]
    return {'scope':'first62ActualAPIRecordsOnly',**inspect(view,ops)}


def analyze(before,after,manifest):
    assert before['status']=='ORIGINAL_PACKAGE_LOOKUP_ADVANCED_EXPLICIT_GUEST_IDENTITY_NOT_GAMEPLAY'
    assert after['status']=='ORIGINAL_SPIN_LOCK_INITIALIZATION_ADVANCED_UNCHANGED_LIMITS_NOT_GAMEPLAY'
    assert not before.get('failure') and not after.get('failure')
    assert before['gameSHA256']==after['gameSHA256']==manifest['inputSHA256']
    a,b=before['result'],after['result'];ops=manifest['operations']
    assert a['sliceSamples'][:-1]==b['sliceSamples'][:-1]
    assert a['targetInstructions']==b['targetInstructions']==14500559494
    math=[lookup_prefix(r,ops)for r in [before,after]]
    allowed={26:{'outputAfter'},27:{'raxBefore'},29:{'outputAfter'},31:{'raxAfter'},32:{'raxBefore','raxAfter'},33:{'raxBefore'}}
    changes=[]
    for old,new in zip(a['apiTrace'],b['apiTrace'][:62]):
        index=old['call'];assert index==new['call']
        fields={k for k in old.keys()|new.keys()if old.get(k)!=new.get(k)}
        assert fields<=allowed.get(index,{'raxBefore'}if 35<=index<=62 else set())
        if 'outputAfter'in fields:assert {k:v for k,v in old['outputAfter'].items()if k!='hex'}=={k:v for k,v in new['outputAfter'].items()if k!='hex'}
        if fields:changes.append({'call':index,'fields':sorted(fields)})
    calls=b['apiTrace'][62:];assert len(calls)==14 and len(b['apiTrace'])==b['apiCalls']==76
    expected=b'\xff'*12+b'\0'*28
    for i,c in enumerate(calls):
        assert c['call']==63+i and c['function']=='InitializeCriticalSectionAndSpinCount' and c['ip']=='0x141809ff1'
        address=0x142f76610+40*i
        assert list(map(lambda n:int(n,16),c['arguments'][:2]))==[address,4000]
        assert c['handled']==1 and c['raxAfter']=='0x1' and c['lastErrorBefore']==c['lastErrorAfter']==0
        for which,raw in [('outputBefore',bytes(40)),('outputAfter',expected)]:
            memory=c[which];assert memory['readable'] and memory['bytes']==40 and int(memory['address'],16)==address
            assert bytes.fromhex(memory['hex'])==raw
    assert b['status']==10 and b['resumeAddress']==b['stopTarget']=='0x141816960'
    s=b['sliceSamples'][-1];registers=list(map(lambda n:int(n,16),s['registers']))
    assert registers[0]==1 and registers[1]==0x141808674 and registers[4]==0x7000ff68
    # TEST EAX,EAX in the original caller sees the helper's TRUE result.
    assert ops[str(0x1808924)]['bytes']=='85c0' and s['flags']&0x8c5==0
    assert ops[str(0x180892f)]['bytes']=='e82ce00000' and ops[str(0x180892f)]['callTarget']==0x1816960
    stack=s['stackMemory'];raw=bytes.fromhex(stack['hex']);offset=registers[4]-int(stack['address'],16)
    assert stack['readable'] and offset>=0 and offset+8<=len(raw)
    assert int.from_bytes(raw[offset:offset+8],'little')==0x141808934
    memory=b['finalCodeObservation']['imageProbes'][-1]
    assert memory['readable'] and memory['address']==b['resumeAddress'] and memory['bytes']==32
    captured=bytes.fromhex(memory['hex']);assert len(captured)==32 and captured[:7]==bytes.fromhex('488b0539567701')
    assert ops[str(0x1816960)]['bytes']=='34' and captured[0]!=0x34
    return {'status':'ACTUAL_FOURTEEN_LOCKS_AND_CHANGED_CODE_BOUNDARY_VERIFIED_NOT_GAMEPLAY',
        'apiPrefixRecordsCompared':62,'lookupArithmetic':math,'explainedRawAPIDifferences':changes,
        'actualInitializerCalls':14,'allInitializerOutputsAndLastErrorChecked':True,
        'originalSetupReturnedTrueToItsActualCaller':True,'callerReturnTokenChecked':True,
        'nativeInstructionDelta':b['nativeInstructions']-a['nativeInstructions'],
        'capturedCodeAddress':b['resumeAddress'],'capturedCodeBytes':32,
        'oldExpectedFirstByte':'34','capturedFirstByte':'48','guardStoppedStaleTranslation':True,
        'loopHas36TableEntriesButOnly14InitializationCallsObserved':True,
        'independentWindowsOracle':False,'startupComplete':False,'gameplayQualified':False,'phoneUsed':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['before','after','prepared','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();before,after=read(a.before),read(a.after);manifest=read(a.prepared/'manifest.json')
    assert sha(a.prepared/'manifest.json')==after['manifestSHA256']
    r=analyze(before,after,manifest)
    r.update(beforeReceiptSHA256=sha(a.before),afterReceiptSHA256=sha(a.after),manifestSHA256=after['manifestSHA256'],
        sourceSHA256={str(f):sha(f)for f in [Path(__file__),Path(__file__).with_name('analyze_jsnow_callback_transition.py')]})
    with a.output.open('x')as f:f.write(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in ['status','actualInitializerCalls','nativeInstructionDelta']}))


if __name__=='__main__':main()
