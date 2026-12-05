#!/usr/bin/env python3
"""Check the original LCMap lookup transition, including clock-derived state.

Trace consistency only; neither a Windows oracle nor a game/phone/FPS result.
Do not discard changed registers simply because both runs kept executing.
"""
import argparse
import hashlib
import json
from pathlib import Path
from analyze_jsnow_callback_transition import inspect,final_lookup_state

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())

def analyze(before,after,manifest):
    assert not before.get('failure') and not after.get('failure')
    assert after['status']=='ORIGINAL_MAPPING_LOOKUP_ADVANCED_UNCHANGED_LIMITS_NOT_GAMEPLAY'
    assert before['gameSHA256']==after['gameSHA256']==manifest['inputSHA256']
    a,b=before['result'],after['result']
    assert a['targetInstructions']==b['targetInstructions']==14500559494
    assert a['sliceSamples'][:-1]==b['sliceSamples'][:-1]
    old_math,new_math=inspect(before,manifest['operations']),inspect(after,manifest['operations'])
    prefix_count=60;changes=[]
    allowed={26:{'outputAfter'},27:{'raxBefore'},29:{'outputAfter'},
        31:{'raxAfter'},32:{'raxBefore','raxAfter'},33:{'raxBefore'}}
    for previous,current in zip(a['apiTrace'][:prefix_count],b['apiTrace'][:prefix_count]):
        index=previous['call'];assert index==current['call']
        fields={k for k in previous.keys()|current.keys()if previous.get(k)!=current.get(k)}
        assert fields<=allowed.get(index,{'raxBefore'}if 35<=index<=prefix_count else set())
        if 'outputAfter'in fields:
            assert {k:v for k,v in previous['outputAfter'].items()if k!='hex'}=={k:v for k,v in current['outputAfter'].items()if k!='hex'}
        if fields:changes.append({'call':index,'fields':sorted(fields)})
    assert len(a['apiTrace'])==61 and len(b['apiTrace'])==62
    old_stop,passed,next_call=a['apiTrace'][-1],b['apiTrace'][-2],b['apiTrace'][-1]
    assert old_stop['ip']==passed['ip']=='0x141816d92'
    assert not old_stop['handled'] and passed['handled']==1 and passed['raxAfter']=='0x760013f0'
    assert bytes.fromhex(old_stop['inputString']['hex'])==bytes.fromhex(passed['inputString']['hex'])==b'LCMapStringEx\0'
    assert passed['lastErrorBefore']==passed['lastErrorAfter']==0
    assert next_call['function']=='GetProcAddress' and not next_call['handled']
    assert next_call['ip']=='0x141816db0' and bytes.fromhex(next_call['inputString']['hex'])==b'GetCurrentPackageId\0'
    return {'allPreFinalRecordedSnapshotsIdentical':True,'apiPrefixRecordsCompared':prefix_count,
        'allOtherAPIPrefixFieldsIdentical':True,'explainedRawAPIDifferences':changes,
        'beforeArithmetic':old_math,'afterArithmetic':new_math,
        'beforeFinalState':final_lookup_state(before,old_math),'afterFinalState':final_lookup_state(after,new_math),
        'oldMappingLookupHandled':True,'mappingBodyObserved':any(c['function']=='LCMapStringEx'for c in b['apiTrace']),
        'nextLookup':'GetCurrentPackageId','nextLookupAddress':next_call['ip'],
        'nativeInstructionDelta':b['nativeInstructions']-a['nativeInstructions'],
        'gameplayQualified':False,'phoneUsed':False,'independentWindowsOracle':False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--before',required=True,type=Path);p.add_argument('--after',required=True,type=Path)
    p.add_argument('--prepared',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();before,after=read(a.before),read(a.after);manifest=read(a.prepared/'manifest.json')
    assert sha(a.prepared/'manifest.json')==after['manifestSHA256']
    result=analyze(before,after,manifest)
    result.update({'status':'ACTUAL_MAPPING_LOOKUP_ADVANCED_CLOCK_AND_FINAL_STATE_CHECKED_NOT_GAMEPLAY',
        'beforeReceiptSHA256':sha(a.before),'afterReceiptSHA256':sha(a.after),
        'manifestSHA256':sha(a.prepared/'manifest.json'),
        'sourceSHA256':{str(p):sha(p)for p in [Path(__file__),Path(__file__).with_name('analyze_jsnow_callback_transition.py')]}})
    with a.output.open('x')as f:f.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k]for k in ['status','nativeInstructionDelta','nextLookup','mappingBodyObserved']}))

if __name__=='__main__':main()
