#!/usr/bin/env python3
"""Qualify the actually requested full64-bit boot clock and retain event behavior."""
import argparse
from datetime import datetime,timezone
import hashlib,json,subprocess,sys
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'));from PreparePE import prepare
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);args=p.parse_args();out=args.output.resolve()
    if out.parent!=BASE or out.exists():raise ValueError('Fresh private output required')
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):raise ValueError('Sole build lane occupied')
    boundary=BASE/'original-asiloader-observation-v2/receipt.json';previous=json.loads(boundary.read_bytes());seen=previous['originalObservation'];last=seen['imports']['calls'][-1]
    assert last['argumentNameCaptured'] and last['argumentName']=='GetTickCount64' and not last['handled']
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe';assert sha(decoder)==previous['decoderSHA256']
    names={'Scripts/check_jsnow_tick_count64.py','Tests/Fixtures/JsnowTickCount64.c','Tests/PreparedTickCount64Checks.c','Tests/Fixtures/JsnowEvent.c','Tests/PreparedEventChecks.c'}
    names|={str(f.relative_to(ROOT))for f in (ROOT/'jsnow/Windows').glob('*')if f.suffix in('.c','.h','.inc','.m')}
    names|={str(f.relative_to(ROOT))for f in (ROOT/'jsnow/Compiler').glob('*.py')}
    out.mkdir(mode=0o700);r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},commands=[],checks=[],
        reachedLookupReceiptSHA256=sha(boundary),decoderSHA256=sha(decoder),originalDLLInvokedClockBody=False,
        originalGameExecuted=False,phoneUsed=False,gameplayQualified=False,fps120Qualified=False,phone10PercentQualified=False,sixHourHeatQualified=False,
        references=['https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-gettickcount64'])
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW TICKCOUNT64 sole sequential lane '+out.name+'\n')
    def run(command,label):
        command=list(map(str,command));r['commands'].append(command)
        a=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=180)
        (out/(label+'.stdout')).write_text(a.stdout);(out/(label+'.stderr')).write_text(a.stderr);a.check_returncode();return a.stdout
    try:
        for n in names:
            f=out/'sources'/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes((ROOT/n).read_bytes())
        sdk=run(['xcrun','--sdk','macosx','--show-sdk-path'],'mac-sdk').strip()
        flags=['-std=c11','-Wall','-Wextra','-Werror','-isysroot',sdk,'-I',ROOT/'jsnow/Windows','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer']
        graphics=[]
        for n in ['PreparedGDI.c','PreparedText.m']:
            obj=out/(Path(n).stem+'.o');graphics.append(obj);run(['xcrun','clang',*flags,'-O1','-c',ROOT/'jsnow/Windows'/n,'-o',obj],n+'-build')
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation'];cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        for tag,source,entry,checks in [('tick','JsnowTickCount64.c','TickMain','PreparedTickCount64Checks.c'),('event-regression','JsnowEvent.c','EventMain','PreparedEventChecks.c')]:
            exe=out/(tag+'.exe');run([cc,'-O1','-nostdlib','-fno-builtin','-Wl,--no-insert-timestamp','-Wl,--entry,'+entry,ROOT/'Tests/Fixtures'/source,'-lkernel32','-o',exe],tag+'-windows')
            prepared=out/(tag+'-prepared');m=prepare(exe,decoder,prepared,backend_imports=True,partial=True);assert not m['unsupportedInstructions']
            units=[prepared/n for n in(m['translationUnits']or{'PreparedProgram.c':None})]
            for level in (['O1','O3']if tag=='tick'else['O1']):
                binary=out/(tag+'-'+level)
                run(['xcrun','clang',*flags,'-'+level,*units,ROOT/'Tests'/checks,*graphics,*frameworks,'-o',binary],tag+'-'+level+'-build')
                result=json.loads(run([binary],tag+'-'+level+'-check'));r['checks'].append(dict(name=tag,optimization=level,**result))
                if tag=='tick':assert result['sdkProgramDirectAndResolvedClockExecuted'] and result['full64BitsAnd32BitRollover'] and result['clockFailureRejections']==4
                else:assert result['sdkEventProgramExitedNormally']
            if tag=='tick':
                ios=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'ios-sdk').strip()
                for i,f in enumerate([ROOT/'jsnow/Windows/PreparedPE.c',ROOT/'jsnow/Windows/PreparedWin32.c',*units]):
                    run(['xcrun','clang','-std=c11','-O1','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',ios,'-I',ROOT/'jsnow/Windows','-c',f,'-o',out/('arm64-'+str(i)+'.o')],'arm64-'+str(i))
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items());r['arm64CompilationOnly']=True
        r['status']='REACHED_TICKCOUNT64_HAS_REAL_BOOT_CLOCK_AND_BOUNDARY_FAILURE_CHECKS_NOT_GTA'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat();r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2,sort_keys=True)+'\n')
        with lane.open('a')as f:f.write('JSNOW TICKCOUNT64 DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k]for k in ['status','checks']if k in r}))
if __name__=='__main__':main()
