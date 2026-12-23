#!/usr/bin/env python3
"""Qualify the six-argument time SDK adapter, clock policy and affected services."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
B7=ROOT/'Reports/local/jsnow-m6-20261107'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def exports(text):
    return {re.search(r'Name: (\w+)',b).group(1):tuple(int(re.search(k+r': (\w+)',b).group(1),0)
        for k in ('Ordinal','RVA')) for b in re.findall(r'Export \{(.*?)\}',text,re.S)}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--decoder',type=Path,required=True);p.add_argument('--core-checks',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(v.strip()).name in busy for v in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    core=read(a.core_checks);assert not core.get('failure') and core['status']=='BOUNDED_PINNED_TIME_FORMATTING_VERIFIED_NOT_GUEST_API_OR_WINDOWS_OR_GTA_QUALIFICATION'
    for n,h in core['sourceSHA256'].items():assert sha(ROOT/n)==h,n
    for n,h in core['artifactsSHA256'].items():assert sha(a.core_checks.parent/n)==h,n
    previous=B7/'locale-info-v2';prior=read(previous/'receipt.json');assert not prior.get('failure')
    assert prior['status']=='REAL_SDK_TYPED_LOCALE_INFORMATION_AND_BASELINE_PREFERENCES_VERIFIED_NOT_WINDOWS_OR_GTA_QUALIFICATION'
    before=B7/'time-before-v1';old=read(before/'manifest.json')['filesSHA256'];changed={'jsnow/Windows/PreparedWin32.c','jsnow/Windows/PreparedWin32.h'}
    boundary=B7/'gta-locale-info-startup-v1/receipt.json';actual=read(boundary);assert not actual.get('failure')
    assert bytes.fromhex(actual['result']['apiTrace'][-1]['inputString']['hex'])==b'GetTimeFormatEx\0'
    for n,h in prior['sourceSHA256'].items():
        assert (sha(before/n)==old[n]==h==actual['sourceSHA256'][n]) if n in changed else sha(ROOT/n)==h,n
    for n,h in prior['artifactsSHA256'].items():assert sha(previous/n)==h,n
    decoder=a.decoder.resolve();assert sha(decoder)==prior['decoderSHA256']
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(prior['sourceSHA256'])|set(core['sourceSHA256'])|{'Scripts/check_jsnow_time_adapter.py',
        'Tests/Fixtures/JsnowTime.c','Tests/PreparedTimeAdapterChecks.c'}
    names|={str(f.relative_to(ROOT)) for folder in ('jsnow/Windows','jsnow/Compiler') for f in (ROOT/folder).rglob('*') if f.is_file() and f.suffix in ('.py','.c','.h','.inc','.m')}
    proof={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'sourceSHA256':{n:sha(ROOT/n) for n in sorted(names)},
           'commands':[],'checks':[],'legacyRegressions':[],'decoderSHA256':sha(decoder),'localeInfoReceiptSHA256':sha(previous/'receipt.json'),'timeCoreReceiptSHA256':sha(a.core_checks),
           'originalBoundaryReceiptSHA256':sha(boundary),'windowsOracleExecuted':False,'phoneUsed':False,
           'gameplayQualified':False,'fpsQualified':False,'longSessionHeatQualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW TIME ADAPTER sole sequential lane '+out.name+'\n')
    def run(cmd,label):
        cmd=list(map(str,cmd));proof['commands'].append(cmd);r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=300)
        (out/(label+'.log')).write_text(r.stdout+r.stderr);r.check_returncode();return r.stdout
    try:
        for n in sorted(names):
            q=out/'sources'/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes((ROOT/n).read_bytes())
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang';exe=out/'time.exe'
        run([cc,'-O0','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,TimeMain','-Wl,--subsystem,console','-Wl,--no-insert-timestamp',ROOT/'Tests/Fixtures/JsnowTime.c','-lkernel32','-o',exe],'windows')
        symbols={}
        for line in run([cc.parent/'llvm-nm','-n',exe],'symbols').splitlines():
            words=line.split()
            if len(words)==3 and words[2].startswith('Time'):symbols[words[2]]=int(words[0],16)
        defines=['-D'+re.sub(r'(?<!^)(?=[A-Z])','_',n).upper()+'='+hex(v) for n,v in symbols.items()]
        prepared=out/'prepared';manifest=prepare(exe,decoder,prepared,backend_imports=True,partial=True);assert not manifest['unsupportedInstructions'],manifest['unsupportedInstructions']
        proof['inputSHA256']=sha(exe);proof['manifestSHA256']=sha(prepared/'manifest.json')
        units=[prepared/n for n in manifest['translationUnits']] or [prepared/'PreparedProgram.c']
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-fno-omit-frame-pointer','-I',ROOT/'jsnow/Windows','-I',out]
        graphics=[]
        for n in ('PreparedGDI.c','PreparedText.m'):
            obj=out/(Path(n).stem+'.o');run(['xcrun','clang',*flags,'-O1','-c',ROOT/'jsnow/Windows'/n,'-o',obj],n+'-build');graphics.append(obj)
        old_exports=exports(run([cc.parent/'llvm-readobj','--coff-exports',previous/'kernel32-O1.dll'],'old-exports'))
        for level in ('O1','O3'):
            binary=out/('time-'+level);module=out/('kernel32-'+level+'.dll')
            run(['xcrun','clang',*flags,'-'+level,*defines,*units,ROOT/'Tests/PreparedTimeAdapterChecks.c',*graphics,'-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-o',binary],level+'-build')
            result=json.loads(run([binary,module],level+'-run'));assert result['sdkImportedAndResolvedCases']==63 and result['explicitRejectedCases']==13
            current=exports(run([cc.parent/'llvm-readobj','--coff-exports',module],level+'-exports'))
            assert len(old_exports)==60 and len(current)==61 and current['GetTimeFormatEx']==(61,0x13c0)
            assert all(current[n]==v for n,v in old_exports.items());proof['checks'].append({'optimization':level,'prior60ExportsStable':True,**result})
        # Actual date SDK and its prior comparison/locale/semaphore fixtures are rebuilt.
        fixture_names=('PreparedLocaleInfoChecks.c','PreparedDateAdapterChecks.c','PreparedComparisonChecks.c','PreparedLocaleChecks.c','PreparedSemaphorePEChecks.c')
        regressions=[c for c in prior['commands'] if '-o' in c and any(any(v.endswith('/Tests/'+n) for v in c) for n in fixture_names)]
        assert len(regressions)==10
        for i,cmd in enumerate(regressions):
            cmd=list(cmd);binary=out/('legacy-'+str(i));cmd[cmd.index('-o')+1]=str(binary)
            for j,v in enumerate(cmd):
                if Path(v).name in ('PreparedGDI.o','PreparedText.o'):cmd[j]=str(out/Path(v).name)
            run(cmd,'legacy-'+str(i)+'-build');test=next(n for n in fixture_names if any(v.endswith('/Tests/'+n) for v in cmd))
            invocation=[binary] if test=='PreparedSemaphorePEChecks.c' else [binary,out/('legacy-module-'+str(i)+'.dll')]
            result=json.loads(run(invocation,'legacy-'+str(i)+'-run'));proof['legacyRegressions'].append({'fixture':test,'currentCoreAndBackendRecompiled':True,'result':result})
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();objects=[]
        for i,source in enumerate([ROOT/'jsnow/Windows/PreparedPE.c',ROOT/'jsnow/Windows/PreparedWin32.c',*units]):
            obj=out/('arm64-'+str(i)+'.o');run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,'-I',ROOT/'jsnow/Windows','-c',source,'-o',obj],'arm64-'+str(i));objects.append(obj)
        archive=out/'libJsnowTime-arm64.a';run(['xcrun','libtool','-static','-o',archive,*objects],'arm64-archive');proof['arm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'arm64-info').strip();proof['arm64CompilationOnly']=True
        assert all(sha(ROOT/n)==h for n,h in proof['sourceSHA256'].items());proof['status']='REAL_SDK_SIX_ARGUMENT_TIME_FORMAT_AND_EXPLICIT_ENVIRONMENT_VERIFIED_NOT_WINDOWS_OR_GTA_QUALIFICATION'
    except BaseException as e:proof['failure']=type(e).__name__+': '+str(e);raise
    finally:
        proof['finishedUTC']=datetime.now(timezone.utc).isoformat();proof['artifactsSHA256']={str(f.relative_to(out)):sha(f) for f in out.rglob('*') if f.is_file()}
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW TIME ADAPTER DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'checks':len(proof['checks']),'regressions':len(proof['legacyRegressions'])}))
if __name__=='__main__':main()
