#!/usr/bin/env python3
"""Compare startup while checking opaque per-process pointer encodings.

The earlier strict comparator already validates calls31/32's null/function
encoding pair. Later EncodePointer results use the SAME process encoding seed.
Check them independently against that captured null result before conditioning
only their opaque RAX output for comparison. Never change raw evidence or relax
arguments, flags, memory, LastError, execute guards or other API results.
"""
import copy

from compare_jsnow_global_cookie_startup import compare_prefix as existing_prefix

MASK=(1<<64)-1


def rol17(value):return ((value<<17)|(value>>47))&MASK


def encodings(record,manifest,prefix_records):
    trace=record['result']['apiTrace'][:prefix_records]
    first=trace[30]
    assert first['call']==31 and first['function']=='EncodePointer' and first['arguments'][0]=='0x0'
    encoded_null=int(first['raxAfter'],16)
    checked=[]
    for call in trace:
        if call['function']!='EncodePointer':continue
        assert call['library']=='kernel32.dll' and call['nameSource']=='import' and call['handled']==1
        rva=int(call['ip'],16)-0x140000000
        op=manifest['operations'][str(rva)]
        assert op['bytes']==op['guardExpectedBytes'] and op['opcode']==255 and 'importSlot' in op
        assert manifest['imports'][str(op['importSlot'])]['name']=='EncodePointer'
        assert call['lastErrorBefore']==call['lastErrorAfter']
        argument=int(call['arguments'][0],16)
        assert int(call['raxAfter'],16)==encoded_null^rol17(argument),call['call']
        checked.append(call['call'])
    assert checked[:2]==[31,32]
    return dict(checkedCalls=checked,encodingSeedFromActualNullCall=31,
        processEncodingRelationshipVerified=True,fixedWindowsEncodingRepresentationAssumed=False,
        hostPointersExposed=False)


def compare_prefix(before,after,manifest):
    count=len(before['result']['apiTrace'])
    assert len(after['result']['apiTrace'])>=count
    proofs=[encodings(record,manifest,count) for record in (before,after)]
    assert proofs[0]['checkedCalls']==proofs[1]['checkedCalls']
    left,right=copy.deepcopy(before),copy.deepcopy(after)
    conditioned=[]
    for old,new in zip(left['result']['apiTrace'],right['result']['apiTrace']):
        if old['call']<=62 or old['function']!='EncodePointer':continue
        assert new['function']=='EncodePointer' and new['call']==old['call']
        new['raxAfter']=old['raxAfter']
        conditioned.append(dict(call=old['call'],field='raxAfter',
            condition='actual null encoding plus independent rotate/XOR relationship; all arguments and other fields remain strict'))
    result=existing_prefix(left,right,manifest)
    result.update(additionalPointerEncodingProofs=proofs,additionalOpaqueEncodingFields=conditioned,
        rawEvidenceModified=False)
    return result
