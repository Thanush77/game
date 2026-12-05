#!/usr/bin/env python3
"""Observe the captured object constructor and its direct callee with unchanged qualified emitters.

This is a bounded compatibility experiment, not admission of a playable title.
Whole new function behavior remains unqualified. Explicit stops, original byte
guards and all existing native/process/diagnostic limits remain in force.
"""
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
from jsnow_replay_cache import build_manifest,parent_manifest,object_cache,same_unit
from jsnow_post_stop_host import FLAG,REQUIRED_HEADERS
from jsnow_post_stop_requests import validate_requests
from jsnow_signed_div_input_requests import plan as requests_plan
from jsnow_array_compactor_startup_prefix import compare, AUDIT
from jsnow_scalar_initializer_startup_prefix import AUDIT as PREVIOUS_AUDIT
from qualify_jsnow_owner_link_snapshot_differences import check as compare_snapshots
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
CONVERSIONS={0x140962454:'0f5bc9',0x140962457:'0f5bc0'}


def signed_proof(proof, path):
    assert proof['status']=='EXACT_SIGNED_DIV_MEMORY32_MATCHES_INTEL_WITH_EXPLICIT_FAULT_REJECTIONS_NOT_GAMEPLAY'
    assert proof['referenceAddress']=='0x14096240f' and proof['referenceForm']=='f77b24'
    helper='Scripts/jsnow_signed_div_memory32.py'
    assert proof['sourceSHA256'][helper]==sha(ROOT/helper)=='69ee976fab15c5f0f8d8de73f24847350df4b2e4996f63edae18c064c126a738'
    assert [row['optimization']for row in proof['checks']]==['O1','O3']
    assert all(row['intelCases']==65536 and row['sourceAliasCases']==4096 and row['faultRejections']==16384
        and row['memoryReadRejections']==65536 and row['fullCPUCompared'] and row['sourceBytesPreserved']
        and row['independentWideIntegerClassification'] and row['intelHardwareOracle']
        and row['undefinedArithmeticFlagsPolicy']=='preserve-not-hardware-equivalence'for row in proof['checks'])
    assert [row['optimization']for row in proof['coreChecks']]==['O1','O3']
    assert all(row['realCoreCases']==21 and row['memoryPermissionsAndInstructionGuards']
        and row['readonlyAndUnalignedOperandReads'] and row['rangeFaultsBudgetCancellationAndTerminalLatching']
        and row['explicitDivideFaultsBeforeMutation'] and row['nondefaultFPControlsPreserved']for row in proof['coreChecks'])
    assert proof['preparePEEmitterBoundAfterInstall'] and proof['ownedEffectIdenticalToReference']
    assert proof['arm64CompilationOnly'] and proof['artifactSHA256']
    assert proof['originalDivisorObserved'] is False and proof['actualGameResultPredicted'] is False
    assert proof['originalGameExecuted'] is False and proof['actualGameSiteAdmitted'] is False
    assert proof['divideExceptionDeliveryImplemented'] is False and proof['wholeCallerBehaviorQualified'] is False
    runtime_path=BASE/'registry-runtime-v2/runtime-manifest.json'
    assert proof['runtimeManifestSHA256']==sha(runtime_path)
    assert proof['runtimeSHA256']==read(runtime_path)['runtimeSHA256']
    assert all(sha(BASE/'registry-runtime-v2'/name)==digest for name,digest in proof['runtimeSHA256'].items())
    compiler=BASE/'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
    assert all(sha(compiler/name)==digest for name,digest in proof['compilerSourceSHA256'].items())
    from jsnow_post_stop_requests import DECODER
    assert proof['decoderSHA256']==sha(DECODER)
    path.relative_to(BASE)


