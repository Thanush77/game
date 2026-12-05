#!/usr/bin/env python3
"""Check the completed run with the existing clock/cookie/pointer proofs.

The first flat comparator wrongly required raw clock-derived values equal
across launches. Preserve its failed receipt and all source/artifact hashes.
Reuse the already qualified semantic prefix comparator, not a blanket mask.
Only a private metadata view adapts the preparation identity after the actual
new preparation is independently proved. Raw observations/commands stay exact.
"""
import argparse
import copy
import json
from pathlib import Path
import check_jsnow_constructor_batch_model as core
import compare_jsnow_pointer_array_progress as current
import compare_jsnow_small_copy_progress as parent

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha


def compare(inputs, after):
    before=inputs['before']; assert after['result']==inputs['raw']
    assert after['previousStartupReceiptSHA256']==sha(current.CAPTURE/'receipt.json')
    assert after['preparedReceiptSHA256']==sha(current.FOLDER/'receipt.json')
    assert after['manifestSHA256']==sha(current.FOLDER/'prepared/manifest.json')
    assert after['pointerArrayQualificationSHA256']==sha(BASE/'pointer-array-qualified-v1/receipt.json')
    assert after['compiledRuntimeSourceSHA256']==before['compiledRuntimeSourceSHA256']
    assert after['onlyNewEntryRootsAdded']==[] and after['onlyMissingPlaceholderReplaced']==[str(current.START)]
    assert after['harnessSHA256']==before['harnessSHA256']
    assert (inputs['folder']/'OwnedStartupConsumer.c').read_text()==inputs['parent']['expectedHarness']
    for key in ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions',
        'ownerHeapWordReads','ownerPrimaryModulePath','ownerRawCommandLine','ownerSelectedExtraArguments','ownerEnvironment',
        'ownerEnvironmentUTF16Hex','ownerAnsiCodePage','explicitOwnerNlsProfile','ownerCPUProfile','guestVMProfile','gameSHA256',
        'localInputBinding','observationWindowChange','stagedObservationChange'):
        assert after[key]==before[key],key
    view=copy.deepcopy(after);p=inputs['parent'];e=p['evidence']
    view.update(previousStartupReceiptSHA256=e['beforeSHA256'],preparedReceiptSHA256=e['recipeSHA256'],
        manifestSHA256=e['manifestSHA256'],smallCopyQualificationSHA256=p['checksSHA256'],
        onlyNewEntryRootsAdded=e['recipe']['onlyNewEntryRootsAdded'],onlyMissingPlaceholderReplaced=[],
        capturedCodeWindowsUnchanged=True,priorSupportedOperationsIdentical=True)
    assert view['result']==after['result'] and view['commands']==after['commands']
    established=parent.compare(p,view,e['manifest'],inputs['parent']['expectedHarness'])
    result=after['result']
    assert not result['apiTraceTruncated'] and not result['observationWallLimitReached'] and not result['interpreterInstructions']
    assert result['nativeInstructions']<=after['instructionCeiling']
    return dict(established351RecordComparison=established,newPreparation=inputs['proof'],
        all351PriorAPIRecordsSemanticallyCompared=True,rawClockAndPointerEqualityNotAssumed=True,
        noAdditionalFieldConditioningRulesAdded=True,rawEvidenceModified=False,gameFrameProduced=False)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    folder=BASE/'gta-pointer-array-startup-v1';receipt=read(folder/'receipt.json');core.verify_files(folder,receipt)
    assert receipt['status']=='INCOMPLETE' and receipt['failure']=='AssertionError: '
    assert receipt['result']==read(folder/'reentry.stdout') and not receipt['result']['apiTraceTruncated']
    m=current.load_model();proof=current.model(m)
    inputs=dict(folder=folder,before=read(current.CAPTURE/'receipt.json'),raw=receipt['result'],
                proof=proof,parent=parent.load_inputs())
    r=dict(status='INCOMPLETE',captureReceiptSHA256=sha(folder/'receipt.json'),
        originalFailurePreserved=True,originalReceiptModified=False,alteredEvidenceRejected=[],
        sourceSHA256={'Scripts/reconcile_jsnow_pointer_array_progress.py':sha(__file__)},gameFrameProduced=False,phoneUsed=False)
    try:
        r['comparison']=compare(inputs,receipt)
        # Corrupt values that must be bound to their own run, or remain strict.
        for label,mutate in {
            'clock-output-without-dependent-cookie-change':lambda x:x['result']['apiTrace'][25]['outputAfter'].update(hex='0000000000000000'),
            'encode-output-without-own-run-proof':lambda x:x['result']['apiTrace'][202].update(raxAfter='0x1'),
            'decode-input-without-own-run-proof':lambda x:x['result']['apiTrace'][339]['arguments'].__setitem__(0,'0x1'),
            'nonopaque-allocation-result':lambda x:x['result']['apiTrace'][212].update(raxAfter='0x0'),
            'last-error-changed':lambda x:x['result']['apiTrace'][350].update(lastErrorAfter=1),
            'last-prior-call-argument':lambda x:x['result']['apiTrace'][350]['arguments'].__setitem__(0,'0x1'),
            'native-bound-changed':lambda x:x.update(instructionCeiling=x['instructionCeiling']+1),
            'runtime-hash-changed':lambda x:x['compiledRuntimeSourceSHA256'].update({'jsnow/Windows/PreparedWin32.c':'0'*64}),
        }.items():
            bad=copy.deepcopy(receipt);mutate(bad)
            # Use the corrupted observation as the subject; don't reject merely
            # because it differs from the unmodified on-disk raw object.
            test_inputs=dict(inputs,raw=bad['result'])
            try:compare(test_inputs,bad)
            except (AssertionError,ValueError,KeyError,TypeError)as error:
                r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Corrupted own-run evidence accepted: '+label)
        n=receipt['result'];s=n['sliceSamples'][-1]
        r.update(status='ORIGINAL_GTA_POINTER_ARRAY_CONTINUATION_SEMANTICALLY_RECONCILED_NOT_GAMEPLAY',
            reentryElapsedSeconds=receipt['reentryElapsedSeconds'],nativeInstructions=n['nativeInstructions'],
            nativeBudgetDelta=n['nativeInstructions']-inputs['before']['result']['nativeInstructions'],
            apiDispatches=n['apiCalls'],apiDispatchDelta=n['apiCalls']-inputs['before']['result']['apiCalls'],
            traceRecords=len(n['apiTrace']),handledRecords=sum(c['handled']==1 for c in n['apiTrace']),
            finalStatus=n['status'],finalAddress=n['resumeAddress'],stopTarget=n['stopTarget'],
            finalRegisters=s['registers'],finalStack=s['stackMemory'],startupComplete=False,
            graphicsInitialized=False,gameplayQualified=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'reconciler-source.py').write_bytes(Path(__file__).read_bytes())
        r['artifactSHA256']={p.name:sha(p)for p in out.iterdir()if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in ('status','nativeBudgetDelta','apiDispatchDelta','handledRecords','finalAddress')}))


if __name__=='__main__':main()
