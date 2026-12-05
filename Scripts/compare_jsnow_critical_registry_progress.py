"""Compare a declared private registry change without rewriting execution evidence."""
import check_jsnow_constructor_batch_model as core
import compare_jsnow_indirect_helper_progress as parent
from check_jsnow_registry_capacity_api_tail import records

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
CAPTURE = BASE/'gta-indirect-helper-startup-v1'
FOLDER = BASE/'gta-indirect-helper-code-v1'
DESIGN = BASE/'critical-registry-growth-design-v2'
WIN32 = 'jsnow/Windows/PreparedWin32.c'


def load_inputs():
    before=read(CAPTURE/'receipt.json'); core.verify_files(CAPTURE,before)
    assert before['status']=='ORIGINAL_GTA_INDIRECT_HELPER_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert before['comparison']['all26388PriorAPIRecordsCompared']
    raw=before['result']; assert len(raw['apiTrace'])==26666 and raw['status']==2
    assert all(c['handled'] for c in raw['apiTrace'][:-1]) and not raw['apiTrace'][-1]['handled']
    design=read(DESIGN/'receipt.json'); core.verify_files(DESIGN,design)
    assert design['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')
    assert design['priorRuntimeSHA256']==before['compiledRuntimeSourceSHA256'][WIN32]
    qp=BASE/'critical-registry-growth-qualified-v1/receipt.json'; q=read(qp); core.verify_files(qp.parent,q)
    assert q['status']=='GROWABLE_MODERN_CRITICAL_REGISTRY_SDK_FAILURE_AND_LIFETIME_QUALIFIED_NOT_GAMEPLAY'
    assert q['designReceiptSHA256']==sha(DESIGN/'receipt.json') and q['candidateRuntimeSHA256']==design['candidateRuntimeSHA256']
    assert q['original65thRequirementCovered'] and q['old64BoundaryReproduced'] and q['default32BehaviorPreserved']
    assert len(q['checks'])==len(q['baselineChecks'])==2 and q['arm64CompilationOnly']
    tp=BASE/'registry-capacity-api-tail-qualified-v1/receipt.json'; t=read(tp); core.verify_files(tp.parent,t)
    assert t['status']=='REGISTRY_CAPACITY_PREFIX_277_SUCCESSFUL_RECORDS_QUALIFIED_NOT_GAMEPLAY'
    assert t['captureReceiptSHA256']==sha(CAPTURE/'receipt.json') and t['successfulPriorRecords']==26665
    assert len(t['alteredEvidenceRejected'])==11 and t['failedRecordNotReclassifiedAsSuccess']
    inherited=parent.load_inputs(); manifest=read(FOLDER/'prepared/manifest.json')
    assert manifest==inherited['manifest'] and before['manifestSHA256']==sha(FOLDER/'prepared/manifest.json')
    records(raw,raw,manifest)
    return dict(before=before,beforeSHA256=sha(CAPTURE/'receipt.json'),manifest=manifest,
        manifestSHA256=sha(FOLDER/'prepared/manifest.json'),recipe=inherited['recipe'],
        recipeSHA256=inherited['recipeSHA256'],qualification=q,qualificationSHA256=sha(qp),
        apiTailQualificationSHA256=sha(tp),design=design,designSHA256=sha(DESIGN/'receipt.json'),
        parent=inherited,reconciliationSHA256=sha(CAPTURE/'receipt.json'))


def compare(inputs,after,manifest,source):
    before=inputs['before']; a,b=before['result'],after['result']
    assert manifest==inputs['manifest'] and source==(CAPTURE/'OwnedStartupConsumer.c').read_text()
    assert after['manifestSHA256']==before['manifestSHA256'] and after['preparedReceiptSHA256']==before['preparedReceiptSHA256']
    assert after['previousStartupReceiptSHA256']==inputs['beforeSHA256']
    assert after['criticalRegistryQualificationSHA256']==inputs['qualificationSHA256']
    assert after['criticalRegistryDesignSHA256']==inputs['designSHA256']
    assert after['apiTailQualificationSHA256']==inputs['apiTailQualificationSHA256']
    expected=dict(before['compiledRuntimeSourceSHA256'],**{WIN32:inputs['design']['candidateRuntimeSHA256']})
    assert after['compiledRuntimeSourceSHA256']==expected
    assert not after['runtimeCSourcesUnchanged'] and after['compiledRuntimeChanged']
    assert after['activeRuntimeChanged'] is False and after['preparedDispatchUnchanged'] is True
    assert after['onlyRuntimeSourcesChanged']==[WIN32] and after['onlyNewEntryRootsAdded']==[]
    assert after['onlyNewOperationRVAs']==[] and after['onlyMissingPlaceholderReplaced']==[]
    for k in ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions',
              'ownerCPUProfile','localInputBinding','compiledObserverSourceSHA256','candidateStageHeaderSHA256',
              'harnessSHA256','guestVMProfile','codeBandObserverQualificationSHA256'):
        assert after[k]==before[k],k
    assert after['harnessUnchanged'] and after['originalEntryRestarted'] and not after['guestCheckpointRestored']
    assert after['originalGuestInstructionsSkipped']==0 and not after['originalGamePatched'] and after['liveByteGuardsRequired']
    assert b['nativeInstructions']>a['nativeInstructions'] and len(b['apiTrace'])>=26666
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    tail=records(a,b,manifest)
    old,new=a['apiTrace'][26665],b['apiTrace'][26665]
    assert old['handled']==0 and new['handled']==1
    for k in ('call','ip','library','function','target','nameSource','nativeLookupCall','nativeModule','stackPointer',
              'lastErrorBefore','lastErrorAfter','lastErrorBeforeReadable','lastErrorAfterReadable','outputBefore'):
        assert old[k]==new[k],k
    assert new['arguments'][:2]==old['arguments'][:2]==['0x141fcc138','0x3e8']
    assert new['raxAfter']=='0x1' and new['lastErrorAfter']==0
    assert new['outputAfter']==dict(address='0x141fcc138',bytes=40,readable=True,hex='ff'*12+'00'*28)
    for slot in new['stackArgumentSlots']:
        assert slot['readable'] and not slot['overflow'] and int(slot['address'],16)==int(new['stackPointer'],16)+8*slot['position']
    assert [s['position'] for s in new['stackArgumentSlots']]==[5,6]
    # The earlier comparator expects its old runtime metadata. Supply that
    # declared metadata view only, after binding the actual candidate source,
    # its independent tests and this formerly failed call above. Raw state,
    # API records, commands and observations remain the actual new execution.
    view=dict(before,startedUTC=after['startedUTC'],finishedUTC=after['finishedUTC'],result=b,commands=after['commands'])
    inherited=parent.compare(inputs['parent'],view,manifest,source)
    return dict(all26665SuccessfulPriorAPIRecordsCompared=True,earlier26388Comparison=inherited,
        next277SignatureComparison=tail,former65thStopHandledWithRealObjectBytes=True,
        priorFailedRecordNotComparedAsUnchanged=True,privateRuntimeSourceMetadataViewDisclosed=True,
        actualCompiledRuntimeChanged=[WIN32],rawGuestStateOrAPIRecordsChanged=False,
        wholeProgramWindowsOracle=False,gameFrameProduced=False)
