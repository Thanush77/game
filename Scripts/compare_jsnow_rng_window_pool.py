#!/usr/bin/env python3
"""Historical prefix comparison under an independently qualified two-million window."""
import copy
from pathlib import Path
from compare_jsnow_metadata_progress import compare_prefix as metadata_prefix
from compare_jsnow_pointer_encoding import rol17

POLICY=dict(prefixRVA='0x382abbb',anchorRVA='0x1108',followup=1000000,
    globalAndWallBoundsUnchanged=True,prefixSnapshotRetained=True,
    reason='Observe the second pool after the verified first constructor return; existing window was consumed by the first pool')

def relationships(record,manifest):
    trace=record['result']['apiTrace'];assert len(trace)>=257
    seed=int(trace[30]['raxAfter'],16);proofs=[]
    for offset,callback,end,next_end,owner in (
        (239,0x141998bac,0x72002270,0x72002278,0x141f1b4d0),
        (246,0x141998bd0,0x72002278,0x72002280,0x141f1f4d0)):
        calls=trace[offset:offset+7]
        names=['EnterCriticalSection','DecodePointer','DecodePointer','HeapSize','EncodePointer','EncodePointer','LeaveCriticalSection']
        ips=['0x141809e69','0x1417f7ffd','0x1417f800d','0x141803612','0x1417f809b','0x1417f80a8','0x14180a025']
        for i,(call,name,ip)in enumerate(zip(calls,names,ips,strict=True)):
            assert call['call']==offset+i+1 and call['function']==name and call['ip']==ip
            assert call['library']=='kernel32.dll' and call['nameSource']=='import' and call['handled']==1
            assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
            assert call['lastErrorBefore']==call['lastErrorAfter']==0
            op=manifest['operations'][str(int(ip,16)-0x140000000)]
            assert op['bytes']==op['guardExpectedBytes'] and manifest['imports'][str(op['importSlot'])]['name']==name
        assert int(calls[0]['raxBefore'],16)==int(calls[0]['raxAfter'],16)==owner
        for index,address in ((1,0x72002260),(2,end)):
            assert int(calls[index]['arguments'][0],16)==seed^rol17(address)
            assert int(calls[index]['raxAfter'],16)==address
            assert calls[index]['raxBefore']==calls[index-1]['raxAfter']
        for index,address in ((4,callback),(5,next_end)):
            assert int(calls[index]['arguments'][0],16)==address
            assert int(calls[index]['raxAfter'],16)==seed^rol17(address)
        assert calls[5]['raxBefore']==calls[4]['raxAfter']
        proofs.append(dict(firstCall=offset+1,seedCall=31,callback=hex(callback),oldEnd=hex(end),newEnd=hex(next_end)))
    return proofs

def compare_prefix(baseline,anchor,foundation,before,after,manifest):
    a,b=before['result'],after['result']
    assert after['_qualifiedRngFollowupWindow']==2000000
    assert after['stagedObservationChange']==POLICY
    assert before['targetFollowupInstructions']==after['targetFollowupInstructions']==b['followupInstructionLimit']==1000000
    assert b['orderedObservationStages']is True and b['prefixTargetReached']is True and b['observationTargetReached']is True
    assert b['observationStopRVA']==a['observationStopRVA']=='0x382abbb'
    assert b['followupAnchorRVA']=='0x1108'
    assert b['prefixTargetInstructions']==a['targetInstructions']==14500559494
    assert a['targetInstructions']<b['targetInstructions']<a['nativeInstructions']
    assert b['targetInstructions']<=b['nativeInstructions']<=after['instructionCeiling']
    assert b['sliceSamples'][-1]['instructions']==b['nativeInstructions']
    assert b['nativeInstructions']-b['targetInstructions']<=2000000
    if b['status']==5 and not b['observationWallLimitReached'] and b['nativeInstructions']<after['instructionCeiling']:
        assert b['nativeInstructions']-b['targetInstructions']==2000000
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated']
    oldcmd=next(c for c in before['commands']if Path(c[0]).name=='caffeinate')
    newcmd=next(c for c in after['commands']if Path(c[0]).name=='caffeinate')
    assert len(newcmd)==len(oldcmd)+1 and newcmd[:-1][:2]==oldcmd[:2]
    assert newcmd[3:-1]==oldcmd[3:] and newcmd[-1]==str(0x1108)
    samples=b['sliceSamples'];assert a['sliceSamples'][:-1]==samples[:len(a['sliceSamples'])-1]
    matches=[s for s in samples if s['instructions']==b['targetInstructions']and s['ip']=='0x140001108']
    assert len(matches)==1 and matches[0]['apiCalls']==242 and matches[0]['registers'][0]=='0x141f1b4d0'
    # The established comparator understands one target. Validate the two-stage
    # policy/command/retained snapshot first, then adapt only its comparison view.
    # Raw API records, snapshots and saved result remain untouched.
    view=copy.deepcopy(after)
    view['result']['targetInstructions']=b['prefixTargetInstructions']
    next(c for c in view['commands']if Path(c[0]).name=='caffeinate').pop()
    previous=metadata_prefix(baseline,anchor,foundation,view,manifest)
    proofs=[relationships(r,manifest)for r in (before,after)]
    left=copy.deepcopy(a['apiTrace'][239:257]);right=copy.deepcopy(b['apiTrace'][239:257]);conditioned=[]
    for number in (241,242,248,249):
        i=number-240;right[i]['arguments'][0]=left[i]['arguments'][0];conditioned.append([number,'arguments[0]'])
    for number in (244,245,251,252):
        i=number-240;right[i]['raxAfter']=left[i]['raxAfter'];conditioned.append([number,'raxAfter'])
    for number in (245,252):
        i=number-240;right[i]['raxBefore']=left[i]['raxBefore'];conditioned.append([number,'raxBefore'])
    assert left==right,'Established calls 240–257 differ outside independently verified opaque fields'
    return dict(metadataPrefix=previous,backendPrefixRecordsCompared=257,retainedEarlierSamplesCompared=len(a['sliceSamples'])-1,
        latePointerRelationships=proofs,lateOpaqueFieldsConditioned=conditioned,
        twoStageObservationExplicitlyValidated=True,rawEvidenceModified=False,
        comparisonOnlyMetadataFields=['result.targetInstructions','caffeinate command second observation argument'],
        terminalStateComparedAsEqual=False)
