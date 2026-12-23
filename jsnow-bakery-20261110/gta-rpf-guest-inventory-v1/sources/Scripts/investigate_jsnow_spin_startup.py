#!/usr/bin/env python3
"""Continue the original reached lock initialization with a qualified guest profile.

The guest still exposes one serialized virtual processor. The owner explicitly
selects the supported modern no-debug critical-section representation before
execution. Original instructions, assets, guards and safety limits are retained.
"""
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
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--checks',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();a.checks=a.checks.resolve()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    baseline=BASE/'gta-package-startup-v1';old=read(baseline/'receipt.json');checks=read(a.checks)
    assert old['status']=='ORIGINAL_PACKAGE_LOOKUP_ADVANCED_EXPLICIT_GUEST_IDENTITY_NOT_GAMEPLAY' and not old.get('failure')
    assert checks['status']=='SINGLE_VIRTUAL_PROCESSOR_SPIN_LOCK_OWNERSHIP_SDK_VERIFIED_NOT_CONTENTION_OR_GAMEPLAY' and not checks.get('failure')
    for directory,r in [(baseline,old),(a.checks.parent,checks)]:
        for n,h in r['artifactsSHA256'].items():assert sha(directory/n)==h,n
    for n,h in checks['sourceSHA256'].items():assert sha(ROOT/n)==h,n
    changed={'jsnow/Windows/PreparedWin32.c','jsnow/Windows/PreparedWin32.h','Tests/PreparedStartupObserver.c'}
    assert set(checks['intentionalChangedSources'])==changed
    before=BASE/'spin-before-v1';frozen=read(before/'manifest.json')['filesSHA256']
    for n,h in old['sourceSHA256'].items():
        if n in changed:assert sha(before/n)==h==frozen[n]
        else:assert sha(ROOT/n)==h,n
    game=ROOT/'Reports/local/gta-readiness/GTA5.exe';assert sha(game)==old['gameSHA256']
    for n,h in old['reusedTranslationObjectsSHA256'].items():assert sha(Path(n))==h,n
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(checks['sourceSHA256'])|set(old['sourceSHA256'])|{str(Path(__file__).relative_to(ROOT))}
    r={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'sourceSHA256':{n:sha(ROOT/n)for n in sorted(names)},
        'commands':[],'previousStartupReceiptSHA256':sha(baseline/'receipt.json'),'spinSDKReceiptSHA256':sha(a.checks),
        'gameSHA256':sha(game),'manifestSHA256':old['manifestSHA256'],'reusedTranslationObjectsSHA256':old['reusedTranslationObjectsSHA256'],
        'originalEntryRestartedEachRun':True,'guestCheckpointRestored':False,'originalGuestInstructionsSkipped':0,'originalImagePatched':False,
        'instructionCeiling':18000000000,'processDeadlineSeconds':1500,'nativeWallSeconds':1485,'targetFollowupInstructions':100000,
        'ownerDeclaresUnpackagedGuest':True,'guestPackageIdentityFromHost':False,
        'ownerDeclaresModernCriticalSections':True,'virtualProcessorCount':1,'intentionalChangedSources':sorted(changed),
        'phoneUsed':False,'startupComplete':False,'graphicsInitialized':False,'gameplayQualified':False,
        'phone10PercentQualified':False,'fps120Qualified':False,'fiveHourHeatQualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW SPIN ORIGINAL STARTUP sole sequential lane '+out.name+'\n')
    def run(cmd,label,timeout=300):
        cmd=list(map(str,cmd));r['commands'].append(cmd);began=time.monotonic()
        with(out/(label+'.stdout')).open('w')as o,(out/(label+'.stderr')).open('w')as e:subprocess.run(cmd,cwd=ROOT,stdout=o,stderr=e,timeout=timeout,check=True)
        r[label+'ElapsedSeconds']=time.monotonic()-began;return(out/(label+'.stdout')).read_text()
    try:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        original_harness=(baseline/'OwnedStartupProfile.c').read_text();assert sha(baseline/'OwnedStartupProfile.c')==old['copiedHarnessSHA256']
        anchor='    if(!jn_prepared_win32_configure_unpacked_process(windows))return 3;\n';assert original_harness.count(anchor)==1
        declaration='    if(!jn_prepared_win32_configure_modern_critical_sections(windows))return 3;\n'
        harness=out/'OwnedStartupProfile.c';harness.write_text(original_harness.replace(anchor,anchor+declaration))
        assert harness.read_text().replace(declaration,'')==original_harness
        r['copiedHarnessSHA256']=sha(harness);r['onlyHarnessCriticalProfileDeclarationChanged']=True
        r['compiler']=run(['xcrun','clang','--version'],'compiler');assert r['compiler']==old['compiler']
        # These two executables contain no Win32 implementation, header or
        # observer dependency. Reuse their sealed code only after checking the
        # whole unchanged core/header/function-input closure and compiler.
        core_names=[n for n in old['sourceSHA256']if n.startswith('jsnow/Windows/')and n not in changed]
        assert core_names and all(sha(ROOT/n)==old['sourceSHA256'][n]for n in core_names)
        for name,label,source in [('phase-checks','optimizedFunctionChecks','Tests/PreparedStartupPhaseChecks.c'),
                                  ('memory-guards','optimizedGuardChecks','Tests/PreparedMemoryProtectionChecks.c')]:
            binary=baseline/name;assert sha(binary)==old['artifactsSHA256'][name]
            assert sha(ROOT/source)==old['sourceSHA256'][source]
            invocation=next(c for c in old['commands']if c[0]==str(binary))
            for item in invocation[1:]:
                path=Path(item)
                if path.is_absolute() and path.is_file():
                    assert path.name=='cases.bin' and sha(path)=='fb8d986c28253a8eab9d63b1be11933ecea5faec540b83a36fc8a9aa4785bb19'
            result=json.loads(run(invocation,name+'-checks'));assert result==old[label];r[label]=result
            r.setdefault('reusedIndependentExecutablesSHA256',{})[str(binary)]=sha(binary)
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
        assert locks and locks[0]['ip']=='0x141809ff1'
        assert locks[0]['arguments'][:2]==['0x142f76610','0xfa0']
        assert locks[0]['handled']==1 and locks[0]['raxAfter']=='0x1'
        for call in locks:
            assert call['outputBefore']['readable'] and call['outputAfter']['readable'] and call['outputAfter']['bytes']==40
            raw=bytes.fromhex(call['outputAfter']['hex'])
            assert raw==b'\xff'*8+b'\xff'*4+b'\0'*28
            assert call['lastErrorBefore']==call['lastErrorAfter']
        r['actualPriorLockInitializerHandled']=True;r['criticalInitializationCalls']=len(locks)
        r['packageBodyCalls']=[c for c in result['apiTrace']if c['function']=='GetCurrentPackageId']
        r['postEntryNativeInstructions']=result['nativeInstructions']-result['targetInstructions']
        assert sha(game)==r['gameSHA256'] and all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        assert all(sha(Path(n))==h for n,h in r['reusedTranslationObjectsSHA256'].items())
        r['status']='ORIGINAL_SPIN_LOCK_INITIALIZATION_ADVANCED_UNCHANGED_LIMITS_NOT_GAMEPLAY'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat();r['artifactsSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p!=out/'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW SPIN ORIGINAL STARTUP DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k)for k in ['status','actualPriorLockInitializerHandled','criticalInitializationCalls','postEntryNativeInstructions']}))
if __name__=='__main__':main()
