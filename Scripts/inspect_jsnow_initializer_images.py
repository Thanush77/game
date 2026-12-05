#!/usr/bin/env python3
"""Inspect actual post-stop initializer bytes without executing or replacing them."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
import subprocess

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def establish(before,after,manifest):
    assert after['status']=='ORIGINAL_GTA_INITIALIZER_LIVE_IMAGES_CAPTURED_SAME_BOUNDARY_NOT_GAMEPLAY'
    assert after['runtimeCSourcesUnchanged'] and after['cpuProfileUnchanged']and after['preparedCodeAndObjectsUnchanged']
    assert after['comparison']['sameOriginalBoundary']and after['comparison']['all223RecordsCompared']
    assert after['comparison']['nativeBudgetDelta']==after['comparison']['apiDispatchDelta']==0
    a,b=before['result'],after['result'];final=b['sliceSamples'][-1]
    assert b['status']==a['status']==6 and b['resumeAddress']==a['resumeAddress']=='0x141804ff2'
    assert b['stopTarget']==a['stopTarget']=='0x14194df54'
    assert not b['observationWallLimitReached']and not b['interpreterInstructions']and not b['apiTraceTruncated']
    observation=b['terminalImageObservation'];assert observation['cpuResultAndSnapshotUnchanged']
    requests=after['observationRequests'];windows=observation['windows'];assert len(requests)==len(windows)==4
    by_name={}
    for request,window in zip(requests,windows,strict=True):
        assert window['readable']and int(window['address'],16)==request['address']and window['bytes']==request['bytes']
        raw=bytes.fromhex(window['hex']);assert len(raw)==request['bytes']and len(raw)<=4096
        by_name[request['name']]=(request['address'],raw)
    target,body=by_name['target'];caller,caller_body=by_name['caller'];callee,callee_body=by_name['directCallee'];table,table_body=by_name['initializerTable']
    assert target==int(final['registers'][0],16)==int(b['stopTarget'],16)
    assert caller==int(final['ip'],16)==int(b['resumeAddress'],16)
    assert table==int(final['registers'][3],16)==0x1419b0ee0
    assert len(body)==4096 and len(callee_body)==512 and len(caller_body)==64 and len(table_body)==256
    prior_target=a['finalCodeObservation']['imageProbes'][0]
    assert prior_target['readable']and prior_target['bytes']==32 and int(prior_target['address'],16)==target
    assert body[:32]==bytes.fromhex(prior_target['hex'])
    assert body[:5]==bytes.fromhex('4883ec28e8')and target+9+struct.unpack('<i',body[5:9])[0]==callee==0x140001068
    assert caller_body[:32]==bytes.fromhex(a['finalCodeObservation']['imageProbes'][-1]['hex'])
    caller_op=manifest['operations'][str(caller-0x140000000)]
    assert caller_op['control']=='indirect-call'and caller_op['registerOperand']and caller_op['rm']==0
    assert caller_op['bytes']==caller_op['guardExpectedBytes']==caller_body[:2].hex()=='ffd0'
    assert struct.unpack('<Q',table_body[:8])[0]==target
    assert str(target-0x140000000)not in manifest['operations']and str(callee-0x140000000)not in manifest['operations']
    for address in (target,callee):assert not any(0x140000000+w['rva']<=address<0x140000000+w['rva']+w['bytes']for w in manifest['executionCodeWindows'])
    # This is literal dataflow in the captured prefix, not observed execution
    # of the target body: load TLS index, GS:[0x58], then that array element.
    assert body[9:11]==bytes.fromhex('8b0d')and body[15:28]==bytes.fromhex('65488b042558000000488b04c8')
    index_address=target+15+struct.unpack('<i',body[11:15])[0]
    assert index_address==0x140000000+manifest['tls']['indexRVA']
    return dict(actualCaller=hex(caller),actualTarget=hex(target),directCalleeCandidate=hex(callee),
        originalTableSlot=hex(table),capturedTargetBytes=len(body),capturedCalleeBytes=len(callee_body),
        targetFirst32MatchPreviousRegisterProbe=True,tableFirstPointerMatchesActualTarget=True,
        expectedStaticTlsIndexAddress=hex(index_address),tlsPrefixMatchesImageMetadata=True,
        targetBodyExecuted=False,calleeExecuted=False,completeTlsBehaviorVerified=False)

def decode_prefix(decoder,address,data):
    process=subprocess.Popen([str(decoder),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE,text=True,bufsize=1)
    decoded=[];at=0
    try:
        while at<len(data)and len(decoded)<64:
            raw=data[at:at+15]
            if len(raw)<15:break
            process.stdin.write(raw.hex()+'\n');process.stdin.flush()
            op=json.loads(process.stdout.readline())['operations'][0];length=op['length']
            assert 1<=length<=15
            item=dict(address=hex(address+at),bytes=raw[:length].hex(),decoded=op)
            if op['opcode']in(0xe8,0xe9,0xeb)or 0x70<=op['opcode']<=0x7f or 0x180<=op['opcode']<=0x18f:
                item['relativeTarget']=hex(address+at+length+op['displacement'])
            decoded.append(item);at+=length
            if op['opcode']in(0xc3,0xc2,0xe9,0xeb,0xcc)or not op['allowed']:break
        process.stdin.close();assert process.wait(timeout=5)==0;assert not process.stderr.read()
    finally:
        if process.poll()is None:process.kill();process.wait()
        process.stdout.close();process.stderr.close()
    return decoded

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('capture','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();after=read(a.capture);previous=BASE/'gta-cpuid-startup-v1/receipt.json';before=read(previous)
    assert after['priorCaptureSHA256']==sha(previous)and read(a.capture.parent/'reentry.stdout')==after['result']
    for n,d in after['artifactSHA256'].items():assert sha(a.capture.parent/n)==d,n
    for n,d in after['sourceSHA256'].items():assert sha(ROOT/n)==d,n
    prepared=BASE/'gta-cpuid-code-v1';manifest=read(prepared/'prepared/manifest.json')
    assert sha(prepared/'prepared/manifest.json')==after['manifestSHA256']
    findings=establish(before,after,manifest);rejections=[]
    for label in ('changedTargetPrefix','wrongDirectCallee','wrongCaller','wrongTablePointer','deniedTargetRead','wrongRange','changedTargetRegister'):
        bad=copy.deepcopy(after);windows=bad['result']['terminalImageObservation']['windows']
        if label=='changedTargetPrefix':windows[0]['hex']='00'+windows[0]['hex'][2:]
        elif label=='wrongDirectCallee':windows[1]['address']='0x140001069'
        elif label=='wrongCaller':windows[2]['hex']='90'+windows[2]['hex'][2:]
        elif label=='wrongTablePointer':windows[3]['hex']='00'*8+windows[3]['hex'][16:]
        elif label=='deniedTargetRead':windows[0]['readable']=False
        elif label=='wrongRange':windows[0]['bytes']-=1
        else:bad['result']['sliceSamples'][-1]['registers'][0]='0x140001068'
        try:establish(before,bad,manifest)
        except AssertionError:rejections.append(label)
        else:raise AssertionError('Changed image observation admitted: '+label)
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder)==manifest['decoderSHA256']
    candidates={}
    for request,window in zip(after['observationRequests'],after['result']['terminalImageObservation']['windows'],strict=True):
        if request['name']in ('target','directCallee'):
            candidates[request['name']]=decode_prefix(decoder,request['address'],bytes.fromhex(window['hex']))
    r=dict(status='ACTUAL_GTA_INITIALIZER_BODY_AND_TLS_PREFIX_IDENTIFIED_NOT_EXECUTED',
        captureReceiptSHA256=sha(a.capture),previousCaptureSHA256=sha(previous),manifestSHA256=after['manifestSHA256'],
        decoderSHA256=sha(decoder),findings=findings,candidateInstructionPrefixes=candidates,changedEvidenceRejected=rejections,
        rankedRequirements=[dict(priority=1,requirement='Prepare only the reached guarded target and its captured direct callee',
            expected='Original indirect CALL must enter translated live code, push/restore the return token, and preserve the original routine effects',
            current='CONTROL stop before target entry because neither routine is covered',
            smallestChange='Add the two captured decoding windows and one actual indirect-entry root; retain live byte/NX checks and all prior instruction semantics',
            qualification='Reject changed caller/target/table evidence; preserve all old operations, original assets, proven projected transactions and current limits; replay from original entry'),
            dict(priority=2,requirement='Follow the captured callees and TLS accesses without assuming completion',
            expected='PE static TLS index and per-thread pointer array must refer to the loader-created thread data',
            current='Captured prefix references the actual PE index; core already initializes the index and thread pointers, but this body has not executed',
            smallestChange='No new API/TLS behavior is justified until the guarded continuation reaches a specific unsupported operation or fault',
            qualification='Inspect actual reached address/registers/memory and independently test any newly required behavior')],
        sameBoundaryReobserved=True,executionProgressClaimed=False,runtimeChanged=False,originalGamePatched=False,
        gameFrameProduced=False,phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False,
        sourceSHA256={**after['sourceSHA256'],'Scripts/inspect_jsnow_initializer_images.py':sha(Path(__file__).resolve())})
    with a.output.open('x')as f:f.write(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],findings=findings,candidateInstructionPrefixes=candidates)))

if __name__=='__main__':main()
