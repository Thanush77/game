#!/usr/bin/env python3
"""Qualify explicit unpackaged-process queries; no host identity is inferred."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from check_jsnow_map_string import export_map
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-m6-20261108'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def prior_backend(text):
    text=text.replace('    KERNEL_EXPORT(63,LCMapStringEx),\n    KERNEL_EXPORT(64,GetCurrentPackageId)\n','    KERNEL_EXPORT(63,LCMapStringEx)\n')
    text=text.replace('    int unpacked_process_configured;\n','').replace('#include "PreparedPackageIdentity.inc"\n','')
    return text.replace('    if(!strcmp(name,"GetCurrentPackageId"))return jnpi_query(state,cpu,first,second);\n','')
def prior_header(text):
    return re.sub(r'/\* Trusted owner declares a genuinely unpackaged virtual Windows process before\n.*?int jn_prepared_win32_configure_unpacked_process\(JNPreparedWin32 \*\);\n','',text,flags=re.S)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--decoder',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    previous=BASE/'lcmap-sdk-v1';old=read(previous/'receipt.json')
    assert old['status']=='PINNED_CASE_MAPPING_SDK_AND_REJECTIONS_VERIFIED_NOT_WINDOWS_OR_GAMEPLAY' and not old.get('failure')
    for n,h in old['artifactsSHA256'].items():assert sha(previous/n)==h,n
    backend='jsnow/Windows/PreparedWin32.c';header='jsnow/Windows/PreparedWin32.h'
    assert prior_backend((ROOT/backend).read_text())==(previous/'sources'/backend).read_text()
    assert prior_header((ROOT/header).read_text())==(previous/'sources'/header).read_text()
    for n,h in old['sourceSHA256'].items():
        if n not in [backend,header]:assert sha(ROOT/n)==h,n
    decoder=a.decoder.resolve();assert sha(decoder)==old['decoderSHA256']
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    additions=['Scripts/check_jsnow_package_identity.py','Tests/Fixtures/JsnowPackageIdentity.c',
        'Tests/PreparedPackageIdentityChecks.c','jsnow/Windows/PreparedPackageIdentity.inc']
    names=set(old['sourceSHA256'])|set(additions)
    r={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'sourceSHA256':{n:sha(ROOT/n)for n in sorted(names)},
        'commands':[],'checks':[],'previousSDKReceiptSHA256':sha(previous/'receipt.json'),'decoderSHA256':sha(decoder),
        'exactBackendHeaderAdditionsVerified':True,'hostPackageIdentityInferred':False,'gameExecuted':False,'phoneUsed':False,
        'gameplayQualified':False,'phone10PercentQualified':False,'fps120Qualified':False,'fiveHourHeatQualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW PACKAGE ID SDK sole sequential clang lane '+out.name+'\n')
    def run(cmd,label):
        cmd=list(map(str,cmd));r['commands'].append(cmd)
        with(out/(label+'.stdout')).open('w')as o,(out/(label+'.stderr')).open('w')as e:subprocess.run(cmd,stdout=o,stderr=e,cwd=ROOT,timeout=300,check=True)
        return(out/(label+'.stdout')).read_text()
    try:
        for n in names:
            target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/n).read_bytes())
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang';exe=out/'package.exe'
        run([cc,'-O0','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,PackageMain','-Wl,--subsystem,console',
            '-Wl,--no-insert-timestamp',out/'sources/Tests/Fixtures/JsnowPackageIdentity.c','-lkernel32','-o',exe],'sdk-fixture')
        symbols={}
        for line in run([cc.parent/'llvm-nm','-n',exe],'symbols').splitlines():
            v=line.split()
            if len(v)==3 and v[2].startswith('Package'):symbols[v[2]]=int(v[0],16)
        defines=['-D'+re.sub(r'(?<!^)(?=[A-Z])','_',n).upper()+'='+hex(v)for n,v in symbols.items()]
        prepared=out/'prepared';manifest=prepare(exe,decoder,prepared,backend_imports=True,partial=True)
        assert not manifest['unsupportedInstructions'];units=[prepared/n for n in manifest['translationUnits']]or[prepared/'PreparedProgram.c']
        r['fixtureSHA256']=sha(exe);r['manifestSHA256']=sha(prepared/'manifest.json')
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined',
            '-fno-omit-frame-pointer','-I',out/'sources/jsnow/Windows','-I',out]
        graphics=[previous/'PreparedGDI.o',previous/'PreparedText.o'];r['unchangedNativeGraphicsObjectSHA256']={str(p):sha(p)for p in graphics}
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation']
        old_exports=export_map((previous/'O1-exports.stdout').read_text())
        for level in ['O1','O3']:
            binary=out/level;module=out/('kernel32-'+level+'.dll')
            run(['xcrun','clang',*flags,'-'+level,*defines,*units,out/'sources/Tests/PreparedPackageIdentityChecks.c',*graphics,*frameworks,'-o',binary],level+'-build')
            result=json.loads(run([binary,module],level+'-run'));assert result['sdkImportedAndResolvedCases']==24 and result['errorNotSuccess']==15700
            exports=export_map(run([cc.parent/'llvm-readobj','--coff-exports',module],level+'-exports'))
            assert len(exports)==65 and exports['GetCurrentPackageId']==(65,0x1400) and all(exports[n]==v for n,v in old_exports.items())
            r['checks'].append({'optimization':level,'prior64ExportsStable':True,**result})
        # The directly shared dispatch/export change must retain actual nine-
        # argument mapping behavior, not just standalone package-query results.
        command=next(c for c in old['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='map-O1')
        command=list(command)
        for i,arg in enumerate(command):
            if arg.startswith(str(previous/'sources')+'/'):command[i]=str(out/'sources'/Path(arg).relative_to(previous/'sources'))
        binary=out/'map-regression';command[command.index('-o')+1]=str(binary);run(command,'map-regression-build')
        result=json.loads(run([binary,out/'map-regression.dll'],'map-regression-run'))
        assert result=={k:v for k,v in old['checks'][0].items()if k not in ['optimization','prior63ExportsStable']}
        assert result['explicitRejectedCases']==49 and result['directAdapterStackCases']==6;r['mappingRegression']=result
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();objects=[]
        for i,source in enumerate([out/'sources/jsnow/Windows/PreparedPE.c',out/'sources/jsnow/Windows/PreparedWin32.c',*units]):
            obj=out/('arm64-'+str(i)+'.o');run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
                '-isysroot',sdk,'-I',out/'sources/jsnow/Windows','-c',source,'-o',obj],'arm64-'+str(i));objects.append(obj)
        archive=out/'libJsnowPackageQuery-arm64.a';run(['xcrun','libtool','-static','-o',archive,*objects],'arm64-archive')
        r['arm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'arm64-info').strip()
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items());r['status']='EXPLICIT_UNPACKAGED_QUERY_SDK_AND_REJECTIONS_VERIFIED_NOT_GAMEPLAY'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat();r['artifactsSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p!=out/'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW PACKAGE ID SDK DONE '+r['status']+' lane released\n')
    print(json.dumps({'status':r['status'],'sdkBuilds':len(r['checks'])}))
if __name__=='__main__':main()
