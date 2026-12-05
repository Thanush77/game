#!/usr/bin/env python3
"""Observe one qualified memory-unpack site after the unchanged audited prefix.

This is a bounded compatibility experiment, not admission of a playable title.
Whole new function behavior remains unqualified. Explicit stops, original byte
guards and all existing native/process/diagnostic limits remain in force.
"""
import argparse
from datetime import datetime,timezone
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
from jsnow_startup_input_requests import plan as requests_plan
from jsnow_packed_sites_startup_prefix import compare, AUDIT
from qualify_jsnow_owner_link_snapshot_differences import check as compare_snapshots
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def stamp():return datetime.now(timezone.utc).isoformat()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('candidate','cache','before','structure','splits','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--bindings',type=Path,required=True)
    args=parser.parse_args()
    folder,cache_dir,before_dir,structure_dir,split_dir,out=[getattr(args,n).resolve()for n in
        ('candidate','cache','before','structure','splits','output')]
    for p in (folder,cache_dir,before_dir,structure_dir,split_dir,out):p.relative_to(BASE)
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
    recipe,cached,before,structure,splits=[read(p/'receipt.json')for p in
        (folder,cache_dir,before_dir,structure_dir,split_dir)]
    for p,r in ((folder,recipe),(cache_dir,cached),(before_dir,before),(structure_dir,structure),(split_dir,splits)):
        core.verify_files(p,r)
    assert recipe['status']=='CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert structure['status']=='BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    assert splits['status']=='EXACT_RIP_UNPACK_MEMORY_EFFECT_MATCHES_INTEL_AND_OWNED_CORE_NOT_GAMEPLAY'
    assert structure['preparationReceiptSHA256']==sha(folder/'receipt.json')
    assert recipe['emitterQualificationSHA256']==sha(split_dir/'receipt.json')
    assert recipe['specificNewMemoryUnpackOnly'] and recipe['instructionEmittersChanged']
    assert not recipe['runtimeChanged'] and not recipe['exactExistingEmitterNewAddressOnly']
    extension=read(folder/'prepared/manifest.json')['memoryUnpackExtension']
    assert extension['admittedAddresses']==[0x14196aa2f,0x14196aa57,0x14196aa82,0x14196aab0]
    assert extension['qualificationSHA256']==sha(split_dir/'receipt.json')
    assert extension['supportedForms']=={'0x14196aa2f':'0f14154ab50800',
        '0x14196aa57':'0f141522b50800','0x14196aa82':'0f1415f7b40800',
        '0x14196aab0':'0f141dc9b40800'}
    assert splits['referenceSites']==extension['supportedForms']
    assert splits['referenceBodiesIdenticalWithinDestination'] is True
    assert splits['supportedDestinationRegisters']==[2,3]
    assert splits['referenceAddress']=='0x14196aa2f' and splits['referenceForm']=='0f14154ab50800'
    assert splits['hostOracleArchitecture']=='x86_64' and splits['hostOracleVendor']=='GenuineIntel'
    assert splits['hostOracleProcessTranslated'] is False
    assert [r['optimization']for r in splits['checks']]==['O1','O3']
    assert all(r['intelHardwareOracle'] and r['intelCases']==32768 and r['destinationRegisters']==[2,3] for r in splits['checks'])
    assert [r['optimization']for r in splits['coreChecks']]==['O1','O3']
    assert all(r['realCoreCases']==24 and r['destinationRegisters']==[2,3] and r['memoryPermissionsAndInstructionGuards'] and r['nondefaultFPControlsPreserved']for r in splits['coreChecks'])
    assert before['stage']=='complete' and 'OBSERVED_NOT_GAMEPLAY'in before['status']
    assert before['result']==read(before_dir/'reentry.stdout') and len(before['result']['apiTrace'])==34897
    assert before['result']['status']==9 and before['result']['resumeAddress']=='0x14196aa2f'
    assert recipe['captureReceiptSHA256']==sha(before_dir/'receipt.json')
    # The baseline introduced no API calls: preserve the same independently
    # audited history, rather than manufacture a new API-tail certificate.
    assert before['apiDispatchDelta']==0 and before['additionalBackendRecords']==[]
    assert before['comparison']['allPriorAPIRecordsCompared']
    assert before['comparison']['priorAPIRecordsCompared']==34897
    historical_capture=BASE/'gta-packed-sites-startup-v1/receipt.json'
    assert read(AUDIT)['captureReceiptSHA256']==sha(historical_capture)
    assert before['previousStartupReceiptSHA256']==sha(historical_capture)
    assert cached['hostBuildExecuted']
    assert (cached['stage']=='reentry' and cached['status']=='INCOMPLETE' and not cached.get('result')) or (cached['stage']=='complete' and 'OBSERVED_NOT_GAMEPLAY' in cached['status'])
    assert cached['harnessSHA256']==before['harnessSHA256']
    assert cached['compiledRuntimeSourceSHA256']==before['compiledRuntimeSourceSHA256']
    assert (before['instructionCeiling'],before['nativeWallSeconds'],before['processDeadlineSeconds'],
            before['targetFollowupInstructions'])==(18000000000,1485,1500,4000000)
    assert all(cached[k]==before[k]for k in ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions'))
    parent=Path(recipe['preparationParentPath'])
    parent.relative_to(BASE)
    manifest=build_manifest(folder/'prepared/manifest.json',recipe['manifestSHA256'])
    previous=parent_manifest(parent,cached,recipe,manifest)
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
    sources=('Scripts/observe_jsnow_unpack_memory_candidate.py','Scripts/jsnow_packed_sites_startup_prefix.py','Scripts/audit_jsnow_packed_sites_api_tail.py','Scripts/jsnow_packed_site_startup_prefix.py','Scripts/audit_jsnow_packed_site_api_tail.py','Scripts/jsnow_allocation_caller_startup_prefix.py','Scripts/audit_jsnow_known_api_tail.py','Scripts/audit_jsnow_float_prefix_api_tail.py','Scripts/audit_jsnow_allocation_caller_api_tail.py','Scripts/jsnow_float_prefix_startup_prefix.py','Scripts/audit_jsnow_structure_bindings.py','Scripts/observe_jsnow_stack_handoff_candidate.py','Scripts/jsnow_registry_startup_prefix.py','Scripts/audit_jsnow_registry_progress.py','Scripts/observe_jsnow_current_candidate.py','Scripts/observe_jsnow_prepared_candidate.py','Scripts/jsnow_current_startup_prefix.py','Scripts/jsnow_retained_startup_prefix.py',
             'Scripts/jsnow_replay_cache.py','Scripts/jsnow_startup_input_requests.py',
             'Scripts/jsnow_packed_double_int.py','Scripts/jsnow_unpack_low_memory.py','Scripts/jsnow_unpack_memory.py',
             'Scripts/jsnow_post_stop_requests.py','Scripts/qualify_jsnow_owner_link_snapshot_differences.py')
    report.update(status='BUILDING_BOUNDED_ORIGINAL_GTA_BATCH',stage='preflight',startedUTC=stamp(),
        previousStartupReceiptSHA256=sha(before_dir/'receipt.json'),preparedReceiptSHA256=sha(folder/'receipt.json'),
        manifestSHA256=recipe['manifestSHA256'],preparationDirectory=str(folder),
        inputBindingsReceiptSHA256=sha(binding_path),
        cachedBuildReceiptSHA256=sha(cache_dir/'receipt.json'),structureReceiptSHA256=sha(structure_dir/'receipt.json'),
        prefixQualificationSHA256=sha(split_dir/'receipt.json'),retainedAPITailAuditSHA256=sha(AUDIT),harnessSHA256=cached['harnessSHA256'],
        sourceSHA256={n:sha(ROOT/n)for n in sources},frozenBaselineSourceSHA256=before['sourceSHA256'],
        commands=[],builtTranslationObjectsSHA256={},reusedTranslationObjectsSHA256={},
        actualCompiledSourceRoot=str(runtime),originalEntryRestarted=True,guestCheckpointRestored=False,
        originalGuestInstructionsSkipped=0,originalGamePatched=False,liveByteGuardsRequired=True,
        compiledRuntimeChanged=False,wholeNewFunctionBehaviorQualified=False,
        exactNewMemoryUnpackQualified=True,originalMXCSRObserved=False,
        batchAdmissionIsBoundedObservationOnly=True,allEarlierSupportedInstructionDescriptionsPreserved=True,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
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
                            validate_requests(acquisition['requests'])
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
