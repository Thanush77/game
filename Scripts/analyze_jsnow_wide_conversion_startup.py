#!/usr/bin/env python3
"""Inspect sealed original GTA conversion/query/output/lifetime observations."""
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
    assert before['status']=='LOCAL_GTA_ENVIRONMENT_BOUNDARY_PASSED_NOT_GAMEPLAY'
    assert after['status']=='LOCAL_GTA_WIDE_CONVERSION_BOUNDARY_PASSED_NOT_GAMEPLAY'
    assert after['stage']=='complete' and not after.get('failure')
    assert before['gameSHA256']==after['gameSHA256']==manifest['inputSHA256']
    assert after['ownerAnsiCodePage']==1252 and after['ownerRawCommandLine']=='GTA5.exe'
    assert after['ownerEnvironment']==['JSNOW_RUNTIME=JSNOW']
    assert after['originalEntryRestarted'] and after['liveByteGuardsRequired']
    assert not after['originalGamePatched'] and not after['originalGuestInstructionsSkipped'] and not after['guestCheckpointRestored']
    for key,value in [('instructionCeiling',18000000000),('nativeWallSeconds',1485),('processDeadlineSeconds',1500)]:
        assert before[key]==after[key]==value
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    assert a['sliceSamples'][:-1]==b['sliceSamples'][:-1]
    math=[lookup_prefix(r,manifest['operations'])for r in [before,after]]
    assert len(a['apiTrace'])==96 and len(b['apiTrace'])>=97
    allowed={26:{'outputAfter'},27:{'raxBefore'},29:{'outputAfter'},31:{'raxAfter'},32:{'raxBefore','raxAfter'},33:{'raxBefore'}}
    for x,y in zip(a['apiTrace'],b['apiTrace'][:96]):
        number=x['call'];assert number==y['call']
        changed={k for k in x.keys()|y.keys()if x.get(k)!=y.get(k)}
        if number==95:
            assert changed<={'stackArgumentSlots'} and x['stackArgumentSlots'][1]==y['stackArgumentSlots'][1]
            assert {k:v for k,v in x['stackArgumentSlots'][0].items()if k!='value'}=={k:v for k,v in y['stackArgumentSlots'][0].items()if k!='value'}
            for trace,slot in [(a['apiTrace'],x['stackArgumentSlots'][0]),(b['apiTrace'],y['stackArgumentSlots'][0])]:
                qpc=trace[28]['outputAfter'];assert slot['address']==qpc['address'] and qpc['bytes']==8
                assert int(slot['value'],16)==int.from_bytes(bytes.fromhex(qpc['hex']),'little')
        else:
            assert changed<=allowed.get(number,{'raxBefore'}if 35<=number<=62 else set())
            if 'outputAfter'in changed:assert {k:v for k,v in x['outputAfter'].items()if k!='hex'}=={k:v for k,v in y['outputAfter'].items()if k!='hex'}
    calls=b['apiTrace'][96:]
    query=calls[0]
    assert query['function']=='WideCharToMultiByte' and query['ip']=='0x1418095ac'
    assert query['handled']==1 and query['raxAfter']=='0x15'
    assert query['arguments']==['0x0','0x0','0x72001fb0','0x15']
    for slot in query['stackArgumentSlots']:
        assert slot['readable'] and not slot['overflow'] and int(slot['value'],16)==0
    assert query['lastErrorBeforeReadable'] and query['lastErrorAfterReadable']
    assert query['lastErrorBefore']==query['lastErrorAfter']==0
    converted=[c for c in calls if c['function']=='WideCharToMultiByte' and c['ip']=='0x1418095e7']
    for c in converted:
        assert c['handled']==1 and c['raxAfter']=='0x15' and c['arguments']==query['arguments']
        assert c['stackArgumentSlots'][0]['readable'] and int(c['stackArgumentSlots'][0]['value'],16)>0
        assert c['stackArgumentSlots'][1]['readable'] and int(c['stackArgumentSlots'][1]['value'],16)&0xffffffff==21
        assert c['lastErrorBefore']==c['lastErrorAfter']==0
    output=b['convertedTextAtStop'];expected=('JSNOW_RUNTIME=JSNOW\0\0').encode('ascii')
    if output['readable']:
        assert converted and output['address']==converted[-1]['stackArgumentSlots'][0]['value']
        assert output['bytes']==len(expected) and bytes.fromhex(output['hex'])==expected
    else:
        assert not output['hex']
    releases=[c for c in calls if c['function']=='FreeEnvironmentStringsW']
    for c in releases:
        assert c['handled']==1 and c['arguments'][0]=='0x72001fb0' and c['raxAfter']=='0x1'
        assert c['lastErrorBefore']==c['lastErrorAfter']==0
    environment=b['environmentAtStop']
    if releases:
        assert environment['address']=='0x72001fb0'
        # A later allocation can reuse the released numerical address. Observe
        # only this42-byte range; it is not a universal stale-pointer detector.
        if not environment['readable']:assert not environment['hex']
    else:
        assert environment['readable'] and environment['hex']==('JSNOW_RUNTIME=JSNOW\0\0').encode('utf-16-le').hex()
    assert b['nativeInstructions']>a['nativeInstructions'] and b['resumeAddress']!=a['resumeAddress']
    captured=b['finalCodeObservation']['imageProbes'][-1]
    assert captured['readable'] and captured['address']==b['resumeAddress'] and captured['bytes']==32
    return dict(status='ACTUAL_ORIGINAL_GTA_WIDE_CONVERSION_PROGRESS_VERIFIED_NOT_GAMEPLAY',
        backendPrefixRecordsCompared=96,recordedPrefixStatesMatched=len(a['sliceSamples'])-1,
        clockAndLookupArithmetic=math,actualSizeQuery=query,actualOutputConversions=converted,
        actualConvertedOutputSnapshot=output,actualWideEnvironmentReleases=releases,
        released42ByteRangeNotReadableAtStop=bool(releases) and not environment['readable'],
        releasedAddressMayBeReusedByLaterAllocations=True,
        finalRegistersAndStackPreservedInRawReceipt=True,completeFinalStateEquivalenceProven=False,
        rawRegisterCandidatesNotAllActualParameters=True,
        defaultPointersCheckedByQualifiedRuntimeNotCapturedInAPIRecorder=True,
        nativeBudgetDelta=b['nativeInstructions']-a['nativeInstructions'],apiDispatchDelta=b['apiCalls']-a['apiCalls'],
        actualNewBackendRecords=calls,finalStatus=b['status'],nextAddress=b['resumeAddress'],
        nextMissingFunction=b['missingFunction'],nextCodeBytes=captured['hex'],
        independentWindowsOracle=False,startupComplete=False,graphicsInitialized=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ['before','capture','checks','prepared','output']:parser.add_argument('--'+n,type=Path,required=True)
    args=parser.parse_args();before,after,checks=[read(p)for p in [args.before,args.capture,args.checks]]
    assert after['previousStartupReceiptSHA256']==sha(args.before) and after['conversionQualificationSHA256']==sha(args.checks)
    assert checks['status']=='OWNER_SELECTED_ASCII_WIDE_CONVERSION_QUALIFIED_NOT_GAMEPLAY'
    for path,record in [(args.before,before),(args.capture,after),(args.checks,checks)]:
        for name,digest in record['artifactSHA256'].items():assert sha(path.parent/name)==digest,name
    for name,digest in after['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    assert read(args.capture.parent/'reentry.stdout')==after['result']
    manifest_path=args.prepared/'manifest.json';assert sha(manifest_path)==after['manifestSHA256']
    assert sha(after['localInputBinding']['files'][0]['localPreparationFile'])==after['gameSHA256']
    manifest=read(manifest_path);report=analyze(before,after,manifest);rejected=[]
    variants=['queryResult','queryCount','skippedInstructions']
    if report['actualConvertedOutputSnapshot']['readable']:variants.append('convertedByte')
    if report['actualWideEnvironmentReleases']:variants.append('releasePointer')
    for name in variants:
        changed=copy.deepcopy(after);calls=changed['result']['apiTrace'][96:]
        if name=='queryResult':calls[0]['raxAfter']='0x14'
        elif name=='queryCount':calls[0]['arguments'][3]='0x14'
        elif name=='skippedInstructions':changed['originalGuestInstructionsSkipped']=1
        elif name=='convertedByte':
            value=changed['result']['convertedTextAtStop']['hex'];changed['result']['convertedTextAtStop']['hex']='00'+value[2:]
        else:next(c for c in calls if c['function']=='FreeEnvironmentStringsW')['arguments'][0]='0x72001fb2'
        try:analyze(before,changed,manifest)
        except AssertionError:rejected.append(name)
        else:raise AssertionError('Altered evidence accepted: '+name)
    files=[Path(__file__),ROOT/'Scripts/analyze_jsnow_spin_transition.py',ROOT/'Scripts/analyze_jsnow_callback_transition.py']
    report.update(beforeReceiptSHA256=sha(args.before),captureReceiptSHA256=sha(args.capture),
        qualificationReceiptSHA256=sha(args.checks),manifestSHA256=sha(manifest_path),
        sourceSHA256={str(p.relative_to(ROOT)):sha(p)for p in files},nativeElapsedSeconds=after['reentryElapsedSeconds'],
        secondaryAnalysisOnly=True,rawEvidenceModified=False,changedEvidenceRejected=rejected)
    with args.output.open('x')as stream:stream.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ['status','nativeBudgetDelta','apiDispatchDelta','nextAddress','nextMissingFunction','changedEvidenceRejected']}))


if __name__=='__main__':main()
