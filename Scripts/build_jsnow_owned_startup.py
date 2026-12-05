#!/usr/bin/env python3
"""Prepare/compile and observe a bounded startup slice of an original owned PE.

Actual code semantics execute in JSNOW's checked native runtime on this Mac.
This does not produce game frames, launch a Windows process, use a phone or
qualify game compatibility/performance. Unsupported code/services remain stops.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import math
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare


def sha(path):
    digest=hashlib.sha256()
    with path.open('rb') as handle:
        while data:=handle.read(1048576):digest.update(data)
    return digest.hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--instruction-ceiling',type=int,default=100000)
    parser.add_argument('--watch-rva',type=lambda value:int(value,0),help='Optional read-only image probe, replaces the eighth generic probe')
    parser.add_argument('--scan-work-evidence',type=Path,help='Explicit evidence-bound longer diagnostic, stops before the known scan comparison')
    parser.add_argument('--reader-proof',type=Path,help='Native isolated original-reader tail/exit proof required by scan profile')
    parser.add_argument('--timing-evidence',type=Path,help='Measured target-observer prefix timing; enables retained progress and at most 1M post-comparison instructions')
    parser.add_argument('--reuse-native-objects',type=Path,help='Local source-verified prepared object cache, bound by timing evidence')
    args=parser.parse_args()
    ceiling=64000000;deadline=45;scan=None;reader=None
    if args.scan_work_evidence:
        scan=json.loads(args.scan_work_evidence.read_text())
        if not args.reader_proof:raise ValueError('Native reader proof required')
        reader=json.loads(args.reader_proof.read_text())
        if scan['status']!='ORIGINAL_RANGE_STREAM_PREFIX_SUM_MATCHES_JSNOW_AND_CONDITIONED_CPU' or reader['status']!='ACTUAL_NATIVE_ORIGINAL_READER_MATCHES_ISOLATED_REFERENCE_NOT_GAMEPLAY':raise ValueError('Completed scan/reader evidence required')
        if scan['analysisSourceSHA256']!=sha(ROOT/'Scripts/analyze_jsnow_startup_stream.py'):raise ValueError('Scan analysis source changed')
        if any(sha(ROOT/n)!=h for n,h in reader['sourceSHA256'].items()):raise ValueError('Reader source changed')
        if not scan['offlineWholeScan']['valuesMatch'] or scan['offlineWholeScan']['resultInjected'] or scan['workBounds']['wholePassFitsExistingCeiling']:raise ValueError('Explicit scan work justification required')
        if args.watch_rva!=0x3bc39b2 or scan['offlineWholeScan']['comparisonInstructionAddress']!='0x14354c60c':raise ValueError('Exact observed scan profile required')
        ceiling=1600000000;deadline=420
    timing=None;cache=None
    if args.timing_evidence:
        if not scan:raise ValueError('Timing profile requires explicit scan evidence')
        timing=json.loads(args.timing_evidence.read_text())
        if timing['status']!='TARGET_OBSERVER_BASELINE_REPRODUCED_WITH_MEASURED_OVERHEAD' or timing['instructionCeiling']!=64000000 or timing['result']['nativeInstructions']!=64000000:raise ValueError('Measured complete prefix required')
        if not 0<timing['elapsedSeconds']<60 or timing['gameSHA256']!=scan['gameSHA256']:raise ValueError('Invalid timing evidence')
        # Original prefix timing plus 50% allowance for later range/section costs;
        # retain a hard maximum and an internal limit that emits final state.
        deadline=min(900,max(600,math.ceil(timing['elapsedSeconds']*25*1.5)))
    if args.reuse_native_objects:
        if not timing:raise ValueError('Timing-bound object identities required')
        cache=args.reuse_native_objects.resolve();cache.relative_to(ROOT/'Reports/local')
        cached=json.loads((cache/'receipt.json').read_text())
        if sha(cache/'receipt.json')!=timing['sourceReceiptSHA256'] or sha(cache/'owned-startup')!=timing['hostSHA256']:raise ValueError('Cached build identity changed')
        for n,h in cached['sourceSHA256'].items():
            if n.startswith('jsnow/') and sha(ROOT/n)!=h:raise ValueError('Cached runtime/compiler source differs')
        for n,h in timing['nativeObjectsSHA256'].items():
            if sha(cache/n)!=h:raise ValueError('Cached object changed')
    if not 1<=args.instruction_ceiling<=ceiling:raise ValueError('Bounded execution ceiling required')
    busy={'clang','clang++','swiftc','swift-frontend','xcodebuild','make','cmake','ld'}
    if any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):
        raise ValueError('Build lane occupied')
    game=args.input.resolve();output=args.output.resolve();output.relative_to(ROOT/'Reports/local')
    if game.stat().st_size>128*1024*1024:raise ValueError('Bounded original executable required')
    output.mkdir(parents=True,exist_ok=False)
    receipt={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'gameSHA256':sha(game),
             'commands':[],'sourceSHA256':{},'phoneUsed':False,'gameplayQualified':False,'fpsQualified':False,
             'AAAQualified':False,'longSessionHeatQualified':False,'originalGameStartupExecuted':False}
    receipt['startupProcessDeadlineSeconds']=deadline
    if scan:
        if receipt['gameSHA256']!=scan['gameSHA256'] or receipt['gameSHA256']!=reader['gameSHA256']:raise ValueError('Scan input identity differs')
        receipt['longerObservationJustification']={'scanEvidenceSHA256':sha(args.scan_work_evidence),'readerProofSHA256':sha(args.reader_proof),
            'selectedBytes':scan['selectedBytes'],'callerOnlyInstructionLowerBound':scan['workBounds']['callerOnlyInstructionLowerBound'],
            'priorObservedInstructions':64000000,'priorConsumedBytes':scan['checkpoint']['selectedBytesConsumed'],
            'goal':'Stop before original scan comparison; do not skip it or inject any result',
            'instructionCeiling':args.instruction_ceiling,'startupProcessDeadlineSeconds':deadline}
        if timing:receipt['longerObservationJustification'].update(timingEvidenceSHA256=sha(args.timing_evidence),measured64MillionSeconds=timing['elapsedSeconds'],internalDeadlineSeconds=deadline-15,followupInstructionLimit=1000000)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as log:log.write('\nJSNOW OWNED STARTUP '+receipt['startedUTC']+' sole sequential native lane '+output.name+'\n')
    def run(command,name,timeout=120):
        command=list(map(str,command));receipt['commands'].append(command)
        progress=(output/'startup-progress.log').open('w') if name=='startup' else None
        process=subprocess.Popen(command,cwd=ROOT,stdout=subprocess.PIPE,stderr=progress if progress else subprocess.PIPE,text=True,start_new_session=True)
        try:stdout,stderr=process.communicate(timeout=timeout)
        except BaseException:
            os.killpg(process.pid,signal.SIGKILL);stdout,stderr=process.communicate()
            (output/(name+'.log')).write_text(stdout+(stderr or ''));raise
        finally:
            if progress:progress.close()
        stderr=stderr or ''
        (output/(name+'.log')).write_text(stdout+stderr)
        if process.returncode:raise RuntimeError(name+' failed: '+stderr[-2000:])
        return stdout.strip()
    try:
        blink=ROOT/'ThirdParty/downloads/blink-interpreter'
        archive=blink/'o/opt/blink/blink.a';receipt['decoderArchiveSHA256']=sha(archive)
        decoder=output/'decode-pe'
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-iquote',blink,
             ROOT/'jsnow/Compiler/DecodeBlocks.c',archive,'-pthread','-lm','-o',decoder],'decoder')
        receipt['decoderSHA256']=sha(decoder)
        prepared=output/'prepared'
        manifest=prepare(game,decoder,prepared,backend_imports=True,partial=True,maximum_instructions=65536,large_image=True,entry_startup=True)
        if args.watch_rva is not None and not 0<=args.watch_rva<manifest['imageBytes']:raise ValueError('Image watch outside logical bytes')
        receipt['watchedImageRVA']=args.watch_rva
        receipt['sourceSHA256'].update(manifest['sourceSHA256'])
        own=['jsnow/Windows/PreparedWin32.c','jsnow/Windows/PreparedWin32.h','jsnow/Windows/PreparedGDI.c','jsnow/Windows/PreparedGDI.h',
             'jsnow/Windows/PreparedBackendRouter.c','jsnow/Windows/PreparedBackendRouter.h','jsnow/Windows/PreparedText.m',
             'Tests/PreparedOwnedStartup.c','Tests/PreparedStartupObserver.c','Tests/PreparedStartupObserver.h','Scripts/build_jsnow_owned_startup.py']
        receipt['sourceSHA256'].update({name:sha(ROOT/name) for name in own})
        for name in receipt['sourceSHA256']:
            target=output/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/name).read_bytes())
        if scan:
            (output/'scan-work-evidence.json').write_bytes(args.scan_work_evidence.read_bytes())
            (output/'native-reader-proof.json').write_bytes(args.reader_proof.read_bytes())
        if timing:(output/'timing-evidence.json').write_bytes(args.timing_evidence.read_bytes())
        if cache:
            cached_manifest=json.loads((cache/'prepared/manifest.json').read_text())
            if cached_manifest['translationUnits']!=manifest['translationUnits'] or cached_manifest['binaryAssets']!=manifest['binaryAssets']:raise ValueError('Cached generated source differs')
            receipt['nativeObjectCache']={'folder':str(cache.relative_to(ROOT)),'timingEvidenceSHA256':sha(args.timing_evidence),'objects':{}}
        flags=['-std=c11','-O1','-gline-tables-only','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-omit-frame-pointer','-I',ROOT/'jsnow/Windows']
        objects=[]
        for name in manifest['translationUnits']:
            obj=output/(Path(name).stem+'.o')
            options=[*flags,'-Djn_prepared_budget=jn_startup_observed_budget'] if Path(name).suffix!='.S' else ['-Wa,-I'+str(prepared)]
            if cache:
                original=cache/obj.name
                if sha(original)!=timing['nativeObjectsSHA256'][obj.name]:raise ValueError('Cached object changed during preparation')
                shutil.copyfile(original,obj);receipt['nativeObjectCache']['objects'][obj.name]=sha(obj)
            else:run(['xcrun','clang',*options,'-c',prepared/name,'-o',obj],Path(name).stem)
            objects.append(obj)
        host=output/'owned-startup'
        run(['xcrun','clang',*flags,*objects,*[ROOT/name for name in own if name.endswith(('.c','.m'))],
             ROOT/'jsnow/Windows/PreparedPE.c','-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread','-o',host],'host-build')
        if timing:
            check=json.loads(run([host,game.name,100000,args.watch_rva,manifest['entryRVA'],3,1000],'target-continuation-check',timeout=10))
            if not check['observationTargetReached'] or check['targetInstructions'] or check['nativeInstructions']!=1000 or check['observationWallLimitReached']:raise ValueError('Diagnostic continuation check failed')
            wall=json.loads(run([host,game.name,args.instruction_ceiling,args.watch_rva,0x354c60c,1,0],'wall-limit-check',timeout=10))
            if not wall['observationWallLimitReached'] or wall['observationTargetReached'] or not wall['sliceSamples'] or wall['nativeInstructions']>=args.instruction_ceiling:raise ValueError('Wall-limit final-state check failed')
            receipt['diagnosticChecks']={'targetStopsBeforeFirstInstruction':True,'continuationExecutesExactly1000OriginalInstructions':True,'wallLimitPreservesFinalGuestState':True}
        startup=[host,game.name,args.instruction_ceiling]
        if args.watch_rva is not None:startup.append(args.watch_rva)
        if scan:startup.append(0x354c60c)
        if timing:startup.extend([deadline-15,1000000])
        result=json.loads(run(startup,'startup',timeout=deadline))
        if result['interpreterInstructions'] or result['nativeInstructions']>args.instruction_ceiling:raise ValueError('Execution scope violated')
        receipt.update(result=result,originalGameStartupExecuted=True,
            preparedInstructions=manifest['reachableInstructions'],unsupportedInstructions=manifest['unsupportedInstructions'],hostSHA256=sha(host),
            manifestSHA256=sha(prepared/'manifest.json'))
        # Native iOS compilation is separate evidence from the Mac observation.
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk');ios=[]
        for name in manifest['translationUnits']:
            obj=output/(Path(name).stem+'-ios.o')
            options=['-target','arm64-apple-ios18.0','-isysroot',sdk,'-Wall','-Wextra','-Werror']
            options+=['-Wa,-I'+str(prepared)] if Path(name).suffix=='.S' else ['-std=c11','-O0','-I',ROOT/'jsnow/Windows']
            run(['xcrun','clang',*options,'-c',prepared/name,'-o',obj],Path(name).stem+'-ios');ios.append(obj)
        for name in ['jsnow/Windows/PreparedPE.c',*[name for name in own if name.startswith('jsnow/') and name.endswith(('.c','.m'))]]:
            obj=output/(Path(name).stem+'-ios.o')
            run(['xcrun','clang','-target','arm64-apple-ios18.0','-isysroot',sdk,'-Wall','-Wextra','-Werror',
                 '-std=c11','-O0','-I',ROOT/'jsnow/Windows','-c',ROOT/name,'-o',obj],Path(name).stem+'-ios');ios.append(obj)
        run(['xcrun','libtool','-static','-o',output/'libOwnedStartup-ios.a',*ios],'ios-archive')
        receipt['iosArchiveSHA256']=sha(output/'libOwnedStartup-ios.a')
        if sha(game)!=receipt['gameSHA256'] or any(sha(ROOT/name)!=digest for name,digest in receipt['sourceSHA256'].items()):
            raise ValueError('Input/source changed during observation')
        if sha(archive)!=receipt['decoderArchiveSHA256']:raise ValueError('Decoder archive changed')
        receipt['status']='ORIGINAL_OWNED_PE_NATIVE_STARTUP_OBSERVED'
    except BaseException as error:
        receipt['failure']=type(error).__name__+': '+str(error);raise
    finally:
        receipt['finishedUTC']=datetime.now(timezone.utc).isoformat()
        (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with lane.open('a') as log:log.write('JSNOW OWNED STARTUP DONE '+receipt['status']+' lane released\n')
    summary={key:receipt[key] for key in ('status','preparedInstructions')}
    summary['result']={key:value for key,value in receipt['result'].items() if key not in ('sliceSamples','apiTrace')}
    summary['sliceSampleCount']=len(receipt['result'].get('sliceSamples',[]))
    summary['apiTraceCount']=len(receipt['result'].get('apiTrace',[]));print(json.dumps(summary))


if __name__=='__main__':main()
