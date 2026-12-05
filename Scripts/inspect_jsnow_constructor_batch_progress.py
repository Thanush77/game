#!/usr/bin/env python3
"""Inspect actual original-entry batch progress without treating counts as FPS."""
import argparse
import copy
import json
from pathlib import Path
import struct
from compare_jsnow_constructor_batch_progress import ROOT, BASE, load_inputs, compare, read, sha
import check_jsnow_constructor_batch_model as core


def findings(inputs, after):
    evidence=inputs['evidence'];old=evidence['before'];a,b=old['result'],after['result'];manifest=evidence['manifest']
    assert after['status']=='ORIGINAL_GTA_CONSTRUCTOR_BATCH_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert not after.get('failure') and not b['observationWallLimitReached'] and not b['apiTraceTruncated']
    assert b['nativeInstructions']>a['nativeInstructions'] and b['apiCalls']>=a['apiCalls']
    assert (b['status'],b['resumeAddress'],b['stopTarget'])!=(a['status'],a['resumeAddress'],a['stopTarget'])
    assert b['sliceSamples'][-1]['instructions']==b['nativeInstructions']
    assert b['sliceSamples'][-1]['ip']==b['finalCodeObservation']['ip']==b['resumeAddress']
    trace=b['apiTrace'];additional=trace[283:];calls=[]
    for index,record in enumerate(additional,284):
        assert record['call']==index
        if record['nameSource']=='import':
            op=manifest['operations'][str(int(record['ip'],16)-0x140000000)]
            entry=manifest['imports'][str(op['importSlot'])]
            assert op['bytes']==op['guardExpectedBytes'] and entry['name']==record['function']
        calls.append({key:record[key]for key in ('call','ip','function','arguments','handled',
            'raxBefore','raxAfter','lastErrorBefore','lastErrorAfter','outputBefore','outputAfter')})
    for key in ('constructorIntakeCPUResultAndSnapshotUnchanged','constructorDependencyIntakeCPUResultAndSnapshotUnchanged'):
        assert b[key] is True
    assert b['terminalImageObservation']['cpuResultAndSnapshotUnchanged'] is True
    observations=list(b['terminalImageObservation']['windows'])+list(b['constructorIntakeAtStop']['windows'])
    for batch in b['constructorDependencyIntakeAtStop']['batches']:observations.extend(batch['constructorIntakeAtStop']['windows'])
    spans=[]
    for view in observations:
        w=view['window'];raw=bytes.fromhex(w['hex'])
        if not view['requestAdmitted']or not w['readable']:
            assert not raw and not w['readable'];continue
        assert len(raw)==w['bytes'];spans.append((int(w['address'],16),raw))
    union=core.atomic_union(spans)
    table_start=0x1419b0ee0;table_bytes=8061*8
    original_table=core.span_bytes(core.atomic_union([(int(v['window']['address'],16),bytes.fromhex(v['window']['hex']))
        for v in a['constructorIntakeAtStop']['windows']if v['requestAdmitted']and v['window']['readable']]),table_start,table_bytes)
    table=core.span_bytes(union,table_start,table_bytes)
    assert table==original_table,'live constructor pointer table changed'
    target=int(b['stopTarget'],16);address=int(b['resumeAddress'],16)
    operations=manifest['operations'];target_op=operations.get(str(target-0x140000000));stop_op=operations.get(str(address-0x140000000))
    target_views=[]
    for view in b['terminalImageObservation']['windows']:
        w=view['window']
        if view['requestAdmitted']and w['readable']and int(w['address'],16)==target:
            target_views.append(w)
    loop=None
    if address==0x141804ff2:
        regs=b['sliceSamples'][-1]['registers'];slot=int(regs[3],16)
        assert table_start<=slot<table_start+table_bytes and(slot-table_start)%8==0
        number=(slot-table_start)//8
        assert struct.unpack_from('<Q',table,number*8)[0]==target==int(regs[0],16)
        loop=dict(currentTableIndex=number,currentSlot=hex(slot),actualTarget=hex(target),
            tablePointerAndLiveCallTargetMatch=True,eachPriorInitializerReturnIndependentlyTraced=False)
    return dict(nativeBudgetDelta=b['nativeInstructions']-a['nativeInstructions'],
        apiDispatchDelta=b['apiCalls']-a['apiCalls'],additionalAPIRecords=len(additional),
        additionalHandledRecords=sum(record['handled']==1 for record in additional),
        inheritedComparisonCurrentHandledRecordCountMeansTraceLength=True,
        finalStatus=b['status'],finalAddress=b['resumeAddress'],finalStopTarget=b['stopTarget'],
        finalRegisters=b['sliceSamples'][-1]['registers'],finalFlags=b['sliceSamples'][-1]['flags'],
        finalXMM=b['sliceSamples'][-1]['xmm'],finalStack=b['sliceSamples'][-1]['stackMemory'],
        stopOperation=stop_op,targetOperation=target_op,targetCapturedWindows=target_views,
        finalLoopEvidence=loop,all8061LiveConstructorPointersPreserved=True,
        additionalAPIs=calls,allObservationOverlapsAgree=True,
        allPostStopCPUResultSnapshotChecksPreserved=True,oldBoundaryPassed=True,
        instructionCountsAloneUsedAsCorrectnessProof=False,independentWindowsOracle=False,
        completeInitialization=False,graphicsInitialized=False,gameFrameProduced=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    path=args.output.resolve();path.relative_to(BASE);assert not path.exists()
    folder=BASE/'gta-constructor-batch-startup-v1';after=read(folder/'receipt.json')
    core.verify_files(folder,after);assert after['result']==read(folder/'reentry.stdout')
    inputs=load_inputs(); assert compare(inputs,after,inputs['evidence']['manifest'],(folder/'OwnedStartupConsumer.c').read_text())==after['comparison']
    result=findings(inputs,after)
    report=dict(status='ORIGINAL_CONSTRUCTOR_BATCH_PROGRESS_INSPECTED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(folder/'receipt.json'),preparationReceiptSHA256=inputs['evidence']['recipeSHA256'],
        findings=result,rawEvidenceModified=False,alteredEvidenceRejected=[],
        sourceSHA256={'Scripts/inspect_jsnow_constructor_batch_progress.py':sha(__file__)})
    for label,mutate in {
        'regressedToPriorBoundary':lambda r:r.update(result=copy.deepcopy(inputs['evidence']['before']['result'])),
        'wrongFinalSampleCounter':lambda r:r['result']['sliceSamples'][-1].update(instructions=0),
        'wrongFinalSampleAddress':lambda r:r['result']['sliceSamples'][-1].update(ip='0x0'),
        'readChangedCPU':lambda r:r['result'].update(constructorDependencyIntakeCPUResultAndSnapshotUnchanged=False),
        'missingImportIdentity':lambda r:r['result']['apiTrace'][283].update(function='NotAnImportedFunction'),
    }.items():
        if label=='missingImportIdentity'and not result['additionalAPIs']:continue
        bad=copy.deepcopy(after);mutate(bad)
        try:findings(inputs,bad)
        except(AssertionError,ValueError,KeyError,TypeError)as error:report['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
        else:raise AssertionError('Altered progress accepted:'+label)
    path.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],**{k:result[k]for k in ('nativeBudgetDelta','apiDispatchDelta','additionalHandledRecords','finalStatus','finalAddress','finalStopTarget')})))


if __name__=='__main__':main()
