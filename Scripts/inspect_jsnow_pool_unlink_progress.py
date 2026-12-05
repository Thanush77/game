#!/usr/bin/env python3
"""Inspect the actual original-entry continuation, not the synthetic qualifier."""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct
import check_jsnow_constructor_batch_model as core
from compare_jsnow_pool_unlink_progress import ROOT,BASE,read,sha,load_inputs,compare


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    dest=a.output.resolve();dest.relative_to(BASE);assert not dest.exists()
    folder=BASE/'gta-pool-unlink-startup-v2';receipt=read(folder/'receipt.json');core.verify_files(folder,receipt)
    assert receipt['status']=='ORIGINAL_GTA_POOL_UNLINK_OBSERVED_NOT_GAMEPLAY'and not receipt.get('failure')
    result=receipt['result'];assert result==read(folder/'reentry.stdout')
    assert receipt['buildReusedNotRerun']
    build_folder=BASE/'gta-pool-unlink-startup-v1';build=read(build_folder/'receipt.json');core.verify_files(build_folder,build)
    assert sha(build_folder/'receipt.json')==receipt['reusedBuildReceiptSHA256']
    assert build['status']=='ORIGINAL_GTA_POOL_UNLINK_WALL_BOUND_NOT_GAMEPLAY'
    assert sha(build_folder/'owned-startup')==build['hostSHA256']==receipt['hostSHA256']==sha(folder/'owned-startup')
    assert receipt['compiledRuntimeSourceSHA256']==build['compiledRuntimeSourceSHA256']
    assert receipt['reusedCommandProvenance']==[c for c in build['commands']if not c[0].endswith('/caffeinate')]
    assert receipt['executedCommands'][0]==receipt['hostPowerAssertionCommand']
    native=receipt['executedCommands'][1];assert native[0:2]==['/usr/bin/caffeinate','-i']and native[2]==str(folder/'owned-startup')
    assert native[3:]==next(c for c in build['commands']if c[0].endswith('/caffeinate'))[3:]
    assert receipt['hostPowerAssertionReleased']

    inputs=load_inputs();e=inputs['evidence'];before=e['before'];manifest=e['manifest']
    assert compare(inputs,receipt,manifest,(folder/'OwnedStartupConsumer.c').read_text())==receipt['comparison']
    assert receipt['compiledRuntimeSourceSHA256']==before['compiledRuntimeSourceSHA256']
    for name,digest in receipt['compiledRuntimeSourceSHA256'].items():assert sha(folder/'sources'/name)==digest
    assert not result['apiTraceTruncated']and not result['observationWallLimitReached']and not result['interpreterInstructions']
    final=result['sliceSamples'][-1]
    assert final['instructions']==result['nativeInstructions']and final['ip']==result['resumeAddress']
    extra=result['apiTrace'][337:];stack=final['stackMemory'];rsp=int(final['registers'][4],16)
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
    findings=dict(nativeBudgetDelta=receipt['nativeBudgetDelta'],apiDispatchDelta=receipt['apiDispatchDelta'],
        nativeInstructions=result['nativeInstructions'],apiDispatches=result['apiCalls'],traceRecords=len(result['apiTrace']),
        actuallyHandledRecords=sum(c['handled']==1 for c in result['apiTrace']),all337PriorAPIRecordsCompared=True,
        additionalFunctionCounts=dict(Counter(c['function']for c in extra)),additionalUnhandledCalls=[c for c in extra if not c['handled']],
        finalStatus=result['status'],finalAddress=result['resumeAddress'],finalStopTarget=result['stopTarget'],
        finalRegisters=final['registers'],finalFlags=final['flags'],finalStack=stack,
        currentStackTopWord=hex(word)if word is not None else None,preparedCallReturnCandidates=call_candidates,
        candidateReturnAddressIsNotAnIndependentExecutionTrace=True,terminalViews=views,
        runtimeCandidateIdenticalToPrevious=True,wholeProgramWindowsOracle=False,completeInitialization=False,
        graphicsInitialized=False,gameFrameProduced=False,phoneUsed=False,fps120Qualified=False,
        phone10PercentQualified=False,fiveHourHeatQualified=False)
    report=dict(status='ACTUAL_POOL_UNLINK_CONTINUATION_AND_NEXT_BOUNDARY_INSPECTED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(folder/'receipt.json'),preparationReceiptSHA256=e['recipeSHA256'],
        qualificationSHA256=inputs['checksSHA256'],findings=findings,
        sourceSHA256={'Scripts/inspect_jsnow_pool_unlink_progress.py':sha(__file__)},rawEvidenceModified=False)
    dest.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],**{k:findings[k]for k in('nativeBudgetDelta','apiDispatchDelta','actuallyHandledRecords','finalStatus','finalAddress','finalStopTarget','currentStackTopWord')})))


if __name__=='__main__':main()
