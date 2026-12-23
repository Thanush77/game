#!/usr/bin/env python3
"""Qualify actual SDK locale validation against the pinned supported-name pack.

No live Windows oracle, GTA gameplay, Telegram or iPhone measurement is implied.
Original executable/assets, permissions and native code guards are unchanged.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
PRIOR=ROOT/'Reports/local/jsnow-m6-20261107/user-locale-name-v6'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_text())
def exports(text):
    return {re.search(r'Name: (\w+)',block).group(1):tuple(int(re.search(key+r': (\w+)',block).group(1),0)
        for key in ('Ordinal','RVA')) for block in re.findall(r'Export \{(.*?)\}',text,re.S)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--decoder',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):
        raise SystemExit('Build/execution lane occupied')
    previous=read(PRIOR/'receipt.json')
    assert previous['status']=='REAL_SDK_USER_DEFAULT_CANONICAL_LOCALE_NAME_VERIFIED_NOT_WINDOWS_OR_GTA_QUALIFICATION'
    assert not previous.get('failure')
    before=ROOT/'Reports/local/jsnow-m6-20261108/valid-locale-before-v2'
    before_hash=read(before/'manifest.json')['filesSHA256']['jsnow/Windows/PreparedWin32.c']
    assert sha(before/'jsnow/Windows/PreparedWin32.c')==before_hash==previous['sourceSHA256']['jsnow/Windows/PreparedWin32.c']
    for name,digest in previous['sourceSHA256'].items():
        if name!='jsnow/Windows/PreparedWin32.c':assert sha(ROOT/name)==digest,name
    backend=(ROOT/'jsnow/Windows/PreparedWin32.c').read_text()
    reversed_backend=backend.replace('    KERNEL_EXPORT(61,GetUserDefaultLocaleName),\n    KERNEL_EXPORT(62,IsValidLocaleName)\n',
        '    KERNEL_EXPORT(61,GetUserDefaultLocaleName)\n')
    reversed_backend=reversed_backend.replace('#include "PreparedValidLocaleName.inc"\n','')
    reversed_backend=reversed_backend.replace('    if(!strcmp(name,"IsValidLocaleName"))return jnvl_valid(cpu,first);\n','')
    assert reversed_backend==(before/'jsnow/Windows/PreparedWin32.c').read_text(),'Unexpected backend delta'
    decoder=args.decoder.resolve();assert sha(decoder)==previous['decoderSHA256']
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(previous['sourceSHA256'])|{str(Path(__file__).relative_to(ROOT)),
        'Tests/Fixtures/JsnowValidLocaleName.c','Tests/PreparedValidLocaleNameChecks.c','jsnow/Windows/PreparedValidLocaleName.inc',
        'Scripts/inspect_jsnow_datetime_data.py','ThirdParty/licenses/jsnow-date/NOTICE.md'}
    proof={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
        'sourceSHA256':{n:sha(ROOT/n) for n in sorted(names)},'commands':[],'checks':[],'legacyRegressions':[],
        'previousQualificationSHA256':sha(PRIOR/'receipt.json'),'preChangeBackendSHA256':before_hash,
        'decoderSHA256':sha(decoder),'threeEditBackendDeltaVerified':True,
        'windowsOracleExecuted':False,'gameExecuted':False,'phoneUsed':False,'liveTelegram':False,
        'gameplayQualified':False,'phone10PercentQualified':False,'fps120Qualified':False,'fiveHourHeatQualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as log:log.write('\nJSNOW VALID LOCALE sole sequential C qualification '+out.name+'\n')
    def run(command,label,timeout=300):
        command=list(map(str,command));proof['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as stdout,(out/(label+'.stderr')).open('w') as stderr:
            subprocess.run(command,cwd=ROOT,stdout=stdout,stderr=stderr,timeout=timeout,check=True)
        return (out/(label+'.stdout')).read_text()
    try:
        for name in sorted(names):
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        run([sys.executable,ROOT/'Scripts/inspect_jsnow_datetime_data.py','--output',out/'raw-nls-inventory.json'],'raw-nls')
        inventory=read(out/'raw-nls-inventory.json')
        assert inventory['nameIndexEntries']==1127
        for name,digest in inventory['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
        oracle=['/* Raw pinned-name inventory, independent of generated runtime lookup. */',
            'static const char *const valid_locale_oracle[] = {']
        oracle += ['    '+json.dumps(row['name'])+',' for row in inventory['nameToRow']]
        (out/'ValidLocaleOracle.h').write_text('\n'.join(oracle+['};','']))
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        exe=out/'valid-locale-name.exe'
        run([cc,'-O0','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,ValidNameMain',
            '-Wl,--subsystem,console','-Wl,--no-insert-timestamp',out/'sources/Tests/Fixtures/JsnowValidLocaleName.c','-lkernel32','-o',exe],'windows-fixture')
        symbols={}
        for line in run([cc.parent/'llvm-nm','-n',exe],'symbols').splitlines():
            words=line.split()
            if len(words)==3 and words[2].startswith('ValidName'):symbols[words[2]]=int(words[0],16)
        defines=['-D'+re.sub(r'(?<!^)(?=[A-Z])','_',name).upper()+'='+hex(value) for name,value in symbols.items()]
        prepared=out/'prepared';manifest=prepare(exe,decoder,prepared,backend_imports=True,partial=True)
        assert not manifest['unsupportedInstructions'],manifest['unsupportedInstructions']
        proof['inputSHA256']=sha(exe);proof['manifestSHA256']=sha(prepared/'manifest.json')
        units=[prepared/name for name in manifest['translationUnits']] or [prepared/'PreparedProgram.c']
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined',
            '-fno-omit-frame-pointer','-I',out/'sources/jsnow/Windows','-I',out]
        graphics=[]
        for name in ('PreparedGDI.c','PreparedText.m'):
            obj=out/(Path(name).stem+'.o')
            run(['xcrun','clang',*flags,'-O1','-c',out/'sources/jsnow/Windows'/name,'-o',obj],name+'-build');graphics.append(obj)
        old_exports=exports(run([cc.parent/'llvm-readobj','--coff-exports',PRIOR/'kernel32-O1.dll'],'old-exports'))
        for level in ('O1','O3'):
            binary=out/('valid-name-'+level);module=out/('kernel32-'+level+'.dll')
            run(['xcrun','clang',*flags,'-'+level,*defines,*units,out/'sources/Tests/PreparedValidLocaleNameChecks.c',
                *graphics,'-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-o',binary],level+'-build')
            result=json.loads(run([binary,module],level+'-run'))
            assert result['rawNLSNames']==1127 and result['sdkImportedAndResolvedCases']==6806 and result['accessRejectedCases']==8
            current=exports(run([cc.parent/'llvm-readobj','--coff-exports',module],level+'-exports'))
            assert len(old_exports)==62 and len(current)==63 and current['IsValidLocaleName']==(63,0x13e0)
            assert all(current[name]==value for name,value in old_exports.items())
            proof['checks'].append({'optimization':level,'prior62ExportsStable':True,**result})
        fixture_names=('PreparedUserLocaleNameChecks.c','PreparedTimeAdapterChecks.c','PreparedLocaleInfoChecks.c',
            'PreparedDateAdapterChecks.c','PreparedComparisonChecks.c','PreparedLocaleChecks.c','PreparedSemaphorePEChecks.c')
        commands=[command for command in previous['commands'] if '-o' in command and
            any(any(arg.endswith('/Tests/'+name) for arg in command) for name in fixture_names)]
        assert len(commands)==14,len(commands)
        for i,command in enumerate(commands):
            command=list(command);binary=out/('legacy-'+str(i));command[command.index('-o')+1]=str(binary)
            for j,arg in enumerate(command):
                if arg.startswith(str(ROOT)+'/Tests/') or arg.startswith(str(ROOT)+'/jsnow/'):
                    command[j]=str(out/'sources'/Path(arg).relative_to(ROOT))
                if Path(arg).name in ('PreparedGDI.o','PreparedText.o'):command[j]=str(out/Path(arg).name)
            run(command,'legacy-'+str(i)+'-build')
            name=next(name for name in fixture_names if any(arg.endswith('/Tests/'+name) for arg in command))
            invocation=[binary] if name=='PreparedSemaphorePEChecks.c' else [binary,out/('legacy-module-'+str(i)+'.dll')]
            result=json.loads(run(invocation,'legacy-'+str(i)+'-run'))
            proof['legacyRegressions'].append({'fixture':name,'currentBackendRecompiled':True,'result':result})
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();objects=[]
        for i,source in enumerate([out/'sources/jsnow/Windows/PreparedPE.c',out/'sources/jsnow/Windows/PreparedWin32.c',*units]):
            obj=out/('arm64-'+str(i)+'.o')
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
                '-isysroot',sdk,'-I',out/'sources/jsnow/Windows','-c',source,'-o',obj],'arm64-'+str(i));objects.append(obj)
        archive=out/'libJsnowValidLocaleName-arm64.a'
        run(['xcrun','libtool','-static','-o',archive,*objects],'arm64-archive')
        proof['arm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'arm64-info').strip()
        assert all(sha(ROOT/name)==digest for name,digest in proof['sourceSHA256'].items())
        proof['status']='PINNED_SUPPORTED_LOCALE_VALIDATION_SDK_AND_REJECTIONS_VERIFIED_NOT_GAMEPLAY'
    except BaseException as error:
        proof['failure']=type(error).__name__+': '+str(error);raise
    finally:
        proof['finishedUTC']=datetime.now(timezone.utc).isoformat()
        proof['artifactsSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a') as log:log.write('JSNOW VALID LOCALE DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'sdkBuilds':len(proof['checks']),'regressions':len(proof['legacyRegressions'])}))


if __name__=='__main__':main()
