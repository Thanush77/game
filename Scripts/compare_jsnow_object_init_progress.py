"""Bind the original object initializer and compare its established API prefix."""
from functools import lru_cache
from pathlib import Path
import check_jsnow_constructor_batch_model as core
import check_jsnow_object_init as coverage
import compare_jsnow_cutscene_selector_progress as parent
import reconcile_jsnow_selector_progress as scoped_parent
from compare_jsnow_pointer_encoding import rol17

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
CAPTURE=BASE/'gta-cutscene-selector-startup-v2';FOLDER=coverage.FOLDER


def tail(before,after,manifest):
    required={'EnterCriticalSection':1,'LeaveCriticalSection':1,'EncodePointer':1,'DecodePointer':1,
              'HeapSize':3,'InitializeCriticalSectionAndSpinCount':2,'QueryPerformanceFrequency':1,'QueryPerformanceCounter':1}
    left,right=before['apiTrace'][25584:25723],after['apiTrace'][25584:25723]
    assert len(left)==len(right)==139
    differences=[]
    for result in(before,after):
        seed=int(result['apiTrace'][30]['raxAfter'],16)
        previous_counter=int.from_bytes(bytes.fromhex(result['apiTrace'][28]['outputAfter']['hex']),'little')
        for call in result['apiTrace'][25584:25723]:
            name=call['function'];assert name in required and call['handled']==1
            assert call['library']=='kernel32.dll'and call['nameSource']=='import'
            assert call['lastErrorBeforeReadable']and call['lastErrorAfterReadable']
            assert call['lastErrorBefore']==call['lastErrorAfter']==0
            op=manifest['operations'][str(int(call['ip'],16)-0x140000000)]
            assert op['bytes']==op['guardExpectedBytes']and manifest['imports'][str(op['importSlot'])]['name']==name
            arg,ret=int(call['arguments'][0],16),int(call['raxAfter'],16)
            if name=='EncodePointer':assert ret==seed^rol17(arg)
            elif name=='DecodePointer':assert arg==seed^rol17(ret)
            elif name in('EnterCriticalSection','LeaveCriticalSection'):assert call['raxAfter']==call['raxBefore']
            elif name=='InitializeCriticalSectionAndSpinCount':
                assert ret==1 and call['arguments'][1]=='0x3e8'
                assert call['outputBefore']==dict(address=call['arguments'][0],bytes=40,readable=True,hex='00'*40)
                assert call['outputAfter']==dict(address=call['arguments'][0],bytes=40,readable=True,hex='ff'*12+'00'*28)
            elif name.startswith('QueryPerformance'):
                w=call['outputAfter'];assert ret==1 and w['address']==call['arguments'][0]and w['bytes']==8 and w['readable']
                data=bytes.fromhex(w['hex']);assert len(data)==8;value=int.from_bytes(data,'little')
                if name=='QueryPerformanceFrequency':assert value==1000000000
                else:assert previous_counter<=value<0x8000000000000000;previous_counter=value
    for a,b in zip(left,right):
        assert set(a)==set(b)and a['function']==b['function'];name=a['function']
        if name!='DecodePointer':assert a['arguments'][:required[name]]==b['arguments'][:required[name]]
        if name in('DecodePointer','HeapSize','InitializeCriticalSectionAndSpinCount','QueryPerformanceCounter','QueryPerformanceFrequency'):
            assert a['raxAfter']==b['raxAfter']
        for key in set(a)-{'arguments','raxBefore','raxAfter','outputAfter','stackArgumentSlots'}:assert a[key]==b[key],(a['call'],key)
        if name=='QueryPerformanceCounter':
            assert {k:v for k,v in a['outputAfter'].items()if k!='hex'}=={k:v for k,v in b['outputAfter'].items()if k!='hex'}
        else:assert a['outputAfter']==b['outputAfter']
        # Every signature above has at most three arguments. Positions5/6 are
        # unconsumed diagnostics; retain raw values without comparing them as inputs.
        for call in(a,b):
            assert [s['position']for s in call['stackArgumentSlots']]==[5,6]
            for slot in call['stackArgumentSlots']:
                assert int(slot['address'],16)==int(call['stackPointer'],16)+8*slot['position']
                assert slot['readable']and not slot['overflow']
        delta={k:dict(before=a[k],after=b[k])for k in a if a[k]!=b[k]}
        if delta:differences.append(dict(call=a['call'],function=name,rawDifferences=delta))
    return dict(recordsCompared=139,requiredInputsAndObservableResultsCompared=True,
        realCounterUnitAndMonotonicOrderingChecked=True,requiredArgumentsNeverDiscarded=True,
        everyComparedSignatureHasAtMostThreeArguments=True,unusedStackSlotsAndVolatileRawDifferences=differences)


