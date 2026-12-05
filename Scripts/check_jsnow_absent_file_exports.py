#!/usr/bin/env python3
"""Check exact absent file-API aliases without hiding unsupported real APIs."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve()
    if out.parent!=BASE or out.exists():raise ValueError('Fresh private output required')
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):
        raise ValueError('Sole build lane occupied')
    previous=BASE/'original-asiloader-observation-v3/receipt.json'
    prior=json.loads(previous.read_bytes());last=prior['originalObservation']['imports']['calls'][-1]
    assert not last['handled'] and last['argumentName']=='GetFileInformationByHandleExW'
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder)==prior['decoderSHA256']
    toolchain=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal'
    library=toolchain/'x86_64-w64-mingw32/lib/libkernel32.a'
    specification=ROOT/'ThirdParty/downloads/madeira/wine/dlls/kernel32/kernel32.spec'
    names={'Scripts/check_jsnow_absent_file_exports.py','Tests/Fixtures/JsnowAbsentFileExport.c',
        'Tests/PreparedAbsentFileExportChecks.c'}
    names|={str(f.relative_to(ROOT))for f in (ROOT/'jsnow/Windows').glob('*')if f.suffix in('.c','.h','.inc','.m')}
    names|={str(f.relative_to(ROOT))for f in (ROOT/'jsnow/Compiler').glob('*.py')}
    out.mkdir(mode=0o700)
    r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},commands=[],checks=[],
        decoderSHA256=sha(decoder),reachedLookupReceiptSHA256=sha(previous),
        sdkImportLibrarySHA256=sha(library),wineExportSpecificationSHA256=sha(specification),
        independentMicrosoftWindowsExecution=False,originalGameExecuted=False,phoneUsed=False,
        gameplayQualified=False,fps120Qualified=False,phone10PercentQualified=False,sixHourHeatQualified=False,
        references=['https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getprocaddress',
          'https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-getfileinformationbyhandleex',
          'https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setfileinformationbyhandle'])
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW EXACT ABSENT FILE EXPORTS sole sequential lane '+out.name+'\n')
    def run(command,label):
        command=list(map(str,command));r['commands'].append(command)
        a=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=180)
        (out/(label+'.stdout')).write_text(a.stdout);(out/(label+'.stderr')).write_text(a.stderr)
        a.check_returncode();return a.stdout
    try:
        for name in names:
            f=out/'sources'/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes((ROOT/name).read_bytes())
        symbols=run([toolchain/'bin/llvm-nm','--defined-only','--extern-only',library],'independent-sdk-exports')
        exports={line.split()[-1]for line in symbols.splitlines()if line.split()}
        spec=specification.read_text()
        for canonical in ['GetFileInformationByHandleEx','SetFileInformationByHandle']:
            assert canonical in exports and '__imp_'+canonical in exports
            assert canonical+'W' not in exports and '__imp_'+canonical+'W' not in exports
            assert canonical+'(' in spec and canonical+'W(' not in spec
        r['canonicalPresentAndWAliasAbsentInTwoInventories']=True
        sdk=run(['xcrun','--sdk','macosx','--show-sdk-path'],'mac-sdk').strip()
        flags=['-std=c11','-Wall','-Wextra','-Werror','-isysroot',sdk,'-I',ROOT/'jsnow/Windows',
            '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer']
        graphics=[]
        for name in ['PreparedGDI.c','PreparedText.m']:
            obj=out/(Path(name).stem+'.o');graphics.append(obj)
            run(['xcrun','clang',*flags,'-O1','-c',ROOT/'jsnow/Windows'/name,'-o',obj],name+'-build')
        pe=out/'absent-file-export.exe'
        run([toolchain/'bin/x86_64-w64-mingw32-clang','-O1','-nostdlib','-fno-builtin',
            '-Wl,--entry,AbsentFileExportMain','-Wl,--no-insert-timestamp',
            ROOT/'Tests/Fixtures/JsnowAbsentFileExport.c','-lkernel32','-o',pe],'owned-windows-program')
        prepared=out/'prepared';manifest=prepare(pe,decoder,prepared,backend_imports=True,partial=True)
        assert not manifest['unsupportedInstructions']
        units=[prepared/n for n in(manifest['translationUnits']or{'PreparedProgram.c':None})]
        r['ownedInputSHA256']=sha(pe);r['ownedManifestSHA256']=sha(prepared/'manifest.json')
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation']
        for level in ['O1','O3']:
            binary=out/('check-'+level)
            run(['xcrun','clang',*flags,'-'+level,*units,ROOT/'Tests/PreparedAbsentFileExportChecks.c',
                *graphics,*frameworks,'-o',binary],level+'-build')
            check=json.loads(run([binary],level+'-check'))
            assert check['sdkProgramExitedNormally'] and check['exactAbsentNames']==2
            assert check['unsupportedNamesRetained']==7 and check['invalidRequestRejections']==5
            r['checks'].append(dict(optimization=level,**check))
        ios=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'ios-sdk').strip()
        for i,source in enumerate([ROOT/'jsnow/Windows/PreparedPE.c',ROOT/'jsnow/Windows/PreparedWin32.c',*units]):
            run(['xcrun','clang','-std=c11','-O1','-Wall','-Wextra','-Werror',
                '-target','arm64-apple-ios18.0','-isysroot',ios,'-I',ROOT/'jsnow/Windows',
                '-c',source,'-o',out/('arm64-'+str(i)+'.o')],'arm64-'+str(i))
        assert all(sha(ROOT/n)==digest for n,digest in r['sourceSHA256'].items())
        r['arm64CompilationOnly']=True
        r['status']='EXACT_ABSENT_FILE_ALIAS_LOOKUPS_AND_UNIMPLEMENTED_API_REJECTIONS_VERIFIED_NOT_GTA'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2,sort_keys=True)+'\n')
        with lane.open('a')as f:f.write('JSNOW EXACT ABSENT FILE EXPORTS DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k]for k in ['status','checks']}))

if __name__=='__main__':main()
