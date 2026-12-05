#!/usr/bin/env python3
"""Verify an original initializer continuation, retaining raw reporting failures.

The frozen old replay comparator does not yet understand the ten newly reached
opaque EncodePointer outputs. A separate qualified comparator may verify their
process-specific relationship; raw execution/report files are never rewritten.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from compare_jsnow_pointer_encoding import compare_prefix

ROOT=Path(__file__).resolve().parents[1]
REPORTING_FAILURE="AssertionError: (203, {'raxAfter'})"


def read(path):return json.loads(Path(path).read_bytes())
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def analyze(before,after,manifest):
    assert before['status']=='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY' and not before.get('failure')
    failure=after.get('failure')
    if failure:
        assert after['status']=='INCOMPLETE' and after['stage']=='reentry' and failure==REPORTING_FAILURE
    else:
        assert after['status']=='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY' and after['stage']=='complete'
    for name in ['gameSHA256','ownerPrimaryModulePath','ownerRawCommandLine','ownerEnvironment','ownerEnvironmentUTF16Hex',
                 'ownerAnsiCodePage','explicitOwnerNlsProfile','instructionCeiling','nativeWallSeconds',
                 'processDeadlineSeconds','targetFollowupInstructions']:
        assert before[name]==after[name],name
    assert before['ownerHeapWordReads'] and after['ownerHeapWordReads'] and not after['boundedReadPolicyChangedExplicitly']
    assert after['runtimeCSourcesUnchanged'] and after['originalEntryRestarted']
    assert not after['originalGuestInstructionsSkipped'] and not after['guestCheckpointRestored'] and not after['originalGamePatched']
    assert after['liveByteGuardsRequired'] and manifest['preparedInstructionGuardVersion']==2 and not manifest['runtimeCodeGeneration']
    assert not after['compilerDiscoveryChangedExplicitly'] and after['executionEntryRootsChangedExplicitly']
    old,new=before['result'],after['result']
    assert old['status']==6
    assert not new['observationWallLimitReached'] and not new['apiTraceTruncated'] and not new['interpreterInstructions']
    assert old['nativeInstructions']<new['nativeInstructions']<=before['instructionCeiling']
    assert new['apiCalls']>=old['apiCalls']
    assert (old['status'],old['resumeAddress'],old['stopTarget'])!=(new['status'],new['resumeAddress'],new['stopTarget'])
    comparison=compare_prefix(before,after,manifest)
    assert comparison['backendPrefixRecordsCompared']==len(old['apiTrace'])==212
    assert len(comparison['additionalOpaqueEncodingFields'])==10
    final=new['sliceSamples'][-1]
    assert final['instructions']==new['nativeInstructions'] and final['ip']==new['resumeAddress'] and len(final['registers'])==16
    if new['status']==10:
        actual=new['finalCodeObservation']['imageProbes'][-1]
        assert actual['readable'] and actual['bytes']==32 and actual['address']==new['resumeAddress']
        assert len(bytes.fromhex(actual['hex']))==32
    return dict(status='ACTUAL_GTA_REACHED_CONTEXT_PROGRESS_VERIFIED_NOT_GAMEPLAY',prefixComparison=comparison,
        nativeBudgetDelta=new['nativeInstructions']-old['nativeInstructions'],apiDispatchDelta=new['apiCalls']-old['apiCalls'],
        nextStatus=new['status'],nextAddress=new['resumeAddress'],nextTarget=new['stopTarget'],nextMissingFunction=new['missingFunction'],
        finalRepresentativeState=final,finalCodeObservation=new.get('finalCodeObservation'),
        newBackendRecords=new['apiTrace'][len(old['apiTrace']):],actualPriorCodeBoundaryPassed=True,
        actualPriorControlBoundaryChanged=True,allFiveInitializerCallbacksCompleted=False,
        rawReplayReportingFailurePreserved=bool(failure),rawReplayReportingFailure=failure,
        rawNativeEvidenceVerified=True,rawEvidenceModified=False,executionRerunForReporting=False,
        comparisonIsIndependentWindowsOracle=False,instructionCeilingIncreased=False,
        startupComplete=False,graphicsInitialized=False,gameplayQualified=False,phoneUsed=False,
        fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('before','capture','prepared','checks','root-checks','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();before,after,checks,roots=map(read,[a.before,a.capture,a.checks,a.root_checks])
    assert after['previousStartupReceiptSHA256']==sha(a.before)
    assert checks['status']=='OPAQUE_PROCESS_POINTER_OUTPUT_COMPARISON_QUALIFIED_WITH_STRICT_OTHER_FIELDS_NOT_GAMEPLAY'
    assert checks['captureReceiptSHA256']==sha(a.before) and len(checks['controls'])==10
    assert roots['status']=='EXPLICIT_GUARDED_INDIRECT_PREPARATION_ROOTS_QUALIFIED_DEFAULT_GRAPH_AND_RUNTIME_UNCHANGED_NOT_GAMEPLAY'
    assert len(roots['checks'])==10 and after['compilerChangeChecksSHA256']==sha(a.root_checks)
    for folder,record in [(a.before.parent,before),(a.capture.parent,after),(a.root_checks.parent,roots),(a.checks.parent,checks)]:
        for name,digest in record.get('artifactSHA256',{}).items():assert sha(folder/name)==digest,name
        for name,digest in record['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    for name in ('jsnow/Windows/PreparedWin32.c','jsnow/Windows/PreparedPE.c','jsnow/Compiler/PreparePE.py'):
        assert before['sourceSHA256'][name]==after['sourceSHA256'][name]==sha(ROOT/name),name
    for name,digest in after['sourceSHA256'].items():assert sha(a.capture.parent/'sources'/name)==digest,name
    assert read(a.capture.parent/'reentry.stdout')==after['result']
    recipe=read(a.prepared/'receipt.json');manifest=read(a.prepared/'prepared/manifest.json')
    assert sha(a.prepared/'receipt.json')==after['preparedReceiptSHA256']
    assert recipe['captureReceiptSHA256']==sha(a.before) and recipe['previousPreparationReceiptSHA256']==before['preparedReceiptSHA256']
    assert recipe['manifestSHA256']==after['manifestSHA256']==sha(a.prepared/'prepared/manifest.json')
    for name,digest in recipe['artifactSHA256'].items():assert sha(a.prepared/name)==digest,name
    assert recipe['originalBinaryAssetsUnchanged'] and recipe['priorOutsideWindowInstructionSemanticsIdentical']
    assert recipe['priorOtherInstructionSemanticsIdentical']
    assert len(recipe['previousWindowTailStopsResolved'])==1
    tail=recipe['previousWindowTailStopsResolved'][0]
    assert tail['priorTruncatedBytes']=='4c8b' and tail['completeCandidateBytes']=='4c8bd2' and tail['liveGuardRequired']
    assert recipe['actualCapturedBytes']==0 and recipe['actualCallerBytes']==32 and recipe['actualTargetRegister']==1
    assert not recipe['otherTableEntriesNewlyCapturedFromGuest'] and len(recipe['originalFileTableTargets'])==5
    assert len(recipe['tableCandidateEvidenceControls'])==6 and not recipe['unpreparedTableTargets']
    assert manifest['executionEntryRoots']==recipe['executionEntryRoots']==after['executionEntryRoots']
    assert any(0x140000000+root['rva']==int(before['result']['stopTarget'],16) for root in manifest['executionEntryRoots'])
    code=before['result']['finalCodeObservation']['imageProbes'][-1]
    assert code['readable'] and code['address']==before['result']['resumeAddress'] and code['bytes']==32
    caller=manifest['operations'][str(recipe['actualCallerRVA'])]
    assert caller['control']=='indirect-call' and caller['registerOperand'] and caller['rm']==1
    assert caller['guardExpectedBytes']==bytes.fromhex(code['hex'])[:caller['length']].hex()=='ffd1'
    assert sha(after['localInputBinding']['files'][0]['localPreparationFile'])==manifest['inputSHA256']==after['gameSHA256']
    report=analyze(before,after,manifest);rejected=[]
    for label in ('changedPolicy','changedOpaqueResult','changedLimit','changedExecuteGuard','noProgress','changedReportingFailure'):
        raw,code=copy.deepcopy(after),copy.deepcopy(manifest)
        if label=='changedPolicy':raw['ownerHeapWordReads']=False
        elif label=='changedOpaqueResult':raw['result']['apiTrace'][202]['raxAfter']='0x0'
        elif label=='changedLimit':raw['instructionCeiling']+=1
        elif label=='changedExecuteGuard':code['preparedInstructionGuardVersion']=1
        elif label=='noProgress':raw['result']['nativeInstructions']=before['result']['nativeInstructions']
        else:raw['status']='INCOMPLETE';raw['failure']='Other failure';raw['stage']='reentry'
        try:analyze(before,raw,code)
        except AssertionError:rejected.append(label)
        else:raise AssertionError('Invalid initializer evidence admitted '+label)
    report.update(beforeReceiptSHA256=sha(a.before),captureReceiptSHA256=sha(a.capture),
        checksReceiptSHA256=sha(a.checks),rootChecksReceiptSHA256=sha(a.root_checks),manifestSHA256=after['manifestSHA256'],
        changedEvidenceRejected=rejected,nativeElapsedSeconds=after['reentryElapsedSeconds'],
        sourceSHA256={name:sha(ROOT/name) for name in ['Scripts/inspect_jsnow_initializer_progress.py',
            *checks['sourceSHA256']]})
    with a.output.open('x') as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps({key:report[key] for key in ('status','nativeBudgetDelta','apiDispatchDelta','nextStatus','nextAddress','nextTarget','nextMissingFunction')}))


if __name__=='__main__':main()
