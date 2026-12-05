"""Bind the isolated semaphore candidate and compare the established GTA prefix."""
from pathlib import Path
import check_jsnow_constructor_batch_model as core
import prepare_jsnow_semaphore_a as recipe
from compare_jsnow_pointer_encoding import rol17

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
CAPTURE=BASE/'gta-object-init-startup-v2'
CANDIDATE=BASE/'semaphore-a-runtime-v2'
QUALIFICATION=BASE/'semaphore-a-qualified-v3'


def tail(before,after,manifest):
    counts={'EnterCriticalSection':1,'LeaveCriticalSection':1,'DecodePointer':1,'HeapSize':3,'EncodePointer':1}
    left,right=before['apiTrace'][25723:25737],after['apiTrace'][25723:25737]
    assert len(left)==len(right)==14
    for result in (before,after):
        seed=int(result['apiTrace'][30]['raxAfter'],16)
        for c in result['apiTrace'][25723:25737]:
            name=c['function'];assert name in counts and c['handled']==1
            assert c['library']=='kernel32.dll' and c['nameSource']=='import'
            assert c['lastErrorBeforeReadable'] and c['lastErrorAfterReadable'] and c['lastErrorBefore']==c['lastErrorAfter']==0
            op=manifest['operations'][str(int(c['ip'],16)-0x140000000)]
            assert op['bytes']==op['guardExpectedBytes'] and manifest['imports'][str(op['importSlot'])]['name']==name
            arg,ret=int(c['arguments'][0],16),int(c['raxAfter'],16)
            if name=='EncodePointer':assert ret==seed^rol17(arg)
            elif name=='DecodePointer':assert arg==seed^rol17(ret)
            elif name in ('EnterCriticalSection','LeaveCriticalSection'):assert c['raxBefore']==c['raxAfter']
    differences=[]
    for a,b in zip(left,right):
        assert set(a)==set(b) and a['function']==b['function']
        name=a['function']
        if name!='DecodePointer':assert a['arguments'][:counts[name]]==b['arguments'][:counts[name]]
        if name in ('DecodePointer','HeapSize'):assert a['raxAfter']==b['raxAfter']
        for k in set(a)-{'arguments','raxBefore','raxAfter','stackArgumentSlots'}:assert a[k]==b[k],(a['call'],k)
        for c in (a,b):
            assert [s['position'] for s in c['stackArgumentSlots']]==[5,6]
            for slot in c['stackArgumentSlots']:
                assert int(slot['address'],16)==int(c['stackPointer'],16)+8*slot['position']
                assert slot['readable'] and not slot['overflow']
        delta={k:dict(before=a[k],after=b[k]) for k in a if a[k]!=b[k]}
        if delta:differences.append(dict(call=a['call'],rawDifferences=delta))
    return dict(recordsCompared=14,requiredInputsAndResultsCompared=True,
        unusedStackSlotsNotAPIInputs=True,pointerEncodingMathCheckedInEachRun=True,rawDifferences=differences)


def load_local():
    before=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,before)
    reconciliation=read(BASE/'object-binary-reconciliation-v1/receipt.json')
    core.verify_files(BASE/'object-binary-reconciliation-v1',reconciliation)
    assert reconciliation['status']=='ORIGINAL_GTA_OBJECT_INIT_REUSED_BUILD_RECONCILED_NOT_GAMEPLAY'
    assert reconciliation['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')
    assert reconciliation['comparison']['all25723PriorAPIRecordsCompared'] and len(reconciliation['alteredEvidenceRejected'])==10
    q=read(QUALIFICATION/'receipt.json');core.verify_files(QUALIFICATION,q)
    assert q['status']=='REACHED_CREATE_SEMAPHORE_A_ABI_COUNTS_AND_REJECTIONS_QUALIFIED_NOT_GAMEPLAY'
    assert len(q['checks'])==4 and len(q['peChecks'])==6 and q['arm64CompilationOnly']
    c=read(CANDIDATE/'receipt.json');core.verify_files(CANDIDATE,c)
    assert q['candidateReceiptSHA256']==sha(CANDIDATE/'receipt.json')
    assert q['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')==c['captureReceiptSHA256']
    assert q['candidateSHA256']==c['candidateSHA256']==sha(CANDIDATE/'PreparedWin32.c')
    assert (CANDIDATE/'PreparedWin32.c').read_text()==recipe.candidate(recipe.ORIGINAL.read_text())
    manifest=read(BASE/'gta-object-init-code-v1/prepared/manifest.json')
    assert sha(BASE/'gta-object-init-code-v1/prepared/manifest.json')==before['manifestSHA256']
    tail(before['result'],before['result'],manifest)
    return dict(before=before,manifest=manifest,qualification=q,candidate=c)


