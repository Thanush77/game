#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the reached checked local GTA translation and observe original entry.

Reuses unchanged objects and already qualified prefixes; restores no guest
state. The original scan, instructions, code guards and execution limits stay.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['prepared','capture','checks','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();prepared=a.prepared.resolve();cap=read(a.capture);checks=read(a.checks);recipe=read(prepared/'receipt.json')
    assert recipe['status']=='LOCAL_GTA_REACHED_CODE_WINDOW_PREPARED_NOT_EXECUTED' and not recipe.get('failure')
    assert recipe['captureReceiptSHA256']==sha(a.capture) and recipe['instructionQualificationSHA256']==sha(a.checks)
    assert checks['status']=='DIV_R64_REGISTER_RESULTS_AND_EXPLICIT_DIVIDE_ERROR_STOPS_VERIFIED_NOT_GAMEPLAY' and not checks.get('failure')
    assert checks['priorCaptureSHA256']==sha(a.capture) and checks['intentionalChangedSources']==['jsnow/Compiler/PrepareInstructions.py']
    for directory,receipt in [(prepared,recipe),(a.checks.parent,checks),(a.capture.parent,cap)]:
        for n,h in receipt['artifactSHA256'].items():assert sha(directory/n)==h,n
    for n,h in recipe['sourceSHA256'].items():assert sha(ROOT/n)==h,n
    manifest=read(prepared/'prepared/manifest.json');assert sha(prepared/'prepared/manifest.json')==recipe['manifestSHA256']
    assert not recipe['newWindowUnsupportedStops'] and manifest['preparedInstructionGuardVersion']==2
    projection=manifest.get('nativeStateProjection')
    if projection:
        qualified=recipe['projectionQualification']
        assert qualified['status']=='ALL_GENERATED_SCALAR_FUNCTIONS_MATCH_PRIOR_COPY_LAYOUT'
        assert projection['functions']==len(recipe['projectionFunctions'])
        assert projection['sourceSHA256']==sha(ROOT/'Scripts/prepare_jsnow_compact_state.py')
        for result in qualified['results'].values():
            assert result['cases']==64*projection['functions'] and result['allCpuBytesAndMemoryEffectsMatch']
            assert not result['actualGameRun']
    old_dir=BASE/'gta-current-fls-startup-v1';old=read(old_dir/'receipt.json')
    assert sha(old_dir/'receipt.json')==cap['qualifiedBuildReceiptSHA256']
    old_manifest=read(ROOT/'Reports/local/jsnow-m6-20261108/gta-captured-thunk-version-v2/prepared/manifest.json')
    assert manifest['binaryAssets']==old_manifest['binaryAssets'] and manifest['inputSHA256']==recipe['gameSHA256']
    original=Path(recipe['originalLocalInput']['files'][0]['localPreparationFile']);assert sha(original)==recipe['gameSHA256']
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(s.strip()).name in busy for s in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    lane=ROOT/'Reports/local/wine-pipeline.log';prior_log=lane.read_text().splitlines()[-4:]
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(recipe['sourceSHA256'])|{str(Path(__file__).resolve().relative_to(ROOT))}
    report=dict(status='BUILDING_LOCAL_GTA_REACHED_HELPER',stage='source-freeze',startedUTC=datetime.now(timezone.utc).isoformat(),
        preparedReceiptSHA256=sha(prepared/'receipt.json'),instructionQualificationSHA256=sha(a.checks),
        previousStartupReceiptSHA256=sha(a.capture),gameSHA256=sha(original),manifestSHA256=recipe['manifestSHA256'],
        localInputBinding=recipe['originalLocalInput'],sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},
        reusedTranslationObjectsSHA256={},builtTranslationObjectsSHA256={},commands=[],pipelineLogPriorTail=prior_log,
        instructionCeiling=18000000000,nativeWallSeconds=1485,processDeadlineSeconds=1500,targetFollowupInstructions=100000,
        originalEntryRestarted=True,originalGuestInstructionsSkipped=0,guestCheckpointRestored=False,
        originalGamePatched=False,liveByteGuardsRequired=True,qualifiedPrefixEvidenceReused=True,
        runtimeCSourcesUnchanged=True,compilerInstructionAddition='unsigned DIV register64 only; guest #DE stops explicitly',
        nativeStateProjection=projection,
        nativeStateProjectionQualification=recipe.get('projectionQualification'),
        idleSleepAssertion='caffeinate -i during reentry; no lid/thermal-policy override',
        startupComplete=False,graphicsInitialized=False,gameplayQualified=False,phoneUsed=False,
        fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    def store():(out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    def run(cmd,label,timeout=300):
        cmd=list(map(str,cmd))
        if label=='reentry':cmd=['/usr/bin/caffeinate','-i',*cmd]
        report['commands'].append(cmd);report['stage']=label;store();began=time.monotonic()
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:
            subprocess.run(cmd,cwd=ROOT,stdout=stdout,stderr=stderr,check=True,timeout=timeout)
        report[label+'ElapsedSeconds']=time.monotonic()-began;store();return(out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW LOCAL GTA reached helper sole build/run lane '+out.name+'\n')
    try:
        for n in names:
            f=out/'sources'/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes((ROOT/n).read_bytes())
        harness=out/'OwnedStartupProfile.c';harness.write_bytes((old_dir/'OwnedStartupProfile.c').read_bytes())
        assert sha(harness)==old['copiedHarnessSHA256'];report['copiedHarnessSHA256']=sha(harness)
        flags=['-std=c11','-O3','-flto=thin','-Wall','-Wextra','-Werror','-I',out/'sources/jsnow/Windows','-I',out/'sources/Tests']
        previous_objects={Path(n).stem:(Path(n),h)for n,h in old['reusedTranslationObjectsSHA256'].items()}
        objects=[]
        for name,digest in manifest['translationUnits'].items():
            source=prepared/'prepared'/name;assert sha(source)==digest
            cached=previous_objects.get(source.stem)
            if cached:
                previous,h=cached;assert sha(previous)==h
            if cached and old_manifest['translationUnits'].get(name)==digest:
                objects.append(previous);report['reusedTranslationObjectsSHA256'][str(previous)]=h
            else:
                obj=out/(source.stem+'.o')
                run(['xcrun','clang',*flags,'-Djn_prepared_budget=jn_startup_observed_budget','-c',source,'-o',obj],source.stem+'-build')
                objects.append(obj);report['builtTranslationObjectsSHA256'][str(obj)]=sha(obj)
        phase=out/'phase-checks'
        run(['xcrun','clang',*flags,out/'sources/Tests/PreparedStartupPhaseChecks.c',*objects,'-o',phase],'phase-build')
        invocation=next(c for c in old['commands']if Path(c[0]).name=='phase-checks')
        checked=json.loads(run([phase,*invocation[1:]],'phase-checks'));assert checked==old['optimizedFunctionChecks']
        report['optimizedFunctionChecks']=checked
        guards=old_dir/'memory-guards';assert sha(guards)==old['artifactsSHA256']['memory-guards']
        checked=json.loads(run([guards],'memory-guards'));assert checked==old['optimizedGuardChecks'];report['optimizedGuardChecks']=checked
        old_objects={str(v[0])for v in previous_objects.values()};command=[];inserted=False
        previous=next(c for c in old['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        for argument in previous:
            if argument in old_objects:
                if not inserted:command.extend(map(str,objects));inserted=True
                continue
            if argument.startswith(str(old_dir/'sources')+'/'):argument=str(out/'sources'/Path(argument).relative_to(old_dir/'sources'))
            if argument==str(old_dir/'OwnedStartupProfile.c'):argument=str(harness)
            command.append(argument)
        assert inserted;command[command.index('-o')+1]=str(out/'owned-startup')
        run(command,'host-build');report['hostSHA256']=sha(out/'owned-startup')
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['status']='RUNNING_LOCAL_GTA_ORIGINAL_STARTUP';store()
        result=json.loads(run([out/'owned-startup','GTA5.exe','18000000000','58895291','58895291','1485','100000'],'reentry',1500))
        report['result']=result
        assert result['nativeInstructions']<=18000000000 and not result['interpreterInstructions'] and not result['apiTraceTruncated']
        old_result=cap['result'];previous_prefix=old_result['sliceSamples'][:-1];new_prefix=result['sliceSamples'][:-1]
        common=min(len(previous_prefix),len(new_prefix));assert new_prefix[:common]==previous_prefix[:common]
        report['recordedPrefixSamplesMatched']=common
        if result['observationWallLimitReached']:
            report['status']='LOCAL_GTA_BOUNDED_STARTUP_WALL_LIMIT_NOT_GAMEPLAY'
        else:
            assert common==len(previous_prefix)
            fls=result['apiTrace'][76];assert fls['function']=='FlsAlloc' and fls['handled']==1 and fls['raxAfter']=='0x1'
            report['previousCodeBoundaryAdvanced']=result['nativeInstructions']>old_result['nativeInstructions'] and result['resumeAddress']!=old_result['resumeAddress']
            report['reachedHeapAllocCalls']=[c for c in result['apiTrace'][77:]if c['function']=='HeapAlloc']
            report['status']='LOCAL_GTA_REACHED_HELPER_REPLAY_OBSERVED_NOT_GAMEPLAY'
        assert sha(original)==report['gameSHA256'] and all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['stage']='complete'
    except BaseException as e:report['status']='INCOMPLETE';report['failure']=type(e).__name__+': '+str(e);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        store()
        with lane.open('a')as f:f.write('JSNOW LOCAL GTA helper DONE '+report['status']+' lane released\n')
    print(json.dumps({k:report.get(k)for k in ['status','previousCodeBoundaryAdvanced','reentryElapsedSeconds']}))


if __name__=='__main__':main()
