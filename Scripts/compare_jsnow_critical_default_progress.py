"""Admit only the qualified isolated runtime change and compare reached API312."""
import copy
from functools import lru_cache
from pathlib import Path
import check_jsnow_constructor_batch_model as core
import compare_jsnow_constructor_lock_helper_progress as helper

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


@lru_cache(maxsize=1)
def load_inputs():
    parent=helper.load_inputs();folder=BASE/'gta-constructor-lock-helper-startup-v1';before=read(folder/'receipt.json')
    core.verify_files(folder,before)
    assert helper.compare(parent,before,parent['evidence']['manifest'],(folder/'OwnedStartupConsumer.c').read_text())==before['comparison']
    assert before['result']==read(folder/'reentry.stdout')and before['result']['status']==9
    assert len(before['result']['apiTrace'])==312 and before['result']['apiTrace'][-1]['handled']==0
    qualified=BASE/'critical-default-qualified-v2';checks=read(qualified/'receipt.json');core.verify_files(qualified,checks)
    assert checks['status']=='ISOLATED_MODERN_FLAGS_ZERO_CRITICAL_SECTION_SDK_STATE_AND_REJECTIONS_QUALIFIED_NOT_GTA_EXECUTION'
    assert checks['captureReceiptSHA256']==sha(folder/'receipt.json')
    assert len(checks['checks'])==2 and all(c['sdkImportedAndResolvedCases']==20 for c in checks['checks'])
    candidate=qualified/'sources/jsnow/Windows/PreparedWin32.c';active=ROOT/'jsnow/Windows/PreparedWin32.c'
    assert sha(active)==checks['activeRuntimeSHA256']and sha(candidate)==checks['candidateRuntimeSHA256']
    delta=checks['exactCandidateSourceChange'];text=active.read_text();assert text.count(delta['old'])==1
    assert candidate.read_text()==text.replace(delta['old'],delta['new'])
    assert 'if(!jn_prepared_win32_configure_modern_critical_sections(windows))return 3;'in parent['expectedHarness']
    for record in before['result']['apiTrace'][:311]:
        if record['function']=='InitializeCriticalSectionEx':assert int(record['arguments'][2],16)&0xffffffff==0x01000000
    return dict(parent=parent,evidence=dict(parent['evidence'],before=before,beforeSHA256=sha(folder/'receipt.json')),
        checks=checks,checksSHA256=sha(qualified/'receipt.json'),candidate=candidate,
        expectedHarness=parent['expectedHarness'],expectedHarnessSHA256=before['harnessSHA256'])


def compare(inputs,after,manifest,source):
    e=inputs['evidence'];before=e['before'];parent=inputs['parent'];checks=inputs['checks']
    assert after['previousStartupReceiptSHA256']==e['beforeSHA256']
    assert after['preparedReceiptSHA256']==before['preparedReceiptSHA256']==e['recipeSHA256']
    assert manifest==e['manifest']and after['manifestSHA256']==before['manifestSHA256']
    assert after['runtimeCSourcesUnchanged']is False and after['activeRuntimeChanged']is False
    assert after['compiledRuntimeSourceSHA256']['jsnow/Windows/PreparedWin32.c']==checks['candidateRuntimeSHA256']
    assert after['runtimeCandidateQualificationSHA256']==inputs['checksSHA256']
    assert after['candidateRuntimeSourceSHA256']==checks['candidateRuntimeSHA256']
    assert after['preparedDispatchUnchanged']is True and after['capturedCodeWindowsUnchanged']is True
    assert after['compilerUnchanged']is True and after['candidateCompilerValidationProfileChanged']is False
    assert after['priorSupportedOperationsIdentical']is True
    view=copy.deepcopy(after)
    view.update(previousStartupReceiptSHA256=parent['evidence']['beforeSHA256'],
        constructorBatchPreparationQualificationSHA256=parent['checksSHA256'],runtimeCSourcesUnchanged=True,
        preparedDispatchUnchanged=False,capturedCodeWindowsUnchanged=False,compilerUnchanged=False,
        candidateCompilerValidationProfileChanged=True,priorSupportedOperationsIdentical=False)
    assert view['result']==after['result']and view['commands']==after['commands']
    prefix=helper.compare(parent,view,manifest,source)
    old=before['result']['apiTrace'][311];new=after['result']['apiTrace'][311]
    assert old['function']==new['function']=='InitializeCriticalSectionEx'and old['handled']==0 and new['handled']==1
    assert new['nativeLookupCall']==38 and new['target']=='0x760011f0'
    assert new['arguments'][:3]==['0x142f8bc60','0xfa0','0x0']and new['raxAfter']=='0x1'
    expected=bytearray(40);expected[:8]=b'\xff'*8;expected[8:12]=b'\xff'*4
    assert new['outputBefore']==old['outputBefore']and new['outputBefore']['hex']=='00'*40
    assert new['outputAfter']==dict(new['outputBefore'],hex=expected.hex())
    reduced=copy.deepcopy(new);reduced.update(handled=old['handled'],raxAfter=old['raxAfter'],outputAfter=old['outputAfter'])
    assert reduced==old, 'only qualified real API outcome and object state may change'
    assert after['result']['nativeInstructions']>before['result']['nativeInstructions']
    return dict(established311RecordPrefix=prefix,reachedCall312HandledWithActualObjectState=True,
        onlyChangedReachedCallFields=['handled','raxAfter','outputAfter'],runtimeQualificationSHA256=inputs['checksSHA256'],
        activeRuntimeChanged=False,compiledRuntimeUsesIsolatedCandidate=True,
        nativeBudgetDelta=after['result']['nativeInstructions']-before['result']['nativeInstructions'],
        apiDispatchDelta=after['result']['apiCalls']-before['result']['apiCalls'],
        rawEvidenceModified=False,gameFrameProduced=False)
