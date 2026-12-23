#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay the actual case-map window with a qualified 1024-call observer.

The previous native trace remains explicitly incomplete; no absent call is guessed.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time

from compare_jsnow_stack_text_startup import compare_prefix

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'


def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()



def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['prepared','capture','analysis','output','previous-prepared']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();prior=args.capture.resolve().parent;old=read(args.capture);analysis=read(args.analysis)
    prepared=args.prepared.resolve();recipe=read(prepared/'receipt.json');manifest=read(prepared/'prepared/manifest.json')
    assert old['status']=='INCOMPLETE' and old['failure']=='AssertionError: '
    assert old['result']['apiTraceTruncated'] and len(old['result']['apiTrace'])==128
    assert analysis['status']=='ACTUAL_ORIGINAL_GTA_RETURN_PROGRESS_WITH_TRACE_GAP_NOT_GAMEPLAY'
    assert not analysis['apiTraceComplete'] and recipe['capturedAPITraceIncomplete']
    checks_path=Path(recipe['observerQualificationPath']);observer_checks=read(checks_path)
    assert sha(checks_path)==recipe['observerQualificationSHA256']
    assert observer_checks['status']=='EXPANDED_READ_ONLY_OBSERVER_PRESERVES_BASELINE_RESULTS_AND_LIMITS'
    assert observer_checks['priorCaptureSHA256']==sha(args.capture)
    for name,digest in observer_checks['artifactSHA256'].items():assert sha(checks_path.parent/name)==digest,name
    for name,digest in observer_checks['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    assert analysis['captureReceiptSHA256']==recipe['captureReceiptSHA256']==sha(args.capture)
    assert recipe['analysisSHA256']==sha(args.analysis)
    assert recipe['status']=='LOCAL_GTA_REACHED_CODE_WINDOW_PREPARED_NOT_EXECUTED' and not recipe.get('failure')
    assert recipe['manifestSHA256']==sha(prepared/'prepared/manifest.json')
    assert manifest['preparedInstructionGuardVersion']==2 and not manifest['runtimeCodeGeneration']
    assert recipe['projectionQualification']['status']=='ALL_GENERATED_SCALAR_FUNCTIONS_MATCH_PRIOR_COPY_LAYOUT'
    assert all(r['allCpuBytesAndMemoryEffectsMatch'] and r['cases']==64*manifest['nativeStateProjection']['functions']
        for r in recipe['projectionQualification']['results'].values())
    # Untaken static edges can contain explicit stops. Keep and report them;
    # only an actual live execution establishes which requirement is reached.
    assert manifest['operations'][str(recipe['capturedRVA'])].get('control')!='unsupported'
    old_prepared=args.previous_prepared.resolve()/'prepared';old_manifest=read(old_prepared/'manifest.json')
    previous_recipe=read(args.previous_prepared/'receipt.json')
    assert sha(args.previous_prepared/'receipt.json')==old['preparedReceiptSHA256']==recipe['previousPreparationReceiptSHA256']
    for name,digest in previous_recipe['artifactSHA256'].items():assert sha(args.previous_prepared/name)==digest,name
    if recipe.get('projectionQualificationEvidenceReusedNotRerun'):
        assert recipe['exactProjectionParentReceiptSHA256']==old['preparedReceiptSHA256']
        assert recipe['projectionQualification']==previous_recipe['projectionQualification']
        assert recipe['inheritedProjectedFunctions']==old_manifest['nativeStateProjection']['functions']
    assert sha(old_prepared/'manifest.json')==old['manifestSHA256']
    assert manifest['binaryAssets']==old_manifest['binaryAssets']
    compiler_changes=set(recipe.get('intentionalChangedCompilerSources',[]))
    if compiler_changes:
        assert compiler_changes=={'jsnow/Compiler/PrepareInstructions.py'}
        checks_path=Path(recipe['instructionQualificationPath']);checks=read(checks_path)
        assert sha(checks_path)==recipe['instructionQualificationSHA256']
        assert checks['status']=='MEMORY_BT_IMMEDIATE_MATCHES_INTEL_AND_CHECKED_READS_NOT_GAMEPLAY'
        assert checks['priorCaptureSHA256']==sha(args.capture)
        for name,digest in checks['artifactSHA256'].items():assert sha(checks_path.parent/name)==digest,name
        for name,digest in checks['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    for directory,record in [(prior,old),(prepared,recipe)]:
        for name,digest in record['artifactSHA256'].items():assert sha(directory/name)==digest,name
        for name,digest in record['sourceSHA256'].items():
            source=prior/'sources'/name if directory==prior and name in compiler_changes else ROOT/name
            assert sha(source)==digest,name
    for name,digest in old['sourceSHA256'].items():assert sha(prior/'sources'/name)==digest,name
    original=Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==old['gameSHA256']==manifest['inputSHA256']
    assert read(prior/'reentry.stdout')==old['result']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    lane=ROOT/'Reports/local/wine-pipeline.log';log_tail=lane.read_text().splitlines()[-4:]
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(recipe['sourceSHA256'])|{str(Path(__file__).resolve().relative_to(ROOT)),
        'Scripts/compare_jsnow_stack_text_startup.py', 'Scripts/replay_jsnow_startup_window.py'}
    report=dict(status='BUILDING_LOCAL_GTA_CURRENT_WINDOW',stage='freeze',startedUTC=datetime.now(timezone.utc).isoformat(),
        previousStartupReceiptSHA256=sha(args.capture),previousVerifiedAnalysisSHA256=sha(args.analysis),
        preparedReceiptSHA256=sha(prepared/'receipt.json'),gameSHA256=old['gameSHA256'],
        manifestSHA256=sha(prepared/'prepared/manifest.json'),localInputBinding=old['localInputBinding'],
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},commands=[],pipelineLogPriorTail=log_tail,
        reusedTranslationObjectsSHA256={},builtTranslationObjectsSHA256={},
        staticUnsupportedStopsRetained=manifest['unsupportedInstructions'],
        previousAPITraceIncomplete=True,observerCapacity=1024,
        observerQualificationSHA256=sha(checks_path),diagnosticHarnessIncludeOnlyChange=True,
        projectionQualificationEvidenceReusedNotRerun=recipe.get('projectionQualificationEvidenceReusedNotRerun',False),
        inheritedProjectionProofReceiptSHA256=recipe.get('exactProjectionParentReceiptSHA256'),
        newlyDiscoveredFunctionsNotProjected=recipe.get('newlyDiscoveredFunctionsNotProjected',[]),
        ownerRawCommandLine=old['ownerRawCommandLine'],ownerSelectedExtraArguments=old['ownerSelectedExtraArguments'],
        ownerEnvironment=old['ownerEnvironment'],ownerEnvironmentUTF16Hex=old['ownerEnvironmentUTF16Hex'],ownerAnsiCodePage=old['ownerAnsiCodePage'],
        originalEntryRestarted=True,originalGuestInstructionsSkipped=0,guestCheckpointRestored=False,
        originalGamePatched=False,liveByteGuardsRequired=True,runtimeCSourcesUnchanged=True,
        intentionalChangedCompilerSources=sorted(compiler_changes),
        instructionQualificationSHA256=recipe.get('instructionQualificationSHA256'),
        instructionCeiling=18000000000,nativeWallSeconds=1485,processDeadlineSeconds=1500,targetFollowupInstructions=100000,
        phoneUsed=False,startupComplete=False,graphicsInitialized=False,gameplayQualified=False,
        fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    def store():(out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    def run(command,label,timeout=300):
        command=list(map(str,command))
        if label=='reentry':command=['/usr/bin/caffeinate','-i',*command]
        report['commands'].append(command);report['stage']=label;store();began=time.monotonic()
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:
            subprocess.run(command,cwd=ROOT,stdout=stdout,stderr=stderr,timeout=timeout,check=True)
        report[label+'ElapsedSeconds']=time.monotonic()-began;store();return(out/(label+'.stdout')).read_text()
    with lane.open('a')as stream:stream.write('\nJSNOW GTA CURRENT WINDOW sole build/run lane '+out.name+'\n')
    try:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        harness=out/'OwnedStartupProfile.c';harness.write_bytes((prior/'OwnedStartupProfile.c').read_bytes())
        assert sha(harness)==old['copiedHarnessSHA256']
        text=harness.read_text();assert text.count('#include \"PreparedStartupObserver.h\"')==1
        harness.write_text(text.replace('#include \"PreparedStartupObserver.h\"','#include \"PreparedStartupObserverExpanded.h\"'))
        report['previousCopiedHarnessSHA256']=old['copiedHarnessSHA256'];report['copiedHarnessSHA256']=sha(harness)
        flags=['-std=c11','-O3','-flto=thin','-Wall','-Wextra','-Werror','-I',out/'sources/jsnow/Windows','-I',out/'sources/Tests']
        old_objects={Path(path).stem:(Path(path),digest)for path,digest in
            {**old['reusedTranslationObjectsSHA256'],**old.get('builtTranslationObjectsSHA256',{})}.items()}
        objects=[]
        for name,digest in manifest['translationUnits'].items():
            source=prepared/'prepared'/name;assert sha(source)==digest,name
            cached=old_objects.get(source.stem)
            if cached and old_manifest['translationUnits'].get(name)==digest:
                path,expected=cached;assert sha(path)==expected
                objects.append(path);report['reusedTranslationObjectsSHA256'][str(path)]=expected
            else:
                path=out/(source.stem+'.o')
                run(['xcrun','clang',*flags,'-Djn_prepared_budget=jn_startup_observed_budget','-c',source,'-o',path],source.stem+'-build')
                objects.append(path);report['builtTranslationObjectsSHA256'][str(path)]=sha(path)
        phase=out/'phase-checks'
        run(['xcrun','clang',*flags,out/'sources/Tests/PreparedStartupPhaseChecks.c',*objects,'-o',phase],'phase-build')
        invocation=next(c for c in old['commands']if Path(c[0]).name=='phase-checks')
        checked=json.loads(run([phase,*invocation[1:]],'phase-checks'));assert checked==old['optimizedFunctionChecks']
        report['optimizedFunctionChecks']=checked
        guard_receipt=read(BASE/'file-type-v3/receipt.json');guard=BASE/'file-type-v3/memory-O3'
        assert sha(guard)==guard_receipt['artifactSHA256']['memory-O3']
        checked=json.loads(run([guard],'core-guards'));assert checked==old['optimizedGuardChecks'];report['optimizedGuardChecks']=checked
        previous=next(c for c in old['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        old_paths={str(v[0])for v in old_objects.values()};command=[];inserted=False
        for argument in previous:
            if argument in old_paths:
                if not inserted:command.extend(map(str,objects));inserted=True
                continue
            if argument.startswith(str(prior/'sources')+'/'):argument=str(out/'sources'/Path(argument).relative_to(prior/'sources'))
            if argument==str(prior/'OwnedStartupProfile.c'):argument=str(harness)
            if argument==str(out/'sources/Tests/PreparedStartupObserver.c'):
                argument=str(out/'sources/Tests/PreparedStartupObserverExpanded.c')
            command.append(argument)
        assert inserted;command[command.index('-o')+1]=str(out/'owned-startup')
        run(command,'host-build');report['hostSHA256']=sha(out/'owned-startup')
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['status']='RUNNING_LOCAL_GTA_CURRENT_WINDOW';store()
        result=json.loads(run([out/'owned-startup','GTA5.exe','18000000000','58895291','58895291','1485','100000'],'reentry',1500))
        report['result']=result;report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        assert result['nativeInstructions']<=18000000000 and not result['interpreterInstructions'] and not result['apiTraceTruncated']
        if result['observationWallLimitReached']:report['status']='LOCAL_GTA_CURRENT_WINDOW_WALL_BOUND_NOT_GAMEPLAY'
        else:
            report.update(compare_prefix(old,report,manifest))
            report['previousCodeBoundaryAdvanced']=result['nativeInstructions']>old['result']['nativeInstructions'] and result['resumeAddress']!=old['result']['resumeAddress']
            report['newBackendRecords']=result['apiTrace'][len(old['result']['apiTrace']):]
            report['nativeBudgetDelta']=result['nativeInstructions']-old['result']['nativeInstructions']
            report['apiDispatchDelta']=result['apiCalls']-old['result']['apiCalls']
            report['status']='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY'
        assert sha(original)==report['gameSHA256'] and all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['stage']='complete'
    except BaseException as error:
        report['status']='INCOMPLETE';report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'};store()
        with lane.open('a')as stream:stream.write('JSNOW GTA CURRENT WINDOW DONE '+report['status']+' lane released\n')
    print(json.dumps({k:report.get(k)for k in ['status','previousCodeBoundaryAdvanced','nativeBudgetDelta','apiDispatchDelta','reentryElapsedSeconds']}))


if __name__=='__main__':main()
