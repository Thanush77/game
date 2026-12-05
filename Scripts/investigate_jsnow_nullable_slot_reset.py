#!/usr/bin/env python3
"""Data-only investigation of the actually reached nullable-slot reset."""
import sys
sys.dont_write_bytecode=True
import json,struct
from pathlib import Path
import check_jsnow_constructor_batch_model as core
from jsnow_post_stop_requests import _paired_spans,_captured
from investigate_jsnow_pointer_array_reset import runtime_functions
from investigate_jsnow_owner_buffers_reset import decode
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
START,END,IMAGE=0x7d5080,0x7d50cd,0x140000000
EXPECTED='48895c24084889742410574883ec20488d590833f6488bf9488b034885c07407c68030160000ff488b0b4885c9740b488bd3e8559584ff488933488b5c2430668937488b7424384883c4205fc3'

def require(v,why):
    if not v:raise ValueError(why)

def body(v):require(type(v)is bytes and len(v)==77 and v.hex()==EXPECTED,'exact-current-body')
def zero_slot(v):require(type(v)is bytes and len(v)>=16 and struct.unpack_from('<Q',v,8)[0]==0,'actual-paired-null-slot')

def main():
    output=BASE/'nullable-slot-reset-investigation-v1.json';require(not output.exists(),'fresh-output')
    capture=BASE/'gta-owner-buffers-reset-startup-retry-v1';parent=BASE/'gta-owner-buffers-reset-code-v1'
    names=('Scripts/investigate_jsnow_nullable_slot_reset.py','Scripts/investigate_jsnow_owner_buffers_reset.py',
        'Scripts/investigate_jsnow_pointer_array_reset.py','Scripts/jsnow_post_stop_requests.py','Scripts/check_jsnow_constructor_batch_model.py')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},evidenceSHA256={},
        newBodyExecuted=False,exactSubsystemIdentified=False,gameFrameProduced=False,phoneUsed=False,
        originalGamePatched=False,runtimeChanged=False,unknownNonNullCalleeQualified=False)
    def load(p):
        r['evidenceSHA256'][str(p.relative_to(ROOT))]=sha(p);return read(p)
    try:
        receipt=load(capture/'receipt.json');core.verify_files(capture,receipt)
        require(receipt['status']=='ORIGINAL_GTA_OWNER_BUFFERS_RESET_CONTINUATION_OBSERVED_NOT_GAMEPLAY' and receipt['stage']=='complete','completed-capture')
        require(receipt['comparison']['allPriorAPIRecordsCompared'] and receipt['comparison']['priorAPIRecordsCompared']==32919,'retained-prefix')
        raw=load(capture/'reentry.stdout');require(raw==receipt['result'],'raw-binding')
        require(raw['status']==10 and raw['resumeAddress']==hex(IMAGE+START) and not raw['apiTraceTruncated'] and not raw['observationWallLimitReached'],'actual-stop')
        tail=load(BASE/'owner-buffers-api-tail-qualified-v1.json')
        core.verify_files(BASE,tail)
        for n,h in tail['evidenceSHA256'].items():require(sha(ROOT/n)==h,'tail-evidence')
        require(tail['captureReceiptSHA256']==sha(capture/'receipt.json') and tail['records']==184 and tail['fullNewTailAudited'],'actual-tail-audit')
        recipe=load(parent/'receipt.json');core.verify_files(parent,recipe)
        m=load(parent/'prepared/manifest.json')
        require(sha(parent/'receipt.json')==receipt['preparedReceiptSHA256'] and sha(parent/'prepared/manifest.json')==receipt['manifestSHA256'],'parent-binding')
        responses=load_responses=capture/'post-stop-responses.jsonl'
        r['evidenceSHA256'][str(responses.relative_to(ROOT))]=sha(responses)
        values=[json.loads(x)for x in responses.read_text().splitlines()]
        require(values[-1]['closed'] and values[-1]['cpuResultAndSnapshotUnchanged'] and not values[-1]['guestExecutionResumed'],'closed-reader')
        spans=_paired_spans(raw)+_paired_spans(dict(responses=values))
        code=_captured(spans,IMAGE+START,77);body(code)
        snap=raw['sliceSamples'][-1];regs=[int(v,16)for v in snap['registers']]
        require(snap['ip']==hex(IMAGE+START) and regs[1]==0x1425bbb88 and regs[4]==0x7000fed8,'actual-registers')
        obj=_captured(spans,regs[1],32);zero_slot(obj)
        stack=snap['stackMemory'];data=bytes.fromhex(stack['hex']);off=regs[4]-int(stack['address'],16)
        require(stack['readable'] and len(data)==stack['bytes'] and 0<=off<=len(data)-8,'actual-stack')
        returned=struct.unpack_from('<Q',data,off)[0];require(returned==0x1407d313b,'actual-return')
        caller=m['operations'][str(0x7d3136)]
        require(caller['callTarget']==START and caller['bytes']==caller['guardExpectedBytes'] and returned in m['returnSites'],'retained-caller')
        original=Path(receipt['localInputBinding']['files'][0]['localPreparationFile'])
        require(sha(original)==m['inputSHA256']==receipt['gameSHA256'],'original-input')
        r['evidenceSHA256'][str(original.relative_to(ROOT))]=sha(original)
        frozen=BASE/'constructor-complete-profile-design-v1/compiler-tree'
        sys.path.insert(0,str(frozen/'jsnow/Compiler'));import PrepareInstructions as pi;import PreparePE
        for n in ('PreparePE.py','PrepareInstructions.py'):
            logical='jsnow/Compiler/'+n;require(sha(frozen/logical)==m['sourceSHA256'][logical],'frozen-decoder-emitter')
            r['sourceSHA256'][str((frozen/logical).relative_to(ROOT))]=sha(frozen/logical)
        decoded=decode(spans,IMAGE+START,EXPECTED,23,pi,PreparePE)
        require([i['target']for i in decoded['instructions']if i.get('control')=='call']==['0x14001e60c'],'conditional-callee')
        callee=m['operations'][str(0x1e60c)]
        require(callee['control']=='unsupported' and callee.get('codeWindowRequired'),'unknown-callee-stop')
        require(set(i['rva']for i in decoded['instructions']) & set(map(int,m['operations']))=={START},'minimal-coverage')
        metadata=runtime_functions(original,[IMAGE+START]);require(metadata[hex(IMAGE+START)]['beginRVA']==START and metadata[hex(IMAGE+START)]['endRVA']==END,'original-function-metadata')
        rejected=[]
        def reject(name,action):
            try:action()
            except (ValueError,AssertionError,TypeError):rejected.append(name)
            else:raise AssertionError('bad evidence accepted:'+name)
        reject('short-body',lambda:body(code[:-1]));reject('changed-body',lambda:body(b'\x90'+code[1:]));reject('changed-ret',lambda:body(code[:-1]+b'\x90'))
        reject('short-object',lambda:zero_slot(obj[:15]));bad=bytearray(obj);bad[8]=1;reject('wrong-actual-slot',lambda:zero_slot(bytes(bad)))
        r.update(status='PAIRED_CURRENT_NULLABLE_SLOT_RESET_INSPECTED_NOT_PREPARED_OR_EXECUTED',**decoded,
            captureReceiptSHA256=sha(capture/'receipt.json'),preparationReceiptSHA256=sha(parent/'receipt.json'),
            apiTailQualificationSHA256=sha(BASE/'owner-buffers-api-tail-qualified-v1.json'),manifestSHA256=receipt['manifestSHA256'],
            originalSHA256=m['inputSHA256'],decoderSHA256=m['decoderSHA256'],finalCPUSnapshot=snap,
            actualReturnToken=hex(returned),retainedCaller=caller,currentPairedObject=dict(address=hex(regs[1]),bytes=len(obj),hex=obj.hex()),
            nullPathExpectedInstructions=20,conditionalCallee=callee,conditionalCalleeRVA=0x1e60c,
            conditionalNonNullMarkerOffset=0x1630,nonNullPathStopsBeforeUnknownHelper=True,
            originalRuntimeFunctionMetadata=metadata,rejectedEvidenceControls=rejected,
            fullGameInitializationQualified=False,wholeWindowsOracle=False)
        require(all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items()),'sources-stable')
        require(all(sha(ROOT/n)==h for n,h in r['evidenceSHA256'].items()),'evidence-stable')
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:output.write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],instructions=len(r['instructions']),actualSlot=0,rejectedEvidenceControls=len(r['rejectedEvidenceControls']))))

if __name__=='__main__':main()
