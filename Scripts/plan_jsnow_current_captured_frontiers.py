#!/usr/bin/env python3
"""Rebase existing captured coverage onto the latest qualified preparation.

No decoder, compiler or guest executes. This preserves every later original
guard/root instead of rerunning the older Object16-parented batch directly.
"""
import argparse
import copy
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
import plan_jsnow_captured_frontiers as retained

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
PARENT = BASE/'gta-qword-clear-code-v1'
OLD_PLAN = BASE/'captured-frontier-plan-v1'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    out=parser.parse_args().output.resolve()
    out.relative_to(BASE)
    assert not out.exists()
    recipe,old_plan=read(PARENT/'receipt.json'),read(OLD_PLAN/'receipt.json')
    core.verify_files(PARENT,recipe)
    core.verify_files(OLD_PLAN,old_plan)
    assert recipe['status']=='MATCHED_CURRENT_QWORD_CLEAR_WITH_EXISTING_EMITTERS_PREPARED_NOT_EXECUTED'
    assert old_plan['status']=='CAPTURED_EXECUTABLE_FRONTIERS_PLANNED_NOT_PREPARED_OR_EXECUTED'
    qualification=BASE/'qword-clear-qualified-v3/receipt.json'
    q=read(qualification)
    assert q['status']=='CURRENT_QWORD_CLEAR_INTEL_DEFINED_FLAGS_REJECTIONS_ROUTING_AND_ARM64_QUALIFIED_NOT_GAMEPLAY'
    assert q['preparationReceiptSHA256']==sha(PARENT/'receipt.json')
    core.verify_files(qualification.parent,q)
    manifest=read(PARENT/'prepared/manifest.json')
    assert sha(PARENT/'prepared/manifest.json')==recipe['manifestSHA256']
    options=read(PARENT/'options.json')
    roots=read(PARENT/'execution-entry-roots.json')
    binding=retained.preserved_bindings(manifest,options,roots)
    assert binding['originalInputSHA256']==old_plan['originalInputSHA256']
    assert binding['decoderSHA256']==old_plan['decoderSHA256']
    inputs=[PARENT/n for n in ('receipt.json','prepared/manifest.json','options.json',
                               'execution-entry-roots.json','execution-windows.json')]
    inputs += [OLD_PLAN/n for n in ('receipt.json','execution-windows.json','frontiers.json')]
    inputs.append(qualification)
    evidence={str(p.relative_to(ROOT)):sha(p) for p in inputs}
    ledger=dict(schema='jsnow.current-captured-frontier-union/1',
                evidenceSHA256=evidence,originalInputSHA256=manifest['inputSHA256'],
                currentRootsPreserved=True,earlierPlanRootListNotSubstituted=True,
                newCodeOrDataInvented=False)
    ledger_bytes=(json.dumps(ledger,sort_keys=True,separators=(',',':'))+'\n').encode()
    provenance=retained.digest(ledger_bytes)
    sources=[]
    for p in (PARENT/'execution-windows.json',OLD_PLAN/'execution-windows.json'):
        sources.extend((w['rva'],bytes.fromhex(w['hex'])) for w in read(p))
    union=retained.union_sources(sources)
    windows=retained.aligned_windows(union,manifest['operations'],provenance)
    original=BASE/'local-source-v1/Source/GTA5.exe'
    assert sha(original)==manifest['inputSHA256']
    pe=retained.production_pe_type()(original.read_bytes(),backend_imports=True,
                                    large_image=True,allow_exports=False)
    preserved=retained.validate_windows(pe,sources,manifest['operations'],windows,provenance)
    inventory=[]
    for old in read(OLD_PLAN/'frontiers.json'):
        current=manifest['operations'].get(str(old['rva']))
        assert current is not None
        row=dict(rva=old['rva'],address=old['address'],
                 currentOperation=copy.deepcopy(current),
                 currentUnsupported=current.get('control')=='unsupported',
                 earlierCapturedPrefixHex=old['capturedPrefixHex'],
                 provenReached=False,newRootAdded=False)
        inventory.append(row)
    report=dict(schema='jsnow.current-captured-frontier-plan/1',
        status='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED',
        sourceSHA256={str(p.relative_to(ROOT)):sha(p) for p in
                      (Path(__file__),ROOT/'Scripts/plan_jsnow_captured_frontiers.py')},
        previousPreparationReceiptSHA256=sha(PARENT/'receipt.json'),
        planningParentPath=str(PARENT),earlierPlanReceiptSHA256=sha(OLD_PLAN/'receipt.json'),
        manifestSHA256=sha(PARENT/'prepared/manifest.json'),
        originalInputSHA256=manifest['inputSHA256'],decoderSHA256=manifest['decoderSHA256'],
        qualificationSHA256=sha(qualification),provenanceSHA256=provenance,
        **preserved,frontiers=len(inventory),
        stillUnsupportedFrontiers=sum(v['currentUnsupported'] for v in inventory),
        roots=len(roots),newRoots=[],rootListUnchanged=True,
        priorOperations=len(manifest['operations']),
        staticInstructionHeadroom=131072-len(manifest['operations']),
        graphGrowthKnown=False,addedReachableOperations=None,
        caps=copy.deepcopy(retained.CAPS),discoveryPerformed=False,
        decoderInvoked=False,compilerInvoked=False,guestExecuted=False,
        runtimeChanged=False,instructionEmittersChanged=False,originalGamePatched=False,
        guestReplayRequiredAfterQualifiedPreparation=True,
        gameFrameProduced=False,phoneUsed=False)
    out.mkdir()
    (out/'code-provenance.json').write_bytes(ledger_bytes)
    for name,value in [('execution-windows.json',windows),('execution-entry-roots.json',roots),
                       ('frontiers.json',inventory)]:
        (out/name).write_text(json.dumps(value,indent=2)+'\n')
    report['windowsSHA256']=sha(out/'execution-windows.json')
    report['rootListSHA256']=sha(out/'execution-entry-roots.json')
    assert all(sha(ROOT/n)==h for n,h in evidence.items())
    assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
    report['artifactSHA256']={p.name:sha(p) for p in out.iterdir() if p.is_file()}
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('status','windows','capturedBytes','roots',
                       'frontiers','stillUnsupportedFrontiers','staticInstructionHeadroom')},indent=2))


if __name__=='__main__':
    main()
