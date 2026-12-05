"""Bind captured field-initializer preparation and retain all earlier API checks."""
from pathlib import Path
import check_jsnow_constructor_batch_model as core
import compare_jsnow_field_init_progress as parent
from compare_jsnow_pointer_encoding import rol17

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
CAPTURE=BASE/'gta-field-init-startup-v1'
FOLDER=BASE/'gta-pool-init-code-v1'


def tail(before,after,manifest):
    required={'CreateSemaphoreA':4,'EnterCriticalSection':1,'LeaveCriticalSection':1,
              'EncodePointer':1,'DecodePointer':1,'HeapSize':3,'HeapReAlloc':4,'QueryPerformanceCounter':1}
    left,right=before['apiTrace'][25754:25793],after['apiTrace'][25754:25793]
    assert len(left)==len(right)==39
    for result in (before,after):
        seed=int(result['apiTrace'][30]['raxAfter'],16)
        previous=int.from_bytes(bytes.fromhex(result['apiTrace'][25693]['outputAfter']['hex']),'little')
        pid=next(int(c['raxAfter'],16) for c in result['apiTrace'] if c['function']=='GetCurrentProcessId')
        for c in result['apiTrace'][25754:25793]:
            name=c['function'];assert name in required and c['handled']==1
            assert c['library']=='kernel32.dll' and c['nameSource']=='import'
            assert c['lastErrorBeforeReadable'] and c['lastErrorAfterReadable'] and c['lastErrorBefore']==c['lastErrorAfter']==0
            op=manifest['operations'][str(int(c['ip'],16)-0x140000000)]
            assert op['bytes']==op['guardExpectedBytes'] and manifest['imports'][str(op['importSlot'])]['name']==name
            arg,ret=int(c['arguments'][0],16),int(c['raxAfter'],16)
            if name=='EncodePointer':assert ret==seed^rol17(arg)
            elif name=='DecodePointer':assert arg==seed^rol17(ret)
            elif name in ('EnterCriticalSection','LeaveCriticalSection'):assert c['raxBefore']==c['raxAfter']
            elif name=='CreateSemaphoreA':
                assert c['arguments']==['0x0','0x0','0x7fff','0x0']
                assert ret==0x6200000000000000|(pid<<16)|1
            elif name=='QueryPerformanceCounter':
                assert ret==1
                for w in (c['outputBefore'],c['outputAfter']):
                    assert w['address']==c['arguments'][0] and w['readable'] and w['bytes']==8 and len(bytes.fromhex(w['hex']))==8
                value=int.from_bytes(bytes.fromhex(c['outputAfter']['hex']),'little')
                assert previous<=value<0x8000000000000000;previous=value
    differences=[]
    for a,b in zip(left,right):
        assert set(a)==set(b) and a['function']==b['function'];name=a['function']
        if name!='DecodePointer':assert a['arguments'][:required[name]]==b['arguments'][:required[name]]
        if name in ('CreateSemaphoreA','DecodePointer','HeapSize','HeapReAlloc','QueryPerformanceCounter'):assert a['raxAfter']==b['raxAfter']
        for k in set(a)-{'arguments','raxBefore','raxAfter','outputBefore','outputAfter','stackArgumentSlots'}:assert a[k]==b[k],(a['call'],k)
        for key in ('outputBefore','outputAfter'):
            if name=='QueryPerformanceCounter':
                # QPC is an output-only LARGE_INTEGER*. Its prior contents are
                # not an API input. Retain raw bytes; compare its exact descriptor
                # and independently validate each returned monotonic value.
                assert {k:v for k,v in a[key].items() if k!='hex'}=={k:v for k,v in b[key].items() if k!='hex'}
            else:assert a[key]==b[key]
        for c in (a,b):
            assert [s['position'] for s in c['stackArgumentSlots']]==[5,6]
            for slot in c['stackArgumentSlots']:
                assert int(slot['address'],16)==int(c['stackPointer'],16)+8*slot['position'] and slot['readable'] and not slot['overflow']
        delta={k:dict(before=a[k],after=b[k]) for k in a if a[k]!=b[k]}
        if delta:differences.append(dict(call=a['call'],rawDifferences=delta))
    return dict(recordsCompared=39,requiredInputsAndObservableResultsCompared=True,
        outputOnlyCounterBuffersNotComparedAsInputs=True,eachRunCounterOrderingChecked=True,rawDifferences=differences)


