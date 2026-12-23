#!/usr/bin/env python3
"""Qualify the actual seven-argument SDK adapter and affected prior services."""
import argparse
from datetime import datetime, timezone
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
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--decoder',type=Path,required=True)
    parser.add_argument('--core-checks',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    core=read(args.core_checks)
    assert not core.get('failure') and core['status']=='BOUNDED_PINNED_GREGORIAN_FORMATTING_VERIFIED_NOT_GUEST_API_OR_WINDOWS_OR_GTA_QUALIFICATION'
    for n,h in core['sourceSHA256'].items():assert sha(ROOT/n)==h,n
    for n,h in core['artifactsSHA256'].items():assert sha(args.core_checks.parent/n)==h,n
    previous=B7/'comparison-v1';prior=read(previous/'receipt.json')
    assert not prior.get('failure')
    archive=B7/'date-before-v1';before=read(archive/'manifest.json')['filesSHA256']
    boundary=B7/'gta-comparison-startup-v1/receipt.json';original=read(boundary)
    assert not original.get('failure') and bytes.fromhex(original['result']['apiTrace'][-1]['inputString']['hex'])==b'GetDateFormatEx\0'
    changed={'jsnow/Windows/PreparedWin32.c','jsnow/Windows/PreparedWin32.h','jsnow/Windows/PreparedCompareString.inc'}
    for n,h in prior['sourceSHA256'].items():
        if n in changed:assert sha(archive/n)==before[n]==h==original['sourceSHA256'][n]
        else:assert sha(ROOT/n)==h,n
    for n,h in prior['artifactsSHA256'].items():assert sha(previous/n)==h,n
    decoder=args.decoder.resolve();assert sha(decoder)==prior['decoderSHA256']
    legacy_names=('PreparedComparisonChecks.c','PreparedLocaleChecks.c','PreparedSemaphorePEChecks.c')
    regressions=[c for c in prior['commands'] if '-o' in c and any(any(a.endswith('/Tests/'+name) for a in c) for name in legacy_names)]
    assert len(regressions)==6
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(core['sourceSHA256'])|set(prior['sourceSHA256'])|{'Scripts/check_jsnow_date_adapter.py','Tests/Fixtures/JsnowDate.c','Tests/PreparedDateAdapterChecks.c',
        'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/x86_64-w64-mingw32/include/winnls.h'}
    names|={str(p.relative_to(ROOT)) for folder in ('jsnow/Windows','jsnow/Compiler') for p in (ROOT/folder).rglob('*') if p.is_file() and p.suffix in ('.py','.c','.h','.inc','.m')}
    proof={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
           'sourceSHA256':{n:sha(ROOT/n) for n in sorted(names)},'commands':[],'checks':[],'legacyRegressions':[],
           'decoderSHA256':sha(decoder),'dateCoreReceiptSHA256':sha(args.core_checks),'comparisonReceiptSHA256':sha(previous/'receipt.json'),
           'originalBoundaryReceiptSHA256':sha(boundary),'windowsOracleExecuted':False,'phoneUsed':False,
           'gameplayQualified':False,'fpsQualified':False,'longSessionHeatQualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW DATE ADAPTER sole sequential lane '+out.name+'\n')

    def run(command,label):
        command=list(map(str,command));proof['commands'].append(command)
        r=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=300)
        (out/(label+'.log')).write_text(r.stdout+r.stderr);r.check_returncode();return r.stdout

    try:
        for n in sorted(names):
            p=out/'sources'/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/n).read_bytes())
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        exe=out/'date.exe'
        run([cc,'-O0','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,DateMain','-Wl,--subsystem,console','-Wl,--no-insert-timestamp',ROOT/'Tests/Fixtures/JsnowDate.c','-lkernel32','-o',exe],'windows')
        symbols={}
        for line in run([cc.parent/'llvm-nm','-n',exe],'symbols').splitlines():
            words=line.split()
            if len(words)==3 and words[2].startswith('Date'):symbols[words[2]]=int(words[0],16)
        defines=['-D'+re.sub(r'(?<!^)(?=[A-Z])','_',n).upper()+'='+hex(v) for n,v in symbols.items()]
        prepared=out/'prepared';manifest=prepare(exe,decoder,prepared,backend_imports=True,partial=True)
        assert not manifest['unsupportedInstructions'],manifest['unsupportedInstructions']
        proof['inputSHA256']=sha(exe);proof['manifestSHA256']=sha(prepared/'manifest.json')
        units=[prepared/n for n in manifest['translationUnits']] or [prepared/'PreparedProgram.c']
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-fno-omit-frame-pointer','-I',ROOT/'jsnow/Windows']
        graphics=[]
        for n in ('PreparedGDI.c','PreparedText.m'):
            obj=out/(Path(n).stem+'.o');run(['xcrun','clang',*flags,'-O1','-c',ROOT/'jsnow/Windows'/n,'-o',obj],n+'-build');graphics.append(obj)
        old_exports=exports(run([cc.parent/'llvm-readobj','--coff-exports',previous/'kernel32-O1.dll'],'previous-exports'))
        for level in ('O1','O3'):
            binary=out/('date-'+level);module=out/('kernel32-'+level+'.dll')
            run(['xcrun','clang',*flags,'-'+level,*defines,*units,ROOT/'Tests/PreparedDateAdapterChecks.c',*graphics,'-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-o',binary],level+'-build')
            result=json.loads(run([binary,module],level+'-run'));assert result['sdkImportedAndResolvedCases']==37 and result['explicitRejectedCases']==14
            current=exports(run([cc.parent/'llvm-readobj','--coff-exports',module],level+'-exports'))
            assert len(old_exports)==58 and len(current)==59 and current['GetDateFormatEx']==(59,0x13a0)
            assert all(current[n]==v for n,v in old_exports.items())
            proof['checks'].append({'optimization':level,'prior58ExportsStable':True,**result})
        for i,command in enumerate(regressions):
            command=list(command);binary=out/('legacy-'+str(i));command[command.index('-o')+1]=str(binary)
            for j,v in enumerate(command):
                if Path(v).name in ('PreparedGDI.o','PreparedText.o'):command[j]=str(out/Path(v).name)
            run(command,'legacy-'+str(i)+'-build')
            test=next(n for n in legacy_names if any(a.endswith('/Tests/'+n) for a in command))
            invocation=[binary] if test=='PreparedSemaphorePEChecks.c' else [binary,out/('legacy-module-'+str(i)+'.dll')]
            result=json.loads(run(invocation,'legacy-'+str(i)+'-run'))
            proof['legacyRegressions'].append({'fixture':test,'currentCoreAndBackendRecompiled':True,'result':result})
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();objects=[]
        for i,source in enumerate([ROOT/'jsnow/Windows/PreparedPE.c',ROOT/'jsnow/Windows/PreparedWin32.c',*units]):
            obj=out/('arm64-'+str(i)+'.o')
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,'-I',ROOT/'jsnow/Windows','-c',source,'-o',obj],'arm64-'+str(i));objects.append(obj)
        archive=out/'libJsnowDate-arm64.a';run(['xcrun','libtool','-static','-o',archive,*objects],'arm64-archive')
        proof['arm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'arm64-info').strip();proof['arm64CompilationOnly']=True
        assert all(sha(ROOT/n)==h for n,h in proof['sourceSHA256'].items())
        proof['status']='REAL_SDK_SEVEN_ARGUMENT_DATE_FORMAT_AND_EXPLICIT_ENVIRONMENT_VERIFIED_NOT_WINDOWS_OR_GTA_QUALIFICATION'
    except BaseException as e:
        proof['failure']=type(e).__name__+': '+str(e);raise
    finally:
        proof['finishedUTC']=datetime.now(timezone.utc).isoformat();proof['artifactsSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW DATE ADAPTER DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'checks':len(proof['checks']),'regressions':len(proof['legacyRegressions'])}))


if __name__=='__main__':main()
