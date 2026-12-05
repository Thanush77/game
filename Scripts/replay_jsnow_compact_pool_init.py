#!/usr/bin/env python3
"""Replay original GTA with the captured compact-pool initializer and existing bounds."""
import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import time
from compare_jsnow_compact_pool_init_progress import ROOT,BASE,CAPTURE,FOLDER,load_inputs,compare,read,sha
import check_jsnow_constructor_batch_model as core


def stamp():return datetime.now(timezone.utc).isoformat()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();inputs=load_inputs();old=inputs['before'];manifest=inputs['manifest']
    capture=read(FOLDER/'code-provenance.json')['addedCheckedCaptures'][0]
    first=capture['rva'];data=bytes.fromhex(capture['hex']);overlap=0
    for window in read(BASE/'gta-record-init-code-v1/execution-windows.json'):
        raw=bytes.fromhex(window['hex']);lo=max(first,window['rva']);hi=min(first+len(data),window['rva']+len(raw))
        if lo<hi:
            assert data[lo-first:hi-first]==raw[lo-window['rva']:hi-window['rva']]
            overlap+=hi-lo
    assert overlap==3568
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    excluded={'result','commands','comparison','sourceSHA256','artifactSHA256','failure','additionalBackendRecords',
        'builtTranslationObjectsSHA256','reusedTranslationObjectsSHA256','nativeBudgetDelta','apiDispatchDelta'}
    r={k:v for k,v in old.items()if k not in excluded and not k.endswith('ElapsedSeconds')}
    names=set(old['sourceSHA256'])|set(inputs['recipe']['sourceSHA256'])|set(inputs['qualification']['sourceSHA256'])|{
        'Scripts/replay_jsnow_compact_pool_init.py','Scripts/compare_jsnow_compact_pool_init_progress.py',
        'Scripts/jsnow_prefix_checkpoint_clock.py','Scripts/reconcile_jsnow_selector_progress.py',
        'Scripts/compare_jsnow_rng_window_progress_v3.py','Scripts/reconcile_jsnow_rng_window_progress.py'}
    r.update(status='BUILDING_ORIGINAL_GTA_COMPACT_POOL_INIT',startedUTC=stamp(),finishedUTC=None,
        previousStartupReceiptSHA256=inputs['beforeSHA256'],previousVerifiedStartupReceiptSHA256=inputs['reconciliationSHA256'],
        preparedReceiptSHA256=inputs['recipeSHA256'],manifestSHA256=inputs['manifestSHA256'],
        compactPoolInitQualificationSHA256=inputs['qualificationSHA256'],compactPoolInitPreparationProof=inputs['proof'],
        earlierCapturedOverlapBytesIdentical=overlap,
        apiTailQualificationSHA256=inputs['apiTailQualificationSHA256'],
        reportingPreflightReceiptSHA256=sha(BASE/'cutscene-selector-preflight-reporting-v1/receipt.json'),
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},commands=[],
        builtTranslationObjectsSHA256={},reusedTranslationObjectsSHA256={},
        activeCompilerUnchanged=True,compilerUnchanged=False,decoderAndInstructionEmittersUnchanged=True,
        offlineInstructionExtensionSHA256=manifest['offlineCompilerExtension']['sha256'],
        harnessUnchanged=True,harnessUnchangedFromPrevious=True,
        harnessChange=None,preparedDispatchUnchanged=False,priorSupportedOperationsIdentical=False,
        priorSupportedInstructionSemanticsPreserved=True,capturedCodeWindowsUnchanged=False,
        onlyObservedCodeCoverageChanged=True,onlyMissingPlaceholderReplaced=inputs['recipe']['replacedLiveCoverageStops'],
        replacedUnsupportedInstructions=[],
        onlyNewOperationRVAs=inputs['recipe']['onlyNewOperationRVAs'],
        onlyNewEntryRootsAdded=[],runtimeCSourcesUnchanged=True,activeRuntimeChanged=False,
        dispatchLayoutChanged=True,candidateCompilerLayoutChanged=True,
        observationLimitsUnchangedFromPrevious=True,nativeExecutionObservationBoundsUnchangedFromPrevious=True,
        originalEntryRestarted=True,originalGuestInstructionsSkipped=0,guestCheckpointRestored=False,
        originalGamePatched=False,liveByteGuardsRequired=True,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False,
        hostBuildDeadlineReason='Matched4KiB at reached compact-pool initializer; unchanged9instruction index loop matches Intel; full constructor is not an independent oracle; prior scalars/runtime/harness/native limits stay.')
    lane=ROOT/'Reports/local/wine-pipeline.log';awake=None
    def store():(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    def run(command,label,timeout=180):
        command=list(map(str,command));r['commands'].append(command);r['stage']=label;store();start=time.monotonic()
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=timeout)
        r[label+'ElapsedSeconds']=time.monotonic()-start;store();return(out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW GTA RECORD INIT sole build/run lane '+out.name+'\n')
    try:
        power=subprocess.check_output(['pmset','-g','batt'],text=True);r['hostPowerSourceObservation']=power
        power_command=['/usr/bin/caffeinate','-d','-i',*(['-s']if 'AC Power'in power else[]),'-w',str(os.getpid())]
        awake=subprocess.Popen(power_command,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        r.update(hostPowerAssertionCommand=power_command,hostPowerAssertionPID=awake.pid)
        subprocess.run(['cp','-cR',CAPTURE/'sources',out/'sources'],check=True)
        for name in names-set(old['sourceSHA256']):
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        for name,digest in old['compiledRuntimeSourceSHA256'].items():assert sha(out/'sources'/name)==digest
        observer=out/'sources/Tests/PreparedStartupObserverExpanded.h'
        assert sha(observer)==old['compiledObserverSourceSHA256']['header']
        assert sha(out/'sources/Tests/PreparedStartupObserverExpanded.c')==old['compiledObserverSourceSHA256']['source']
        assert sha(out/'sources/Tests/PreparedStartupRngWindow.h')==old['candidateStageHeaderSHA256']
        for name in('reference-profile.h','OwnedStartupConsumer.c'):
            subprocess.run(['cp','-c',CAPTURE/name,out/name],check=True)
        assert sha(out/'OwnedStartupConsumer.c')==old['harnessSHA256']
        flags=['-std=c11','-O3','-flto=thin','-Wall','-Wextra','-Werror','-I',out/'sources/jsnow/Windows','-I',out/'sources/Tests','-I',out]
        cached={Path(n).stem:(Path(n),d)for n,d in{**old['reusedTranslationObjectsSHA256'],**old['builtTranslationObjectsSHA256']}.items()}
        old_manifest=read(BASE/'gta-record-init-code-v1/prepared/manifest.json');objects=[]
        for name,digest in manifest['translationUnits'].items():
            source=FOLDER/'prepared'/name;assert sha(source)==digest;cached_object=cached.get(source.stem)
            if cached_object and old_manifest['translationUnits'].get(name)==digest:
                path,expected=cached_object;assert sha(path)==expected;r['reusedTranslationObjectsSHA256'][str(path)]=expected
            else:
                path=out/(source.stem+'.o');native_flags=flags if name=='PreparedEntry.c'else[f for f in flags if f!='-flto=thin']
                run(['xcrun','clang',*native_flags,'-Djn_prepared_budget=jn_startup_observed_budget','-c',source,'-o',path],source.stem+'-build')
                r['builtTranslationObjectsSHA256'][str(path)]=sha(path)
            objects.append(path)
        r['componentQualificationReuse']=dict(
            semaphoreAQualificationSHA256=old['semaphoreAQualificationSHA256'],
            compactPoolPreparationQualificationSHA256=inputs['qualificationSHA256'],
            runtimeCSourcesUnchanged=True,testsNewPreparedDispatch=True)
        previous=next(c for c in old['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        command=[];inserted=False;old_objects={str(v[0])for v in cached.values()}
        for arg in previous:
            if arg in old_objects:
                if not inserted:command.extend(map(str,objects));inserted=True
                continue
            if arg.startswith(str(CAPTURE)+'/'):arg=str(out/Path(arg).relative_to(CAPTURE))
            elif arg==str(CAPTURE):arg=str(out)
            command.append(arg)
        assert inserted and str(out/'OwnedStartupConsumer.c')in command and command.count('-DJN_PREPARED_MAC_STARTUP_VM_2G=1')==1
        command[command.index('-o')+1]=str(out/'owned-startup');run(command,'host-build',r['hostBuildDeadlineSeconds'])
        r['hostSHA256']=sha(out/'owned-startup')
        assert all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items())
        original=Path(r['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==r['gameSHA256']
        r['status']='RUNNING_ORIGINAL_GTA_COMPACT_POOL_INIT';store()
        previous=next(c for c in old['commands']if Path(c[0]).name=='caffeinate')
        command=[*previous[:2],out/'owned-startup',*previous[3:]]
        native=json.loads(run(command,'reentry',r['processDeadlineSeconds']))
        r.update(result=native,finishedUTC=stamp());store()
        assert native['nativeInstructions']<=r['instructionCeiling']and not native['interpreterInstructions']and not native['apiTraceTruncated']
        if native['observationWallLimitReached']:r['status']='ORIGINAL_GTA_COMPACT_POOL_INIT_WALL_BOUND_NOT_GAMEPLAY'
        else:
            r['comparison']=compare(inputs,r,manifest,(out/'OwnedStartupConsumer.c').read_text())
            r.update(nativeBudgetDelta=native['nativeInstructions']-old['result']['nativeInstructions'],
                apiDispatchDelta=native['apiCalls']-old['result']['apiCalls'],additionalBackendRecords=native['apiTrace'][25795:],
                status='ORIGINAL_GTA_COMPACT_POOL_INIT_CONTINUATION_OBSERVED_NOT_GAMEPLAY')
        assert sha(original)==r['gameSHA256']and all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items())
        assert all(sha(out/'sources'/name)==digest for name,digest in r['compiledRuntimeSourceSHA256'].items())
        r['stage']='complete'
    except BaseException as error:r['status']='INCOMPLETE';r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        if awake is not None and awake.poll()is None:awake.terminate();awake.wait(timeout=10)
        r['hostPowerAssertionReleased']=True;r['finishedUTC']=stamp()
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        store()
        with lane.open('a')as f:f.write('JSNOW GTA RECORD INIT DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k)for k in('status','nativeBudgetDelta','apiDispatchDelta','reentryElapsedSeconds')}))


if __name__=='__main__':main()
