#!/usr/bin/env python3
"""Inspect the reached type factory and its actual zero-selector helper closure."""
import sys
sys.dont_write_bytecode=True
import json,struct
from pathlib import Path
import check_jsnow_constructor_batch_model as core
from jsnow_post_stop_requests import _paired_spans,_captured,_StreamDecoder
from investigate_jsnow_pointer_array_reset import runtime_functions
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
IMAGE=0x140000000
BODIES=((0x7d5bdc,0x7d5d27,'factory'),(0x7d2e50,0x7d2ea3,'type-zero-constructor'),
        (0x7d66e0,0x7d670b,'scalar-argument-wrapper'),(0x7d6a3c,0x7d6ac2,'scalar-field-initializer'))

def require(v,why):
    if not v:raise ValueError(why)

def decode(spans,lo,hi,pi):
    raw=_captured(spans,IMAGE+lo,hi-lo);require(len(raw)==hi-lo,'complete-body:'+hex(lo))
    at=lo;items=[];decoder=_StreamDecoder()
    try:
        while at<hi:
            op=decoder.one(raw[at-lo:at-lo+15]);n=op['length'];op['bytes']=raw[at-lo:at-lo+n].hex()
            require(at+n<=hi,'whole-final-instruction')
            special=pi.special_instruction(op,IMAGE+at)
            require(op['allowed']or special is not None,'existing-emitter-required:'+hex(at))
            item=dict(rva=at,address=hex(IMAGE+at),hex=op['bytes'],decoded=op,successors=[at+n])
            if special is not None:item['existingFrozenSpecialEmitter']=special
            if op['opcode']==0xe8:item.update(control='call',targetRVA=at+n+op['displacement'],successors=[at+n+op['displacement'],at+n])
            elif op['opcode']in (0xe9,0xeb):item.update(control='branch',successors=[at+n+op['displacement']])
            elif 0x70<=op['opcode']<=0x7f or 0x180<=op['opcode']<=0x18f:item.update(control='conditional-branch',successors=[at+n+op['displacement'],at+n])
            elif op['opcode']==0xc3:item.update(control='return',successors=[])
            items.append(item);at+=n
    finally:decoder.close()
    require(at==hi and items[-1].get('control')=='return','exact-original-ret-extent')
    return dict(rva=lo,address=hex(IMAGE+lo),endRVA=hi,bytes=len(raw),hex=raw.hex(),instructions=items)

