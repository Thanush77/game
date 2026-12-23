#!/usr/bin/env python3
"""Qualify the reached virtual-output GetFileType implementation, not GTA gameplay."""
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
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.relative_to(ROOT/'Reports/local')
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    prior=BASE/'gta-compact-inner-allocation-startup-v1';old=read(prior/'receipt.json')
    before=BASE/'file-type-before-v1';frozen=read(before/'manifest.json')
    assert frozen['previousStartupReceiptSHA256']==sha(prior/'receipt.json')
    changed=set(frozen['filesSHA256'])
    assert changed=={'jsnow/Windows/PreparedAddressSpace.h','jsnow/Windows/PreparedPE.c','jsnow/Windows/PreparedWin32.c'}
    for name,digest in old['sourceSHA256'].items():
        assert sha(before/name if name in changed else ROOT/name)==digest,name
    # The core change is exactly constant sharing, not changed IO/guard behavior.
    original=(before/'jsnow/Windows/PreparedPE.c').read_text()
    assert original.replace('#define STDOUT_CAPABILITY UINT64_C(0xfedc0001)',
        '#define STDOUT_CAPABILITY JN_PREPARED_STDOUT_CAPABILITY')==(ROOT/'jsnow/Windows/PreparedPE.c').read_text()
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v11/decode-pe'
    out.mkdir(parents=True,exist_ok=False)
    names=set(old['sourceSHA256'])|{'Scripts/check_jsnow_file_type.py','Tests/PreparedFileTypeChecks.c','Tests/Fixtures/JsnowFileType.c'}
    report=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        previousStartupReceiptSHA256=sha(prior/'receipt.json'),beforeManifestSHA256=sha(before/'manifest.json'),
        intentionalChangedSources=sorted(changed),sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},
        commands=[],checks=[],regressions=[],phoneUsed=False,gameExecuted=False,gameplayQualified=False,
        references=['https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfiletype',
                    'https://learn.microsoft.com/en-us/windows/console/getstdhandle'])
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as stream:stream.write('\nJSNOW FILE TYPE sole sequential build lane '+out.name+'\n')
    def run(command,label):
        command=list(map(str,command));report['commands'].append(command)
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:
            subprocess.run(command,cwd=ROOT,stdout=stdout,stderr=stderr,check=True,timeout=300)
        return(out/(label+'.stdout')).read_text()
    try:
        for name in names:
            destination=out/'sources'/name;destination.parent.mkdir(parents=True,exist_ok=True)
            destination.write_bytes((ROOT/name).read_bytes())
        patch=''.join(''.join(difflib.unified_diff((before/n).read_text().splitlines(True),(ROOT/n).read_text().splitlines(True),fromfile='before/'+n,tofile='current/'+n))for n in sorted(changed))
        (out/'intentional.patch').write_text(patch)
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        fixture=out/'file-type.exe'
        run([cc,'-O0','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,FileTypeMain',
             '-Wl,--subsystem,console','-Wl,--no-insert-timestamp',out/'sources/Tests/Fixtures/JsnowFileType.c','-lkernel32','-o',fixture],'sdk-fixture')
        symbols={}
        for line in run([cc.parent/'llvm-nm','-n',fixture],'symbols').splitlines():
            value=line.split()
            if len(value)==3 and value[2].startswith('FileType'):symbols[value[2]]=int(value[0],16)
        defines=['-D'+re.sub(r'(?<!^)(?=[A-Z])','_',name).upper()+'='+hex(value)for name,value in symbols.items()]
        manifest=prepare(fixture,decoder,out/'prepared',backend_imports=True,partial=True)
        assert not manifest['unsupportedInstructions'],manifest['unsupportedInstructions']
        report['fixtureSHA256']=sha(fixture);report['fixtureManifestSHA256']=sha(out/'prepared/manifest.json')
        units=[out/'prepared'/name for name in manifest['translationUnits']]or[out/'prepared/PreparedProgram.c']
        # Historical cached graphics objects were pruned. Compile the sealed
        # unchanged production sources with this check's sanitizer flags.
        graphics=[out/'sources/jsnow/Windows/PreparedGDI.c',out/'sources/jsnow/Windows/PreparedText.m']
        assert all(sha(f)==old['sourceSHA256'][str(f.relative_to(out/'sources'))]for f in graphics)
        report['compiledGraphicsSourceSHA256']={str(f.relative_to(out/'sources')):sha(f)for f in graphics}
        flags=['-std=c11','-Wall','-Wextra','-Werror','-I',out/'sources/jsnow/Windows']
        for level in ['O1','O3']:
            sanitized=['-'+level,'-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer']
            binary=out/level
            run(['xcrun','clang',*flags,*sanitized,*defines,*units,out/'sources/Tests/PreparedFileTypeChecks.c',*graphics,
                 '-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread','-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'))
            assert result['sdkCases']==8 and result['directAndRejectionCases']==12
            report['checks'].append(dict(optimization=level,**result))
            guards=out/('memory-'+level)
            run(['xcrun','clang',*flags,*sanitized,out/'sources/Tests/PreparedMemoryProtectionChecks.c',out/'sources/jsnow/Windows/PreparedPE.c','-o',guards],'memory-'+level+'-build')
            actual=json.loads(run([guards],'memory-'+level+'-run'));assert actual==old['optimizedGuardChecks']
            report['regressions'].append(dict(optimization=level,guardChecks=actual))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();objects=[]
        for i,source in enumerate([out/'sources/jsnow/Windows/PreparedPE.c',out/'sources/jsnow/Windows/PreparedWin32.c',*units]):
            obj=out/('arm64-'+str(i)+'.o')
            run(['xcrun','clang',*flags,'-O2','-target','arm64-apple-ios18.0','-isysroot',sdk,'-c',source,'-o',obj],'arm64-'+str(i))
            objects.append(obj)
        archive=out/'libJsnowFileType-arm64.a';run(['xcrun','libtool','-static','-o',archive,*objects],'arm64-archive')
        report['partialArm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'arm64-info').strip()
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['status']='KNOWN_OUTPUT_CHARACTER_TYPE_AND_INVALID_HANDLE_ERRORS_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as stream:stream.write('JSNOW FILE TYPE DONE '+report['status']+' lane released\n')
    print(report['status'])

if __name__=='__main__':main()
