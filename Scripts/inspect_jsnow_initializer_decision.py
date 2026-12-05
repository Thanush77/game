#!/usr/bin/env python3
"""Record paired stop-time decision evidence without supplying game answers."""
import argparse
import json
from pathlib import Path
import check_jsnow_constructor_batch_model as core
from jsnow_initializer_decision_capture import BASE, ROOT, read, sha, validate
from jsnow_virtual_range_prefix import compare


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    out=parser.parse_args().output.resolve();out.relative_to(BASE);assert not out.exists()
    folder=BASE/'gta-initializer-decision-startup-v1'
    receipt=read(folder/'receipt.json');core.verify_files(folder,receipt)
    assert receipt['status']=='ORIGINAL_GTA_INITIALIZER_DECISION_DEPENDENCIES_CAPTURED_SAME_STOP_NOT_GAMEPLAY'
    raw=receipt['result'];assert raw==read(folder/'reentry.stdout')
    assert validate(raw['initializerDecisionDependenciesAtStop'])==[True]*5
    previous=read(BASE/'gta-initializer-dependencies-startup-v1/receipt.json')
    manifest=read(BASE/'gta-virtual-range-code-v1/prepared/manifest.json')
    assert compare(previous['result'],raw,manifest)==receipt['comparison']
    assert receipt['nativeBudgetDelta']==receipt['apiDispatchDelta']==0
    assert raw['status']==10 and raw['resumeAddress']=='0x140d9f92c'
    rows=raw['initializerDecisionDependenciesAtStop']['ranges']
    cells={int(row['first']['address'],16):row['first'] for row in rows}
    decision=cells[0x142c53a78];value=int.from_bytes(bytes.fromhex(decision['hex']),'little')
    assert decision['bytes']==8
    helper=read(BASE/'initializer-dependency-investigation-v1.json')
    assert helper['globalDecisionCell']=='0x142c53a78'
    assert helper['originalBehavior']['nestedReturnInvented'] is False
    nested=cells[0x141377000];offset=0x2a8
    # A checked prefix is not a discovered function extent or an executed path.
    prefix=bytes.fromhex(nested['hex'])[offset:offset+64]
    assert len(prefix)==64
    final=raw['sliceSamples'][-1]
    assert int(final['registers'][1],16)==int(final['registers'][3],16)==0x142038b80
    result=dict(
        status='PAIRED_ORIGINAL_INITIALIZER_ZERO_DECISION_CAPTURED_NOT_YET_EXECUTED_NOT_GAMEPLAY',
        sourceSHA256={name:sha(ROOT/name) for name in (
            'Scripts/inspect_jsnow_initializer_decision.py','Scripts/jsnow_initializer_decision_capture.py',
            'Scripts/jsnow_virtual_range_prefix.py')},
        captureReceiptSHA256=sha(folder/'receipt.json'),
        previousInvestigationSHA256=sha(BASE/'initializer-dependency-investigation-v1.json'),
        priorHandledAPIRecordsCompared=29585,sameStop=True,pairedRanges=5,pairedRequestedBytes=17936,
        globalDecision=dict(address=decision['address'],hex=decision['hex'],unsignedValue=value,
            capturedAtStopNotObservedRead=True,
            currentBranchIfUnchanged='skip nested call and clear AL only' if value==0 else 'call original nested function'),
        originalNestedEntry=dict(address='0x1413772a8',checkedPrefixHex=prefix.hex(),
            capturedAtStopNotExecuted=True,functionExtentUnknown=True,returnAndSideEffectsUnknown=True),
        capturedInputObject=cells[0x141fcf800],capturedConstructorObject=cells[0x142038b80],
        constructorArgumentAndNonvolatileRegisterAgree=True,
        predictionMustBeCheckedByOriginalEntryRun=True,
        priorStopRegistersFlagsXmmCompared=receipt['finalRegistersFlagsXmmCompared'],
        nextAction='qualify four original function bodies and replay original entry; retain unknown callee stop',
        unknownCalleeAnswerInvented=False,globalChanged=False,originalGamePatched=False,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,phoneUsed=False,
        fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    assert value==0, 'This report describes only the observed zero-decision run.'
    out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({key:result[key] for key in ('status','globalDecision','nextAction')}))


if __name__=='__main__':main()
