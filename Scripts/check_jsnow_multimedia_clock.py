#!/usr/bin/env python3
"""Qualify the next identified timer service in an isolated runtime candidate."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import check_jsnow_constructor_batch_model as core

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    capture_dir=BASE/'gta-pointer-array-startup-v1';capture=read(capture_dir/'receipt.json');core.verify_files(capture_dir,capture)
    reconciled=BASE/'pointer-array-semantic-reconciliation-v1';rr=read(reconciled/'receipt.json');core.verify_files(reconciled,rr)
    assert rr['status']=='ORIGINAL_GTA_POINTER_ARRAY_CONTINUATION_SEMANTICALLY_RECONCILED_NOT_GAMEPLAY'
    assert rr['captureReceiptSHA256']==sha(capture_dir/'receipt.json')
    result=capture['result'];assert result==read(capture_dir/'reentry.stdout')
    assert result['resumeAddress']=='0x1412e3ad8'
    views=result['terminalImageObservation']['windows'];assert views[0]['window']==views[1]['window']
    assert views[0]['window']['hex'].startswith('48ff25750f5f00')
    manifest=read(BASE/'gta-pointer-array-code-v1/prepared/manifest.json')
    assert manifest['imports'][str(0x18d4a54)]['name']=='timeGetTime'
    assert manifest['imports'][str(0x18d4a54)]['library']=='winmm.dll'
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(row.strip()).name in busy for row in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    names={str(p.relative_to(ROOT))for p in (ROOT/'jsnow/Windows').rglob('*')if p.is_file()and p.suffix in ('.c','.h','.m','.inc')}
    names|={'Scripts/check_jsnow_multimedia_clock.py','Tests/Fixtures/JsnowMultimediaClock.c','Tests/PreparedMultimediaClockChecks.c'}
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},commands=[],checks=[],
        captureReceiptSHA256=sha(capture_dir/'receipt.json'),semanticReconciliationSHA256=sha(reconciled/'receipt.json'),
        activeRuntimeChanged=False,gameFrameProduced=False,phoneUsed=False,
        references=['https://learn.microsoft.com/en-us/windows/win32/api/timeapi/nf-timeapi-timegettime',
                    'https://developer.apple.com/documentation/kernel/1646199-mach_continuous_time'])
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW MULTIMEDIA CLOCK sole qualification lane '+out.name+'\n')
    def run(command,label,timeout=180):
        command=list(map(str,command));r['commands'].append(command);r['stage']=label
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=timeout)
        return(out/(label+'.stdout')).read_text()
    try:
        for n in names:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        previous=capture_dir/'sources/jsnow/Windows/PreparedWin32.c'
        assert sha(previous)==capture['compiledRuntimeSourceSHA256']['jsnow/Windows/PreparedWin32.c']
        original=previous.read_text();text=original
        helper=('static int multimedia_milliseconds(const struct timespec *time,uint32_t *value) {\n'
                '    if(time->tv_sec<0 || time->tv_nsec<0 || time->tv_nsec>=1000000000)return 0;\n'
                '    /* Unsigned modular arithmetic retains the documented DWORD wrap. */\n'
                '    *value=(uint32_t)((uint64_t)time->tv_sec*UINT64_C(1000)+(uint64_t)time->tv_nsec/1000000);return 1;\n'
                '}\n')
        key='static int accepts(void *opaque,uint64_t token) {';assert text.count(key)==1;text=text.replace(key,helper+key)
        key='    if(jn_prepared_gdi_accepts(entry))return 1;'
        addition='    if(!strcmp(entry->library,"winmm.dll"))return !strcmp(entry->name,"timeGetTime");'
        assert text.count(key)==1;text=text.replace(key,key+'\n'+addition)
        key='    const char *name=entry->name;uint64_t first=cpu->reg[1],second=cpu->reg[2],third=cpu->reg[8];'
        timer=('    if(!strcmp(entry->library,"winmm.dll") && !strcmp(entry->name,"timeGetTime")) {\n'
               '        struct timespec now;uint32_t value;\n'
               '        /* Host boot-relative continuous clock includes time spent asleep.\n'
               '         * No process-local offset, wall-clock substitution or fake tick. */\n'
               '        if(clock_gettime(CLOCK_MONOTONIC_RAW,&now) || !multimedia_milliseconds(&now,&value))\n'
               '            return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,token);\n'
               '        cpu->reg[0]=value;return 1;\n'
               '    }\n')
        assert text.count(key)==1;text=text.replace(key,timer+key)
        candidate=out/'sources/jsnow/Windows/PreparedWin32.c';candidate.write_text(text)
        # Removing exactly the three additions must reproduce the prior qualified source.
        assert text.replace(helper,'').replace(addition+'\n','').replace(timer,'')==original
        r.update(previousRuntimeSourceSHA256=sha(previous),candidateRuntimeSHA256=sha(candidate),
            exactAdditions=dict(conversion=helper,admission=addition,invoke=timer),clockSource='CLOCK_MONOTONIC_RAW, milliseconds modulo2^32')
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        exe=out/'clock.exe'
        run([cc,'-O0','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,ClockMain','-Wl,--subsystem,console',
            '-Wl,--no-insert-timestamp',out/'sources/Tests/Fixtures/JsnowMultimediaClock.c','-lwinmm','-lkernel32','-o',exe],'sdk-fixture')
        symbols={}
        for line in run([cc.parent/'llvm-nm','-n',exe],'symbols').splitlines():
            parts=line.split()
            if len(parts)==3 and parts[2]in ('ClockBefore','ClockAfter'):symbols[parts[2]]=int(parts[0],16)
        assert len(symbols)==2
        defines=['-D'+re.sub(r'(?<!^)(?=[A-Z])','_',n).upper()+'='+hex(v)for n,v in symbols.items()]
        sys.path.insert(0,str(ROOT/'jsnow/Compiler'));from PreparePE import prepare
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        prepared=prepare(exe,decoder,out/'prepared',backend_imports=True,partial=True)
        assert not prepared['unsupportedInstructions']
        r.update(fixtureSHA256=sha(exe),manifestSHA256=sha(out/'prepared/manifest.json'),decoderSHA256=sha(decoder))
        units=[out/'prepared'/n for n in prepared['translationUnits']]or[out/'prepared/PreparedProgram.c']
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined',
               '-fno-omit-frame-pointer','-I',out/'sources/jsnow/Windows',*defines]
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        for opt in ('O1','O3'):
            binary=out/opt
            run(['xcrun','clang',*flags,'-'+opt,*units,out/'sources/Tests/PreparedMultimediaClockChecks.c',
                 out/'sources/jsnow/Windows/PreparedGDI.c',out/'sources/jsnow/Windows/PreparedText.m',*frameworks,'-o',binary],opt+'-build')
            result=json.loads(run([binary],opt+'-run'))
            assert result==dict(conversionCases=7,invalidTimespecCases=3,sdkImportedSessions=2,realClockBracketChecked=True,
                                uint32WrapChecked=True,registersFlagsLastErrorPreserved=True,gameplay=False)
            r['checks'].append(dict(optimization=opt,result=result))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
             '-I',out/'sources/jsnow/Windows','-c',candidate,'-o',out/'clock-arm64.o'],'arm64')
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        r['status']='ISOLATED_BOOT_MILLISECOND_TIMER_SDK_WRAP_AND_STATE_QUALIFIED_NOT_GTA_EXECUTION'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW MULTIMEDIA CLOCK DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=r['checks'])))


if __name__=='__main__':main()
