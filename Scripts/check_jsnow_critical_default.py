#!/usr/bin/env python3
"""Qualify an isolated modern flags=0 critical-section candidate, not gameplay.

The active runtime stays unchanged. The candidate admits the actually reached
public mode only in the existing explicit modern/single-vCPU profile. It uses
that profile's lazy/no-debug representation, retaining real lock lifecycle.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from compare_jsnow_constructor_lock_helper_progress import ROOT,BASE,load_inputs,compare,read,sha


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    inputs=load_inputs();prior=BASE/'gta-constructor-lock-helper-startup-v1';capture=read(prior/'receipt.json')
    assert capture['status']=='ORIGINAL_GTA_CONSTRUCTOR_LOCK_HELPER_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert capture['result']==read(prior/'reentry.stdout')
    assert compare(inputs,capture,inputs['evidence']['manifest'],(prior/'OwnedStartupConsumer.c').read_text())==capture['comparison']
    actual=capture['result']['apiTrace'][-1]
    assert len(capture['result']['apiTrace'])==312 and actual['function']=='InitializeCriticalSectionEx'
    assert actual['arguments'][:3]==['0x142f8bc60','0xfa0','0x0']and actual['handled']==0
    assert actual['outputBefore']==actual['outputAfter']and actual['raxBefore']==actual['raxAfter']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(BASE);out.mkdir(parents=True,exist_ok=False)
    names={str(p.relative_to(ROOT))for p in(ROOT/'jsnow/Windows').rglob('*')if p.is_file()and p.suffix in('.c','.h','.m','.inc')}
    names|={n for n in capture['sourceSHA256']if n.startswith('jsnow/Compiler/')}
    names|={'Scripts/check_jsnow_critical_default.py','Tests/Fixtures/JsnowCriticalDefault.c','Tests/PreparedCriticalDefaultChecks.c'}
    r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),captureReceiptSHA256=sha(prior/'receipt.json'),
        actualReachedCall=actual,sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},commands=[],checks=[],
        activeRuntimeChanged=False,originalGameExecuted=False,phoneUsed=False,windowsOracleExecuted=False,
        gameFrameProduced=False,references=[
            'https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-initializecriticalsectionex',
            'https://raw.githubusercontent.com/wine-mirror/wine/master/dlls/ntdll/sync.c'])
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as log:log.write('\nJSNOW MODERN DEFAULT CRITICAL SECTION sole sequential qualification '+out.name+'\n')
    def run(command,label,timeout=300):
        command=list(map(str,command));r['commands'].append(command);r['stage']=label
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,timeout=timeout,check=True)
        return(out/(label+'.stdout')).read_text()
    try:
        for n in sorted(names):
            target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/n).read_bytes())
        active=ROOT/'jsnow/Windows/PreparedWin32.c';candidate=out/'sources/jsnow/Windows/PreparedWin32.c'
        old='        if(extended && (uint32_t)third!=0x01000000U)return 0;'
        new=('        /* Explicit modern lazy-debug policy: public flags=0 shares the\n'
             '         * existing no-debug representation; legacy/default stays a stop. */\n'
             '        if(extended && (uint32_t)third!=0x01000000U &&\n'
             '           !((uint32_t)third==0 && state->modern_critical_sections))return 0;')
        text=active.read_text();assert text.count(old)==1;candidate.write_text(text.replace(old,new))
        r.update(activeRuntimeSHA256=sha(active),candidateRuntimeSHA256=sha(candidate),
            exactCandidateSourceChange=dict(old=old,new=new),candidateScope='explicit modern single-virtual-processor, flags0 or NO_DEBUG; all other modes/default unchanged')
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        exe=out/'default.exe'
        run([cc,'-O0','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,DefaultMain','-Wl,--subsystem,console',
            '-Wl,--no-insert-timestamp',out/'sources/Tests/Fixtures/JsnowCriticalDefault.c','-lkernel32','-o',exe],'sdk-fixture')
        symbols={}
        for line in run([cc.parent/'llvm-nm','-n',exe],'symbols').splitlines():
            fields=line.split()
            if len(fields)==3 and fields[2].startswith('Default'):symbols[fields[2]]=int(fields[0],16)
        defines=['-D'+re.sub(r'(?<!^)(?=[A-Z])','_',n).upper()+'='+hex(v)for n,v in symbols.items()]
        sys.path.insert(0,str(ROOT/'jsnow/Compiler'));from PreparePE import prepare
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        manifest=prepare(exe,decoder,out/'prepared',backend_imports=True,partial=True)
        assert not manifest['unsupportedInstructions'];r.update(fixtureSHA256=sha(exe),manifestSHA256=sha(out/'prepared/manifest.json'),decoderSHA256=sha(decoder))
        units=[out/'prepared'/n for n in manifest['translationUnits']]or[out/'prepared/PreparedProgram.c']
        fw=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined',
            '-fno-omit-frame-pointer','-I',out/'sources/jsnow/Windows',*defines]
        for level in('O1','O3'):
            binary=out/level
            run(['xcrun','clang',*flags,'-'+level,*units,out/'sources/Tests/PreparedCriticalDefaultChecks.c',
                out/'sources/jsnow/Windows/PreparedGDI.c',out/'sources/jsnow/Windows/PreparedText.m',*fw,'-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'));assert result['sdkImportedAndResolvedCases']==20 and not result['windowsOracleExecuted']
            r['checks'].append(dict(optimization=level,**result))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        arm=out/'PreparedWin32-arm64.o'
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
            '-I',out/'sources/jsnow/Windows','-c',candidate,'-o',arm],'arm64-runtime')
        r['arm64RuntimeObjectSHA256']=sha(arm)
        assert all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items())
        r['status']='ISOLATED_MODERN_FLAGS_ZERO_CRITICAL_SECTION_SDK_STATE_AND_REJECTIONS_QUALIFIED_NOT_GTA_EXECUTION'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat();r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as log:log.write('JSNOW MODERN DEFAULT CRITICAL SECTION DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],sdkBuilds=len(r['checks']),activeRuntimeChanged=False)))


if __name__=='__main__':main()
