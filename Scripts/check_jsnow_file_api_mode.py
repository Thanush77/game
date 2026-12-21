#!/usr/bin/env python3
"""Qualify process-wide filename-mode services using owned inputs only."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import os
import signal
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args(); out=args.output.resolve(); out.mkdir(parents=True,exist_ok=False)
    sources=sorted([x for x in (ROOT/'jsnow/Windows').iterdir() if x.is_file() and x.suffix in ('.c','.h','.inc','.m')]+[
        ROOT/'Tests/PreparedFileApiModeChecks.c',ROOT/'Tests/PreparedBuiltinModuleChecks.c',Path(__file__).resolve()])
    report=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),commands=[],checks=[],
                sourceSHA256={str(s.relative_to(ROOT)):sha(s) for s in sources},
                ownedInputsOnly=True,gameExecuted=False,originalLibraryRun=False,phoneRun=False,
                gameplayQualified=False,performanceQualified=False,thermalQualified=False,
                scope='Process filename-mode state with ASCII-only filename APIs; serialized workers, no OEM mapping or concurrent-backend qualification',
                references=['https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-arefileapisansi',
                'https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setfileapistoansi',
                'https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setfileapistooem'])
    def save(): (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    def run(command,label):
        command=list(map(str,command)); row=dict(label=label,argv=command);report['commands'].append(row);save()
        with (out/(label+'.stdout')).open('w') as stdout,(out/(label+'.stderr')).open('w') as stderr:
            process=subprocess.Popen(command,cwd=ROOT,stdout=stdout,stderr=stderr,start_new_session=True)
            try: code=process.wait(timeout=180)
            except BaseException:
                try: os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError: pass
                process.wait();raise
        row['returncode']=code;save()
        if code: raise RuntimeError(label+' failed: see captured diagnostics')
        return (out/(label+'.stdout')).read_text()
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def note(verb):
        with lane.open('a') as f:f.write('\n'+datetime.now(timezone.utc).isoformat()+' CODEX '+verb+' build lane: owned Win32 file-API mode qualification, no phone/game run\n')
    note('CLAIM');save()
    try:
        common=['xcrun','clang','-std=c11','-Wall','-Wextra','-Werror','-I',ROOT/'jsnow/Windows']
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        for level in ('O1','O3'):
            flags=['-'+level,'-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer']
            objects=[]
            for name in ('PreparedWin32.c','PreparedGDI.c','PreparedText.m'):
                obj=out/(Path(name).stem+'-'+level+'.o');objects.append(obj)
                run(common+flags+['-c',ROOT/'jsnow/Windows'/name,'-o',obj],Path(name).stem+'-'+level)
            binary=out/('mode-'+level)
            run(common+flags+[ROOT/'Tests/PreparedFileApiModeChecks.c']+objects+frameworks+['-o',binary],'link-'+level)
            result=json.loads(run([binary],'run-'+level))
            assert result['checks']>=490 and result['rejections']>=4 and result['ownedInputsOnly'] and not result['gameExecuted']
            report['checks'].append(dict(optimization=level,result=result));save()
            if level=='O1':
                regression=out/'builtin-regression'
                run(common+flags+[ROOT/'Tests/PreparedBuiltinModuleChecks.c',ROOT/'jsnow/Windows/PreparedPE.c',ROOT/'jsnow/Windows/PreparedBackendRouter.c']+objects+frameworks+['-o',regression],'link-builtin')
                result=json.loads(run([regression,out/'kernel32-image.bin'],'run-builtin'))
                assert result['sessions']==2 and result['unknownExportsStop'] and result['foreignProcessInvocationRejected']
                report['checks'].append(dict(regression='builtin-module',result=result));save()
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'ios-sdk').strip()
        for name in ('jsnow/Windows/PreparedWin32.c','Tests/PreparedFileApiModeChecks.c'):
            obj=out/(Path(name).stem+'-arm64.o')
            run(common+['-O1','-target','arm64-apple-ios18.0','-isysroot',sdk,'-c',ROOT/name,'-o',obj],'arm64-'+Path(name).stem)
        assert report['sourceSHA256']=={str(s.relative_to(ROOT)):sha(s) for s in sources},'Sources changed during qualification'
        report['status']='OWNED_FILE_API_MODE_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as e:
        report['status']='FAILED';report['error']=type(e).__name__+': '+str(e);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactsSHA256']={x.name:sha(x) for x in sorted(out.iterdir()) if x.is_file() and x.name!='receipt.json'}
        save();note('RELEASE')
    print(json.dumps(dict(status=report['status'],checks=report['checks'],receipt=str(out/'receipt.json'))))


if __name__=='__main__': main()
