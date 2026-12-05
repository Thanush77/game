#!/usr/bin/env python3
"""Replay the original GTA entry after qualifying reached unlocked memory BTS."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time
from compare_jsnow_pool_observation import compare_prefix as pool_prefix, POLICY
from compare_jsnow_memory_bts_progress import compare_prefix
from compare_jsnow_pool_flag_progress import compare_prefix as prior_prefix
from jsnow_bts_provenance import verify

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stamp():return datetime.now(timezone.utc).isoformat()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('output',):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    prior=BASE/'gta-captured-batch-startup-v1'
    foundation_path=BASE/'gta-allocation-helper-startup-v1/receipt.json';foundation=read(foundation_path)
    old_path=prior/'receipt.json';old=read(old_path)
    anchor_path=BASE/'gta-vm-forwarder-startup-v1/receipt.json';anchor=read(anchor_path)
    baseline_path=BASE/'gta-cpuid-startup-v1/receipt.json';baseline=read(baseline_path)
    analysis_path=BASE/'captured-batch-path-investigation-v1.json';analysis=read(analysis_path)
    prepared=BASE/'gta-memory-bts-code-v2';recipe=read(prepared/'receipt.json')
    manifest_path=prepared/'prepared/manifest.json';manifest=read(manifest_path);old_manifest=read(BASE/'gta-captured-batch-code-v1/prepared/manifest.json')
    assert all('JN_PREPARED_VM_LIMIT'not in(prepared/'prepared'/n).read_text()for n in manifest['translationUnits'])
    oldpool_path=BASE/'gta-metadata-list-startup-v1/receipt.json';oldpool=read(oldpool_path)
    comparison_path=BASE/'vm-profile-prefix-comparison-v2.json';comparison=read(comparison_path)
    stage_path=BASE/'startup-stages-v2/receipt.json';stages=read(stage_path)
    aggregate_path=BASE/'pool-flag-evidence-v1.json';aggregate=read(aggregate_path)
    qualification_path=BASE/'vm-profile-qualified-v2.json';qualification=read(qualification_path)
    bts_checks_path=BASE/'memory-bts-prefix-comparison-v1.json';bts_checks=read(bts_checks_path)
    bts_qualification_path=BASE/'memory-bts-qualified-v2/receipt.json';bts_qualification=read(bts_qualification_path)
    assert bts_checks['status']=='REACHED_MEMORY_BTS_AND_275_RECORD_PREFIX_COMPARISON_QUALIFIED_NOT_GAMEPLAY'
    assert bts_checks['captureReceiptSHA256']==sha(old_path) and len(bts_checks['alteredEvidenceRejected'])>=10
    assert bts_checks['preparationReceiptSHA256']==sha(prepared/'receipt.json')
    assert old['status']=='ORIGINAL_GTA_CAPTURED_BATCH_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert not old.get('failure') and read(prior/'reentry.stdout')==old['result']
    assert old['qualified235RecordAnchorSHA256']==sha(anchor_path)
    assert analysis['captureReceiptSHA256']==sha(old_path) and len(analysis['alteredEvidenceRejected'])==21
    assert bts_qualification['status']=='REACHED_MEMORY_BTS_IMMEDIATE_MATCHES_INTEL_AND_CHECKED_WRITES_NOT_GAMEPLAY'
    assert bts_qualification['captureReceiptSHA256']==sha(old_path) and len(bts_qualification['peCases'])==5
    assert recipe['status']=='ACTUAL_GTA_REACHED_MEMORY_BTS_PREPARED_NOT_EXECUTED'
    assert recipe['captureReceiptSHA256']==sha(old_path) and recipe['priorSupportedOperationsIdentical']
    assert recipe['compilerChanged'] and recipe['executionWindowsUnchanged']
    assert recipe['onlyReachedUnsupportedInstructionChanged']==[str(0x17f870e)]
    assert recipe['windows']==64 and recipe['capturedBytes']==122221
    assert sha(manifest_path)==recipe['manifestSHA256']
    assert recipe['previousPreparationReceiptSHA256']==old['preparedReceiptSHA256']
    assert recipe['originalBinaryAssetsUnchanged'] and recipe['entryRootsUnchanged']
    assert manifest['binaryAssets']==old_manifest['binaryAssets']
    assert manifest['executionEntryRoots']==old_manifest['executionEntryRoots']
    assert manifest['executionCodeWindows']==old_manifest['executionCodeWindows']
    for address,op in old_manifest['operations'].items():
        if int(address)==0x17f870e:
            assert op['control']=='unsupported'
            current=manifest['operations'][address]
            assert current['bytes']==current['guardExpectedBytes']=='0fba6b180f'
            assert current.get('control')!='unsupported'
        else:assert manifest['operations'][address]==op,address
    assert comparison['status']=='REACHED_VM_PROFILE_CHANGE_AND_264_RECORD_PREFIX_COMPARISON_QUALIFIED_NOT_GAMEPLAY'
    default_path=BASE/'gta-second-pool-startup-v1/receipt.json';default=read(default_path)
    assert comparison['captureReceiptSHA256']==sha(default_path) and len(comparison['alteredEvidenceRejected'])==19
    assert qualification['status']=='EXPLICIT_MAC_2G_VM_PROFILE_REAL_ALLOCATIONS_AND_DEFAULT_FAILURES_QUALIFIED_NOT_GAMEPLAY'
    assert qualification['captureReceiptSHA256']==sha(default_path) and len(qualification['checks'])==10
    assert qualification['largeProfileRejectedForIOS'] and qualification['reportingOnlyRepair']
    assert sha(ROOT/'jsnow/Windows/PreparedAddressSpace.h')==qualification['candidateNativeHeaderSHA256']
    for folder,record in ((prior,old),(prepared,recipe),(BASE,analysis),(BASE,comparison),(stage_path.parent,stages),(BASE,qualification),(BASE,bts_checks),(bts_qualification_path.parent,bts_qualification)):
        verify(folder,record)
    assert old['comparison']['backendPrefixRecordsCompared']==274
    original=Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==old['gameSHA256']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(old['sourceSHA256'])|set(recipe['sourceSHA256'])|set(comparison['sourceSHA256'])|set(qualification['sourceSHA256'])|set(bts_checks['sourceSHA256'])|set(bts_qualification['sourceSHA256'])|{
        'Scripts/replay_jsnow_memory_bts.py','Scripts/compare_jsnow_memory_bts_progress.py','Scripts/build_jsnow_pool_observer.py',
        'Scripts/jsnow_bts_provenance.py','Scripts/compare_jsnow_vm_profile_progress.py','Scripts/compare_jsnow_vm_profile_progress_v2.py',
        'Tests/PreparedStartupStages.h'}
    r={k:old[k]for k in ('ownerHeapWordReads','ownerPrimaryModulePath','ownerRawCommandLine',
        'ownerSelectedExtraArguments','ownerEnvironment','ownerEnvironmentUTF16Hex','ownerAnsiCodePage',
        'explicitOwnerNlsProfile','ownerCPUProfile','instructionCeiling','nativeWallSeconds',
        'processDeadlineSeconds','targetFollowupInstructions','localInputBinding')}
    r.update(status='BUILDING_ORIGINAL_GTA_MEMORY_BTS',startedUTC=stamp(),
        previousStartupReceiptSHA256=sha(old_path),qualified235RecordAnchorSHA256=sha(anchor_path),
        previousAnalysisSHA256=sha(analysis_path),qualifiedPrefixAnchorSHA256=sha(baseline_path),
        preparedReceiptSHA256=sha(prepared/'receipt.json'),comparisonChecksSHA256=sha(comparison_path),
        twoStageQualificationSHA256=sha(stage_path),
        poolInitializationAggregateSHA256=sha(aggregate_path),
        virtualMemoryQualificationSHA256=old['virtualMemoryQualificationSHA256'],
        capacityQualificationSHA256=old['capacityQualificationSHA256'],
        vmProfileQualificationSHA256=sha(qualification_path),btsComparisonSHA256=sha(bts_checks_path),memoryBTSQualificationSHA256=sha(bts_qualification_path),gameSHA256=old['gameSHA256'],
        manifestSHA256=sha(prepared/'prepared/manifest.json'),sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},
        commands=[],reusedTranslationObjectsSHA256={},builtTranslationObjectsSHA256={},
        runtimeCSourcesUnchanged=True,compilerUnchanged=False,onlyObservedCodeCoverageChanged=False,
        cpuProfileUnchanged=True,originalEntryRestarted=True,originalGuestInstructionsSkipped=0,
        guestCheckpointRestored=False,originalGamePatched=False,liveByteGuardsRequired=True,
        projectionQualificationEvidenceReusedNotRerun=True,startupComplete=False,graphicsInitialized=False,
        gameFrameProduced=False,gameplayQualified=False,phoneUsed=False,fps120Qualified=False,
        phone10PercentQualified=False,fiveHourHeatQualified=False)
    r['observationWindowChange']=old['observationWindowChange']
    assert r['targetFollowupInstructions']==1000000
    r['observationLimitsUnchangedFromPrevious']=True
    r['stagedObservationChange']=dict(POLICY)
    r['preparedDispatchUnchanged']=False
    r['priorSupportedOperationsIdentical']=True
    r['onlyMissingPlaceholderReplaced']=[]
    r['onlyReachedUnsupportedInstructionChanged']=recipe['onlyReachedUnsupportedInstructionChanged']
    r['capturedCodeWindowsUnchanged']=True
    r['onlyObservedCodeCoverageChanged']=False
    r['guestVMProfile']=dict(name='mac-startup-2g',defaultBytes=0x40000000,bytes=0x80000000,
        macOnly=True,phoneProfileChanged=False,allocationAlgorithmChanged=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def store():(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    def run(command,label,timeout=300):
        command=list(map(str,command));r['commands'].append(command);r['stage']=label;store()
        start=time.monotonic()
        with (out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=timeout)
        r[label+'ElapsedSeconds']=time.monotonic()-start;store()
        return (out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW GTA MEMORY BTS sole build/run lane '+out.name+'\n')
    try:
        for n in sorted(names):
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run(['cp','-c',ROOT/n,dest],check=True)
        (out/'reference-profile.h').write_bytes((prior/'reference-profile.h').read_bytes())
        host_source=out/'OwnedStartupConsumer.c'
        assert sha(prior/host_source.name)==old['harnessSHA256']
        subprocess.run(['cp','-c',prior/host_source.name,host_source],check=True)
        r['harnessSHA256']=sha(host_source);r['harnessUnchanged']=True
        r['harnessChange']='None; identical qualified two-stage observer and checked post-stop captures'
        r['harnessUnchangedFromPrevious']=True
        flags = ['-std=c11', '-O3', '-flto=thin', '-Wall', '-Wextra', '-Werror',
                 '-I', out / 'sources/jsnow/Windows', '-I', out / 'sources/Tests', '-I', out]
        cached = {Path(n).stem: (Path(n), d) for n, d in {
            **old['reusedTranslationObjectsSHA256'], **old['builtTranslationObjectsSHA256']}.items()}
        objects = []
        for n, d in manifest['translationUnits'].items():
            source = prepared / 'prepared' / n
            assert sha(source) == d, n
            candidate = cached.get(source.stem)
            if candidate and old_manifest['translationUnits'].get(n) == d:
                path, expected = candidate
                assert sha(path) == expected
                r['reusedTranslationObjectsSHA256'][str(path)] = expected
            else:
                path = out / (source.stem + '.o')
                run(['xcrun', 'clang', *flags, '-Djn_prepared_budget=jn_startup_observed_budget',
                     '-c', source, '-o', path], source.stem + '-build')
                r['builtTranslationObjectsSHA256'][str(path)] = sha(path)
            objects.append(path)
        # Runtime and previously admitted instruction bodies are unchanged.
        # Reuse the sealed component binary; it does NOT test the new dispatch.
        phase = out / 'phase-checks'
        assert sha(prior / 'phase-checks') == old['artifactSHA256']['phase-checks']
        subprocess.run(['cp', '-c', prior / 'phase-checks', phase], check=True)
        r['componentQualificationReuse'] = dict(binarySHA256=sha(phase),
            priorReceiptSHA256=sha(old_path), runtimeCSourcesUnchanged=True,
            priorSupportedOperationsIdentical=True, testsNewPreparedDispatch=False,
            newHelperExecutionRequiresOriginalReplay=True)
        previous = next(c for c in old['commands'] if Path(c[0]).name == 'phase-checks')
        r['optimizedFunctionChecks'] = json.loads(run([phase, *previous[1:]], 'phase-checks'))
        assert r['optimizedFunctionChecks'] == old['optimizedFunctionChecks']
        vm = BASE / 'virtual-memory-v4'
        vm_receipt = read(vm / 'receipt.json')
        assert sha(vm / 'receipt.json') == r['virtualMemoryQualificationSHA256']
        assert sha(vm / 'guards') == vm_receipt['artifactSHA256']['guards']
        r['optimizedGuardChecks'] = json.loads(run([vm / 'guards'], 'core-guards'))
        assert r['optimizedGuardChecks'] == old['optimizedGuardChecks']
        previous = next(c for c in old['commands'] if '-o' in c and Path(c[c.index('-o') + 1]).name == 'owned-startup')
        command, inserted = [], False
        old_objects = {str(v[0]) for v in cached.values()}
        for arg in previous:
            if arg in old_objects:
                if not inserted:
                    command.extend(map(str, objects))
                    inserted = True
                continue
            if arg.startswith(str(prior) + '/'):
                arg = str(out / Path(arg).relative_to(prior))
            if arg == str(prior): arg = str(out)
            command.append(arg)
        assert inserted and str(host_source) in command
        command[command.index('-o') + 1] = str(out / 'owned-startup')
        assert command.count('-DJN_PREPARED_MAC_STARTUP_VM_2G=1')==1
        run(command, 'host-build')
        r['hostSHA256'] = sha(out / 'owned-startup')
        assert all(sha(ROOT / n) == d for n, d in r['sourceSHA256'].items())
        r['status'] = 'RUNNING_ORIGINAL_GTA_MEMORY_BTS'
        store()
        previous = next(c for c in old['commands'] if Path(c[0]).name == 'caffeinate')
        assert previous[-2:] == ['1000000',str(0x1108)]
        native = json.loads(run([*previous[:2], out / 'owned-startup', *previous[3:]], 'reentry', r['processDeadlineSeconds']))
        r['result'] = native
        r['finishedUTC'] = stamp()
        store()
        assert native['nativeInstructions'] <= r['instructionCeiling']
        assert not native['interpreterInstructions'] and not native['apiTraceTruncated']
        if native['observationWallLimitReached']:
            r['status'] = 'ORIGINAL_GTA_MEMORY_BTS_WALL_BOUND_NOT_GAMEPLAY'
        else:
            r['comparison'] = compare_prefix(baseline, anchor, foundation, oldpool, default, old, r, manifest)
            r['nativeBudgetDelta'] = native['nativeInstructions'] - old['result']['nativeInstructions']
            r['apiDispatchDelta'] = native['apiCalls'] - old['result']['apiCalls']
            assert native['apiTrace'][235:239]==old['result']['apiTrace'][235:239]
            r['allocationAndNewBackendRecords'] = native['apiTrace'][275:]
            r['status'] = 'ORIGINAL_GTA_MEMORY_BTS_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
        assert sha(original) == r['gameSHA256']
        assert all(sha(ROOT / n) == d for n, d in r['sourceSHA256'].items())
        r['stage'] = 'complete'
    except BaseException as error:
        r['status'] = 'INCOMPLETE'
        r['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        r['finishedUTC'] = stamp()
        r['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*')
                               if p.is_file() and p.name != 'receipt.json'}
        store()
        with lane.open('a') as f: f.write('JSNOW GTA MEMORY BTS DONE ' + r['status'] + ' lane released\n')
    print(json.dumps({k: r.get(k) for k in ('status', 'nativeBudgetDelta', 'apiDispatchDelta', 'reentryElapsedSeconds')}))


if __name__ == '__main__': main()