def conversion_proof(proof, path):
    assert proof['schema']=='jsnow.packed-integer-float-destinations-qualification/1'
    assert proof['status']=='EXACT_CAPTURED_PACKED_INTEGER_FLOAT_DESTINATIONS_MATCH_INTEL_AND_OWNED_CORE_NOT_GAMEPLAY'
    assert proof['referenceSites']=={hex(at):form for at,form in CONVERSIONS.items()}
    assert proof['referenceSiteReached']=={hex(at):False for at in CONVERSIONS}
    assert proof['supportedDestinationRegisters']==[0,1] and proof['bodyDelegatesFrozenEmitter']
    helper='Scripts/jsnow_packed_int_float_destinations.py'
    frozen_helper='Scripts/jsnow_packed_int_float.py'
    assert proof['sourceSHA256'][helper]==sha(ROOT/helper)=='7804ab3556cbd8982b1ea981dcb4173664599ab0f92413a4dcc0951faae6f0e8'
    inherited_path=BASE/'packed-int-float-qualified-v2/receipt.json'
    inherited=read(inherited_path);core.verify_files(inherited_path.parent,inherited)
    assert inherited['status']=='EXACT_PACKED_INTEGER_FLOAT_CONVERSION_MATCHES_INTEL_WITH_EXPLICIT_CONTROL_REJECTIONS_NOT_GAMEPLAY'
    assert proof['inheritedQualificationSHA256']==sha(inherited_path)
    assert proof['sourceSHA256'][frozen_helper]==sha(ROOT/frozen_helper)==inherited['sourceSHA256'][frozen_helper]
    assert [row['optimization']for row in proof['checks']]==['O1','O3']
    assert all(row['stateCases']==65536 and row['controlRejections']==16
        and row['allStickyFlagCombinations']==64 and row['allFourLanes'] and row['hostMxcsrUnchanged']
        and row['intelHardwareOracle'] and row['destinationRegisters']==[0,1]for row in proof['checks'])
    assert [row['optimization']for row in proof['coreChecks']]==['O1','O3']
    assert all(row['realCoreCases']==10 and row['destinationRegisters']==[0,1]
        and row['generatedConversionOneBudgetUnit'] and row['staleCodeRejected']
        and row['nonExecutableRejected'] and row['unsupportedControlRejected'] and row['emptyQuotaRejected']
        and row['failedCoreCPUStateUnchanged'] and row['allUnrelatedXMMRegistersPreserved']for row in proof['coreChecks'])
    assert {(row['optimization'],row['destinationRegister'])for row in proof['registerChecks']}=={(o,d)for o in ('O1','O3')for d in (0,1)}
    assert len(proof['registerChecks'])==len(proof['registerCoreChecks'])==4
    assert all(row['stateCases']==32768 and row['controlRejections']==8 and row['intelHardwareOracle']for row in proof['registerChecks'])
    assert {(row['optimization'],row['destinationRegister'])for row in proof['registerCoreChecks']}=={(o,d)for o in ('O1','O3')for d in (0,1)}
    assert all(row['realCoreCases']==5 for row in proof['registerCoreChecks'])
    assert proof['originalMXCSRObserved'] is False and proof['originalGameExecuted'] is False
    assert proof['actualGameSiteAdmitted'] is False and proof['wholeCallerBehaviorQualified'] is False
    assert proof['arm64CompilationOnly'] and proof['artifactSHA256']
    assert proof['captureReceiptSHA256']==sha(BASE/'gta-unpack-memory-startup-v1/receipt.json')
    assert all(sha(ROOT/name)==digest for name,digest in proof['inputSHA256'].items())
    assert all(sha(ROOT/name)==digest for name,digest in proof['compilerSourceSHA256'].items())
    runtime_path=BASE/'registry-runtime-v2/runtime-manifest.json'
    assert proof['frozenRuntimeManifestSHA256']==sha(runtime_path)
    assert proof['runtimeSHA256']==read(runtime_path)['runtimeSHA256']
    assert all(sha(BASE/'registry-runtime-v2'/name)==digest for name,digest in proof['runtimeSHA256'].items())
    from jsnow_post_stop_requests import DECODER
    assert proof['decoderSHA256']==sha(DECODER)
    path.relative_to(BASE)
    return helper


