#!/usr/bin/env python3
"""Inspect original-entry GTA after exact qualified F3 C3 support."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from compare_jsnow_stack_text_startup import compare_prefix

ROOT=Path(__file__).resolve().parents[1]


def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def analyze(before,after,manifest):
    assert before['status'] in {'LOCAL_GTA_WIDE_CONVERSION_BOUNDARY_PASSED_NOT_GAMEPLAY','LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY'}
    assert after['status']=='INCOMPLETE' and after['stage']=='reentry'
    assert after['failure']=='AssertionError: '
    assert after['result']['apiTraceTruncated'] and len(after['result']['apiTrace'])==128
    assert after['gameSHA256']==before['gameSHA256']==manifest['inputSHA256']
    assert after['originalEntryRestarted'] and not after['guestCheckpointRestored']
    assert after['originalGuestInstructionsSkipped']==0 and not after['originalGamePatched']
    assert after['liveByteGuardsRequired'] and manifest['preparedInstructionGuardVersion']==2
    assert not manifest['runtimeCodeGeneration']
    for name in ['ownerRawCommandLine','ownerSelectedExtraArguments','ownerEnvironment','ownerEnvironmentUTF16Hex','ownerAnsiCodePage']:
        assert before[name]==after[name]
    for name,value in [('instructionCeiling',18000000000),('nativeWallSeconds',1485),('processDeadlineSeconds',1500)]:
        assert before[name]==after[name]==value
    a,b=before['result'],after['result']
    assert not b['interpreterInstructions'] and b['apiTraceTruncated'] and not b['observationWallLimitReached']
    original_capture=a['finalCodeObservation']['imageProbes'][-1]
    entry=manifest['operations'][str(int(original_capture['address'],16)-0x140000000)]
    assert original_capture['readable'] and original_capture['bytes']==32
    assert entry['guardExpectedBytes']==original_capture['hex'][:2*entry['length']]
    assert entry.get('control')!='unsupported'
    prefix=compare_prefix(before,after,manifest)
    assert b['nativeInstructions']>a['nativeInstructions'] and b['resumeAddress']!=a['resumeAddress']
    new_calls=b['apiTrace'][len(a['apiTrace']):]
    assert after.get('newBackendRecords',new_calls)==new_calls
    assert after.get('nativeBudgetDelta',b['nativeInstructions']-a['nativeInstructions'])==b['nativeInstructions']-a['nativeInstructions']
    assert after.get('apiDispatchDelta',b['apiCalls']-a['apiCalls'])==b['apiCalls']-a['apiCalls']
    if b['missingFunction']:
        assert b['status']==9
        declined=[call for call in new_calls if call['target']==b['stopTarget']]
        if declined:
            last=declined[-1]
            assert last['handled']==0 and last['function']==b['missingFunction']
            assert last['library']==b['missingLibrary']
        else:
            # An unaccepted route never invokes the observing backend. Verify
            # its actual static call/IAT metadata; don't invent an API record.
            rva=int(b['resumeAddress'],16)-0x140000000;operation=manifest['operations'][str(rva)]
            assert operation['bytes'].startswith('ff15') and operation['ripRelative']
            entry=manifest['imports'][str(rva+operation['length']+operation['displacement'])]
            assert entry['name']==b['missingFunction'] and entry['library']==b['missingLibrary']
            assert int(b['stopTarget'],16)==0x7fff00000000+entry['function']
    final=b['finalCodeObservation'];assert final['ip']==b['resumeAddress']
    assert a['resumeAddress']=='0x14180b864' and a['status']==9 and not a['missingFunction']
    op=manifest['operations'][str(0x180b864)]
    assert op['bytes']==op['guardExpectedBytes']=='f3c3' and op['length']==2
    assert op['control']=='return' and op['allowed'] and op['successors']==[]
    assert a['finalCodeObservation']['imageProbes'][-1]['hex'].startswith('f3c3')
    assert b['status']==10 and b['resumeAddress']==b['stopTarget']=='0x14181b830'
    assert b['finalCodeObservation']['imageProbes'][-1]['hex']=='4c8bdc49895b0849897310574883ec504c8b1531087701418bd9498bf84c3315'
    assert b['apiCalls']==133 and len(new_calls)==3
    return dict(actualReachedRepeatReturnPassed=True,
        noNewCodeWindow=True,onlyExactInstructionSemanticsChanged=True,
        status='ACTUAL_ORIGINAL_GTA_RETURN_PROGRESS_WITH_TRACE_GAP_NOT_GAMEPLAY',
        apiTraceComplete=False,unrecordedBackendInvocationsPresent=True,
        exactUnrecordedBackendCountEstablished=False,rawReceiptIncompletePreserved=True,
        **prefix,actualNewBackendRecords=new_calls,nativeBudgetDelta=b['nativeInstructions']-a['nativeInstructions'],apiDispatchDelta=b['apiCalls']-a['apiCalls'],
        finalStatus=b['status'],nextAddress=b['resumeAddress'],nextTarget=b['stopTarget'],nextMissingFunction=b['missingFunction'],
        finalRepresentativeState=b['sliceSamples'][-1],finalCodeObservation=final,
        originalEntryRestarted=True,originalInstructionsSkipped=0,liveByteGuardsRetained=True,
        completeFinalStateEquivalenceProven=False,independentWindowsGameOracle=False,
        rawRegisterCandidatesNotAllActualParameters=True,startupComplete=False,graphicsInitialized=False,
        gameplayQualified=False,phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['before','capture','prepared','output']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();before=read(args.before);after=read(args.capture)
    assert after['previousStartupReceiptSHA256']==sha(args.before)
    for path,record in [(args.before,before),(args.capture,after)]:
        for name,digest in record['artifactSHA256'].items():assert sha(path.parent/name)==digest,name
    for name,digest in after['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    assert read(args.capture.parent/'reentry.stdout')==after['result']
    manifest_path=args.prepared/'prepared/manifest.json';recipe=read(args.prepared/'receipt.json')
    assert recipe['executionWindowsUnchanged']
    assert recipe['intentionalChangedCompilerSources']==['jsnow/Compiler/PreparePE.py']
    qualification_path=Path(recipe['instructionQualificationPath'])
    assert sha(qualification_path)==recipe['instructionQualificationSHA256']
    assert read(qualification_path)['status']=='EXACT_REPEAT_NEAR_RETURN_QUALIFIED_NOT_GAMEPLAY'
    assert sha(args.prepared/'receipt.json')==after['preparedReceiptSHA256']
    assert sha(manifest_path)==after['manifestSHA256']==recipe['manifestSHA256']
    for name,digest in recipe['artifactSHA256'].items():assert sha(args.prepared/name)==digest,name
    assert sha(after['localInputBinding']['files'][0]['localPreparationFile'])==after['gameSHA256']
    manifest=read(manifest_path);report=analyze(before,after,manifest);rejected=[]
    for name in ['skippedInstructions','changedGuard','changedPrefix','changedLimit','changedDelta']:
        changed=copy.deepcopy(after);view=copy.deepcopy(manifest)
        if name=='skippedInstructions':changed['originalGuestInstructionsSkipped']=1
        elif name=='changedGuard':
            rva=str(int(before['result']['resumeAddress'],16)-0x140000000)
            view['operations'][rva]['guardExpectedBytes']='00'
        elif name=='changedPrefix':changed['result']['apiTrace'][0]['raxAfter']='0xbad'
        elif name=='changedLimit':changed['nativeWallSeconds']=1500
        else:changed['nativeBudgetDelta']=after['result']['nativeInstructions']-before['result']['nativeInstructions']+1
        try:analyze(before,changed,view)
        except AssertionError:rejected.append(name)
        else:raise AssertionError('Altered evidence accepted: '+name)
    files=[Path(__file__),ROOT/'Scripts/replay_jsnow_startup_window.py',
        ROOT/'Scripts/analyze_jsnow_spin_transition.py',ROOT/'Scripts/analyze_jsnow_callback_transition.py',ROOT/'Scripts/compare_jsnow_stack_text_startup.py']
    report.update(beforeReceiptSHA256=sha(args.before),captureReceiptSHA256=sha(args.capture),
        manifestSHA256=sha(manifest_path),preparationReceiptSHA256=sha(args.prepared/'receipt.json'),
        sourceSHA256={str(path.relative_to(ROOT)):sha(path)for path in files},changedEvidenceRejected=rejected,
        instructionQualificationSHA256=sha(qualification_path),
        staticUnsupportedStopsRetained=manifest['unsupportedInstructions'],
        nativeElapsedSeconds=after['reentryElapsedSeconds'],rawEvidenceModified=False)
    with args.output.open('x')as stream:stream.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ['status','nativeBudgetDelta','apiDispatchDelta','nextAddress','nextMissingFunction','changedEvidenceRejected']}))


if __name__=='__main__':main()
