#!/usr/bin/env python3
"""Check that bounded startup observation preserves backend behavior."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld'}
    if any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):
        raise ValueError('Build lane occupied')
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=['Tests/PreparedStartupObserverChecks.c','Tests/PreparedNativeObservationChecks.c','Tests/PreparedStartupObserver.c','Tests/PreparedStartupObserver.h',
           'jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedAddressSpace.h','Scripts/check_jsnow_startup_observer.py']
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    proof={'status':'INCOMPLETE','commands':[],'sourceSHA256':{n:sha(ROOT/n) for n in names},'phoneUsed':False,'gameExecuted':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW STARTUP OBSERVER sole sequential clang '+out.name+'\n')
    try:
        for name in names:
            copy=out/'sources'/name;copy.parent.mkdir(parents=True,exist_ok=True);copy.write_bytes((ROOT/name).read_bytes())
        commands=[['xcrun','clang','-std=c11','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                   '-I',ROOT/'jsnow/Windows',ROOT/'Tests/PreparedStartupObserverChecks.c',ROOT/'Tests/PreparedStartupObserver.c','-o',out/'observer-checks'],[out/'observer-checks']]
        for index,command in enumerate(commands):
            command=list(map(str,command));proof['commands'].append(command)
            run=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=60)
            (out/(str(index)+'.log')).write_text(run.stdout+run.stderr);run.check_returncode()
        lines=run.stdout.splitlines()
        proof['result']=json.loads(lines[0])
        if len(lines)>1:
            serialized=json.loads(lines[1]);calls=serialized['apiTrace']
            if not proof['result'].get('boundedInputStrings') or not proof['result'].get('moduleAdmissionBarrier'):
                raise ValueError('Missing bounded string/barrier qualification')
            if len(calls)!=10 or bytes.fromhex(calls[0]['inputString']['hex']).decode('utf-16-le')!='K\u00e9.dll\0':
                raise ValueError('UTF-16 serializer changed captured bytes')
            if bytes.fromhex(calls[1]['inputString']['hex'])!=b'Quoted"\\Name\0':
                raise ValueError('ASCII serializer changed captured bytes')
            if not calls[8].get('invocationWithheld') or calls[8]['handled'] or calls[8]['raxBefore']!=calls[8]['raxAfter']:
                raise ValueError('Withheld module request reported as an invocation')
            proof['serializedObservation']=serialized
        native_commands=[['xcrun','clang','-std=c11','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                          '-I',ROOT/'jsnow/Windows',ROOT/'Tests/PreparedNativeObservationChecks.c',ROOT/'Tests/PreparedStartupObserver.c','-o',out/'native-observer-checks'],
                         [out/'native-observer-checks']]
        for index,command in enumerate(native_commands):
            command=list(map(str,command));proof['commands'].append(command)
            run=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=60)
            (out/('native-'+str(index)+'.log')).write_text(run.stdout+run.stderr);run.check_returncode()
        native_lines=run.stdout.splitlines()
        native=json.loads(native_lines[0]);native_trace=json.loads(native_lines[1])['apiTrace']
        required=['nativeLookupCorrelation','aliasesRemainAmbiguous','invalidNamesNotGuessed',
                  'directWrappedCPUAndMemoryMatch','independentStackSlots','unreadableAndOverflowSlots',
                  'nativeAdmissionBarrierAtTraceLimit']
        if not all(native.get(name) is True for name in required) or native.get('guestCodeExecuted') is not False:
            raise ValueError('Incomplete native observation qualification')
        call=native_trace[1]
        if (len(native_trace)!=2 or call['nameSource']!='observedGetProcAddress' or call['nativeLookupCall']!=1 or
            call['function']!='QueryPerformanceCounter' or call['nativeModule']!='0x76000000' or
            [s['value'] for s in call['stackArgumentSlots']]!=['0xfedcba9876543210','0x123456789abcdef0'] or
            not all(s['readable'] and not s['overflow'] for s in call['stackArgumentSlots'])):
            raise ValueError('Native serializer lost provenance or raw stack slots')
        proof['nativeObservationChecks']=native;proof['serializedNativeObservation']=native_trace
        if any(sha(ROOT/n)!=h for n,h in proof['sourceSHA256'].items()):raise ValueError('Sources changed')
        proof['status']='READ_ONLY_OBSERVER_PRESERVES_BACKEND_RESULTS_AND_LIMITS'
        proof['artifactsSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}
    except BaseException as error:
        proof['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW STARTUP OBSERVER DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'result':proof['result']}))


if __name__=='__main__':main()
