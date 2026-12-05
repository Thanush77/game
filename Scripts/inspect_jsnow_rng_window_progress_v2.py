#!/usr/bin/env python3
"""Inspect the actual original-entry continuation, not the synthetic qualifier."""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct
import check_jsnow_constructor_batch_model as core
from compare_jsnow_rng_window_progress_v2 import ROOT,BASE,read,sha
CAPTURE=BASE/'gta-rng-table-startup-v1'
FOLDER=BASE/'gta-rng-table-code-v1'


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--startup',type=Path,default=BASE/'gta-rng-window-startup-v2');a=p.parse_args()
    dest=a.output.resolve();dest.relative_to(BASE);assert not dest.exists()
    folder=a.startup.resolve();folder.relative_to(BASE);receipt=read(folder/'receipt.json');core.verify_files(folder,receipt)
    assert receipt['status']=='INCOMPLETE' and receipt['failure']=='AssertionError: '
    reconciliation_path=BASE/'rng-window-semantic-reconciliation-v1/receipt.json'
    reconciliation=read(reconciliation_path);core.verify_files(reconciliation_path.parent,reconciliation)
    assert reconciliation['status']=='ORIGINAL_GTA_RNG_WINDOW_RUN_INTERVAL_RECONCILED_NOT_GAMEPLAY'
    assert reconciliation['captureReceiptSHA256']==sha(folder/'receipt.json')
    comparison=reconciliation['comparison']
    result=receipt['result'];assert result==read(folder/'reentry.stdout')
    before=read(CAPTURE/'receipt.json');manifest=read(FOLDER/'prepared/manifest.json')
    assert comparison['all18098PriorAPIRecordsCompared']
    assert receipt['compiledRuntimeSourceSHA256']==before['compiledRuntimeSourceSHA256']
    for name,digest in receipt['compiledRuntimeSourceSHA256'].items():assert sha(folder/'sources'/name)==digest
    assert not result['apiTraceTruncated']and not result['observationWallLimitReached']and not result['interpreterInstructions']
    final=result['sliceSamples'][-1]
    assert final['instructions']==result['nativeInstructions']and final['ip']==result['resumeAddress']
    extra=result['apiTrace'][18098:];stack=final['stackMemory'];rsp=int(final['registers'][4],16)
    word=None;call_candidates=[]
    if stack['readable']:
        raw=bytes.fromhex(stack['hex']);assert len(raw)==stack['bytes']
        offset=rsp-int(stack['address'],16)
        if 0<=offset<=len(raw)-8:
            word=struct.unpack_from('<Q',raw,offset)[0]
            for at,op in manifest['operations'].items():
                if op.get('control')in('call','indirect-call')and int(at)+0x140000000+op['length']==word:
                    call_candidates.append(dict(callsite=hex(int(at)+0x140000000),encoding=op['bytes'],
                        guardedBytes=op.get('guardExpectedBytes'),successors=[hex(v+0x140000000)for v in op.get('successors',[])]))
    views=[]
    for index,item in enumerate(result['terminalImageObservation']['windows'][:5]):
        w=item['window'];views.append(dict(index=index,requestAdmitted=item['requestAdmitted'],address=w['address'],
            readable=w['readable'],bytes=w['bytes'],prefix=w['hex'][:128]))
    findings=dict(nativeBudgetDelta=result['nativeInstructions']-before['result']['nativeInstructions'],
        apiDispatchDelta=result['apiCalls']-before['result']['apiCalls'],
        nativeInstructions=result['nativeInstructions'],apiDispatches=result['apiCalls'],traceRecords=len(result['apiTrace']),
        actuallyHandledRecords=sum(c['handled']==1 for c in result['apiTrace']),all18098PriorAPIRecordsCompared=True,allRawRegisterEqualityClaimed=False,
        additionalFunctionCounts=dict(Counter(c['function']for c in extra)),additionalUnhandledCalls=[c for c in extra if not c['handled']],
        finalStatus=result['status'],finalAddress=result['resumeAddress'],finalStopTarget=result['stopTarget'],
        finalRegisters=final['registers'],finalFlags=final['flags'],finalStack=stack,
        currentStackTopWord=hex(word)if word is not None else None,preparedCallReturnCandidates=call_candidates,
        candidateReturnAddressIsNotAnIndependentExecutionTrace=True,terminalViews=views,
        allRuntimeSourcesIdenticalToPrevious=True,
        diagnosticRecorderQualificationSHA256=receipt['observerCapacityQualificationSHA256'],
        diagnosticRecorderCapacity=receipt['diagnosticObserverCapacity'],
        oldCheckpointComparison=comparison['checkpointClockComparison'],
        originalGameCodeAndRuntimeUnchanged=True,diagnosticWindowAndHarnessOnlyChanged=True,
        isBudgetBoundary=result['status']==5,
        observedFollowupUnits=result['nativeInstructions']-result['targetInstructions'],
        boundedTableInitializerCompletedNotAssumed=True,
        priorFinalAddress=before['result']['resumeAddress'],
        repeatedFinalAddress=result['resumeAddress']==before['result']['resumeAddress'],
        additionalAPIRecords=extra,
        finalImageProbes=final.get('imageProbes',[]),
        nativeBounds={k:receipt[k]for k in('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions')},
        codeViewsDoNotProveEveryExecutedInstructionEquivalentToWindows=True,
        wholeProgramWindowsOracle=False,completeInitialization=False,
        graphicsInitialized=False,gameFrameProduced=False,phoneUsed=False,fps120Qualified=False,
        phone10PercentQualified=False,fiveHourHeatQualified=False)
    report=dict(status='ACTUAL_RNG_WINDOW_CONTINUATION_AND_NEXT_BOUNDARY_INSPECTED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(folder/'receipt.json'),preparationReceiptSHA256=receipt['preparedReceiptSHA256'],
        qualificationSHA256=receipt['rngWindowQualificationSHA256'],
        prefixQualificationSHA256=receipt['rngWindowPrefixQualificationSHA256'],reconciliationSHA256=sha(reconciliation_path),rawFailureRetained=True,qualifiedComparisonReusedNotRerun=True,findings=findings,
        sourceSHA256={'Scripts/inspect_jsnow_rng_window_progress_v2.py':sha(__file__)},rawEvidenceModified=False)
    dest.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],**{k:findings[k]for k in('nativeBudgetDelta','apiDispatchDelta','actuallyHandledRecords','finalStatus','finalAddress','finalStopTarget','currentStackTopWord')})))


if __name__=='__main__':main()
