#!/usr/bin/env python3
"""Replay original-entry GTA with the qualified, explicit Mac CPU model."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time
from compare_jsnow_cpu_profile import compare_prefix

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(path):return json.loads(path.read_bytes())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('checks','comparison-checks','prepared','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();checks=read(a.checks);comparison=read(a.comparison_checks)
    assert checks['status']=='BOUNDED_CPUID_AND_EXPLICIT_MAC_REFERENCE_PROFILE_QUALIFIED_NOT_COMPLETE_ISA_OR_GAMEPLAY'
    assert comparison['status']=='DECLARED_CPU_IDENTITY_OUTPUT_COMPARISON_QUALIFIED_OTHER_STATE_STRICT_NOT_GAMEPLAY'
    assert comparison['checksReceiptSHA256']==sha(a.checks) and len(comparison['controls'])==10
    capture=BASE/'gta-initializer-register-startup-v1/receipt.json';old=read(capture);prior=capture.parent
    analysis_file=BASE/'initializer-register-transition-v1.json';analysis=read(analysis_file)
    assert old['failure']==analysis['rawReplayReportingFailure']=="AssertionError: (203, {'raxAfter'})"
    assert old['status']=='INCOMPLETE' and old['stage']=='reentry' and analysis['rawNativeEvidenceVerified']
    assert analysis['captureReceiptSHA256']==comparison['captureReceiptSHA256']==checks['captureReceiptSHA256']==sha(capture)
    assert old['result']['status']==9 and old['result']['resumeAddress']=='0x141809c9f'
    assert read(prior/'reentry.stdout')==old['result']
    previous=BASE/'gta-initializer-register-code-v4';old_recipe=read(previous/'receipt.json')
    old_manifest=read(previous/'prepared/manifest.json')
    prepared=a.prepared.resolve();recipe=read(prepared/'receipt.json');manifest=read(prepared/'prepared/manifest.json')
    assert recipe['status']=='ORIGINAL_GTA_CPU_QUERY_REPREPARED_WITH_QUALIFIED_LOWERING_NOT_EXECUTED'
    assert recipe['checksReceiptSHA256']==sha(a.checks) and recipe['captureReceiptSHA256']==sha(capture)
    assert recipe['analysisSHA256']==sha(analysis_file)
    assert recipe['previousPreparationReceiptSHA256']==sha(previous/'receipt.json')==old['preparedReceiptSHA256']
    assert recipe['manifestSHA256']==comparison['manifestSHA256']==sha(prepared/'prepared/manifest.json')
    assert old['manifestSHA256']==sha(previous/'prepared/manifest.json')
    assert manifest['binaryAssets']==old_manifest['binaryAssets'] and manifest['preparedInstructionGuardVersion']==2
    assert manifest['executionCodeWindows']==old_manifest['executionCodeWindows'] and not manifest['runtimeCodeGeneration']
    assert manifest['executionEntryRoots']==old_manifest['executionEntryRoots']
    changed=set(checks['intentionalChangedSources']);before=BASE/'cpuid-before-v1'
    for directory,record in ((a.checks.parent,checks),(previous,old_recipe),(prior,old),(prepared,recipe)):
        for name,digest in record['artifactSHA256'].items():assert sha(directory/name)==digest,name
    for record in (checks,comparison,recipe):
        for name,digest in record['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    for name,digest in old['sourceSHA256'].items():
        assert sha(prior/'sources'/name)==digest,name
        assert sha(before/name if name in changed else ROOT/name)==digest,name
    cpu_struct=lambda value:re.search(r'typedef struct JNPreparedCPU \{.*?\} JNPreparedCPU;',value,re.S)[0]
    assert cpu_struct((before/'jsnow/Windows/PreparedPE.h').read_text())==cpu_struct((ROOT/'jsnow/Windows/PreparedPE.h').read_text())
    original=Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==old['gameSHA256']==manifest['inputSHA256']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(recipe['sourceSHA256'])|set(comparison['sourceSHA256'])|{'Scripts/replay_jsnow_cpuid_startup.py'}
    r=dict(status='BUILDING_LOCAL_GTA_CPUID_STARTUP',stage='freeze',startedUTC=datetime.now(timezone.utc).isoformat(),
        previousStartupReceiptSHA256=sha(capture),previousVerifiedAnalysisSHA256=sha(analysis_file),
        preparedReceiptSHA256=sha(prepared/'receipt.json'),checksReceiptSHA256=sha(a.checks),
        comparisonChecksSHA256=sha(a.comparison_checks),manifestSHA256=recipe['manifestSHA256'],gameSHA256=old['gameSHA256'],
        localInputBinding=old['localInputBinding'],ownerCPUProfile=checks['referenceProfile'],cpuProfileChangedExplicitly=True,
        runtimeCSourcesUnchanged=False,intentionalChangedSources=sorted(changed),reusedObjectsCPUABIUnchanged=True,
        sourceSHA256={n:sha(ROOT/n) for n in sorted(names)},commands=[],reusedTranslationObjectsSHA256={},builtTranslationObjectsSHA256={},
        originalEntryRestarted=True,originalGuestInstructionsSkipped=0,guestCheckpointRestored=False,originalGamePatched=False,
        liveByteGuardsRequired=True,windowsAndRootsUnchanged=True,explicitStaticStops=manifest['unsupportedInstructions'],
        projectionQualificationEvidenceReusedNotRerun=True,phoneUsed=False,gameplayQualified=False,startupComplete=False,
        graphicsInitialized=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    for name in ('ownerHeapWordReads','ownerPrimaryModulePath','ownerRawCommandLine','ownerSelectedExtraArguments','ownerEnvironment',
                 'ownerEnvironmentUTF16Hex','ownerAnsiCodePage','explicitOwnerNlsProfile','instructionCeiling','nativeWallSeconds',
                 'processDeadlineSeconds','targetFollowupInstructions'):r[name]=old[name]
    r['boundedReadPolicyChangedExplicitly']=False
    assert r['instructionCeiling']==18000000000 and r['processDeadlineSeconds']==1500 and r['nativeWallSeconds']==1485
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def store():(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    def run(command,label,timeout=300):
        command=list(map(str,command));r['commands'].append(command);r['stage']=label;store();started=time.monotonic()
        with(out/(label+'.stdout')).open('w') as so,(out/(label+'.stderr')).open('w') as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=timeout)
        r[label+'ElapsedSeconds']=time.monotonic()-started;store();return(out/(label+'.stdout')).read_text()
    with lane.open('a') as stream:stream.write('\nJSNOW GTA CPUID sole sequential build/run lane '+out.name+'\n')
    try:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        header=a.checks.parent/'reference-profile.h';assert sha(header)==checks['artifactSHA256']['reference-profile.h']
        (out/'reference-profile.h').write_bytes(header.read_bytes())
        harness=(prior/'OwnedStartupProfile.c').read_text();assert sha(prior/'OwnedStartupProfile.c')==old['copiedHarnessSHA256']
        assert harness.count('    if(!session)return 5;')==1
        harness=harness.replace('#include "PreparedWin32.h"','#include "PreparedWin32.h"\n#include "reference-profile.h"',1)
        harness=harness.replace('    if(!session)return 5;','    if(!session)return 5;\n    if(jn_prepared_session_configure_cpu(session,&reference_profile)!=JN_PREPARED_OK)return 9;',1)
        harness_path=out/'OwnedStartupProfile.c';harness_path.write_text(harness);r['copiedHarnessSHA256']=sha(harness_path)
        flags=['-std=c11','-O3','-flto=thin','-Wall','-Wextra','-Werror','-I',out/'sources/jsnow/Windows','-I',out/'sources/Tests','-I',out]
        cached={Path(path).stem:(Path(path),digest) for path,digest in {**old['reusedTranslationObjectsSHA256'],**old['builtTranslationObjectsSHA256']}.items()}
        objects=[]
        for name,digest in manifest['translationUnits'].items():
            source=prepared/'prepared'/name;assert sha(source)==digest,name
            candidate=cached.get(source.stem)
            if candidate and old_manifest['translationUnits'].get(name)==digest:
                path,expected=candidate;assert sha(path)==expected
                r['reusedTranslationObjectsSHA256'][str(path)]=expected
            else:
                path=out/(source.stem+'.o')
                run(['xcrun','clang',*flags,'-Djn_prepared_budget=jn_startup_observed_budget','-c',source,'-o',path],source.stem+'-build')
                r['builtTranslationObjectsSHA256'][str(path)]=sha(path)
            objects.append(path)
        phase=out/'phase-checks'
        run(['xcrun','clang',*flags,out/'sources/Tests/PreparedStartupPhaseChecks.c',*objects,'-o',phase],'phase-build')
        invocation=next(c for c in old['commands'] if Path(c[0]).name=='phase-checks')
        r['optimizedFunctionChecks']=json.loads(run([phase,*invocation[1:]],'phase-checks'))
        assert r['optimizedFunctionChecks']==old['optimizedFunctionChecks']
        guard=a.checks.parent/'memory-guards';assert sha(guard)==checks['artifactSHA256']['memory-guards']
        r['optimizedGuardChecks']=json.loads(run([guard],'core-guards'));assert r['optimizedGuardChecks']==old['optimizedGuardChecks']
        previous_command=next(c for c in old['commands'] if '-o' in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        old_objects={str(v[0]) for v in cached.values()};command=[];inserted=False
        for argument in previous_command:
            if argument in old_objects:
                if not inserted:command.extend(map(str,objects));inserted=True
                continue
            if argument.startswith(str(prior/'sources')+'/'):argument=str(out/'sources'/Path(argument).relative_to(prior/'sources'))
            if argument==str(prior/'OwnedStartupProfile.c'):argument=str(harness_path)
            command.append(argument)
        assert inserted;command[command.index('-o')+1]=str(out/'owned-startup')
        command.extend(['-I',str(out)]);run(command,'host-build');r['hostSHA256']=sha(out/'owned-startup')
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        r['status']='RUNNING_LOCAL_GTA_CPUID_STARTUP';store()
        result=json.loads(run(['/usr/bin/caffeinate','-i',out/'owned-startup','GTA5.exe','18000000000','58895291','58895291','1485','100000'],'reentry',1500))
        r['result']=result;store()
        assert result['nativeInstructions']<=r['instructionCeiling'] and not result['interpreterInstructions'] and not result['apiTraceTruncated']
        if result['observationWallLimitReached']:r['status']='LOCAL_GTA_CPUID_WALL_BOUND_NOT_GAMEPLAY'
        else:
            r.update(compare_prefix(old,r,manifest,r['ownerCPUProfile']))
            r['nativeBudgetDelta']=result['nativeInstructions']-old['result']['nativeInstructions']
            r['apiDispatchDelta']=result['apiCalls']-old['result']['apiCalls']
            r['newBackendRecords']=result['apiTrace'][215:]
            r['status']='LOCAL_GTA_CPUID_STARTUP_OBSERVED_NOT_GAMEPLAY'
        r['stage']='complete'
        assert sha(original)==old['gameSHA256'] and all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
    except BaseException as error:r['status']='INCOMPLETE';r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'};store()
        with lane.open('a') as stream:stream.write('JSNOW GTA CPUID DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k) for k in ('status','nativeBudgetDelta','apiDispatchDelta','reentryElapsedSeconds')}))

if __name__=='__main__':main()
