#!/usr/bin/env python3
"""Replay original GTA with the qualified calling-thread SetLastError service."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time

from replay_jsnow_startup_window import compare_prefix

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['checks','output']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();checks=read(args.checks)
    prior=BASE/'gta-thread-thunk-startup-v1';old=read(prior/'receipt.json')
    analysis_path=BASE/'thread-thunk-transition-v1.json';analysis=read(analysis_path)
    assert old['status']=='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY' and old['result']['missingFunction']=='SetLastError'
    assert checks['status']=='SET_LAST_ERROR_CALLING_THREAD_WRITES_QUALIFIED_NOT_GAMEPLAY' and not checks.get('failure')
    assert checks['startupReceiptSHA256']==analysis['captureReceiptSHA256']==sha(prior/'receipt.json')
    assert checks['verifiedPriorAnalysisSHA256']==sha(analysis_path) and analysis['nextMissingFunction']=='SetLastError'
    changed=set(checks['intentionalChangedRuntimeSources']);assert changed=={'jsnow/Windows/PreparedWin32.c'}
    for directory,record in [(prior,old),(args.checks.parent,checks)]:
        for name,digest in record['artifactSHA256'].items():assert sha(directory/name)==digest,name
    for name,digest in checks['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    for name,digest in old['sourceSHA256'].items():
        assert sha(prior/'sources'/name)==digest,name
        if name not in changed:assert sha(ROOT/name)==digest,name
    assert len(checks['checks'])==2 and all(r['sdkCases']==7 and r['directCases']==9 and r['rejectedCases']==5 for r in checks['checks'])
    prepared=BASE/'gta-reached-thread-thunk-v1';recipe=read(prepared/'receipt.json');manifest=read(prepared/'prepared/manifest.json')
    assert sha(prepared/'receipt.json')==old['preparedReceiptSHA256'] and sha(prepared/'prepared/manifest.json')==old['manifestSHA256']
    for name,digest in recipe['artifactSHA256'].items():assert sha(prepared/name)==digest,name
    original=Path(old['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==old['gameSHA256']==manifest['inputSHA256']
    assert read(prior/'reentry.stdout')==old['result']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(line.strip()).name in busy for line in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(checks['sourceSHA256'])|{'Scripts/run_jsnow_last_error_startup.py','Scripts/inspect_jsnow_startup_window.py'}
    objects={**old['reusedTranslationObjectsSHA256'],**old['builtTranslationObjectsSHA256']}
    report=dict(status='BUILDING_LOCAL_GTA_LAST_ERROR',stage='freeze',startedUTC=datetime.now(timezone.utc).isoformat(),
        previousStartupReceiptSHA256=sha(prior/'receipt.json'),previousVerifiedAnalysisSHA256=sha(analysis_path),
        runtimeQualificationSHA256=sha(args.checks),preparedReceiptSHA256=sha(prepared/'receipt.json'),
        gameSHA256=old['gameSHA256'],manifestSHA256=old['manifestSHA256'],localInputBinding=old['localInputBinding'],
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},commands=[],reusedTranslationObjectsSHA256=objects,
        intentionalChangedRuntimeSources=sorted(changed),runtimeCSourcesUnchanged=False,
        ownerRawCommandLine=old['ownerRawCommandLine'],ownerSelectedExtraArguments=old['ownerSelectedExtraArguments'],
        ownerEnvironment=old['ownerEnvironment'],ownerEnvironmentUTF16Hex=old['ownerEnvironmentUTF16Hex'],ownerAnsiCodePage=old['ownerAnsiCodePage'],
        originalEntryRestarted=True,originalGuestInstructionsSkipped=0,guestCheckpointRestored=False,originalGamePatched=False,
        liveByteGuardsRequired=True,instructionCeiling=18000000000,nativeWallSeconds=1485,processDeadlineSeconds=1500,
        targetFollowupInstructions=100000,phoneUsed=False,startupComplete=False,graphicsInitialized=False,
        gameplayQualified=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def store():(out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    def run(command,label,timeout=300):
        command=list(map(str,command))
        if label=='reentry':command=['/usr/bin/caffeinate','-i',*command]
        report['commands'].append(command);report['stage']=label;store();began=time.monotonic()
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:
            subprocess.run(command,cwd=ROOT,stdout=stdout,stderr=stderr,check=True,timeout=timeout)
        report[label+'ElapsedSeconds']=time.monotonic()-began;store();return(out/(label+'.stdout')).read_text()
    with lane.open('a')as stream:stream.write('\nJSNOW GTA LAST ERROR sole build/run lane '+out.name+'\n')
    try:
        for name in names:
            destination=out/'sources'/name;destination.parent.mkdir(parents=True,exist_ok=True);destination.write_bytes((ROOT/name).read_bytes())
        for path,digest in objects.items():assert sha(path)==digest,path
        harness=out/'OwnedStartupProfile.c';harness.write_bytes((prior/'OwnedStartupProfile.c').read_bytes())
        assert sha(harness)==old['copiedHarnessSHA256'];report['copiedHarnessSHA256']=sha(harness)
        phase=prior/'phase-checks';assert sha(phase)==old['artifactSHA256']['phase-checks']
        invocation=next(c for c in old['commands']if Path(c[0]).name=='phase-checks')
        actual=json.loads(run([phase,*invocation[1:]],'phase-checks'));assert actual==old['optimizedFunctionChecks']
        report['optimizedFunctionChecks']=actual;report['reusedPhaseProofBinarySHA256']=sha(phase)
        guards=BASE/'file-type-v3/memory-O3';guard_proof=read(guards.parent/'receipt.json');assert sha(guards)==guard_proof['artifactSHA256']['memory-O3']
        actual=json.loads(run([guards],'core-guards'));assert actual==old['optimizedGuardChecks']==checks['coreGuards'];report['optimizedGuardChecks']=actual
        previous=next(c for c in old['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        command=[str(out/'sources'/Path(x).relative_to(prior/'sources'))if x.startswith(str(prior/'sources')+'/')else
            str(harness)if x==str(prior/'OwnedStartupProfile.c')else x for x in previous]
        command[command.index('-o')+1]=str(out/'owned-startup');run(command,'host-build');report['hostSHA256']=sha(out/'owned-startup')
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['status']='RUNNING_LOCAL_GTA_LAST_ERROR';store()
        result=json.loads(run([out/'owned-startup','GTA5.exe','18000000000','58895291','58895291','1485','100000'],'reentry',1500))
        report['result']=result;report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        assert result['nativeInstructions']<=18000000000 and not result['interpreterInstructions'] and not result['apiTraceTruncated']
        if result['observationWallLimitReached']:report['status']='LOCAL_GTA_LAST_ERROR_WALL_BOUND_NOT_GAMEPLAY'
        else:
            report.update(compare_prefix(old,report,manifest));report['newBackendRecords']=result['apiTrace'][len(old['result']['apiTrace']):]
            setter=next(c for c in report['newBackendRecords']if c['function']=='SetLastError' and c['ip']=='0x14180883a')
            assert setter['handled']==1 and setter['arguments'][0]=='0x0' and setter['lastErrorBefore']==setter['lastErrorAfter']==0
            assert setter['raxBefore']==setter['raxAfter']=='0x72001000'
            report['actualSavedErrorRestorationHandled']=True
            report['nativeBudgetDelta']=result['nativeInstructions']-old['result']['nativeInstructions'];report['apiDispatchDelta']=result['apiCalls']-old['result']['apiCalls']
            report['previousCodeBoundaryAdvanced']=report['nativeBudgetDelta']>0 and result['resumeAddress']!=old['result']['resumeAddress']
            report['status']='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY'
        assert sha(original)==report['gameSHA256'] and all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['stage']='complete'
    except BaseException as error:
        report['status']='INCOMPLETE';report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'};store()
        with lane.open('a')as stream:stream.write('JSNOW GTA LAST ERROR DONE '+report['status']+' lane released\n')
    print(json.dumps({k:report.get(k)for k in ['status','nativeBudgetDelta','apiDispatchDelta','reentryElapsedSeconds']}))


if __name__=='__main__':main()
