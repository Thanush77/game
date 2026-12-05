#!/usr/bin/env python3
"""Observe the reached initializer and direct callee after an unchanged replay.

Preserves the original entry, prepared objects, CPU model, runtime and bounds.
The added reads happen only after the terminal stop, never during execution.
"""
import argparse
from copy import deepcopy
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import time
from compare_jsnow_terminal_observation import compare

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stamp():return datetime.now(timezone.utc).isoformat()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('checks','comparison-checks','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();checks=read(a.checks);comparison=read(a.comparison_checks)
    assert checks['status']=='READ_ONLY_TERMINAL_IMAGE_CAPTURE_QUALIFIED_WITH_CURRENT_CORE_NOT_GAMEPLAY'
    assert len(checks['checks'])==2 and all(c['cases']==15 for c in checks['checks'])
    assert comparison['status']=='SAME_PROFILE_TERMINAL_COMPARISON_QUALIFIED_WITH_RELATIONSHIPS_OTHER_STATE_STRICT_NOT_GAMEPLAY'
    assert len(comparison['changedEvidenceRejected'])==12
    prior=BASE/'gta-cpuid-startup-v1';old=read(prior/'receipt.json')
    analysis=BASE/'cpuid-startup-transition-v1.json';verified=read(analysis)
    assert comparison['captureReceiptSHA256']==verified['captureReceiptSHA256']==sha(prior/'receipt.json')
    assert verified['status']=='ORIGINAL_GTA_CPU_QUERY_CONTINUATION_VERIFIED_WITH_DECLARED_MODEL_CHANGE_NOT_GAMEPLAY'
    assert old['failure']=="KeyError: 'finishedUTC'" and read(prior/'reentry.stdout')==old['result']
    prepared=BASE/'gta-cpuid-code-v1';recipe=read(prepared/'receipt.json');manifest=read(prepared/'prepared/manifest.json')
    assert sha(prepared/'receipt.json')==old['preparedReceiptSHA256']
    assert sha(prepared/'prepared/manifest.json')==comparison['manifestSHA256']==old['manifestSHA256']
    for folder,record in ((prior,old),(prepared,recipe),(a.checks.parent,checks)):
        for n,d in record['artifactSHA256'].items():assert sha(folder/n)==d,n
    for record in (old,checks,comparison):
        for n,d in record['sourceSHA256'].items():assert sha(ROOT/n)==d,n
    original=Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==old['gameSHA256']==manifest['inputSHA256']
    result=old['result'];final=result['sliceSamples'][-1];target=int(result['stopTarget'],16)
    view=result['finalCodeObservation']['imageProbes'][0]
    assert view==final['imageProbes'][0] and view['readable']and view['bytes']==32 and int(view['address'],16)==target
    code=bytes.fromhex(view['hex']);assert code[:5]==bytes.fromhex('4883ec28e8')
    callee=target+9+struct.unpack('<i',code[5:9])[0]
    assert callee==0x140001068 and target==0x14194df54
    requests=[dict(name='target',address=target,bytes=4096),dict(name='directCallee',address=callee,bytes=512),
              dict(name='caller',address=int(final['ip'],16),bytes=64),
              dict(name='initializerTable',address=int(final['registers'][3],16),bytes=256)]
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(old['sourceSHA256'])|set(checks['sourceSHA256'])|set(comparison['sourceSHA256'])|{'Scripts/capture_jsnow_initializer_images.py'}
    r=deepcopy({k:old[k]for k in ('ownerHeapWordReads','ownerPrimaryModulePath','ownerRawCommandLine','ownerSelectedExtraArguments',
        'ownerEnvironment','ownerEnvironmentUTF16Hex','ownerAnsiCodePage','explicitOwnerNlsProfile','ownerCPUProfile',
        'instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions','localInputBinding',
        'optimizedFunctionChecks','optimizedGuardChecks')})
    r.update(status='BUILDING_ORIGINAL_GTA_TERMINAL_IMAGE_OBSERVER',startedUTC=stamp(),
        priorCaptureSHA256=sha(prior/'receipt.json'),verifiedAnalysisSHA256=sha(analysis),
        observerChecksSHA256=sha(a.checks),comparisonChecksSHA256=sha(a.comparison_checks),
        gameSHA256=old['gameSHA256'],manifestSHA256=old['manifestSHA256'],preparedReceiptSHA256=sha(prepared/'receipt.json'),
        observationRequests=requests,sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},commands=[],
        runtimeCSourcesUnchanged=True,cpuProfileUnchanged=True,preparedCodeAndObjectsUnchanged=True,
        originalEntryRestarted=True,originalGuestInstructionsSkipped=0,guestCheckpointRestored=False,originalGamePatched=False,
        liveByteGuardsRequired=True,observationOnlyAfterTerminalStop=True,phoneUsed=False,
        startupComplete=False,graphicsInitialized=False,gameplayQualified=False,fps120Qualified=False,
        phone10PercentQualified=False,fiveHourHeatQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def store():(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    def run(cmd,label,timeout=300):
        cmd=list(map(str,cmd));r['commands'].append(cmd);r['stage']=label;store();start=time.monotonic()
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(cmd,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=timeout)
        r[label+'ElapsedSeconds']=time.monotonic()-start;store();return(out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW GTA INITIALIZER IMAGE OBSERVER sole build/run lane '+out.name+'\n')
    try:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        (out/'reference-profile.h').write_bytes((prior/'reference-profile.h').read_bytes())
        objects={**old['reusedTranslationObjectsSHA256'],**old['builtTranslationObjectsSHA256']}
        for n,d in objects.items():assert sha(Path(n))==d,n
        r['reusedTranslationObjectsSHA256']=objects
        harness=(prior/'OwnedStartupProfile.c').read_text();assert sha(prior/'OwnedStartupProfile.c')==old['copiedHarnessSHA256']
        anchor='#include "sources/Tests/GtaTextObservation.h"';assert harness.count(anchor)==1
        harness=harness.replace(anchor,anchor+'\n#include "sources/Tests/PreparedTerminalImageObservation.h"',1)
        anchor='    jn_gta_text_observe(observer->cpu);';assert harness.count(anchor)==1
        addition='''
    if(!observer->cpu)return 14;
    JNPreparedCPU before_cpu=*observer->cpu;JNPreparedResult before_result=result;
    JNPreparedGuestSnapshot before_snapshot={0},after_snapshot={0};
    if(!jn_prepared_session_inspect(session,&before_snapshot))return 14;
    JNTerminalImageObservation terminal[4];
'''
        for i,request in enumerate(requests):
            addition+='    if(!jn_terminal_image_capture(observer->cpu,UINT64_C('+hex(request['address'])+'),'+str(request['bytes'])+',&terminal['+str(i)+']))return 14;\n'
        addition+='''    if(memcmp(&before_cpu,observer->cpu,sizeof(before_cpu)) || memcmp(&before_result,&result,sizeof(result)) ||
       !jn_prepared_session_inspect(session,&after_snapshot) || memcmp(&before_snapshot,&after_snapshot,sizeof(before_snapshot)))return 14;
    printf(",\\\"terminalImageObservation\\\":{\\\"cpuResultAndSnapshotUnchanged\\\":true,\\\"windows\\\":[");
    for(unsigned i=0;i<4;i++){if(i)putchar(',');jn_terminal_image_print(&terminal[i]);}
    printf("]}");
'''
        harness=harness.replace(anchor,anchor+addition,1)
        source=out/'OwnedStartupTerminalImages.c';source.write_text(harness);r['harnessSHA256']=sha(source)
        previous=next(c for c in old['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        command=[str(out/'sources'/Path(x).relative_to(prior/'sources'))if x.startswith(str(prior/'sources')+'/')else
                 str(source)if x==str(prior/'OwnedStartupProfile.c')else str(out)if x==str(prior)else x for x in previous]
        command[command.index('-o')+1]=str(out/'owned-startup')
        run(command,'host-build');r['hostSHA256']=sha(out/'owned-startup')
        assert all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items())
        r['status']='RUNNING_ORIGINAL_GTA_TERMINAL_IMAGE_OBSERVER';store()
        invocation=next(c for c in old['commands']if Path(c[0]).name=='caffeinate')
        native=json.loads(run([*invocation[:2],out/'owned-startup',*invocation[3:]],'reentry',r['processDeadlineSeconds']))
        r['result']=native;r['nativeFinishedUTC']=stamp();store()
        observed=native['terminalImageObservation'];assert observed['cpuResultAndSnapshotUnchanged']
        assert len(observed['windows'])==4
        for request,window in zip(requests,observed['windows'],strict=True):
            assert int(window['address'],16)==request['address']and window['bytes']==request['bytes']
            assert window['readable'] and len(bytes.fromhex(window['hex']))==request['bytes']
        assert observed['windows'][0]['hex'].startswith(view['hex'])
        compared=deepcopy(r);compared['result'].pop('terminalImageObservation')
        compared['finishedUTC']=r['nativeFinishedUTC']
        r['comparison']=compare(old,compared,manifest)
        assert sha(original)==r['gameSHA256']and all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items())
        r['status']='ORIGINAL_GTA_INITIALIZER_LIVE_IMAGES_CAPTURED_SAME_BOUNDARY_NOT_GAMEPLAY';r['stage']='complete'
    except BaseException as error:r['status']='INCOMPLETE';r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        r['finishedUTC']=stamp();r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'};store()
        with lane.open('a')as f:f.write('JSNOW GTA INITIALIZER IMAGE OBSERVER DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],elapsedSeconds=r['reentryElapsedSeconds'],capturedImageBytes=sum(w['bytes']for w in requests))))

if __name__=='__main__':main()