def load_inputs():
    before=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,before)
    assert before['status']=='ORIGINAL_GTA_FIELD_INIT_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert before['comparison']['all25754PriorAPIRecordsCompared']
    recipe=read(FOLDER/'receipt.json');core.verify_files(FOLDER,recipe)
    qpath=BASE/'pool-init-qualified-v2/receipt.json';q=read(qpath);core.verify_files(qpath.parent,q)
    assert q['status']=='MATCHED_POOL_CODE_AND_CLOSED_INDEX_LOOP_WITH_GUARDS_QUALIFIED_NOT_GAMEPLAY'
    assert q['preparationReceiptSHA256']==sha(FOLDER/'receipt.json') and len(q['alteredEvidenceRejected'])==10
    assert len(q['functionalChecks'])==2 and len(q['checks'])==2
    manifest=read(FOLDER/'prepared/manifest.json')
    old=read(BASE/'gta-field-init-code-v1/prepared/manifest.json')
    assert manifest['sourceSHA256']==old['sourceSHA256'] and manifest['binaryAssets']==old['binaryAssets']
    assert manifest['offlineCompilerExtension']==old['offlineCompilerExtension']
    assert before['manifestSHA256']==sha(BASE/'gta-field-init-code-v1/prepared/manifest.json')
    tail(before['result'],before['result'],old)
    tp=BASE/'pool-api-tail-qualified-v1/receipt.json';t=read(tp);core.verify_files(tp.parent,t)
    assert t['status']=='POOL_PREFIX_39_API_SIGNATURE_POINTER_AND_REALLOC_CASES_QUALIFIED_NOT_GAMEPLAY'
    assert t['captureReceiptSHA256']==sha(CAPTURE/'receipt.json') and len(t['alteredEvidenceRejected'])==10
    return dict(before=before,beforeSHA256=sha(CAPTURE/'receipt.json'),manifest=manifest,oldManifest=old,
        recipe=recipe,recipeSHA256=sha(FOLDER/'receipt.json'),manifestSHA256=sha(FOLDER/'prepared/manifest.json'),
        qualification=q,qualificationSHA256=sha(qpath),proof=q['proof'],apiTailQualificationSHA256=sha(tp),
        reconciliationSHA256=sha(CAPTURE/'receipt.json'),parent=parent.load_inputs())


def compare(inputs,after,manifest,source):
    before=inputs['before'];a,b=before['result'],after['result']
    assert manifest==inputs['manifest'] and after['preparedReceiptSHA256']==inputs['recipeSHA256']
    assert after['manifestSHA256']==inputs['manifestSHA256'] and after['previousStartupReceiptSHA256']==inputs['beforeSHA256']
    assert after['poolInitQualificationSHA256']==inputs['qualificationSHA256'] and after['poolInitPreparationProof']==inputs['proof']
    assert after['apiTailQualificationSHA256']==inputs['apiTailQualificationSHA256']
    assert after['onlyMissingPlaceholderReplaced']==inputs['recipe']['replacedLiveCoverageStops']
    assert after['runtimeCSourcesUnchanged'] is True and after['activeRuntimeChanged'] is False
    for k in ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions','ownerCPUProfile',
              'localInputBinding','compiledRuntimeSourceSHA256','compiledObserverSourceSHA256','candidateStageHeaderSHA256','harnessSHA256','guestVMProfile'):
        assert after[k]==before[k],k
    assert source==(CAPTURE/'OwnedStartupConsumer.c').read_text() and after['harnessUnchanged']
    assert after['originalGuestInstructionsSkipped']==0 and not after['guestCheckpointRestored'] and after['originalEntryRestarted']
    assert after['originalGamePatched'] is False and after['liveByteGuardsRequired']
    assert b['nativeInstructions']>=a['nativeInstructions'] and len(b['apiTrace'])>=25793
    previous_tail=tail(a,b,inputs['oldManifest'])
    view=dict(before,startedUTC=after['startedUTC'],finishedUTC=after['finishedUTC'],result=b,commands=after['commands'])
    inherited=parent.compare(inputs['parent'],view,inputs['parent']['manifest'],source)
    return dict(all25793PriorAPIRecordsCompared=True,earlier25754Comparison=inherited,next39SignatureComparison=previous_tail,
        newPreparationProof=inputs['proof'],priorPreparationMetadataViewDisclosed=True,
        rawGuestStateOrAPIRecordsChanged=False,wholeProgramWindowsOracle=False,gameFrameProduced=False)
