#!/usr/bin/env python3
"""Qualify the reached CreateEventExW requirement without inventing blocking waits."""
import argparse
from datetime import datetime,timezone
import hashlib,json,subprocess,sys
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare,PE
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);args=p.parse_args();out=args.output.resolve()
    if out.parent!=BASE or out.exists():raise ValueError('Fresh private output required')
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):raise ValueError('Sole build lane occupied')
    boundary=BASE/'original-asiloader-observation-v1/receipt.json';previous=json.loads(boundary.read_bytes());observed=previous['originalObservation']
    assert observed['stopAddress']=='0x1800092ee' and not observed['loaderInitialized']
    original=BASE/'middleware-dependencies-phone-v1/Source/asiloader.dll'
    assert sha(original)==previous['originalInputSHA256']
    image=PE(original.read_bytes(),True,allow_exports=True,preserve_chained_unwind_metadata=True,preserve_v2_unwind_metadata=True,preserve_xfg_fallback_metadata=True)
    final=observed['imports']['calls'][-1];address=int(final['registersBefore'][2],16)
    assert bytes(image.image[address-image.base:address-image.base+15])==b'CreateEventExW\0'
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder)==previous['decoderSHA256']
    names={'Scripts/check_jsnow_events.py','Tests/Fixtures/JsnowEvent.c','Tests/PreparedEventChecks.c','Tests/PreparedSemaphoreAChecks.c'}
    names|={str(f.relative_to(ROOT))for f in (ROOT/'jsnow/Windows').glob('*')if f.suffix in('.c','.h','.inc','.m')}
    names|={str(f.relative_to(ROOT))for f in (ROOT/'jsnow/Compiler').glob('*.py')}
    out.mkdir(mode=0o700);r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},
        commands=[],checks=[],reachedLookupReceiptSHA256=sha(boundary),originalInputSHA256=sha(original),decoderSHA256=sha(decoder),
        originalLibraryInvokedEventBody=False,blockingWaitImplemented=False,phoneUsed=False,originalGameExecuted=False,
        gameplayQualified=False,fps120Qualified=False,phone10PercentQualified=False,sixHourHeatQualified=False,
        references=['https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-createeventexw','https://learn.microsoft.com/en-us/windows/win32/sync/event-objects',
                    'https://raw.githubusercontent.com/wine-mirror/wine/master/dlls/kernelbase/sync.c'])
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW EVENT OBJECTS sole sequential lane '+out.name+'\n')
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
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation']
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang';exe=out/'events.exe'
        run([cc,'-O1','-nostdlib','-fno-builtin','-Wl,--no-insert-timestamp','-Wl,--entry,EventMain',ROOT/'Tests/Fixtures/JsnowEvent.c','-lkernel32','-o',exe],'windows-fixture')
        prepared=out/'prepared';m=prepare(exe,decoder,prepared,backend_imports=True,partial=True);assert not m['unsupportedInstructions']
        units=[prepared/n for n in(m['translationUnits']or{'PreparedProgram.c':None})]
        for level in ['O1','O3']:
            binary=out/('events-'+level)
            run(['xcrun','clang',*flags,'-'+level,*units,ROOT/'Tests/PreparedEventChecks.c',*graphics,*frameworks,'-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-check'));assert result['sdkEventProgramExitedNormally'] and result['actualAutoManualResetAndAccess'] and result['rejectedWithoutEventMutation']>=12
            r['checks'].append(dict(optimization=level,**result))
        regression=out/'semaphore-regression'
        run(['xcrun','clang',*flags,'-O1',ROOT/'Tests/PreparedSemaphoreAChecks.c',ROOT/'jsnow/Windows/PreparedPE.c',ROOT/'jsnow/Windows/PreparedWin32.c',*graphics,*frameworks,'-o',regression],'semaphore-build')
        r['semaphoreRegression']=json.loads(run([regression],'semaphore-check'))
        ios=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'ios-sdk').strip()
        for i,f in enumerate([ROOT/'jsnow/Windows/PreparedPE.c',ROOT/'jsnow/Windows/PreparedWin32.c',*units]):
            run(['xcrun','clang','-std=c11','-O1','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',ios,'-I',ROOT/'jsnow/Windows','-c',f,'-o',out/('arm64-'+str(i)+'.o')],'arm64-'+str(i))
        r['arm64CompilationOnly']=True
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        r['status']='REACHED_EVENT_LOOKUP_HAS_REAL_UNNAMED_EVENT_STATE_AND_IMMEDIATE_WAITS_QUALIFIED_NOT_GTA'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat();r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2,sort_keys=True)+'\n')
        with lane.open('a')as f:f.write('JSNOW EVENT OBJECTS DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k]for k in ['status','checks','semaphoreRegression']if k in r}))
if __name__=='__main__':main()
