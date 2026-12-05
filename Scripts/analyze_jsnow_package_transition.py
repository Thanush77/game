#!/usr/bin/env python3
"""Check the observed lookup-to-lock startup transition without inventing memory.

This is consistency of captured evidence and original instruction bytes, not an
independent Windows oracle, completed startup, game frame or performance result.
"""
import argparse
import hashlib
import json
from pathlib import Path
from analyze_jsnow_callback_transition import inspect, final_lookup_state


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def analyze(before, after, manifest):
    assert not before.get('failure') and not after.get('failure')
    assert before['status']=='ORIGINAL_MAPPING_LOOKUP_ADVANCED_UNCHANGED_LIMITS_NOT_GAMEPLAY'
    assert after['status']=='ORIGINAL_PACKAGE_LOOKUP_ADVANCED_EXPLICIT_GUEST_IDENTITY_NOT_GAMEPLAY'
    assert before['gameSHA256']==after['gameSHA256']==manifest['inputSHA256']
    a,b=before['result'],after['result'];ops=manifest['operations']
    assert a['targetInstructions']==b['targetInstructions']==14500559494
    assert a['sliceSamples'][:-1]==b['sliceSamples'][:-1]
    old_math,new_math=inspect(before,ops),inspect(after,ops)
    changed=[]
    allowed={26:{'outputAfter'},27:{'raxBefore'},29:{'outputAfter'},
             31:{'raxAfter'},32:{'raxBefore','raxAfter'},33:{'raxBefore'}}
    for previous,current in zip(a['apiTrace'][:61],b['apiTrace'][:61]):
        index=previous['call'];assert index==current['call']
        fields={k for k in previous.keys()|current.keys()if previous.get(k)!=current.get(k)}
        assert fields<=allowed.get(index,{'raxBefore'}if 35<=index<=61 else set())
        if 'outputAfter'in fields:
            assert {k:v for k,v in previous['outputAfter'].items()if k!='hex'}=={k:v for k,v in current['outputAfter'].items()if k!='hex'}
        if fields:changed.append({'call':index,'fields':sorted(fields)})
    assert len(a['apiTrace'])==len(b['apiTrace'])==62
    old_stop,passed=a['apiTrace'][-1],b['apiTrace'][-1]
    assert old_stop['ip']==passed['ip']=='0x141816db0'
    assert old_stop['handled']==0 and passed['handled']==1 and passed['raxAfter']=='0x76001400'
    assert passed['lastErrorBefore']==passed['lastErrorAfter']==0
    assert bytes.fromhex(old_stop['inputString']['hex'])==bytes.fromhex(passed['inputString']['hex'])==b'GetCurrentPackageId\0'
    # Every post-lookup instruction on the observed first-entry route. The table
    # flag was not captured: reaching the call establishes the branch taken, not
    # an independent readback of that flag or the uninitialized lock object.
    anchors={0x1816db6:'483305c3686600',0x1816dbd:'488905bc527701',
        0x1816dc4:'4883c420',0x1816dc8:'5b',0x1816dc9:'c3',
        0x180891f:'e890160000',0x1809fb4:'48895c2408',0x1809fb9:'4889742410',
        0x1809fbe:'57',0x1809fbf:'4883ec20',0x1809fc3:'33f6',
        0x1809fc5:'488d1d44346700',0x1809fcc:'8d7e24',0x1809fcf:'837b0801',
        0x1809fd3:'7522',0x1809fd5:'4863c6',0x1809fd8:'488d1531c67601',
        0x1809fdf:'ffc6',0x1809fe1:'488d0c80',0x1809fe5:'488d0cca',
        0x1809fe9:'baa00f0000',0x1809fee:'48890b',0x1809ff1:'ff15a5a30c00'}
    for rva,raw in anchors.items():assert ops[str(rva)]['bytes']==ops[str(rva)]['guardExpectedBytes']==raw
    assert b['nativeInstructions']-a['nativeInstructions']==len(anchors)==23
    final=b['sliceSamples'][-1];regs=list(map(lambda n:int(n,16),final['registers']))
    assert final['instructions']==b['nativeInstructions'] and final['ip']==b['resumeAddress']=='0x141809ff1'
    assert b['status']==9 and b['missingLibrary']=='kernel32.dll' and b['missingFunction']=='InitializeCriticalSectionAndSpinCount'
    slot=ops[str(0x1809ff1)]['importSlot'];entry=manifest['imports'][str(slot)]
    assert entry['library']==b['missingLibrary'] and entry['name']==b['missingFunction']
    assert int(b['stopTarget'],16)==0x7fff00000000+entry['function']
    # The import was rejected before observer.invoke. It is an attempted call,
    # with no fabricated API trace/body response and no missing-buffer claim.
    assert b['apiCalls']==final['apiCalls']==63 and len(b['apiTrace'])==62
    assert b['apiTraceTruncated'] is False
    assert regs[:3]==[0,0x142f76610,4000] and regs[3]==0x141e7d410
    assert regs[4]==0x7000ff38 and regs[6:8]==[1,36]
    assert final['flags']&0x8d5==0 # INC 0 -> 1; carry from CMP(1,1).
    stack=final['stackMemory'];assert stack['readable']
    offset=regs[4]-int(stack['address'],16);raw=bytes.fromhex(stack['hex'])
    assert 0<=offset and offset+56<=len(raw)==stack['bytes']
    assert int.from_bytes(raw[offset:offset+8],'little')==0x141809ff7
    assert int.from_bytes(raw[offset+48:offset+56],'little')==0x141808924
    assert not any(c['function']=='GetCurrentPackageId'for c in b['apiTrace'])
    return {'allPreFinalRecordedSnapshotsIdentical':True,'apiPrefixRecordsCompared':61,
        'allOtherAPIPrefixFieldsIdentical':True,'explainedRawAPIDifferences':changed,
        'beforeArithmetic':old_math,'afterArithmetic':new_math,'beforeFinalState':final_lookup_state(before,old_math),
        'guardedRouteInstructionsChecked':len(anchors),'nativeInstructionDelta':23,
        'packageLookupResolved':True,'packageBodyObserved':False,
        'nextImport':entry['name'],'nextImportAddress':final['ip'],'nextLockObject':hex(regs[1]),
        'requestedSpinCount':regs[2],'loopEntries':regs[7],'initializedCountNotYetObserved':True,
        'importReturnAndCallerReturnOnCapturedStack':True,'definedFinalFlagsConsistent':True,
        'unobservedRejectedImportAttempts':1,'apiTraceCapacityNotExhausted':True,
        'tableFlagAndLockObjectBytesNotCaptured':True,'independentWindowsOracle':False,
        'startupComplete':False,'gameplayQualified':False,'phoneUsed':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['before','after','prepared','output']:p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args();before,after=read(a.before),read(a.after);manifest=read(a.prepared/'manifest.json')
    assert sha(a.prepared/'manifest.json')==after['manifestSHA256']
    result=analyze(before,after,manifest)
    result.update({'status':'ACTUAL_PACKAGE_LOOKUP_TO_FIRST_LOCK_CONSISTENT_NOT_GAMEPLAY',
        'beforeReceiptSHA256':sha(a.before),'afterReceiptSHA256':sha(a.after),
        'manifestSHA256':sha(a.prepared/'manifest.json'),
        'sourceSHA256':{str(f):sha(f)for f in [Path(__file__),Path(__file__).with_name('analyze_jsnow_callback_transition.py')]}})
    with a.output.open('x')as f:f.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k]for k in ['status','nextImport','nativeInstructionDelta','unobservedRejectedImportAttempts']}))


if __name__=='__main__':main()
