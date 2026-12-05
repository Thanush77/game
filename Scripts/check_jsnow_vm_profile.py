#!/usr/bin/env python3
"""Qualify an explicit Mac-only guest VM allowance for GTA's reached allocation."""
import argparse
from datetime import datetime,timezone
import difflib
import hashlib
import json
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare

def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    design=BASE/'vm-profile-candidate-v1';d=read(design/'design.json')
    capture=BASE/'gta-second-pool-startup-v1/receipt.json';r0=read(capture)
    assert d['priorCaptureSHA256']==sha(capture) and d['candidateSHA256']==sha(design/'PreparedAddressSpace.candidate.h')
    assert r0['result']['apiTrace'][264]['arguments']==['0x0','0xac01000','0x3000','0x4']
    assert r0['result']['apiTrace'][264]['raxAfter']=='0x0' and r0['result']['apiTrace'][264]['lastErrorAfter']==8
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names={str(p.relative_to(ROOT))for p in (ROOT/'jsnow/Windows').glob('*')if p.suffix in ('.h','.c','.inc','.m')}
    names|={'Scripts/check_jsnow_vm_profile.py','Tests/PreparedVMProfileChecks.c','Tests/PreparedVirtualMemoryChecks.c',
            'Tests/Fixtures/JsnowVMProfile.c','Tests/PreparedWin32ServiceChecks.c','Tests/PreparedMemoryProtectionChecks.c'}
    bindings={n:sha(ROOT/n)for n in sorted(names)};bindings['jsnow/Windows/PreparedAddressSpace.h']=d['candidateSHA256']
    r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),sourceSHA256=bindings,commands=[],checks=[],
        candidateSHA256=d['candidateSHA256'],captureReceiptSHA256=sha(capture),designSHA256=sha(design/'design.json'),
        sourceBeforeManifestSHA256=sha(BASE/'vm-profile-before-v1/manifest.json'),defaultLimit=0x40000000,
        macStartupLimit=0x80000000,defaultPhoneProfileUnchanged=True,runtimeAllocationAlgorithmChanged=False,
        allocationsAreRealLazyHostMappings=True,gameExecuted=False,phoneUsed=False,gameplayQualified=False,
        fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    def store():(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    def run(cmd,label,success=True):
        cmd=list(map(str,cmd));r['commands'].append(cmd);r['stage']=label;store()
        x=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=180)
        (out/(label+'.stdout')).write_text(x.stdout);(out/(label+'.stderr')).write_text(x.stderr)
        if success:x.check_returncode()
        else:assert x.returncode and 'not qualified for iPhone' in x.stderr
        return x.stdout
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW MAC VM PROFILE sole sequential candidate build/run lane '+out.name+'\n')
    try:
        for n in names:
            dst=out/'sources'/n;dst.parent.mkdir(parents=True,exist_ok=True)
            dst.write_bytes((design/'PreparedAddressSpace.candidate.h').read_bytes()if n=='jsnow/Windows/PreparedAddressSpace.h'else(ROOT/n).read_bytes())
        (out/'candidate.patch').write_text(''.join(difflib.unified_diff((ROOT/'jsnow/Windows/PreparedAddressSpace.h').read_text().splitlines(True),
            (design/'PreparedAddressSpace.candidate.h').read_text().splitlines(True),fromfile='default',tofile='candidate')))
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        exe=out/'fixture.exe';run([cc,'-O0','-nostdlib','-fno-builtin','-Wl,--entry,VmProfileMain','-Wl,--subsystem,console',
            '-Wl,--no-insert-timestamp',out/'sources/Tests/Fixtures/JsnowVMProfile.c','-lkernel32','-o',exe],'fixture-build')
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        folder=out/'prepared';m=prepare(exe,decoder,folder,backend_imports=True,partial=True);assert not m['unsupportedInstructions'],m['unsupportedInstructions']
        r['sourceSHA256'].update(m['sourceSHA256']);r['decoderSHA256']=sha(decoder);r['fixtureSHA256']=sha(exe)
        units=[folder/n for n in m['translationUnits']]or[folder/'PreparedProgram.c']
        windows=out/'sources/jsnow/Windows';support=[windows/n for n in ('PreparedWin32.c','PreparedGDI.c','PreparedText.m')]
        flags=['-std=c11','-Wall','-Wextra','-Werror','-I',windows,'-fsanitize=address,undefined','-fno-sanitize-recover=all']
        for level in ('O1','O3'):
            for profile in ('default','mac-2g'):
                extra=[]if profile=='default'else['-DJN_PREPARED_MAC_STARTUP_VM_2G=1']
                for test in ('PreparedVirtualMemoryChecks','PreparedVMProfileChecks'):
                    name=level+'-'+profile+'-'+test;binary=out/name
                    run(['xcrun','clang',*flags,'-'+level,*extra,*units,out/('sources/Tests/'+test+'.c'),'-o',binary],name+'-build')
                    result=json.loads(run([binary],name+'-run'))
                    if test=='PreparedVirtualMemoryChecks':assert result['checks']>=40 and result['hostMappingsReleased']
                    else:assert result['vmLimit']==(0x40000000 if profile=='default' else 0x80000000) and result['allHostMappingsReleased']
                    r['checks'].append(dict(test=test,optimization=level,profile=profile,**result));store()
        for profile in ('default','mac-2g'):
            extra=[]if profile=='default'else['-DJN_PREPARED_MAC_STARTUP_VM_2G=1'];name='pe-'+profile;binary=out/name
            run(['xcrun','clang',*flags,'-O1',*extra,*units,windows/'PreparedPE.c',*support,
                out/'sources/Tests/PreparedWin32ServiceChecks.c','-framework','CoreGraphics','-framework','CoreText',
                '-framework','CoreFoundation','-pthread','-o',binary],name+'-build')
            result=json.loads(run([binary],name+'-run'));assert result['status']==0 and result['exited']and result['exitCode']==(8 if profile=='default' else 0)
            assert not result['interpreterInstructions'];r['checks'].append(dict(test='originalSizeSequenceOwnedPE',profile=profile,**result));store()
        binary=out/'guards'
        run(['xcrun','clang',*flags,'-O2','-DJN_PREPARED_MAC_STARTUP_VM_2G=1',out/'sources/Tests/PreparedMemoryProtectionChecks.c',windows/'PreparedPE.c','-o',binary],'guards-build')
        r['codeGuardRegression']=json.loads(run([binary],'guards-run'));assert r['codeGuardRegression']['cases']==5
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
             '-I',windows,'-c',windows/'PreparedPE.c','-o',out/'default-arm64.o'],'default-arm64')
        run(['xcrun','clang','-std=c11','-target','arm64-apple-ios18.0','-isysroot',sdk,'-I',windows,
             '-DJN_PREPARED_MAC_STARTUP_VM_2G=1','-fsyntax-only',windows/'PreparedPE.c'],'ios-large-profile-rejected',False)
        r['defaultARM64CompileOnly']=True;r['largeProfileRejectedForIOS']=True
        for n,h in r['sourceSHA256'].items():
            if n=='jsnow/Windows/PreparedAddressSpace.h':assert sha(out/'sources'/n)==h;continue
            assert sha(ROOT/n)==h,n
        r['stage']='complete';r['status']='EXPLICIT_MAC_2G_VM_PROFILE_REAL_ALLOCATIONS_AND_DEFAULT_FAILURES_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        store()
        with lane.open('a')as f:f.write('JSNOW MAC VM PROFILE DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=len(r['checks']),largeProfileRejectedForIOS=r.get('largeProfileRejectedForIOS'))))
if __name__=='__main__':main()
