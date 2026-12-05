#!/usr/bin/env python3
"""Restore ThinLTO for the entry/metadata object; retain the exact captured batch.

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
from compare_jsnow_remaining_initializers_progress import ROOT, BASE, load_inputs, compare, read, sha
from jsnow_btr_provenance import verify
from check_jsnow_constructor_batch_model import verify_files


def stamp(): return datetime.now(timezone.utc).isoformat()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();inputs=load_inputs();e=inputs['evidence']
    prior=BASE/'gta-pool-accessor-startup-v1';old=e['before']
    build_prior=BASE/'gta-remaining-initializers-startup-v1';build_record=read(build_prior/'receipt.json');verify_files(build_prior,build_record)
    assert build_record['status']=='INCOMPLETE' and 'SIGTERM'in build_record['failure']
    assert build_record['preparedReceiptSHA256']==e['recipeSHA256']
    prefix=BASE/'entry-build-prefix-v1';prefix_record=read(prefix/'receipt.json');verify_files(prefix,prefix_record)
    assert prefix_record['status']=='MATCHED_ORIGINAL_PREFIX_IDENTICAL_BUILD_SPEED_COMPARED_NOT_GAME_PROGRESS'
    assert prefix_record['candidateReceiptSHA256']==sha(build_prior/'receipt.json')
    assert prefix_record['entireGuestObservationEqual'] and prefix_record['candidateSecondsDividedByBaselineSeconds']>1.2
    prepared=BASE/'gta-remaining-initializers-code-v1';recipe=e['recipe'];manifest=e['manifest']
    old_manifest=manifest
    check_path=BASE/'critical-default-qualified-v2/receipt.json';checks=read(check_path)
    verify_files(check_path.parent,checks)
    assert checks['status']=='ISOLATED_MODERN_FLAGS_ZERO_CRITICAL_SECTION_SDK_STATE_AND_REJECTIONS_QUALIFIED_NOT_GTA_EXECUTION'
    assert sha(check_path)==old['runtimeCandidateQualificationSHA256']
    assert len(checks['checks'])==2 and all(c['sdkImportedAndResolvedCases']==20 for c in checks['checks'])
    comparison_path=BASE/'remaining-initializers-qualified-v1/receipt.json'
    comparison_checks=read(comparison_path);verify(comparison_path.parent,comparison_checks)
    assert comparison_checks['status']=='ORDERED_LIVE_INITIALIZERS_AND_345_PREFIX_AND_ALL_ROUTE_DISPATCH_QUALIFIED_NOT_GAME_EXECUTION'
    assert comparison_checks['preparationReceiptSHA256']==e['recipeSHA256']and len(comparison_checks['alteredEvidenceRejected'])==21
    assert len(comparison_checks['checks'])==2 and all(c['result']==dict(routeCases=58443,groups=117,ownedStubsOnly=True)for c in comparison_checks['checks'])
    for name,digest in comparison_checks['nativeInputSHA256'].items():assert sha(ROOT/name)==digest
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    original=Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==old['gameSHA256']
    names=set(old['sourceSHA256'])|set(recipe['sourceSHA256'])|set(checks['sourceSHA256'])|set(comparison_checks['sourceSHA256'])|{
        'Scripts/retry_jsnow_remaining_initializers_link.py','Scripts/compare_jsnow_remaining_initializers_progress.py',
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
    r.update(status='BUILDING_ORIGINAL_GTA_REMAINING_INITIALIZERS',startedUTC=stamp(),
        previousStartupReceiptSHA256=e['beforeSHA256'],preparedReceiptSHA256=e['recipeSHA256'],manifestSHA256=e['manifestSHA256'],
        constructorBatchPreparationQualificationSHA256=old['constructorBatchPreparationQualificationSHA256'],runtimeCandidateQualificationSHA256=sha(check_path), activeRuntimeChanged=False, candidateRuntimeSourceSHA256=checks['candidateRuntimeSHA256'],
        runtimeCandidateComparisonSHA256=old['runtimeCandidateComparisonSHA256'],indexedVtableQualificationSHA256=old['indexedVtableQualificationSHA256'],
        stableDispatchQualificationSHA256=old['stableDispatchQualificationSHA256'],dispatchLayoutChanged=True,candidateCompilerLayoutChanged=True,
        remainingInitializersQualificationSHA256=sha(comparison_path),
        poolAccessorQualificationSHA256=old['poolAccessorQualificationSHA256'],
        generatedColdGroupsCompileWithoutThinLTO=True,entryMetadataCompiledWithThinLTO=True,oldObjectBuildModesReused=True,
        objectCacheReceiptSHA256=sha(build_prior/'receipt.json'),entryBuildPrefixDiagnosticSHA256=sha(prefix/'receipt.json'),
        hostNativeBoundsUnchanged=True,poolUnlinkQualificationSHA256=old['poolUnlinkQualificationSHA256'],
        allocatorContinuationQualificationSHA256=old['allocatorContinuationQualificationSHA256'],hostBuildDeadlineSeconds=600,
        hostBuildDeadlineReason='Retain600s link cap; restore entry/metadata ThinLTO after matched-prefix diagnosis. All117group objects and native bounds unchanged.',
        priorInterruptedAttemptReceiptSHA256=sha(BASE/'gta-indexed-vtable-startup-v1/receipt.json'),
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},commands=[],reusedTranslationObjectsSHA256={},builtTranslationObjectsSHA256={},
        runtimeCSourcesUnchanged=True,compilerUnchanged=False,activeCompilerUnchanged=True,
        candidateCompilerValidationProfileChanged=False,decoderAndInstructionEmittersUnchanged=True,
        priorSupportedInstructionSemanticsPreserved=True,priorSupportedOperationsIdentical=recipe['priorSupportedOperationsIdentical'],
        capturedCodeWindowsUnchanged=False,preparedDispatchUnchanged=False,
        onlyObservedCodeCoverageChanged=False,onlyMissingPlaceholderReplaced=recipe['replacedLiveCoverageStops'],
        onlyNewEntryRootsAdded=recipe['onlyNewEntryRootsAdded'],existingEntryRootsPreserved=True,
        originalEntryRestarted=True,cpuProfileUnchanged=True,originalGuestInstructionsSkipped=0,
        guestCheckpointRestored=False,originalGamePatched=False,liveByteGuardsRequired=True,
        observationLimitsUnchangedFromPrevious=True,projectionQualificationEvidenceReusedNotRerun=True,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def store():(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    def run(command,label,timeout=300):
        command=list(map(str,command));r['commands'].append(command);r['stage']=label;store();start=time.monotonic()
        with (out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=timeout)
        r[label+'ElapsedSeconds']=time.monotonic()-start;store();return (out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW GTA REMAINING INITIALIZERS sole build/run lane '+out.name+'\n')
    awake=None
    try:
        assert 'AC Power'in subprocess.check_output(['pmset','-g','batt'],text=True)
        power_command=['/usr/bin/caffeinate','-s','-w',str(os.getpid())]
        awake=subprocess.Popen(power_command,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        r.update(hostPowerAssertionCommand=power_command,hostPowerAssertionPID=awake.pid)
        for name in sorted(names):
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run(['cp','-c',ROOT/name,dest],check=True)
        runtime_copy=out/'sources/jsnow/Windows/PreparedWin32.c'
        runtime_copy.write_bytes(inputs['candidate'].read_bytes())
        assert sha(runtime_copy)==checks['candidateRuntimeSHA256']==old['compiledRuntimeSourceSHA256']['jsnow/Windows/PreparedWin32.c']
        r['compiledRuntimeSourceSHA256']={str(p.relative_to(out/'sources')):sha(p)
            for p in (out/'sources/jsnow/Windows').rglob('*') if p.is_file()}
        assert r['compiledRuntimeSourceSHA256']==old['compiledRuntimeSourceSHA256']
        (out/'reference-profile.h').write_bytes((prior/'reference-profile.h').read_bytes())
        host=out/'OwnedStartupConsumer.c';host.write_text(inputs['expectedHarness'])
        r.update(harnessSHA256=sha(host),harnessUnchanged=True,harnessUnchangedFromPrevious=True,
            harnessChange='None; identical previous observer, all76+116+191 checked post-stop reads retained')
        assert r['harnessSHA256']==old['harnessSHA256']
        flags=['-std=c11','-O3','-flto=thin','-Wall','-Wextra','-Werror',
               '-I',out/'sources/jsnow/Windows','-I',out/'sources/Tests','-I',out]
        cached={Path(n).stem:(Path(n),d)for n,d in {**build_record['reusedTranslationObjectsSHA256'],**build_record['builtTranslationObjectsSHA256']}.items()}
        objects=[]
        for name,digest in manifest['translationUnits'].items():
            source=prepared/'prepared'/name;assert sha(source)==digest
            candidate=cached.get(source.stem)
            if candidate and name!='PreparedEntry.c' and old_manifest['translationUnits'].get(name)==digest:
                path,expected=candidate;assert sha(path)==expected;r['reusedTranslationObjectsSHA256'][str(path)]=expected
            else:
                path=out/(source.stem+'.o')
                native_flags=flags if name=='PreparedEntry.c' else [flag for flag in flags if flag!='-flto=thin']
                run(['xcrun','clang',*native_flags,'-Djn_prepared_budget=jn_startup_observed_budget','-c',source,'-o',path],source.stem+'-build')
                r['builtTranslationObjectsSHA256'][str(path)]=sha(path)
            objects.append(path)
        phase=out/'phase-checks';assert sha(build_prior/'phase-checks')==build_record['artifactSHA256']['phase-checks']
        subprocess.run(['cp','-c',build_prior/'phase-checks',phase],check=True)
        r['componentQualificationReuse']=dict(testsNewRuntimeCandidate=False,binarySHA256=sha(phase),priorReceiptSHA256=sha(build_prior/'receipt.json'),
            testsNewPreparedDispatch=False,runtimeCSourcesUnchanged=False,priorSupportedInstructionSemanticsPreserved=True)
        previous=next(c for c in old['commands']if Path(c[0]).name=='phase-checks')
        r['optimizedFunctionChecks']=json.loads(run([phase,*previous[1:]],'phase-checks'));assert r['optimizedFunctionChecks']==old['optimizedFunctionChecks']
        vm=BASE/'virtual-memory-v4';vm_receipt=read(vm/'receipt.json')
        assert sha(vm/'receipt.json')==r['virtualMemoryQualificationSHA256'] and sha(vm/'guards')==vm_receipt['artifactSHA256']['guards']
        r['optimizedGuardChecks']=json.loads(run([vm/'guards'],'core-guards'));assert r['optimizedGuardChecks']==old['optimizedGuardChecks']
        previous=next(c for c in build_record['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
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
        # Separate diagnostic commands retain their exact smaller observation
        # ceiling; the primary replay command and comparison keep18b unchanged.
        normal=next(c for c in old['commands']if Path(c[0]).name=='caffeinate')
        diagnostic=[*normal[:2],str(out/'owned-startup'),*normal[3:]]
        assert diagnostic[4]=='18000000000';diagnostic[4]='562499584'
        r.update(stage='entry-prefix',diagnosticCommands=[diagnostic],diagnosticCeilingReducedOnlyForBuildModeComparison=True);store()
        started=time.monotonic()
        with(out/'entry-prefix.stdout').open('w')as so,(out/'entry-prefix.stderr').open('w')as se:
            subprocess.run(diagnostic,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=180)
        elapsed=time.monotonic()-started
        assert read(out/'entry-prefix.stdout')==read(prefix/'old-entry-thinlto.stdout')
        r.update(entryPrefixElapsedSeconds=elapsed,entryPrefixEntireGuestObservationEqual=True,
            oldNativeEntrySecondsDividedByRestoredEntrySeconds=prefix_record['checks'][1]['elapsedSeconds']/elapsed)
        assert r['oldNativeEntrySecondsDividedByRestoredEntrySeconds']>1.2,'Entry ThinLTO did not establish material recovery'
        store()
        r['status']='RUNNING_ORIGINAL_GTA_REMAINING_INITIALIZERS';store()
        previous=next(c for c in old['commands']if Path(c[0]).name=='caffeinate')
        assert previous[-2:]==['1000000',str(0x1108)]
        native=json.loads(run([*previous[:2],out/'owned-startup',*previous[3:]],'reentry',r['processDeadlineSeconds']))
        r.update(result=native,finishedUTC=stamp());store()
        assert native['nativeInstructions']<=r['instructionCeiling']
        assert not native['interpreterInstructions'] and not native['apiTraceTruncated']
        if native['observationWallLimitReached']:r['status']='ORIGINAL_GTA_REMAINING_INITIALIZERS_WALL_BOUND_NOT_GAMEPLAY'
        else:
            r['comparison']=compare(inputs,r,manifest,host.read_text())
            r['nativeBudgetDelta']=native['nativeInstructions']-old['result']['nativeInstructions']
            r['apiDispatchDelta']=native['apiCalls']-old['result']['apiCalls']
            r['additionalBackendRecords']=native['apiTrace'][345:]
            r['status']='ORIGINAL_GTA_REMAINING_INITIALIZERS_OBSERVED_NOT_GAMEPLAY'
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
        with lane.open('a')as f:f.write('JSNOW GTA REMAINING INITIALIZERS DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k)for k in ('status','nativeBudgetDelta','apiDispatchDelta','reentryElapsedSeconds')}))


if __name__=='__main__':main()
