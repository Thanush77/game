#!/usr/bin/env python3
"""Verify process indexes/thread-local values on real prepared x64 workers."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--decoder',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=['Scripts/check_jsnow_thread_services.py','Tests/Fixtures/JsnowThreadServices.c','Tests/PreparedThreadServicesChecks.c',
           'Tests/PreparedFlsChecks.c','Tests/PreparedMemoryProtectionChecks.c','Tests/PreparedWriteBufferChecks.c',
           *['jsnow/Windows/'+n for n in ('PreparedPE.c','PreparedPE.h','PreparedImageLifecycle.inc','PreparedImageNamespace.inc','PreparedSimpleCallbacks.inc','PreparedAddressSpace.h','PreparedWin32.c','PreparedWin32.h','PreparedGDI.c','PreparedGDI.h','PreparedText.m')],
           *['jsnow/Compiler/'+p.name for p in (ROOT/'jsnow/Compiler').glob('*.py')]]
    report={'status':'INCOMPLETE','sourceSHA256':{n:sha(ROOT/n) for n in names},'commands':[],'checks':[],
            'decoderSHA256':sha(args.decoder),'scope':'main plus three serialized workers; TLS128/FLS127 process indexes and per-thread values; NULL FLS callbacks only',
            'workerNativeServiceNames':['TlsAlloc','TlsFree','TlsGetValue','TlsSetValue','FlsAlloc','FlsFree','FlsGetValue','FlsSetValue',
                                       'GetCurrentThreadId','GetCurrentProcessId','GetLastError','FlushProcessWriteBuffers'],
            'builtinExportCount':51,'windowsThreadpoolImplemented':False,'dynamicDLLLoaderImplemented':False,
            'lifetimeComponentIntegrated':False,'originalGTAReplayed':False,'phoneUsed':False,'gameplayQualified':False,
            'fpsQualified':False,'longSessionHeatQualified':False,'cachePolicyImplemented':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW THREAD SERVICES sole sequential lane '+out.name+'\n')
    def run(command,label):
        command=list(map(str,command));report['commands'].append(command)
        result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=120)
        (out/(label+'.log')).write_text(result.stdout+result.stderr);result.check_returncode();return result.stdout
    try:
        for n in names:
            p=out/'sources'/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/n).read_bytes())
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined',
               '-fno-omit-frame-pointer','-pthread','-I',ROOT/'jsnow/Windows']
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation']
        graphics=[]
        for name in ('PreparedGDI.c','PreparedText.m'):
            obj=out/(Path(name).stem+'.o');run(['xcrun','clang',*flags,'-O1','-c',ROOT/'jsnow/Windows'/name,'-o',obj],name+'-build');graphics.append(obj)
        compiler=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        report['fixtures']=[]
        for mode,name in enumerate(('valid','cleanup-callback','restricted-clock','unallocated-tls')):
            pe=out/(name+'.exe')
            run([compiler,'-O0','-fno-builtin','-nostdlib','-Wl,--entry,ThreadServicesMain','-Wl,--subsystem,console',
                 '-Wl,--no-insert-timestamp','-Wl,--no-gc-sections','-DJN_THREAD_BAD='+str(mode),
                 ROOT/'Tests/Fixtures/JsnowThreadServices.c','-lkernel32','-o',pe],name+'-windows')
            values={}
            for line in run([compiler.parent/'llvm-nm','-n',pe],name+'-symbols').splitlines():
                fields=line.split()
                if len(fields)==3 and fields[2]in('ThreadWorker','ThreadRecords','Payload'):values[fields[2]]=int(fields[0],16)
            assert len(values)==3
            prepared=out/(name+'-prepared');prepare(pe,args.decoder.resolve(),prepared,backend_imports=True,partial=True)
            report['fixtures'].append({'name':name,'inputSHA256':sha(pe),'manifestSHA256':sha(prepared/'manifest.json'),'symbols':values})
            defines=['-DTHREAD_BAD='+str(mode),'-DTHREAD_WORKER='+hex(values['ThreadWorker']),
                     '-DTHREAD_RECORDS='+hex(values['ThreadRecords']),'-DTHREAD_PAYLOAD='+hex(values['Payload'])]
            for level in ('O1','O3'):
                binary=out/(name+'-'+level)
                run(['xcrun','clang',*flags,'-'+level,*defines,prepared/'PreparedProgram.c',ROOT/'Tests/PreparedThreadServicesChecks.c',
                     *graphics,*frameworks,'-o',binary],name+'-'+level+'-build')
                result=json.loads(run([binary],name+'-'+level+'-run'))
                if mode:assert result['rejectedCase']==mode and result['unsupportedBeforeReady'] and result['workerRowReleased']
                else:
                    required=('realWorkersCalledImportedAndNativeThreadServices','perThreadValues','processWideIndexes',
                              'freeReuseClearsAllThreads','applicationPayloadPreserved','workerTeardownScrubsRows',
                              'tls128AndFls127Exhaustion','foreignAndDescriptorRangesRejected','unsupportedWorkerServicesRejected')
                    assert all(result[n]is True for n in required)
                assert result['gameExecuted']is False
                report['checks'].append({'name':name,'optimization':level,**result})
        # Regressions use freshly compiled current core/backend, not old objects.
        common=[]
        for name in ('PreparedPE.c','PreparedWin32.c'):
            obj=out/(Path(name).stem+'.o');run(['xcrun','clang',*flags,'-O1','-c',ROOT/'jsnow/Windows'/name,'-o',obj],name+'-build');common.append(obj)
        report['regressions']={}
        for name,test,objects in [('fls','PreparedFlsChecks.c',common+graphics),('memory','PreparedMemoryProtectionChecks.c',common[:1]),
                                  ('write-buffer','PreparedWriteBufferChecks.c',common+graphics)]:
            binary=out/(name+'-regression')
            run(['xcrun','clang',*flags,'-O1',ROOT/'Tests'/test,*objects,*frameworks,'-o',binary],name+'-regression-build')
            report['regressions'][name]=json.loads(run([binary],name+'-regression-run'))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();objects=[]
        for source in [*[ROOT/'jsnow/Windows'/n for n in ('PreparedPE.c','PreparedWin32.c')],out/'valid-prepared/PreparedProgram.c']:
            obj=out/(source.stem+'-arm64.o')
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
                 '-I',ROOT/'jsnow/Windows','-c',source,'-o',obj],source.stem+'-arm64');objects.append(obj)
        archive=out/'libJsnowThreadServices-arm64.a'
        run(['xcrun','libtool','-static','-o',archive,*objects],'arm64-archive')
        report['arm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'arm64-info').strip();report['arm64CompilationOnly']=True
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['status']='RESTRICTED_WORKER_TLS_FLS_SERVICES_AND_REJECTIONS_VERIFIED_NOT_GTA_OR_THREADPOOL'
        report['artifactsSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}
    except BaseException as error:report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW THREAD SERVICES DONE '+report['status']+' lane released\n')
    print(json.dumps({'status':report['status'],'checks':report['checks'],'regressions':report['regressions']}))

if __name__=='__main__':main()
