#!/usr/bin/env python3
"""Restart original GTA with the actually reached captured lock helper.

Uses the sole Mac native lane. No patch, checkpoint, extra execution allowance
or iPhone deployment. Offline validation-profile changes are explicitly logged.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import time
from compare_jsnow_constructor_lock_helper_progress import ROOT, BASE, load_inputs, compare, read, sha
from jsnow_btr_provenance import verify


def stamp(): return datetime.now(timezone.utc).isoformat()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();inputs=load_inputs();e=inputs['evidence']
    prior=BASE/'gta-constructor-batch-startup-v1';old=e['before']
    prepared=BASE/'gta-constructor-lock-helper-code-v2';recipe=e['recipe'];manifest=e['manifest']
    old_manifest=read(BASE/'gta-constructor-batch-code-v3/prepared/manifest.json')
    check_path=BASE/'constructor-lock-helper-qualified-v1/receipt.json';checks=read(check_path)
    verify(check_path.parent,checks)
    assert checks['status']=='REACHED_LIVE_HELPER_AND_311_RECORD_PREFIX_QUALIFIED_NOT_NEW_GAME_EXECUTION'
    assert checks['preparationReceiptSHA256']==e['recipeSHA256'] and checks['captureReceiptSHA256']==e['beforeSHA256']
    assert len(checks['alteredEvidenceRejected'])>=14
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    original=Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==old['gameSHA256']
    names=set(old['sourceSHA256'])|set(recipe['sourceSHA256'])|set(checks['sourceSHA256'])|{
        'Scripts/replay_jsnow_constructor_lock_helper.py','Scripts/compare_jsnow_constructor_lock_helper_progress.py',
        'Scripts/check_jsnow_constructor_batch_aligned.py','Scripts/check_jsnow_constructor_batch_model.py',
        'Scripts/plan_jsnow_constructor_alignment.py'}
    inherited=('ownerHeapWordReads','ownerPrimaryModulePath','ownerRawCommandLine','ownerSelectedExtraArguments',
        'ownerEnvironment','ownerEnvironmentUTF16Hex','ownerAnsiCodePage','explicitOwnerNlsProfile','ownerCPUProfile',
        'instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions','localInputBinding',
        'qualified235RecordAnchorSHA256','qualifiedPrefixAnchorSHA256','comparisonChecksSHA256','twoStageQualificationSHA256',
        'poolInitializationAggregateSHA256','virtualMemoryQualificationSHA256','capacityQualificationSHA256',
        'vmProfileQualificationSHA256','streamVtableComparisonSHA256','streamVtablePreparationReceiptSHA256',
        'memoryBTRQualificationSHA256','gameSHA256','observationWindowChange','stagedObservationChange','guestVMProfile',
        'constructorIntakePlanSHA256','constructorIntakeQualificationSHA256','constructorDependencyPlanSHA256')
    r={k:old[k]for k in inherited}
    r.update(status='BUILDING_ORIGINAL_GTA_CONSTRUCTOR_LOCK_HELPER',startedUTC=stamp(),
        previousStartupReceiptSHA256=e['beforeSHA256'],preparedReceiptSHA256=e['recipeSHA256'],manifestSHA256=e['manifestSHA256'],
        constructorBatchPreparationQualificationSHA256=inputs['checksSHA256'],constructorLockHelperComparisonSHA256=sha(check_path),
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},commands=[],reusedTranslationObjectsSHA256={},builtTranslationObjectsSHA256={},
        runtimeCSourcesUnchanged=True,compilerUnchanged=False,activeCompilerUnchanged=True,
        candidateCompilerValidationProfileChanged=True,decoderAndInstructionEmittersUnchanged=True,
        priorSupportedInstructionSemanticsPreserved=True,priorSupportedOperationsIdentical=False,
        capturedCodeWindowsUnchanged=False,preparedDispatchUnchanged=False,
        onlyObservedCodeCoverageChanged=True,onlyMissingPlaceholderReplaced=[],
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
    with lane.open('a')as f:f.write('\nJSNOW GTA CONSTRUCTOR LOCK HELPER sole build/run lane '+out.name+'\n')
    try:
        for name in sorted(names):
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run(['cp','-c',ROOT/name,dest],check=True)
        (out/'reference-profile.h').write_bytes((prior/'reference-profile.h').read_bytes())
        host=out/'OwnedStartupConsumer.c';host.write_text(inputs['expectedHarness'])
        r.update(harnessSHA256=sha(host),harnessUnchanged=True,harnessUnchangedFromPrevious=True,
            harnessChange='None; identical previous observer, all76+116+191 checked post-stop reads retained')
        assert r['harnessSHA256']==old['harnessSHA256']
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
                run(['xcrun','clang',*flags,'-Djn_prepared_budget=jn_startup_observed_budget','-c',source,'-o',path],source.stem+'-build')
                r['builtTranslationObjectsSHA256'][str(path)]=sha(path)
            objects.append(path)
        phase=out/'phase-checks';assert sha(prior/'phase-checks')==old['artifactSHA256']['phase-checks']
        subprocess.run(['cp','-c',prior/'phase-checks',phase],check=True)
        r['componentQualificationReuse']=dict(binarySHA256=sha(phase),priorReceiptSHA256=e['beforeSHA256'],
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
            if arg.startswith(str(prior)+'/'):arg=str(out/Path(arg).relative_to(prior))
            if arg==str(prior):arg=str(out)
            command.append(arg)
        assert inserted and str(host)in command and command.count('-DJN_PREPARED_MAC_STARTUP_VM_2G=1')==1
        command[command.index('-o')+1]=str(out/'owned-startup');run(command,'host-build')
        r['hostSHA256']=sha(out/'owned-startup')
        assert all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items())
        r['status']='RUNNING_ORIGINAL_GTA_CONSTRUCTOR_LOCK_HELPER';store()
        previous=next(c for c in old['commands']if Path(c[0]).name=='caffeinate')
        assert previous[-2:]==['1000000',str(0x1108)]
        native=json.loads(run([*previous[:2],out/'owned-startup',*previous[3:]],'reentry',r['processDeadlineSeconds']))
        r.update(result=native,finishedUTC=stamp());store()
        assert native['nativeInstructions']<=r['instructionCeiling']
        assert not native['interpreterInstructions'] and not native['apiTraceTruncated']
        if native['observationWallLimitReached']:r['status']='ORIGINAL_GTA_CONSTRUCTOR_LOCK_HELPER_WALL_BOUND_NOT_GAMEPLAY'
        else:
            r['comparison']=compare(inputs,r,manifest,host.read_text())
            r['nativeBudgetDelta']=native['nativeInstructions']-old['result']['nativeInstructions']
            r['apiDispatchDelta']=native['apiCalls']-old['result']['apiCalls']
            r['additionalBackendRecords']=native['apiTrace'][311:]
            r['status']='ORIGINAL_GTA_CONSTRUCTOR_LOCK_HELPER_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
        assert sha(original)==r['gameSHA256']
        assert all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items());r['stage']='complete'
    except BaseException as error:
        r['status']='INCOMPLETE';r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        r['finishedUTC']=stamp();r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        store()
        with lane.open('a')as f:f.write('JSNOW GTA CONSTRUCTOR LOCK HELPER DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k)for k in ('status','nativeBudgetDelta','apiDispatchDelta','reentryElapsedSeconds')}))


if __name__=='__main__':main()
