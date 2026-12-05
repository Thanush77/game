#!/usr/bin/env python3
"""Read the fresh original selector continuation; keep milestone evidence separate."""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct
import check_jsnow_constructor_batch_model as core

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--startup',type=Path,default=BASE/'gta-cutscene-selector-startup-v2')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();folder=args.startup.resolve();folder.relative_to(BASE)
    dest=args.output.resolve();dest.relative_to(BASE);assert not dest.exists()
    r=read(folder/'receipt.json');core.verify_files(folder,r)
    assert r['status']=='INCOMPLETE' and r['failure']=='AssertionError: '
    reconciliation_path=BASE/'selector-semantic-reconciliation-v1/receipt.json'
    reconciliation=read(reconciliation_path);core.verify_files(reconciliation_path.parent,reconciliation)
    assert reconciliation['status']=='ORIGINAL_GTA_SELECTOR_CONTINUATION_SCOPED_CHECKPOINT_RECONCILED_NOT_GAMEPLAY'
    assert reconciliation['captureReceiptSHA256']==sha(folder/'receipt.json')
    comparison=reconciliation['comparison']
    b=r['result'];assert b==read(folder/'reentry.stdout')
    assert comparison['all25584PriorAPIRecordsCompared']
    tail_proof_path=BASE/'selector-api-tail-qualified-v1/receipt.json'
    tail_proof=read(tail_proof_path);core.verify_files(tail_proof_path.parent,tail_proof)
    assert tail_proof['status']=='TEN_SELECTOR_PREFIX_API_RECORD_SIGNATURES_AND_POINTER_MATH_QUALIFIED_NOT_GAMEPLAY'
    assert len(tail_proof['alteredEvidenceRejected'])==12
    assert tail_proof['sourceSHA256']['Scripts/compare_jsnow_cutscene_selector_progress.py']==r['sourceSHA256']['Scripts/compare_jsnow_cutscene_selector_progress.py']
    previous=BASE/'gta-unpack-low-startup-v1';old=read(previous/'receipt.json')
    assert sha(previous/'receipt.json')==r['previousStartupReceiptSHA256']
    assert r['compiledRuntimeSourceSHA256']==old['compiledRuntimeSourceSHA256']
    for name,digest in r['compiledRuntimeSourceSHA256'].items():assert sha(folder/'sources'/name)==digest
    prepared=BASE/'gta-cutscene-selector-code-v1';m=read(prepared/'prepared/manifest.json')
    assert sha(prepared/'prepared/manifest.json')==r['manifestSHA256']
    assert not b['apiTraceTruncated']and not b['observationWallLimitReached']and not b['interpreterInstructions']
    final=b['sliceSamples'][-1];assert final['instructions']==b['nativeInstructions']and final['ip']==b['resumeAddress']
    stop=int(b['resumeAddress'],16);op=m['operations'].get(str(stop-0x140000000))
    stack=final['stackMemory'];word=None
    if stack['readable']:
        data=bytes.fromhex(stack['hex']);assert len(data)==stack['bytes']
        offset=int(final['registers'][4],16)-int(stack['address'],16)
        if 0<=offset<=len(data)-8:word=struct.unpack_from('<Q',data,offset)[0]
    calls=b['apiTrace'][25584:]
    findings=dict(nativeInstructions=b['nativeInstructions'],apiDispatches=b['apiCalls'],traceRecords=len(b['apiTrace']),
        nativeBudgetDelta=b['nativeInstructions']-old['result']['nativeInstructions'],
        apiDispatchDelta=b['apiCalls']-old['result']['apiCalls'],
        elapsedSeconds=r['reentryElapsedSeconds'],finalStatus=b['status'],finalAddress=b['resumeAddress'],
        stopTarget=b['stopTarget'],finalRegisters=final['registers'],finalFlags=final['flags'],
        finalVectors=final.get('xmm'),finalStack=stack,stackTopWord=hex(word)if word is not None else None,
        reachedPreparedOperation=op,additionalFunctionCounts=dict(Counter(c['function']for c in calls)),
        additionalAPIRecords=calls,unhandledAdditionalCalls=[c for c in calls if not c['handled']],
        all25584PriorAPIRecordsCompared=True,priorNativeStop=old['result']['resumeAddress'],
        finalAddressDiffersFromPrior=stop!=int(old['result']['resumeAddress'],16),
        changingAddressAloneNotWindowsCorrectnessProof=True,
        originalEntryRestarted=r['originalEntryRestarted'],originalGuestInstructionsSkipped=r['originalGuestInstructionsSkipped'],
        guestCheckpointRestored=r['guestCheckpointRestored'],runtimeSourcesUnchanged=True,
        executionBounds={k:r[k]for k in('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions')},
        completeInitialization=False,graphicsInitialized=False,gameFrameProduced=False,phoneUsed=False,
        fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    report=dict(status='ACTUAL_ORIGINAL_SELECTOR_CONTINUATION_AND_NEXT_BOUNDARY_INSPECTED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(folder/'receipt.json'),preparationReceiptSHA256=r['preparedReceiptSHA256'],
        sourceSHA256={'Scripts/inspect_jsnow_selector_progress_v2.py':sha(__file__)},
        reconciliationSHA256=sha(reconciliation_path),rawFailureRetained=True,qualifiedComparisonReusedNotRerun=True,selectorAPITailQualificationSHA256=sha(tail_proof_path),rawEvidenceModified=False,findings=findings)
    dest.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:findings[k]for k in('nativeBudgetDelta','apiDispatchDelta','finalStatus','finalAddress','additionalFunctionCounts')}))


if __name__=='__main__':main()
