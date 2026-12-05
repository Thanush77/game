#!/usr/bin/env python3
"""Summarize an original-entry boundary, with explicit reconciled evidence support."""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct
import check_jsnow_constructor_batch_model as core

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--startup',type=Path,required=True)
    p.add_argument('--reconciliation',type=Path)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();folder=a.startup.resolve();folder.relative_to(BASE)
    out=a.output.resolve();out.relative_to(BASE);assert not out.exists()
    raw=read(folder/'receipt.json');core.verify_files(folder,raw)
    result=raw['result'];assert result==read(folder/'reentry.stdout')
    proof=None
    if a.reconciliation:
        path=a.reconciliation.resolve();path.relative_to(BASE);proof=read(path);core.verify_files(path.parent,proof)
        assert proof['captureReceiptSHA256']==sha(folder/'receipt.json')
        assert proof['status']=='ORIGINAL_GTA_OBJECT_INIT_REUSED_BUILD_RECONCILED_NOT_GAMEPLAY'
        assert proof['comparison']['all25723PriorAPIRecordsCompared'] and len(proof['alteredEvidenceRejected'])==10
    else:
        assert raw['status']=='ORIGINAL_GTA_CODE_BAND_CAPTURE_OBSERVATION_ONLY_NOT_GAMEPLAY'
        assert raw['comparison']['all25795PriorAPIRecordsCompared']
    assert not result['interpreterInstructions'] and not result['apiTraceTruncated'] and not result['observationWallLimitReached']
    assert raw['originalEntryRestarted'] and not raw['guestCheckpointRestored'] and raw['originalGuestInstructionsSkipped']==0
    final=result['sliceSamples'][-1]
    assert final['instructions']==result['nativeInstructions'] and final['ip']==result['resumeAddress']
    stack=final['stackMemory'];top=None
    if stack['readable']:
        data=bytes.fromhex(stack['hex']);assert len(data)==stack['bytes']
        offset=int(final['registers'][4],16)-int(stack['address'],16)
        if 0<=offset<=len(data)-8:top=hex(struct.unpack_from('<Q',data,offset)[0])
    count=25723 if proof else 25795
    calls=result['apiTrace'][count:]
    manifest=read(BASE/'gta-compact-pool-init-code-v1/prepared/manifest.json')
    stop=int(result['resumeAddress'],16)
    report=dict(status='ACTUAL_ORIGINAL_GTA_BOUNDARY_INSPECTED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(folder/'receipt.json'),
        reconciliationReceiptSHA256=sha(a.reconciliation) if proof else None,
        sourceSHA256={'Scripts/inspect_jsnow_original_boundary_v5.py':sha(__file__)},
        nativeInstructions=result['nativeInstructions'],apiDispatches=result['apiCalls'],
        traceRecords=len(result['apiTrace']),priorAPIRecordsCompared=count,
        finalStatus=result['status'],finalAddress=result['resumeAddress'],stopTarget=result['stopTarget'],
        missingLibrary=result.get('missingLibrary'),missingFunction=result.get('missingFunction'),
        finalRegisters=final['registers'],finalFlags=final['flags'],finalStack=stack,stackTopWord=top,
        reachedPreparedOperation=manifest['operations'].get(str(stop-0x140000000)),
        additionalFunctionCounts=dict(Counter(c['function'] for c in calls)),additionalAPIRecords=calls,
        originalEntryRestarted=True,guestInstructionsSkipped=0,guestCheckpointRestored=False,
        completeInitialization=False,graphicsInitialized=False,gameFrameProduced=False,phoneUsed=False,
        fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('status','nativeInstructions','apiDispatches','finalAddress','missingFunction','additionalFunctionCounts')}))


if __name__=='__main__':main()
