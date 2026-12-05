#!/usr/bin/env python3
"""Replay only the qualified original six-byte qword clear and return.

Optional local diagnostics run after the final guest stop, never as a game
command channel. The original global execution/deadline bounds are retained.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import time

import check_jsnow_constructor_batch_model as core
from replay_jsnow_initializer_followup import compare_prefix
from check_jsnow_initializer_followup_api_tail import records as compare_tail

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
PRIOR = BASE/'gta-owner-link-startup-retry-v1'
RUN_SOURCE = BASE/'gta-owner-link-startup-v1'
FOLDER = BASE/'gta-qword-clear-code-v1'
BUILD = BASE/'gta-object-reset-startup-v1'


def stamp():
    return datetime.now(timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    before = read(PRIOR/'receipt.json')
    core.verify_files(PRIOR, before)
    assert before['status'] == 'ORIGINAL_GTA_OWNER_LINK_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert before['stage']=='complete' and before['comparison']['allPriorAPIRecordsCompared']
    assert before['comparison']['priorAPIRecordsCompared']==33105
    assert before['nativeBudgetDelta']==94792 and before['apiDispatchDelta']==301 and len(before['additionalBackendRecords'])==301
    assert before['previousStartupReceiptSHA256']==sha(BASE/'gta-type-factory-startup-v1/receipt.json')
    assert before['result']['status'] == 10 and before['result']['resumeAddress'] == before['result']['stopTarget'] == '0x1413a8e68'
    assert (before['instructionCeiling'], before['nativeWallSeconds'], before['processDeadlineSeconds'],
            before['targetFollowupInstructions']) == (18000000000, 1485, 1500, 4000000)
    attempt_path=BASE/'gta-object16-startup-v1/receipt.json'
    attempt=read(attempt_path);core.verify_files(attempt_path.parent,attempt)
    assert attempt['status']=='INCOMPLETE' and attempt['result']['apiTraceTruncated']
    assert attempt['result']['resumeAddress']=='0x140746c34' and len(attempt['result']['apiTrace'])==32768
    assert not attempt['result']['interpreterInstructions'] and not attempt['result']['observationWallLimitReached']
    prefix_path=BASE/'object16-prefix-reconciliation-v1.json'
    prefix_proof=read(prefix_path)
    assert prefix_proof['status']=='PRIOR_PREFIX_ONLY_COMPARED_FULL_TRACE_INCOMPLETE_NOT_GAMEPLAY'
    assert prefix_proof['all32506PriorAPIRecordsComparedWithinExplicitPrefix']
    for name,digest in {**prefix_proof['sourceSHA256'],**prefix_proof['evidenceSHA256']}.items():
        assert sha(ROOT/name)==digest
    recorder_path=BASE/'object16-trace-capacity-qualified-v1/receipt.json'
    recorder=read(recorder_path);core.verify_files(recorder_path.parent,recorder)
    assert recorder['status']=='OBJECT16_40960_REAL_RECORDING_SLOTS_AND_UNCHANGED_OBSERVER_BEHAVIOR_QUALIFIED_NOT_GAMEPLAY'
    assert recorder['actualIncompleteCaptureReceiptSHA256']==sha(attempt_path)
    assert recorder['originalCapacity']==32768 and recorder['candidateCapacity']==40960
    assert recorder['candidateHeaderSHA256']==before['compiledObserverSourceSHA256']['header']
    assert recorder['candidateSourceSHA256']==before['compiledObserverSourceSHA256']['source']
    assert recorder['jsonSafety']['mainObservationLimitBytes']==67108864
    from jsnow_target_membership import derive
    membership_path=BASE/'target-membership-qualified-v2/receipt.json'
    membership=read(membership_path);core.verify_files(membership_path.parent,membership)
    assert membership['status']=='TARGET_MEMBERSHIP_ACTUAL_CORE_AND_GTA_TABLE_ORACLES_QUALIFIED_NOT_GAMEPLAY'
    assert membership['manifestSHA256']==sha(BASE/'gta-hash-insert-code-v3/prepared/manifest.json')
    assert derive((BUILD/'sources/jsnow/Windows/PreparedPE.c').read_text())==(ROOT/'jsnow/Windows/PreparedPE.c').read_text()
    for name in ['jsnow/Windows/PreparedPE.c','jsnow/Windows/PreparedTargetMembership.h']:
        assert membership['sourceSHA256'][name]==sha(ROOT/name)
    recipe = read(FOLDER/'receipt.json')
    core.verify_files(FOLDER, recipe)
    assert recipe['status'] == 'MATCHED_CURRENT_QWORD_CLEAR_WITH_EXISTING_EMITTERS_PREPARED_NOT_EXECUTED'
    qp = BASE/'qword-clear-qualified-v3/receipt.json'
    qualification = read(qp)
    core.verify_files(qp.parent, qualification)
    assert qualification['preparationReceiptSHA256'] == sha(FOLDER/'receipt.json')
    assert qualification['status'] == 'CURRENT_QWORD_CLEAR_INTEL_DEFINED_FLAGS_REJECTIONS_ROUTING_AND_ARM64_QUALIFIED_NOT_GAMEPLAY'
    hp = BASE/'post-stop-host-qualified-v2/receipt.json'
    host_proof = read(hp)
    core.verify_files(hp.parent, host_proof)
    assert host_proof['status'] == 'OPTIONAL_ACTUAL_HOST_WITH_OWNED_PE_DEFAULT_ARGV_READ_EOF_AND_PUBLIC_STATE_QUALIFIED_NOT_GAMEPLAY'
    tail_path = BASE/'header-initializer-api-tail-qualified-v1.json'
    tail = read(tail_path)
    core.verify_files(tail_path.parent, tail)
    assert tail['captureReceiptSHA256'] == sha(BASE/'gta-header-initializer-startup-v1/receipt.json')
    known_path = BASE/'settings-tail-api-tail-qualified-v1.json'
    known_tail = read(known_path)
    core.verify_files(BASE, known_tail)
    assert known_tail['status'] == 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    assert known_tail['captureReceiptSHA256'] == sha(BASE/'gta-settings-tail-startup-v1/receipt.json')
    assert known_tail['records'] == 390
    current_known_path = BASE/'word-initializer-api-tail-qualified-v1.json'
    current_known_tail = read(current_known_path)
    core.verify_files(BASE, current_known_tail)
    assert current_known_tail['status'] == 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    assert current_known_tail['captureReceiptSHA256'] == sha(BASE/'gta-word-initializer-startup-v1/receipt.json')
    assert current_known_tail['records'] == 417
    extended_tail_path=BASE/'empty-format-api-tail-qualified-v2.json'
    extended_tail=read(extended_tail_path)
    core.verify_files(BASE,extended_tail)
    assert extended_tail['captureReceiptSHA256']==sha(BASE/'gta-empty-format-startup-v1/receipt.json')
    assert before['extended180TailQualificationSHA256']==sha(extended_tail_path)
    assert extended_tail['status']=='EMPTY_FORMAT_180_ACTUAL_API_RECORDS_FLS_LIFETIME_AND_LAST_ERROR_AUDITED_NOT_GAMEPLAY'
    assert extended_tail['proof']['records']==180
    from check_jsnow_empty_format_api_tail import records as compare180
    lock_tail_path=BASE/'conditional-lock-api-tail-qualified-v1.json'
    lock_tail=read(lock_tail_path);core.verify_files(BASE,lock_tail)
    assert lock_tail['captureReceiptSHA256']==sha(BASE/'gta-conditional-lock-startup-v2/receipt.json') and lock_tail['records']==3
    assert lock_tail['status']=='ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    insert_tail_path=BASE/'hash-insert-api-tail-qualified-v1.json'
    insert_tail=read(insert_tail_path);core.verify_files(BASE,insert_tail)
    assert insert_tail['captureReceiptSHA256']==sha(BASE/'gta-hash-insert-indexed-startup-v1/receipt.json') and insert_tail['records']==4
    assert insert_tail['status']=='ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    unlock_tail_path=BASE/'conditional-unlock-api-tail-qualified-v1.json'
    unlock_tail=read(unlock_tail_path);core.verify_files(BASE,unlock_tail)
    assert unlock_tail['captureReceiptSHA256']==sha(BASE/'gta-conditional-unlock-startup-v1/receipt.json') and unlock_tail['records']==2
    assert unlock_tail['status']=='ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    lookup_tail_path=BASE/'hash-lookup-api-tail-qualified-v1.json'
    lookup_tail=read(lookup_tail_path);core.verify_files(BASE,lookup_tail)
    assert lookup_tail['captureReceiptSHA256']==sha(BASE/'gta-hash-lookup-startup-v1/receipt.json') and lookup_tail['records']==48
    assert lookup_tail['status']=='ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    calendar_tail_path=BASE/'leap-year-api-tail-qualified-v2.json'
    calendar_tail=read(calendar_tail_path);core.verify_files(BASE,calendar_tail)
    assert calendar_tail['captureReceiptSHA256']==sha(BASE/'gta-leap-year-startup-v2/receipt.json') and calendar_tail['records']==585
    assert calendar_tail['status']=='LEAP_YEAR_585_API_RECORDS_AND_OBSERVABLE_RESIZE_HISTORY_AUDITED_NOT_GAMEPLAY'
    from check_jsnow_leap_year_api_tail import records as compare585
    object_tail_path=BASE/'object16-api-tail-qualified-v1.json'
    object_tail=read(object_tail_path);core.verify_files(BASE,object_tail)
    assert object_tail['status']=='OBJECT16_FULL_NEW_API_TAIL_CONTRACTS_AUDITED_NOT_GAMEPLAY'
    assert object_tail['captureReceiptSHA256']==sha(BASE/'gta-object16-startup-v2/receipt.json')
    assert object_tail['fullNewTailAudited'] and not object_tail['fullTraceTruncated']
    assert object_tail['records']==32919-32506
    for name,digest in object_tail['evidenceSHA256'].items():assert sha(ROOT/name)==digest
    from check_jsnow_object16_api_tail import check as check_object_tail
    owner_tail_path = BASE/'owner-buffers-api-tail-qualified-v1.json'
    owner_tail = read(owner_tail_path); core.verify_files(BASE,owner_tail)
    assert owner_tail['status'] == 'OWNER_BUFFERS_184_ACTUAL_API_RECORDS_TYPED_CONTRACTS_AUDITED_NOT_GAMEPLAY'
    assert owner_tail['captureReceiptSHA256'] == sha(BASE/'gta-owner-buffers-reset-startup-retry-v1/receipt.json') and owner_tail['records'] == 184
    assert owner_tail['fullNewTailAudited'] and len(before['result']['apiTrace']) == 33406
    for name,digest in owner_tail['evidenceSHA256'].items(): assert sha(ROOT/name) == digest
    factory_tail_path=BASE/'type-factory-api-tail-qualified-v1.json'
    factory_tail=read(factory_tail_path);core.verify_files(BASE,factory_tail)
    assert factory_tail['captureReceiptSHA256']==sha(BASE/'gta-type-factory-startup-v1/receipt.json')and factory_tail['records']==2
    assert factory_tail['functionCounts']==dict(EnterCriticalSection=1,LeaveCriticalSection=1)
    latest_tail_path=BASE/'owner-link-api-tail-qualified-v1.json'
    latest_tail=read(latest_tail_path);core.verify_files(BASE,latest_tail)
    assert latest_tail['captureReceiptSHA256']==sha(PRIOR/'receipt.json') and latest_tail['records']==301
    assert latest_tail['status']=='ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    import types
    import check_jsnow_object16_api_tail as retained_object_model
    owner_namespace = dict(retained_object_model.__dict__,FIRST=32919)
    owner_check = types.FunctionType(retained_object_model.check.__code__,owner_namespace)

    from jsnow_post_stop_host import harness, original_harness, REQUIRED_HEADERS, FLAG
    from jsnow_post_stop_requests import validate_requests, TITLE_IMAGE_BASE, TITLE_IMAGE_BYTES
    from jsnow_startup_input_requests import plan
    requests_proof_path = BASE/'startup-input-request-plan-qualified-v1.json'
    requests_proof = read(requests_proof_path)
    assert requests_proof['status'] == 'RETAINED_BOUNDED_PLANNER_PLUS_ORIGINAL_RIP_INPUT_CANDIDATES_QUALIFIED_NOT_GAMEPLAY'
    assert requests_proof['captureReceiptSHA256'] == sha(BASE/'gta-record-array-startup-v1/receipt.json')
    for name, digest in requests_proof['sourceSHA256'].items():
        assert sha(ROOT/name) == digest
    candidate = harness(original_harness())
    assert candidate == (RUN_SOURCE/'OwnedStartupConsumer.c').read_text()
    # The integration qualification must bind these exact source bytes.
    import hashlib
    assert hashlib.sha256(candidate.encode()).hexdigest() == host_proof['derivedHarnessSHA256']
    from jsnow_replay_cache import build_manifest, parent_manifest, same_unit, object_cache
    cache_proof_path=BASE/'immediate-parent-cache-qualified-v5/receipt.json'
    cache_proof=read(cache_proof_path);core.verify_files(cache_proof_path.parent,cache_proof)
    assert cache_proof['status']=='IMMEDIATE_PARENT_SOURCE_REUSE_REVERT_AND_REJECTION_POLICY_QUALIFIED_NOT_GAMEPLAY'
    manifest=build_manifest(FOLDER/'prepared/manifest.json',recipe['manifestSHA256'])
    prior_folder=BASE/'gta-owner-link-code-v1'
    prior_manifest=parent_manifest(prior_folder,before,recipe,manifest)
    assert manifest['imageBytes'] == TITLE_IMAGE_BYTES
    original_path = Path(before['localInputBinding']['files'][0]['localPreparationFile'])
    with original_path.open('rb') as source:
        source.seek(0x3c)
        pe_offset = struct.unpack('<I', source.read(4))[0]
        source.seek(pe_offset+24)
        assert source.read(2) == b'\x0b\x02'
        source.seek(pe_offset+48)
        assert struct.unpack('<Q', source.read(8))[0] == TITLE_IMAGE_BASE
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(name.strip()).name in busy for name in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out = args.output.resolve()
    out.relative_to(BASE)
    out.mkdir(exist_ok=False)
    excluded = {'result', 'comparison', 'artifactSHA256', 'failure', 'additionalBackendRecords',
                'builtTranslationObjectsSHA256', 'reusedTranslationObjectsSHA256', 'commands',
                'nativeBudgetDelta', 'apiDispatchDelta', 'priorTwoMillionCPUCheckpointCompared',
                'interruptedReceiptPath','interruptedReceiptSHA256','interruptedReceiptPreserved',
                'interruptedArtifactsSHA256','originalProcessExitStatusKnown','originalObserverElapsedSecondsKnown',
                'originalObserverFinalizationCompleted','recordedChildClosureValidated','reconciledUTC',
                'knownTailProof','knownTailRejectedControls',
                'truncatedAttemptTailSemanticComparisonPending',
                'buildReusedNotRerun','hostBuildExecuted','reusedBuildReceiptSHA256','hostSleepEvidenceSHA256',
                'interruptedRunUsedAsProgressEvidence','reusedHostPath','previousLinkElapsedSeconds',
                'buildProvenanceSHA256','commandRecordMeaning'}
    excluded.update({'incompleteAttemptReceiptSHA256','incompleteAttemptPath','incompleteAttemptUsedAsProgressEvidence','partialPrefixComparisonSHA256'})
    report = {key:value for key, value in before.items() if key not in excluded and not key.endswith('ElapsedSeconds')}
    sources = ('Scripts/replay_jsnow_qword_clear.py', 'Scripts/check_jsnow_object16_api_tail.py', 'Scripts/check_jsnow_object16_trace_capacity.py', 'Scripts/jsnow_replay_cache.py', 'Scripts/check_jsnow_leap_year_api_tail.py', 'Scripts/jsnow_target_membership.py', 'jsnow/Windows/PreparedPE.c', 'jsnow/Windows/PreparedTargetMembership.h', 'Scripts/jsnow_startup_input_requests.py', 'Scripts/jsnow_post_stop_host.py',
               'Scripts/jsnow_post_stop_requests.py', 'Scripts/check_jsnow_initializer_followup_api_tail.py', 'Scripts/check_jsnow_field_reset_api_tail.py','Scripts/check_jsnow_record_array_api_tail.py','Scripts/audit_jsnow_known_api_tail.py','Scripts/check_jsnow_empty_format_api_tail.py')
    report.update(status='BUILDING_ORIGINAL_GTA_QWORD_CLEAR_CONTINUATION', stage='validating-cache', startedUTC=stamp(), finishedUTC=None,
        previousStartupReceiptSHA256=sha(PRIOR/'receipt.json'), preparedReceiptSHA256=sha(FOLDER/'receipt.json'),
        previousObject16TailQualificationSHA256=sha(object_tail_path),
        manifestSHA256=sha(FOLDER/'prepared/manifest.json'), qwordClearQualificationSHA256=sha(qp), previousOwner301TailQualificationSHA256=sha(latest_tail_path), previousFactoryTailQualificationSHA256=sha(factory_tail_path), previousOwner184TailQualificationSHA256=sha(owner_tail_path), previousOwnerLinkContinuationReceiptSHA256=sha(PRIOR/'receipt.json'), previousCalendarTailQualificationSHA256=sha(calendar_tail_path), immediateParentCacheQualificationSHA256=sha(cache_proof_path), buildOnlyManifestProjection=True, fullComparisonManifestDeferred=True, previousLookupTailQualificationSHA256=sha(lookup_tail_path), previousInsertionTailQualificationSHA256=sha(insert_tail_path), previousUnlockTailQualificationSHA256=sha(unlock_tail_path),
        incompleteObject16AttemptReceiptSHA256=sha(attempt_path),
        incompleteAttemptPreserved=True, missingTailReconstructed=False,
        prefixOnlyReconciliationSHA256=sha(prefix_path),
        observerCapacityQualificationSHA256=sha(recorder_path), diagnosticObserverCapacity=40960,
        diagnosticObserverBytes=recorder['candidateRecorderBytes'],
        compiledObserverSourceSHA256=dict(header=recorder['candidateHeaderSHA256'],source=recorder['candidateSourceSHA256']),
        onlyObserverCapacityChangedSinceObject16Attempt=False, coverageUnchangedFromTruncatedAttempt=False,
        diagnosticDataStructureLayoutChanged=False, mainObservationByteLimitUnchanged=True,
        optionalPostStopHostQualificationSHA256=sha(hp), apiTailQualificationSHA256=sha(tail_path),
        postStopRequestPlanQualificationSHA256=sha(requests_proof_path), known390TailQualificationSHA256=sha(known_path), known417TailQualificationSHA256=sha(current_known_path), extended180TailQualificationSHA256=sha(extended_tail_path),
        sourceSHA256={**before['sourceSHA256'], **{name:sha(ROOT/name) for name in sources}},
        commands=[], executedCommands=[], reusedCommandProvenance=before['commands'],
        buildReusedNotRerun=False, hostBuildExecuted=False,
        preflightProvenanceCorrectionReceiptSHA256=sha(BASE/'nullable-slot-replay-preflight-aborted-v1/receipt.json'),
        builtTranslationObjectsSHA256={}, reusedTranslationObjectsSHA256={},
        harnessUnchanged=True, harnessUnchangedFromPrevious=True, harnessChange=None,
        guestExecutionCoverageChanged=True, preparedCodeChanged=True, originalEntryRestarted=True,
        originalGuestInstructionsSkipped=0, guestCheckpointRestored=False, compiledRuntimeChanged=False,
        activeRuntimeChanged=False, originalGamePatched=False, liveByteGuardsRequired=True,
        actualCompiledSourceRoot=str(out/'runtime-sources'), optionalPostStopReads=True,
        membershipQualificationSHA256=sha(membership_path),targetMembershipOptimizationOnly=True,
        fullGameSpeedImprovementNotYetMeasured=True,
        startupComplete=False, graphicsInitialized=False, gameFrameProduced=False, gameplayQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False,
        additionalNativeExecutionObserved=False, newExecutionProgress=False,
        sameStopEvidenceAcquisitionOnly=False,
        observationLimitsUnchangedFromPrevious=True,
        hostNativeBoundsUnchanged=True, nativeCeilingAndDeadlinesUnchanged=True,
        unknownDirectCalleesImplemented=False, ownedResultsNotSubstitutedIntoGame=True,
        actualCriticalSectionBackendUnchanged=True, importModelsLinkedIntoGame=False, calleeModelsLinkedIntoGame=False)
    lane = ROOT/'Reports/local/wine-pipeline.log'
    awake = None
    process = None
    def store():
        (out/'receipt.json').write_text(json.dumps(report, indent=2)+'\n')
    def run(command, label, timeout):
        command = list(map(str, command))
        report['commands'].append(command)
        report['executedCommands'].append(command)
        report['stage'] = label
        store()
        started = time.monotonic()
        with (out/(label+'.stdout')).open('w') as stdout, (out/(label+'.stderr')).open('w') as stderr:
            subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, check=True, timeout=timeout)
        report[label+'ElapsedSeconds'] = time.monotonic()-started
    with lane.open('a') as stream:
        stream.write('\nJSNOW QWORD CLEAR sole build/run lane '+out.name+'\n')
    try:
        power = subprocess.check_output(['pmset', '-g', 'batt'], text=True)
        report['hostPowerSourceObservation'] = power
        hold = ['/usr/bin/caffeinate', '-d', '-i', *(['-s'] if 'AC Power' in power else []), '-w', str(os.getpid())]
        awake = subprocess.Popen(hold, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        report['hostPowerAssertionCommand'] = hold
        host = out/'OwnedStartupConsumer.c'
        host.write_text(candidate)
        report['harnessSHA256'] = sha(host)
        for name in REQUIRED_HEADERS:
            target = out/'sources'/name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT/name).read_bytes())
        # Retain the already qualified four-million diagnostic policy verbatim.
        stage_header = 'Tests/PreparedStartupRngWindow.h'
        stage = out/'sources'/stage_header
        stage.write_bytes((RUN_SOURCE/'sources'/stage_header).read_bytes())
        assert sha(stage)==before['diagnosticStageHeaderSHA256']
        # The only runtime change is the separately checked reversible lookup
        # derivation. Other source/header bytes remain the frozen runtime's.
        runtime=out/'runtime-sources'
        subprocess.run(['cp','-pcR',BUILD/'sources',runtime],check=True)
        for name in ['jsnow/Windows/PreparedPE.c','jsnow/Windows/PreparedTargetMembership.h']:
            target=runtime/name;target.write_bytes((ROOT/name).read_bytes())
        report['compiledRuntimeSourceSHA256']={**before['compiledRuntimeSourceSHA256'],
            **{name:sha(runtime/name)for name in ['jsnow/Windows/PreparedPE.c','jsnow/Windows/PreparedTargetMembership.h']}}
        for name in ('Tests/PreparedStartupObserverExpanded.h','Tests/PreparedStartupObserverExpanded.c'):
            target=runtime/name
            target.write_bytes((recorder_path.parent/'sources'/name).read_bytes())
            report['compiledRuntimeSourceSHA256'][name]=sha(target)
        assert sha(runtime/'Tests/PreparedStartupObserverExpanded.h')==recorder['candidateHeaderSHA256']
        assert sha(runtime/'Tests/PreparedStartupObserverExpanded.c')==recorder['candidateSourceSHA256']
        for name,digest in report['compiledRuntimeSourceSHA256'].items():assert sha(runtime/name)==digest
        store()
        objects = []
        flags = ['-std=c11', '-O3', '-flto=thin', '-Wall', '-Wextra', '-Werror',
                 '-I', BUILD/'sources/jsnow/Windows', '-I', BUILD/'sources/Tests']
        cache = object_cache(before,prior_manifest,flags)
        report['cachedCompileCommandsAndOwnersChecked']=True
        report['historicalCompilerBinaryIdentityKnown']=False
        for name, digest in manifest['translationUnits'].items():
            source = FOLDER/'prepared'/name
            assert sha(source) == digest
            cached = cache.get(source.stem)
            if cached and same_unit(name,manifest,prior_manifest):
                path, expected = cached
                assert sha(path) == expected
                report['reusedTranslationObjectsSHA256'][str(path)] = expected
            else:
                path = out/(source.stem+'.o')
                if name == 'PreparedImage.S':
                    command=['xcrun','clang','-Wa,-I'+str(source.parent),'-c',source,'-o',path]
                else:
                    options = flags if name == 'PreparedEntry.c' else [arg for arg in flags if arg != '-flto=thin']
                    command=['xcrun', 'clang', *options, '-Djn_prepared_budget=jn_startup_observed_budget',
                             '-c', source, '-o', path]
                run(command, source.stem+'-build', 180)
                report['builtTranslationObjectsSHA256'][str(path)] = sha(path)
            objects.append(path)
        old_command = next(c for c in before['commands'] if '-o' in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        old_objects = {str(value[0]) for value in cache.values()}
        link_cache=ROOT/'Reports/local/jsnow-thinlto-cache'
        link_cache.mkdir(mode=0o700,exist_ok=True)
        report['incrementalLinkCache']={'path':str(link_cache),'previousLinkSeconds':read(RUN_SOURCE/'receipt.json')['host-buildElapsedSeconds'],'previousLinkReceiptSHA256':sha(RUN_SOURCE/'receipt.json'),'gameBehaviorChanged':False}
        command, inserted = [], False
        for arg in old_command:
            if arg in old_objects:
                if not inserted:
                    command.extend(map(str, objects))
                    inserted = True
                continue
            if arg == str(Path(before['actualCompiledSourceRoot'])/'jsnow/Windows/PreparedPE.c'):
                arg = str(runtime/'jsnow/Windows/PreparedPE.c')
            if arg == str(Path(before['actualCompiledSourceRoot'])/'Tests/PreparedStartupObserverExpanded.c'):
                arg=str(runtime/'Tests/PreparedStartupObserverExpanded.c')
            if arg == str(RUN_SOURCE/'OwnedStartupConsumer.c'):
                arg = str(host)
            if arg == str(RUN_SOURCE/'sources/Tests'):
                arg = str(out/'sources/Tests')
            command.append(arg)
        assert inserted
        command[2:2] = ['-I', str(runtime/'jsnow/Windows'), '-I', str(out/'sources/Tests'),
                        '-I', str(runtime/'Tests'), '-I', str(out)]
        # Quoted includes first search a source's directory. The observer source
        # itself must move with the new header; -I alone cannot override it.
        assert str(runtime/'Tests/PreparedStartupObserverExpanded.c') in command
        assert recorder['actualObserverSource'] not in command
        from check_jsnow_object16_trace_capacity import includes,resolve_header
        include_paths=includes(command)
        expected_header=(runtime/'Tests/PreparedStartupObserverExpanded.h').resolve()
        assert resolve_header(host,'PreparedStartupObserverExpanded.h',include_paths)==expected_header
        assert resolve_header(runtime/'Tests/PreparedStartupObserverExpanded.c','PreparedStartupObserverExpanded.h',include_paths)==expected_header
        report['actualObserverAndConsumerHeaderResolutionVerified']=True
        assert resolve_header(host,'PreparedStartupRngWindow.h',include_paths)==stage.resolve()
        report['actualDiagnosticStageHeaderResolution']={
            'path':str(stage.resolve()),'sha256':sha(stage),'verified':True}
        command[2:2] = ['-Wl,-cache_path_lto,'+str(link_cache),'-Wl,-max_relative_cache_size_lto,10']
        command[command.index('-o')+1] = str(out/'owned-startup')
        assert sha(before['backendObjectPath']) == before['backendObjectSHA256']
        run(command, 'host-build', report['hostBuildDeadlineSeconds'])
        report['hostBuildExecuted'] = True
        report['hostSHA256'] = sha(out/'owned-startup')
        command = list(before['commands'][-1])
        assert Path(command[0]).name == 'caffeinate'
        command[2] = str(out/'owned-startup')
        assert command[-1] == FLAG
        report['commands'].append(command)
        report['executedCommands'].append(command)
        report['status'] = 'RUNNING_ORIGINAL_GTA_QWORD_CLEAR_CONTINUATION'
        report['stage'] = 'reentry'
        store()
        started = time.monotonic()
        # Keep stdout a regular file: the child flushes its main JSON before
        # the bounded read window. Parent sends only locally justified READs.
        host_output = out/'host.stdout'
        with host_output.open('wb') as stdout, (out/'reentry.stderr').open('wb') as stderr:
            process = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.PIPE, stdout=stdout, stderr=stderr,
                                       start_new_session=True)
            buffer = bytearray()
            main_line = None
            sent = False
            with host_output.open('rb') as published:
                while True:
                    if time.monotonic()-started > report['processDeadlineSeconds']:
                        raise subprocess.TimeoutExpired(command, report['processDeadlineSeconds'])
                    block = published.read(1048576)
                    if block:
                        buffer.extend(block)
                        if len(buffer) > 67108864:
                            raise ValueError('Bounded main observation exceeds64MiB')
                        if not sent and b'\n' in buffer:
                            boundary = buffer.index(b'\n')+1
                            main_line = bytes(buffer[:boundary])
                            raw = json.loads(main_line)
                            # Preserve the actual stop even if acquisition
                            # planning rejects a boundary outside its profile.
                            (out/'reentry.stdout').write_bytes(main_line)
                            report['result'] = raw
                            report['stage'] = 'guest-stopped-post-stop-diagnostics'
                            store()
                            try:
                                acquisition = plan(raw)
                            except ValueError as error:
                                acquisition = dict(status='POST_STOP_REQUEST_PLAN_REJECTED_NO_READS_SENT',
                                                   requests=[], error=str(error))
                            validate_requests(acquisition['requests'])
                            (out/'post-stop-request-plan.json').write_text(json.dumps(acquisition, indent=2)+'\n')
                            lines = ''.join('READ '+hex(item['address'])+' '+str(item['bytes'])+'\n'
                                            for item in acquisition['requests'])
                            process.stdin.write(lines.encode())
                            process.stdin.close()
                            sent = True
                    elif process.poll() is not None:
                        break
                    else:
                        time.sleep(0.1)
            assert process.wait(timeout=5) == 0
        report['reentryElapsedSeconds'] = time.monotonic()-started
        assert sent and main_line is not None
        (out/'reentry.stdout').write_bytes(main_line)
        raw = json.loads(main_line)
        trailing = bytes(buffer[len(main_line):])
        (out/'post-stop-responses.jsonl').write_bytes(trailing)
        responses = [json.loads(line) for line in trailing.splitlines()]
        assert responses and responses[-1]['postStopReadsClosure']
        closure = responses[-1]
        assert closure['closed'] and closure['pumpStatus'] == 0
        assert closure['cpuResultAndSnapshotUnchanged'] and not closure['guestExecutionResumed']
        requests = acquisition['requests']
        reads = [record for record in responses if record.get('accepted')]
        assert len(reads) == len(requests) == closure['requests']
        for sequence, (request, response) in enumerate(zip(requests, reads, strict=True), 1):
            assert response['sequence'] == sequence
            for name in ('first', 'second'):
                assert response[name]['address'] == hex(request['address'])
                assert response[name]['bytes'] == request['bytes']
        report['postStopReads'] = dict(planSHA256=sha(out/'post-stop-request-plan.json'), closure=closure,
            matchedReadableRanges=sum(record['matchedReadableCopies'] for record in reads),
            responseSHA256=sha(out/'post-stop-responses.jsonl'), actualGuestStateResumed=False)
        report['result'] = raw
        assert not raw['interpreterInstructions'] and not raw['apiTraceTruncated']
        assert raw['followupInstructionLimit'] == 4000000 and raw['instructionCeiling'] == 18000000000
        assert not raw['observationWallLimitReached']
        from check_jsnow_record_array_api_tail import records as compare593
        from check_jsnow_field_reset_api_tail import records as compare56
        from audit_jsnow_known_api_tail import model
        _,compare7=model(30556,tail['functionCounts'])
        _,compare314=model(30563,read(BASE/'gta-extended-header-reconciled-v1/receipt.json')['knownTailProof']['functionCounts'])
        _,compare390=model(30877,known_tail['functionCounts'])
        _,compare417=model(31267,current_known_tail['functionCounts'])
        _,compare3=model(31864,lock_tail['functionCounts'])
        _,compare4=model(31867,insert_tail['functionCounts'])
        _,compare2=model(31871,unlock_tail['functionCounts'])
        _,compare48=model(31873,lookup_tail['functionCounts'])
        before_raw=before['result']
        prefix=lambda value,count:dict(value,apiTrace=value['apiTrace'][:count])
        manifest = read(FOLDER/'prepared/manifest.json')
        assert sha(FOLDER/'prepared/manifest.json') == recipe['manifestSHA256']
        report['comparison'] = dict(earlier29654=compare_prefix(before_raw, raw, manifest),
            next253=compare_tail(prefix(before_raw,29907),prefix(raw,29907),manifest),
            next56=compare56(prefix(before_raw,29963),prefix(raw,29963),manifest),
            next593=compare593(prefix(before_raw,30556),prefix(raw,30556),manifest),
            next7=compare7(prefix(before_raw,30563),prefix(raw,30563),manifest),
            next314=compare314(prefix(before_raw,30877),prefix(raw,30877),manifest),
            next390=compare390(prefix(before_raw,31267),prefix(raw,31267),manifest),
            next417=compare417(prefix(before_raw,31684),prefix(raw,31684),manifest),
            all30877PriorAPIRecordsCompared=True,all31267PriorAPIRecordsCompared=True,next180=compare180(prefix(before_raw,31864),prefix(raw,31864),manifest),
            all31684PriorAPIRecordsCompared=True,all31864PriorAPIRecordsCompared=True,
            next3=compare3(prefix(before_raw,31867),prefix(raw,31867),manifest),all31867PriorAPIRecordsCompared=True,
            next4=compare4(prefix(before_raw,31871),prefix(raw,31871),manifest),all31871PriorAPIRecordsCompared=True,
            next2=compare2(prefix(before_raw,31873),prefix(raw,31873),manifest),all31873PriorAPIRecordsCompared=True,
            next48=compare48(prefix(before_raw,31921),prefix(raw,31921),manifest),all31921PriorAPIRecordsCompared=True,
            next585=compare585(prefix(before_raw,32506),prefix(raw,32506),manifest),all32506PriorAPIRecordsCompared=True)
        from audit_jsnow_known_api_tail import model as known_model
        prior_count=len(before_raw['apiTrace'])
        left=check_object_tail(prefix(before_raw,32919),manifest,object_tail['functionCounts'])
        right=check_object_tail(prefix(raw,32919),manifest,object_tail['functionCounts'])
        assert left==right
        compare_object_tail=known_model(32506,object_tail['functionCounts'])[1]
        report['comparison']['nextObject16']=compare_object_tail(prefix(before_raw,32919),prefix(raw,32919),manifest)
        owner_left=owner_check(prefix(before_raw,33103),manifest,owner_tail['functionCounts'])
        owner_right=owner_check(prefix(raw,33103),manifest,owner_tail['functionCounts'])
        assert owner_left==owner_right
        compare_owner_tail=known_model(32919,owner_tail['functionCounts'])[1]
        report['comparison']['nextOwner184']=compare_owner_tail(prefix(before_raw,33103),prefix(raw,33103),manifest)
        report['comparison']['all32919PriorAPIRecordsCompared']=True
        compare_factory_tail=known_model(33103,factory_tail['functionCounts'])[1]
        report['comparison']['nextFactory2']=compare_factory_tail(prefix(before_raw,33105),prefix(raw,33105),manifest)
        report['comparison']['all33103PriorAPIRecordsCompared']=True
        _,compare301=known_model(33105,latest_tail['functionCounts'])
        report['comparison']['nextOwner301']=compare301(before_raw,prefix(raw,prior_count),manifest)
        report['comparison']['all33105PriorAPIRecordsCompared']=True
        report['comparison']['allPriorAPIRecordsCompared']=True
        report['comparison']['priorAPIRecordsCompared']=prior_count
        report.update(status='ORIGINAL_GTA_QWORD_CLEAR_CONTINUATION_OBSERVED_NOT_GAMEPLAY',
            nativeBudgetDelta=raw['nativeInstructions']-before_raw['nativeInstructions'],
            apiDispatchDelta=raw['apiCalls']-before_raw['apiCalls'], additionalBackendRecords=raw['apiTrace'][prior_count:])
        report['truncatedAttemptBoundaryComparison']={
            key:dict(previous=attempt['result'][key],current=raw[key],equal=attempt['result'][key]==raw[key])
            for key in ('status','resumeAddress','nativeInstructions','apiCalls')}
        report['retainedAttemptCallNumbersCompared']=len(raw['apiTrace'])>=32768 and all(
            call['call']==index+1 for index,call in enumerate(raw['apiTrace'][:32768]))
        report['truncatedAttemptRetainedTailComparedByPriorProof']=True
        report['truncatedAttemptMissingTailKnown']=False
        report['sameFinalBoundaryAsTruncatedAttempt'] = raw['resumeAddress']==attempt['result']['resumeAddress']
        report['sameCountersAsTruncatedAttempt'] = all(raw[key]==attempt['result'][key] for key in ('nativeInstructions','apiCalls'))
        report['additionalNativeExecutionObserved'] = report['nativeBudgetDelta'] > 0
        report['newExecutionProgress'] = report['additionalNativeExecutionObserved']
        assert report['nativeBudgetDelta'] >= 0 and report['apiDispatchDelta'] >= 0
        original = Path(report['localInputBinding']['files'][0]['localPreparationFile'])
        assert sha(original) == report['gameSHA256']
        for name, digest in report['compiledRuntimeSourceSHA256'].items():
            assert sha(runtime/name) == digest
        for name, digest in report['sourceSHA256'].items():
            assert sha(ROOT/name) == digest
        report['stage'] = 'complete'
    except BaseException as error:
        report['status'] = 'INCOMPLETE'
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=10)
        if awake is not None and awake.poll() is None:
            awake.terminate()
            awake.wait(timeout=10)
        report['finishedUTC'] = stamp()
        report['artifactSHA256'] = {str(path.relative_to(out)):sha(path) for path in out.rglob('*')
                                   if path.is_file() and path.name != 'receipt.json'}
        store()
        with lane.open('a') as stream:
            stream.write('JSNOW QWORD CLEAR DONE '+report['status']+' lane released\n')
    print(json.dumps({key:report.get(key) for key in ('status', 'nativeBudgetDelta', 'apiDispatchDelta', 'reentryElapsedSeconds')}), flush=True)


if __name__ == '__main__':
    main()
