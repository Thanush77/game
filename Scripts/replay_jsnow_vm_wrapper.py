#!/usr/bin/env python3
"""Replay the actual guarded initializer coverage with qualified process VM and unchanged execution bounds."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time
from compare_jsnow_initializer_progress import compare_prefix

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stamp():return datetime.now(timezone.utc).isoformat()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prepared','capture','analysis','comparison-checks','vm-proof','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();prior=BASE/'gta-cpuid-startup-v1';old=read(prior/'receipt.json')
    capture=read(a.capture);analysis=read(a.analysis);prepared=a.prepared.resolve();recipe=read(prepared/'receipt.json')
    manifest=read(prepared/'prepared/manifest.json');old_manifest=read(BASE/'gta-cpuid-code-v1/prepared/manifest.json')
    comparison=read(a.comparison_checks)
    vm=read(a.vm_proof);before=BASE/'virtual-memory-before-v1';frozen=read(before/'manifest.json')
    assert vm['status']=='PROCESS_SHARED_DATA_VM_QUALIFIED_WITH_EXACT_GTA_CANDIDATE_SIZE_NOT_GAMEPLAY'and not vm.get('failure')
    assert recipe['virtualMemoryQualificationSHA256']==sha(a.vm_proof)
    assert recipe['sourceBeforeManifestSHA256']==vm['sourceBeforeManifestSHA256']==sha(before/'manifest.json')
    for n,d in vm['artifactSHA256'].items():assert sha(a.vm_proof.parent/n)==d,n
    for n,d in vm['sourceSHA256'].items():assert sha(ROOT/n)==d,n
    def old_source(n):return before/n if n in frozen['filesSHA256']else ROOT/n
    assert comparison['status']=='INITIALIZER_PREFIX_COMPARISON_QUALIFIED_OTHER_FIELDS_STRICT_NOT_GAMEPLAY'
    assert comparison['captureReceiptSHA256']==sha(prior/'receipt.json')and len(comparison['changedEvidenceRejected'])==12
    for n,d in comparison['sourceSHA256'].items():assert sha(old_source(n))==d,n
    assert capture['status']=='ORIGINAL_GTA_INITIALIZER_LIVE_IMAGES_CAPTURED_SAME_BOUNDARY_NOT_GAMEPLAY'
    assert capture['comparison']['all223RecordsCompared']and capture['priorCaptureSHA256']==sha(prior/'receipt.json')
    assert analysis['captureReceiptSHA256']==recipe['captureReceiptSHA256']==sha(a.capture)
    assert recipe['status']=='ACTUAL_GTA_INITIALIZER_LIVE_WINDOWS_PREPARED_NOT_EXECUTED'
    assert recipe['analysisSHA256']==sha(a.analysis)and recipe['priorOperationsIdentical']
    assert recipe['manifestSHA256']==sha(prepared/'prepared/manifest.json')
    assert manifest['binaryAssets']==old_manifest['binaryAssets']and manifest['preparedInstructionGuardVersion']==2
    assert not manifest['runtimeCodeGeneration']
    for n,op in old_manifest['operations'].items():assert manifest['operations'][n]==op,n
    for folder,record in ((a.capture.parent,capture),(prepared,recipe),(prior,old)):
        for n,d in record['artifactSHA256'].items():assert sha(folder/n)==d,n
        for n,d in record['sourceSHA256'].items():assert sha(ROOT/n if folder==prepared else old_source(n))==d,n
    original=Path(old['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==old['gameSHA256']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(recipe['sourceSHA256'])|set(comparison['sourceSHA256'])|set(vm['sourceSHA256'])|{'Scripts/replay_jsnow_vm_wrapper.py'}
    r={k:old[k]for k in ('ownerHeapWordReads','ownerPrimaryModulePath','ownerRawCommandLine','ownerSelectedExtraArguments',
        'ownerEnvironment','ownerEnvironmentUTF16Hex','ownerAnsiCodePage','explicitOwnerNlsProfile','ownerCPUProfile',
        'instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions','localInputBinding')}
    r.update(status='BUILDING_ORIGINAL_GTA_INITIALIZER_COVERAGE',startedUTC=stamp(),
        previousStartupReceiptSHA256=sha(prior/'receipt.json'),observationReceiptSHA256=sha(a.capture),
        observationAnalysisSHA256=sha(a.analysis),preparedReceiptSHA256=sha(prepared/'receipt.json'),
        comparisonChecksSHA256=sha(a.comparison_checks),
        gameSHA256=old['gameSHA256'],manifestSHA256=sha(prepared/'prepared/manifest.json'),
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},commands=[],
        reusedTranslationObjectsSHA256={},builtTranslationObjectsSHA256={},
        runtimeCSourcesUnchanged=False,intentionalRuntimeChangedSources=vm['intentionalChangedSources'],
        virtualMemoryQualificationSHA256=sha(a.vm_proof),sourceBeforeManifestSHA256=sha(before/'manifest.json'),
        cpuProfileUnchanged=True,originalEntryRestarted=True,
        originalGuestInstructionsSkipped=0,guestCheckpointRestored=False,originalGamePatched=False,
        liveByteGuardsRequired=True,projectionQualificationEvidenceReusedNotRerun=True,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def store():(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    def run(cmd,label,timeout=300):
        cmd=list(map(str,cmd));r['commands'].append(cmd);r['stage']=label;store();started=time.monotonic()
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(cmd,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=timeout)
        r[label+'ElapsedSeconds']=time.monotonic()-started;store();return(out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW GTA LIVE INITIALIZER sole build/run lane '+out.name+'\n')
    try:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        (out/'reference-profile.h').write_bytes((prior/'reference-profile.h').read_bytes())
        harness=(prior/'OwnedStartupProfile.c').read_text();assert sha(prior/'OwnedStartupProfile.c')==old['copiedHarnessSHA256']
        anchor='#include "sources/Tests/GtaTextObservation.h"';assert harness.count(anchor)==1
        harness=harness.replace(anchor,anchor+'\n#include "sources/Tests/PreparedTerminalImageObservation.h"',1)
        anchor='    jn_gta_text_observe(observer->cpu);';assert harness.count(anchor)==1
        addition='''
    if(!observer->cpu)return 14;
    JNPreparedCPU before_cpu=*observer->cpu;JNPreparedResult before_result=result;
    JNPreparedGuestSnapshot before_snapshot={0},after_snapshot={0};
    if(!jn_prepared_session_inspect(session,&before_snapshot))return 14;
    const uint64_t addresses[4]={last.ip,result.stop_target,last.reg[0],last.reg[3]};
    const size_t sizes[4]={4096,4096,512,256};
    JNTerminalImageObservation terminal[4];int admitted[4];
    for(unsigned i=0;i<4;i++)admitted[i]=jn_terminal_image_capture(observer->cpu,addresses[i],sizes[i],&terminal[i]);
    if(memcmp(&before_cpu,observer->cpu,sizeof(before_cpu)) || memcmp(&before_result,&result,sizeof(result)) ||
       !jn_prepared_session_inspect(session,&after_snapshot) || memcmp(&before_snapshot,&after_snapshot,sizeof(before_snapshot)))return 14;
    printf(",\\\"terminalImageObservation\\\":{\\\"cpuResultAndSnapshotUnchanged\\\":true,\\\"windows\\\":[");
    for(unsigned i=0;i<4;i++){
        printf("%s{\\\"requestAdmitted\\\":%s,\\\"window\\\":",i ? ",":"",admitted[i] ? "true":"false");
        jn_terminal_image_print(&terminal[i]);putchar('}');
    }
    printf("]}");
    printf(",\\\"virtualMemoryAtStop\\\":{\\\"observedAllocations\\\":[");
    unsigned allocation_count=0;
    for(unsigned i=0;i<observer->count;i++) {
        const JNStartupAPICall *call=observer->calls+i;
        if(!call->entry || strcmp(call->entry->name,"VirtualAlloc") || !call->handled || !call->rax_after)continue;
        uint64_t address=call->rax_after,size=call->arguments[1];
        printf("%s{\\\"call\\\":%u,\\\"address\\\":\\\"0x%llx\\\",\\\"requestedBytes\\\":%llu,\\\"queries\\\":[",
            allocation_count++ ? ",":"",i+1,(unsigned long long)address,(unsigned long long)size);
        const uint64_t offsets[2]={0,size>=4096 ? size-4096:0};
        for(unsigned j=0;j<2;j++) {
            JNPreparedMemoryRegion q={0};int valid=offsets[j]<=UINT64_MAX-address &&
                jn_prepared_query_memory(observer->cpu,address+offsets[j],&q);
            printf("%s{\\\"valid\\\":%s,\\\"base\\\":\\\"0x%llx\\\",\\\"allocation\\\":\\\"0x%llx\\\",\\\"bytes\\\":%llu,\\\"initial\\\":%u,\\\"state\\\":%u,\\\"protection\\\":%u,\\\"type\\\":%u}",
                j ? ",":"",valid ? "true":"false",(unsigned long long)q.base,(unsigned long long)q.allocation,
                (unsigned long long)q.bytes,q.initial,q.state,q.protection,q.type);
        }
        printf("],\\\"sampleWindows\\\":[");
        const uint64_t samples[3]={address,size>=4128 && size<=UINT64_MAX-address ? address+size-4128:0,
            size>=4096 && size<=UINT64_MAX-address ? address+size-4096:0};
        for(unsigned j=0;j<3;j++) {
            const uint8_t *data=samples[j] ? jn_prepared_memory(observer->cpu,samples[j],32,0):NULL;
            printf("%s{\\\"address\\\":\\\"0x%llx\\\",\\\"bytes\\\":32,\\\"readable\\\":%s,\\\"hex\\\":\\\"",
                j ? ",":"",(unsigned long long)samples[j],data ? "true":"false");
            if(data)for(unsigned k=0;k<32;k++)printf("%02x",data[k]);printf("\\\"}");
        }
        printf("]}");
    }
    printf("]}");
    if(memcmp(&before_cpu,observer->cpu,sizeof(before_cpu)) || memcmp(&before_result,&result,sizeof(result)) ||
       !jn_prepared_session_inspect(session,&after_snapshot) || memcmp(&before_snapshot,&after_snapshot,sizeof(before_snapshot)))return 14;
'''
        harness=harness.replace(anchor,anchor+addition,1)
        host_source=out/'OwnedStartupLiveInitializer.c';host_source.write_text(harness);r['harnessSHA256']=sha(host_source)
        flags=['-std=c11','-O3','-flto=thin','-Wall','-Wextra','-Werror',
               '-I',out/'sources/jsnow/Windows','-I',out/'sources/Tests','-I',out]
        cached={Path(n).stem:(Path(n),d)for n,d in {**old['reusedTranslationObjectsSHA256'],**old['builtTranslationObjectsSHA256']}.items()}
        objects=[]
        for n,d in manifest['translationUnits'].items():
            source=prepared/'prepared'/n;assert sha(source)==d,n;candidate=cached.get(source.stem)
            if candidate and old_manifest['translationUnits'].get(n)==d:
                path,expected=candidate;assert sha(path)==expected
                r['reusedTranslationObjectsSHA256'][str(path)]=expected
            else:
                path=out/(source.stem+'.o')
                run(['xcrun','clang',*flags,'-Djn_prepared_budget=jn_startup_observed_budget','-c',source,'-o',path],source.stem+'-build')
                r['builtTranslationObjectsSHA256'][str(path)]=sha(path)
            objects.append(path)
        phase=out/'phase-checks'
        run(['xcrun','clang',*flags,out/'sources/Tests/PreparedStartupPhaseChecks.c',*objects,'-o',phase],'phase-build')
        invocation=next(c for c in old['commands']if Path(c[0]).name=='phase-checks')
        r['optimizedFunctionChecks']=json.loads(run([phase,*invocation[1:]],'phase-checks'))
        assert r['optimizedFunctionChecks']==old['optimizedFunctionChecks']
        guard=a.vm_proof.parent/'guards'
        assert sha(guard)==vm['artifactSHA256']['guards']
        r['optimizedGuardChecks']=json.loads(run([guard],'core-guards'));assert r['optimizedGuardChecks']==vm['codeGuardRegression']==old['optimizedGuardChecks']
        previous=next(c for c in old['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        command=[];inserted=False;old_objects={str(v[0])for v in cached.values()}
        for arg in previous:
            if arg in old_objects:
                if not inserted:command.extend(map(str,objects));inserted=True
                continue
            if arg.startswith(str(prior/'sources')+'/'):arg=str(out/'sources'/Path(arg).relative_to(prior/'sources'))
            if arg==str(prior/'OwnedStartupProfile.c'):arg=str(host_source)
            if arg==str(prior):arg=str(out)
            command.append(arg)
        assert inserted;command[command.index('-o')+1]=str(out/'owned-startup')
        run(command,'host-build');r['hostSHA256']=sha(out/'owned-startup')
        assert all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items())
        r['status']='RUNNING_ORIGINAL_GTA_INITIALIZER_COVERAGE';store()
        invocation=next(c for c in old['commands']if Path(c[0]).name=='caffeinate')
        native=json.loads(run([*invocation[:2],out/'owned-startup',*invocation[3:]],'reentry',r['processDeadlineSeconds']))
        r['result']=native;r['finishedUTC']=stamp();store()
        assert native['nativeInstructions']<=r['instructionCeiling']and not native['interpreterInstructions']and not native['apiTraceTruncated']
        if native['observationWallLimitReached']:r['status']='ORIGINAL_GTA_INITIALIZER_REPLAY_WALL_BOUND_NOT_GAMEPLAY'
        else:
            r['comparison']=compare_prefix(old,r,manifest)
            r['nativeBudgetDelta']=native['nativeInstructions']-old['result']['nativeInstructions']
            r['apiDispatchDelta']=native['apiCalls']-old['result']['apiCalls']
            r['newBackendRecords']=native['apiTrace'][223:]
            r['status']='ORIGINAL_GTA_INITIALIZER_GUARDED_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
        assert sha(original)==r['gameSHA256']and all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items())
        previous_initializer=read(BASE/'gta-live-initializer-startup-v2/receipt.json')
        assert native['apiTrace'][223]==previous_initializer['result']['apiTrace'][223]
        r['priorCriticalSectionRecord224Compared']=True
        r['nativeBudgetDeltaFromLatestInitializer']=native['nativeInstructions']-previous_initializer['result']['nativeInstructions']
        r['apiDispatchDeltaFromLatestInitializer']=native['apiCalls']-previous_initializer['result']['apiCalls']
        r['stage']='complete'
    except BaseException as error:r['status']='INCOMPLETE';r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        r['finishedUTC']=stamp();r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'};store()
        with lane.open('a')as f:f.write('JSNOW GTA LIVE INITIALIZER DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k)for k in ('status','nativeBudgetDelta','apiDispatchDelta','reentryElapsedSeconds')}))

if __name__=='__main__':main()