def main():
    capture=BASE/'gta-nullable-slot-reset-startup-v2';parent=BASE/'gta-nullable-slot-reset-code-v1'
    out=BASE/'type-factory-investigation-v1.json';require(not out.exists(),'fresh-output')
    names=('Scripts/investigate_jsnow_type_factory.py','Scripts/jsnow_post_stop_requests.py',
        'Scripts/investigate_jsnow_pointer_array_reset.py','Scripts/check_jsnow_constructor_batch_model.py')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},evidenceSHA256={},
        exactSubsystemIdentified=False,newBodiesExecuted=False,preparedCodeGenerated=False,
        runtimeChanged=False,originalGamePatched=False,gameFrameProduced=False,phoneUsed=False,
        currentAllocationResultObserved=False,unknownCallbackBehaviorQualified=False)
    def load(p):r['evidenceSHA256'][str(p.relative_to(ROOT))]=sha(p);return read(p)
    try:
        receipt=load(capture/'receipt.json');core.verify_files(capture,receipt)
        require(receipt['status']=='ORIGINAL_GTA_NULLABLE_SLOT_RESET_CONTINUATION_OBSERVED_NOT_GAMEPLAY' and receipt['stage']=='complete','complete-capture')
        require(receipt['comparison']['allPriorAPIRecordsCompared'] and receipt['comparison']['priorAPIRecordsCompared']==33103,'complete-prior-prefix')
        raw=load(capture/'reentry.stdout');require(raw==receipt['result'],'raw-binding')
        require(raw['status']==10 and raw['resumeAddress']==hex(IMAGE+BODIES[0][0]),'actual-stop')
        require(not raw['apiTraceTruncated'] and not raw['observationWallLimitReached'],'bounded-complete-observation')
        comparison=load(BASE/'nullable-slot-reset-progress-comparison-v1.json')
        clocks=load(BASE/'nullable-slot-reset-snapshot-differences-qualified-v1.json');core.verify_files(BASE,clocks)
        for n,h in clocks['evidenceSHA256'].items():require(sha(ROOT/n)==h,'bound-clock-audit')
        require(clocks['proof']['commonCheckpoints']==37 and clocks['proof']['byteIdenticalSnapshots']==34,'shared-snapshot-audit')
        recipe=load(parent/'receipt.json');core.verify_files(parent,recipe)
        m=load(parent/'prepared/manifest.json');require(receipt['preparedReceiptSHA256']==sha(parent/'receipt.json') and receipt['manifestSHA256']==sha(parent/'prepared/manifest.json'),'current-preparation-binding')
        original=Path(receipt['localInputBinding']['files'][0]['localPreparationFile']);require(sha(original)==m['inputSHA256']==receipt['gameSHA256'],'original-input')
        r['evidenceSHA256'][str(original.relative_to(ROOT))]=sha(original)
        responses=capture/'post-stop-responses.jsonl';r['evidenceSHA256'][str(responses.relative_to(ROOT))]=sha(responses)
        rr=[json.loads(v)for v in responses.read_text().splitlines()];require(rr[-1]['closed']and rr[-1]['cpuResultAndSnapshotUnchanged']and not rr[-1]['guestExecutionResumed'],'closed-reader')
        spans=_paired_spans(raw)+_paired_spans(dict(responses=rr));snapshot=raw['sliceSamples'][-1]
        require(int(snapshot['registers'][1],16)==0 and snapshot['ip']==raw['resumeAddress'],'actual-zero-selector')
        sp=int(snapshot['registers'][4],16);stack=snapshot['stackMemory'];sb=bytes.fromhex(stack['hex']);off=sp-int(stack['address'],16)
        require(stack['readable']and off==64 and len(sb)==stack['bytes'],'actual-stack')
        returned=struct.unpack_from('<Q',sb,off)[0];require(returned==0x1407d30d3,'actual-return')
        caller=m['operations'][str(0x7d30ce)];require(caller['callTarget']==BODIES[0][0]and caller['bytes']==caller['guardExpectedBytes']and returned in m['returnSites'],'retained-caller')
        frozen=BASE/'constructor-complete-profile-design-v1/compiler-tree';sys.path.insert(0,str(frozen/'jsnow/Compiler'));import PrepareInstructions as pi
        for name in ('PrepareInstructions.py','PrepareFloatingInstructions.py','PrepareVectorInstructions.py'):
            logical='jsnow/Compiler/'+name;require(sha(frozen/logical)==m['sourceSHA256'][logical],'frozen-emitter')
            r['sourceSHA256'][str((frozen/logical).relative_to(ROOT))]=sha(frozen/logical)
        bodies=[];allops={};metadata=runtime_functions(original,[IMAGE+lo for lo,hi,label in BODIES])
        for lo,hi,label in BODIES:
            value=decode(spans,lo,hi,pi);value['label']=label;bodies.append(value)
            require(metadata[hex(IMAGE+lo)]['beginRVA']==lo and metadata[hex(IMAGE+lo)]['endRVA']==hi,'original-function-metadata:'+label)
            for i in value['instructions']:require(i['rva']not in allops,'nonoverlapping-bodies');allops[i['rva']]=i
        require([v['bytes']for v in bodies]==[331,83,43,134],'expected-body-extents')
        factory=bodies[0]['instructions'];calls=[i for i in factory if i.get('control')=='call']
        require(len(factory)==90 and len(calls)==18,'complete-factory-inventory')
        require({i['targetRVA']for i in calls if i['rva']in(0x7d5d09,0x7d5d16)}=={0x1000,0x7d2e50},'zero-selector-callees')
        require(allops[0x7d5be6]['successors']==[0x7d5d04,0x7d5bec]and allops[0x7d5d04]['hex']=='b9e8000000','actual-selection-and-size')
        allocator=[m['operations'][str(i)]for i in(0x1000,0x1005)]
        require([v['bytes']for v in allocator]==['ba10000000','e9d6020000'],'retained-aligned-allocator-thunk')
        constants=[]
        for value in bodies:
            for item in value['instructions']:
                op=item['decoded']
                if op['ripRelative']and op['opcode']==0x110 or op['ripRelative']and op['opcode']in(0x15c,0x159):
                    address=IMAGE+item['rva']+op['length']+op['displacement'];data=_captured(spans,address,4)
                    constants.append(dict(instruction=item['address'],address=hex(address),bytes=4,paired=len(data)==4,hex=data.hex()))
        require(len(constants)==5 and not any(v['paired']for v in constants),'uncaptured-dynamic-literals')
        callback_targets=sorted({i['targetRVA']for i in bodies[-1]['instructions']if i.get('control')=='call'})
        require(callback_targets==[0x7d5884,0x7d6738],'conditional-callbacks')
        old=set(map(int,m['operations']));existing_selected={at:m['operations'][str(at)]for at in allops if at in old}
        unsupported_successors=sorted({target for v in bodies for i in v['instructions']for target in i['successors']if target not in allops and target not in old})
        require(all(i.get('control')=='call' or all(target in allops or target in old for target in i['successors']) for v in bodies for i in v['instructions']),'no-unbound-noncall-edge')
        r.update(status='PAIRED_REACHED_ZERO_SELECTOR_FACTORY_AND_LOCAL_FLOAT_HELPERS_INSPECTED_NOT_PREPARED_OR_EXECUTED',
            captureReceiptSHA256=sha(capture/'receipt.json'),preparationReceiptSHA256=sha(parent/'receipt.json'),manifestSHA256=receipt['manifestSHA256'],
            originalSHA256=m['inputSHA256'],decoderSHA256=m['decoderSHA256'],bodies=bodies,totalBytes=sum(v['bytes']for v in bodies),
            totalSelectedInstructions=len(allops),existingSelectedOperations=existing_selected,newPotentialUnsupportedCallTargets=unsupported_successors,
            allRequiredFormsHaveExistingEmitter=True,unknownInstructionSemanticsAdded=False,
            originalRuntimeFunctionMetadata=metadata,finalCPUSnapshot=snapshot,actualReturnToken=hex(returned),retainedCaller=caller,
            selectedType=0,requestedAllocationBytes=232,selectedAllocatorRVA=0x1000,retainedAllocatorThunk=allocator,
            selectedConstructorRVA=0x7d2e50,constructorClearsEightDWORDsAtOffsets=[60+i*24 for i in range(8)],
            finalDWORDReachesAllocationEnd=60+7*24+4==232,dynamicUncapturedFloatInputs=constants,
            callbackTargets=callback_targets,currentConstructorClearsChildPointer=True,
            callbackSkippingIsPathReasoningNotExecutedPerInstructionTrace=True,
            exceptionalFloatAndNondefaultMXCSRRemainExplicitStops=True,
            nextSmallestJustifiedChange='Prepare the selected factory/constructor/wrapper/initializer with unchanged emitters; qualify exact original compound behavior and explicit unsupported callbacks before replay.',
            nextEvidenceNeeded=['Independent exact-byte compound Intel and rejected-behavior qualification.','Actual allocation result, scalar inputs/MXCSR and following state from original-entry continuation.'],
            wholeWindowsOracle=False,startupComplete=False,graphicsInitialized=False)
        require(all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items()),'sources-stable')
        require(all(sha(ROOT/n)==h for n,h in r['evidenceSHA256'].items()),'evidence-stable')
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:out.write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in('status','totalBytes','totalSelectedInstructions','newPotentialUnsupportedCallTargets')}))

if __name__=='__main__':main()
