#!/usr/bin/env python3
"""Verify original progress and identify, without guessing, the next read fault."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from compare_jsnow_global_cookie_startup import compare_prefix

ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def analyze(before,after,manifest):
    assert before['status']=='INCOMPLETE' and before['failure']=='AssertionError: '
    assert after['status']=='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY' and after['stage']=='complete' and not after.get('failure')
    for name in ['gameSHA256','ownerPrimaryModulePath','ownerRawCommandLine','ownerEnvironment',
                 'ownerEnvironmentUTF16Hex','ownerAnsiCodePage','explicitOwnerNlsProfile',
                 'instructionCeiling','nativeWallSeconds','processDeadlineSeconds']:
        assert before[name]==after[name],name
    assert after['originalEntryRestarted'] and not after['originalGuestInstructionsSkipped'] and not after['guestCheckpointRestored']
    assert not after['originalGamePatched'] and after['liveByteGuardsRequired'] and after['runtimeCSourcesUnchanged']
    assert manifest['preparedInstructionGuardVersion']==2 and not manifest['runtimeCodeGeneration']
    a,b=before['result'],after['result'];assert a['status']==10 and a['resumeAddress']=='0x141809277'
    assert b['status']==3 and b['resumeAddress']=='0x1418081f1' and b['missingFunction']==''
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    assert len(a['apiTrace'])==171 and len(b['apiTrace'])==199
    prefix=compare_prefix(before,after,manifest)
    new=b['apiTrace'][171:];assert new==after['newBackendRecords'] and len(new)==28 and all(c['handled']==1 for c in new)
    allocation=next(c for c in new if c['call']==172)
    assert allocation['function']=='HeapAlloc' and allocation['arguments'][:3]==['0x600000000010','0x0','0x19']
    assert allocation['handled']==1 and allocation['raxAfter']=='0x72001fb0'
    sample=b['sliceSamples'][-1];assert sample['instructions']==b['nativeInstructions'] and sample['ip']==b['resumeAddress']
    registers=sample['registers'];assert registers[0]=='0x72001ff0' and registers[3]=='0x72001fe0'
    code=b['finalCodeObservation']['imageProbes'][-1];assert code['address']==b['resumeAddress'] and code['readable'] and code['hex'].startswith('488b10')
    op=manifest['operations'][str(0x18081f1)]
    assert op['bytes']==op['guardExpectedBytes']=='488b10' and op['width']==8 and op['base']==0 and op['index']==-1 and op['displacement']==0
    assert after['nativeBudgetDelta']==b['nativeInstructions']-a['nativeInstructions']==1206
    assert after['apiDispatchDelta']==b['apiCalls']-a['apiCalls']==28
    return dict(status='ACTUAL_GTA_ARGUMENT_PROGRESS_AND_CHECKED_WORD_READ_FAULT_VERIFIED_NOT_GAMEPLAY',**prefix,
        nativeBudgetDelta=1206,apiDispatchDelta=28,newBackendRecords=new,
        nextAddress=b['resumeAddress'],finalStatus=b['status'],nextMissingFunction='',
        faultReadAddress=registers[0],faultReadBytes=8,stringScanBaseCandidate=registers[3],
        observedAllocationCall=allocation,finalRepresentativeState=sample,finalCodeObservation=b['finalCodeObservation'],
        causeNotYetEstablished=True,permissionsOrObjectBoundsRelaxed=False,
        missingEvidence=['Active/inactive allocation identity, requested size and capacity at the read',
                         'Actual bytes and NUL position in the scanned buffer',
                         'Pointer/source-copy provenance before deciding padding, lifetime or translation semantics'],
        noGameOrApiSuccessFabricated=True,startupComplete=False,graphicsInitialized=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['before','capture','prior-analysis','prepared','output']:p.add_argument('--'+name,type=Path,required=True)
    args=p.parse_args();before,after=read(args.before),read(args.capture);qualified=read(args.prior_analysis)
    assert qualified['captureReceiptSHA256']==after['previousStartupReceiptSHA256']==sha(args.before)
    assert qualified['metadataCookieUsesActualGlobalAndIndependentArithmetic'] and qualified['nativeProcessCompleted']
    assert after['comparisonQualificationSHA256']==sha(args.prior_analysis)
    for path,r in [(args.before,before),(args.capture,after)]:
        for n,h in r['artifactSHA256'].items():assert sha(path.parent/n)==h,n
    for n,h in after['sourceSHA256'].items():assert sha(ROOT/n)==h,n
    assert read(args.capture.parent/'reentry.stdout')==after['result']
    recipe=read(args.prepared/'receipt.json');manifest=read(args.prepared/'prepared/manifest.json')
    assert sha(args.prepared/'receipt.json')==after['preparedReceiptSHA256']
    assert sha(args.prepared/'prepared/manifest.json')==recipe['manifestSHA256']==after['manifestSHA256']
    for n,h in recipe['artifactSHA256'].items():assert sha(args.prepared/n)==h,n
    assert sha(after['localInputBinding']['files'][0]['localPreparationFile'])==after['gameSHA256']==manifest['inputSHA256']
    report=analyze(before,after,manifest);rejected=[]
    for name in ['wrongReadAddress','wrongAllocationResult','changedPrefix','changedLimit','changedCodeGuard','wrongFaultType']:
        view=copy.deepcopy(after);m=copy.deepcopy(manifest)
        if name=='wrongReadAddress':view['result']['sliceSamples'][-1]['registers'][0]='0x0'
        elif name=='wrongAllocationResult':view['result']['apiTrace'][171]['raxAfter']='0x72000000'
        elif name=='changedPrefix':view['result']['apiTrace'][0]['raxAfter']='0xbad'
        elif name=='changedLimit':view['nativeWallSeconds']=1500
        elif name=='changedCodeGuard':m['operations'][str(0x18081f1)]['guardExpectedBytes']='00'
        else:view['result']['status']=9
        try:analyze(before,view,m)
        except AssertionError:rejected.append(name)
        else:raise AssertionError('Altered evidence admitted: '+name)
    sources=[Path(__file__),ROOT/'Scripts/compare_jsnow_global_cookie_startup.py',ROOT/'Scripts/replay_jsnow_startup_window.py']
    report.update(beforeReceiptSHA256=sha(args.before),captureReceiptSHA256=sha(args.capture),
        priorAnalysisSHA256=sha(args.prior_analysis),manifestSHA256=sha(args.prepared/'prepared/manifest.json'),
        changedEvidenceRejected=rejected,nativeElapsedSeconds=after['reentryElapsedSeconds'],rawEvidenceModified=False,
        sourceSHA256={str(p.relative_to(ROOT)):sha(p)for p in sources})
    args.output.open('x').write(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ['status','nativeBudgetDelta','apiDispatchDelta','nextAddress','faultReadAddress','faultReadBytes','causeNotYetEstablished']}))


if __name__=='__main__':main()
