#!/usr/bin/env python3
"""Plan already-captured code at the actual stop and direct caller continuations.

No new roots, executable bytes, runtime semantics or gameplay are invented.
Caller scanning is bounded static evidence, not a claim those calls will run.
"""
import argparse
import copy
import json
import mmap
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode=True
import check_jsnow_constructor_batch_model as core
import plan_jsnow_captured_frontiers as retained
from jsnow_post_stop_requests import _paired_spans,_captured,_StreamDecoder
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def field(path,key,pretty=False,limit=2097152):
    token=(('\n  'if pretty else'')+'"'+key+'":').encode()
    with path.open('rb')as stream,mmap.mmap(stream.fileno(),0,access=mmap.ACCESS_READ)as data:
        at=data.find(token)
        assert at>=0 and data.find(token,at+len(token))<0,('unique bounded field required',key)
        return json.JSONDecoder().raw_decode(data[at+len(token):at+len(token)+limit].decode().lstrip())[0]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('parent','capture','qualification','structure','original','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    parent,capture,qualification,structure,original,out=[getattr(args,n).resolve()for n in
        ('parent','capture','qualification','structure','original','output')]
    for p in (parent,capture,qualification,structure,original,out):p.relative_to(BASE)
    assert not out.exists()
    recipe=read(parent/'receipt.json');core.verify_files(parent,recipe)
    cp=capture/'receipt.json'
    metadata={k:field(cp,k,True)for k in ('status','stage','sourceSHA256','artifactSHA256',
        'preparedReceiptSHA256','manifestSHA256','comparison','sharedSnapshotComparison')}
    assert metadata['stage']=='complete'and'OBSERVED_NOT_GAMEPLAY'in metadata['status']
    assert metadata['comparison']['allPriorAPIRecordsCompared']and metadata['comparison']['priorAPIRecordsCompared']==33406
    core.verify_files(capture,metadata)
    assert metadata['preparedReceiptSHA256']==sha(parent/'receipt.json')
    assert metadata['manifestSHA256']==recipe['manifestSHA256']
    proof=read(qualification);core.verify_files(qualification.parent,proof)
    structural=read(structure);core.verify_files(structure.parent,structural)
    assert proof['preparationReceiptSHA256']==structural['preparationReceiptSHA256']==sha(parent/'receipt.json')
    assert proof['status']=='REPAIRED_CAPTURED_SPLIT_INSTRUCTIONS_INTEL_STATE_MEMORY_AND_REJECTIONS_CHECKED_NOT_GAMEPLAY'
    assert structural['status']=='BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    manifest=read(parent/'prepared/manifest.json')
    assert sha(parent/'prepared/manifest.json')==recipe['manifestSHA256']
    assert sha(original)==manifest['inputSHA256']
    roots=read(parent/'execution-entry-roots.json');options=read(parent/'options.json')
    retained.preserved_bindings(manifest,options,roots)
    pe=retained.production_pe_type()(original.read_bytes(),backend_imports=True,large_image=True,allow_exports=False)
    raw_path=capture/'reentry.stdout'
    ip=int(field(raw_path,'resumeAddress'),16)
    assert field(raw_path,'status')==10 and int(field(raw_path,'stopTarget'),16)==ip
    snapshot=field(raw_path,'sliceSamples')[-1];assert int(snapshot['ip'],16)==ip
    band=field(raw_path,'postStopCodeBand')
    assert field(raw_path,'postStopCodeBandCPUResultAndSnapshotUnchanged')is True
    responses=[json.loads(line)for line in (capture/'post-stop-responses.jsonl').read_text().splitlines()]
    assert responses[-1]['closed']and responses[-1]['cpuResultAndSnapshotUnchanged']and not responses[-1]['guestExecutionResumed']
    paired=_paired_spans(dict(postStopCodeBand=band,responses=responses))
    stack=snapshot['stackMemory'];offset=int(snapshot['registers'][4],16)-int(stack['address'],16)
    assert stack['readable']and 0<=offset<=stack['bytes']-8
    returned=struct.unpack_from('<Q',bytes.fromhex(stack['hex']),offset)[0]
    assert returned in manifest['returnSites']
    selected=[];candidate_notes=[];selected_pages=set()
    def add(address,reason):
        page=address&~4095
        if page in selected_pages:return
        if len(selected_pages)>=4:
            candidate_notes.append(dict(address=hex(address),reason='four-page offline scope bound'));return
        data=_captured(paired,page,4096)
        if len(data)!=4096:
            candidate_notes.append(dict(address=hex(address),reason='no complete paired page'));return
        candidate=retained.admit_candidate(pe,paired,page,data)
        selected.append(candidate);selected_pages.add(page)
        candidate_notes.append(dict(address=hex(address),page=hex(page),reason=reason,bytes=4096))
    add(ip,'actual guarded stop')
    decoder=_StreamDecoder();caller=[];at=returned;seen=set()
    try:
        for _ in range(128):
            if at in seen:break
            seen.add(at);data=_captured(paired,at,15)
            if len(data)<15:break
            op=decoder.one(data)
            if not op.get('allowed'):break
            length=op['length'];opcode=op['opcode']
            row=dict(address=hex(at),hex=data[:length].hex(),decoded=op,provenExecuted=False)
            caller.append(row)
            if opcode==0xe8:
                target=at+length+op['displacement'];row['directCallTarget']=hex(target)
                add(target,'direct call candidate in captured caller fallthrough')
            elif opcode in (0xc2,0xc3,0xe9,0xeb,0xff)or 0x70<=opcode<=0x7f or 0x180<=opcode<=0x18f:
                break
            at+=length
    finally:decoder.close()
    assert selected and ip&~4095 in selected_pages
    old_spans=[(w['rva'],bytes.fromhex(w['hex']))for w in read(parent/'execution-windows.json')]
    sources=old_spans+selected
    union=retained.union_sources(sources)
    inputs=[parent/'receipt.json',parent/'prepared/manifest.json',parent/'execution-windows.json',
            parent/'execution-entry-roots.json',cp,raw_path,capture/'post-stop-responses.jsonl',qualification,structure,original]
    evidence={str(p.relative_to(ROOT)):sha(p)for p in inputs}
    ledger=dict(schema='jsnow.actual-stop-and-direct-caller-captures/1',evidenceSHA256=evidence,
        actualStop=hex(ip),actualCallerReturn=hex(returned),candidateNotes=candidate_notes,
        callerFallthrough=caller,newRoots=[],codeOrDataInvented=False,
        callerCandidatesProvenExecuted=False,currentRuntimePermissionsNotInvented=True)
    encoded=(json.dumps(ledger,sort_keys=True,separators=(',',':'))+'\n').encode();provenance=retained.digest(encoded)
    windows=retained.aligned_windows(union,manifest['operations'],provenance)
    checked=retained.validate_windows(pe,sources,manifest['operations'],windows,provenance)
    out.mkdir();(out/'code-provenance.json').write_bytes(encoded)
    frontiers=[dict(rva=ip-pe.base,address=hex(ip),currentUnsupported=True,provenReached=True,
                    newRootAdded=False,capturedPrefixHex=_captured(paired,ip,32).hex())]
    for name,value in [('execution-windows.json',windows),('execution-entry-roots.json',roots),('frontiers.json',frontiers)]:
        (out/name).write_text(json.dumps(value,indent=2)+'\n')
    report=dict(status='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED',
        schema='jsnow.actual-observed-capture-plan/1',sourceSHA256={str(p.relative_to(ROOT)):sha(p)for p in
            (Path(__file__),ROOT/'Scripts/plan_jsnow_captured_frontiers.py',ROOT/'Scripts/jsnow_post_stop_requests.py')},
        evidenceSHA256=evidence,previousPreparationReceiptSHA256=sha(parent/'receipt.json'),planningParentPath=str(parent),
        captureReceiptSHA256=sha(cp),manifestSHA256=sha(parent/'prepared/manifest.json'),
        originalInputSHA256=manifest['inputSHA256'],decoderSHA256=manifest['decoderSHA256'],
        qualificationSHA256=sha(qualification),structuralQualificationSHA256=sha(structure),
        provenanceSHA256=provenance,**checked,frontiers=1,stillUnsupportedFrontiers=1,
        selectedCapturedPages=len(selected),newCapturedBytes=sum(len(x[1])for x in union)-sum(len(x[1])for x in retained.union_sources(old_spans)),
        roots=len(roots),newRoots=[],rootListUnchanged=True,priorOperations=len(manifest['operations']),
        staticInstructionHeadroom=131072-len(manifest['operations']),graphGrowthKnown=False,
        caps=copy.deepcopy(retained.CAPS),discoveryPerformed=False,decoderInvoked=True,
        decoderUsedOnlyForBoundedCallerLayout=True,compilerInvoked=False,guestExecuted=False,
        runtimeChanged=False,instructionEmittersChanged=False,originalGamePatched=False,gameFrameProduced=False,phoneUsed=False)
    report['windowsSHA256']=sha(out/'execution-windows.json');report['rootListSHA256']=sha(out/'execution-entry-roots.json')
    assert all(sha(ROOT/n)==h for n,h in evidence.items())
    report['artifactSHA256']={p.name:sha(p)for p in out.iterdir()if p.is_file()}
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ('status','windows','capturedBytes','selectedCapturedPages','newCapturedBytes','staticInstructionHeadroom')}))


if __name__=='__main__':main()