def compare(inputs,after):
    before=inputs['before'];a,b=before['result'],after['result']
    assert after['previousStartupReceiptSHA256']==sha(CAPTURE/'receipt.json')
    assert after['semaphoreAQualificationSHA256']==sha(QUALIFICATION/'receipt.json')
    assert after['semaphoreACandidateReceiptSHA256']==sha(CANDIDATE/'receipt.json')
    expected=dict(before['compiledRuntimeSourceSHA256']);expected['jsnow/Windows/PreparedWin32.c']=inputs['candidate']['candidateSHA256']
    assert after['compiledRuntimeSourceSHA256']==expected
    assert after['runtimeCSourcesUnchanged'] is False and after['activeRuntimeChanged'] is False
    for key in ('preparedReceiptSHA256','manifestSHA256','instructionCeiling','nativeWallSeconds',
                'processDeadlineSeconds','targetFollowupInstructions','harnessSHA256','guestVMProfile',
                'compiledObserverSourceSHA256','candidateStageHeaderSHA256','localInputBinding'):
        assert after[key]==before[key],key
    assert after['originalEntryRestarted'] is True and after['originalGuestInstructionsSkipped']==0
    assert after['guestCheckpointRestored'] is False and after['originalGamePatched'] is False
    assert after['liveByteGuardsRequired'] is True and after['preparedCodeChanged'] is False
    assert b['nativeInstructions']>a['nativeInstructions'] and not b['interpreterInstructions'] and not b['apiTraceTruncated']
    assert not b['observationWallLimitReached'] and len(b['apiTrace'])>=25738
    prefix_tail=tail(a,b,inputs['manifest'])
    call=b['apiTrace'][25737]
    assert call['function']=='CreateSemaphoreA' and call['library']=='kernel32.dll' and call['handled']==1
    assert call['ip']==a['resumeAddress']=='0x1412e93bd' and call['arguments']==['0x0','0x0','0x7fff','0x0']
    assert call['nameSource']=='import' and call['lastErrorAfter']==0 and call['lastErrorAfterReadable']
    pid=next(int(c['raxAfter'],16) for c in b['apiTrace'] if c['function']=='GetCurrentProcessId')
    assert int(call['raxAfter'],16)==0x6200000000000000|(pid<<16)|1
    # The earlier component implementation has a separately verified source
    # delta. Reuse its established-prefix checker in a metadata-only view;
    # actual raw runtime hashes, API records and guest state remain untouched.
    view=dict(before,startedUTC=after['startedUTC'],finishedUTC=after['finishedUTC'],
              result=b,commands=after['commands'])
    assert view['result'] is b
    import compare_jsnow_object_init_progress as previous
    parent=previous.load_inputs()
    prefix=previous.compare(parent,view,inputs['manifest'],(CAPTURE/'OwnedStartupConsumer.c').read_text())
    return dict(all25737PriorAPIRecordsCompared=True,earlier25723Comparison=prefix,next14SignatureComparison=prefix_tail,
        reachedSemaphoreActuallyCreated=True,semaphoreHandle=call['raxAfter'],
        candidateRuntimeDeltaSeparatelyQualified=True,earlierRuntimeMetadataViewDisclosed=True,
        rawReceiptOrGuestStateModified=False,gameFrameProduced=False)
