#!/usr/bin/env python3
"""Explain the seven captured instructions from GetCPInfo to the fill entry.

This is bounded state analysis, not a new GTA run or a complete Windows oracle.
All seven instruction encodings fit in the actual prior 32-byte capture.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from compare_jsnow_text_startup import compare_prefix

ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def check(before,after,manifest):
    a,b=before['result'],after['result']
    assert before['status']==after['status']=='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY'
    assert a['status']==9 and a['missingFunction']=='GetCPInfo' and a['resumeAddress']=='0x1418105cb'
    assert b['status']==10 and not b['missingFunction'] and b['resumeAddress']=='0x1417fa3d0'
    assert before['gameSHA256']==after['gameSHA256']==manifest['inputSHA256']
    assert before['ownerAnsiCodePage']==after['ownerAnsiCodePage']==1252
    assert after['originalEntryRestarted'] and not after['guestCheckpointRestored']
    assert after['originalGuestInstructionsSkipped']==0 and not after['originalGamePatched']
    assert after['liveByteGuardsRequired'] and manifest['preparedInstructionGuardVersion']==2
    prefix=compare_prefix(before,after,manifest)
    actual=bytes.fromhex(a['finalCodeObservation']['imageProbes'][-1]['hex'])
    encodings=['ff152b3b0c00','85c0','0f84e3000000','488d4b18','33d2','41b801010000','e8e69dfeff']
    program=bytes.fromhex(''.join(encodings));assert len(program)==31 and actual[:31]==program
    address=0x1418105cb
    for encoded in encodings:
        op=manifest['operations'][str(address-0x140000000)]
        assert op['bytes']==op['guardExpectedBytes']==encoded
        address+=len(bytes.fromhex(encoded))
    assert address==0x1418105ea
    call=manifest['operations'][str(0x1418105e5-0x140000000)]
    assert 0x140000000+call['callTarget']==0x1417fa3d0
    query=b['apiTrace'][-1]
    assert query['function']=='GetCPInfo' and query['ip']=='0x1418105cb'
    assert query['arguments'][:2]==['0x4e4','0x7000fea0'] and query['handled']==1
    assert query['raxAfter']=='0x1' and query['lastErrorBefore']==query['lastErrorAfter']==0
    assert b['nativeInstructions']-a['nativeInstructions']==after['nativeBudgetDelta']==7
    assert b['apiCalls']==a['apiCalls'] and after['apiDispatchDelta']==0
    registers=list(a['sliceSamples'][-1]['registers'])
    assert registers[0]=='0x1' and registers[3]=='0x72002000' and registers[4]=='0x7000fe78'
    # Completing the API call pops its return. The later original CALL pushes
    # the new return token into the same slot. All other steps are registers.
    registers[1]='0x72002018';registers[2]='0x0';registers[8]='0x101'
    assert b['sliceSamples'][-1]['registers']==registers
    assert b['sliceSamples'][-1]['xmm']==a['sliceSamples'][-1]['xmm']
    assert b['sliceSamples'][-1]['flags']&0x8c5==0x44 # Defined XOR flags only.
    x,y=[r['finalCodeObservation']['stackMemory']for r in [a,b]]
    assert x['readable'] and y['readable'] and x['address']==y['address']=='0x7000fe38'
    expected=bytearray.fromhex(x['hex']);observed=bytes.fromhex(y['hex']);assert len(expected)==len(observed)==384
    base=int(x['address'],16)
    fields=bytes.fromhex('010000003f00')+bytes(12)
    expected[0x7000fea0-base:0x7000fea0-base+18]=fields
    expected[0x7000fe78-base:0x7000fe80-base]=(0x1418105ea).to_bytes(8,'little')
    cookie=prefix['checkedAdditionalCookieResiduals'][1]
    assert cookie['capturedStackWordMatches'] and cookie['stackAddress']=='0x7000feb8'
    expected[0x7000feb8-base:0x7000fec0-base]=int(cookie['expectedRaxBefore'],16).to_bytes(8,'little')
    assert expected==observed
    allocation=next(c for c in b['apiTrace']if c['function']=='HeapAlloc' and c['raxAfter']=='0x72002000')
    assert allocation['handled']==1 and int(allocation['arguments'][2],16)==552
    assert 0x72002000<=int(registers[1],16)<=0x72002000+552-int(registers[8],16)
    return dict(status='CAPTURED_GTA_METADATA_TO_MEMORY_FILL_ENTRY_EXPLAINED_NOT_GAMEPLAY',
        actualInstructionBytes=31,completedInstructionDelta=7,registersMatched=16,
        unchangedVectors=16,stackBytesExplained=384,clockConditionedBytes=8,
        metadataDefinedBytes=18,returnToken='0x1418105ea',fillDestination=registers[1],fillByte=0,fillBytes=257,
        actualAllocationBytes=552,requestedRangeInsideActualAllocation=True,
        bitTestNotYetExecutedInTheseCaptures=True,completeWindowsStateEquivalenceProven=False,
        gameInitializationComplete=False,graphicsInitialized=False,gameplayQualified=False,phoneUsed=False)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['before','capture','prepared','output']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();before,after=[read(p)for p in [args.before,args.capture]]
    assert after['previousStartupReceiptSHA256']==sha(args.before)
    for path,record in [(args.before,before),(args.capture,after)]:
        for name,digest in record['artifactSHA256'].items():assert sha(path.parent/name)==digest,name
        for name,digest in record['sourceSHA256'].items():assert sha(path.parent/'sources'/name)==digest,name
        assert read(path.parent/'reentry.stdout')==record['result']
    manifest_path=args.prepared/'prepared/manifest.json';manifest=read(manifest_path)
    assert sha(manifest_path)==before['manifestSHA256']==after['manifestSHA256']
    report=check(before,after,manifest);rejected=[]
    for name in ['register','metadata','returnToken','definedFlag','allocation','instructionBytes','count','cookie']:
        x,y=copy.deepcopy(before),copy.deepcopy(after)
        if name=='register':y['result']['sliceSamples'][-1]['registers'][1]='0x72002019'
        elif name in ['metadata','returnToken']:
            memory=y['result']['finalCodeObservation']['stackMemory'];raw=bytearray.fromhex(memory['hex'])
            raw[(0x7000fea0 if name=='metadata'else 0x7000fe78)-int(memory['address'],16)]^=1;memory['hex']=raw.hex()
        elif name=='definedFlag':y['result']['sliceSamples'][-1]['flags']^=1
        elif name=='allocation':
            next(c for c in y['result']['apiTrace']if c['function']=='HeapAlloc'and c['raxAfter']=='0x72002000')['arguments'][2]='0x100'
        elif name=='instructionBytes':x['result']['finalCodeObservation']['imageProbes'][-1]['hex']='00'*32
        elif name=='count':y['nativeBudgetDelta']+=1
        else:y['result']['apiTrace'][113]['raxBefore']='0xbad'
        try:check(x,y,manifest)
        except AssertionError:rejected.append(name)
        else:raise AssertionError('Altered state explanation accepted: '+name)
    files=[Path(__file__),ROOT/'Scripts/compare_jsnow_text_startup.py',ROOT/'Scripts/replay_jsnow_startup_window.py']
    report.update(beforeReceiptSHA256=sha(args.before),captureReceiptSHA256=sha(args.capture),
        manifestSHA256=sha(manifest_path),changedEvidenceRejected=rejected,rawEvidenceModified=False,
        sourceSHA256={str(p.relative_to(ROOT)):sha(p)for p in files})
    with args.output.open('x')as stream:stream.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))

if __name__=='__main__':main()
