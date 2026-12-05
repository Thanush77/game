#!/usr/bin/env python3
"""Acquire missing original inputs using the existing sealed host, without relinking.

Original entry is replayed under unchanged limits. The only new observations
are bounded paired image reads after the guest's final irreversible stop.
"""
import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import time

import check_jsnow_constructor_batch_model as core
from jsnow_header_dependency_requests import plan,validate_plan
from replay_jsnow_initializer_followup import compare_prefix
from check_jsnow_initializer_followup_api_tail import records as compare253
from check_jsnow_field_reset_api_tail import records as compare56
from check_jsnow_record_array_api_tail import records as compare593

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
PRIOR=BASE/'gta-record-array-startup-v1'


def stamp():return datetime.now(timezone.utc).isoformat()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    before=read(PRIOR/'receipt.json');core.verify_files(PRIOR,before)
    assert before['status']=='ORIGINAL_GTA_RECORD_ARRAY_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    for relative in ('header-dependency-plan-qualified-v1.json','record-array-api-tail-qualified-v1.json'):
        proof=read(BASE/relative);core.verify_files(BASE,proof)
    plan_proof=read(BASE/'header-dependency-plan-qualified-v1.json')
    assert plan_proof['captureReceiptSHA256']==sha(PRIOR/'receipt.json')
    assert plan(before['result'])==plan_proof['plan']
    host=PRIOR/'owned-startup';assert sha(host)==before['hostSHA256']
    original=Path(before['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==before['gameSHA256']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(name.strip()).name in busy for name in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    command=before['commands'][-1]
    assert command[2]==str(host) and command[-1]=='--post-stop-reads'
    report=dict(status='RUNNING_ORIGINAL_GTA_HEADER_DEPENDENCY_ACQUISITION',stage='reentry',
        startedUTC=stamp(),finishedUTC=None,
        previousStartupReceiptSHA256=sha(PRIOR/'receipt.json'),
        manifestSHA256=before['manifestSHA256'],gameSHA256=before['gameSHA256'],
        compiledRuntimeSourceSHA256=before['compiledRuntimeSourceSHA256'],
        actualCompiledSourceRoot=before['actualCompiledSourceRoot'],
        reusedHostPath=str(host),hostSHA256=sha(host),commands=[command],
        sourceSHA256={name:sha(ROOT/name) for name in (
            'Scripts/capture_jsnow_header_dependencies.py','Scripts/jsnow_header_dependency_requests.py',
            'Scripts/jsnow_post_stop_requests.py','Scripts/check_jsnow_record_array_api_tail.py',
            'Scripts/check_jsnow_field_reset_api_tail.py','Scripts/check_jsnow_initializer_followup_api_tail.py')},
        planQualificationSHA256=sha(BASE/'header-dependency-plan-qualified-v1.json'),
        optionalHostQualificationSHA256=before['optionalPostStopHostQualificationSHA256'],
        instructionCeiling=18000000000,nativeWallSeconds=1485,processDeadlineSeconds=1500,
        targetFollowupInstructions=4000000,originalEntryRestarted=True,originalGuestInstructionsSkipped=0,
        compiledRuntimeChanged=False,preparedCodeChanged=False,hostBuildExecuted=False,
        originalGamePatched=False,guestCheckpointRestored=False,sameStopEvidenceAcquisitionOnly=True,
        newExecutionProgress=False,guestExecutionResumed=False,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log';process=awake=None
    def store():(out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    with lane.open('a')as stream:stream.write('\nJSNOW HEADER DEPENDENCIES sole original-entry run lane '+out.name+'\n')
    try:
        store();power=subprocess.check_output(['pmset','-g','batt'],text=True)
        report['hostPowerSourceObservation']=power
        hold=['/usr/bin/caffeinate','-d','-i',*(['-s']if 'AC Power'in power else []),'-w',str(os.getpid())]
        awake=subprocess.Popen(hold,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        report['hostPowerAssertionCommand']=hold;store()
        started=time.monotonic();buffer=bytearray();main_line=None;sent=False
        host_output=out/'host.stdout'
        with host_output.open('wb')as stdout,(out/'reentry.stderr').open('wb')as stderr:
            process=subprocess.Popen(command,cwd=ROOT,stdin=subprocess.PIPE,stdout=stdout,stderr=stderr,start_new_session=True)
            with host_output.open('rb')as published:
                while True:
                    if time.monotonic()-started>1500:raise subprocess.TimeoutExpired(command,1500)
                    block=published.read(1048576)
                    if block:
                        buffer.extend(block)
                        if len(buffer)>67108864:raise ValueError('main observation exceeds64MiB')
                        if not sent and b'\n'in buffer:
                            boundary=buffer.index(b'\n')+1;main_line=bytes(buffer[:boundary]);raw=json.loads(main_line)
                            (out/'reentry.stdout').write_bytes(main_line);report['result']=raw
                            report['stage']='guest-stopped-read-only-diagnostics';store()
                            acquisition=plan(raw);validate_plan(acquisition)
                            (out/'post-stop-request-plan.json').write_text(json.dumps(acquisition,indent=2)+'\n')
                            lines=''.join('READ '+hex(item['address'])+' '+str(item['bytes'])+'\n'for item in acquisition['requests'])
                            process.stdin.write(lines.encode());process.stdin.close();sent=True
                    elif process.poll()is not None:break
                    else:time.sleep(0.1)
            assert process.wait(timeout=5)==0
        report['reentryElapsedSeconds']=time.monotonic()-started
        assert sent and main_line is not None
        trailing=bytes(buffer[len(main_line):]);(out/'post-stop-responses.jsonl').write_bytes(trailing)
        responses=[json.loads(line)for line in trailing.splitlines()]
        closure=responses[-1]
        assert closure['postStopReadsClosure']and closure['closed']and closure['pumpStatus']==0
        assert closure['cpuResultAndSnapshotUnchanged']and not closure['guestExecutionResumed']
        accepted=[item for item in responses if item.get('accepted')]
        assert len(accepted)==closure['requests']==5
        for index,(request,response)in enumerate(zip(acquisition['requests'],accepted,strict=True),1):
            assert response['sequence']==index and response['matchedReadableCopies']
            assert response['first']==response['second']
            assert response['first']['address']==hex(request['address'])and response['first']['bytes']==request['bytes']
        raw=report['result'];old=before['result']
        assert raw['nativeInstructions']==old['nativeInstructions']and raw['apiCalls']==old['apiCalls']
        assert raw['sliceSamples'][-1]['registers']==old['sliceSamples'][-1]['registers']
        for key in ('ip','flags','xmm'):assert raw['sliceSamples'][-1][key]==old['sliceSamples'][-1][key]
        assert len(raw['apiTrace'])==len(old['apiTrace'])==30556
        manifest=read(BASE/'gta-record-array-code-v1/prepared/manifest.json')
        assert sha(BASE/'gta-record-array-code-v1/prepared/manifest.json')==before['manifestSHA256']
        prefix=lambda value,count:dict(value,apiTrace=value['apiTrace'][:count])
        report['comparison']=dict(
            earlier29654=compare_prefix(old,raw,manifest),
            next253=compare253(prefix(old,29907),prefix(raw,29907),manifest),
            next56=compare56(prefix(old,29963),prefix(raw,29963),manifest),
            next593=compare593(old,raw,manifest),all30556PriorAPIRecordsCompared=True,
            finalRegistersFlagsXmmCompared=True,rawStackEqualityClaimed=False)
        report['postStopReads']=dict(closure=closure,matchedReadableRanges=5,bothCopyBytes=40960,actualGuestStateResumed=False)
        assert sha(host)==report['hostSHA256']and sha(original)==report['gameSHA256']
        assert all(sha(ROOT/name)==digest for name,digest in report['sourceSHA256'].items())
        report.update(status='ORIGINAL_GTA_HEADER_DEPENDENCIES_SAME_STOP_OBSERVED_NOT_GAMEPLAY',stage='complete')
    except BaseException as error:
        report.update(status='INCOMPLETE',failure=type(error).__name__+': '+str(error));raise
    finally:
        if process is not None and process.poll()is None:
            os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=10)
        if awake is not None and awake.poll()is None:awake.terminate();awake.wait(timeout=10)
        report['finishedUTC']=stamp()
        report['artifactSHA256']={str(path.relative_to(out)):sha(path)for path in out.rglob('*')if path.is_file()and path.name!='receipt.json'}
        store()
        with lane.open('a')as stream:stream.write('JSNOW HEADER DEPENDENCIES DONE '+report['status']+' lane released\n')
    print(json.dumps({key:report[key]for key in ('status','reentryElapsedSeconds','postStopReads')}),flush=True)


if __name__=='__main__':main()
