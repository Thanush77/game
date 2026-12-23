#!/usr/bin/env python3
"""Qualify the reached mapping service with raw NLS and real SDK call paths.

No Windows execution oracle, game frame, phone use or performance claim. The
original executable, memory permissions and prepared-code guards are unchanged.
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
BASE=ROOT/'Reports/local/jsnow-m6-20261108'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_text())
def previous_backend(text):
    text=text.replace('#define JN_CASING_API static\n#include "PreparedCasing.inc"\n#undef JN_CASING_API\n','')
    text=text.replace('    KERNEL_EXPORT(62,IsValidLocaleName),\n    KERNEL_EXPORT(63,LCMapStringEx)\n',
                      '    KERNEL_EXPORT(62,IsValidLocaleName)\n')
    text=text.replace('#include "PreparedMapString.inc"\n','')
    text=text.replace('    if(!strcmp(name,"LCMapStringEx"))return jnm_guest(state,cpu,first,(uint32_t)second,third,(int32_t)(uint32_t)cpu->reg[9]);\n','')
    return text
def export_map(text):
    return {re.search(r'Name: (\w+)',block).group(1):tuple(int(re.search(key+r': (\w+)',block).group(1),0)
        for key in ('Ordinal','RVA'))for block in re.findall(r'Export \{(.*?)\}',text,re.S)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--decoder',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()),'Sole lane occupied'
    prior=read(BASE/'native-entry-sdk-v1/receipt.json')
    assert prior['status']=='SIXTEEN_CURRENT_CORE_SDK_REGRESSIONS_PRECISE_ERRORS_PRESERVED_NOT_GAMEPLAY' and not prior.get('failure')
    archive=BASE/'lcmap-before-v1';old=(archive/'jsnow/Windows/PreparedWin32.c').read_text()
    assert sha(archive/'jsnow/Windows/PreparedWin32.c')==prior['sourceSHA256']['jsnow/Windows/PreparedWin32.c']
    assert previous_backend((ROOT/'jsnow/Windows/PreparedWin32.c').read_text())==old,'Unexpected backend change'
    for n,h in prior['sourceSHA256'].items():
        if n!='jsnow/Windows/PreparedWin32.c':assert sha(ROOT/n)==h,n
    core_path=BASE/'lcmap-core-v2/receipt.json';core=read(core_path)
    assert core['status']=='PINNED_NLS_CASING_MATCHES_INDEPENDENT_RAW_TRIE_NOT_WINDOWS_OR_GAMEPLAY' and not core.get('failure')
    for n,h in core['sourceSHA256'].items():assert sha(ROOT/n)==h,n
    decoder=a.decoder.resolve();locale=read(BASE/'valid-locale-v1/receipt.json');assert sha(decoder)==locale['decoderSHA256']
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    additions=['Scripts/check_jsnow_map_string.py','Scripts/build_jsnow_casing_data.py','Scripts/inspect_jsnow_casing_data.py',
        'Tests/JsnowCasingDataChecks.py','Tests/Fixtures/JsnowMapString.c','Tests/PreparedMapStringChecks.c',
        'jsnow/Windows/PreparedCasing.h','jsnow/Windows/PreparedCasing.inc','jsnow/Windows/PreparedCasingData.inc',
        'jsnow/Windows/PreparedMapString.inc','ThirdParty/licenses/jsnow-casing/NOTICE.md']
    names=set(prior['sourceSHA256'])|set(additions)
    proof={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
        'sourceSHA256':{n:sha(ROOT/n)for n in sorted(names)},'commands':[],'checks':[],'regressions':[],
        'previousSDKReceiptSHA256':sha(BASE/'native-entry-sdk-v1/receipt.json'),'rawCoreReceiptSHA256':sha(core_path),
        'fourBackendAdditionsVerified':True,'preChangeBackendSHA256':sha(archive/'jsnow/Windows/PreparedWin32.c'),
        'decoderSHA256':sha(decoder),'nativeWindowsOracleExecuted':False,'gameExecuted':False,'phoneUsed':False,
        'gameplayQualified':False,'phone10PercentQualified':False,'fps120Qualified':False,'fiveHourHeatQualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW MAP STRING SDK sole sequential clang ASan UBSan lane '+out.name+'\n')
    def run(command,label,timeout=300):
        command=list(map(str,command));proof['commands'].append(command)
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:
            subprocess.run(command,cwd=ROOT,stdout=stdout,stderr=stderr,timeout=timeout,check=True)
        return(out/(label+'.stdout')).read_text()
    try:
        for n in names:
            target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/n).read_bytes())
        run([sys.executable,ROOT/'Tests/JsnowCasingDataChecks.py'],'data-rejections')
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        exe=out/'map-string.exe'
        run([cc,'-O0','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,MapStringMain',
            '-Wl,--subsystem,console','-Wl,--no-insert-timestamp',out/'sources/Tests/Fixtures/JsnowMapString.c','-lkernel32','-o',exe],'sdk-fixture')
        symbols={}
        for line in run([cc.parent/'llvm-nm','-n',exe],'symbols').splitlines():
            words=line.split()
            if len(words)==3 and words[2].startswith('Map'):symbols[words[2]]=int(words[0],16)
        defines=['-D'+re.sub(r'(?<!^)(?=[A-Z])','_',name).upper()+'='+hex(value)for name,value in symbols.items()]
        prepared=out/'prepared';manifest=prepare(exe,decoder,prepared,backend_imports=True,partial=True)
        assert not manifest['unsupportedInstructions'],manifest['unsupportedInstructions']
        proof['fixtureSHA256']=sha(exe);proof['manifestSHA256']=sha(prepared/'manifest.json')
        units=[prepared/n for n in manifest['translationUnits']]or[prepared/'PreparedProgram.c']
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined',
            '-fno-omit-frame-pointer','-I',out/'sources/jsnow/Windows','-I',out]
        graphics=[]
        for n in ['PreparedGDI.c','PreparedText.m']:
            obj=out/(Path(n).stem+'.o');run(['xcrun','clang',*flags,'-O1','-c',out/'sources/jsnow/Windows'/n,'-o',obj],n+'-build');graphics.append(obj)
        old_exports=export_map(run([cc.parent/'llvm-readobj','--coff-exports',BASE/'valid-locale-v1/kernel32-O1.dll'],'old-exports'))
        for level in ['O1','O3']:
            binary=out/('map-'+level);module=out/('kernel32-'+level+'.dll')
            run(['xcrun','clang',*flags,'-'+level,*defines,*units,out/'sources/Tests/PreparedMapStringChecks.c',
                *graphics,'-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-o',binary],level+'-build')
            result=json.loads(run([binary,module],level+'-run'))
            current=export_map(run([cc.parent/'llvm-readobj','--coff-exports',module],level+'-exports'))
            assert len(old_exports)==63 and len(current)==64 and current['LCMapStringEx']==(64,0x13f0)
            assert all(current[n]==value for n,value in old_exports.items())
            proof['checks'].append({'optimization':level,'prior63ExportsStable':True,**result})
        # Rebuild the directly shared selector and locale callers with this
        # backend. Unchanged native-entry/core guards retain their prior proofs.
        regression_names={'PreparedComparisonChecks.c','PreparedUserLocaleNameChecks.c','PreparedValidLocaleNameChecks.c'}
        commands=[c for c in prior['commands']if '-o'in c and '-O1'in c and
            any(any(arg.endswith('/Tests/'+n)for arg in c)for n in regression_names)]
        assert len(commands)==3
        for i,command in enumerate(commands):
            command=list(command);binary=out/('regression-'+str(i));command[command.index('-o')+1]=str(binary)
            for j,arg in enumerate(command):
                if arg.startswith(str(BASE/'native-entry-sdk-v1/sources')+'/'):
                    command[j]=str(out/'sources'/Path(arg).relative_to(BASE/'native-entry-sdk-v1/sources'))
                if Path(arg).name in ('PreparedGDI.o','PreparedText.o'):command[j]=str(out/Path(arg).name)
            run(command,'regression-'+str(i)+'-build')
            result=json.loads(run([binary,out/('regression-'+str(i)+'.dll')],'regression-'+str(i)+'-run'))
            proof['regressions'].append(result)
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'ios-sdk').strip();objects=[]
        for i,source in enumerate([out/'sources/jsnow/Windows/PreparedPE.c',out/'sources/jsnow/Windows/PreparedWin32.c',*units]):
            obj=out/('arm64-'+str(i)+'.o');run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror',
                '-target','arm64-apple-ios18.0','-isysroot',sdk,'-I',out/'sources/jsnow/Windows','-c',source,'-o',obj],'arm64-'+str(i));objects.append(obj)
        archive=out/'libJsnowMapString-arm64.a';run(['xcrun','libtool','-static','-o',archive,*objects],'ios-archive')
        proof['arm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'ios-archive-info').strip()
        assert all(sha(ROOT/n)==h for n,h in proof['sourceSHA256'].items())
        proof['status']='PINNED_CASE_MAPPING_SDK_AND_REJECTIONS_VERIFIED_NOT_WINDOWS_OR_GAMEPLAY'
    except BaseException as e:proof['failure']=type(e).__name__+': '+str(e);raise
    finally:
        proof['finishedUTC']=datetime.now(timezone.utc).isoformat()
        proof['artifactsSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p!=out/'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW MAP STRING SDK DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'sdkBuilds':len(proof['checks']),'regressions':len(proof['regressions'])}))


if __name__=='__main__':main()
