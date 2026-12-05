#!/usr/bin/env python3
"""Restart original GTA with the same code with a qualified measured window and retained checkpoint admitted.

Uses the sole Mac native lane. No patch, checkpoint, extra execution allowance
or iPhone deployment. Offline validation-profile changes are explicitly logged.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import time
import jsnow_proof_memory as proof_memory
from compare_jsnow_rng_window_progress_v2 import ROOT, BASE, load_inputs, compare, read, sha
from jsnow_btr_provenance import verify
from check_jsnow_constructor_batch_model import verify_files


def stamp(): return datetime.now(timezone.utc).isoformat()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();inputs=load_inputs();e=inputs['evidence']
    prior=BASE/'gta-rng-table-startup-v1';old=e['before']
    build_prior=prior;build_record=read(build_prior/'receipt.json');verify_files(build_prior,build_record)
    prepared=BASE/'gta-rng-table-code-v1';recipe=e['recipe'];manifest=e['manifest']
    old_manifest=read(BASE/'gta-rng-table-code-v1/prepared/manifest.json')
    check_path=BASE/'critical-default-qualified-v2/receipt.json';checks=read(check_path)
    verify_files(check_path.parent,checks)
    assert checks['status']=='ISOLATED_MODERN_FLAGS_ZERO_CRITICAL_SECTION_SDK_STATE_AND_REJECTIONS_QUALIFIED_NOT_GTA_EXECUTION'
    assert sha(check_path)==old['runtimeCandidateQualificationSHA256']
    assert len(checks['checks'])==2 and all(c['sdkImportedAndResolvedCases']==20 for c in checks['checks'])
    comparison_path=BASE/'rng-table-qualified-v3/receipt.json'
    comparison_checks=read(comparison_path);verify(comparison_path.parent,comparison_checks)
    assert comparison_checks['status']=='MATCHED_RNG_TABLE_PAGE_AND_ORIGINAL_ROUTINE_QUALIFIED_NOT_GAMEPLAY'
    assert comparison_checks['preparationReceiptSHA256']==e['recipeSHA256']and len(comparison_checks['alteredEvidenceRejected'])==12
    clock_checks=read(BASE/'multimedia-clock-qualified-v1/receipt.json')
    assert clock_checks['status']=='ISOLATED_BOOT_MILLISECOND_TIMER_SDK_WRAP_AND_STATE_QUALIFIED_NOT_GTA_EXECUTION'
    verify_files(BASE/'multimedia-clock-qualified-v1',clock_checks)
    observer_path=BASE/'table-trace-capacity-qualified-v1/receipt.json';observer=read(observer_path);verify_files(observer_path.parent,observer)
    assert sha(observer_path)==inputs['observerProofSHA256'] and observer['candidateCapacity']==32768
    checkpoint_path=BASE/'rng-checkpoint-clock-qualified-v1/receipt.json';checkpoint_checks=read(checkpoint_path);verify_files(checkpoint_path.parent,checkpoint_checks)
    assert sha(checkpoint_path)==inputs['checkpointClockProofSHA256']
    prefix_path=BASE/'rng-window-prefix-qualified-v2/receipt.json';prefix_check=read(prefix_path);verify_files(prefix_path.parent,prefix_check)
    assert prefix_check['status']=='RNG_WINDOW_POLICY_AND_18098_RECORD_COMPARISON_WITH_CHECKPOINT_QUALIFIED_NOT_GAMEPLAY'
    assert prefix_check['preparationReceiptSHA256']==e['recipeSHA256']
    window_path=BASE/'rng-window-qualified-v1/receipt.json';window_checks=read(window_path);verify_files(window_path.parent,window_checks)
    assert sha(window_path)==inputs['windowProofSHA256']
    memory_check_path=BASE/'proof-memory-check-v2/receipt.json';memory_checks=read(memory_check_path)
    verify_files(memory_check_path.parent,memory_checks)
    assert memory_checks['status']=='OWNED_PROOF_DATA_ARCHIVE_ROUNDTRIP_AND_REJECTIONS_PASSED'
    assert len(memory_checks['rejectedCases'])==6
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    original=Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==old['gameSHA256']
    names=set(old['sourceSHA256'])|set(recipe['sourceSHA256'])|set(checks['sourceSHA256'])|set(comparison_checks['sourceSHA256'])|set(clock_checks['sourceSHA256'])|set(observer['sourceSHA256'])|set(window_checks['sourceSHA256'])|set(checkpoint_checks['sourceSHA256'])|{'Scripts/compare_jsnow_rng_window_pool.py',
        'Scripts/replay_jsnow_rng_window_v2.py','Scripts/compare_jsnow_rng_window_progress_v2.py',
        'Scripts/run_jsnow_rng_window_step_v2.py',
        'Scripts/jsnow_proof_memory.py',
        'Scripts/check_jsnow_rng_window_prefix_v2.py',
        'Scripts/check_jsnow_constructor_batch_aligned.py','Scripts/check_jsnow_constructor_batch_model.py',
        'Scripts/plan_jsnow_constructor_alignment.py', str(inputs['candidate'].relative_to(ROOT))}
    inherited=('ownerHeapWordReads','ownerPrimaryModulePath','ownerRawCommandLine','ownerSelectedExtraArguments',
        'ownerEnvironment','ownerEnvironmentUTF16Hex','ownerAnsiCodePage','explicitOwnerNlsProfile','ownerCPUProfile',
        'instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions','localInputBinding',
        'qualified235RecordAnchorSHA256','qualifiedPrefixAnchorSHA256','comparisonChecksSHA256','twoStageQualificationSHA256',
        'poolInitializationAggregateSHA256','virtualMemoryQualificationSHA256','capacityQualificationSHA256',
        'vmProfileQualificationSHA256','streamVtableComparisonSHA256','streamVtablePreparationReceiptSHA256',
        'memoryBTRQualificationSHA256','gameSHA256','observationWindowChange','stagedObservationChange','guestVMProfile',
        'constructorIntakePlanSHA256','constructorIntakeQualificationSHA256','constructorDependencyPlanSHA256')
    r={k:old[k]for k in inherited}
    r.update(status='BUILDING_ORIGINAL_GTA_RNG_WINDOW',startedUTC=stamp(),
        previousStartupReceiptSHA256=e['beforeSHA256'],preparedReceiptSHA256=e['recipeSHA256'],manifestSHA256=e['manifestSHA256'],
        constructorBatchPreparationQualificationSHA256=old['constructorBatchPreparationQualificationSHA256'],runtimeCandidateQualificationSHA256=sha(check_path), activeRuntimeChanged=False, candidateRuntimeSourceSHA256=clock_checks['candidateRuntimeSHA256'],
        runtimeCandidateComparisonSHA256=old['runtimeCandidateComparisonSHA256'],indexedVtableQualificationSHA256=old['indexedVtableQualificationSHA256'],
        stableDispatchQualificationSHA256=old['stableDispatchQualificationSHA256'],dispatchLayoutChanged=True,candidateCompilerLayoutChanged=True,
        observerCapacityQualificationSHA256=sha(observer_path),diagnosticObserverCapacity=32768,previousDiagnosticObserverCapacity=1024,
        rngTableQualificationSHA256=sha(comparison_path),registrationPageQualificationSHA256=old['registrationPageQualificationSHA256'],listRegistrationQualificationSHA256=old['listRegistrationQualificationSHA256'],
        nameGeneratorQualificationSHA256=old['nameGeneratorQualificationSHA256'],
        timerReconciliationSHA256=old['timerReconciliationSHA256'],
        rngWindowPrefixQualificationSHA256=sha(prefix_path),rngTablePrefixQualificationSHA256=old['rngTablePrefixQualificationSHA256'],registrationPagePrefixQualificationSHA256=old['registrationPagePrefixQualificationSHA256'],listPrefixQualificationSHA256=old['listPrefixQualificationSHA256'],
        proofMemoryQualificationSHA256=sha(memory_check_path),
        namePrefixQualificationSHA256=old['namePrefixQualificationSHA256'],
        timerThunkQualificationSHA256=old['timerThunkQualificationSHA256'],multimediaClockQualificationSHA256=old['multimediaClockQualificationSHA256'],pointerArrayQualificationSHA256=old['pointerArrayQualificationSHA256'],smallCopyQualificationSHA256=old['smallCopyQualificationSHA256'],
        reusedBuildArtifactReceiptSHA256=sha(build_prior/'receipt.json'),
        stringDuplicateQualificationSHA256=old['stringDuplicateQualificationSHA256'],
        remainingInitializersQualificationSHA256=old['remainingInitializersQualificationSHA256'],
        poolAccessorQualificationSHA256=old['poolAccessorQualificationSHA256'],
        generatedColdGroupsCompileWithoutThinLTO=True,oldObjectBuildModesReused=True,
        hostNativeBoundsUnchanged=True,entryMetadataCompiledWithThinLTO=True,poolUnlinkQualificationSHA256=old['poolUnlinkQualificationSHA256'],
        allocatorContinuationQualificationSHA256=old['allocatorContinuationQualificationSHA256'],hostBuildDeadlineSeconds=600,
        hostBuildDeadlineReason='Retain600s link cap; admit4096captured RNG-table bytes with unchanged instructions/runtime. Reuse unchanged groups; native limits unchanged.',
        priorInterruptedAttemptReceiptSHA256=sha(BASE/'gta-indexed-vtable-startup-v1/receipt.json'),
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},commands=[],reusedTranslationObjectsSHA256={},builtTranslationObjectsSHA256={},
        runtimeCSourcesUnchanged=True,compilerUnchanged=False,activeCompilerUnchanged=True,
        candidateCompilerValidationProfileChanged=False,decoderAndInstructionEmittersUnchanged=True,
        priorSupportedInstructionSemanticsPreserved=True,priorSupportedOperationsIdentical=False,
        capturedCodeWindowsUnchanged=False,preparedDispatchUnchanged=False,
        onlyObservedCodeCoverageChanged=True,onlyMissingPlaceholderReplaced=recipe['replacedLiveCoverageStops'],
        onlyNewEntryRootsAdded=recipe['onlyNewEntryRootsAdded'],existingEntryRootsPreserved=True,
        originalEntryRestarted=True,cpuProfileUnchanged=True,originalGuestInstructionsSkipped=0,
        guestCheckpointRestored=False,originalGamePatched=False,liveByteGuardsRequired=True,
        observationLimitsUnchangedFromPrevious=False,nativeExecutionObservationBoundsUnchangedFromPrevious=True,projectionQualificationEvidenceReusedNotRerun=True,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    r.update(rngWindowQualificationSHA256=sha(window_path),checkpointClockQualificationSHA256=sha(checkpoint_path),targetFollowupInstructions=2000000,
        previousDiagnosticObserverCapacity=32768,compilerUnchanged=True,priorSupportedOperationsIdentical=True,
        capturedCodeWindowsUnchanged=True,preparedDispatchUnchanged=True,onlyObservedCodeCoverageChanged=False,
        onlyMissingPlaceholderReplaced=[],dispatchLayoutChanged=False,candidateCompilerLayoutChanged=False,
        nativeExecutionObservationBoundsUnchangedFromPrevious=False,globalNativeAndWallBoundsUnchanged=True,
        candidateStageHeaderSHA256=window_checks['candidateStageHeaderSHA256'],
        hostBuildDeadlineReason='Same prepared game code; qualified larger diagnostic window and retained original1M checkpoint. All126game objects reused; global/time bounds unchanged.')
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def store():(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    def run(command,label,timeout=300):
        command=list(map(str,command));r['commands'].append(command);r['stage']=label;store();start=time.monotonic()
        with (out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=timeout)
        r[label+'ElapsedSeconds']=time.monotonic()-start;store();return (out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW GTA RNG WINDOW sole build/run lane '+out.name+'\n')
    awake=None
    parked_inputs=None
    try:
        power_state=subprocess.check_output(['pmset','-g','batt'],text=True)
        r['hostPowerSourceObservation']=power_state
        r['priorPowerPreflightReceiptSHA256']=sha(BASE/'gta-string-duplicate-startup-v1/receipt.json')
        assertion_flags=['-i']+(['-s']if 'AC Power'in power_state else[])
        power_command=['/usr/bin/caffeinate',*assertion_flags,'-w',str(os.getpid())]
        awake=subprocess.Popen(power_command,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        r.update(hostPowerAssertionCommand=power_command,hostPowerAssertionPID=awake.pid)
        for name in sorted(names):
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run(['cp','-c',ROOT/name,dest],check=True)
        observer_header=out/'sources/Tests/PreparedStartupObserverExpanded.h'
        observer_source=out/'sources/Tests/PreparedStartupObserverExpanded.c'
        original_header=observer_header.read_text()
        assert original_header.count('#define JN_STARTUP_API_LIMIT 1024U')==1
        observer_header.write_bytes((observer_path.parent/'sources/Tests/PreparedStartupObserverExpanded.h').read_bytes())
        assert observer_header.read_text()==original_header.replace('#define JN_STARTUP_API_LIMIT 1024U','#define JN_STARTUP_API_LIMIT 32768U')
        r['compiledObserverSourceSHA256']=dict(header=sha(observer_header),source=sha(observer_source))
        assert r['compiledObserverSourceSHA256']==dict(header=observer['candidateHeaderSHA256'],source=observer['candidateSourceSHA256'])
        stage_header=out/'sources/Tests/PreparedStartupRngWindow.h'
        stage_header.write_bytes((window_path.parent/'sources/Tests/PreparedStartupRngWindow.h').read_bytes())
        assert sha(stage_header)==r['candidateStageHeaderSHA256']
        runtime_copy=out/'sources/jsnow/Windows/PreparedWin32.c'
        runtime_copy.write_bytes(inputs['candidate'].read_bytes())
        assert sha(runtime_copy)==clock_checks['candidateRuntimeSHA256']
        r['compiledRuntimeSourceSHA256']={str(p.relative_to(out/'sources')):sha(p)
            for p in (out/'sources/jsnow/Windows').rglob('*') if p.is_file()}
        expected_runtime=dict(old['compiledRuntimeSourceSHA256']);expected_runtime['jsnow/Windows/PreparedWin32.c']=clock_checks['candidateRuntimeSHA256']
        assert r['compiledRuntimeSourceSHA256']==expected_runtime
        (out/'reference-profile.h').write_bytes((prior/'reference-profile.h').read_bytes())
        host=out/'OwnedStartupConsumer.c';host.write_text(inputs['expectedHarness'])
        r.update(harnessSHA256=sha(host),harnessUnchanged=False,harnessUnchangedFromPrevious=False,
            harnessChange='Qualified window cap1M-to2M and exact intermediate1M checkpoint; all post-stop reads retained')
        assert r['harnessSHA256']==window_checks['candidateHarnessSHA256']
        # The verified previous attempt exceeded the archive's own bound.
        # Retain all proof inputs; avoid repeating that measured allocation.
        r['proofMemoryOptimizationSkipped']='Prior qualified ancestry exceeds archive bound; keep complete comparison inputs.'
        store()
        flags=['-std=c11','-O3','-flto=thin','-Wall','-Wextra','-Werror',
               '-I',out/'sources/jsnow/Windows','-I',out/'sources/Tests','-I',out]
        cached={Path(n).stem:(Path(n),d)for n,d in {**old['reusedTranslationObjectsSHA256'],**old['builtTranslationObjectsSHA256']}.items()}
        objects=[]
        for name,digest in manifest['translationUnits'].items():
            source=prepared/'prepared'/name;assert sha(source)==digest
            candidate=cached.get(source.stem)
            if candidate and old_manifest['translationUnits'].get(name)==digest:
                path,expected=candidate;assert sha(path)==expected;r['reusedTranslationObjectsSHA256'][str(path)]=expected
            else:
                path=out/(source.stem+'.o')
                native_flags=flags if name=='PreparedEntry.c' else [flag for flag in flags if flag!='-flto=thin']
                run(['xcrun','clang',*native_flags,'-Djn_prepared_budget=jn_startup_observed_budget','-c',source,'-o',path],source.stem+'-build')
                r['builtTranslationObjectsSHA256'][str(path)]=sha(path)
            objects.append(path)
        phase=out/'phase-checks'
        assert sha(build_prior/'phase-checks')==build_record['artifactSHA256']['phase-checks']==old['componentQualificationReuse']['binarySHA256']
        subprocess.run(['cp','-c',build_prior/'phase-checks',phase],check=True)
        r['componentQualificationReuse']=dict(testsNewRuntimeCandidate=False,binarySHA256=sha(phase),priorReceiptSHA256=sha(build_prior/'receipt.json'),
            testsNewPreparedDispatch=False,runtimeCSourcesUnchanged=True,priorSupportedInstructionSemanticsPreserved=True)
        previous=next(c for c in old['commands']if Path(c[0]).name=='phase-checks')
        r['optimizedFunctionChecks']=json.loads(run([phase,*previous[1:]],'phase-checks'));assert r['optimizedFunctionChecks']==old['optimizedFunctionChecks']
        vm=BASE/'virtual-memory-v4';vm_receipt=read(vm/'receipt.json')
        assert sha(vm/'receipt.json')==r['virtualMemoryQualificationSHA256'] and sha(vm/'guards')==vm_receipt['artifactSHA256']['guards']
        r['optimizedGuardChecks']=json.loads(run([vm/'guards'],'core-guards'));assert r['optimizedGuardChecks']==old['optimizedGuardChecks']
        previous=next(c for c in old['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        command=[];inserted=False;old_objects={str(v[0])for v in cached.values()}
        for arg in previous:
            if arg in old_objects:
                if not inserted:command.extend(map(str,objects));inserted=True
                continue
            for origin in(prior,build_prior):
                if arg.startswith(str(origin)+'/'):arg=str(out/Path(arg).relative_to(origin));break
                if arg==str(origin):arg=str(out);break
            command.append(arg)
        assert inserted and str(host)in command and command.count('-DJN_PREPARED_MAC_STARTUP_VM_2G=1')==1
        command[command.index('-o')+1]=str(out/'owned-startup');run(command,'host-build',r['hostBuildDeadlineSeconds'])
        r['hostSHA256']=sha(out/'owned-startup')
        assert all(sha(out/'sources'/name)==digest for name,digest in r['compiledRuntimeSourceSHA256'].items())
        assert all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items())
        r['status']='RUNNING_ORIGINAL_GTA_RNG_WINDOW';store()
        previous=next(c for c in old['commands']if Path(c[0]).name=='caffeinate')
        assert previous[-2:]==['1000000',str(0x1108)]
        command=[*previous[:2],out/'owned-startup',*previous[3:]];command[-2]='2000000'
        native=json.loads(run(command,'reentry',r['processDeadlineSeconds']))
        r.update(result=native,finishedUTC=stamp());store()
        assert native['nativeInstructions']<=r['instructionCeiling']
        assert not native['interpreterInstructions'] and not native['apiTraceTruncated']
        if native['observationWallLimitReached']:r['status']='ORIGINAL_GTA_RNG_WINDOW_WALL_BOUND_NOT_GAMEPLAY'
        else:
            r['comparison']=compare(inputs,r,manifest,host.read_text())
            r['nativeBudgetDelta']=native['nativeInstructions']-old['result']['nativeInstructions']
            r['apiDispatchDelta']=native['apiCalls']-old['result']['apiCalls']
            r['additionalBackendRecords']=native['apiTrace'][18098:]
            r['status']='ORIGINAL_GTA_RNG_WINDOW_OBSERVED_NOT_GAMEPLAY'
        assert sha(original)==r['gameSHA256']
        assert all(sha(out/'sources'/name)==digest for name,digest in r['compiledRuntimeSourceSHA256'].items())
        assert all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items());r['stage']='complete'
    except BaseException as error:
        r['status']='INCOMPLETE';r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        if awake is not None and awake.poll()is None:awake.terminate();awake.wait(timeout=10)
        r['hostPowerAssertionReleased']=True
        r['finishedUTC']=stamp();r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        store()
        with lane.open('a')as f:f.write('JSNOW GTA RNG WINDOW DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k)for k in ('status','nativeBudgetDelta','apiDispatchDelta','reentryElapsedSeconds')}))


if __name__=='__main__':main()
