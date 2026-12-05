#!/usr/bin/env python3
"""Qualify bounded primary-only FLS registration and required-cleanup stops."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-m6-20261108'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--decoder',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    previous=BASE/'gta-captured-thunk-startup-v1';old=read(previous/'receipt.json')
    assert old['status']=='ORIGINAL_CAPTURED_CODE_VERSION_ADVANCED_UNCHANGED_LIMITS_NOT_GAMEPLAY' and not old.get('failure')
    before=BASE/'fls-registration-before-v1';frozen=read(before/'manifest.json');changed=set(frozen['filesSHA256'])
    assert frozen['sourceStartupReceiptSHA256']==sha(previous/'receipt.json')
    for n,h in old['sourceSHA256'].items():
        if n in changed:assert sha(before/n)==h==frozen['filesSHA256'][n]
        else:assert sha(ROOT/n)==h,n
    decoder=a.decoder.resolve();assert sha(decoder)==read(BASE/'gta-captured-thunk-version-v2/prepared/manifest.json')['decoderSHA256']
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(old['sourceSHA256'])|{'Scripts/check_jsnow_fls_registration.py','Tests/Fixtures/JsnowFlsRegistration.c',
        'Tests/PreparedFlsRegistrationChecks.c','Tests/PreparedNativeEntryResultChecks.c','Tests/PreparedThreadServicesChecks.c'}
    r={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'previousStartupReceiptSHA256':sha(previous/'receipt.json'),
        'sourceSHA256':{n:sha(ROOT/n)for n in sorted(names)},'intentionalChangedSources':sorted(changed),
        'decoderSHA256':sha(decoder),'commands':[],'checks':[],'regressions':[],
        'callbackExecutionImplemented':False,'phoneUsed':False,'gameExecuted':False,'gameplayQualified':False,
        'fps120Qualified':False,'phone10PercentQualified':False,'fiveHourHeatQualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW PRIMARY FLS sole sequential clang lane '+out.name+'\n')
    def run(cmd,label):
        cmd=list(map(str,cmd));r['commands'].append(cmd)
        with(out/(label+'.stdout')).open('w')as o,(out/(label+'.stderr')).open('w')as e:subprocess.run(cmd,cwd=ROOT,stdout=o,stderr=e,check=True,timeout=300)
        return(out/(label+'.stdout')).read_text()
    try:
        import difflib
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        (out/'intentional.patch').write_text(''.join(''.join(difflib.unified_diff((before/n).read_text().splitlines(True),(ROOT/n).read_text().splitlines(True),fromfile='before/'+n,tofile='current/'+n))for n in sorted(changed)))
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang';exe=out/'fls.exe'
        run([cc,'-O0','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,FlsMain',
            '-Wl,--subsystem,console','-Wl,--no-insert-timestamp',out/'sources/Tests/Fixtures/JsnowFlsRegistration.c','-lkernel32','-o',exe],'sdk-fixture')
        symbols={}
        for line in run([cc.parent/'llvm-nm','-n',exe],'symbols').splitlines():
            v=line.split()
            if len(v)==3 and v[2].startswith('Fls'):symbols[v[2]]=int(v[0],16)
        defines=['-D'+re.sub(r'(?<!^)(?=[A-Z])','_',n).upper()+'='+hex(v)for n,v in symbols.items()]
        prepared=out/'prepared';m=prepare(exe,decoder,prepared,backend_imports=True,partial=True);assert not m['unsupportedInstructions']
        units=[prepared/n for n in m['translationUnits']]or[prepared/'PreparedProgram.c']
        r['fixtureSHA256']=sha(exe);r['manifestSHA256']=sha(prepared/'manifest.json')
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-fno-omit-frame-pointer',
            '-I',out/'sources/jsnow/Windows','-I',out]
        graphics=[BASE/'lcmap-sdk-v1/PreparedGDI.o',BASE/'lcmap-sdk-v1/PreparedText.o'];spin=BASE/'spin-sdk-v4';spin_receipt=read(spin/'receipt.json')
        assert all(sha(f)==spin_receipt['unchangedGraphicsObjectSHA256'][str(f)]for f in graphics)
        r['unchangedGraphicsObjectsSHA256']={str(f):sha(f)for f in graphics}
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        for level in ['O1','O3']:
            binary=out/level
            run(['xcrun','clang',*flags,'-'+level,*defines,*units,out/'sources/Tests/PreparedFlsRegistrationChecks.c',*graphics,*frameworks,'-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'));assert result['sdkCases']==22 and result['coreGuardCases']==4
            r['checks'].append({'optimization':level,**result})
            binary=out/('native-entry-'+level)
            run(['xcrun','clang',*flags,'-'+level,out/'sources/Tests/PreparedNativeEntryResultChecks.c',out/'sources/jsnow/Windows/PreparedPE.c','-o',binary],'native-entry-'+level+'-build')
            result=json.loads(run([binary],'native-entry-'+level+'-run'))
            assert result==read(BASE/'native-entry-results-v2'/('current-'+level+'-run.stdout'))
            r['regressions'].append({'name':'native-entry-'+level,'all51ObservationsIdentical':True})
            prior_command=next(c for c in spin_receipt['commands']if '-o'in c and c[c.index('-o')+1]==str(spin/level))
            spin_defines=[x for x in prior_command if x.startswith('-DSPIN_')]
            spin_units=[spin/'prepared'/n for n in read(spin/'prepared/manifest.json')['translationUnits']]or[spin/'prepared/PreparedProgram.c']
            binary=out/('spin-'+level)
            run(['xcrun','clang',*flags,'-'+level,*spin_defines,*spin_units,out/'sources/Tests/PreparedCriticalSpinChecks.c',*graphics,*frameworks,'-o',binary],'spin-'+level+'-build')
            result=json.loads(run([binary,out/('kernel32-'+level+'.dll')],'spin-'+level+'-run'))
            assert result==read(spin/(level+'-run.stdout'));r['regressions'].append({'name':'spin-'+level,'all20SDKAnd3WorkerCasesIdentical':True})
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();arm=[]
        for i,source in enumerate([out/'sources/jsnow/Windows/PreparedPE.c',out/'sources/jsnow/Windows/PreparedWin32.c',*units]):
            obj=out/('arm64-'+str(i)+'.o');run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
                '-isysroot',sdk,'-I',out/'sources/jsnow/Windows','-c',source,'-o',obj],'arm64-'+str(i));arm.append(obj)
        archive=out/'libJsnowPrimaryFls-arm64.a';run(['xcrun','libtool','-static','-o',archive,*arm],'arm64-archive');r['arm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'arm64-info').strip()
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        r['status']='BOUNDED_PRIMARY_FLS_REGISTRATION_AND_REQUIRED_CLEANUP_STOPS_VERIFIED_NOT_CALLBACK_EXECUTION_OR_GAMEPLAY'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat();r['artifactsSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f!=out/'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW PRIMARY FLS DONE '+r['status']+' lane released\n')
    print(json.dumps({'status':r['status'],'builds':len(r['checks'])}))


if __name__=='__main__':main()
