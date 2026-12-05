#!/usr/bin/env python3
"""Replay original entry with qualified original initializer/helper bodies and exact conversion."""
import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import time
from jsnow_object_dependencies import ROOT,BASE,BUILD,PRIOR,sha,read
from jsnow_virtual_range_prefix import compare
import check_jsnow_constructor_batch_model as core

FOLDER=BASE/'gta-initializer-code-v1'
CACHE_BUILD=BASE/'gta-initializer-decision-startup-v1'


def stamp():return datetime.now(timezone.utc).isoformat()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    out=p.parse_args().output.resolve();out.relative_to(BASE)
    before=read(CACHE_BUILD/'receipt.json');core.verify_files(CACHE_BUILD,before)
    build=read(CACHE_BUILD/'receipt.json');recipe=read(FOLDER/'receipt.json');core.verify_files(FOLDER,recipe)
    qp=BASE/'initializer-qualified-v1/receipt.json';q=read(qp);core.verify_files(qp.parent,q)
    assert q['status']=='ORIGINAL_INITIALIZER_AND_HELPERS_INTEL_RETURNS_BOUNDED_HANDOFFS_AND_GUARDS_QUALIFIED_NOT_GAMEPLAY'
    assert q['preparationReceiptSHA256']==sha(FOLDER/'receipt.json')
    hp=BASE/'initializer-startup-runtime-header-binding-v1.json';header_binding=read(hp)
    assert header_binding['qualificationSHA256']==sha(qp)
    for name,item in header_binding['headers'].items():assert sha(ROOT/name)==sha(ROOT/item['frozenPath'])==item['sha256']
    observation=BASE/'gta-object-dependencies-startup-v1'
    validation=read(BASE/'object-dependency-capture-validation-v1.json')
    assert validation['comparison']['all27027PriorAPIRecordsCompared']
    assert validation['captureReceiptSHA256']==sha(observation/'receipt.json')
    core.verify_files(observation,read(observation/'receipt.json'))
    tail_path=BASE/'object-page-api-tail-qualified-v1/receipt.json';tail=read(tail_path)
    core.verify_files(tail_path.parent,tail)
    assert tail['status']=='OBJECT_PAGE_NEXT_476_SUCCESSFUL_RECORDS_QUALIFIED_NOT_GAMEPLAY'
    assert tail['captureReceiptSHA256']==sha(BASE/'gta-object-page-startup-v1/receipt.json')
    range_tail_path=BASE/'virtual-range-api-tail-qualified-v1/receipt.json'
    range_tail=read(range_tail_path);core.verify_files(range_tail_path.parent,range_tail)
    assert range_tail['captureReceiptSHA256']==sha(BASE/'gta-virtual-range-startup-v1/receipt.json')
    assert before['comparison']['all29585PriorAPIRecordsCompared'] and len(before['result']['apiTrace'])==29585
    assert before['apiDispatchDelta']==0 and before['nativeBudgetDelta']==0
    manifest=read(FOLDER/'prepared/manifest.json')
    assert sha(FOLDER/'prepared/manifest.json')==q['manifestSHA256']
    for name,digest in before['compiledRuntimeSourceSHA256'].items():assert sha(BUILD/'sources'/name)==digest
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir(exist_ok=False)
    excluded={'result','commands','comparison','sourceSHA256','artifactSHA256','failure','additionalBackendRecords',
              'builtTranslationObjectsSHA256','reusedTranslationObjectsSHA256','nativeBudgetDelta','apiDispatchDelta','startupAdvancementObserved','startupCountersRegressed'}
    r={k:v for k,v in before.items()if k not in excluded and not k.endswith('ElapsedSeconds')}
    r.update(status='BUILDING_ORIGINAL_GTA_INITIALIZER_STARTUP_CONTINUATION',startedUTC=stamp(),finishedUTC=None,
        previousStartupReceiptSHA256=sha(CACHE_BUILD/'receipt.json'),preparedReceiptSHA256=sha(FOLDER/'receipt.json'),
        manifestSHA256=sha(FOLDER/'prepared/manifest.json'),initializerStartupQualificationSHA256=sha(qp),
        qualifiedRuntimeHeaderBindingSHA256=sha(hp),observationValidationSHA256=sha(BASE/'object-dependency-capture-validation-v1.json'),
        apiTailQualificationSHA256=sha(tail_path),virtualRangeAPITailQualificationSHA256=sha(range_tail_path),
        commands=[],builtTranslationObjectsSHA256={},reusedTranslationObjectsSHA256={},
        sourceSHA256={n:sha(ROOT/n)for n in ('Scripts/replay_jsnow_initializer_startup.py','Scripts/jsnow_virtual_range_prefix.py','Scripts/check_jsnow_virtual_range_api_tail.py','Scripts/jsnow_object_page_prefix.py','Scripts/check_jsnow_object_page_api_tail.py','Scripts/jsnow_root_repaired_prefix.py','Scripts/check_jsnow_root_repaired_api_tail.py','Scripts/jsnow_byte_flags_prefix.py','Scripts/check_jsnow_byte_flags_api_tail.py','Scripts/jsnow_same_stop_trace.py','Scripts/jsnow_scalar_prefix.py','Scripts/jsnow_cleanup_prefix.py','Scripts/jsnow_object_clear_prefix.py','Scripts/check_jsnow_object_clear_api_tail.py','Scripts/jsnow_six_record_prefix.py','Scripts/check_jsnow_six_record_api_tail.py','Scripts/jsnow_array_reset_prefix.py','Scripts/check_jsnow_array_reset_api_tail.py','Scripts/jsnow_word_mask_prefix.py','Scripts/check_jsnow_word_mask_api_tail.py','Scripts/jsnow_tls_prefix.py','Scripts/check_jsnow_tls_slot_api_tail.py','Scripts/check_jsnow_cleanup_wrapper_api_tail.py','Scripts/check_jsnow_scalar_setting_api_tail.py','Scripts/check_jsnow_indirect_helper_api_tail.py','Scripts/compare_jsnow_pointer_encoding.py')},
        harnessUnchanged=True,harnessUnchangedFromPrevious=True,harnessChange=None,
        guestExecutionCoverageChanged=True,preparedCodeChanged=True,compiledRuntimeChanged=False,activeRuntimeChanged=False,
        buildReusedWithoutRecompilation=False,hostBuildExecuted=True,hostBackendLinkModeChanged=False,
        originalEntryRestarted=True,originalGuestInstructionsSkipped=0,guestCheckpointRestored=False,
        originalGamePatched=False,liveByteGuardsRequired=True,onlyNewEntryRootsAdded=[],entryRootsUnchangedFromPrevious=True,
        reusedBackendObjectBuiltAgain=False,actualCompiledSourceRoot=str(BUILD/'sources'),
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False,additionalNativeExecutionObserved=False,
        priorContinuationAddedNoAPICalls=True,sameStopEvidenceAcquisitionOnly=False,newExecutionProgress=False,
        unknownNestedCalleeImplemented=False,qualifiesOriginalBoundedInitializer=True,ownedResultsNotSubstitutedIntoGame=True)
    r['hostBuildDeadlineSeconds']=900
    r['hostBuildDeadlineReason']='Prior host link measured 527.905455 seconds and sampled active ThinLTO work; 900 seconds applies only to compilation/linking. Native 18-billion/1485-second/1500-second/2-million bounds remain unchanged.'
    lane=ROOT/'Reports/local/wine-pipeline.log';awake=None
    def store():(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    def run(command,label,timeout):
        command=list(map(str,command));r['commands'].append(command);r['stage']=label;store();start=time.monotonic()
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=timeout)
        r[label+'ElapsedSeconds']=time.monotonic()-start;store()
    with lane.open('a')as f:f.write('\nJSNOW INITIALIZER STARTUP sole build/run lane '+out.name+'\n')
    try:
        power=subprocess.check_output(['pmset','-g','batt'],text=True);r['hostPowerSourceObservation']=power
        command=['/usr/bin/caffeinate','-d','-i',*(['-s']if'AC Power'in power else[]),'-w',str(os.getpid())]
        awake=subprocess.Popen(command,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);r['hostPowerAssertionCommand']=command
        (out/'OwnedStartupConsumer.c').write_bytes((CACHE_BUILD/'OwnedStartupConsumer.c').read_bytes());r['harnessSHA256']=sha(out/'OwnedStartupConsumer.c')
        cache={Path(n).stem:(Path(n),digest)for n,digest in{**build['builtTranslationObjectsSHA256'],**build['reusedTranslationObjectsSHA256']}.items()}
        prior_manifest=read(BASE/'gta-virtual-range-code-v1/prepared/manifest.json');objects=[]
        flags=['-std=c11','-O3','-flto=thin','-Wall','-Wextra','-Werror','-I',BUILD/'sources/jsnow/Windows','-I',BUILD/'sources/Tests']
        for name,digest in manifest['translationUnits'].items():
            source=FOLDER/'prepared'/name;assert sha(source)==digest;cached=cache.get(source.stem)
            if cached and prior_manifest['translationUnits'].get(name)==digest:
                path,expected=cached;assert sha(path)==expected;r['reusedTranslationObjectsSHA256'][str(path)]=expected
            else:
                path=out/(source.stem+'.o');options=flags if name=='PreparedEntry.c'else[x for x in flags if x!='-flto=thin']
                run(['xcrun','clang',*options,'-Djn_prepared_budget=jn_startup_observed_budget','-c',source,'-o',path],source.stem+'-build',180)
                r['builtTranslationObjectsSHA256'][str(path)]=sha(path)
            objects.append(path)
        old_command=next(c for c in build['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        old_objects={str(v[0])for v in cache.values()};command=[];inserted=False
        for arg in old_command:
            if arg in old_objects:
                if not inserted:command.extend(map(str,objects));inserted=True
                continue
            if arg==str(CACHE_BUILD/'OwnedStartupConsumer.c'):arg=str(out/'OwnedStartupConsumer.c')
            command.append(arg)
        assert inserted;command[command.index('-o')+1]=str(out/'owned-startup')
        assert sha(build['backendObjectPath'])==build['backendObjectSHA256']
        run(command,'host-build',r['hostBuildDeadlineSeconds']);r['hostSHA256']=sha(out/'owned-startup')
        r['status']='RUNNING_ORIGINAL_GTA_INITIALIZER_STARTUP_CONTINUATION';store()
        command=list(before['commands'][-1]);assert Path(command[0]).name=='caffeinate';command[2]=str(out/'owned-startup')
        run(command,'reentry',r['processDeadlineSeconds']);raw=read(out/'reentry.stdout');r['result']=raw;store()
        assert not raw['interpreterInstructions'] and not raw['apiTraceTruncated']
        assert raw['nativeInstructions']<=r['instructionCeiling']
        if raw['observationWallLimitReached']:r['status']='ORIGINAL_GTA_INITIALIZER_STARTUP_WALL_BOUND_NOT_GAMEPLAY'
        else:
            assert len(raw['apiTrace'])>=29585
            prefix=dict(raw,apiTrace=raw['apiTrace'][:29585])
            r['comparison']=compare(before['result'],prefix,manifest)
            r.update(status='ORIGINAL_GTA_INITIALIZER_STARTUP_CONTINUATION_OBSERVED_NOT_GAMEPLAY',
                nativeBudgetDelta=raw['nativeInstructions']-before['result']['nativeInstructions'],
                apiDispatchDelta=raw['apiCalls']-before['result']['apiCalls'],additionalBackendRecords=raw['apiTrace'][29585:])
            r['additionalNativeExecutionObserved']=r['nativeBudgetDelta']>0
            r['newExecutionProgress']=r['additionalNativeExecutionObserved']
            r['startupCompletionNotInferredFromCounters']=True
            r['wholeWindowsEquivalenceNotInferredFromChangedPC']=True
            r['startupCountersRegressed']=(r['nativeBudgetDelta']<0 or r['apiDispatchDelta']<0)
            if r['startupCountersRegressed']:
                r['status']='ORIGINAL_GTA_INITIALIZER_STARTUP_REGRESSION_OBSERVED_NOT_GAMEPLAY'
            elif not r['additionalNativeExecutionObserved']:
                r['status']='ORIGINAL_GTA_INITIALIZER_STARTUP_NO_ADVANCEMENT_OBSERVED_NOT_GAMEPLAY'
        original=Path(r['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==r['gameSHA256']
        for name,digest in r['compiledRuntimeSourceSHA256'].items():assert sha(BUILD/'sources'/name)==digest
        for name,digest in r['sourceSHA256'].items():assert sha(ROOT/name)==digest
        r['stage']='complete'
    except BaseException as error:r['status']='INCOMPLETE';r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        if awake is not None and awake.poll()is None:awake.terminate();awake.wait(timeout=10)
        r['hostPowerAssertionReleased']=True;r['finishedUTC']=stamp()
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        store()
        with lane.open('a')as f:f.write('JSNOW INITIALIZER STARTUP DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k)for k in ('status','nativeBudgetDelta','apiDispatchDelta','reentryElapsedSeconds')}),flush=True)


if __name__=='__main__':
    main()
    import sys
    sys.stdout.flush();sys.stderr.flush();os._exit(0)
