#!/usr/bin/env python3
"""Verify the actual context return and configured ANSI query, not gameplay."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from inspect_jsnow_startup_window import analyze

ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def checked(before,after,manifest):
    report=analyze(before,after,manifest)
    a=before['result'];assert a['missingFunction']=='GetACP' and a['resumeAddress']=='0x14180ff71'
    state=a['sliceSamples'][-1]
    assert state['registers'][0]=='0x7000fec0' and state['registers'][4]=='0x7000fe98'
    memory=a['finalCodeObservation']['stackMemory'];assert memory['readable']
    data=bytes.fromhex(memory['hex']);start=int(memory['address'],16)
    context={}
    for offset,width,expected in [(0,8,0x141e7df80),(8,8,0x141e7da80),(16,8,0x72001000),(24,1,1)]:
        index=0x7000fec0+offset-start;assert 0<=index<=len(data)-width
        actual=int.from_bytes(data[index:index+width],'little');assert actual==expected
        context[hex(offset)]=dict(bytes=width,value=hex(actual))
    # A static update edge is not executed just because initial-image pointers
    # differ. The recorded context and actual reached query are the evidence.
    calls=after['result']['apiTrace'][len(a['apiTrace']):]
    query=next(c for c in calls if c['function']=='GetACP' and c['ip']=='0x14180ff71')
    assert query['handled']==1 and query['nameSource']=='import'
    assert before['ownerAnsiCodePage']==after['ownerAnsiCodePage']==1252
    assert int(query['raxAfter'],16)==after['ownerAnsiCodePage']
    assert query['lastErrorBeforeReadable'] and query['lastErrorAfterReadable']
    assert query['lastErrorBefore']==query['lastErrorAfter']==0
    report.update(actualContextAddress='0x7000fec0',actualContextFields=context,
        observedContextReturnToCaller=True,actualConfiguredAnsiQuery=query,
        queryTakesNoArgumentsRawRegistersAreNotParameters=True,
        reportedPageMatchesExplicitConversionProfile=True,
        initialImageValuesNotUsedAsLiveStateOracle=True)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['before','capture','checks','prepared','output']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();before,after,checks=[read(p)for p in [args.before,args.capture,args.checks]]
    assert after['previousStartupReceiptSHA256']==checks['startupReceiptSHA256']==sha(args.before)
    assert after['runtimeQualificationSHA256']==sha(args.checks)
    assert checks['status']=='EXPLICIT_PROCESS_ANSI_QUERY_QUALIFIED_NOT_GAMEPLAY' and not checks.get('failure')
    for path,record in [(args.before,before),(args.capture,after),(args.checks,checks)]:
        for name,digest in record['artifactSHA256'].items():assert sha(path.parent/name)==digest,name
    for name,digest in after['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    assert read(args.capture.parent/'reentry.stdout')==after['result']
    path=args.prepared/'prepared/manifest.json';assert sha(path)==after['manifestSHA256']
    assert sha(args.prepared/'receipt.json')==after['preparedReceiptSHA256']
    manifest=read(path);report=checked(before,after,manifest);rejected=[]
    for name in ['unhandled','wrongPage','unknownProfile','contextPointer','skippedInstructions']:
        changed=copy.deepcopy(after);prior=copy.deepcopy(before)
        query=next(c for c in changed['result']['apiTrace'][len(prior['result']['apiTrace']):]if c['function']=='GetACP')
        if name=='unhandled':query['handled']=0
        elif name=='wrongPage':query['raxAfter']='0xfde9'
        elif name=='unknownProfile':prior['ownerAnsiCodePage']=changed['ownerAnsiCodePage']=0
        elif name=='contextPointer':
            memory=prior['result']['finalCodeObservation']['stackMemory'];index=(0x7000fec0-int(memory['address'],16))*2
            memory['hex']=memory['hex'][:index]+'00'+memory['hex'][index+2:]
        else:changed['originalGuestInstructionsSkipped']=1
        changed['newBackendRecords']=changed['result']['apiTrace'][len(prior['result']['apiTrace']):]
        try:checked(prior,changed,manifest)
        except AssertionError:rejected.append(name)
        else:raise AssertionError('Altered query evidence accepted: '+name)
    files=[Path(__file__),ROOT/'Scripts/inspect_jsnow_startup_window.py',ROOT/'Scripts/replay_jsnow_startup_window.py']
    report.update(beforeReceiptSHA256=sha(args.before),captureReceiptSHA256=sha(args.capture),
        qualificationReceiptSHA256=sha(args.checks),manifestSHA256=sha(path),
        sourceSHA256={str(p.relative_to(ROOT)):sha(p)for p in files},changedEvidenceRejected=rejected,
        nativeElapsedSeconds=after['reentryElapsedSeconds'],rawEvidenceModified=False)
    with args.output.open('x')as stream:stream.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ['status','nativeBudgetDelta','apiDispatchDelta','nextAddress','nextMissingFunction','changedEvidenceRejected']}))


if __name__=='__main__':main()