@lru_cache(maxsize=1)
def load_inputs():
    before=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,before)
    rp=BASE/'selector-semantic-reconciliation-v1/receipt.json';reconciliation=read(rp);core.verify_files(rp.parent,reconciliation)
    assert reconciliation['status']=='ORIGINAL_GTA_SELECTOR_CONTINUATION_SCOPED_CHECKPOINT_RECONCILED_NOT_GAMEPLAY'
    assert reconciliation['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')and len(reconciliation['alteredEvidenceRejected'])==10
    m=coverage.load_model();proof=coverage.model(m)
    qp=BASE/'object-init-qualified-v1/receipt.json';q=read(qp);core.verify_files(qp.parent,q)
    assert q['status']=='MATCHED_OBJECT_INITIALIZER_AND_INTEL_ROUTINE_WITH_GUARDS_QUALIFIED_NOT_GAMEPLAY'
    assert q['preparationReceiptSHA256']==sha(FOLDER/'receipt.json')and q['proof']==proof
    assert len(q['alteredEvidenceRejected'])==10 and len(q['functionalChecks'])==2
    old_manifest=read(BASE/'gta-cutscene-selector-code-v1/prepared/manifest.json')
    tail(before['result'],before['result'],old_manifest)
    tail_path=BASE/'object-api-tail-qualified-v1/receipt.json';tail_proof=read(tail_path);core.verify_files(tail_path.parent,tail_proof)
    assert tail_proof['status']=='OBJECT_PREFIX_139_API_SIGNATURE_CLOCK_AND_POINTER_CASES_QUALIFIED_NOT_GAMEPLAY'
    assert len(tail_proof['alteredEvidenceRejected'])==13 and tail_proof['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')
    return dict(before=before,beforeSHA256=sha(CAPTURE/'receipt.json'),parent=parent.load_inputs(),
        reconciliationSHA256=sha(rp),manifest=m['new'],oldManifest=old_manifest,
        recipe=m['recipe'],recipeSHA256=sha(FOLDER/'receipt.json'),manifestSHA256=sha(FOLDER/'prepared/manifest.json'),
        qualification=q,qualificationSHA256=sha(qp),apiTailQualificationSHA256=sha(tail_path),proof=proof)


def compare(inputs,after,manifest,source):
    before=inputs['before'];a,b=before['result'],after['result']
    assert manifest==inputs['manifest']and after['preparedReceiptSHA256']==inputs['recipeSHA256']
    assert after['manifestSHA256']==inputs['manifestSHA256']and after['previousStartupReceiptSHA256']==inputs['beforeSHA256']
    assert after['apiTailQualificationSHA256']==inputs['apiTailQualificationSHA256']
    assert after['objectInitQualificationSHA256']==inputs['qualificationSHA256']and after['objectInitPreparationProof']==inputs['proof']
    assert after['previousRunReconciliationSHA256']==inputs['reconciliationSHA256']
    assert after['capturedCodeWindowsUnchanged']is False and after['decoderAndInstructionEmittersUnchanged']is True
    for key in('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions',
               'ownerCPUProfile','localInputBinding','compiledRuntimeSourceSHA256','compiledObserverSourceSHA256',
               'candidateStageHeaderSHA256','harnessSHA256','guestVMProfile'):
        assert after[key]==before[key],key
    assert source==(CAPTURE/'OwnedStartupConsumer.c').read_text()and after['harnessUnchanged']is True
    assert after['originalGuestInstructionsSkipped']==0 and after['guestCheckpointRestored']is False
    assert after['originalGamePatched']is False and after['liveByteGuardsRequired']is True
    assert after['onlyMissingPlaceholderReplaced']==inputs['recipe']['replacedLiveCoverageStops']
    assert after['originalEntryRestarted']is True and b['nativeInstructions']>=a['nativeInstructions']
    assert len(b['apiTrace'])>=25723
    oldcmd=next(c for c in before['commands']if Path(c[0]).name=='caffeinate')
    command=next(c for c in after['commands']if Path(c[0]).name=='caffeinate')
    assert command[:2]==oldcmd[:2]and command[3:]==oldcmd[3:]
    next_tail=tail(a,b,inputs['oldManifest'])
    view={k:v for k,v in before.items()if k not in('result','commands','additionalBackendRecords','comparison')}
    view.update(startedUTC=after['startedUTC'],finishedUTC=after['finishedUTC'],result=b,commands=after['commands'])
    inherited=scoped_parent.compare(inputs['parent'],view)
    return dict(all25723PriorAPIRecordsCompared=True,previous25584Comparison=inherited,
        next139SignatureComparison=next_tail,newPreparationProof=inputs['proof'],
        rawGuestStateAPIsAndExecutedCountersModified=False,wholeProgramWindowsOracle=False,gameFrameProduced=False)
