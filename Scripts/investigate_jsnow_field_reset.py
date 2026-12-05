#!/usr/bin/env python3
"""Inspect saved reached original field-reset bytes; never execute guest code."""
import copy
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT/'Reports/local/jsnow-gta-intake-20261109'
CAPTURE = BASE/'gta-initializer-followup-v1'
PREPARED = BASE/'gta-initializer-code-v1'
OUTPUT = BASE/'reached-field-reset-investigation-v1'
IMAGE, START, LENGTH = 0x140000000, 0x35d0c4, 252


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def spans(value,pointer=''):
    if isinstance(value,dict):
        if value.get('readable') and 'address' in value and 'hex' in value:
            yield int(value['address'],16),bytes.fromhex(value['hex']),pointer
        for key,child in value.items():
            yield from spans(child,pointer+'/'+key)
    elif isinstance(value,list):
        for index,child in enumerate(value):
            yield from spans(child,pointer+'/'+str(index))


def current_zero_object_proof(data,stack,rsp,call_targets):
    assert len(data)==256 and not any(data)
    assert rsp==0x7000fec8
    assert struct.unpack_from('<Q',stack,0x40)[0]==0x140462693
    assert call_targets==[0x12d18d0,0x12d18d0,0x1e60c]
    return True


def main():
    assert not OUTPUT.exists()
    receipt=read(CAPTURE/'receipt.json');result=read(CAPTURE/'reentry.stdout')
    assert result==receipt['result']
    assert receipt['status']=='ORIGINAL_GTA_INITIALIZER_FOLLOWUP_OBSERVED_NOT_GAMEPLAY'
    assert receipt['artifactSHA256']['reentry.stdout']==sha(CAPTURE/'reentry.stdout')
    assert result['status']==10 and result['stopAddress']==result['stopTarget']==result['resumeAddress']==hex(IMAGE+START)
    assert result['postStopCodeBandCPUResultAndSnapshotUnchanged']
    manifest=read(PREPARED/'prepared/manifest.json');parent=read(PREPARED/'receipt.json')
    assert parent['manifestSHA256']==receipt['manifestSHA256']==sha(PREPARED/'prepared/manifest.json')
    assert manifest['inputSHA256']==receipt['gameSHA256']
    prior=manifest['operations'];placeholder=prior[str(START)]
    assert placeholder.get('codeWindowRequired') and placeholder['bytes']=='62'
    page=result['postStopCodeBand']['pages'][8]
    assert page['requestAdmitted'] and page['first']==page['second'] and page['first']['readable']
    assert page['first']['address']=='0x14035d000' and page['first']['bytes']==4096
    data=bytes.fromhex(page['first']['hex'])[0xc4:0xc4+LENGTH]
    assert len(data)==LENGTH and data[-7:].hex()=='415f415e415cc3'
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    instructions=[];edges=[];at=START
    # --one avoids the utility's64-instruction whole-argument limit. Each
    # invocation decodes at most15 ORIGINAL bytes as data; no game instruction
    # is executed and no compiler/preparation or native build is invoked.
    while at<START+LENGTH:
        offset=at-START
        response=subprocess.run([str(decoder),'--one',data[offset:offset+15].hex()],
                                capture_output=True,text=True,check=True,timeout=5)
        operations=json.loads(response.stdout)['operations'];assert len(operations)==1
        operation=operations[0];count=operation['length'];assert 0<count<=15
        raw=data[offset:offset+count];assert len(raw)==count
        instructions.append(dict(rva=at,hex=raw.hex(),decode=operation))
        if operation['opcode']==0xe8:
            edges.append(dict(kind='conditional-call-handoff-not-executed',sourceRVA=at,
                              targetRVA=at+count+operation['displacement']))
        at+=count
    assert at==START+LENGTH and len(instructions)==65
    assert instructions[-1]['rva']==0x35d1bf and instructions[-1]['decode']['opcode']==0xc3
    assert [(e['sourceRVA'],e['targetRVA']) for e in edges]==[(0x35d120,0x12d18d0),(0x35d130,0x12d18d0),(0x35d15b,0x1e60c)]
    frozen=BASE/'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
    sys.path.insert(0,str(frozen));import PrepareInstructions
    unknown=[];special=[]
    for instruction in instructions:
        operation=dict(instruction['decode'],bytes=instruction['hex']);opcode=operation['opcode']
        if operation['allowed'] and operation['kind']:
            continue
        if opcode in (0xe8,0xc3) or 0x50<=opcode<=0x5f or 0x70<=opcode<=0x7f:
            continue
        lowered=PrepareInstructions.special_instruction(operation,IMAGE+instruction['rva'])
        if lowered is None:
            unknown.append(dict(rva=instruction['rva'],hex=instruction['hex']))
        else:
            special.append(dict(rva=instruction['rva'],hex=instruction['hex'],existingLowering=lowered))
    assert not unknown
    final=result['sliceSamples'][-1];registers=list(map(lambda x:int(x,16),final['registers']))
    assert final['ip']==hex(IMAGE+START) and registers[1]==registers[3]==registers[6]==0x1421e3d50
    object_window=result['terminalImageObservation']['windows'][3]
    assert object_window['requestAdmitted'] and object_window['window']['address']==hex(registers[1])
    original_object=bytes.fromhex(object_window['window']['hex'])
    stack_window=result['finalCodeObservation']['stackMemory']
    assert stack_window['readable'] and stack_window['address']=='0x7000fe88'
    stack=bytes.fromhex(stack_window['hex']);rsp=registers[4]
    word=lambda address:struct.unpack_from('<Q',stack,address-0x7000fe88)[0]
    assert word(rsp)==0x140462693 and word(rsp+48)==0x1404630da
    assert word(rsp+112)==0x1419579f4 and word(rsp+160)==0x141804ff4
    assert word(rsp+40)==0x1419c0ac8 and word(rsp+120)==0x1419b48f0
    assert word(rsp+168)==0x1419b48e8  # Saved iterator slot; loop's actual call uses+8.
    chain=[(0x19579ef,0x463074),(0x4630d5,0x462620),(0x46268e,START)]
    for source,target in chain:
        assert prior[str(source)]['callTarget']==target
    frame_rsp=rsp-3*8-0x40;scalar_at=frame_rsp+0x2c
    scalar=stack[scalar_at-0x7000fe88:scalar_at-0x7000fe88+4]
    assert frame_rsp==0x7000fe70 and scalar_at==0x7000fe9c and scalar.hex()=='01000000'
    targets=[e['targetRVA'] for e in edges]
    current_zero_object_proof(original_object,stack,rsp,targets)
    controls=[]
    for offset in (0x20,0x28,0x30,0x38,0x40,0x48):
        changed=bytearray(original_object);changed[offset]=1
        try:current_zero_object_proof(changed,stack,rsp,targets)
        except AssertionError:controls.append(dict(kind='nonzero-original-pointer',offset=offset))
        else:raise AssertionError('corrupted pointer accepted')
    for name,changed_stack,changed_rsp,changed_targets in (
            ('return-address',stack[:0x40]+b'\0'*8+stack[0x48:],rsp,targets),
            ('stack-frame',stack,rsp+8,targets),
            ('callee-identity',stack,rsp,[0x12d18d0,0x12d18d0,0x1e60d])):
        try:current_zero_object_proof(original_object,changed_stack,changed_rsp,changed_targets)
        except AssertionError:controls.append(dict(kind=name))
        else:raise AssertionError('corrupted evidence accepted')
    current_spans=list(spans(result))
    conditional=[]
    for target in (0x12d18d0,0x1e60c):
        assert prior[str(target)].get('codeWindowRequired')
        found=[dict(pointer=p,address=hex(low),bytes=len(raw)) for low,raw,p in current_spans
               if low<=IMAGE+target and IMAGE+target+16<=low+len(raw)]
        assert not found
        conditional.append(dict(rva=target,currentPreparedOperation=prior[str(target)],
                                currentReadableCaptureFound=False,requiredForCapturedFirstObjectPath=False,
                                unknownBehaviorMustRemainExplicitStop=True))
    pointer_guards=[]
    for iteration in range(2):
        for source,offset,target in ((0x35d120,0x30+8*iteration,0x12d18d0),
                                     (0x35d130,0x40+8*iteration,0x12d18d0),
                                     (0x35d15b,0x20+8*iteration,0x1e60c)):
            assert struct.unpack_from('<Q',original_object,offset)[0]==0
            pointer_guards.append(dict(iteration=iteration,callSiteRVA=source,pointerOffset=offset,
                                       capturedValue=0,callTargetRVA=target,expectedSkippedIfInputUnchanged=True))
    report=dict(schema='jsnow.reached-original-field-reset-investigation/1',
        status='PAIRED_REACHED_ORIGINAL_FIELD_RESET_INSPECTED_NOT_PREPARED_OR_EXECUTED',
        captureReceiptSHA256=sha(CAPTURE/'receipt.json'),captureStdoutSHA256=sha(CAPTURE/'reentry.stdout'),
        priorPreparationReceiptSHA256=sha(PREPARED/'receipt.json'),priorManifestSHA256=sha(PREPARED/'prepared/manifest.json'),
        sourceSHA256={'Scripts/investigate_jsnow_field_reset.py':sha(Path(__file__))},
        frozenEmitterSHA256={str((frozen/name).relative_to(ROOT)):sha(frozen/name) for name in
                            ('PrepareInstructions.py','PrepareVectorInstructions.py','CompileBlocks.py')},
        decoderSHA256=sha(decoder),decoderUse='--one on saved original bytes; no guest execution',
        originalSHA256=manifest['inputSHA256'],selectedOriginalCode=[dict(rva=START,hex=data.hex())],
        byteLength=LENGTH,instructionCount=len(instructions),endExclusiveRVA=START+LENGTH,
        decodedFunction=dict(instructions=instructions,controlEdges=edges),
        pairedCodeSource=dict(pointer='/postStopCodeBand/pages/8',address=page['first']['address'],
                              firstSecondRecordsIdentical=True,fullPageSHA256=hashlib.sha256(bytes.fromhex(page['first']['hex'])).hexdigest(),
                              newPairedReadRequiredForReachedBody=False),
        originalCallerReferences=[dict(sourceRVA=s,targetRVA=t) for s,t in chain],
        actualCurrentState=dict(registers=final['registers'],flags=final['flags'],xmm=final['xmm'],rsp=hex(rsp),
            stackPointer='/finalCodeObservation/stackMemory',activeReturns=[hex(word(rsp+x)) for x in (0,48,112,160)],
            activeTableSlot=hex(word(rsp+120)),savedIteratorSlot=hex(word(rsp+168)),tableEnd=hex(word(rsp+40))),
        actualOriginalObject=dict(pointer='/terminalImageObservation/windows/3/window',address=hex(registers[1]),
            bytes=len(original_object),hex=original_object.hex(),allZero=True,sameRunPairedRead=False,
            witnessScope='Single current checked capture; no historical whole-object or future-other-object equality assumed'),
        originalStackScalarDependency=dict(loadRVA=0x35d0e5,newFrameRSP=hex(frame_rsp),address=hex(scalar_at),
            originalBitsHex=scalar.hex(),originalBits=struct.unpack('<I',scalar)[0],
            sourceWithinCurrentCapturedStack=True,initializedByThisBodyBeforeRead=False,
            destinationObjectOffsets=[12,28],mustPreserveExactBits=True,notAChosenDefault=True),
        conditionalCallGuards=pointer_guards,conditionalUnknownCallees=conditional,
        unknownInstructionLowerings=unknown,existingSpecialLowerings=special,
        corruptedEvidenceRejected=controls,
        boundedExpectedFirstObjectOnly=dict(conditionalCalleeInvocations=0,newAPICallsInsideRoutine=0,
            scalarWritesBits='0x00000001',otherWrittenFieldValuesZero=True,
            postReturnStateBeyondThisRoutineInferred=False,allOtherObjectsProvenEqual=False),
        rankedNextRequirement=[
            'Prepare/qualify exactly this252-byte reached original routine using existing emitters, guarded original bytes and both conditional callees left as explicit stops.',
            'Qualify zero-pointer complete returns with exact stack scalar and nonzero-pointer handoffs; do not supply unknown helper results to GTA.',
            'Only acquire helper bytes/pointed memory if an original nonzero-pointer path is actually reached or separately justified; current reached-body capture is already paired.'],
        originalGamePatched=False,runtimeChanged=False,preparedCodeChanged=False,originalContinuationExecuted=False,
        phoneUsed=False,gameFrameProduced=False,gameplayQualified=False,firstOriginalSceneStillRequired=True)
    OUTPUT.mkdir();(OUTPUT/'analysis.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],bytes=LENGTH,instructions=len(instructions),
                         unknownInstructionLowerings=unknown,corruptedEvidenceRejected=len(controls),
                         output=str((OUTPUT/'analysis.json').relative_to(ROOT)))))


if __name__=='__main__':
    main()
