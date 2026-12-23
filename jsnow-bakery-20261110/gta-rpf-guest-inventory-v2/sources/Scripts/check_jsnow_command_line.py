#!/usr/bin/env python3
"""Qualify the reached owner-selected ASCII launch-line API, not GTA gameplay."""
import argparse
from datetime import datetime,timezone
import difflib
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare

def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.relative_to(ROOT/'Reports/local')
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    prior=BASE/'gta-local-file-type-startup-v1';old=read(prior/'receipt.json')
    analysis_path=BASE/'file-type-transition-v1.json';analysis=read(analysis_path)
    assert analysis['status']=='SEALED_LOCAL_GTA_FILE_TYPE_BOUNDARY_PASSED_NOT_GAMEPLAY'
    assert analysis['rawCaptureReceiptSHA256']==sha(prior/'receipt.json') and analysis['nextMissingFunction']=='GetCommandLineA'
    assert old['failure']=="KeyError: 'finishedUTC'" and not analysis['rawReceiptAndOutputModified']
    assert read(prior/'reentry.stdout')==old['result']
    for name,digest in old['artifactSHA256'].items():assert sha(prior/name)==digest,name
    before=BASE/'command-line-before-v1';frozen=read(before/'manifest.json');changed=set(frozen['filesSHA256'])
    assert changed=={'jsnow/Windows/PreparedWin32.c','jsnow/Windows/PreparedWin32.h'}
    assert frozen['rawStartupReceiptSHA256']==sha(prior/'receipt.json') and frozen['verifiedAnalysisSHA256']==sha(analysis_path)
    reporting={'Scripts/run_jsnow_file_type_startup.py'}
    # This post-run fix is only timestamp ordering. Retain the exact executed
    # script and admit precisely that reviewed non-runtime delta.
    old_script=(prior/'sources/Scripts/run_jsnow_file_type_startup.py').read_text()
    addition="            # The clock checker needs a real upper observation bound before\n            # analysis. The final receipt timestamp is refreshed in finally.\n            report['finishedUTC']=datetime.now(timezone.utc).isoformat()\n"
    assert old_script.replace("            report['clockAndLookupArithmetic']=",addition+"            report['clockAndLookupArithmetic']=",1)==(ROOT/'Scripts/run_jsnow_file_type_startup.py').read_text()
    for name,digest in old['sourceSHA256'].items():
        assert sha(prior/'sources'/name)==digest,name
        if name in changed:assert sha(before/name)==digest==frozen['filesSHA256'][name]
        elif name not in reporting:assert sha(ROOT/name)==digest,name
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v11/decode-pe'
    out.mkdir(parents=True,exist_ok=False)
    names=set(old['sourceSHA256'])|{'Scripts/check_jsnow_command_line.py','Tests/Fixtures/JsnowCommandLine.c',
        'Tests/PreparedCommandLineChecks.c','Scripts/analyze_jsnow_file_type_startup.py'}
    report=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        rawStartupReceiptSHA256=sha(prior/'receipt.json'),verifiedPriorAnalysisSHA256=sha(analysis_path),
        beforeManifestSHA256=sha(before/'manifest.json'),intentionalChangedRuntimeSources=sorted(changed),
        reportingOnlyChangedSources=sorted(reporting),sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},
        commands=[],checks=[],regressions=[],phoneUsed=False,gameExecuted=False,gameplayQualified=False,
        commandLineProfile='Explicit owner snapshot, ASCII1023 bytes, raw quoting/arguments retained, no guessed default',
        references=['https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-getcommandlinea'])
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as stream:stream.write('\nJSNOW COMMAND LINE sole sequential build lane '+out.name+'\n')
    def run(command,label):
        command=list(map(str,command));report['commands'].append(command)
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:
            subprocess.run(command,cwd=ROOT,stdout=stdout,stderr=stderr,check=True,timeout=300)
        return(out/(label+'.stdout')).read_text()
    try:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        (out/'intentional.patch').write_text(''.join(''.join(difflib.unified_diff((before/n).read_text().splitlines(True),
            (ROOT/n).read_text().splitlines(True),fromfile='before/'+n,tofile='current/'+n))for n in sorted(changed)))
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        fixture=out/'command-line.exe'
        run([cc,'-O0','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,CmdMain',
            '-Wl,--subsystem,console','-Wl,--no-insert-timestamp',out/'sources/Tests/Fixtures/JsnowCommandLine.c','-lkernel32','-o',fixture],'sdk-fixture')
        symbols={}
        for line in run([cc.parent/'llvm-nm','-n',fixture],'symbols').splitlines():
            fields=line.split()
            if len(fields)==3 and fields[2].startswith('Cmd'):symbols[fields[2]]=int(fields[0],16)
        defines=['-D'+re.sub(r'(?<!^)(?=[A-Z])','_',name).upper()+'='+hex(value)for name,value in symbols.items()]
        manifest=prepare(fixture,decoder,out/'prepared',backend_imports=True,partial=True)
        assert not manifest['unsupportedInstructions'],manifest['unsupportedInstructions']
        report['fixtureSHA256']=sha(fixture);report['fixtureManifestSHA256']=sha(out/'prepared/manifest.json')
        units=[out/'prepared'/n for n in manifest['translationUnits']]or[out/'prepared/PreparedProgram.c']
        previous_checks=BASE/'file-type-v3';prior_qualification=read(previous_checks/'receipt.json')
        for n,h in prior_qualification['artifactSHA256'].items():assert sha(previous_checks/n)==h,n
        old_manifest=read(previous_checks/'prepared/manifest.json')
        old_units=[previous_checks/'prepared'/n for n in old_manifest['translationUnits']]or[previous_checks/'prepared/PreparedProgram.c']
        old_command=next(c for c in prior_qualification['commands']if '-o'in c and c[c.index('-o')+1]==str(previous_checks/'O1'))
        old_defines=[v for v in old_command if v.startswith('-DFILE_TYPE_')]
        flags=['-std=c11','-Wall','-Wextra','-Werror','-I',out/'sources/jsnow/Windows']
        graphics=[out/'sources/jsnow/Windows/PreparedGDI.c',out/'sources/jsnow/Windows/PreparedText.m']
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        for level in ['O1','O3']:
            sanitized=['-'+level,'-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer']
            binary=out/level
            run(['xcrun','clang',*flags,*sanitized,*defines,*units,out/'sources/Tests/PreparedCommandLineChecks.c',*graphics,*frameworks,'-o',binary],level+'-build')
            actual=json.loads(run([binary],level+'-run'))
            assert actual['sdkCases']==6 and actual['directAndRejectionCases']==5 and actual['configurationCases']==11,actual
            report['checks'].append(dict(optimization=level,**actual))
            binary=out/('file-type-'+level)
            run(['xcrun','clang',*flags,*sanitized,*old_defines,*old_units,out/'sources/Tests/PreparedFileTypeChecks.c',*graphics,*frameworks,'-o',binary],'file-type-'+level+'-build')
            actual=json.loads(run([binary],'file-type-'+level+'-run'))
            assert actual==read(previous_checks/(level+'-run.stdout'))
            report['regressions'].append(dict(optimization=level,fileTypeChecks=actual))
        # Core sources are unchanged; retain and run their sealed guard binary.
        guards=previous_checks/'memory-O3';assert sha(guards)==prior_qualification['artifactSHA256']['memory-O3']
        actual=json.loads(run([guards],'core-guards'));assert actual==old['optimizedGuardChecks'];report['coreGuards']=actual
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();objects=[]
        for index,source in enumerate([out/'sources/jsnow/Windows/PreparedPE.c',out/'sources/jsnow/Windows/PreparedWin32.c',*units]):
            obj=out/('arm64-'+str(index)+'.o')
            run(['xcrun','clang',*flags,'-O2','-target','arm64-apple-ios18.0','-isysroot',sdk,'-c',source,'-o',obj],'arm64-'+str(index));objects.append(obj)
        archive=out/'libJsnowCommandLine-arm64.a';run(['xcrun','libtool','-static','-o',archive,*objects],'arm64-archive')
        report['partialArm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'arm64-info').strip()
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['status']='OWNER_SELECTED_RAW_ASCII_COMMAND_LINE_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as stream:stream.write('JSNOW COMMAND LINE DONE '+report['status']+' lane released\n')
    print(report['status'])

if __name__=='__main__':main()
