"""Bind captured selector code and preserve the actual 25,584-call prefix."""
from functools import lru_cache
from pathlib import Path
import check_jsnow_constructor_batch_model as core
import check_jsnow_cutscene_selector as coverage
import compare_jsnow_unpack_progress as parent
from compare_jsnow_pointer_encoding import rol17

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
CAPTURE=BASE/'gta-unpack-low-startup-v1';FOLDER=coverage.FOLDER


def tail(before,after):
    counts={'InitializeCriticalSectionAndSpinCount':2,'EnterCriticalSection':1,'LeaveCriticalSection':1,
            'DecodePointer':1,'HeapSize':3,'EncodePointer':1}
    left,right=before['apiTrace'][25574:25584],after['apiTrace'][25574:25584]
    assert len(left)==len(right)==10
    differences=[]
    for result in(before,after):
        seed=int(result['apiTrace'][30]['raxAfter'],16)
        for call in result['apiTrace'][25574:25584]:
            name=call['function'];assert name in counts and call['handled']==1
            assert call['library']=='kernel32.dll'and call['nameSource']=='import'
            assert call['lastErrorBeforeReadable']and call['lastErrorAfterReadable']
            assert call['lastErrorBefore']==call['lastErrorAfter']==0
            arg,ret=int(call['arguments'][0],16),int(call['raxAfter'],16)
            if name=='EncodePointer':assert ret==seed^rol17(arg)
            elif name=='DecodePointer':assert arg==seed^rol17(ret)
            elif name in('EnterCriticalSection','LeaveCriticalSection'):assert call['raxAfter']==call['raxBefore']
            elif name=='InitializeCriticalSectionAndSpinCount':
                assert call['arguments'][:2]==['0x141f25ed0','0x3e8']and ret==1
                assert call['outputBefore']==dict(address='0x141f25ed0',bytes=40,readable=True,hex='00'*40)
                assert call['outputAfter']==dict(address='0x141f25ed0',bytes=40,readable=True,hex='ff'*12+'00'*28)
    for a,b in zip(left,right):
        assert set(a)==set(b)and a['function']==b['function']
        name=a['function']
        if name!='DecodePointer':assert a['arguments'][:counts[name]]==b['arguments'][:counts[name]]
        if name in('DecodePointer','HeapSize','InitializeCriticalSectionAndSpinCount'):assert a['raxAfter']==b['raxAfter']
        for key in set(a)-{'arguments','raxBefore','raxAfter'}:assert a[key]==b[key],(a['call'],key)
        delta={k:dict(before=a[k],after=b[k])for k in a if a[k]!=b[k]}
        if delta:differences.append(dict(call=a['call'],function=name,rawDifferences=delta))
    return dict(recordsCompared=10,requiredInputsAndObservableOutputsCompared=True,
        encodedPointersConditionedOnEachRunSecret=True,unusedAndVolatileRawDifferences=differences)


@lru_cache(maxsize=1)
def load_inputs():
    before=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,before)
    assert before['status']=='ORIGINAL_GTA_UNPACK_LOW_CONTINUATION_OBSERVED_NOT_GAMEPLAY'and not before.get('failure')
    assert before['comparison']['all25574PriorAPIRecordsCompared']and len(before['result']['apiTrace'])==25584
    m=coverage.load_model();proof=coverage.model(m)
    qpath=BASE/'cutscene-selector-qualified-v1/receipt.json';q=read(qpath);core.verify_files(qpath.parent,q)
    assert q['status']=='MATCHED_CUTSCENE_SELECTOR_AND_INTEL_ROUTINE_WITH_GUARDS_QUALIFIED_NOT_GAMEPLAY'
    assert q['preparationReceiptSHA256']==sha(FOLDER/'receipt.json')and q['proof']==proof
    assert len(q['alteredEvidenceRejected'])==10 and len(q['functionalChecks'])==2
    tail(before['result'],before['result'])
    return dict(before=before,beforeSHA256=sha(CAPTURE/'receipt.json'),parent=parent.load_inputs(),
        manifest=m['new'],recipe=m['recipe'],recipeSHA256=sha(FOLDER/'receipt.json'),manifestSHA256=sha(FOLDER/'prepared/manifest.json'),
        qualification=q,qualificationSHA256=sha(qpath),proof=proof)


def compare(inputs,after,manifest,source):
    before=inputs['before'];a,b=before['result'],after['result']
    assert manifest==inputs['manifest']and after['preparedReceiptSHA256']==inputs['recipeSHA256']
    assert after['manifestSHA256']==inputs['manifestSHA256']and after['previousStartupReceiptSHA256']==inputs['beforeSHA256']
    assert after['selectorQualificationSHA256']==inputs['qualificationSHA256']
    assert after['selectorPreparationProof']==inputs['proof']
    assert after['capturedCodeWindowsUnchanged']is False and after['decoderAndInstructionEmittersUnchanged']is True
    assert after['onlyObservedCodeCoverageChanged']is True and after['activeRuntimeChanged']is False
    for key in('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions',
               'ownerCPUProfile','localInputBinding','compiledRuntimeSourceSHA256','compiledObserverSourceSHA256',
               'candidateStageHeaderSHA256','harnessSHA256','guestVMProfile'):
        assert after[key]==before[key],key
    assert source==(CAPTURE/'OwnedStartupConsumer.c').read_text()and after['harnessUnchanged']is True
    assert after['originalGuestInstructionsSkipped']==0 and after['guestCheckpointRestored']is False
    assert after['originalGamePatched']is False and after['liveByteGuardsRequired']is True
    assert after['onlyMissingPlaceholderReplaced']==inputs['recipe']['replacedLiveCoverageStops']==[str(coverage.START)]
    assert after['originalEntryRestarted']is True and b['nativeInstructions']>=a['nativeInstructions']
    assert len(b['apiTrace'])>=25584
    oldcmd=next(c for c in before['commands']if Path(c[0]).name=='caffeinate')
    command=next(c for c in after['commands']if Path(c[0]).name=='caffeinate')
    assert command[:2]==oldcmd[:2]and command[3:]==oldcmd[3:]
    next_ten=tail(a,b)
    view={k:v for k,v in before.items()if k not in('result','commands','additionalBackendRecords','comparison')}
    view.update(startedUTC=after['startedUTC'],finishedUTC=after['finishedUTC'],result=b,commands=after['commands'])
    inherited=parent.compare(inputs['parent'],view,inputs['parent']['manifest'],source)
    return dict(all25584PriorAPIRecordsCompared=True,previous25574Comparison=inherited,nextTenSignatureComparison=next_ten,
        newPreparationProof=inputs['proof'],rawGuestStateAPIsAndExecutedCountersModified=False,
        wholeProgramWindowsOracle=False,gameFrameProduced=False)
