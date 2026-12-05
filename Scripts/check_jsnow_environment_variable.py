#!/usr/bin/env python3
"""Qualify the configured ASCII environment query used by original Bink."""
import argparse
from datetime import datetime,timezone
import hashlib,json,re,subprocess,sys
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare,PE
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve()
    if out.parent!=BASE or out.exists():raise ValueError('Fresh private intake output required')
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):
        raise ValueError('Sole build lane required')
    original=BASE/'middleware-live-v3/Source/bink2w64.dll'
    if sha(original)!='328e09236da2d97c93841962258380953c0090f3caa642005af191bdcb123b68':raise ValueError('Original input changed')
    pe=PE(original.read_bytes(),backend_imports=True,allow_exports=True,preserve_delay_import_metadata=True,
        preserve_chained_unwind_metadata=True,preserve_v2_unwind_metadata=True,preserve_xfg_fallback_metadata=True)
    if pe.read(0x4d305,6,5).hex()!='ff153dbe0100' or pe.imports[0x69148]['name']!='GetEnvironmentVariableA':
        raise ValueError('Expected original Bink query required')
    variable=pe.read(0x86040,64).split(b'\0',1)[0].decode('ascii')
    if variable!='RAD_NO_SET_THREAD_NAMES':raise ValueError('Original Bink variable changed')
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    if sha(decoder)!='b6cd58a90511c0785a804caf12f860600c4bb7c37f6e9c69312483fe415ecf5d':raise ValueError('Qualified decoder required')
    names={'Scripts/check_jsnow_environment_variable.py','Scripts/generate_aot_block_replay.py',
        'Tests/PreparedEnvironmentVariableChecks.c','Tests/Fixtures/JsnowEnvironmentVariable.c',
        'Tests/PreparedEnvironmentChecks.c','Tests/Fixtures/JsnowEnvironment.c'}
    names|={str(p.relative_to(ROOT)) for p in (ROOT/'jsnow/Windows').rglob('*') if p.is_file() and p.suffix in ('.c','.h','.inc','.m')}
    names|={str(p.relative_to(ROOT)) for p in (ROOT/'jsnow/Compiler').glob('*.py')}
    out.mkdir(mode=0o700)
    report=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),sourceSHA256={n:sha(ROOT/n) for n in sorted(names)},
        decoderSHA256=sha(decoder),originalInputSHA256=sha(original),originalQueryCallRVA=0x4d305,
        originalVariableName=variable,commands=[],checks=[],hostEnvironmentInherited=False,
        emptyOrNonASCIIValuesSupported=False,originalDLLExecuted=False,originalGameExecuted=False,phoneUsed=False,
        gameplayQualified=False,fps120Qualified=False,phone10PercentQualified=False,sixHourHeatQualified=False,
        references=['https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-getenvironmentvariablea'])
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW ASCII ENVIRONMENT QUERY sole sequential lane '+out.name+'\n')
    def run(command,label):
        command=list(map(str,command));report['commands'].append(command)
        p=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=180)
        (out/(label+'.stdout')).write_text(p.stdout);(out/(label+'.stderr')).write_text(p.stderr)
        p.check_returncode();return p.stdout
    try:
        for name in names:
            p=out/'sources'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/name).read_bytes())
        sdk=run(['xcrun','--sdk','macosx','--show-sdk-path'],'mac-sdk').strip()
        ios=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'ios-sdk').strip()
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        flags=['-std=c11','-Wall','-Wextra','-Werror','-isysroot',sdk,'-I',ROOT/'jsnow/Windows',
            '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer']
        graphics=[]
        for name in ['PreparedGDI.c','PreparedText.m']:
            obj=out/(Path(name).stem+'.o');graphics.append(obj)
            run(['xcrun','clang',*flags,'-O1','-c',ROOT/'jsnow/Windows'/name,'-o',obj],name+'-build')
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation']
        fixtures=[]
        for tag,source,entry,checks in [('query','JsnowEnvironmentVariable.c','EnvironmentVariableMain','PreparedEnvironmentVariableChecks.c'),
                                        ('snapshot-regression','JsnowEnvironment.c','EnvMain','PreparedEnvironmentChecks.c')]:
            exe=out/(tag+'.exe')
            run([cc,'-O1','-nostdlib','-fno-builtin','-Wl,--no-insert-timestamp','-Wl,--entry,'+entry,
                ROOT/'Tests/Fixtures'/source,'-lkernel32','-o',exe],tag+'-windows')
            prepared=out/(tag+'-prepared');manifest=prepare(exe,decoder,prepared,backend_imports=True,partial=True)
            assert not manifest['unsupportedInstructions'];defines=[]
            if tag=='snapshot-regression':
                for line in run([cc.parent/'llvm-nm','-n',exe],tag+'-symbols').splitlines():
                    f=line.split()
                    if len(f)==3 and f[2].startswith('Env'):
                        defines.append('-D'+re.sub(r'(?<!^)(?=[A-Z])','_',f[2]).upper()+'='+hex(int(f[0],16)))
            units=[prepared/n for n in manifest['translationUnits']] or [prepared/'PreparedProgram.c']
            fixtures.append(dict(name=tag,inputSHA256=sha(exe),manifestSHA256=sha(prepared/'manifest.json')))
            for level in ['O1','O3']:
                binary=out/(tag+'-'+level)
                run(['xcrun','clang',*flags,'-'+level,*defines,*units,ROOT/'Tests'/checks,*graphics,*frameworks,'-o',binary],tag+'-'+level+'-build')
                result=json.loads(run([binary],tag+'-'+level+'-check'))
                if tag=='query':
                    assert result['sdkExecutableCorrect'] and result['successfulQueryCases']==12 and result['rejectedBeforeOutputMutation']==15
                else:assert result['sdkCases']==5 and result['configurationCases']>=20 and result['directAndRejectionCases']>=15
                report['checks'].append(dict(name=tag,optimization=level,**result))
            if tag=='query':
                objects=[]
                for i,source in enumerate([ROOT/'jsnow/Windows/PreparedPE.c',ROOT/'jsnow/Windows/PreparedWin32.c',*units]):
                    obj=out/('arm64-'+str(i)+'.o');objects.append(obj)
                    run(['xcrun','clang','-std=c11','-O1','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',ios,
                        '-I',ROOT/'jsnow/Windows','-c',source,'-o',obj],'arm64-'+str(i))
                archive=out/'libJsnowEnvironmentQuery-arm64.a'
                run(['xcrun','libtool','-static','-o',archive,*objects],'arm64-archive')
                report['arm64ArchiveSHA256']=sha(archive);report['arm64CompilationOnly']=True
        assert sha(original)==report['originalInputSHA256']
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report.update(status='CONFIGURED_ASCII_ENVIRONMENT_QUERY_AND_UTF16_SNAPSHOT_REGRESSION_QUALIFIED_NOT_ORIGINAL_DLL_EXECUTION',fixtures=fixtures)
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW ASCII ENVIRONMENT QUERY DONE '+report['status']+' lane released\n')
    print(json.dumps({k:report[k] for k in ['status','checks']}))


if __name__=='__main__':main()
