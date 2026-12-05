#!/usr/bin/env python3
"""Verify the actual reached Windows1252 CPINFO call and captured metadata."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from inspect_jsnow_text_startup import analyze

ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def checked(before,after,manifest):
    report=analyze(before,after,manifest)
    a=before['result'];assert a['missingFunction']=='GetCPInfo' and a['resumeAddress']=='0x1418105cb'
    assert a['sliceSamples'][-1]['registers'][1]=='0x4e4'
    calls=after['result']['apiTrace'][len(a['apiTrace']):]
    query=next(c for c in calls if c['function']=='GetCPInfo' and c['ip']=='0x1418105cb')
    assert query['handled']==1 and query['nameSource']=='import'
    assert before['ownerAnsiCodePage']==after['ownerAnsiCodePage']==1252
    assert int(query['arguments'][0],16)==after['ownerAnsiCodePage'] and int(query['raxAfter'],16)!=0
    assert query['lastErrorBeforeReadable'] and query['lastErrorAfterReadable']
    assert query['lastErrorBefore']==query['lastErrorAfter']==0
    assert query['arguments'][1]=='0x7000fea0' and int(query['raxAfter'],16)==1
    memory=after['result']['finalCodeObservation']['stackMemory']
    expected=bytes([1,0,0,0,63,0])+bytes(12)
    offset=0x7000fea0-int(memory['address'],16)
    captured=memory['readable'] and 0<=offset<=len(bytes.fromhex(memory['hex']))-18
    actual=bytes.fromhex(memory['hex'])[offset:offset+18]if captured else b''
    report.update(actualWindows1252MetadataCall=query,
        firstUIntArgumentMatchesConfiguredProfile=True,
        requestedOutputAddress='0x7000fea0',postStopMetadataBytesAvailable=captured,
        postStopMetadataHex=actual.hex(),postStopDefinedFieldsStillMatch=captured and actual==expected,
        actualApiEntryOutputWasSeparatelySampled=False,
        dataContractQualifiedSeparately=True,returnValueIsWin32Bool=True)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['before','capture','checks','prepared','output']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();before,after,checks=[read(p)for p in [args.before,args.capture,args.checks]]
    if after.get('reportRecoveryReceiptPath'):
        path=Path(after['reportRecoveryReceiptPath']);recovery=read(path)
        assert sha(path)==after['reportRecoveryReceiptSHA256']
        assert recovery['rawReceiptSHA256']==after['rawNativeReceiptSHA256']==sha(after['rawNativeReceiptPath'])
        assert not after['nativeExecutionRepeatedForRecovery'] and not recovery['rawEvidenceModified']
        for name,digest in recovery['artifactSHA256'].items():assert sha(path.parent/name)==digest,name
        for name,digest in recovery['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    assert after['previousStartupReceiptSHA256']==checks['startupReceiptSHA256']==sha(args.before)
    assert after['runtimeQualificationSHA256']==sha(args.checks)
    assert checks['status']=='WINDOWS1252_CPINFO_FIELDS_QUALIFIED_NOT_GAMEPLAY' and not checks.get('failure')
    for path,record in [(args.before,before),(args.capture,after),(args.checks,checks)]:
        for name,digest in record['artifactSHA256'].items():assert sha(path.parent/name)==digest,name
    for name,digest in after['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    assert read(args.capture.parent/'reentry.stdout')==after['result']
    path=args.prepared/'prepared/manifest.json';assert sha(path)==after['manifestSHA256']
    assert sha(args.prepared/'receipt.json')==after['preparedReceiptSHA256']
    manifest=read(path);report=checked(before,after,manifest);rejected=[]
    for name in ['unhandled','falseResult','unknownProfile','wrongArgument','wrongOutput','skippedInstructions']:
        changed=copy.deepcopy(after);prior=copy.deepcopy(before)
        query=next(c for c in changed['result']['apiTrace'][len(prior['result']['apiTrace']):]if c['function']=='GetCPInfo')
        if name=='unhandled':query['handled']=0
        elif name=='falseResult':query['raxAfter']='0x0'
        elif name=='unknownProfile':prior['ownerAnsiCodePage']=changed['ownerAnsiCodePage']=0
        elif name=='wrongArgument':
            query['arguments'][0]='0xfde9'
        elif name=='wrongOutput':query['arguments'][1]='0x0'
        else:changed['originalGuestInstructionsSkipped']=1
        changed['newBackendRecords']=changed['result']['apiTrace'][len(prior['result']['apiTrace']):]
        try:checked(prior,changed,manifest)
        except AssertionError:rejected.append(name)
        else:raise AssertionError('Altered query evidence accepted: '+name)
    files=[Path(__file__),ROOT/'Scripts/inspect_jsnow_text_startup.py',ROOT/'Scripts/compare_jsnow_text_startup.py',ROOT/'Scripts/replay_jsnow_startup_window.py']
    report.update(beforeReceiptSHA256=sha(args.before),captureReceiptSHA256=sha(args.capture),
        qualificationReceiptSHA256=sha(args.checks),manifestSHA256=sha(path),
        sourceSHA256={str(p.relative_to(ROOT)):sha(p)for p in files},changedEvidenceRejected=rejected,
        nativeElapsedSeconds=after['reentryElapsedSeconds'],rawEvidenceModified=False)
    with args.output.open('x')as stream:stream.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ['status','nativeBudgetDelta','apiDispatchDelta','nextAddress','nextMissingFunction','changedEvidenceRejected']}))


if __name__=='__main__':main()
