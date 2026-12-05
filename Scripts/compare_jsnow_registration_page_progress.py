"""Bind qualified captured code; compare the original 849-call API prefix."""
import copy
from functools import lru_cache
import check_jsnow_constructor_batch_model as core
import check_jsnow_registration_page_model as coverage
import compare_jsnow_list_registration_progress as parent
from compare_jsnow_pointer_encoding import rol17

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
FOLDER,CAPTURE=coverage.FOLDER,coverage.CAPTURE


def compare_last_seven(before,after,manifest):
    left,right=before['apiTrace'][842:849],after['apiTrace'][842:849]
    assert len(left)==len(right)==7
    counts={'EnterCriticalSection':1,'LeaveCriticalSection':1,'EncodePointer':1,'DecodePointer':1,'HeapSize':3}
    differences=[]
    for result in (before,after):
        seed=int(result['apiTrace'][30]['raxAfter'],16)
        for call in result['apiTrace'][842:849]:
            name=call['function'];assert name in counts
            op=manifest['operations'][str(int(call['ip'],16)-0x140000000)]
            assert op['bytes']==op['guardExpectedBytes']
            imported=manifest['imports'][str(op['importSlot'])]
            assert imported['name']==name and imported['library']==call['library']
            assert call['handled']==1 and call['lastErrorBefore']==call['lastErrorAfter']
            arg,ret=int(call['arguments'][0],16),int(call['raxAfter'],16)
            if name=='EncodePointer':assert ret==seed^rol17(arg)
            elif name=='DecodePointer':assert arg==seed^rol17(ret)
            elif name in ('EnterCriticalSection','LeaveCriticalSection'):assert call['raxAfter']==call['raxBefore']
    for a,b in zip(left,right):
        assert set(a)==set(b) and a['function']==b['function']
        name=a['function']
        if name!='DecodePointer':assert a['arguments'][:counts[name]]==b['arguments'][:counts[name]]
        if name in ('DecodePointer','HeapSize'):assert a['raxAfter']==b['raxAfter']
        for key in set(a)-{'arguments','raxBefore','raxAfter'}:assert a[key]==b[key],(a['call'],key)
        delta={k:dict(before=a[k],after=b[k])for k in a if a[k]!=b[k]}
        if delta:differences.append(dict(call=a['call'],function=name,rawDifferences=delta))
    return dict(recordsCompared=7,requiredInputsAndObservableResultsCompared=True,
        ownRunPointerMathProved=True,unusedAndVolatileRawDifferences=differences)


@lru_cache(maxsize=1)
def load_inputs():
    recipe=read(FOLDER/'receipt.json');core.verify_files(FOLDER,recipe)
    before=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,before)
    qpath=BASE/'registration-page-qualified-v1/receipt.json';q=read(qpath);core.verify_files(qpath.parent,q)
    assert q['status']=='MATCHED_REGISTRATION_PAGE_AND_REACHED_INSERT_QUALIFIED_NOT_GAMEPLAY'
    assert q['preparationReceiptSHA256']==sha(FOLDER/'receipt.json') and len(q['alteredEvidenceRejected'])==12
    assert before['status']=='ORIGINAL_GTA_LIST_REGISTRATION_OBSERVED_NOT_GAMEPLAY' and not before.get('failure')
    assert recipe['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')
    old=read(coverage.PARENT/'prepared/manifest.json');new=read(FOLDER/'prepared/manifest.json')
    assert before['manifestSHA256']==sha(coverage.PARENT/'prepared/manifest.json')
    assert recipe['manifestSHA256']==sha(FOLDER/'prepared/manifest.json')
    # The algebraic source/window/route proof has already passed. Reuse it only
    # after verifying every immutable preparation and qualification artifact.
    candidate=CAPTURE/'sources/jsnow/Windows/PreparedWin32.c'
    assert sha(candidate)==before['compiledRuntimeSourceSHA256']['jsnow/Windows/PreparedWin32.c']
    compare_last_seven(before['result'],before['result'],old)
    return dict(evidence=dict(before=before,beforeSHA256=sha(CAPTURE/'receipt.json'),recipe=recipe,
        recipeSHA256=sha(FOLDER/'receipt.json'),manifest=new,manifestSHA256=sha(FOLDER/'prepared/manifest.json'),proof=q['proof']),
        oldManifest=old,parent=parent.load_inputs(),candidate=candidate,checksSHA256=sha(qpath),
        preparationProofReusedByExactArtifacts=True,expectedHarness=(CAPTURE/'OwnedStartupConsumer.c').read_text())


def compare(inputs,after,manifest,source):
    e=inputs['evidence'];before=e['before']
    assert after['preparedReceiptSHA256']==e['recipeSHA256'] and after['manifestSHA256']==e['manifestSHA256'] and manifest==e['manifest']
    assert after['previousStartupReceiptSHA256']==e['beforeSHA256']
    assert after['registrationPageQualificationSHA256']==inputs['checksSHA256']
    assert after['compiledRuntimeSourceSHA256']==before['compiledRuntimeSourceSHA256']
    assert after['onlyMissingPlaceholderReplaced']==e['recipe']['replacedLiveCoverageStops'] and after['onlyNewEntryRootsAdded']==[]
    assert after['runtimeCSourcesUnchanged'] is True and after['dispatchLayoutChanged'] is True and after['candidateCompilerLayoutChanged'] is True
    assert source==inputs['expectedHarness'] and after['harnessSHA256']==before['harnessSHA256']
    for field in ('listRegistrationQualificationSHA256','listPrefixQualificationSHA256','nameGeneratorQualificationSHA256',
                  'namePrefixQualificationSHA256','timerReconciliationSHA256','timerThunkQualificationSHA256','multimediaClockQualificationSHA256'):
        assert after[field]==before[field],field
    view=copy.deepcopy(after)
    for field in ('preparedReceiptSHA256','manifestSHA256','previousStartupReceiptSHA256','onlyMissingPlaceholderReplaced'):
        view[field]=before[field]
    assert view['result']==after['result'] and view['commands']==after['commands']
    old=parent.compare(inputs['parent'],view,inputs['parent']['evidence']['manifest'],source)
    tail=compare_last_seven(before['result'],after['result'],inputs['oldManifest'])
    return dict(previous842RecordComparison=old,nextSevenRecordComparison=tail,
        all849PriorAPIRecordsComparedAccordingToSignatures=True,allRawRegisterEqualityClaimed=False,
        newPreparation=e['proof'],preparationProofReusedByExactArtifacts=True,
        rawEvidenceModified=False,gameFrameProduced=False)
