#!/usr/bin/env python3
"""Explain the actual 16-instruction initializer prefix, not just a changed PC.

The literal control-flow path, scalar register effects, arithmetic flags and
five return/save stack words are checked. The loaded global's pre-value is
deduced conditionally from this path and final EAX, not independently captured.
This is not a Windows behavior oracle or proof of the callee's implementation.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from compare_jsnow_initializer_progress import compare_prefix
from inspect_jsnow_initializer_images import decode_prefix

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

PATH=[(0x1804ff2,'ffd0'),(0x194df54,'4883ec28'),(0x194df58,'e80b316bfe'),
      (0x1068,'48895c2408'),(0x106d,'55'),(0x106e,'4883ec30'),(0x1072,'8b0548a4f101'),
      (0x1078,'a801'),(0x107a,'752c'),(0x107c,'83c801'),(0x107f,'488d0d0a81f101'),
      (0x1086,'41b101'),(0x1089,'4533c0'),(0x108c,'ba0000201d'),(0x1091,'890529a4f101'),
      (0x1097,'e8c4cf2d01')]

def explain(before,after,manifest):
    a,b=before['result'],after['result']
    assert a['status']==6 and a['resumeAddress']=='0x141804ff2'and a['stopTarget']=='0x14194df54'
    assert b['status']==10 and b['resumeAddress']==b['stopTarget']=='0x1412de060'
    assert not b['interpreterInstructions']and not b['apiTraceTruncated']and not b['observationWallLimitReached']
    assert b['nativeInstructions']-a['nativeInstructions']==len(PATH)==16
    assert b['apiCalls']==a['apiCalls']==226 and len(a['apiTrace'])==len(b['apiTrace'])==223
    for rva,code in PATH:
        op=manifest['operations'][str(rva)];assert op['bytes']==op['guardExpectedBytes']==code
    assert manifest['operations'][str(0x194df58)]['callTarget']==0x1068
    assert manifest['operations'][str(0x1097)]['callTarget']==0x12de060
    assert manifest['operations'][str(0x12de060)]['codeWindowRequired']
    old_state=a['sliceSamples'][-1];state=b['sliceSamples'][-1]
    regs=[int(v,16)for v in old_state['registers']];assert regs[0]==0x14194df54 and regs[4]==0x7000ff70
    expected=list(regs);expected[0]=1;expected[1]=0x141f19190;expected[2]=0x1d200000
    expected[4]-=8+40+8+8+48+8;expected[8]=0;expected[9]=(expected[9]&~255)|1
    assert [int(v,16)for v in state['registers']]==expected
    # XOR R8D,R8D is the last flag-setting instruction on this exact path.
    # CF/PF/AF/ZF/SF/OF become 0/1/0/1/0/0 in JSNOW; AF is architecturally
    # undefined for XOR, so only the documented defined flag bits are qualified.
    defined_mask=0x8c5;assert state['flags']&defined_mask==0x44
    assert state['flags']&~0x8d5==old_state['flags']&~0x8d5
    memory=state['stackMemory'];raw=bytes.fromhex(memory['hex']);assert memory['readable']and len(raw)==memory['bytes']
    stack_words=[]
    for address,value in ((0x7000fef8,0x14000109c),(0x7000ff30,regs[5]),
                          (0x7000ff38,0x14194df5d),(0x7000ff40,regs[3]),(0x7000ff68,0x141804ff4)):
        offset=address-int(memory['address'],16);assert 0<=offset<=len(raw)-8
        assert int.from_bytes(raw[offset:offset+8],'little')==value
        stack_words.append(dict(address=hex(address),value=hex(value)))
    terminal=b['terminalImageObservation'];assert terminal['cpuResultAndSnapshotUnchanged']
    windows=terminal['windows'];assert len(windows)==4
    view=windows[0];assert view['requestAdmitted']and view['window']['readable']and view['window']['bytes']==4096
    assert view['window']['address']==b['resumeAddress']and len(bytes.fromhex(view['window']['hex']))==4096
    assert windows[1]==view # IP and stop target are the same address here.
    code=b['finalCodeObservation']['imageProbes'][-1]
    assert code['readable']and code['bytes']==32 and code['address']==b['resumeAddress']
    assert view['window']['hex'].startswith(code['hex'])
    return dict(originalPathInstructions=len(PATH),path=[dict(address=hex(0x140000000+r),bytes=c)for r,c in PATH],
        everyFinalGeneralRegisterMatchesLiteralPath=True,definedFlagsChecked=True,undefinedXorAuxiliaryFlagNotQualified=True,
        stackReturnAndSaveWords=stack_words,loadedGlobalPreValueConditionallyDeduced=0,
        loadedGlobalPreValueIndependentlyCaptured=False,globalStoreIndependentlyReadBack=False,
        newCalleeAddress=b['resumeAddress'],nextCalleeCapturedBytes=4096,
        nextCodeGuardRejectsOldUncoveredByte=True,nextCalleeExecuted=False,
        nextCallArguments=dict(rcx=hex(expected[1]),rdx=hex(expected[2]),r8=hex(expected[8]),r9=hex(expected[9])),
        sizeArgumentMeaningEstablished=False,allocationActuallyPerformed=False,windowsBehaviorOracle=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('capture','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();after=read(a.capture);previous=BASE/'gta-cpuid-startup-v1/receipt.json';before=read(previous)
    prepared=BASE/'gta-live-initializer-code-v1';recipe=read(prepared/'receipt.json');manifest=read(prepared/'prepared/manifest.json')
    assert after['status']=='ORIGINAL_GTA_INITIALIZER_GUARDED_CONTINUATION_OBSERVED_NOT_GAMEPLAY'and not after.get('failure')
    assert after['previousStartupReceiptSHA256']==sha(previous)
    assert after['manifestSHA256']==recipe['manifestSHA256']==sha(prepared/'prepared/manifest.json')
    assert after['preparedReceiptSHA256']==sha(prepared/'receipt.json')
    for folder,record in ((a.capture.parent,after),(prepared,recipe)):
        for n,d in record['artifactSHA256'].items():assert sha(folder/n)==d,n
        for n,d in record['sourceSHA256'].items():assert sha(ROOT/n)==d,n
    assert read(a.capture.parent/'reentry.stdout')==after['result']
    prefix=compare_prefix(before,after,manifest);assert prefix==after['comparison']
    findings=explain(before,after,manifest);rejections=[]
    for label in ('instructionCount','register','definedFlags','returnToken','savedRegister','changedLiteralPath','changedTargetCode','extraApi','newBoundary'):
        bad=copy.deepcopy(after);model=copy.deepcopy(manifest);result=bad['result'];state=result['sliceSamples'][-1]
        if label=='instructionCount':result['nativeInstructions']+=1
        elif label=='register':state['registers'][2]='0x0'
        elif label=='definedFlags':state['flags']^=0x40
        elif label in ('returnToken','savedRegister'):
            memory=state['stackMemory'];raw=bytearray.fromhex(memory['hex'])
            raw[(0x7000fef8 if label=='returnToken'else 0x7000ff40)-int(memory['address'],16)]^=1;memory['hex']=raw.hex()
        elif label=='changedLiteralPath':model['operations'][str(0x108c)]['guardExpectedBytes']='90'*5
        elif label=='changedTargetCode':result['terminalImageObservation']['windows'][0]['window']['hex']='00'*4096
        elif label=='extraApi':result['apiCalls']+=1
        else:result['resumeAddress']='0x1412de061'
        try:explain(before,bad,model)
        except AssertionError:rejections.append(label)
        else:raise AssertionError('Changed initializer path admitted '+label)
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder)==manifest['decoderSHA256']
    next_view=after['result']['terminalImageObservation']['windows'][0]['window']
    candidates=decode_prefix(decoder,int(next_view['address'],16),bytes.fromhex(next_view['hex']))
    report=dict(status='ORIGINAL_GTA_INITIALIZER_PREFIX_REGISTERS_FLAGS_AND_CALL_STACK_EXPLAINED_NOT_GAMEPLAY',
        beforeReceiptSHA256=sha(previous),captureReceiptSHA256=sha(a.capture),manifestSHA256=after['manifestSHA256'],
        prefixComparison=prefix,findings=findings,changedEvidenceRejected=rejections,
        nativeBudgetDelta=after['nativeBudgetDelta'],apiDispatchDelta=after['apiDispatchDelta'],
        candidateNextCalleePrefix=candidates,newApiBehaviorRequiredByThisPrefix=False,
        nextRequirement='Inspect and prepare the actual newly captured original callee, then qualify its reached dependencies; do not infer allocator behavior from its argument alone',
        originalGamePatched=False,runtimeChanged=False,startupComplete=False,graphicsInitialized=False,
        gameFrameProduced=False,gameplayQualified=False,phoneUsed=False,fps120Qualified=False,
        phone10PercentQualified=False,fiveHourHeatQualified=False,
        sourceSHA256={**after['sourceSHA256'],'Scripts/inspect_jsnow_live_initializer_progress.py':sha(Path(__file__).resolve())})
    with a.output.open('x')as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],nativeBudgetDelta=report['nativeBudgetDelta'],nextAddress=findings['newCalleeAddress'],controls=len(rejections))))

if __name__=='__main__':main()
