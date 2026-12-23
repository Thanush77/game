#!/usr/bin/env python3
"""Qualify the reached single-processor critical-section initializer."""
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
from check_jsnow_map_string import export_map
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--decoder',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    previous=BASE/'package-sdk-v1';old=read(previous/'receipt.json');assert old['status']=='EXPLICIT_UNPACKAGED_QUERY_SDK_AND_REJECTIONS_VERIFIED_NOT_GAMEPLAY' and not old.get('failure')
    allowed={'jsnow/Windows/PreparedWin32.c','jsnow/Windows/PreparedWin32.h','Tests/PreparedStartupObserver.c'}
    before=BASE/'spin-before-v1';frozen=read(before/'manifest.json')['filesSHA256']
    for n,h in old['sourceSHA256'].items():
        if n in allowed:assert sha(before/n)==h==frozen[n]
        else:assert sha(ROOT/n)==h,n
    for n,h in old['artifactsSHA256'].items():assert sha(previous/n)==h,n
    decoder=a.decoder.resolve();assert sha(decoder)==old['decoderSHA256']
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    additions=['Scripts/check_jsnow_critical_spin.py','Tests/Fixtures/JsnowCriticalSpin.c','Tests/PreparedCriticalSpinChecks.c',
        'Tests/PreparedModuleExportChecks.c','Tests/PreparedStartupObserverChecks.c']
    names=set(old['sourceSHA256'])|set(additions)
    r={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'sourceSHA256':{n:sha(ROOT/n)for n in sorted(names)},
        'commands':[],'checks':[],'regressions':[],'previousSDKReceiptSHA256':sha(previous/'receipt.json'),'decoderSHA256':sha(decoder),
        'intentionalChangedSources':sorted(allowed),'phoneUsed':False,'gameExecuted':False,'gameplayQualified':False,
        'phone10PercentQualified':False,'fps120Qualified':False,'fiveHourHeatQualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW CRITICAL SPIN sole sequential clang lane '+out.name+'\n')
    def run(cmd,label):
        cmd=list(map(str,cmd));r['commands'].append(cmd)
        with(out/(label+'.stdout')).open('w')as o,(out/(label+'.stderr')).open('w')as e:subprocess.run(cmd,stdout=o,stderr=e,cwd=ROOT,timeout=300,check=True)
        return(out/(label+'.stdout')).read_text()
    try:
        import difflib
        for n in names:
            target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/n).read_bytes())
        (out/'intentional.patch').write_text(''.join(''.join(difflib.unified_diff((before/n).read_text().splitlines(True),(ROOT/n).read_text().splitlines(True),fromfile='before/'+n,tofile='current/'+n))for n in sorted(allowed)))
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang';exe=out/'spin.exe'
        run([cc,'-O0','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,SpinMain','-Wl,--subsystem,console',
            '-Wl,--no-insert-timestamp',out/'sources/Tests/Fixtures/JsnowCriticalSpin.c','-lkernel32','-o',exe],'sdk-fixture')
        symbols={}
        for line in run([cc.parent/'llvm-nm','-n',exe],'symbols').splitlines():
            v=line.split()
            if len(v)==3 and v[2].startswith('Spin'):symbols[v[2]]=int(v[0],16)
        defines=['-D'+re.sub(r'(?<!^)(?=[A-Z])','_',n).upper()+'='+hex(v)for n,v in symbols.items()]
        prepared=out/'prepared';manifest=prepare(exe,decoder,prepared,backend_imports=True,partial=True)
        assert not manifest['unsupportedInstructions'];units=[prepared/n for n in manifest['translationUnits']]or[prepared/'PreparedProgram.c']
        r['fixtureSHA256']=sha(exe);r['manifestSHA256']=sha(prepared/'manifest.json')
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined',
            '-fno-omit-frame-pointer','-I',out/'sources/jsnow/Windows','-I',out]
        graphics=[BASE/'lcmap-sdk-v1/PreparedGDI.o',BASE/'lcmap-sdk-v1/PreparedText.o'];r['unchangedGraphicsObjectSHA256']={str(p):sha(p)for p in graphics}
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        old_exports=export_map((previous/'O1-exports.stdout').read_text())
        for level in ['O1','O3']:
            binary=out/level;module=out/('kernel32-'+level+'.dll')
            run(['xcrun','clang',*flags,'-'+level,*defines,*units,out/'sources/Tests/PreparedCriticalSpinChecks.c',*graphics,*frameworks,'-o',binary],level+'-build')
            result=json.loads(run([binary,module],level+'-run'));assert result['sdkImportedAndResolvedCases']==20 and result['realRestrictedWorkerCases']==3
            exports=export_map(run([cc.parent/'llvm-readobj','--coff-exports',module],level+'-exports'))
            assert len(exports)==66 and exports['InitializeCriticalSectionAndSpinCount']==(66,0x1410) and all(exports[n]==v for n,v in old_exports.items())
            r['checks'].append({'optimization':level,'prior65ExportsStable':True,**result})
        # Recheck the unchanged no-profile32-slot mode and its actual API calls.
        objects=[]
        for n in ['PreparedPE.c','PreparedWin32.c']:
            obj=out/(n+'.o');run(['xcrun','clang',*flags,'-O1','-c',out/'sources/jsnow/Windows'/n,'-o',obj],n+'-build');objects.append(obj)
        legacy=ROOT/'Reports/local/jsnow-m6-20261105/critical-ex-v8'
        for name in ['valid','debug-mode-unsupported','unknown-flags','null-object','reinitialize-live','unowned-leave','delete-owned']:
            folder=legacy/(name+'-prepared');binary=out/('legacy-'+name)
            program=folder/'PreparedProgram.c';r.setdefault('legacyPreparedSourceSHA256',{})[str(program)]=sha(program)
            run(['xcrun','clang',*flags,'-O1',program,*objects,*graphics,out/'sources/Tests/PreparedModuleExportChecks.c',*frameworks,'-o',binary],'legacy-'+name+'-build')
            result=json.loads(run([binary],'legacy-'+name+'-run'))
            for session in result['sessions']:
                assert session['status']==(0 if name=='valid' else 9) and not session['interpreted']
                if name=='valid':assert session['exited'] and not session['exitCode'] and session['outputBytes']==4
                else:assert not session['exited'] and not session['outputBytes']
            r['regressions'].append({'name':name,**result})
        binary=out/'observer-checks';run(['xcrun','clang',*flags,'-O1',out/'sources/Tests/PreparedStartupObserverChecks.c',out/'sources/Tests/PreparedStartupObserver.c','-o',binary],'observer-build')
        observer_lines=run([binary],'observer-run').splitlines()
        assert len(observer_lines)==2
        summary,trace=map(json.loads,observer_lines)
        expected={'forwardingPreserved','rejectedResultsPreserved','unreadableReported','truncationStillDispatches',
            'snapshotsReadOnly','explicitWatchReadOnly','invalidWatchIgnored','boundedInputStrings','moduleAdmissionBarrier'}
        assert set(summary)==expected and all(value is True for value in summary.values())
        assert set(trace)=={'observer','apiTraceTruncated','apiTrace'} and trace['observer'] is True and trace['apiTraceTruncated'] is False
        calls=trace['apiTrace'];assert len(calls)==10 and [c['call']for c in calls]==list(range(1,11))
        assert [c['function']for c in calls]==['GetModuleHandleW','GetProcAddress','GetModuleHandleW','GetProcAddress',
            'GetProcAddress','GetProcAddress','GetModuleHandleW','GetModuleHandleW','GetModuleHandleW','GetModuleHandleW']
        assert [c['handled']for c in calls]==[1]*8+[0,1] and calls[8]['invocationWithheld'] is True
        assert calls[0]['inputString']['hex']=='4b00e9002e0064006c006c000000'
        assert calls[1]['inputString']['hex']==b'Quoted"\\Name\0'.hex()
        assert calls[4]['inputString']['truncated'] is True and calls[4]['inputString']['bytes']==256
        assert calls[5]['inputString']['inaccessible'] is True and calls[5]['inputString']['hex']=='5859'
        assert calls[6]['inputString']['inaccessible'] is True and calls[7]['inputString']['inaccessible'] is True
        r['observerRegression']={'summary':summary,'serializedCallsVerified':len(calls),'allOutputLinesParsed':True}
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();arm=[]
        for i,source in enumerate([out/'sources/jsnow/Windows/PreparedPE.c',out/'sources/jsnow/Windows/PreparedWin32.c',*units]):
            obj=out/('arm64-'+str(i)+'.o');run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
                '-isysroot',sdk,'-I',out/'sources/jsnow/Windows','-c',source,'-o',obj],'arm64-'+str(i));arm.append(obj)
        archive=out/'libJsnowCriticalSpin-arm64.a';run(['xcrun','libtool','-static','-o',archive,*arm],'arm64-archive');r['arm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'arm64-info').strip()
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items());r['status']='SINGLE_VIRTUAL_PROCESSOR_SPIN_LOCK_OWNERSHIP_SDK_VERIFIED_NOT_CONTENTION_OR_GAMEPLAY'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat();r['artifactsSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p!=out/'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW CRITICAL SPIN DONE '+r['status']+' lane released\n')
    print(json.dumps({'status':r['status'],'sdkBuilds':len(r['checks'])}))
if __name__=='__main__':main()
