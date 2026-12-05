#!/usr/bin/env python3
"""Replay the full captured allocation helper and collect read-only uncovered-code frontiers."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time
from compare_jsnow_vm_progress import compare_prefix
from prepare_jsnow_allocation_helper import verify

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stamp():return datetime.now(timezone.utc).isoformat()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('prepared','comparison-checks','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    prior=BASE/'gta-memory-divide-startup-v1'
    old_path=prior/'receipt.json';old=read(old_path)
    anchor_path=BASE/'gta-vm-forwarder-startup-v1/receipt.json';anchor=read(anchor_path)
    baseline_path=BASE/'gta-cpuid-startup-v1/receipt.json';baseline=read(baseline_path)
    analysis_path=BASE/'memory-divide-investigation-v1.json';analysis=read(analysis_path)
    prepared=a.prepared.resolve();recipe=read(prepared/'receipt.json')
    manifest=read(prepared/'prepared/manifest.json')
    old_manifest_path=BASE/'gta-memory-divide-code-v2/prepared/manifest.json'
    old_manifest=read(old_manifest_path)
    comparison=read(a.comparison_checks)
    qualification_path=BASE/'code-window-capacity-candidate-v1/receipt.json';qualification=read(qualification_path)
    assert old['status']=='ORIGINAL_GTA_MEMORY_DIVIDE_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert not old.get('failure') and read(prior/'reentry.stdout')==old['result']
    assert old['qualified235RecordAnchorSHA256']==sha(anchor_path)
    assert analysis['status']=='ACTUAL_GTA_MEMORY_DIVIDE_ALLOCATION_RESULTS_AND_TABLE_STORES_VERIFIED_NOT_GAMEPLAY'
    assert analysis['captureReceiptSHA256']==sha(old_path)
    assert recipe['status']=='ACTUAL_GTA_COMPLETE_CAPTURED_ALLOCATION_HELPER_PREPARED_NOT_EXECUTED'
    assert recipe['captureReceiptSHA256']==sha(old_path) and recipe['analysisSHA256']==sha(analysis_path)
    assert recipe['manifestSHA256']==sha(prepared/'prepared/manifest.json')
    assert recipe['priorSupportedOperationsIdentical'] and recipe['entryRootsUnchanged']
    assert not recipe['runtimeChanged'] and recipe['compilerChanged']
    assert recipe['capacityQualificationSHA256']==sha(qualification_path)
    assert qualification['status']=='EXPLICIT_49_BYTE_CAPTURE_EXTENSION_CANDIDATE_PREPARES_ORIGINAL_HELPER_NOT_EXECUTED'
    assert manifest['binaryAssets']==old_manifest['binaryAssets']
    assert manifest['preparedInstructionGuardVersion']==2 and not manifest['runtimeCodeGeneration']
    replaced=[]
    for n,op in old_manifest['operations'].items():
        current=manifest['operations'][n]
        if current==op:continue
        if {k:v for k,v in op.items()if k!='codeWindowSHA256'}=={k:v for k,v in current.items()if k!='codeWindowSHA256'}:
            assert 0x12e3ce4<=int(n)<0x12e3e26;continue
        assert int(n)in(0x12e3e26,0x12e3e39) and op['control']=='unsupported' and op['codeWindowRequired']
        replaced.append(n)
    assert replaced==recipe['onlyUncoveredStopReplaced']
    assert comparison['status']=='VM_235_RECORD_COMPARISON_QUALIFIED_NOT_GAMEPLAY'
    assert comparison['captureReceiptSHA256']==sha(anchor_path)
    assert len(comparison['alteredEvidenceRejected'])==14
    assert recipe['windows']==len(manifest['executionCodeWindows'])==60
    assert recipe['capturedBytes']==sum(w['bytes']for w in manifest['executionCodeWindows'])==65585
    assert not recipe['actualHelperReturned'] and not recipe['executionBoundsChanged']
    assert recipe['fullCapturedHelperPrepared'] and manifest['executionWindowByteLimit']==65585
    for folder,record in ((prior,old),(prepared,recipe),(analysis_path.parent,analysis),
                          (a.comparison_checks.parent,comparison),(qualification_path.parent,qualification)):
        verify(folder,record)
    assert compare_prefix(baseline,anchor,old,old_manifest)==old['comparison']
    assert compare_prefix(baseline,anchor,old,manifest)==old['comparison']
    original=Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==old['gameSHA256']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(old['sourceSHA256'])|set(recipe['sourceSHA256'])|set(comparison['sourceSHA256'])|{
        'Scripts/replay_jsnow_allocation_helper.py','Scripts/prepare_jsnow_allocation_helper.py'}
    r={k:old[k]for k in ('ownerHeapWordReads','ownerPrimaryModulePath','ownerRawCommandLine',
        'ownerSelectedExtraArguments','ownerEnvironment','ownerEnvironmentUTF16Hex','ownerAnsiCodePage',
        'explicitOwnerNlsProfile','ownerCPUProfile','instructionCeiling','nativeWallSeconds',
        'processDeadlineSeconds','targetFollowupInstructions','localInputBinding')}
    r.update(status='BUILDING_ORIGINAL_GTA_ALLOCATION_HELPER',startedUTC=stamp(),
        previousStartupReceiptSHA256=sha(old_path),qualified235RecordAnchorSHA256=sha(anchor_path),
        previousAnalysisSHA256=sha(analysis_path),qualifiedPrefixAnchorSHA256=sha(baseline_path),
        preparedReceiptSHA256=sha(prepared/'receipt.json'),comparisonChecksSHA256=sha(a.comparison_checks),
        virtualMemoryQualificationSHA256=old['virtualMemoryQualificationSHA256'],
        capacityQualificationSHA256=sha(qualification_path),gameSHA256=old['gameSHA256'],
        manifestSHA256=sha(prepared/'prepared/manifest.json'),sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},
        commands=[],reusedTranslationObjectsSHA256={},builtTranslationObjectsSHA256={},
        runtimeCSourcesUnchanged=True,compilerUnchanged=False,onlyPreparationBytePolicyChanged=True,
        cpuProfileUnchanged=True,originalEntryRestarted=True,originalGuestInstructionsSkipped=0,
        guestCheckpointRestored=False,originalGamePatched=False,liveByteGuardsRequired=True,
        projectionQualificationEvidenceReusedNotRerun=True,startupComplete=False,graphicsInitialized=False,
        gameFrameProduced=False,gameplayQualified=False,phoneUsed=False,fps120Qualified=False,
        phone10PercentQualified=False,fiveHourHeatQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def store():(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    def run(command,label,timeout=300):
        command=list(map(str,command));r['commands'].append(command);r['stage']=label;store()
        start=time.monotonic()
        with (out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=timeout)
        r[label+'ElapsedSeconds']=time.monotonic()-start;store()
        return (out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW GTA ALLOCATION HELPER sole build/run lane '+out.name+'\n')
    try:
        for n in sorted(names):
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run(['cp','-c',ROOT/n,dest],check=True)
        (out/'reference-profile.h').write_bytes((prior/'reference-profile.h').read_bytes())
        host_source=out/'OwnedStartupConsumer.c'
        assert sha(prior/host_source.name)==old['harnessSHA256']
        subprocess.run(['cp','-c',prior/host_source.name,host_source],check=True)
        # Observe all existing uncovered-code frontiers after execution stops.
        # This is read-only evidence collection, not execution permission or code injection.
        targets=sorted({0x140000000+int(n)for n,o in manifest['operations'].items()
                        if o.get('control')=='unsupported'})
        assert 0x1412dde88 in targets and 1<=len(targets)<=128
        count=12+len(targets)
        harness=host_source.read_text()
        old_array='const uint64_t addresses[12]={last.ip,result.stop_target,last.reg[0],last.reg[3],UINT64_C(0x141f19190),UINT64_C(0x142f7660c),UINT64_C(0x141f19168),UINT64_C(0x141f1b4c0),UINT64_C(0x141f1b4d0),UINT64_C(0x141f1c4d0),UINT64_C(0x141f1d4d0),UINT64_C(0x141f1e4d0)};'
        new_array=old_array.replace('addresses[12]',f'addresses[{count}]')[:-2]+','+','.join(f'UINT64_C({v})'for v in targets)+'};'
        replacements={old_array:new_array,
            'const size_t sizes[12]={4096,4096,512,256,1024,4,24,4,4096,4096,4096,4096};':
                f'const size_t sizes[{count}]={{4096,4096,512,256,1024,4,24,4,4096,4096,4096,4096,'+','.join('4096'for _ in targets)+'};',
            'JNTerminalImageObservation terminal[12];int admitted[12];':
                f'JNTerminalImageObservation terminal[{count}];int admitted[{count}];',
            'for(unsigned i=0;i<12;i++)':f'for(unsigned i=0;i<{count};i++)'}
        for before,after in replacements.items():
            assert harness.count(before)==(2 if before.startswith('for(')else 1)
            harness=harness.replace(before,after)
        host_source.write_text(harness)
        r['harnessSHA256']=sha(host_source);r['harnessUnchanged']=False
        r['harnessChange']=dict(postStopReadOnlyFrontierRequests=[dict(address=hex(v),bytes=4096)for v in targets],
            originalFirst12RequestsPreserved=True,cpuResultAndSessionSnapshotInvarianceRequired=True,
            guestMutation=False,originalInvocationUnchanged=True)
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
        # Runtime and earlier admitted instruction bodies are unchanged; new DIV is separately qualified.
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
        run(command, 'host-build')
        r['hostSHA256'] = sha(out / 'owned-startup')
        assert all(sha(ROOT / n) == d for n, d in r['sourceSHA256'].items())
        r['status'] = 'RUNNING_ORIGINAL_GTA_ALLOCATION_HELPER'
        store()
        previous = next(c for c in old['commands'] if Path(c[0]).name == 'caffeinate')
        native = json.loads(run([*previous[:2], out / 'owned-startup', *previous[3:]], 'reentry', r['processDeadlineSeconds']))
        r['result'] = native
        r['finishedUTC'] = stamp()
        store()
        assert native['nativeInstructions'] <= r['instructionCeiling']
        assert not native['interpreterInstructions'] and not native['apiTraceTruncated']
        if native['observationWallLimitReached']:
            r['status'] = 'ORIGINAL_GTA_ALLOCATION_HELPER_WALL_BOUND_NOT_GAMEPLAY'
        else:
            r['comparison'] = compare_prefix(baseline, anchor, r, manifest)
            r['nativeBudgetDelta'] = native['nativeInstructions'] - old['result']['nativeInstructions']
            r['apiDispatchDelta'] = native['apiCalls'] - old['result']['apiCalls']
            assert native['apiTrace'][235:239]==old['result']['apiTrace'][235:239]
            r['newBackendRecords'] = native['apiTrace'][239:]
            r['status'] = 'ORIGINAL_GTA_ALLOCATION_HELPER_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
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
        with lane.open('a') as f: f.write('JSNOW GTA ALLOCATION HELPER DONE ' + r['status'] + ' lane released\n')
    print(json.dumps({k: r.get(k) for k in ('status', 'nativeBudgetDelta', 'apiDispatchDelta', 'reentryElapsedSeconds')}))


if __name__ == '__main__': main()
