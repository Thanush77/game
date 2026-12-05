#!/usr/bin/env python3
"""Qualify only 32768 -> 40960 recorder slots from the actually compiled input.

Root owns invocation/builds. This program never starts the game or a device.
The old truncated run remains INCOMPLETE; capacity proof cannot repair its tail.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
FAILURE=BASE/'gta-object16-startup-v1'
PRIOR_PROOF=BASE/'table-trace-capacity-qualified-v1'
OLD_LIMIT,NEW_LIMIT,MAIN_LIMIT=32768,40960,67108864


def require(value,message):
    if not value:raise ValueError(message)


def sha(path):
    with Path(path).open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def read(path,expected=None):
    data=Path(path).read_bytes()
    require(expected is None or hashlib.sha256(data).hexdigest()==expected,'input-digest:'+str(path))
    return json.loads(data)


def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()


def includes(command):
    result=[];index=0
    while index<len(command):
        arg=command[index]
        require(not arg.startswith('@') and arg not in ('-include','-imacros','-iquote') and
                not arg.startswith(('-include=','-imacros=','-iquote=')), 'unmodeled-header-command-option')
        require('JN_STARTUP_API_LIMIT' not in arg,'command-capacity-override')
        if arg=='-I':
            require(index+1<len(command),'missing-include-directory');result.append(Path(command[index+1]));index+=2
        elif arg.startswith('-I'):
            result.append(Path(arg[2:]));index+=1
        else:index+=1
    return result


def resolve_header(source,name,directories):
    require(re.fullmatch('[A-Za-z0-9_.]+',name) is not None,'literal-local-header-required')
    found=next((folder/name for folder in [source.parent,*directories]if(folder/name).is_file()),None)
    require(found is not None,'unresolved-header:'+name)
    return found.resolve()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve();out.relative_to(BASE);require(not out.exists(),'fresh-output-required')
    failure_sha=sha(FAILURE/'receipt.json');failure=read(FAILURE/'receipt.json',failure_sha)
    require(failure['status']=='INCOMPLETE' and failure.get('failure') and failure['stage']=='guest-stopped-post-stop-diagnostics','actual-incomplete-capture-required')
    raw=read(FAILURE/'reentry.stdout',failure['artifactSHA256']['reentry.stdout'])
    require(raw==failure['result'],'saved-main-capture-binding')
    require(raw['status']==10 and raw['resumeAddress']=='0x140746c34' and raw['apiTraceTruncated'] is True,
            'actual-trace-exhaustion-required')
    require(raw['nativeInstructions']==14504281463 and raw['apiCalls']==32922 and
            not raw['interpreterInstructions'] and not raw['observationWallLimitReached'] and len(raw['apiTrace'])==OLD_LIMIT,
            'actual-exhausted-boundary-binding')
    proof_sha=sha(PRIOR_PROOF/'receipt.json');proof=read(PRIOR_PROOF/'receipt.json',proof_sha)
    require(proof['status']=='TABLE_TRACE_CAPACITY_PRESERVES_OBSERVATION_AND_REJECTION_SEMANTICS_NOT_GAMEPLAY' and
            proof['candidateCapacity']==OLD_LIMIT,'prior-observer-proof')
    require(proof_sha==failure['observerCapacityQualificationSHA256'],'failure-observer-proof-binding')
    links=[c for c in failure['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup']
    require(len(links)==1,'one-actual-link-command-required');command=links[0];directories=includes(command)
    sources=[Path(p)for p in command if p.endswith('PreparedStartupObserverExpanded.c')]
    consumers=[Path(p)for p in command if p.endswith('OwnedStartupConsumer.c')]
    require(len(sources)==len(consumers)==1,'actual-observer-and-consumer-required')
    actual_source,consumer=sources[0],consumers[0]
    header=resolve_header(actual_source,'PreparedStartupObserverExpanded.h',directories)
    consumer_header=resolve_header(consumer,'PreparedStartupObserverExpanded.h',directories)
    require(header==consumer_header,'observer-consumer-header-mismatch')
    require(sha(header)==proof['candidateHeaderSHA256'] and sha(actual_source)==proof['candidateSourceSHA256'],
            'actually-compiled-observer-proof-binding')
    owner=actual_source.parents[2];owner_sha=sha(owner/'receipt.json');owner_receipt=read(owner/'receipt.json',owner_sha)
    for path in (header,actual_source):
        require(sha(path)==owner_receipt['artifactSHA256'][str(path.relative_to(owner))],'actual-observer-owner-binding')
    original_header=header.read_text();original_source=actual_source.read_bytes()
    old_define='#define JN_STARTUP_API_LIMIT 32768U'
    new_define='#define JN_STARTUP_API_LIMIT 40960U'
    require(original_header.count(old_define)==1,'actual-32768-definition-required')
    candidate=original_header.replace(old_define,new_define)
    require(candidate.replace(new_define,old_define)==original_header and candidate.count(new_define)==1,'capacity-only-derivation')
    require(original_source.startswith(b'#include "PreparedStartupObserverExpanded.h"\n'),'actual-source-include')
    require('JNStartupObserver *observer=calloc(1,sizeof(*observer));if(!observer)return 8;'in consumer.read_text(),
            'actual-consumer-must-use-checked-heap-allocation')
    public_header=resolve_header(header,'PreparedPE.h',directories)
    address_header=resolve_header(actual_source,'PreparedAddressSpace.h',directories)
    for name,path in (('jsnow/Windows/PreparedPE.h',public_header),('jsnow/Windows/PreparedAddressSpace.h',address_header)):
        require(sha(path)==proof['sourceSHA256'][name],'unchanged-observer-public-header:'+name)
    driver_name='Scripts/replay_jsnow_object16.py'
    driver=next((p for p in (FAILURE/'sources'/driver_name,ROOT/driver_name)
                 if p.is_file() and sha(p)==failure['sourceSHA256'][driver_name]),None)
    require(driver is not None,'actual-driver-source-binding')
    driver_text=driver.read_text()
    require('if len(buffer) > 67108864:'in driver_text and 'Bounded main observation exceeds64MiB'in driver_text,
            'unchanged-64MiB-main-bound-required')
    prior_inputs={}
    for name in ('Tests/PreparedStartupObserverChecks.c','Tests/PreparedNativeObservationChecks.c','Tests/PreparedStartupObserver.h'):
        path=PRIOR_PROOF/'sources'/name
        require(sha(path)==proof['artifactSHA256']['sources/'+name],'prior-fixture-artifact:'+name)
        prior_inputs[name]=path
    # The historical proof already moved this large fixture to static storage.
    require('static JNStartupObserver observer;'in prior_inputs['Tests/PreparedStartupObserverChecks.c'].read_text(),
            'qualified-static-fixture-storage-required')
    preparation=BASE/'gta-object16-code-v1/receipt.json'
    require(sha(preparation)==failure['preparedReceiptSHA256'],'actual-preparation-binding')
    own=[Path(__file__).resolve(),ROOT/'Tests/PreparedObject16TraceCapacityChecks.c']
    input_paths={*own,header,actual_source,consumer,public_header,address_header,driver,*prior_inputs.values()}
    input_hashes={str(p.relative_to(ROOT)):sha(p)for p in sorted(input_paths)}
    main_bytes=(FAILURE/'reentry.stdout').stat().st_size
    record_sizes=[len(json.dumps(call,separators=(',',':')).encode())for call in raw['apiTrace']]
    compact_trace_bytes=sum(record_sizes)+len(record_sizes)-1
    other_main_bytes=main_bytes-compact_trace_bytes
    projected=main_bytes+(NEW_LIMIT-OLD_LIMIT)*(max(record_sizes)+1)
    require(main_bytes<MAIN_LIMIT and projected<MAIN_LIMIT,'observed-prefix-capacity-projection-exceeds-main-bound')
    bounds={key:failure[key]for key in ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions')}
    require(bounds==dict(instructionCeiling=18000000000,nativeWallSeconds=1485,processDeadlineSeconds=1500,targetFollowupInstructions=4000000),
            'retained-runtime-bounds')
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    require(not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()),
            'sole-build-lane-required')
    out.mkdir()
    report=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
                actualIncompleteCaptureReceiptSHA256=failure_sha,captureReceiptSHA256=failure_sha,
                actualMainCaptureSHA256=failure['artifactSHA256']['reentry.stdout'],
                actualPreparationReceiptSHA256=failure['preparedReceiptSHA256'],
                priorObserverQualificationSHA256=proof_sha,actualObserverOwnerReceiptSHA256=owner_sha,
                actualCompileCommand=command,actualCompileCommandSHA256=hashlib.sha256(encoded(command)).hexdigest(),
                actualObserverSource=str(actual_source),actualObserverHeader=str(header),actualConsumerHeader=str(consumer_header),
                originalCapacity=OLD_LIMIT,candidateCapacity=NEW_LIMIT,originalTraceRecords=OLD_LIMIT,
                actualAPIDispatches=raw['apiCalls'],actualResumeAddress=raw['resumeAddress'],
                onlyObserverCapacityChanged=True,observerSourceByteIdentical=True,
                diagnosticDataStructureLayoutChanged=True,guestRuntimeChanged=False,
                runtimeInstructionAndTimeBounds=bounds,nativeExecutionLimitsChanged=False,
                oldTruncatedRunRemainsIncomplete=True,missingTailReconstructed=False,
                actualOriginalRunPerformed=False,guestExecuted=False,phoneUsed=False,
                sourceSHA256={str(p.relative_to(ROOT)):sha(p)for p in own},inputSHA256=input_hashes,
                jsonSafety=dict(mainObservationLimitBytes=MAIN_LIMIT,mainLimitUnchanged=True,
                    actualMainBytes=main_bytes,observedCompactMaximumRecordBytes=max(record_sizes),
                    observedNonTraceAndFormattingBytes=other_main_bytes,
                    projectionAtObservedMaximumRecordBytes=projected,
                    projectionRequiresFutureRecordsNoLargerThanObservedMaximum=True,
                    allFuturePayloadsProvenToFit=False,
                    retainedOversizeMainBehavior='fail-closed; no truncation accepted as a completed audit'),
                commands=[],checks=[])
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(arguments,label):
        arguments=list(map(str,arguments));report['commands'].append(arguments)
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:
            subprocess.run(arguments,cwd=ROOT,stdout=stdout,stderr=stderr,check=True,timeout=180)
        return out/(label+'.stdout')
    with lane.open('a')as log:log.write('\nJSNOW OBJECT16 TRACE CAPACITY sole qualification lane '+out.name+'\n')
    try:
        for name,expected in input_hashes.items():
            source=ROOT/name;require(sha(source)==expected,'input-changed-before-freeze:'+name)
            target=out/'inputs'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(source.read_bytes())
        tests=out/'sources/Tests';headers=out/'sources/jsnow/Windows'
        tests.mkdir(parents=True);headers.mkdir(parents=True)
        for name,path in prior_inputs.items():(tests/Path(name).name).write_bytes(path.read_bytes())
        (tests/'PreparedObject16TraceCapacityChecks.c').write_bytes(own[1].read_bytes())
        (tests/'PreparedStartupObserverExpanded.c').write_bytes(original_source)
        (tests/'PreparedStartupObserverExpanded.h').write_text(candidate)
        baseline=out/'baseline-observer.h';baseline.write_text(original_header)
        (headers/'PreparedPE.h').write_bytes(public_header.read_bytes())
        (headers/'PreparedAddressSpace.h').write_bytes(address_header.read_bytes())
        require((tests/'PreparedStartupObserverExpanded.c').read_bytes()==original_source,'candidate-source-changed')
        require((tests/'PreparedStartupObserverExpanded.h').read_text().replace(new_define,old_define)==baseline.read_text(),
                'candidate-header-extra-change')
        report['baselineHeaderSHA256']=sha(baseline)
        report['candidateHeaderSHA256']=sha(tests/'PreparedStartupObserverExpanded.h')
        report['candidateSourceSHA256']=sha(tests/'PreparedStartupObserverExpanded.c')
        for level in ('O1','O3'):
            flags=['xcrun','clang','-std=c11','-'+level,'-Wall','-Wextra','-Werror',
                   '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',headers,'-I',tests]
            for fixture in ('PreparedStartupObserverChecks','PreparedNativeObservationChecks'):
                observations={}
                for version,selected in (('baseline',baseline),('candidate',tests/'PreparedStartupObserverExpanded.h')):
                    label=level+'-'+fixture+'-'+version;binary=out/label
                    run([*flags,'-include',selected,tests/(fixture+'.c'),tests/'PreparedStartupObserverExpanded.c','-o',binary],label+'-build')
                    observations[version]=[json.loads(line)for line in run([binary],label+'-run').read_text().splitlines()]
                require(observations['baseline']==observations['candidate'] and len(observations['candidate'])==2,'existing-observer-regression:'+fixture)
                checks=observations['candidate'][0]
                require(all(value is True for key,value in checks.items()if key!='guestCodeExecuted'),'existing-observer-control-failed')
                require(not observations['candidate'][1]['apiTraceTruncated'],'small-fixture-truncation')
                report['checks'].append(dict(optimization=level,fixture=fixture,
                    baselineAndCandidateResultsIdentical=True,dispatchBarrierErrorsStringsStackAndOverflowRetained=True))
            capacity_results={}
            for version,selected,capacity in (('baseline',baseline,OLD_LIMIT),('candidate',tests/'PreparedStartupObserverExpanded.h',NEW_LIMIT)):
                label=level+'-real-slots-'+version;binary=out/label
                run([*flags,'-include',selected,tests/'PreparedObject16TraceCapacityChecks.c',tests/'PreparedStartupObserverExpanded.c','-o',binary],label+'-build')
                output=run([binary],label+'-run');lines=output.read_bytes().splitlines()
                require(len(lines)==2,'real-slot-fixture-json-lines')
                summary,serialized=map(json.loads,lines)
                require(summary['capacity']==summary['recorded']==capacity and summary['newlyAvailableSlotsRecorded']==capacity-OLD_LIMIT,
                        'real-slot-count')
                require(summary['tailCases']==12 and summary['oldBoundaryLastChecked'] and
                        summary['newBoundaryFirstChecked']==(capacity>OLD_LIMIT) and summary['realExhaustionDispatchAndRejection'] and
                        summary['barrierAfterRealExhaustion'] and summary['canariesPreserved'] and not summary['guestExecuted'],
                        'real-slot-fixture-control')
                calls=serialized['apiTrace']
                require(serialized['apiTraceTruncated'] and len(calls)==capacity and calls[-1]['call']==capacity,
                        'real-slot-serializer-count')
                require(calls[OLD_LIMIT-1]['call']==OLD_LIMIT,'last-old-slot-not-serialized')
                if capacity>OLD_LIMIT:
                    require(calls[OLD_LIMIT]['call']==OLD_LIMIT+1 and calls[OLD_LIMIT]['function']=='VirtualQuery' and
                            calls[OLD_LIMIT]['outputBefore']['readable'] and calls[OLD_LIMIT]['outputAfter']['readable'],
                            'first-new-slot-not-serialized')
                require(calls[-2]['invocationWithheld'] and not calls[-2]['handled'],'new-tail-barrier-not-serialized')
                require(len(lines[1])+other_main_bytes<MAIN_LIMIT,'owned-filled-main-projection-over64MiB')
                require(0<summary['observerBytes']<=128*1024*1024 and summary['heapBytes']>=summary['observerBytes'],
                        'recorder-heap-size-bound')
                summary['serializedTraceBytes']=len(lines[1]);summary['withObservedNonTraceBytes']=len(lines[1])+other_main_bytes
                capacity_results[version]=summary
                del calls,serialized,lines
            baseline_size=capacity_results['baseline']['observerBytes'];candidate_size=capacity_results['candidate']['observerBytes']
            require(baseline_size==proof['candidateRecorderBytes'] and candidate_size==baseline_size+(NEW_LIMIT-OLD_LIMIT)*capacity_results['candidate']['callBytes'],
                    'capacity-only-recorder-size')
            report['candidateRecorderBytes']=candidate_size
            report['checks'].append(dict(optimization=level,fixture='PreparedObject16TraceCapacityChecks',**capacity_results))
        require(all(sha(ROOT/name)==expected for name,expected in input_hashes.items()),'qualified-input-changed')
        require(sha(FAILURE/'receipt.json')==failure_sha and sha(PRIOR_PROOF/'receipt.json')==proof_sha,'bound-receipt-changed')
        report['status']='OBJECT16_40960_REAL_RECORDING_SLOTS_AND_UNCHANGED_OBSERVER_BEHAVIOR_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as log:log.write('JSNOW OBJECT16 TRACE CAPACITY DONE '+report['status']+' lane released\n')
    print(json.dumps({key:report[key]for key in ('status','candidateCapacity','candidateRecorderBytes','checks')}))


if __name__=='__main__':main()
