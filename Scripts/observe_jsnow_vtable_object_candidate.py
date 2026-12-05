#!/usr/bin/env python3
"""Observe the exact vtable-object preparation from original entry with unchanged runtime and safety bounds."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

sys.dont_write_bytecode=True
import check_jsnow_constructor_batch_model as core
from jsnow_replay_cache import build_manifest,object_cache,same_unit
from jsnow_post_stop_host import FLAG,REQUIRED_HEADERS
from jsnow_post_stop_requests import validate_requests
from jsnow_signed_div_input_requests import plan as requests_plan
from jsnow_scalar_object_startup_prefix import compare,AUDIT
from jsnow_sqrt_body_startup_prefix import AUDIT as PREVIOUS_AUDIT
from qualify_jsnow_owner_link_snapshot_differences import check as compare_snapshots
from observe_jsnow_object_constructor_candidate_v4 import signed_proof,conversion_proof,operand_requests_proof,CONVERSIONS
from plan_jsnow_stopped_vtable_object import inherited_transfer,sqrt_proof,window_profile,ALL_EXTENSIONS,PROFILE_METADATA,PROFILE_SOURCE,CAPACITY_SOURCE,SQRT_SOURCE,SITE,ORIGINAL_CONTEXT,ORIGINAL_CAPTURE
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def stamp():return datetime.now(timezone.utc).isoformat()



def profile_parent_manifest(folder,before,recipe,current,candidate_prepare_sha):
    """Exact cache-parent checks with one independently qualified compiler-profile delta."""
    expected=before['preparedReceiptSHA256']
    assert recipe['previousPreparationReceiptSHA256']==expected==sha(folder/'receipt.json')
    receipt=read(folder/'receipt.json')
    assert receipt['manifestSHA256']==before['manifestSHA256']
    result=build_manifest(folder/'prepared/manifest.json',before['manifestSHA256'])
    for key in ('imageBytes','inputSHA256','decoderSHA256','preparedInstructionGuardVersion','binaryAssets'):
        assert result[key]==current[key],key
    assert current['sourceSHA256']==dict(result['sourceSHA256'],**{'jsnow/Compiler/PreparePE.py':candidate_prepare_sha})
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('candidate','cache','before','structure','splits','conversions','operand-requests','transfer','sqrt','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--bindings',type=Path,required=True)
    parser.add_argument('--window-profile-proof',type=Path,required=True)
    args=parser.parse_args()
    folder,cache_dir,before_dir,structure_dir,split_dir,conversion_dir,operand_requests_dir,transfer_dir,sqrt_dir,out=[getattr(args,n).resolve()for n in
        ('candidate','cache','before','structure','splits','conversions','operand_requests','transfer','sqrt','output')]
    profile_path=args.window_profile_proof.resolve();profile_path.relative_to(BASE)
    for p in (folder,cache_dir,before_dir,structure_dir,split_dir,conversion_dir,operand_requests_dir,transfer_dir,sqrt_dir,out):p.relative_to(BASE)
    assert cache_dir==before_dir==BASE/'gta-scalar-object-startup-v2'
    assert all(out!=p and p not in out.parents for p in
        (folder,cache_dir,structure_dir,split_dir,conversion_dir,operand_requests_dir,transfer_dir,sqrt_dir,profile_path.parent,ORIGINAL_CONTEXT,ORIGINAL_CAPTURE,BASE/'registry-runtime-v2'))
    binding_path=args.bindings.resolve();binding_path.relative_to(BASE)
    binding=read(binding_path);core.verify_files(binding_path.parent,binding)
    assert binding['status']=='STRUCTURE_AUDIT_SOURCE_AND_EVIDENCE_BINDINGS_CHECKED_NOT_GAMEPLAY'
    assert binding['candidateReceiptSHA256']==sha(folder/'receipt.json')
    assert binding['planningReceiptSHA256']==sha(Path(read(folder/'receipt.json')['planningPath'])/'receipt.json')
    assert binding['structureReceiptSHA256']==sha(structure_dir/'receipt.json')
    assert binding['candidateAuditSHA256']==read(structure_dir/'receipt.json')['candidateAuditSHA256']
    for name,expected in binding['inputSHA256'].items():
        assert sha(ROOT/name)==expected
    assert out.parent==BASE and not out.exists()
    recipe,cached,before,structure,splits,conversions,operand_requests,transfer,sqrt=[read(p/'receipt.json')for p in
        (folder,cache_dir,before_dir,structure_dir,split_dir,conversion_dir,operand_requests_dir,transfer_dir,sqrt_dir)]
    for p,r in ((folder,recipe),(cache_dir,cached),(before_dir,before),(structure_dir,structure),
                (split_dir,splits),(conversion_dir,conversions),(operand_requests_dir,operand_requests),(transfer_dir,transfer),(sqrt_dir,sqrt)):
        core.verify_files(p,r)
    assert recipe['status']=='CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert structure['status']=='BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    signed_proof(splits,split_dir/'receipt.json')
    conversion_proof(conversions,conversion_dir/'receipt.json')
    # The frozen optional-IDIV request qualification is bound to its original
    # unpack stop, not to this newer baseline. Unknown stops retain its exact
    # delegated request plan; no new operand/read permission is admitted here.
    operand_baseline_dir=BASE/'gta-unpack-memory-startup-v1'
    operand_baseline=read(operand_baseline_dir/'receipt.json')
    core.verify_files(operand_baseline_dir,operand_baseline)
    assert operand_baseline['stage']=='complete'
    assert operand_baseline['result']==read(operand_baseline_dir/'reentry.stdout')
    operand_requests_proof(operand_requests,operand_requests_dir/'receipt.json',operand_baseline['result'])
    for proof in (splits,conversions):
        assert proof['hostOracleArchitecture']=='x86_64' and proof['hostOracleVendor']=='GenuineIntel'
        assert proof['hostOracleProcessTranslated'] is False
    assert structure['preparationReceiptSHA256']==sha(folder/'receipt.json')
    assert recipe['emitterQualificationSHA256']==sha(split_dir/'receipt.json')
    assert recipe['capturedConversionQualificationSHA256']==sha(conversion_dir/'receipt.json')
    assert recipe['specificCapturedVtableObjectOnly'] and recipe['allInheritedExtensionsByteIdentical']
    assert recipe['capturedVtableObjectInstructions']==8 and recipe['capturedVtableObjectBytes']==26
    assert recipe['instructionEmittersChanged'] is False and recipe['emitterScopesChanged'] is False
    assert recipe['existingCompilerSourcesChanged'] and recipe['compilerPreparationProfileChanged'] and recipe['onlyPreparePECompilerSourceChanged']
    assert recipe['admittedExistingUnsupportedStops']==recipe['newlyQualifiedSemanticStops']==[]
    assert recipe['replacedCoverageStops']==[SITE-0x140000000]
    assert recipe['exactPriorOriginalGuardsPreservedBeforeEmission']
    assert len(recipe['originalGuardRepresentationsRetained'])==4
    assert recipe['guardRepresentationDiagnosisSHA256']==sha(Path(recipe['guardRepresentationDiagnosisPath']))
    assert recipe['ordinaryCallContinuationsAdded']==[] and recipe['ordinaryReturnCatalogGrowthOnly'] is False
    assert recipe['globalReturnSitesByteIdentical'] is True and recipe['priorWindowsByteIdentical'] and not recipe['windowsByteIdentical']
    assert not recipe['runtimeChanged'] and not recipe['exactExistingEmitterNewAddressOnly']
    assert recipe['executionBoundsChanged'] is False and recipe['entryRootsChanged'] is False
    current=read(folder/'prepared/manifest.json')
    assert sha(folder/'prepared/manifest.json')==recipe['manifestSHA256']
    extension=current['signedDivMemory32Extension']
    assert extension['admittedAddresses']==[0x14096240f]
    assert extension['supportedForms']=={'0x14096240f':'f77b24'}
    assert extension['source']=='Scripts/jsnow_signed_div_memory32.py'
    assert extension['sourceSHA256']==splits['sourceSHA256'][extension['source']]==sha(ROOT/extension['source'])
    assert extension['qualificationSHA256']==sha(split_dir/'receipt.json')
    assert extension['onlyExactCapturedForms'] and extension['operandWidthBytes']==4
    assert extension['permittedMemoryReadRequired'] and extension['divideFaultsRejectedBeforeMutation']
    assert extension['windowsExceptionDeliveryImplemented'] is False
    assert extension['undefinedArithmeticFlagsPolicy']=='preserve-not-hardware-equivalence'
    converted=current['capturedPackedIntFloatExtension']
    assert converted['admittedAddresses']==list(CONVERSIONS)
    assert converted['supportedForms']=={hex(at):form for at,form in CONVERSIONS.items()}
    assert converted['source']=='Scripts/jsnow_packed_int_float_destinations.py'
    assert converted['sourceSHA256']==conversions['sourceSHA256'][converted['source']]==sha(ROOT/converted['source'])
    assert converted['qualificationSHA256']==sha(conversion_dir/'receipt.json')
    assert converted['supportedDestinationRegisters']==[0,1] and converted['onlyExactCapturedForms']
    assert converted['referenceSiteReached']=={hex(at):False for at in CONVERSIONS}
    assert converted['defaultMaskedMXCSRSubsetOnly'] and converted['originalMXCSRObserved'] is False
    assert before['stage']=='complete' and 'OBSERVED_NOT_GAMEPLAY'in before['status']
    assert before['result']==read(before_dir/'reentry.stdout') and len(before['result']['apiTrace'])==36719
    assert before['result']['status']==10 and before['result']['resumeAddress']==before['result']['stopAddress']==before['result']['stopTarget']=='0x140bc48a0'
    assert recipe['captureReceiptSHA256']==sha(before_dir/'receipt.json')
    # The baseline adds139 independently audited records; all36,719 must be compared again.
    assert before['apiDispatchDelta']==139 and len(before['additionalBackendRecords'])==139
    assert before['additionalBackendRecords']==before['result']['apiTrace'][36580:]
    assert before['comparison']['allPriorAPIRecordsCompared'] and before['comparison']['priorAPIRecordsCompared']==36580
    assert before['retainedAPITailAuditSHA256']==sha(PREVIOUS_AUDIT)
    audit=read(AUDIT);core.verify_files(AUDIT.parent,audit)
    assert audit['status']=='ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    assert audit['captureReceiptSHA256']==sha(before_dir/'receipt.json') and audit['manifestSHA256']==before['manifestSHA256']
    assert audit['records']==sum(audit['functionCounts'].values())==139
    assert audit['firstNewRecord']==36581 and audit['retainedPrefixRecords']==36719
    assert all(sha(ROOT/name)==digest for name,digest in audit['inputSHA256'].items())
    assert cached['hostBuildExecuted'] and cached['stage']=='complete'
    assert 'OBSERVED_NOT_GAMEPLAY'in cached['status'] and cached['result']==before['result']
    assert cached['harnessSHA256']==before['harnessSHA256']
    assert cached['compiledRuntimeSourceSHA256']==before['compiledRuntimeSourceSHA256']
    assert (before['instructionCeiling'],before['nativeWallSeconds'],before['processDeadlineSeconds'],
            before['targetFollowupInstructions'])==(18000000000,1485,1500,4000000)
    assert all(cached[k]==before[k]for k in ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions'))
    parent=Path(recipe['preparationParentPath'])
    parent.relative_to(BASE)
    assert parent==BASE/'gta-observed-scalar-object-code-v1'
    assert out!=parent and parent not in out.parents
    manifest=build_manifest(folder/'prepared/manifest.json',recipe['manifestSHA256'])
    parent_full=read(parent/'prepared/manifest.json')
    profile=read(profile_path);compiler_tree=window_profile(profile,profile_path,parent_full)
    assert recipe['windowProfileProofSHA256']==sha(profile_path) and Path(recipe['windowProfileProofPath']).resolve()==profile_path
    assert Path(recipe['compilerTree']).resolve()==compiler_tree
    assert current['boundedInitializerWindowsProfile']==PROFILE_METADATA
    assert current['additionalInitializerWindowProfile']==parent_full['additionalInitializerWindowProfile']
    assert current['constructorIntakeStaticProfile']==dict(parent_full['constructorIntakeStaticProfile'],maximumWindows=1024)
    previous=profile_parent_manifest(parent,cached,recipe,manifest,sha(compiler_tree/'jsnow/Compiler/PreparePE.py'))
    assert sha(parent/'prepared/manifest.json')==before['manifestSHA256']
    for name in ALL_EXTENSIONS: assert current[name]==parent_full[name],name
    parent_recipe=read(parent/'receipt.json');core.verify_files(parent,parent_recipe)
    transfer_binding=inherited_transfer(parent_full,parent_recipe,transfer_dir/'receipt.json')
    assert recipe['declaredReturnQualificationSHA256']==sha(transfer_dir/'receipt.json')
    assert recipe['declaredReturnBinding']==transfer_binding
    assert recipe['inheritedReturnPolicyEvidenceRemainsHistorical']
    assert recipe['originalDeclaredReturnContext']==str(ORIGINAL_CONTEXT)
    assert current['declaredRetTransferExtension']==parent_full['declaredRetTransferExtension']==recipe['declaredRetTransferExtension']
    assert current['returnSites']==parent_full['returnSites']
    assert current['operations'][str(0x1e60c)]==parent_full['operations'][str(0x1e60c)]
    assert current['operations'][str(0x1e60c)]['control']=='unsupported'
    sqrt_proof(sqrt,sqrt_dir/'receipt.json')
    assert recipe['sqrtQualificationSHA256']==sha(sqrt_dir/'receipt.json')
    windows=read(folder/'execution-windows.json');old_windows=read(parent/'execution-windows.json')
    assert len(windows)==514 and [row for row in windows if row['rva']!=SITE-0x140000000]==old_windows
    assert len(old_windows)==513 and sum(len(bytes.fromhex(row['hex']))for row in windows)==1695927
    from plan_jsnow_stopped_vtable_object import FORMS
    assert [row for row in windows if row['rva']==SITE-0x140000000]==[dict(rva=SITE-0x140000000,hex=''.join(FORMS),provenanceSHA256=read(Path(recipe['planningPath'])/'receipt.json')['provenanceSHA256'])]
    sqrt_extension=current['capturedSqrtPSExtension']
    assert sqrt_extension==recipe['capturedSqrtPSExtension']
    assert sqrt_extension['admittedAddresses']==[0x14196c448] and sqrt_extension['supportedForms']=={'0x14196c448':'0f51c8'}
    assert sqrt_extension['source']==SQRT_SOURCE and sqrt_extension['sourceSHA256']==sqrt['sourceSHA256'][SQRT_SOURCE]==sha(ROOT/SQRT_SOURCE)
    assert sqrt_extension['qualificationSHA256']==sha(sqrt_dir/'receipt.json')
    assert Path(sqrt_extension['qualificationPath']).resolve()==sqrt_dir/'receipt.json'
    assert sqrt_extension['onlyExactCapturedForm'] and sqrt_extension['defaultMaskedNearestEvenSubsetOnly']
    assert sqrt_extension['originalMXCSRObserved'] is False and sqrt_extension['actualRegisterAliasAdmitted'] is False
    baseline_prefix=compare(before['result'],before['result'],current)
    assert baseline_prefix['allPriorAPIRecordsCompared'] and baseline_prefix['priorAPIRecordsCompared']==36719
    assert manifest['inputSHA256']==before['gameSHA256']
    original=Path(before['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==before['gameSHA256']
    frozen=BASE/'gta-object-reset-startup-v1/sources'
    runtime=Path(cached['actualCompiledSourceRoot'])
    assert all(sha(runtime/n)==h for n,h in before['compiledRuntimeSourceSHA256'].items())
    assert sha(cache_dir/'OwnedStartupConsumer.c')==cached['harnessSHA256']
    flags=['-std=c11','-O3','-flto=thin','-Wall','-Wextra','-Werror',
           '-I',frozen/'jsnow/Windows','-I',frozen/'Tests']
    cache=object_cache(cached,previous,flags)
    busy={'owned-startup','clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    lane=ROOT/'Reports/local/wine-pipeline.log';assert lane.read_text().splitlines()[-1].endswith('lane released')
    report={k:before[k]for k in ('gameSHA256','localInputBinding','backendObjectPath','backendObjectSHA256',
        'compiledRuntimeSourceSHA256','instructionCeiling','nativeWallSeconds','processDeadlineSeconds',
        'targetFollowupInstructions','hostBuildDeadlineSeconds')}
    sources=(PROFILE_SOURCE,CAPACITY_SOURCE,'Scripts/jsnow_scalar_object_startup_prefix.py','Scripts/audit_jsnow_scalar_object_api_tail.py','Scripts/observe_jsnow_scalar_object_candidate.py','Scripts/prepare_jsnow_scalar_object_batch.py','Scripts/audit_jsnow_scalar_object_batch.py','Scripts/plan_jsnow_stopped_scalar_object.py','Scripts/jsnow_sqrt_body_startup_prefix.py','Scripts/audit_jsnow_sqrt_body_api_tail.py','Scripts/observe_jsnow_sqrt_body_candidate.py','Scripts/prepare_jsnow_sqrt_body_batch.py','Scripts/audit_jsnow_sqrt_body_batch.py','Scripts/plan_jsnow_stopped_sqrt_body.py','Scripts/observe_jsnow_vtable_object_candidate.py','Scripts/observe_jsnow_cross_window_body_candidate.py','Scripts/observe_jsnow_stack_transfer_candidate.py','Scripts/observe_jsnow_object_constructor_candidate_v4.py',
             'Scripts/prepare_jsnow_vtable_object_batch.py','Scripts/audit_jsnow_vtable_object_batch.py','Scripts/prepare_jsnow_cross_window_body_batch.py','Scripts/audit_jsnow_cross_window_body_batch.py','Scripts/prepare_jsnow_stack_transfer_batch.py','Scripts/audit_jsnow_stack_transfer_batch.py','Scripts/prepare_jsnow_object_constructor_batch_v3.py','Scripts/audit_jsnow_object_constructor_batch_v4.py',
             'Scripts/plan_jsnow_stopped_vtable_object.py',SQRT_SOURCE,'Scripts/check_jsnow_packed_sqrt.py','Scripts/jsnow_cross_window_body_startup_prefix.py','Scripts/audit_jsnow_cross_window_body_api_tail.py','Scripts/plan_jsnow_stopped_cross_window_body.py','Scripts/jsnow_instruction_span_windows.py','Scripts/plan_jsnow_stopped_stack_transfer.py','Scripts/plan_jsnow_stopped_object_constructor_v2.py','Scripts/jsnow_declared_ret_transfer.py','Scripts/check_jsnow_declared_ret_transfer.py','Scripts/jsnow_stack_transfer_startup_prefix.py','Scripts/audit_jsnow_stack_transfer_api_tail.py','Scripts/jsnow_object_constructor_startup_prefix.py','Scripts/audit_jsnow_object_constructor_api_tail.py',
             'Scripts/jsnow_array_compactor_startup_prefix.py','Scripts/audit_jsnow_array_compactor_api_tail.py',
             'Scripts/observe_jsnow_array_compactor_candidate.py',
             'Scripts/prepare_jsnow_array_compactor_batch.py','Scripts/audit_jsnow_array_compactor_batch.py',
             'Scripts/plan_jsnow_stopped_array_compactor.py',
             'Scripts/jsnow_scalar_initializer_startup_prefix.py','Scripts/audit_jsnow_scalar_initializer_api_tail.py',
             'Scripts/observe_jsnow_scalar_initializer_candidate.py',
             'Scripts/prepare_jsnow_scalar_initializer_batch.py','Scripts/audit_jsnow_scalar_initializer_batch.py',
             'Scripts/plan_jsnow_stopped_scalar_initializer.py',
             'Scripts/jsnow_signed_div_memory_startup_prefix.py','Scripts/audit_jsnow_signed_div_memory_api_tail.py',
             'Scripts/observe_jsnow_signed_div_memory_candidate.py','Scripts/jsnow_signed_div_input_requests.py',
             'Scripts/check_jsnow_signed_div_input_requests.py','Scripts/jsnow_unpack_memory_startup_prefix.py',
             'Scripts/audit_jsnow_unpack_memory_api_tail.py','Scripts/jsnow_signed_div_memory32.py',
             'Scripts/jsnow_packed_int_float_destinations.py','Scripts/jsnow_packed_int_float.py',
             'Scripts/check_jsnow_signed_div_memory32.py','Scripts/check_jsnow_packed_int_float_destinations.py',
             'Scripts/prepare_jsnow_signed_div_memory_batch.py','Scripts/audit_jsnow_signed_div_memory_batch.py','Scripts/jsnow_packed_sites_startup_prefix.py','Scripts/audit_jsnow_packed_sites_api_tail.py','Scripts/jsnow_packed_site_startup_prefix.py','Scripts/audit_jsnow_packed_site_api_tail.py','Scripts/jsnow_allocation_caller_startup_prefix.py','Scripts/audit_jsnow_known_api_tail.py','Scripts/audit_jsnow_float_prefix_api_tail.py','Scripts/audit_jsnow_allocation_caller_api_tail.py','Scripts/jsnow_float_prefix_startup_prefix.py','Scripts/audit_jsnow_structure_bindings.py','Scripts/observe_jsnow_stack_handoff_candidate.py','Scripts/jsnow_registry_startup_prefix.py','Scripts/audit_jsnow_registry_progress.py','Scripts/observe_jsnow_current_candidate.py','Scripts/observe_jsnow_prepared_candidate.py','Scripts/jsnow_current_startup_prefix.py','Scripts/jsnow_retained_startup_prefix.py',
             'Scripts/jsnow_replay_cache.py','Scripts/jsnow_startup_input_requests.py',
             'Scripts/jsnow_packed_double_int.py','Scripts/jsnow_unpack_low_memory.py','Scripts/jsnow_unpack_memory.py',
             'Scripts/jsnow_post_stop_requests.py','Scripts/qualify_jsnow_owner_link_snapshot_differences.py')
    report.update(status='BUILDING_BOUNDED_ORIGINAL_GTA_BATCH',stage='preflight',startedUTC=stamp(),
        previousStartupReceiptSHA256=sha(before_dir/'receipt.json'),preparedReceiptSHA256=sha(folder/'receipt.json'),
        manifestSHA256=recipe['manifestSHA256'],preparationDirectory=str(folder),
        inputBindingsReceiptSHA256=sha(binding_path),
        cachedBuildReceiptSHA256=sha(cache_dir/'receipt.json'),structureReceiptSHA256=sha(structure_dir/'receipt.json'),
        prefixQualificationSHA256=sha(split_dir/'receipt.json'),
        capturedConversionQualificationSHA256=sha(conversion_dir/'receipt.json'),
        operandRequestQualificationSHA256=sha(operand_requests_dir/'receipt.json'),
        declaredReturnQualificationSHA256=sha(transfer_dir/'receipt.json'),declaredReturnBinding=transfer_binding,
        sqrtQualificationSHA256=sha(sqrt_dir/'receipt.json'),inheritedReturnPolicyEvidenceRemainsHistorical=True,
        windowProfileProofPath=str(profile_path),windowProfileProofSHA256=sha(profile_path),compilerTree=str(compiler_tree),
        qualifiedOnlyPreparePEHashDeltaForObjectCache=True,
        retainedAPITailAuditSHA256=sha(AUDIT),baselineFullRetainedPrefixProof=baseline_prefix,
        harnessSHA256=cached['harnessSHA256'],
        sourceSHA256={n:sha(ROOT/n)for n in sources},frozenBaselineSourceSHA256=before['sourceSHA256'],
        commands=[],builtTranslationObjectsSHA256={},reusedTranslationObjectsSHA256={},
        actualCompiledSourceRoot=str(runtime),originalEntryRestarted=True,guestCheckpointRestored=False,
        originalGuestInstructionsSkipped=0,originalGamePatched=False,liveByteGuardsRequired=True,
        compiledRuntimeChanged=False,wholeNewFunctionBehaviorQualified=False,
        inheritedSignedDivMemory32QualificationRetained=True,
        inheritedCapturedPackedIntFloatQualificationRetained=True,
        capturedSqrtPSExtension=sqrt_extension,exactSqrtInstructionSeparatelyQualified=True,wholeCapturedMathSuffixQualified=False,ordinaryCallContinuationsAdded=[],
        ordinaryReturnCatalogGrowthOnly=False,globalReturnSitesByteIdentical=True,windowsByteIdentical=False,priorWindowsByteIdentical=True,
        instructionEmittersChanged=False,emitterScopesChanged=False,existingCompilerSourcesChanged=True,compilerPreparationProfileChanged=True,onlyPreparePECompilerSourceChanged=True,
        allNineInheritedExtensionsByteIdentical=True,
        originalDivisorObservedBeforeRestart=False,originalMXCSRObserved=False,
        divideExceptionDeliveryImplemented=False,readOnlyOperandRequestsSeparatelyQualified=True,
        baselineAPIDispatchDelta=139,retainedPrefixRecordsAtRestart=36719,
        baselineNewAPIRecordsIndependentlyAudited=True,readOnlyOperandRequestCapsUnchanged=True,
        batchAdmissionIsBoundedObservationOnly=True,allEarlierSupportedInstructionDescriptionsPreserved=True,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    evidence=[p/'receipt.json'for p in (folder,cache_dir,structure_dir,split_dir,conversion_dir,operand_requests_dir,transfer_dir,sqrt_dir)]
    evidence.extend([profile_path,binding_path,AUDIT,PREVIOUS_AUDIT,before_dir/'reentry.stdout',parent/'receipt.json',
                     parent/'prepared/manifest.json',folder/'prepared/manifest.json',
                     operand_baseline_dir/'receipt.json',operand_baseline_dir/'reentry.stdout'])
    report['evidenceSHA256']={str(p.relative_to(ROOT)):sha(p)for p in evidence}
    out.mkdir();process=None;awake=None
    def store():
        temp=out/'receipt.writing.json'
        with temp.open('w')as stream:json.dump(report,stream,indent=2);stream.write('\n')
        os.replace(temp,out/'receipt.json')
    def run(command,label,timeout):
        command=list(map(str,command));report['commands'].append(command);report['stage']=label;store()
        started=time.monotonic()
        with (out/(label+'.stdout')).open('wb')as so,(out/(label+'.stderr')).open('wb')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=timeout)
        report[label+'ElapsedSeconds']=time.monotonic()-started
    with lane.open('a')as log:log.write('\nJSNOW ORIGINAL CAPTURED BATCH sole build/run lane '+out.name+'\n')
    try:
        report['hostPowerSourceObservation']=subprocess.check_output(['pmset','-g','batt'],text=True)
        awake=subprocess.Popen(['/usr/bin/caffeinate','-d','-i','-w',str(os.getpid())],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        # Copy only owned consumer headers. The exact frozen runtime is reused.
        host=out/'OwnedStartupConsumer.c';host.write_bytes((cache_dir/'OwnedStartupConsumer.c').read_bytes())
        for source in (cache_dir/'sources').rglob('*'):
            if source.is_file():
                target=out/'sources'/source.relative_to(cache_dir/'sources');target.parent.mkdir(parents=True,exist_ok=True)
                subprocess.run(['cp','-pc',source,target],check=True)
        objects=[]
        for name,digest in manifest['translationUnits'].items():
            source=folder/'prepared'/name;assert sha(source)==digest
            saved=cache.get(source.stem)
            if saved and same_unit(name,manifest,previous):
                path,expected=saved;assert sha(path)==expected
                report['reusedTranslationObjectsSHA256'][str(path)]=expected
            else:
                path=out/(source.stem+'.o')
                if name=='PreparedImage.S':cmd=['xcrun','clang','-Wa,-I'+str(source.parent),'-c',source,'-o',path]
                else:
                    options=flags if name=='PreparedEntry.c'else[v for v in flags if v!='-flto=thin']
                    cmd=['xcrun','clang',*options,'-Djn_prepared_budget=jn_startup_observed_budget','-c',source,'-o',path]
                run(cmd,source.stem+'-build',180);report['builtTranslationObjectsSHA256'][str(path)]=sha(path)
            objects.append(path)
        old_link=next(c for c in cached['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        old_objects={str(v[0])for v in cache.values()};command=[];inserted=False
        for arg in old_link:
            if arg in old_objects:
                if not inserted:command.extend(map(str,objects));inserted=True
            elif arg==str(cache_dir/'OwnedStartupConsumer.c'):command.append(str(host))
            elif arg==str(cache_dir/'sources/Tests'):command.append(str(out/'sources/Tests'))
            elif arg==str(cache_dir):command.append(str(out))
            else:command.append(arg)
        assert inserted and str(host)in command
        command[command.index('-o')+1]=str(out/'owned-startup')
        from check_jsnow_object16_trace_capacity import includes,resolve_header
        include_dirs=includes(command)
        for name in ('PreparedStartupObserverExpanded.h','PreparedStartupRngWindow.h'):
            resolved=resolve_header(host,name,include_dirs)
            reference=runtime/'Tests'/name if name=='PreparedStartupObserverExpanded.h'else cache_dir/'sources/Tests'/name
            assert sha(resolved)==sha(reference)
        assert sha(before['backendObjectPath'])==before['backendObjectSHA256']
        run(command,'host-build',report['hostBuildDeadlineSeconds'])
        report['hostBuildExecuted']=True;report['hostSHA256']=sha(out/'owned-startup')
        command=list(cached['commands'][-1]);assert command[-1]==FLAG and Path(command[2]).name=='owned-startup'
        command[2]=str(out/'owned-startup');report['commands'].append(command)
        report['status']='RUNNING_BOUNDED_ORIGINAL_GTA_BATCH';report['stage']='reentry';store()
        started=time.monotonic();buffer=bytearray();main_line=None;sent=False
        with (out/'host.stdout').open('wb')as so,(out/'reentry.stderr').open('wb')as se:
            process=subprocess.Popen(command,cwd=ROOT,stdin=subprocess.PIPE,stdout=so,stderr=se,start_new_session=True)
            with (out/'host.stdout').open('rb')as published:
                while True:
                    if time.monotonic()-started>report['processDeadlineSeconds']:
                        raise subprocess.TimeoutExpired(command,report['processDeadlineSeconds'])
                    block=published.read(1048576)
                    if block:
                        buffer.extend(block);assert len(buffer)<=67108864
                        if not sent and b'\n'in buffer:
                            main_line=bytes(buffer[:buffer.index(b'\n')+1]);raw=json.loads(main_line)
                            (out/'reentry.stdout').write_bytes(main_line);report['result']=raw;store()
                            try:acquisition=requests_plan(raw)
                            except ValueError as error:acquisition=dict(status='POST_STOP_REQUEST_PLAN_REJECTED_NO_READS_SENT',requests=[],error=str(error))
                            charged=validate_requests(acquisition['requests'])
                            if acquisition['status']=='POST_STOP_REQUEST_PLAN_REJECTED_NO_READS_SENT':
                                assert acquisition['requests']==[]
                            else:
                                assert acquisition['schema']=='jsnow.bounded-local-post-stop-signed-div-input/1'
                                assert acquisition['sourceSHA256']==report['sourceSHA256']['Scripts/jsnow_signed_div_input_requests.py']
                                assert acquisition['retainedRequestsUnchanged'] and acquisition['extraInputBytesRequested']in(0,4)
                                assert acquisition['bothCopiesBytesRequested']==charged
                                assert len(acquisition['requests'])==acquisition['retainedRequestCount']+(1 if acquisition['extraInputBytesRequested'] else 0)
                                assert acquisition['actualDivisorInferred'] is False and acquisition['bytesAcquired'] is False
                                assert acquisition['originalGuestResumed'] is False and acquisition['newRuntimePermissionsGranted'] is False
                            (out/'post-stop-request-plan.json').write_text(json.dumps(acquisition,indent=2)+'\n')
                            process.stdin.write(''.join('READ '+hex(r['address'])+' '+str(r['bytes'])+'\n'for r in acquisition['requests']).encode())
                            process.stdin.close();sent=True
                    elif process.poll()is not None:break
                    else:time.sleep(.1)
            assert process.wait(timeout=5)==0
        report['reentryElapsedSeconds']=time.monotonic()-started;assert sent and main_line is not None
        trailing=bytes(buffer[len(main_line):]);(out/'post-stop-responses.jsonl').write_bytes(trailing)
        responses=[json.loads(line)for line in trailing.splitlines()];closure=responses[-1]
        assert closure['postStopReadsClosure']and closure['closed']and closure['pumpStatus']==0
        assert closure['cpuResultAndSnapshotUnchanged']and not closure['guestExecutionResumed']
        reads=[r for r in responses if r.get('accepted')];requests=acquisition['requests']
        assert len(reads)==len(requests)==closure['requests']
        for seq,(request,response)in enumerate(zip(requests,reads,strict=True),1):
            assert response['sequence']==seq
            for name in ('first','second'):
                assert response[name]['address']==hex(request['address'])and response[name]['bytes']==request['bytes']
        report['postStopReads']=dict(closure=closure,matchedReadableRanges=sum(r['matchedReadableCopies']for r in reads),actualGuestStateResumed=False)
        assert not raw['interpreterInstructions']and not raw['apiTraceTruncated']and not raw['observationWallLimitReached']
        assert raw['instructionCeiling']==18000000000 and raw['followupInstructionLimit']==4000000
        full=read(folder/'prepared/manifest.json');assert sha(folder/'prepared/manifest.json')==recipe['manifestSHA256']
        report['comparison']=compare(before['result'],raw,full)
        report['sharedSnapshotComparison']=compare_snapshots(before['result'],raw)
        count=len(before['result']['apiTrace'])
        report.update(nativeBudgetDelta=raw['nativeInstructions']-before['result']['nativeInstructions'],
            apiDispatchDelta=raw['apiCalls']-before['result']['apiCalls'],additionalBackendRecords=raw['apiTrace'][count:])
        assert report['nativeBudgetDelta']>=0 and report['apiDispatchDelta']>=0
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        assert all(sha(ROOT/n)==h for n,h in report['evidenceSHA256'].items())
        assert all(sha(runtime/n)==h for n,h in before['compiledRuntimeSourceSHA256'].items())
        assert sha(original)==before['gameSHA256']
        window_profile(profile,profile_path,parent_full)
        report['status']='BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY';report['stage']='complete'
    except BaseException as error:
        report['status']='INCOMPLETE';report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        if process is not None and process.poll()is None:os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=10)
        if awake is not None and awake.poll()is None:awake.terminate();awake.wait(timeout=10)
        report['finishedUTC']=stamp()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name not in ('receipt.json','receipt.writing.json')}
        store()
        with lane.open('a')as log:log.write('JSNOW ORIGINAL CAPTURED BATCH DONE '+report['status']+' lane released\n')
    print(json.dumps({k:report.get(k)for k in ('status','nativeBudgetDelta','apiDispatchDelta','reentryElapsedSeconds')}))


if __name__=='__main__':main()
