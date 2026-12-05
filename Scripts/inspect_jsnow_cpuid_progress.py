#!/usr/bin/env python3
"""Verify the bounded original CPU-query continuation; retain raw report errors."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from compare_jsnow_cpu_profile_memory import compare_prefix
from compare_jsnow_cpu_profile import system_info

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(path):return json.loads(path.read_bytes())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def analyze(before,after,manifest,profile):
    assert after['ownerCPUProfile']==profile and after['cpuProfileChangedExplicitly']
    for name in ('ownerHeapWordReads','ownerPrimaryModulePath','ownerRawCommandLine','ownerSelectedExtraArguments',
                 'ownerEnvironment','ownerEnvironmentUTF16Hex','ownerAnsiCodePage','explicitOwnerNlsProfile',
                 'instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions'):
        assert before[name]==after[name],name
    assert not after['boundedReadPolicyChangedExplicitly'] and after['originalEntryRestarted']
    assert not after['originalGuestInstructionsSkipped'] and not after['guestCheckpointRestored'] and not after['originalGamePatched']
    assert after['liveByteGuardsRequired'] and after['windowsAndRootsUnchanged']
    assert manifest['preparedInstructionGuardVersion']==2 and not manifest['runtimeCodeGeneration']
    if after.get('failure'):
        assert after['status']=='INCOMPLETE' and after['stage']=='reentry'
        assert after['failure'] in ('AssertionError: ',"KeyError: 'finishedUTC'")
    else:
        assert after['status']=='LOCAL_GTA_CPUID_STARTUP_OBSERVED_NOT_GAMEPLAY' and after['stage']=='complete'
    old,new=before['result'],after['result']
    assert old['resumeAddress']=='0x141809c9f' and old['status']==9
    assert not new['observationWallLimitReached'] and not new['apiTraceTruncated'] and not new['interpreterInstructions']
    assert old['nativeInstructions']<new['nativeInstructions']<=before['instructionCeiling']
    assert new['resumeAddress']!=old['resumeAddress']
    # Two later captured48-byte regions retain the identity tail but already
    # have a zero architecture word in BOTH runs. They are not claimed to be
    # intact API structures or to have a proven original-writer lifetime.
    # Check every recorded byte against this exact bounded variant before
    # conditioning the four independently known CPU identity bytes.
    left,right=copy.deepcopy(before),copy.deepcopy(after);residues=[]
    for i,units in ((8,562499584),(9,1124999168)):
        locations=[]
        for record,expected in ((left,system_info(None)),(right,system_info(profile))):
            sample=record['result']['sliceSamples'][i];assert sample['instructions']==units
            memory=sample['stackMemory'];assert memory['readable']
            data=bytes.fromhex(memory['hex']);assert len(data)==memory['bytes']
            start=0x7000fd80-int(memory['address'],16)
            assert 0<=start<=len(data)-48 and data[start:start+48]==b'\x00\x00'+expected[2:]
            locations.append((memory,data,start))
        old_copy,new_copy=locations;assert old_copy[2]==new_copy[2]
        data=bytearray(new_copy[1]);data[new_copy[2]+44:new_copy[2]+48]=old_copy[1][old_copy[2]+44:old_copy[2]+48]
        new_copy[0]['hex']=data.hex()
        residues.append(dict(sample=i,instructions=units,guestAddress='0x7000fd80',
            complete48ByteObservedVariantChecked=True,architectureWordZeroInBoth=True,
            intactApiRecordLifetimeAssumed=False,originalWriterOfZeroWordEstablished=False))
    comparison=compare_prefix(left,right,manifest,profile)
    comparison['declaredCpuIdentityResidueProofs']=residues
    assert comparison['backendPrefixRecordsCompared']==215 and len(comparison['declaredCpuIdentitySnapshotProofs'])==8
    return dict(status='ORIGINAL_GTA_CPU_QUERY_CONTINUATION_VERIFIED_WITH_DECLARED_MODEL_CHANGE_NOT_GAMEPLAY',
        prefixComparison=comparison,nativeBudgetDelta=new['nativeInstructions']-old['nativeInstructions'],
        apiDispatchDelta=new['apiCalls']-old['apiCalls'],nextStatus=new['status'],nextAddress=new['resumeAddress'],
        nextTarget=new['stopTarget'],nextMissingFunction=new['missingFunction'],
        finalRepresentativeState=new['sliceSamples'][-1],finalCodeObservation=new.get('finalCodeObservation'),
        newBackendRecords=new['apiTrace'][215:],rawReportingFailureRetained=after.get('failure'),
        rawEvidenceModified=False,nativeExecutionRerunForReporting=False,
        allCpuInstructionFamiliesImplemented=False,phoneCpuProfileQualified=False,windowsBehaviorOracle=False,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    previous=BASE/'gta-initializer-register-startup-v1/receipt.json';before=read(previous);after=read(a.capture)
    checks_path=BASE/'cpuid-v2/receipt.json';checks=read(checks_path)
    qualified_path=BASE/'cpu-profile-memory-comparison-v1/receipt.json';qualified=read(qualified_path)
    assert checks['status']=='BOUNDED_CPUID_AND_EXPLICIT_MAC_REFERENCE_PROFILE_QUALIFIED_NOT_COMPLETE_ISA_OR_GAMEPLAY'
    assert qualified['status']=='EXACT_COMPLETE_CPU_IDENTITY_STACK_COPIES_QUALIFIED_OTHER_MEMORY_STRICT_NOT_GAMEPLAY'
    assert len(qualified['controls'])==11 and qualified['checksReceiptSHA256']==after['checksReceiptSHA256']==sha(checks_path)
    assert checks['captureReceiptSHA256']==qualified['captureReceiptSHA256']==after['previousStartupReceiptSHA256']==sha(previous)
    for directory,receipt in ((a.capture.parent,after),(checks_path.parent,checks)):
        for name,digest in receipt['artifactSHA256'].items():assert sha(directory/name)==digest,name
    for receipt in (after,checks,qualified):
        for name,digest in receipt['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    assert read(a.capture.parent/'reentry.stdout')==after['result']
    prepared=BASE/'gta-cpuid-code-v1';recipe=read(prepared/'receipt.json');manifest=read(prepared/'prepared/manifest.json')
    assert after['preparedReceiptSHA256']==sha(prepared/'receipt.json')
    assert recipe['manifestSHA256']==after['manifestSHA256']==qualified['manifestSHA256']==sha(prepared/'prepared/manifest.json')
    assert after['gameSHA256']==before['gameSHA256']==manifest['inputSHA256']
    assert sha(Path(before['localInputBinding']['files'][0]['localPreparationFile']))==manifest['inputSHA256']
    for name,digest in recipe['artifactSHA256'].items():assert sha(prepared/name)==digest,name
    for path,digest in {**after['reusedTranslationObjectsSHA256'],**after['builtTranslationObjectsSHA256']}.items():assert sha(Path(path))==digest,path
    assert recipe['priorOtherOperationsIdentical'] and recipe['windowsAndRootsUnchanged'] and after['reusedObjectsCPUABIUnchanged']
    assert after['optimizedFunctionChecks']==before['optimizedFunctionChecks'] and after['optimizedGuardChecks']==before['optimizedGuardChecks']
    result=analyze(before,after,manifest,checks['referenceProfile']);rejected=[]
    for label in ('changedLimit','differentProfile','wrongSnapshotIdentity','changedOtherResult','noProgress','differentFailure',
                  'wrongResidueIdentity','changedResiduePadding','differentResidueSlice'):
        bad=copy.deepcopy(after)
        if label=='changedLimit':bad['instructionCeiling']+=1
        elif label=='differentProfile':bad['ownerCPUProfile']['leaf1'][2]^=1
        elif label=='wrongSnapshotIdentity':
            memory=bad['result']['sliceSamples'][0]['stackMemory'];data=bytearray.fromhex(memory['hex'])
            data[0x7000fdae-int(memory['address'],16)]^=1;memory['hex']=data.hex()
        elif label=='changedOtherResult':bad['result']['apiTrace'][212]['raxAfter']='0x0'
        elif label=='noProgress':bad['result']['nativeInstructions']=before['result']['nativeInstructions']
        elif label=='differentFailure':bad['status']='INCOMPLETE';bad['stage']='reentry';bad['failure']='Other failure'
        elif label=='differentResidueSlice':bad['result']['sliceSamples'][9]['instructions']+=1
        else:
            memory=bad['result']['sliceSamples'][8]['stackMemory'];data=bytearray.fromhex(memory['hex'])
            data[(0x7000fdae if label=='wrongResidueIdentity' else 0x7000fd84)-int(memory['address'],16)]^=1
            memory['hex']=data.hex()
        try:analyze(before,bad,manifest,checks['referenceProfile'])
        except AssertionError:rejected.append(label)
        else:raise AssertionError('Invalid CPU-query continuation evidence admitted '+label)
    result.update(beforeReceiptSHA256=sha(previous),captureReceiptSHA256=sha(a.capture),checksReceiptSHA256=sha(checks_path),
        comparisonChecksSHA256=sha(qualified_path),manifestSHA256=after['manifestSHA256'],
        nativeElapsedSeconds=after['reentryElapsedSeconds'],changedEvidenceRejected=rejected,
        sourceSHA256={**qualified['sourceSHA256'],'Scripts/inspect_jsnow_cpuid_progress.py':sha(Path(__file__).resolve())})
    with a.output.open('x') as stream:stream.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ('status','nativeBudgetDelta','apiDispatchDelta','nextStatus','nextAddress','nextMissingFunction')}))

if __name__=='__main__':main()
