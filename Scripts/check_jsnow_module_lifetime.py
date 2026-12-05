#!/usr/bin/env python3
"""Qualify internal module/deferred-release ownership, not Windows worker execution."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):raise ValueError('Sole build lane occupied')
    names=['jsnow/Windows/PreparedModuleLifetime.c','jsnow/Windows/PreparedModuleLifetime.h',
           'Tests/PreparedModuleLifetimeChecks.c','Scripts/check_jsnow_module_lifetime.py']
    previous=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-native-observer-v2/receipt.json'
    old=json.loads(previous.read_text())
    unchanged=['jsnow/Windows/'+n for n in ['PreparedPE.c','PreparedPE.h','PreparedWin32.c','PreparedWin32.h','PreparedAddressSpace.h']]
    if old.get('failure') or any(sha(ROOT/n)!=old['sourceSHA256'][n] for n in unchanged):raise ValueError('Original runtime sources changed')
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    report={'status':'INCOMPLETE','sourceSHA256':{n:sha(ROOT/n) for n in names},'commands':[],
            'lastOriginalReceiptSHA256':sha(previous),'unchangedRuntimeSHA256':{n:sha(ROOT/n) for n in unchanged},
            'scope':'serialized internal loader/dispatcher bookkeeping with trusted post-attach/post-callback/post-detach/post-unmap preconditions',
            'guestFacingWindowsAPIRegistered':False,'linkedToCurrentGTAExecution':False,'actualWindowsDllExecuted':False,
            'guestWorkerExecuted':False,'originalGTAReplayed':False,'gameplayQualified':False,'phoneUsed':False,
            'cachePolicyImplemented':False,
            'references':['https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-freelibrarywhencallbackreturns',
                          'https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-freelibrary',
                          'https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getmodulehandlew']}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW MODULE LIFETIME sole sequential lane '+out.name+'\n')
    def run(command,name):
        command=list(map(str,command));report['commands'].append(command)
        result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=120)
        (out/(name+'.log')).write_text(result.stdout+result.stderr);result.check_returncode();return result.stdout
    try:
        for name in names:
            copy=out/'sources'/name;copy.parent.mkdir(parents=True,exist_ok=True);copy.write_bytes((ROOT/name).read_bytes())
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-fno-omit-frame-pointer','-pthread']
        report['checks']=[]
        required=['borrowDoesNotAcquire','oneReferenceTransferred','ordinaryReleaseCannotStealDeferredReference',
                  'callbackCompletionExactlyOnce','detachBeforeUnmap','staleForeignAndWrongWorkerRejected',
                  'rejectionStateAndOutputsPreserved','mappingGenerationNotReused','privateCeilingFaultsPreserveObligations',
                  'hostCallbackBodyReturnedBeforeCompletion']
        for optimization in ['O1','O3']:
            binary=out/('lifetime-'+optimization)
            run(['xcrun','clang',*flags,'-'+optimization,ROOT/'Tests/PreparedModuleLifetimeChecks.c','-o',binary],optimization+'-build')
            checks=json.loads(run([binary],optimization+'-run'))
            if not all(checks.get(k) is True for k in required):raise ValueError('Incomplete ownership checks')
            if (checks['hostMappingCallbacks'],checks['hostMappingUnmaps'],checks['allocatorIdentitiesChecked'])!=(1,1,3072):raise ValueError('Missing teardown/allocator checks')
            if any(checks[k] for k in ['actualWindowsDllExecuted','guestWorkerExecuted','gameExecuted']):raise ValueError('Scope overstated')
            report['checks'].append({'optimization':optimization,**checks})
        header=ROOT/'jsnow/Windows/PreparedModuleLifetime.h'
        run(['xcrun','clang++','-std=c++17','-Wall','-Wextra','-Werror','-x','c++','-fsyntax-only',header],'cxx-header')
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'ios-sdk').strip()
        obj=out/'PreparedModuleLifetime-arm64.o';archive=out/'libJsnowModuleLifetime-arm64.a'
        run(['xcrun','clang','-target','arm64-apple-ios18.0','-isysroot',sdk,'-std=c11','-O2','-Wall','-Wextra','-Werror','-c',ROOT/names[0],'-o',obj],'arm64-build')
        run(['xcrun','libtool','-static','-o',archive,obj],'arm64-archive')
        report['arm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'arm64-info').strip()
        report['arm64CompilationOnly']=True
        if any(sha(ROOT/n)!=h for n,h in {**report['sourceSHA256'],**report['unchangedRuntimeSHA256']}.items()):raise ValueError('Sources changed during checks')
        report['status']='INTERNAL_MODULE_REFERENCE_AND_DEFERRED_RELEASE_LIFETIME_VERIFIED_NOT_WINDOWS_LOADER_OR_WORKER_INTEGRATION'
        report['artifactsSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}
    except BaseException as error:report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW MODULE LIFETIME DONE '+report['status']+' lane released\n')
    print(json.dumps({'status':report['status'],'checks':report['checks'],'arm64CompilationOnly':report.get('arm64CompilationOnly',False)}))

if __name__=='__main__':main()
