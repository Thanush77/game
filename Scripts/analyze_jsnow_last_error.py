#!/usr/bin/env python3
"""Verify the actual saved-error restoration against its separate qualification."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from inspect_jsnow_startup_window import analyze

ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def restored(before,after,manifest):
    report=analyze(before,after,manifest)
    assert before['result']['missingFunction']=='SetLastError'
    prefix=before['result']['apiTrace']
    getter=next(c for c in prefix if c['function']=='FlsGetValue' and c['ip']=='0x1418169a8')
    stored=next(c for c in prefix if c['function']=='FlsSetValue' and c['arguments'][0]==getter['arguments'][0])
    allocation=next(c for c in prefix if c['function']=='HeapAlloc' and c['raxAfter']==stored['arguments'][1])
    lookup=next(c for c in prefix if c['call']==getter['nativeLookupCall'])
    assert getter['handled']==stored['handled']==allocation['handled']==1
    assert getter['raxAfter']==stored['arguments'][1]==allocation['raxAfter']=='0x72001000'
    assert stored['raxAfter']=='0x1' and stored['call']<getter['call']
    assert lookup['function']=='GetProcAddress' and lookup['raxAfter']==getter['target']
    assert lookup['arguments'][0]==getter['nativeModule']
    assert not any(stored['call']<c['call']<getter['call'] and c['function'] in {'FlsSetValue','FlsFree'}
        and c['arguments'][0]==getter['arguments'][0]for c in prefix)
    calls=after['result']['apiTrace'][len(before['result']['apiTrace']):]
    setter=next(c for c in calls if c['function']=='SetLastError' and c['ip']=='0x14180883a')
    assert setter['handled']==1 and setter['arguments'][0]=='0x0'
    assert setter['lastErrorBeforeReadable'] and setter['lastErrorAfterReadable']
    assert setter['lastErrorBefore']==setter['lastErrorAfter']==0
    assert setter['raxBefore']==setter['raxAfter']=='0x72001000'
    report.update(actualSavedErrorRestoration=setter,actualRestorationValue=0,
        actualThreadDataAllocation=allocation,actualThreadDataStored=stored,actualThreadDataRetrieved=getter,
        getterBindingRecordedLookup=lookup['call'],noInterveningFlsInvalidationInRecordedTrace=True,
        threadDataPointerIsNotGameWorldOrSaveCompletion=True,
        nonzeroWritesProvenBySeparateFixtureNotThisZeroValueCall=True,
        voidRaxPreservationObserved=True,legacyCoreResultErrorChannelNotChanged=True)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['before','capture','checks','prepared','output']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();before,after,checks=[read(p)for p in [args.before,args.capture,args.checks]]
    assert after['previousStartupReceiptSHA256']==checks['startupReceiptSHA256']==sha(args.before)
    assert after['runtimeQualificationSHA256']==sha(args.checks)
    assert checks['status']=='SET_LAST_ERROR_CALLING_THREAD_WRITES_QUALIFIED_NOT_GAMEPLAY' and not checks.get('failure')
    for path,record in [(args.before,before),(args.capture,after),(args.checks,checks)]:
        for name,digest in record['artifactSHA256'].items():assert sha(path.parent/name)==digest,name
    for name,digest in after['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    assert read(args.capture.parent/'reentry.stdout')==after['result']
    manifest_path=args.prepared/'prepared/manifest.json';assert sha(manifest_path)==after['manifestSHA256']
    assert sha(args.prepared/'receipt.json')==after['preparedReceiptSHA256']
    manifest=read(manifest_path);report=restored(before,after,manifest);rejected=[]
    for name in ['unhandled','wrongValue','wrongError','voidResult','skippedInstructions']:
        changed=copy.deepcopy(after);setter=next(c for c in changed['result']['apiTrace'][len(before['result']['apiTrace']):]if c['function']=='SetLastError')
        if name=='unhandled':setter['handled']=0
        elif name=='wrongValue':setter['arguments'][0]='0x1'
        elif name=='wrongError':setter['lastErrorAfter']=6
        elif name=='voidResult':setter['raxAfter']='0x1'
        else:changed['originalGuestInstructionsSkipped']=1
        changed['newBackendRecords']=changed['result']['apiTrace'][len(before['result']['apiTrace']):]
        try:restored(before,changed,manifest)
        except AssertionError:rejected.append(name)
        else:raise AssertionError('Altered service evidence accepted: '+name)
    files=[Path(__file__),ROOT/'Scripts/inspect_jsnow_startup_window.py',ROOT/'Scripts/replay_jsnow_startup_window.py']
    report.update(beforeReceiptSHA256=sha(args.before),captureReceiptSHA256=sha(args.capture),
        qualificationReceiptSHA256=sha(args.checks),manifestSHA256=sha(manifest_path),
        sourceSHA256={str(p.relative_to(ROOT)):sha(p)for p in files},changedEvidenceRejected=rejected,
        nativeElapsedSeconds=after['reentryElapsedSeconds'],rawEvidenceModified=False)
    with args.output.open('x')as stream:stream.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ['status','nativeBudgetDelta','apiDispatchDelta','nextAddress','nextMissingFunction','changedEvidenceRejected']}))


if __name__=='__main__':main()
