#!/usr/bin/env python3
"""Realign captured windows around newly discovered split instructions.

Only already captured contiguous bytes are used. The decoder supplies layout
lengths, not new instruction implementations. No guest or compiler executes.
"""
import argparse
import copy
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True
import check_jsnow_constructor_batch_model as core
import plan_jsnow_captured_frontiers as retained
from jsnow_post_stop_requests import _StreamDecoder, _captured, DECODER
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--plan',type=Path,required=True)
    parser.add_argument('--original',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    candidate,plan_dir,original,out=[p.resolve()for p in (args.candidate,args.plan,args.original,args.output)]
    for p in (candidate,plan_dir,original,out):p.relative_to(BASE)
    assert not out.exists()
    recipe,plan=read(candidate/'receipt.json'),read(plan_dir/'receipt.json')
    assert recipe['status']=='CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert recipe['planningReceiptSHA256']==sha(plan_dir/'receipt.json')
    core.verify_files(candidate,recipe);core.verify_files(plan_dir,plan)
    manifest=read(candidate/'prepared/manifest.json')
    assert sha(candidate/'prepared/manifest.json')==recipe['manifestSHA256']
    assert sha(original)==manifest['inputSHA256'] and sha(DECODER)==manifest['decoderSHA256']
    pe=retained.production_pe_type()(original.read_bytes(),backend_imports=True,large_image=True,allow_exports=False)
    inputs=read(candidate/'execution-windows.json')
    sources=[(w['rva'],bytes.fromhex(w['hex']))for w in inputs]
    union=retained.union_sources(sources)
    spans=[(rva+pe.base,raw,'/sealed-candidate-windows')for rva,raw in union]
    guides=dict(manifest['operations'])
    repairs=[]
    decoder=_StreamDecoder()
    try:
        for key,op in manifest['operations'].items():
            if not op.get('codeWindowBoundary'):
                continue
            assert op.get('control')=='unsupported'
            rva=int(key)
            data=_captured(spans,pe.base+rva,15)
            if len(data)<15:
                continue
            full=decoder.one(data)
            if not full.get('allowed') or not op['length']<full['length']<=15:
                continue
            exact=data[:full['length']]
            assert exact.startswith(bytes.fromhex(op['bytes']))
            # This copy guides cuts only; normal production discovery must
            # regenerate the actual instruction from the immutable byte union.
            guides[key]=dict(op,length=full['length'],bytes=exact.hex(),guardExpectedBytes=exact.hex())
            repairs.append(dict(rva=rva,address=hex(pe.base+rva),oldLength=op['length'],
                                completeLength=full['length'],exactHex=exact.hex(),decoded=full))
    finally:decoder.close()
    assert repairs,'No repairable captured split'
    evidence={str(p.relative_to(ROOT)):sha(p)for p in (candidate/'receipt.json',candidate/'prepared/manifest.json',
                candidate/'execution-windows.json',plan_dir/'receipt.json',DECODER)}
    ledger=dict(schema='jsnow.captured-window-cut-repair/1',evidenceSHA256=evidence,
                repairs=repairs,newCapturedBytes=0,codeOrDataInvented=False)
    ledger_bytes=(json.dumps(ledger,sort_keys=True,separators=(',',':'))+'\n').encode()
    provenance=retained.digest(ledger_bytes)
    windows=retained.aligned_windows(union,guides,provenance)
    checked=retained.validate_windows(pe,sources,guides,windows,provenance)
    assert checked['capturedBytes']==sum(len(raw)for _,raw in union)
    for row in repairs:
        hits=[w for w in windows if w['rva']<=row['rva'] and row['rva']+row['completeLength']<=w['rva']+len(bytes.fromhex(w['hex']))]
        assert len(hits)==1
    out.mkdir()
    (out/'code-provenance.json').write_bytes(ledger_bytes)
    for n,value in [('execution-windows.json',windows),('execution-entry-roots.json',read(candidate/'execution-entry-roots.json')),
                   ('frontiers.json',read(plan_dir/'frontiers.json'))]:
        (out/n).write_text(json.dumps(value,indent=2)+'\n')
    report={k:copy.deepcopy(v)for k,v in plan.items()if k not in ('sourceSHA256','artifactSHA256','windowsSHA256','rootListSHA256','status','provenanceSHA256')}
    report.update(status='CAPTURED_WINDOW_SPLITS_REALIGNED_NOT_REGENERATED_OR_EXECUTED',
        sourceSHA256={str(p.relative_to(ROOT)):sha(p)for p in (Path(__file__),ROOT/'Scripts/plan_jsnow_captured_frontiers.py',ROOT/'Scripts/jsnow_post_stop_requests.py')},
        evidenceSHA256=evidence,provenanceSHA256=provenance,**checked,
        repairCount=len(repairs),repairs=repairs,guideCandidateReceiptSHA256=sha(candidate/'receipt.json'),
        windowsSHA256=sha(out/'execution-windows.json'),rootListSHA256=sha(out/'execution-entry-roots.json'),
        decoderInvoked=True,compilerInvoked=False,discoveryPerformed=False,guestExecuted=False,
        newCapturedBytes=0,originalGamePatched=False,runtimeChanged=False,
        oldAllInstructionGuardsRetained=True,newInstructionBehaviorAdmitted=False,
        gameFrameProduced=False,phoneUsed=False)
    assert all(sha(ROOT/n)==h for n,h in evidence.items())
    report['artifactSHA256']={p.name:sha(p)for p in out.iterdir()if p.is_file()}
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ('status','repairCount','windows','capturedBytes','newCapturedBytes')},indent=2))


if __name__=='__main__':main()
