#!/usr/bin/env python3
"""Continue actual GTA FLS registration with an explicit bounded primary profile."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-m6-20261108'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--checks',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    p.add_argument('--telegram-recovery',type=Path,help='Bind the reused original translation to the current actual HALLOW/Telegram executable export')
    a=p.parse_args();a.checks=a.checks.resolve()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    baseline=BASE/'gta-captured-thunk-startup-v1';old=read(baseline/'receipt.json');checks=read(a.checks)
    assert old['status']=='ORIGINAL_CAPTURED_CODE_VERSION_ADVANCED_UNCHANGED_LIMITS_NOT_GAMEPLAY' and not old.get('failure')
    assert checks['status']=='BOUNDED_PRIMARY_FLS_REGISTRATION_AND_REQUIRED_CLEANUP_STOPS_VERIFIED_NOT_CALLBACK_EXECUTION_OR_GAMEPLAY' and not checks.get('failure')
    for directory,r in [(baseline,old),(a.checks.parent,checks)]:
        for n,h in r['artifactsSHA256'].items():assert sha(directory/n)==h,n
    for n,h in checks['sourceSHA256'].items():assert sha(ROOT/n)==h,n
    changed={'jsnow/Windows/PreparedWin32.c','jsnow/Windows/PreparedWin32.h','jsnow/Windows/PreparedPE.c','jsnow/Windows/PreparedPE.h'}
    assert set(checks['intentionalChangedSources'])==changed
    before=BASE/'fls-registration-before-v1';frozen=read(before/'manifest.json')['filesSHA256']
    for n,h in old['sourceSHA256'].items():
        if n in changed:assert sha(before/n)==h==frozen[n]
        else:assert sha(ROOT/n)==h,n
    game=ROOT/'Reports/local/gta-readiness/GTA5.exe';assert sha(game)==old['gameSHA256']
    recovery_binding=None
    if a.telegram_recovery:
        recovery=a.telegram_recovery.resolve();actual=read(recovery/'receipt.json')
        assert actual['status']=='CURRENT_TELEGRAM_GTA_CODE_RECOVERED_AND_BOUND_FOR_MAC_PREPARATION_NOT_GAMEPLAY'
        assert actual['liveTelegram'] is True and actual['phoneUsed'] is True and actual['gameExecuted'] is False
        assert actual['cachedOriginalExecutableMatchesCurrentTelegram'] is True and not actual.get('failure')
        for name,digest in actual['artifactSHA256'].items():assert sha(recovery/name)==digest,name
        device=read(recovery/'device-status.json')
        assert device['status']=='ACTUAL_TELEGRAM_GTA_BAKER_INPUT_RECOVERED_NOT_GAMEPLAY' and not device['injectedTelegramReplies']
        assert not device['requests'].get('sendMessage',0)
        current_game=recovery/'Source/GTA5.exe'
        assert sha(current_game)==old['gameSHA256']==next(f['sha256']for f in actual['files']if f['path']=='GTA5.exe')
        recovery_binding={'receiptSHA256':sha(recovery/'receipt.json'),'deviceStatusSHA256':sha(recovery/'device-status.json'),
            'currentOriginalFile':str(current_game),'currentOriginalSHA256':sha(current_game),
            'inventorySHA256':device['sourceInventorySHA256'],'legacyPublishedContentChecksums':False,
            'reusedTranslationImageBytesIdentical':True,'scope':'Actual Telegram/account-bound code only; not the complete asset install or gameplay'}
        game=current_game
    old_objects={**old['reusedTranslationObjectsSHA256'],**old['builtTranslationObjectsSHA256']}
    for n,h in old_objects.items():assert sha(Path(n))==h,n
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(checks['sourceSHA256'])|set(old['sourceSHA256'])|{str(Path(__file__).relative_to(ROOT))}
    r={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'sourceSHA256':{n:sha(ROOT/n)for n in sorted(names)},
        'commands':[],'previousStartupReceiptSHA256':sha(baseline/'receipt.json'),'primaryFlsSDKReceiptSHA256':sha(a.checks),
        'gameSHA256':sha(game),'manifestSHA256':old['manifestSHA256'],'reusedTranslationObjectsSHA256':old_objects,
        'originalEntryRestartedEachRun':True,'guestCheckpointRestored':False,'originalGuestInstructionsSkipped':0,'originalImagePatched':False,
        'instructionCeiling':18000000000,'processDeadlineSeconds':1500,'nativeWallSeconds':1485,'targetFollowupInstructions':100000,
        'ownerDeclaresUnpackagedGuest':True,'guestPackageIdentityFromHost':False,
        'ownerDeclaresPrimaryOnlyFlsRegistration':True,'flsCallbackExecutionImplemented':False,
        'ownerDeclaresModernCriticalSections':True,'virtualProcessorCount':1,'intentionalChangedSources':sorted(changed),
        'phoneUsed':False,'startupComplete':False,'graphicsInitialized':False,'gameplayQualified':False,
        'phone10PercentQualified':False,'fps120Qualified':False,'fiveHourHeatQualified':False}
    r['currentTelegramInputBinding']=recovery_binding
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW PRIMARY FLS ORIGINAL STARTUP sole sequential lane '+out.name+'\n')
    def run(cmd,label,timeout=300):
        cmd=list(map(str,cmd));r['commands'].append(cmd);began=time.monotonic()
        with(out/(label+'.stdout')).open('w')as o,(out/(label+'.stderr')).open('w')as e:subprocess.run(cmd,cwd=ROOT,stdout=o,stderr=e,timeout=timeout,check=True)
        r[label+'ElapsedSeconds']=time.monotonic()-began;return(out/(label+'.stdout')).read_text()
    try:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        original_harness=(baseline/'OwnedStartupProfile.c').read_text();assert sha(baseline/'OwnedStartupProfile.c')==old['copiedHarnessSHA256']
        anchor='    if(!jn_prepared_win32_configure_modern_critical_sections(windows))return 3;\n';assert original_harness.count(anchor)==1
        declaration='    if(!jn_prepared_win32_configure_primary_fls(windows))return 3;\n'
        harness=out/'OwnedStartupProfile.c';harness.write_text(original_harness.replace(anchor,anchor+declaration))
        assert harness.read_text().replace(declaration,'')==original_harness
        r['copiedHarnessSHA256']=sha(harness);r['onlyHarnessPrimaryFlsProfileDeclarationChanged']=True
        r['compiler']=run(['xcrun','clang','--version'],'compiler');assert r['compiler']==old['compiler']
        flags=['-std=c11','-O3','-flto=thin','-Wall','-Wextra','-Werror','-I',out/'sources/jsnow/Windows','-I',out/'sources/Tests']
        phase=out/'phase-checks'
        run(['xcrun','clang',*flags,out/'sources/Tests/PreparedStartupPhaseChecks.c',*old_objects,'-o',phase],'phase-checks-build')
        invocation=next(c for c in old['commands']if c[0]==str(baseline/'phase-checks'))
        case_path=Path(invocation[1]);assert sha(case_path)=='fb8d986c28253a8eab9d63b1be11933ecea5faec540b83a36fc8a9aa4785bb19'
        result=json.loads(run([phase,*invocation[1:]],'phase-checks-checks'));assert result==old['optimizedFunctionChecks'];r['optimizedFunctionChecks']=result
        guards=out/'memory-guards'
        run(['xcrun','clang',*flags,out/'sources/Tests/PreparedMemoryProtectionChecks.c',out/'sources/jsnow/Windows/PreparedPE.c','-o',guards],'memory-guards-build')
        result=json.loads(run([guards],'memory-guards-checks'));assert result==old['optimizedGuardChecks'];r['optimizedGuardChecks']=result
        previous=next(c for c in old['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        cmd=[str(out/'sources'/Path(x).relative_to(baseline/'sources'))if x.startswith(str(baseline/'sources')+'/')else
            str(harness)if x==str(baseline/'OwnedStartupProfile.c')else x for x in previous]
        cmd[cmd.index('-o')+1]=str(out/'owned-startup');run(cmd,'owned-startup-build')
        r['hostSHA256']=sha(out/'owned-startup')
        for label,args,timeout in [('baseline',['64000000','62667186'],60),('first-write',['1600000000','4096','58072301','585','0'],600)]:
            result=json.loads(run([out/'owned-startup','GTA5.exe',*args],label,timeout));assert result==old[label+'Result'];r[label+'Result']=result;r[label+'EntireRecordedStateMatches']=True
            (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        projection=r['first-writeElapsedSeconds']*18000000000/r['first-writeResult']['nativeInstructions'];r['linearTimeProjectionForCapSeconds']=projection;assert projection<=1440
        result=json.loads(run([out/'owned-startup','GTA5.exe','18000000000','58895291','58895291','1485','100000'],'reentry',1500));r['result']=result
        assert result['nativeInstructions']<=18000000000 and not result['interpreterInstructions'] and not result['apiTraceTruncated']
        assert result['sliceSamples'][:-1]==old['result']['sliceSamples'][:-1] and not result['observationWallLimitReached']
        locks=[c for c in result['apiTrace']if c['function']=='InitializeCriticalSectionAndSpinCount']
        assert len(locks)==old['criticalInitializationCalls']==14 and all(c['handled']==1 for c in locks)
        r['criticalInitializationCalls']=len(locks)
        call=result['apiTrace'][76]
        assert call['call']==77 and call['function']=='FlsAlloc'and call['ip']=='0x141816970'
        assert call['arguments'][0]=='0x141808674'and call['handled']==1 and call['raxAfter']=='0x1'
        r['actualPriorFlsRegistrationHandled']=True
        assert result['nativeInstructions']>old['result']['nativeInstructions']
        r['postEntryNativeInstructions']=result['nativeInstructions']-result['targetInstructions']
        assert sha(game)==r['gameSHA256'] and all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        assert all(sha(Path(n))==h for n,h in r['reusedTranslationObjectsSHA256'].items())
        r['status']='ORIGINAL_PRIMARY_FLS_REGISTRATION_ADVANCED_BOUNDED_PROFILE_NOT_CALLBACK_EXECUTION_OR_GAMEPLAY'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat();r['artifactsSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p!=out/'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW PRIMARY FLS ORIGINAL STARTUP DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k)for k in ['status','actualPriorFlsRegistrationHandled','criticalInitializationCalls','postEntryNativeInstructions']}))
if __name__=='__main__':main()
