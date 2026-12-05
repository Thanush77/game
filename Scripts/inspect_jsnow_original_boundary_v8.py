#!/usr/bin/env python3
"""Inspect the actual post-UNPCKHPS stop without claiming game initialization."""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct
import subprocess
import check_jsnow_constructor_batch_model as core

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
START,LENGTH=0x433110,109


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    out=p.parse_args().output.resolve();out.relative_to(BASE);assert not out.exists()
    folder=BASE/'gta-unpack-high-startup-v1';receipt=read(folder/'receipt.json');core.verify_files(folder,receipt)
    assert receipt['status']=='ORIGINAL_GTA_UNPACK_HIGH_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert receipt['comparison']['all26982PriorAPIRecordsCompared']
    result=receipt['result'];assert result==read(folder/'reentry.stdout')
    assert result['status']==10 and result['resumeAddress']==result['stopTarget']==hex(0x140000000+START)
    assert not result['interpreterInstructions'] and not result['apiTraceTruncated'] and not result['observationWallLimitReached']
    assert result['postStopCodeBandCPUResultAndSnapshotUnchanged']
    assert receipt['originalEntryRestarted'] and not receipt['guestCheckpointRestored'] and receipt['originalGuestInstructionsSkipped']==0
    final=result['sliceSamples'][-1];assert final['instructions']==result['nativeInstructions'] and final['ip']==result['resumeAddress']
    stack=final['stackMemory'];assert stack['readable'];offset=int(final['registers'][4],16)-int(stack['address'],16)
    data=bytes.fromhex(stack['hex']);assert len(data)==stack['bytes'] and 0<=offset<=len(data)-8
    returned=struct.unpack_from('<Q',data,offset)[0];assert returned==0x14042e738
    manifest=read(BASE/'gta-unpack-high-code-v2/prepared/manifest.json');ops=manifest['operations']
    call=ops[str(0x42e733)];assert call['bytes']==call['guardExpectedBytes']=='e8d8490000'
    assert call['callTarget']==START and 0x42e738+struct.unpack('<i',bytes.fromhex(call['bytes'])[1:])[0]==START
    page=next(p for p in result['postStopCodeBand']['pages']if int(p['first']['address'],16)<=0x140000000+START<int(p['first']['address'],16)+p['first']['bytes'])
    assert page['requestAdmitted'] and page['first']==page['second'] and page['first']['readable']
    window=page['first'];offset=0x140000000+START-int(window['address'],16);raw=bytes.fromhex(window['hex'])[offset:offset+LENGTH]
    assert len(raw)==LENGTH and raw.hex()=='40534883ec208361100083610c0083610800488bd9c6414c0084d2740b4883c11833d2e86cc1d6ff83a38c0000000083a3900000000083c8ff394378740389437839437c740389437c83bb8000000000740783a3800000000083a3a00000000083a39c000000004883c4205bc3'
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    decoded=json.loads(subprocess.check_output([str(decoder),raw.hex()],text=True))['operations']
    at=0;instructions=[]
    for op in decoded:
        instructions.append(dict(rva=START+at,bytes=raw[at:at+op['length']].hex(),decoded=op));at+=op['length']
    assert at==LENGTH and len(instructions)==29 and instructions[-1]['decoded']['opcode']==195
    nested=[v for v in instructions if v['decoded']['opcode']==232];assert len(nested)==1
    nested=nested[0];target=nested['rva']+nested['decoded']['length']+nested['decoded']['displacement']
    assert nested['rva']==0x433133 and target==0x19f2a4 and str(target)not in ops
    assert ops[str(START)].get('codeWindowRequired')
    assert final['registers'][1]==final['registers'][3]=='0x141fe5cb0' and final['registers'][2]=='0x1'
    calls=result['apiTrace'][26982:];assert len(calls)==45 and all(c['handled']for c in result['apiTrace'])
    report=dict(status='ACTUAL_ORIGINAL_GTA_OBJECT_RESET_BOUNDARY_INSPECTED_NOT_GAMEPLAY',
        sourceSHA256={'Scripts/inspect_jsnow_original_boundary_v8.py':sha(__file__)},
        captureReceiptSHA256=sha(folder/'receipt.json'),decoderSHA256=sha(decoder),
        nativeBudgetUnits=result['nativeInstructions'],apiDispatches=result['apiCalls'],traceRecords=len(result['apiTrace']),
        priorAPIRecordsCompared=26982,nativeBudgetDelta=receipt['nativeBudgetDelta'],apiDispatchDelta=receipt['apiDispatchDelta'],
        finalAddress=result['resumeAddress'],finalStatus=result['status'],finalRegisters=final['registers'],finalFlags=final['flags'],
        finalStack=stack,stackTopWord=hex(returned),caller=dict(rva=0x42e733,bytes=call['bytes'],directTargetRVA=START),
        reachedPreparedOperation=ops[str(START)],matchedRoutineBytes=raw.hex(),matchedRoutineLength=LENGTH,
        matchedPageAddress=window['address'],pairedReadOnlyCopiesEqual=True,decodedInstructions=instructions,
        expectedPath=dict(test='DL != 0',actualDL=1,objectAddress='0x141fe5cb0',
                          nestedCallRVA=nested['rva'],nestedTargetRVA=target,calleeAlreadyPrepared=False,
                          calleeLiveBytesIndependentlyCaptured=False),
        interpretation='Routine clears object fields and sets sentinel values; its full object type and nested callee behavior are not established.',
        newFunctionCounts=dict(Counter(c['function']for c in calls)),newAPIRecords=calls,
        rankedRequirements=[
            'Prepare only the paired 109 original bytes, retaining exact live guards and all existing supported behavior.',
            'Qualify the closed DL=0 path against Intel and the actual DL!=0 call handoff without substituting the unknown callee.',
            'Audit the 45 new API signatures and compare all 27027 recorded calls on the next original-entry replay.',
            'Capture and investigate the actual nested callee if reached; do not invent its implementation.',
            'Complete original initialization and graphics before private playable-package delivery and phone performance qualification.'],
        noNewMissingImportObserved=True,waitingOrBudgetStopObserved=False,
        wholeWindowsOracle=False,completeInitialization=False,graphicsInitialized=False,gameFrameProduced=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ('status','nativeBudgetDelta','apiDispatchDelta','finalAddress','newFunctionCounts')}))


if __name__=='__main__':main()
