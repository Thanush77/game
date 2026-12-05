#!/usr/bin/env python3
"""Replay original GTA with its qualified explicit primary module path."""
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
    for name in ['checks','output']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();checks=read(args.checks)
    prior=BASE/'gta-locked-xadd-startup-v1';prior_path=prior/'receipt.json';old=read(prior_path)
    analysis_path=BASE/'locked-xadd-transition-v1.json';analysis=read(analysis_path)
    assert old['status']=='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY' and old['result']['missingFunction']=='GetModuleFileNameA'
    assert checks['status']=='EXPLICIT_PRIMARY_MODULE_ASCII_PATH_AND_TRUNCATION_QUALIFIED_NOT_GAMEPLAY' and not checks.get('failure')
    assert checks['priorCaptureSHA256']==analysis['captureReceiptSHA256']==sha(prior_path)
    assert checks['priorAnalysisSHA256']==sha(analysis_path) and analysis['nextMissingFunction']=='GetModuleFileNameA'
    changed=set(checks['intentionalChangedRuntimeSources']);assert changed=={'jsnow/Windows/PreparedWin32.c','jsnow/Windows/PreparedWin32.h'}
    for directory,record in [(prior,old),(args.checks.parent,checks)]:
        for name,digest in record['artifactSHA256'].items():assert sha(directory/name)==digest,name
    for name,digest in checks['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    for name,digest in old['sourceSHA256'].items():
        assert sha(prior/'sources'/name)==digest,name
        if name not in changed:assert sha(ROOT/name)==digest,name
    assert len(checks['checks'])==2 and all(r['sdkCases']==3 and r['directCases']==15 and r['rejectedCases']==12 and r['configurationCases']==23 for r in checks['checks'])
    prepared=BASE/'gta-locked-xadd-code-v1';recipe=read(prepared/'receipt.json');manifest=read(prepared/'prepared/manifest.json')
    assert sha(prepared/'receipt.json')==old['preparedReceiptSHA256'] and sha(prepared/'prepared/manifest.json')==old['manifestSHA256']
    for name,digest in recipe['artifactSHA256'].items():assert sha(prepared/name)==digest,name
    original=Path(old['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==old['gameSHA256']==manifest['inputSHA256']
    assert read(prior/'reentry.stdout')==old['result']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(line.strip()).name in busy for line in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(checks['sourceSHA256'])|{str(Path(__file__).resolve().relative_to(ROOT)),'Scripts/compare_jsnow_stack_text_startup.py','Scripts/inspect_jsnow_locked_xadd_startup.py'}
    objects={**old['reusedTranslationObjectsSHA256'],**old.get('builtTranslationObjectsSHA256',{})}
    report=dict(status='BUILDING_LOCAL_GTA_MODULE_FILENAME',stage='freeze',startedUTC=datetime.now(timezone.utc).isoformat(),
        previousStartupReceiptSHA256=sha(prior_path),previousVerifiedAnalysisSHA256=sha(analysis_path),
        runtimeQualificationSHA256=sha(args.checks),preparedReceiptSHA256=sha(prepared/'receipt.json'),
        gameSHA256=old['gameSHA256'],manifestSHA256=old['manifestSHA256'],localInputBinding=old['localInputBinding'],
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},commands=[],reusedTranslationObjectsSHA256=objects,
        intentionalChangedRuntimeSources=sorted(changed),runtimeCSourcesUnchanged=False,
        ownerPrimaryModulePath='C:\\GTA5\\GTA5.exe',ownerModulePathIsExplicitNewInput=True,previousOwnerNlsConfigured=True,explicitOwnerNlsProfile=old['explicitOwnerNlsProfile'],ownerLocaleInputUnchanged=True,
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
    with lane.open('a')as stream:stream.write('\nJSNOW GTA MODULE FILENAME sole build/run lane '+out.name+'\n')
    try:
        for name in names:
            destination=out/'sources'/name;destination.parent.mkdir(parents=True,exist_ok=True);destination.write_bytes((ROOT/name).read_bytes())
        for path,digest in objects.items():assert sha(path)==digest,path
        harness=out/'OwnedStartupProfile.c';harness.write_bytes((prior/'OwnedStartupProfile.c').read_bytes())
        assert sha(harness)==old['copiedHarnessSHA256']
        literal='    if(!jn_prepared_win32_configure_command_line(windows,argv[1]))return 3;\n'
        original_harness=harness.read_text();assert original_harness.count(literal)==1
        addition='    if(!jn_prepared_win32_configure_module_path(windows,"C:\\\\GTA5\\\\GTA5.exe"))return 3;\n'
        harness.write_text(original_harness.replace(literal,literal+addition,1))
        report['previousCopiedHarnessSHA256']=old['copiedHarnessSHA256'];report['copiedHarnessSHA256']=sha(harness)
        invocation=next(c for c in old['commands']if Path(c[0]).name=='phase-checks')
        phase=Path(invocation[0])
        expected=old.get('reusedPhaseProofBinarySHA256',old['artifactSHA256'].get('phase-checks'))
        assert expected and sha(phase)==expected
        actual=json.loads(run([phase,*invocation[1:]],'phase-checks'));assert actual==old['optimizedFunctionChecks']
        report['optimizedFunctionChecks']=actual;report['reusedPhaseProofBinarySHA256']=sha(phase)
        guards=BASE/'file-type-v3/memory-O3';guard_proof=read(guards.parent/'receipt.json');assert sha(guards)==guard_proof['artifactSHA256']['memory-O3']
        actual=json.loads(run([guards],'core-guards'));assert actual==old['optimizedGuardChecks']==checks['coreGuards'];report['optimizedGuardChecks']=actual
        previous=next(c for c in old['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        command=[str(out/'sources'/Path(x).relative_to(prior/'sources'))if x.startswith(str(prior/'sources')+'/')else
            str(harness)if x==str(prior/'OwnedStartupProfile.c')else x for x in previous]
        command[command.index('-o')+1]=str(out/'owned-startup');run(command,'host-build');report['hostSHA256']=sha(out/'owned-startup')
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['status']='RUNNING_LOCAL_GTA_MODULE_FILENAME';store()
        result=json.loads(run([out/'owned-startup','GTA5.exe','18000000000','58895291','58895291','1485','100000'],'reentry',1500))
        report['result']=result;report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        assert result['nativeInstructions']<=18000000000 and not result['interpreterInstructions'] and not result['apiTraceTruncated']
        if result['observationWallLimitReached']:report['status']='LOCAL_GTA_MODULE_FILENAME_WALL_BOUND_NOT_GAMEPLAY'
        else:
            report.update(compare_prefix(old,report,manifest));report['newBackendRecords']=result['apiTrace'][len(old['result']['apiTrace']):]
            report['reachedModuleFileNameCallHandled']=any(call['function']=='GetModuleFileNameA' and call['ip']=='0x14180901e' and call['handled']==1 for call in result['apiTrace'])
            assert report['reachedModuleFileNameCallHandled']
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
        with lane.open('a')as stream:stream.write('JSNOW GTA MODULE FILENAME DONE '+report['status']+' lane released\n')
    print(json.dumps({k:report.get(k)for k in ['status','nativeBudgetDelta','apiDispatchDelta','reentryElapsedSeconds']}))


if __name__=='__main__':main()
