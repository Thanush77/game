#!/usr/bin/env python3
"""Inspect actual isolated-runtime execution, compiled sources and lock objects."""
import argparse
from collections import Counter
import json
from pathlib import Path
import check_jsnow_constructor_batch_model as core
from compare_jsnow_critical_default_progress import ROOT,BASE,read,sha,load_inputs,compare


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    dest=a.output.resolve();dest.relative_to(BASE);assert not dest.exists()
    folder=BASE/'gta-critical-default-startup-v2';receipt=read(folder/'receipt.json');core.verify_files(folder,receipt)
    assert receipt['status']=='ORIGINAL_GTA_CRITICAL_DEFAULT_CONTINUATION_OBSERVED_NOT_GAMEPLAY'and not receipt.get('failure')
    result=receipt['result'];assert result==read(folder/'reentry.stdout')
    inputs=load_inputs();e=inputs['evidence'];checks=inputs['checks']
    assert compare(inputs,receipt,e['manifest'],(folder/'OwnedStartupConsumer.c').read_text())==receipt['comparison']
    runtime=receipt['compiledRuntimeSourceSHA256'];changed=[]
    for name,digest in runtime.items():
        assert name.startswith('jsnow/Windows/')and sha(folder/'sources'/name)==digest
        expected=checks['candidateRuntimeSHA256']if name=='jsnow/Windows/PreparedWin32.c'else checks['sourceSHA256'][name]
        assert digest==expected
        if digest!=checks['sourceSHA256'][name]:changed.append(name)
    assert changed==['jsnow/Windows/PreparedWin32.c']
    assert sha(ROOT/'jsnow/Windows/PreparedWin32.c')==checks['activeRuntimeSHA256']
    assert not result['apiTraceTruncated']and not result['observationWallLimitReached']and not result['interpreterInstructions']
    assert result['sliceSamples'][-1]['instructions']==result['nativeInstructions']
    assert result['sliceSamples'][-1]['ip']==result['resumeAddress']
    expected=bytearray(40);expected[:8]=b'\xff'*8;expected[8:12]=b'\xff'*4
    locks=[]
    for call in result['apiTrace'][311:]:
        if call['function']!='InitializeCriticalSectionEx'or not call['handled']:continue
        assert call['outputAfter']['readable']and call['outputAfter']['bytes']==40
        assert call['outputAfter']['address']==call['arguments'][0]and call['outputAfter']['hex']==expected.hex()
        assert int(call['arguments'][2],16)&0xffffffff in(0,0x01000000)and call['raxAfter']=='0x1'
        locks.append(dict(call=call['call'],address=call['arguments'][0],requestedSpin=call['arguments'][1],
            flags=call['arguments'][2],actualObjectHex=call['outputAfter']['hex']))
    assert locks and locks[0]['call']==312 and locks[0]['flags']=='0x0'
    unhandled=[call for call in result['apiTrace'][311:]if not call['handled']]
    findings=dict(nativeBudgetDelta=receipt['nativeBudgetDelta'],apiDispatchDelta=receipt['apiDispatchDelta'],
        nativeInstructions=result['nativeInstructions'],apiDispatches=result['apiCalls'],traceRecords=len(result['apiTrace']),
        actuallyHandledRecords=sum(call['handled']==1 for call in result['apiTrace']),
        all311EarlierRecordsCompared=True,actualInitializedLocks=locks,
        additionalAPIFunctionCounts=dict(Counter(call['function']for call in result['apiTrace'][311:])),
        additionalUnhandledCalls=unhandled,finalStatus=result['status'],finalAddress=result['resumeAddress'],
        finalStopTarget=result['stopTarget'],finalRegisters=result['sliceSamples'][-1]['registers'],
        finalFlags=result['sliceSamples'][-1]['flags'],finalStack=result['sliceSamples'][-1]['stackMemory'],
        compiledSourceDeltaExactlyQualified=True,activeRuntimeChanged=False,
        fullWindowsBehaviorOracle=False,startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    report=dict(status='ACTUAL_GTA_DEFAULT_FLAGS_LOCK_INITIALIZATION_AND_NEXT_BOUNDARY_INSPECTED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(folder/'receipt.json'),runtimeQualificationSHA256=inputs['checksSHA256'],findings=findings,
        sourceSHA256={'Scripts/inspect_jsnow_critical_default_progress.py':sha(__file__)},rawEvidenceModified=False)
    dest.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],**{k:findings[k]for k in ('nativeBudgetDelta','apiDispatchDelta','actuallyHandledRecords','finalStatus','finalAddress','finalStopTarget')},initializedLocks=len(locks))))


if __name__=='__main__':main()
