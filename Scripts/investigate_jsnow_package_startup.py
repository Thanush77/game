#!/usr/bin/env python3
"""Continue the reached package lookup in an explicit unpackaged guest process.

The developer harness creates a classic executable process, not an MSIX/AppX
installation. It declares that virtual identity before execution. No game byte,
licence state, guest instruction, checkpoint or safety limit is changed.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time
from check_jsnow_package_identity import prior_backend,prior_header
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-m6-20261108'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--checks',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();a.checks=a.checks.resolve()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    baseline=BASE/'gta-lcmap-startup-v1';old=read(baseline/'receipt.json');checks=read(a.checks)
    assert old['status']=='ORIGINAL_MAPPING_LOOKUP_ADVANCED_UNCHANGED_LIMITS_NOT_GAMEPLAY' and not old.get('failure')
    assert checks['status']=='EXPLICIT_UNPACKAGED_QUERY_SDK_AND_REJECTIONS_VERIFIED_NOT_GAMEPLAY' and not checks.get('failure')
    for directory,r in [(baseline,old),(a.checks.parent,checks)]:
        for n,h in r['artifactsSHA256'].items():assert sha(directory/n)==h,n
    for n,h in checks['sourceSHA256'].items():assert sha(ROOT/n)==h,n
    backend='jsnow/Windows/PreparedWin32.c';header='jsnow/Windows/PreparedWin32.h'
    for n,h in old['sourceSHA256'].items():
        if n==backend:assert prior_backend((ROOT/n).read_text())==(baseline/'sources'/n).read_text()
        elif n==header:assert prior_header((ROOT/n).read_text())==(baseline/'sources'/n).read_text()
        else:assert sha(ROOT/n)==h,n
    game=ROOT/'Reports/local/gta-readiness/GTA5.exe';assert sha(game)==old['gameSHA256']
    for n,h in old['reusedTranslationObjectsSHA256'].items():assert sha(Path(n))==h,n
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(checks['sourceSHA256'])|set(old['sourceSHA256'])|{str(Path(__file__).relative_to(ROOT))}
    r={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'sourceSHA256':{n:sha(ROOT/n)for n in sorted(names)},
        'commands':[],'previousStartupReceiptSHA256':sha(baseline/'receipt.json'),'packageSDKReceiptSHA256':sha(a.checks),
        'gameSHA256':sha(game),'manifestSHA256':old['manifestSHA256'],'reusedTranslationObjectsSHA256':old['reusedTranslationObjectsSHA256'],
        'originalEntryRestartedEachRun':True,'guestCheckpointRestored':False,'originalGuestInstructionsSkipped':0,'originalImagePatched':False,
        'instructionCeiling':18000000000,'processDeadlineSeconds':1500,'nativeWallSeconds':1485,'targetFollowupInstructions':100000,
        'ownerDeclaresUnpackagedGuest':True,'guestPackageIdentityFromHost':False,
        'phoneUsed':False,'startupComplete':False,'graphicsInitialized':False,'gameplayQualified':False,
        'phone10PercentQualified':False,'fps120Qualified':False,'fiveHourHeatQualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW PACKAGE ORIGINAL STARTUP sole sequential lane '+out.name+'\n')
    def run(cmd,label,timeout=300):
        cmd=list(map(str,cmd));r['commands'].append(cmd);began=time.monotonic()
        with(out/(label+'.stdout')).open('w')as o,(out/(label+'.stderr')).open('w')as e:subprocess.run(cmd,cwd=ROOT,stdout=o,stderr=e,timeout=timeout,check=True)
        r[label+'ElapsedSeconds']=time.monotonic()-began;return(out/(label+'.stdout')).read_text()
    try:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        original_harness=(baseline/'OwnedStartupProfile.c').read_text();assert sha(baseline/'OwnedStartupProfile.c')==old['copiedHarnessSHA256']
        anchor='    if(!jn_prepared_win32_program(windows,argv[1]))return 3;\n';assert original_harness.count(anchor)==1
        declaration='    if(!jn_prepared_win32_configure_unpacked_process(windows))return 3;\n'
        harness=out/'OwnedStartupProfile.c';harness.write_text(original_harness.replace(anchor,anchor+declaration))
        assert harness.read_text().replace(declaration,'')==original_harness
        r['copiedHarnessSHA256']=sha(harness);r['onlyHarnessIdentityDeclarationChanged']=True
        r['compiler']=run(['xcrun','clang','--version'],'compiler');assert r['compiler']==old['compiler']
        for name,label in [('phase-checks','optimizedFunctionChecks'),('memory-guards','optimizedGuardChecks'),('owned-startup',None)]:
            previous=next(c for c in old['commands']if '-o'in c and Path(c[c.index('-o')+1]).name==name)
            cmd=[str(out/'sources'/Path(x).relative_to(baseline/'sources'))if x.startswith(str(baseline/'sources')+'/')else
                str(harness)if x==str(baseline/'OwnedStartupProfile.c')else x for x in previous]
            cmd[cmd.index('-o')+1]=str(out/name);run(cmd,name+'-build')
            if label:
                invocation=next(c for c in old['commands']if c[0]==str(baseline/name))
                result=json.loads(run([out/name,*invocation[1:]],name+'-checks'));assert result==old[label];r[label]=result
        r['hostSHA256']=sha(out/'owned-startup')
        for label,args,timeout in [('baseline',['64000000','62667186'],60),('first-write',['1600000000','4096','58072301','585','0'],600)]:
            result=json.loads(run([out/'owned-startup','GTA5.exe',*args],label,timeout));assert result==old[label+'Result'];r[label+'Result']=result;r[label+'EntireRecordedStateMatches']=True
            (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        projection=r['first-writeElapsedSeconds']*18000000000/r['first-writeResult']['nativeInstructions'];r['linearTimeProjectionForCapSeconds']=projection;assert projection<=1440
        result=json.loads(run([out/'owned-startup','GTA5.exe','18000000000','58895291','58895291','1485','100000'],'reentry',1500));r['result']=result
        assert result['nativeInstructions']<=18000000000 and not result['interpreterInstructions'] and not result['apiTraceTruncated']
        assert result['sliceSamples'][:-1]==old['result']['sliceSamples'][:-1] and not result['observationWallLimitReached']
        looked=[c for c in result['apiTrace']if c['function']=='GetProcAddress'and c.get('inputString',{}).get('hex')==b'GetCurrentPackageId\0'.hex()]
        assert len(looked)==1 and looked[0]['ip']=='0x141816db0'and looked[0]['handled']==1 and looked[0]['raxAfter']=='0x76001400'
        r['actualPriorLookupResolved']=True;r['packageBodyCalls']=[c for c in result['apiTrace']if c['function']=='GetCurrentPackageId']
        r['postEntryNativeInstructions']=result['nativeInstructions']-result['targetInstructions']
        assert sha(game)==r['gameSHA256'] and all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        assert all(sha(Path(n))==h for n,h in r['reusedTranslationObjectsSHA256'].items())
        r['status']='ORIGINAL_PACKAGE_LOOKUP_ADVANCED_EXPLICIT_GUEST_IDENTITY_NOT_GAMEPLAY'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat();r['artifactsSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p!=out/'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW PACKAGE ORIGINAL STARTUP DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r.get(k)for k in ['status','actualPriorLookupResolved','postEntryNativeInstructions']}))
if __name__=='__main__':main()
