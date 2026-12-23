#!/usr/bin/env python3
"""Independently analyze the sealed file-type replay, without replaying GTA.

The first runner asks the clock checker for finishedUTC before its finally
block records that timestamp. A raw INCOMPLETE receipt for exactly that reporting
error remains immutable. This checker uses the actual final timestamps and raw
stdout, then repeats every pending evidence check; it never supplies game state.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from analyze_jsnow_spin_transition import lookup_prefix

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())

def analyze(before,after,manifest):
    a,b=before['result'],after['result']
    assert a['missingFunction']=='GetFileType' and a['resumeAddress']=='0x141808f4d'
    assert before['gameSHA256']==after['gameSHA256']==manifest['inputSHA256']
    assert after['originalEntryRestarted'] and not after['originalGamePatched'] and after['liveByteGuardsRequired']
    assert not after['originalGuestInstructionsSkipped'] and not after['guestCheckpointRestored']
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    assert after['instructionCeiling']==18000000000 and after['nativeWallSeconds']==1485 and after['processDeadlineSeconds']==1500
    assert b['nativeInstructions']<=18000000000 and b['targetInstructions']==a['targetInstructions']==14500559494
    assert b['sliceSamples'][:-1]==a['sliceSamples'][:-1]
    arithmetic=[lookup_prefix(r,manifest['operations'])for r in [before,after]]
    permitted={26:{'outputAfter'},27:{'raxBefore'},29:{'outputAfter'},31:{'raxAfter'},32:{'raxBefore','raxAfter'},33:{'raxBefore'}}
    assert len(a['apiTrace'])==91 and len(b['apiTrace'])>=92
    differences=[]
    for x,y in zip(a['apiTrace'],b['apiTrace'][:91]):
        number=x['call'];assert number==y['call']
        fields={k for k in x.keys()|y.keys()if x.get(k)!=y.get(k)}
        assert fields<=permitted.get(number,{'raxBefore'}if 35<=number<=62 else set())
        if 'outputAfter'in fields:
            assert {k:v for k,v in x['outputAfter'].items()if k!='hex'}=={k:v for k,v in y['outputAfter'].items()if k!='hex'}
        if fields:differences.append(dict(call=number,fields=sorted(fields)))
    calls=[c for c in b['apiTrace'][91:]if c['function']=='GetFileType' and c['ip']=='0x141808f4d']
    assert calls and calls[0]['arguments'][0]=='0xfedc0001' and calls[0]['handled']==1 and calls[0]['raxAfter']=='0x2'
    assert calls[0]['lastErrorBefore']==calls[0]['lastErrorAfter']==0
    assert b['nativeInstructions']>a['nativeInstructions'] and b['resumeAddress']!=a['resumeAddress']
    return dict(status='SEALED_LOCAL_GTA_FILE_TYPE_BOUNDARY_PASSED_NOT_GAMEPLAY',
        clockAndLookupArithmetic=arithmetic,backendPrefixRecordsCompared=91,explainedClockDifferences=differences,
        originalGetFileTypeCall=calls[0],actualReachedGetFileTypeHandled=True,
        nativeBudgetDelta=b['nativeInstructions']-a['nativeInstructions'],newApiDispatchDelta=b['apiCalls']-a['apiCalls'],
        nextNativeStatus=b['status'],nextAddress=b['resumeAddress'],nextMissingFunction=b['missingFunction'],
        interpreterInstructions=0,unmodifiedOriginalEntryReplayed=True,
        completeRegisterMemoryEquivalenceToWindowsProven=False,independentWindowsOracle=False,
        startupComplete=False,graphicsInitialized=False,gameplayQualified=False,phoneUsed=False,
        fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['before','capture','checks','prepared','output']:p.add_argument('--'+n,type=Path,required=True)
    args=p.parse_args();before,after,checks=read(args.before),read(args.capture),read(args.checks)
    assert after['status']=='INCOMPLETE' and after['failure']=="KeyError: 'finishedUTC'"
    assert after['stage']=='reentry' and after['previousStartupReceiptSHA256']==sha(args.before)
    assert checks['status']=='KNOWN_OUTPUT_CHARACTER_TYPE_AND_INVALID_HANDLE_ERRORS_QUALIFIED_NOT_GAMEPLAY'
    assert after['fileTypeQualificationSHA256']==sha(args.checks)
    for directory,report in [(args.before.parent,before),(args.capture.parent,after),(args.checks.parent,checks)]:
        for name,digest in report['artifactSHA256'].items():assert sha(directory/name)==digest,name
    for name,digest in after['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    assert read(args.capture.parent/'reentry.stdout')==after['result']
    manifest=read(args.prepared/'manifest.json');assert sha(args.prepared/'manifest.json')==after['manifestSHA256']
    original=Path(after['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==after['gameSHA256']
    assert after['optimizedFunctionChecks']==before['optimizedFunctionChecks']
    assert after['optimizedGuardChecks']==before['optimizedGuardChecks']
    report=analyze(before,after,manifest);rejected=[]
    for name in ['returnedType','wrongHandle','clockTime','skippedInstructions']:
        changed=copy.deepcopy(after)
        if name in ['returnedType','wrongHandle']:
            call=next(c for c in changed['result']['apiTrace'][91:]if c['function']=='GetFileType')
            if name=='returnedType':call['raxAfter']='0x1'
            else:call['arguments'][0]='0x1'
        elif name=='clockTime':changed['startedUTC']=changed['finishedUTC']
        else:changed['originalGuestInstructionsSkipped']=1
        try:analyze(before,changed,manifest)
        except AssertionError:rejected.append(name)
        else:raise AssertionError('Changed evidence accepted: '+name)
    report.update(beforeReceiptSHA256=sha(args.before),rawCaptureReceiptSHA256=sha(args.capture),
        qualificationReceiptSHA256=sha(args.checks),manifestSHA256=sha(args.prepared/'manifest.json'),
        rawCaptureStatus=after['status'],rawReportingFailure=after['failure'],
        rawReceiptAndOutputModified=False,secondaryAnalysisOnly=True,changedEvidenceRejected=rejected,
        nativeRunElapsedSeconds=after['reentryElapsedSeconds'],sourceSHA256={str(Path(__file__).relative_to(ROOT)):sha(__file__)})
    with args.output.open('x')as stream:stream.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ['status','nextAddress','nextMissingFunction','nativeBudgetDelta']}))

if __name__=='__main__':main()
