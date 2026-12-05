#!/usr/bin/env python3
"""Observe real translated Win64 native calls without changing success/rejection."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['output','decoder','backend-checks','observer-checks']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):raise ValueError('Sole lane occupied')
    backend=json.loads(args.backend_checks.read_text());observer=json.loads(args.observer_checks.read_text())
    if backend.get('failure') or observer.get('failure') or not observer['nativeObservationChecks']['independentStackSlots']:raise ValueError('Complete qualifications required')
    for proof in [backend,observer]:
        for name,digest in proof['sourceSHA256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Qualified source changed: '+name)
        for name,digest in proof['artifactsSHA256'].items():
            base=args.backend_checks.parent if proof is backend else args.observer_checks.parent
            if sha(base/name)!=digest:raise ValueError('Qualified artifact changed: '+name)
    names=['Scripts/check_jsnow_native_observation.py','Tests/Fixtures/JsnowNativeObservation.c','Tests/PreparedNativeObservationPEChecks.c',
           'Tests/PreparedStartupObserver.c','Tests/PreparedStartupObserver.h','jsnow/Compiler/PreparePE.py',
           *['jsnow/Windows/'+n for n in ['PreparedPE.c','PreparedPE.h','PreparedAddressSpace.h','PreparedWin32.c','PreparedWin32.h','PreparedGDI.c','PreparedGDI.h','PreparedText.m']]]
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    report={'status':'INCOMPLETE','sourceSHA256':{n:sha(ROOT/n) for n in names},'commands':[],'cases':[],
            'backendReceiptSHA256':sha(args.backend_checks),'observerReceiptSHA256':sha(args.observer_checks),
            'decoderSHA256':sha(args.decoder),'gameExecuted':False,'phoneUsed':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW NATIVE CALL OBSERVATION sole sequential lane '+out.name+'\n')
    def run(cmd,name):
        cmd=list(map(str,cmd));report['commands'].append(cmd)
        value=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=120)
        (out/(name+'.log')).write_text(value.stdout+value.stderr);value.check_returncode();return value.stdout
    try:
        for name in names:
            target=out/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/name).read_bytes())
        objects=[args.backend_checks.parent/(n+'.o') for n in ['PreparedPE','PreparedGDI','PreparedText','PreparedWin32']]
        report['qualifiedObjectsSHA256']={str(p.resolve()):sha(p) for p in objects}
        compiler=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        for flags,name in [(0,'valid'),(1,'unsupported-flags')]:
            pe=out/(name+'.exe')
            run([compiler,'-O0','-fno-builtin','-nostdlib','-Wl,--entry,ObservationMain','-Wl,--subsystem,console','-Wl,--no-insert-timestamp',
                 '-DJN_OBSERVATION_FLAGS='+str(flags),ROOT/'Tests/Fixtures/JsnowNativeObservation.c','-lkernel32','-o',pe],name+'-pe')
            prepared=out/(name+'-prepared');prepare(pe,args.decoder.resolve(),prepared,backend_imports=True,partial=True)
            binary=out/(name+'-observed')
            run(['xcrun','clang','-std=c11','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined',
                 '-I',ROOT/'jsnow/Windows','-I',ROOT/'Tests',prepared/'PreparedProgram.c',ROOT/'Tests/PreparedNativeObservationPEChecks.c',
                 ROOT/'Tests/PreparedStartupObserver.c',*objects,'-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread','-o',binary],name+'-build')
            actual=json.loads(run([binary],name+'-run'));direct,observed=actual['sessions']
            fields=['status','exited','exitCode','native','interpreted','apiCalls','stopAddress','stopTarget']
            if (any(direct[k]!=observed[k] for k in fields) or observed['status']!=(4 if flags else 0) or
                bool(observed['exited'])!=(flags==0) or observed['interpreted'] or (not flags and observed['exitCode'])):
                raise ValueError('Observed real dispatch changed control results')
            calls=[c for c in observed['apiTrace'] if c['nameSource']=='observedGetProcAddress']
            if len(calls)!=1:raise ValueError('Expected one actually invoked dynamically resolved body')
            call=calls[0]
            if (call['function']!='CreateSemaphoreExW' or call['nativeModule']!='0x76000000' or not call['nativeLookupCall'] or
                call['arguments']!=['0x0','0x2','0x3','0x0'] or
                [s['value'] for s in call['stackArgumentSlots']]!=[hex(flags),'0x1f0003'] or
                not all(s['readable'] and not s['overflow'] for s in call['stackArgumentSlots']) or call['handled']!=int(not flags)):
                raise ValueError('Actual Win64 native identity/stack arguments missing')
            report['cases'].append({'name':name,'inputSHA256':sha(pe),'manifestSHA256':sha(prepared/'manifest.json'),**actual})
        if any(sha(ROOT/n)!=h for n,h in report['sourceSHA256'].items()):raise ValueError('Sources changed')
        report['status']='ACTUAL_TRANSLATED_NATIVE_CALL_NAMES_AND_SIX_WIN64_ARGUMENTS_OBSERVED_WITH_SUCCESS_AND_REJECTION_UNCHANGED'
        report['artifactsSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}
    except BaseException as error:report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW NATIVE CALL OBSERVATION DONE '+report['status']+' lane released\n')
    print(json.dumps({'status':report['status'],'cases':len(report['cases'])}))

if __name__=='__main__':main()
