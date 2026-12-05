"""Compare the original object-reset continuation with the sealed vector run."""
from pathlib import Path
import check_jsnow_constructor_batch_model as core
import compare_jsnow_unpack_high_progress as parent
import check_jsnow_object_reset as coverage
from check_jsnow_object_reset_api_tail import records

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
CAPTURE = BASE/'gta-unpack-high-startup-v1'
FOLDER = coverage.FOLDER
WIN32 = parent.WIN32


def load_inputs():
    before=read(CAPTURE/'receipt.json'); core.verify_files(CAPTURE,before)
    assert before['status']=='ORIGINAL_GTA_UNPACK_HIGH_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert before['comparison']['all26982PriorAPIRecordsCompared']
    assert before['result']['resumeAddress']=='0x140433110' and before['result']['status']==10
    assert len(before['result']['apiTrace'])==27027 and all(c['handled'] for c in before['result']['apiTrace'])
    assert before['result']==read(CAPTURE/'reentry.stdout')
    m=coverage.load_model(); proof=coverage.model(m)
    qp=BASE/'object-reset-qualified-v2/receipt.json';q=read(qp);core.verify_files(qp.parent,q)
    assert q['status']=='MATCHED_OBJECT_RESET_CLOSED_BRANCH_AND_HANDOFF_WITH_GUARDS_QUALIFIED_NOT_GAMEPLAY'
    assert q['preparationReceiptSHA256']==sha(FOLDER/'receipt.json') and q['proof']==proof
    assert len(q['alteredEvidenceRejected'])==10 and len(q['functionalChecks'])==2
    assert all(c['positiveIntelClosedBranchCases']==128 and c['boundedNestedHandoffCases']==32 for c in q['functionalChecks'])
    tp=BASE/'object-reset-api-tail-qualified-v1/receipt.json';tail=read(tp);core.verify_files(tp.parent,tail)
    assert tail['status']=='OBJECT_RESET_PREFIX_45_SUCCESSFUL_RECORDS_QUALIFIED_NOT_GAMEPLAY'
    assert tail['captureReceiptSHA256']==sha(CAPTURE/'receipt.json') and len(tail['alteredEvidenceRejected'])==12
    assert tail['successfulPriorRecords']==27027
    inherited=parent.load_inputs()
    assert before['compiledRuntimeSourceSHA256']==inherited['before']['compiledRuntimeSourceSHA256']
    return dict(before=before,beforeSHA256=sha(CAPTURE/'receipt.json'),parent=inherited,
                recipe=m['recipe'],recipeSHA256=sha(FOLDER/'receipt.json'),manifest=m['new'],
                manifestSHA256=sha(FOLDER/'prepared/manifest.json'),qualification=q,qualificationSHA256=sha(qp),
                apiTailQualificationSHA256=sha(tp),proof=proof)


def compare(inputs,after,manifest,source):
    before=inputs['before']; a,b=before['result'],after['result']
    assert manifest==inputs['manifest'] and source==(CAPTURE/'OwnedStartupConsumer.c').read_text()
    assert after['previousStartupReceiptSHA256']==inputs['beforeSHA256']
    for key,want in (('preparedReceiptSHA256',inputs['recipeSHA256']),('manifestSHA256',inputs['manifestSHA256']),
                     ('objectResetPreparationQualificationSHA256',inputs['qualificationSHA256']),
                     ('apiTailQualificationSHA256',inputs['apiTailQualificationSHA256'])):
        assert after[key]==want,key
    for key in ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions',
                'ownerCPUProfile','localInputBinding','compiledRuntimeSourceSHA256','compiledObserverSourceSHA256',
                'candidateStageHeaderSHA256','harnessSHA256','guestVMProfile','codeBandObserverQualificationSHA256'):
        assert after[key]==before[key],key
    assert after['runtimeCSourcesUnchanged'] and not after['compiledRuntimeChanged']
    assert not after['activeRuntimeChanged'] and after['onlyRuntimeSourcesChanged']==[]
    assert after['originalEntryRestarted'] and after['originalGuestInstructionsSkipped']==0
    assert not after['guestCheckpointRestored'] and not after['originalGamePatched'] and after['liveByteGuardsRequired']
    assert after['onlyNewEntryRootsAdded']==[] and not after['capturedCodeWindowsUnchanged']
    assert after['replacedLiveCoverageStops']==inputs['recipe']['replacedLiveCoverageStops'] and after['replacedUnsupportedInstructions']==[]
    assert after['onlyNewOperationRVAs']==inputs['recipe']['onlyNewOperationRVAs']
    assert after['backendCompiledSeparatelyWithoutLTO'] and not after['hostBackendLinkModeChanged']
    assert after['backendObjectQualificationSHA256']==before['backendObjectQualificationSHA256']
    assert b['nativeInstructions']>a['nativeInstructions'] and len(b['apiTrace'])>=27027
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    oldcmd=next(c for c in before['commands'] if Path(c[0]).name=='caffeinate')
    command=next(c for c in after['commands'] if Path(c[0]).name=='caffeinate')
    assert command[:2]==oldcmd[:2] and command[3:]==oldcmd[3:]
    tail=records(a,b,manifest)
    # The new preparation and unchanged runtime are bound above. Older
    # comparators retain their historical metadata contracts in this explicit
    # view, while receiving actual new state, API records, commands and times.
    view=dict(before,startedUTC=after['startedUTC'],finishedUTC=after['finishedUTC'],
              result=b,commands=after['commands'],backendObjectPath=after['backendObjectPath'],
              backendObjectSHA256=after['backendObjectSHA256'])
    inherited=parent.compare(inputs['parent'],view,inputs['parent']['manifest'],source)
    return dict(all27027PriorAPIRecordsCompared=True,earlier26982Comparison=inherited,
                next45SignatureComparison=tail,preparationProof=inputs['proof'],
                preparationMetadataViewDisclosed=True,rawGuestStateOrAPIRecordsChanged=False,
                runtimeUnchangedFromRegistryRun=True,wholeProgramWindowsOracle=False,gameFrameProduced=False)
