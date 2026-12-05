"""Bind exact helper coverage and compare the prior 842-call startup prefix.

The last 313 calls include real timers and volatile/unused argument registers.
Compare required inputs, observable results and state; prove encoded pointers
against each run's own secret. Retain every raw difference in the report.
This is an API-prefix comparison, not a Windows oracle for whole-game state.
"""
import copy
from functools import lru_cache
import check_jsnow_constructor_batch_model as core
import check_jsnow_name_generator_model as coverage
import compare_jsnow_timer_progress as timer
import reconcile_jsnow_timer_progress as reconciliation
from compare_jsnow_pointer_encoding import rol17

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
FOLDER,CAPTURE,START=coverage.FOLDER,coverage.CAPTURE,coverage.START


def timer_tail(before,after,manifest):
    left=before['apiTrace'][529:842];right=after['apiTrace'][529:842]
    assert len(left)==len(right)==313
    required={'timeGetTime':0,'EnterCriticalSection':1,'LeaveCriticalSection':1,
              'EncodePointer':1,'DecodePointer':1,'HeapSize':3,'HeapReAlloc':4}
    differences=[]
    for result in (before,after):
        seed=int(result['apiTrace'][30]['raxAfter'],16)
        previous_timer=None
        for call in result['apiTrace'][529:842]:
            name=call['function'];assert name in required
            op=manifest['operations'][str(int(call['ip'],16)-0x140000000)]
            assert op['bytes']==op['guardExpectedBytes']
            imported=manifest['imports'][str(op['importSlot'])]
            assert imported['name']==name and imported['library']==call['library']
            assert call['handled']==1 and call['lastErrorBefore']==call['lastErrorAfter']
            arg=int(call['arguments'][0],16);ret=int(call['raxAfter'],16)
            if name=='EncodePointer':assert ret==seed^rol17(arg)
            elif name=='DecodePointer':assert arg==seed^rol17(ret)
            elif name in ('EnterCriticalSection','LeaveCriticalSection'):assert call['raxAfter']==call['raxBefore']
            elif name=='timeGetTime':
                assert 0<=ret<=0xffffffff
                if previous_timer is not None:assert ((ret-previous_timer)&0xffffffff)<0x80000000
                previous_timer=ret
    for a,b in zip(left,right):
        assert set(a)==set(b) and a['function']==b['function']
        name=a['function'];count=required[name]
        # Decode's single encoded input is proved above; its returned original
        # pointer must still agree. All other required inputs remain literal.
        if name!='DecodePointer':assert a['arguments'][:count]==b['arguments'][:count]
        if name in ('DecodePointer','HeapSize','HeapReAlloc'):assert a['raxAfter']==b['raxAfter']
        for key in set(a)-{'arguments','raxBefore','raxAfter'}:assert a[key]==b[key],(a['call'],key)
        changed={k:dict(before=a[k],after=b[k])for k in a if a[k]!=b[k]}
        if changed:differences.append(dict(call=a['call'],function=name,rawDifferences=changed))
    return dict(recordsCompared=313,requiredArgumentCounts=required,
        returnedOriginalPointersAndHeapResultsCompared=True,ownRunPointerMathProved=True,
        timerServiceReusedByExactRuntimeAndQualification=True,unusedAndVolatileRawDifferences=differences,
        unusedRegistersNotAssumedEqual=True,wholeProgramStateOracle=False)


@lru_cache(maxsize=1)
def load_inputs():
    model=coverage.load_model();proof=coverage.model(model)
    before=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,before)
    path=BASE/'timer-semantic-reconciliation-v1/receipt.json';r=read(path);core.verify_files(path.parent,r)
    assert r['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')
    assert r['status']=='ORIGINAL_GTA_TIMER_CONTINUATION_SEMANTICALLY_RECONCILED_NOT_GAMEPLAY'
    q=BASE/'name-generator-qualified-v1/receipt.json';qualified=read(q);core.verify_files(q.parent,qualified)
    assert qualified['status']=='CAPTURED_NAME_GENERATOR_OWNED_BEHAVIOR_AND_ROUTES_QUALIFIED_NOT_GAMEPLAY'
    assert qualified['preparationReceiptSHA256']==sha(FOLDER/'receipt.json')
    assert len(qualified['alteredEvidenceRejected'])==12
    timer_tail(before['result'],before['result'],model['old'])
    candidate=CAPTURE/'sources/jsnow/Windows/PreparedWin32.c'
    assert sha(candidate)==before['compiledRuntimeSourceSHA256']['jsnow/Windows/PreparedWin32.c']
    return dict(evidence=dict(before=before,beforeSHA256=sha(CAPTURE/'receipt.json'),recipe=model['recipe'],
        recipeSHA256=sha(FOLDER/'receipt.json'),manifest=model['new'],manifestSHA256=sha(FOLDER/'prepared/manifest.json'),proof=proof),
        model=model,parent=timer.load_inputs(),candidate=candidate,checksSHA256=sha(q),
        timerReconciliationSHA256=sha(path),expectedHarness=(CAPTURE/'OwnedStartupConsumer.c').read_text())


def compare(inputs,after,manifest,source):
    e=inputs['evidence'];before=e['before']
    assert after['preparedReceiptSHA256']==e['recipeSHA256'] and after['manifestSHA256']==e['manifestSHA256'] and manifest==e['manifest']
    assert after['previousStartupReceiptSHA256']==e['beforeSHA256']
    assert after['nameGeneratorQualificationSHA256']==inputs['checksSHA256']
    assert after['timerReconciliationSHA256']==inputs['timerReconciliationSHA256']
    assert after['compiledRuntimeSourceSHA256']==before['compiledRuntimeSourceSHA256']
    assert after['runtimeCSourcesUnchanged'] is True and after['dispatchLayoutChanged'] is True and after['candidateCompilerLayoutChanged'] is True
    assert after['onlyMissingPlaceholderReplaced']==[str(START)] and after['onlyNewEntryRootsAdded']==[]
    assert source==inputs['expectedHarness'] and after['harnessSHA256']==before['harnessSHA256']
    for key in ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions',
        'ownerHeapWordReads','ownerPrimaryModulePath','ownerRawCommandLine','ownerSelectedExtraArguments','ownerEnvironment',
        'ownerEnvironmentUTF16Hex','ownerAnsiCodePage','explicitOwnerNlsProfile','ownerCPUProfile','guestVMProfile','gameSHA256',
        'localInputBinding','observationWindowChange','stagedObservationChange'):
        assert after[key]==before[key],key
    parent=inputs['parent'];view=copy.deepcopy(after)
    for key in ('preparedReceiptSHA256','manifestSHA256','previousStartupReceiptSHA256',
        'runtimeCSourcesUnchanged','dispatchLayoutChanged','candidateCompilerLayoutChanged','onlyMissingPlaceholderReplaced'):
        view[key]=before[key]
    assert view['result']==after['result'] and view['commands']==after['commands']
    prefix=reconciliation.compare(dict(parent,raw=after['result']),view)
    tail=timer_tail(before['result'],after['result'],inputs['model']['old'])
    assert not after['result']['apiTraceTruncated'] and not after['result']['observationWallLimitReached'] and not after['result']['interpreterInstructions']
    return dict(established529RecordComparison=prefix,timerAndFollowing313RecordComparison=tail,
        all842PriorAPIRecordsComparedAccordingToSignatures=True,allRawRegisterEqualityClaimed=False,
        newPreparation=e['proof'],rawEvidenceModified=False,gameFrameProduced=False)
