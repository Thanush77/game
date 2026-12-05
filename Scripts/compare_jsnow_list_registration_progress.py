"""Bind exact list-helper coverage; reuse the qualified API-prefix rules."""
import copy
from functools import lru_cache
import check_jsnow_constructor_batch_model as core
import check_jsnow_list_registration_model as coverage
import compare_jsnow_name_generator_progress as parent

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
FOLDER,CAPTURE,START=coverage.FOLDER,coverage.CAPTURE,coverage.START


@lru_cache(maxsize=1)
def load_inputs():
    m=coverage.load_model();proof=coverage.model(m)
    before=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,before)
    qpath=BASE/'list-registration-qualified-v1/receipt.json';q=read(qpath);core.verify_files(qpath.parent,q)
    assert q['status']=='CAPTURED_LIST_REGISTRATION_OWNED_BEHAVIOR_AND_ROUTES_QUALIFIED_NOT_GAMEPLAY'
    assert q['preparationReceiptSHA256']==sha(FOLDER/'receipt.json') and len(q['alteredEvidenceRejected'])==12
    assert before['comparison']['all842PriorAPIRecordsComparedAccordingToSignatures']
    candidate=CAPTURE/'sources/jsnow/Windows/PreparedWin32.c'
    assert sha(candidate)==before['compiledRuntimeSourceSHA256']['jsnow/Windows/PreparedWin32.c']
    return dict(evidence=dict(before=before,beforeSHA256=sha(CAPTURE/'receipt.json'),recipe=m['recipe'],
        recipeSHA256=sha(FOLDER/'receipt.json'),manifest=m['new'],manifestSHA256=sha(FOLDER/'prepared/manifest.json'),proof=proof),
        model=m,parent=parent.load_inputs(),candidate=candidate,checksSHA256=sha(qpath),
        expectedHarness=(CAPTURE/'OwnedStartupConsumer.c').read_text())


def compare(inputs,after,manifest,source):
    e=inputs['evidence'];before=e['before']
    assert after['preparedReceiptSHA256']==e['recipeSHA256'] and after['manifestSHA256']==e['manifestSHA256'] and manifest==e['manifest']
    assert after['previousStartupReceiptSHA256']==e['beforeSHA256']
    assert after['listRegistrationQualificationSHA256']==inputs['checksSHA256']
    assert after['compiledRuntimeSourceSHA256']==before['compiledRuntimeSourceSHA256']
    for field in ('nameGeneratorQualificationSHA256','namePrefixQualificationSHA256',
                  'timerReconciliationSHA256','timerThunkQualificationSHA256','multimediaClockQualificationSHA256'):
        assert after[field]==before[field],field
    assert after['onlyMissingPlaceholderReplaced']==[str(START)] and after['onlyNewEntryRootsAdded']==[]
    assert after['runtimeCSourcesUnchanged'] is True and after['dispatchLayoutChanged'] is True and after['candidateCompilerLayoutChanged'] is True
    assert source==inputs['expectedHarness'] and after['harnessSHA256']==before['harnessSHA256']
    view=copy.deepcopy(after)
    for field in ('preparedReceiptSHA256','manifestSHA256','previousStartupReceiptSHA256',
                  'nameGeneratorQualificationSHA256','onlyMissingPlaceholderReplaced'):
        view[field]=before[field]
    assert view['result']==after['result'] and view['commands']==after['commands']
    proof=parent.compare(inputs['parent'],view,inputs['parent']['evidence']['manifest'],source)
    return dict(previous842RecordComparison=proof,all842PriorAPIRecordsComparedAccordingToSignatures=True,
        allRawRegisterEqualityClaimed=False,newPreparation=e['proof'],
        rawEvidenceModified=False,gameFrameProduced=False)
