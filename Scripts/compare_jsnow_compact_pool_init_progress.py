"""Bind compact-pool coverage and compare the reached two spin-lock creations."""
import check_jsnow_constructor_batch_model as core
import compare_jsnow_record_init_progress as parent

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
CAPTURE=BASE/'gta-record-init-startup-v1'
FOLDER=BASE/'gta-compact-pool-init-code-v1'


def tail_records(left,right,manifest):
    assert len(left)==len(right)==2
    expected_after=('ff'*12)+('00'*28)
    for records in (left,right):
        for index,c in enumerate(records):
            assert c['call']==25794+index and c['function']=='InitializeCriticalSectionAndSpinCount'
            assert c['library']=='kernel32.dll' and c['nameSource']=='import' and c['handled']==1
            op=manifest['operations'][str(int(c['ip'],16)-0x140000000)]
            assert op['bytes']==op['guardExpectedBytes']
            assert manifest['imports'][str(op['importSlot'])]['name']==c['function']
            assert c['arguments'][:2]==[('0x141f7f158','0x141f8d5d0')[index],'0x3e8']
            assert c['raxAfter']=='0x1'
            assert c['lastErrorBeforeReadable'] and c['lastErrorAfterReadable'] and c['lastErrorBefore']==c['lastErrorAfter']==0
            for key in ('outputBefore','outputAfter'):
                w=c[key];assert w['address']==c['arguments'][0] and w['readable'] and w['bytes']==40
                assert w['hex']==('00'*40 if key=='outputBefore' else expected_after)
            assert [s['position'] for s in c['stackArgumentSlots']]==[5,6]
            for s in c['stackArgumentSlots']:
                assert s['readable'] and not s['overflow'] and int(s['address'],16)==int(c['stackPointer'],16)+8*s['position']
    for a,b in zip(left,right):
        assert set(a)==set(b)
        for k in set(a)-{'arguments','stackArgumentSlots','raxBefore'}:assert a[k]==b[k],(a['call'],k)
    return dict(recordsCompared=2,requiredArgumentsCompared=2,returnedObjectBytesCompared=40,
        retainedSingleProcessorCriticalSectionModel=True,unusedRegistersAndStackValuesNotAPIInputs=True)


def load_inputs():
    before=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,before)
    assert before['status']=='ORIGINAL_GTA_RECORD_INIT_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert before['comparison']['all25793PriorAPIRecordsCompared']
    recipe=read(FOLDER/'receipt.json');core.verify_files(FOLDER,recipe)
    qp=BASE/'compact-pool-init-qualified-v1/receipt.json';q=read(qp);core.verify_files(qp.parent,q)
    assert q['status']=='MATCHED_COMPACT_POOL_CODE_AND_CLOSED_INDEX_LOOP_WITH_GUARDS_QUALIFIED_NOT_GAMEPLAY'
    assert q['preparationReceiptSHA256']==sha(FOLDER/'receipt.json') and len(q['alteredEvidenceRejected'])==10
    assert len(q['functionalChecks'])==len(q['checks'])==2
    manifest=read(FOLDER/'prepared/manifest.json');old=read(BASE/'gta-record-init-code-v1/prepared/manifest.json')
    for key in ('sourceSHA256','binaryAssets','offlineCompilerExtension'):assert manifest[key]==old[key]
    assert before['manifestSHA256']==sha(BASE/'gta-record-init-code-v1/prepared/manifest.json')
    tail_records(before['result']['apiTrace'][25793:25795],before['result']['apiTrace'][25793:25795],old)
    tp=BASE/'compact-pool-api-tail-qualified-v1/receipt.json';t=read(tp);core.verify_files(tp.parent,t)
    assert t['status']=='COMPACT_POOL_PREFIX_TWO_SPIN_CREATIONS_QUALIFIED_NOT_GAMEPLAY'
    assert t['captureReceiptSHA256']==sha(CAPTURE/'receipt.json') and len(t['alteredEvidenceRejected'])==10
    return dict(before=before,beforeSHA256=sha(CAPTURE/'receipt.json'),manifest=manifest,oldManifest=old,
        recipe=recipe,recipeSHA256=sha(FOLDER/'receipt.json'),manifestSHA256=sha(FOLDER/'prepared/manifest.json'),
        qualification=q,qualificationSHA256=sha(qp),proof=q['proof'],apiTailQualificationSHA256=sha(tp),
        reconciliationSHA256=sha(CAPTURE/'receipt.json'),parent=parent.load_inputs())


def compare(inputs,after,manifest,source):
    before=inputs['before'];a,b=before['result'],after['result']
    assert manifest==inputs['manifest'] and after['preparedReceiptSHA256']==inputs['recipeSHA256']
    assert after['manifestSHA256']==inputs['manifestSHA256'] and after['previousStartupReceiptSHA256']==inputs['beforeSHA256']
    assert after['compactPoolInitQualificationSHA256']==inputs['qualificationSHA256']
    assert after['compactPoolInitPreparationProof']==inputs['proof']
    assert after['apiTailQualificationSHA256']==inputs['apiTailQualificationSHA256']
    assert after['onlyMissingPlaceholderReplaced']==inputs['recipe']['replacedLiveCoverageStops']
    assert after['runtimeCSourcesUnchanged'] is True and after['activeRuntimeChanged'] is False
    for k in ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions','ownerCPUProfile',
              'localInputBinding','compiledRuntimeSourceSHA256','compiledObserverSourceSHA256','candidateStageHeaderSHA256','harnessSHA256','guestVMProfile'):
        assert after[k]==before[k],k
    assert source==(CAPTURE/'OwnedStartupConsumer.c').read_text() and after['harnessUnchanged']
    assert after['originalGuestInstructionsSkipped']==0 and not after['guestCheckpointRestored'] and after['originalEntryRestarted']
    assert not after['originalGamePatched'] and after['liveByteGuardsRequired']
    assert b['nativeInstructions']>=a['nativeInstructions'] and len(b['apiTrace'])>=25795
    two=tail_records(a['apiTrace'][25793:25795],b['apiTrace'][25793:25795],inputs['oldManifest'])
    view=dict(before,startedUTC=after['startedUTC'],finishedUTC=after['finishedUTC'],result=b,commands=after['commands'])
    inherited=parent.compare(inputs['parent'],view,inputs['parent']['manifest'],source)
    return dict(all25795PriorAPIRecordsCompared=True,earlier25793Comparison=inherited,nextTwoSignatureComparison=two,
        newPreparationProof=inputs['proof'],priorPreparationMetadataViewDisclosed=True,
        rawGuestStateOrAPIRecordsChanged=False,wholeProgramWindowsOracle=False,gameFrameProduced=False)
