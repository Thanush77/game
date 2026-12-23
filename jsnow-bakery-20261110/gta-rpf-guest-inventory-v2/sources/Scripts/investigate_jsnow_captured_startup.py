#!/usr/bin/env python3
"""Replay a captured original code version with live guards and unchanged limits."""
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
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepared',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();a.prepared=a.prepared.resolve()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    baseline=BASE/'gta-spin-startup-v1';old=read(baseline/'receipt.json');checks=read(a.prepared)
    assert old['status']=='ORIGINAL_SPIN_LOCK_INITIALIZATION_ADVANCED_UNCHANGED_LIMITS_NOT_GAMEPLAY' and not old.get('failure')
    assert checks['status']=='EXACT_CAPTURE_TRANSLATION_PREPARED_ORIGINAL_IMAGE_RETAINED_NOT_EXECUTED' and not checks.get('failure')
    for directory,r in [(baseline,old),(a.prepared.parent,checks)]:
        for n,h in r['artifactsSHA256'].items():assert sha(directory/n)==h,n
    for n,h in checks['sourceSHA256'].items():assert sha(ROOT/n)==h,n
    for n,h in old['sourceSHA256'].items():assert sha(ROOT/n)==h,n
    prepared=a.prepared.parent/'prepared';manifest=read(prepared/'manifest.json')
    assert sha(prepared/'manifest.json')==checks['manifestSHA256'] and checks['captureReceiptSHA256']==sha(baseline/'receipt.json')
    for n,h in manifest['sourceSHA256'].items():assert sha(ROOT/n)==h,n
    old_prepared=ROOT/'Reports/local/jsnow-m6-20261107/gta-callback-code-version-v1/prepared';old_manifest=read(old_prepared/'manifest.json')
    assert sha(old_prepared/'manifest.json')==old['manifestSHA256']
    assert manifest['binaryAssets']==old_manifest['binaryAssets'] and manifest['auxiliaryHeaders']==old_manifest['auxiliaryHeaders']=={}
    game=ROOT/'Reports/local/gta-readiness/GTA5.exe';assert sha(game)==old['gameSHA256']
    for n,h in old['reusedTranslationObjectsSHA256'].items():assert sha(Path(n))==h,n
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(checks['sourceSHA256'])|set(old['sourceSHA256'])|{str(Path(__file__).relative_to(ROOT))}
    r={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'sourceSHA256':{n:sha(ROOT/n)for n in sorted(names)},
        'commands':[],'previousStartupReceiptSHA256':sha(baseline/'receipt.json'),'preparedReceiptSHA256':sha(a.prepared),
        'gameSHA256':sha(game),'manifestSHA256':checks['manifestSHA256'],'reusedTranslationObjectsSHA256':{},'builtTranslationObjectsSHA256':{},
        'originalEntryRestartedEachRun':True,'guestCheckpointRestored':False,'originalGuestInstructionsSkipped':0,'originalImagePatched':False,
        'instructionCeiling':18000000000,'processDeadlineSeconds':1500,'nativeWallSeconds':1485,'targetFollowupInstructions':100000,
        'ownerDeclaresUnpackagedGuest':True,'guestPackageIdentityFromHost':False,
        'ownerDeclaresModernCriticalSections':True,'virtualProcessorCount':1,'intentionalChangedSources':[],'runtimeSourcesUnchanged':True,'exactCapturedCodeVersionExtension':True,
        'phoneUsed':False,'startupComplete':False,'graphicsInitialized':False,'gameplayQualified':False,
        'phone10PercentQualified':False,'fps120Qualified':False,'fiveHourHeatQualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW CAPTURED VERSION ORIGINAL STARTUP sole sequential lane '+out.name+'\n')
    def run(cmd,label,timeout=300):
        cmd=list(map(str,cmd));r['commands'].append(cmd);began=time.monotonic()
        with(out/(label+'.stdout')).open('w')as o,(out/(label+'.stderr')).open('w')as e:subprocess.run(cmd,cwd=ROOT,stdout=o,stderr=e,timeout=timeout,check=True)
        r[label+'ElapsedSeconds']=time.monotonic()-began;return(out/(label+'.stdout')).read_text()
    try:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        harness=out/'OwnedStartupProfile.c';harness.write_bytes((baseline/'OwnedStartupProfile.c').read_bytes())
        assert sha(harness)==old['copiedHarnessSHA256'];r['copiedHarnessSHA256']=sha(harness)
        r['compiler']=run(['xcrun','clang','--version'],'compiler');assert r['compiler']==old['compiler']
        include=['-I',out/'sources/jsnow/Windows','-I',out/'sources/Tests']
        flags=['-std=c11','-O3','-flto=thin','-Wall','-Wextra','-Werror',*include]
        objects=[]
        for name,digest in manifest['translationUnits'].items():
            source=prepared/name;assert sha(source)==digest
            previous=next(Path(p)for p in old['reusedTranslationObjectsSHA256']if Path(p).stem==source.stem)
            if old_manifest['translationUnits'].get(name)==digest:
                assert sha(previous)==old['reusedTranslationObjectsSHA256'][str(previous)]
                r['reusedTranslationObjectsSHA256'][str(previous)]=sha(previous);objects.append(previous)
            else:
                obj=out/(source.stem+'.o')
                run(['xcrun','clang',*flags,'-Djn_prepared_budget=jn_startup_observed_budget','-c',source,'-o',obj],source.stem+'-build')
                r['builtTranslationObjectsSHA256'][str(obj)]=sha(obj);objects.append(obj)
        phase=out/'phase-checks'
        run(['xcrun','clang',*flags,out/'sources/Tests/PreparedStartupPhaseChecks.c',*objects,'-o',phase],'phase-checks-build')
        phase_args=next(c[1:]for c in old['commands']if c[0].endswith('/gta-package-startup-v1/phase-checks'))
        case_path=Path(phase_args[0]);assert sha(case_path)=='fb8d986c28253a8eab9d63b1be11933ecea5faec540b83a36fc8a9aa4785bb19'
        result=json.loads(run([phase,*phase_args],'phase-checks-checks'));assert result==old['optimizedFunctionChecks'];r['optimizedFunctionChecks']=result
        guards=ROOT/'Reports/local/jsnow-m6-20261108/gta-package-startup-v1/memory-guards'
        assert sha(guards)==old['reusedIndependentExecutablesSHA256'][str(guards)]
        result=json.loads(run([guards],'memory-guards-checks'));assert result==old['optimizedGuardChecks'];r['optimizedGuardChecks']=result
        r['reusedIndependentExecutablesSHA256']={str(guards):sha(guards)}
        previous=next(c for c in old['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        old_objects=set(old['reusedTranslationObjectsSHA256']);inserted=False;cmd=[]
        for x in previous:
            if x in old_objects:
                if not inserted:cmd.extend(map(str,objects));inserted=True
                continue
            if x.startswith(str(baseline/'sources')+'/'):x=str(out/'sources'/Path(x).relative_to(baseline/'sources'))
            if x==str(baseline/'OwnedStartupProfile.c'):x=str(harness)
            cmd.append(x)
        assert inserted;cmd[cmd.index('-o')+1]=str(out/'owned-startup');run(cmd,'owned-startup-build')
        r['hostSHA256']=sha(out/'owned-startup')
        for label,args,timeout in [('baseline',['64000000','62667186'],60),('first-write',['1600000000','4096','58072301','585','0'],600)]:
            result=json.loads(run([out/'owned-startup','GTA5.exe',*args],label,timeout));assert result==old[label+'Result'];r[label+'Result']=result;r[label+'EntireRecordedStateMatches']=True
            (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        projection=r['first-writeElapsedSeconds']*18000000000/r['first-writeResult']['nativeInstructions'];r['linearTimeProjectionForCapSeconds']=projection;assert projection<=1440
        result=json.loads(run([out/'owned-startup','GTA5.exe','18000000000','58895291','58895291','1485','100000'],'reentry',1500));r['result']=result
        assert result['nativeInstructions']<=18000000000 and not result['interpreterInstructions'] and not result['apiTraceTruncated']
        assert result['sliceSamples'][:-1]==old['result']['sliceSamples'][:-1] and not result['observationWallLimitReached']
        locks=[c for c in result['apiTrace']if c['function']=='InitializeCriticalSectionAndSpinCount']
        assert len(locks)==old['criticalInitializationCalls']==14
        assert all(c['handled']==1 and c['raxAfter']=='0x1'for c in locks)
        r['criticalInitializationCalls']=len(locks)
        assert result['resumeAddress']!='0x141816960' and result['nativeInstructions']>old['result']['nativeInstructions']
        r['actualPriorChangedCodeBoundaryAdvanced']=True
        r['postEntryNativeInstructions']=result['nativeInstructions']-result['targetInstructions']
        assert sha(game)==r['gameSHA256'] and all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        assert all(sha(Path(n))==h for n,h in {**r['reusedTranslationObjectsSHA256'],**r['builtTranslationObjectsSHA256']}.items())
        r['status']='ORIGINAL_CAPTURED_CODE_VERSION_ADVANCED_UNCHANGED_LIMITS_NOT_GAMEPLAY'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat();r['artifactsSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p!=out/'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW CAPTURED VERSION ORIGINAL STARTUP DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k)for k in ['status','actualPriorChangedCodeBoundaryAdvanced','criticalInitializationCalls','postEntryNativeInstructions']}))
if __name__=='__main__':main()