def operand_requests_proof(proof,path,baseline):
    assert proof['schema']=='jsnow.signed-div-input-request-qualification/1'
    assert proof['status']=='EXACT_STOP_SIGNED_DIV_IMAGE_OPERAND_REQUESTS_OWNED_AND_ROOT_CHECKED_NOT_GUEST_EXECUTION'
    names=('Scripts/check_jsnow_signed_div_input_requests.py','Scripts/jsnow_signed_div_input_requests.py',
        'Scripts/jsnow_startup_input_requests.py','Scripts/jsnow_post_stop_requests.py',
        'Scripts/check_jsnow_constructor_batch_model.py')
    assert set(proof['sourceSHA256'])==set(names)
    assert all(sha(ROOT/name)==digest for name,digest in proof['sourceSHA256'].items())
    assert proof['sourceSHA256']['Scripts/jsnow_signed_div_input_requests.py']=='469af686adb4d47d4be2c72a7e6cb686cacade630c0d36a58faebefbd28afe14'
    assert proof['captureReceiptSHA256']==sha(BASE/'gta-unpack-memory-startup-v1/receipt.json')
    canonical=json.dumps(baseline,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    assert proof['captureRawSHA256']==hashlib.sha256(canonical).hexdigest()
    assert proof['ownedControlCount']==len(proof['ownedChecks'])==23
    assert proof['ownedRejectedControls']==sum(row['rejected']for row in proof['ownedChecks'])==9
    assert proof['ownedOmissionControls']==sum(bool(row.get('omitted'))for row in proof['ownedChecks'])==12
    assert all(row['fullRawUnchanged'] and row['priorPlanUnchanged']for row in proof['ownedChecks'])
    root=proof['rootChecks']
    assert root['fullRawUnchanged'] and root['retainedPlanUnchanged'] and root['retainedRequestsUnchanged']
    assert root['exactFinalInstructionAndRBXBound'] and root['actualDivisorInferred'] is False
    assert root['extraInputBytesRequested']in(0,4)
    assert root['newRequestCount']==root['retainedRequestCount']+(1 if root['extraInputBytesRequested'] else 0)
    candidate=root['candidate']
    assert candidate['source']==0x14096240f and candidate['instructionBytes']=='f77b24'
    assert candidate['baseRegister']=='RBX' and candidate['displacement']==36 and candidate['operandWidthBytes']==4
    assert candidate['address']==0x14261a214 and candidate['baseValue']==0x14261a1f0
    assert candidate['exactPairedInstruction'] and candidate['sameFinalRegisterState']
    assert candidate['actualDivisor'] is None and candidate['actualDivisorInferred'] is False
    assert proof['dataDecoderOnly'] and proof['requestLimit']==32 and proof['rangeLimit']==4096
    assert proof['bothCopiesByteLimit']==262144 and proof['artifactSHA256']
    for field in ('runtimeChanged','guestExecuted','originalGameExecuted','originalGuestResumed',
                  'phoneUsed','networkUsed','compilerInvoked','newRuntimePermissionsGranted','actualDivisorInferred'):
        assert proof[field] is False,field
    from jsnow_post_stop_requests import DECODER
    assert proof['decoderSHA256']==sha(DECODER)
    merged=read(path.parent/'root-request-plan.json')
    assert merged['schema']=='jsnow.bounded-local-post-stop-signed-div-input/1'
    assert merged['sourceSHA256']==proof['sourceSHA256']['Scripts/jsnow_signed_div_input_requests.py']
    assert merged['retainedRequestsUnchanged'] and merged['extraInputBytesRequested']==root['extraInputBytesRequested']
    assert len(merged['requests'])==root['newRequestCount']
    assert validate_requests(merged['requests'])==root['bothCopiesBytesRequested']==merged['bothCopiesBytesRequested']
    assert merged['signedDivisionInputCandidate']==candidate and merged['actualDivisorInferred'] is False




def stamp():return datetime.now(timezone.utc).isoformat()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('candidate','cache','before','structure','splits','conversions','operand-requests','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--bindings',type=Path,required=True)
    args=parser.parse_args()
    folder,cache_dir,before_dir,structure_dir,split_dir,conversion_dir,operand_requests_dir,out=[getattr(args,n).resolve()for n in
        ('candidate','cache','before','structure','splits','conversions','operand_requests','output')]
    for p in (folder,cache_dir,before_dir,structure_dir,split_dir,conversion_dir,operand_requests_dir,out):p.relative_to(BASE)
    assert cache_dir==before_dir==BASE/'gta-array-compactor-startup-v1'
    assert all(out!=p and p not in out.parents for p in
        (folder,cache_dir,structure_dir,split_dir,conversion_dir,operand_requests_dir,BASE/'registry-runtime-v2'))
    binding_path=args.bindings.resolve();binding_path.relative_to(BASE)
    binding=read(binding_path);core.verify_files(binding_path.parent,binding)
    assert binding['status']=='STRUCTURE_AUDIT_SOURCE_AND_EVIDENCE_BINDINGS_CHECKED_NOT_GAMEPLAY'
    assert binding['candidateReceiptSHA256']==sha(folder/'receipt.json')
    assert binding['planningReceiptSHA256']==sha(Path(read(folder/'receipt.json')['planningPath'])/'receipt.json')
    assert binding['structureReceiptSHA256']==sha(structure_dir/'receipt.json')
    assert binding['candidateAuditSHA256']==read(structure_dir/'receipt.json')['candidateAuditSHA256']
    for name,expected in binding['inputSHA256'].items():
        assert sha(ROOT/name)==expected
    assert not out.exists()
    recipe,cached,before,structure,splits,conversions,operand_requests=[read(p/'receipt.json')for p in
        (folder,cache_dir,before_dir,structure_dir,split_dir,conversion_dir,operand_requests_dir)]
    for p,r in ((folder,recipe),(cache_dir,cached),(before_dir,before),(structure_dir,structure),
                (split_dir,splits),(conversion_dir,conversions),(operand_requests_dir,operand_requests)):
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
    assert recipe['specificCapturedObjectConstructorOnly'] and recipe['allInheritedExtensionsByteIdentical']
    assert recipe['capturedObjectConstructorInstructions']==30 and recipe['capturedObjectConstructorBytes']==104
    assert recipe['capturedDirectCalleeInstructions']==38 and recipe['capturedDirectCalleeBytes']==137
    assert recipe['instructionEmittersChanged'] is False and recipe['emitterScopesChanged'] is False
    assert recipe['admittedExistingUnsupportedStops']==[]
    assert recipe['exactPriorOriginalGuardsPreservedBeforeEmission']
    assert len(recipe['originalGuardRepresentationsRetained'])==4
    assert recipe['guardRepresentationDiagnosisSHA256']==sha(Path(recipe['guardRepresentationDiagnosisPath']))
    assert recipe['missingDependencyValuesInferred'] is False and recipe['existingCheckedFPDataReadUnchanged']
    assert len(recipe['requiredDependencyStops'])==1 and len(recipe['unobservedDependencies'])==2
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
    assert before['result']==read(before_dir/'reentry.stdout') and len(before['result']['apiTrace'])==35459
    assert before['result']['status']==10 and before['result']['resumeAddress']==before['result']['stopAddress']=='0x140a52450'
    assert recipe['captureReceiptSHA256']==sha(before_dir/'receipt.json')
    # This baseline introduced seven independently audited records. Its saved
    # comparison retains 35,452; the new audit establishes all 35,459 as the
    # next prefix. Historical 443/80/102-event proofs remain in that chain.
    assert before['apiDispatchDelta']==7 and len(before['additionalBackendRecords'])==7
    assert before['additionalBackendRecords']==before['result']['apiTrace'][35452:]
    assert before['comparison']['allPriorAPIRecordsCompared']
    assert before['comparison']['priorAPIRecordsCompared']==35452
    assert before['retainedAPITailAuditSHA256']==sha(PREVIOUS_AUDIT)
    audit=read(AUDIT);core.verify_files(AUDIT.parent,audit)
    assert audit['status']=='ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    assert audit['captureReceiptSHA256']==sha(before_dir/'receipt.json')
    assert audit['manifestSHA256']==before['manifestSHA256']
    assert audit['records']==sum(audit['functionCounts'].values())==7
    assert audit['firstNewRecord']==35453 and audit['retainedPrefixRecords']==35459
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
    assert parent==BASE/'gta-observed-array-compactor-code-v1'
    assert out!=parent and parent not in out.parents
    manifest=build_manifest(folder/'prepared/manifest.json',recipe['manifestSHA256'])
    previous=parent_manifest(parent,cached,recipe,manifest)
    parent_full=read(parent/'prepared/manifest.json')
    assert sha(parent/'prepared/manifest.json')==before['manifestSHA256']
    for name in ('offlineCompilerExtension','unsignedDiv32Extension','packedIntegerFloatSiteExtension',
                 'packedDoubleIntegerExtension','memoryUnpackExtension',
                 'signedDivMemory32Extension','capturedPackedIntFloatExtension'):
        assert current[name]==parent_full[name],name
    baseline_prefix=compare(before['result'],before['result'],current)
    assert baseline_prefix['allPriorAPIRecordsCompared'] and baseline_prefix['priorAPIRecordsCompared']==35459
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
    sources=('Scripts/observe_jsnow_object_constructor_candidate_v3.py',
             'Scripts/prepare_jsnow_object_constructor_batch_v3.py','Scripts/audit_jsnow_object_constructor_batch_v3.py',
             'Scripts/plan_jsnow_stopped_object_constructor_v2.py',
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
        retainedAPITailAuditSHA256=sha(AUDIT),baselineFullRetainedPrefixProof=baseline_prefix,
        harnessSHA256=cached['harnessSHA256'],
        sourceSHA256={n:sha(ROOT/n)for n in sources},frozenBaselineSourceSHA256=before['sourceSHA256'],
        commands=[],builtTranslationObjectsSHA256={},reusedTranslationObjectsSHA256={},
        actualCompiledSourceRoot=str(runtime),originalEntryRestarted=True,guestCheckpointRestored=False,
        originalGuestInstructionsSkipped=0,originalGamePatched=False,liveByteGuardsRequired=True,
        compiledRuntimeChanged=False,wholeNewFunctionBehaviorQualified=False,
        inheritedSignedDivMemory32QualificationRetained=True,
        inheritedCapturedPackedIntFloatQualificationRetained=True,
        capturedObjectConstructorUsesExistingEmittersOnly=True,
        instructionEmittersChanged=False,emitterScopesChanged=False,
        allSevenInheritedExtensionsByteIdentical=True,
        originalDivisorObservedBeforeRestart=False,originalMXCSRObserved=False,
        divideExceptionDeliveryImplemented=False,readOnlyOperandRequestsSeparatelyQualified=True,
        baselineAPIDispatchDelta=7,retainedPrefixRecordsAtRestart=35459,
        baselineNewAPIRecordsIndependentlyAudited=True,readOnlyOperandRequestCapsUnchanged=True,
        batchAdmissionIsBoundedObservationOnly=True,allEarlierSupportedInstructionDescriptionsPreserved=True,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    evidence=[p/'receipt.json'for p in (folder,cache_dir,structure_dir,split_dir,conversion_dir,operand_requests_dir)]
    evidence.extend([binding_path,AUDIT,PREVIOUS_AUDIT,before_dir/'reentry.stdout',parent/'receipt.json',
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
