#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare a qualified explicit root for an actually rejected indirect guest call.

The stopped caller and target are actual observations. Target instruction bytes
are inherited guarded candidates, not newly captured execution evidence.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import prepare
from prepare_jsnow_local_gta_code import add_window, verify_artifacts
from prepare_jsnow_compact_state import BLOCK


def read(path): return json.loads(Path(path).read_bytes())
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['capture', 'analysis', 'previous', 'projection-proof', 'checks', 'decoder', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    capture, analysis = read(args.capture), read(args.analysis)
    checks=read(args.checks)
    assert checks['status']=='EXPLICIT_GUARDED_INDIRECT_PREPARATION_ROOTS_QUALIFIED_DEFAULT_GRAPH_AND_RUNTIME_UNCHANGED_NOT_GAMEPLAY' and not checks.get('failure')
    assert checks['priorCaptureSHA256']==sha(args.capture) and len(checks['checks'])==10
    assert checks['intentionalChangedSources']==['jsnow/Compiler/PreparePE.py'] and checks['defaultGraphMatchesFrozenPriorCompiler'] and checks['existingInstructionSemanticsUnchanged']
    verify_artifacts(args.checks.parent,checks)
    for name,digest in checks['sourceSHA256'].items(): assert sha(ROOT/name)==digest,name
    changed='jsnow/Compiler/PreparePE.py'
    before=ROOT/'Reports/local/jsnow-gta-intake-20261109/indirect-root-before-v1'
    frozen=read(before/'manifest.json')
    assert sha(before/'manifest.json')==checks['sourceBeforeManifestSHA256']
    assert frozen['filesSHA256'][changed]==capture['sourceSHA256'][changed]==sha(before/changed)
    assert capture['status'] == 'LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY' and not capture.get('failure')
    assert analysis['status'] == 'ACTUAL_GTA_REACHED_CONTEXT_PROGRESS_VERIFIED_NOT_GAMEPLAY'
    assert capture['ownerHeapWordReads'] and not capture['boundedReadPolicyChangedExplicitly']
    assert analysis['actualPriorCodeBoundaryPassed'] and not analysis['instructionCeilingIncreased']
    for name, digest in analysis['sourceSHA256'].items(): assert sha(ROOT/name) == digest, name
    assert analysis['captureReceiptSHA256'] == sha(args.capture)
    verify_artifacts(args.capture.parent, capture)
    for name, digest in capture['sourceSHA256'].items():
        assert sha(before/name if name==changed else ROOT/name)==sha(args.capture.parent/'sources'/name)==digest,name
    previous = args.previous.resolve()
    proof = read(previous/'receipt.json')
    verify_artifacts(previous, proof)
    assert sha(previous/'receipt.json') == capture['preparedReceiptSHA256']
    old = read(previous/'prepared/manifest.json')
    assert sha(previous/'prepared/manifest.json') == capture['manifestSHA256'] == proof['manifestSHA256']
    origin = args.projection_proof.resolve()
    origin_proof = read(origin/'receipt.json')
    verify_artifacts(origin, origin_proof)
    assert sha(origin/'receipt.json') == proof.get('projectionOriginReceiptSHA256', proof['exactProjectionParentReceiptSHA256'])
    assert origin_proof['projectionQualification'] == proof['projectionQualification']
    assert origin_proof['projectionFunctions'] == proof['projectionFunctions']
    assert proof['projectionQualification']['status'] == 'ALL_GENERATED_SCALAR_FUNCTIONS_MATCH_PRIOR_COPY_LAYOUT'
    raw_parent = Path(proof['projectionParentPath'])
    raw_proof = read(raw_parent/'receipt.json')
    verify_artifacts(raw_parent, raw_proof)
    assert sha(raw_parent/'receipt.json') == origin_proof['preparationParentReceiptSHA256']
    # Use the latest sealed windows, including additions after the raw ancestor.
    windows = read(previous/'execution-windows.json')
    metadata = [dict(rva=w['rva'], bytes=len(bytes.fromhex(w['hex'])),
        sha256=hashlib.sha256(bytes.fromhex(w['hex'])).hexdigest(),
        provenanceSHA256=w['provenanceSHA256']) for w in windows]
    assert metadata == old['executionCodeWindows']
    assert sha(args.decoder) == old['decoderSHA256']
    original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == capture['gameSHA256'] == old['inputSHA256']
    result = capture['result']
    assert result['status']==6 and not result['observationWallLimitReached']
    assert not result['interpreterInstructions'] and not result['apiTraceTruncated']
    view=result['finalCodeObservation']['imageProbes'][-1]
    assert view['readable'] and view['bytes']==32 and view['address']==result['resumeAddress']
    caller_rva=int(view['address'],16)-0x140000000
    caller=old['operations'][str(caller_rva)]
    actual=bytes.fromhex(view['hex'])
    assert caller['control']=='indirect-call' and caller['ripRelative'] and not caller['registerOperand']
    assert caller['guardExpectedBytes']==actual[:caller['length']].hex()
    slot_rva=caller_rva+caller['length']+caller['displacement']
    target=int(result['stopTarget'],16)
    rva=target-0x140000000
    assert target!=int(result['resumeAddress'],16) and str(rva) not in old['operations']
    window=next(w for w in windows if w['rva']<=rva<w['rva']+len(bytes.fromhex(w['hex'])))
    window_rva=window['rva'];candidate=bytes.fromhex(window['hex']);offset=rva-window_rva
    assert offset+15<=len(candidate)
    roots=old.get('executionEntryRoots',[])+[dict(rva=rva,provenanceSHA256=sha(args.capture))]
    assert len(roots)<=64
    out = args.output.resolve()
    out.relative_to(ROOT/'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(capture['sourceSHA256']) | set(checks['sourceSHA256']) | {
        str(Path(__file__).resolve().relative_to(ROOT)), 'Scripts/prepare_jsnow_compact_state.py', *analysis['sourceSHA256']}
    report = dict(status='INCOMPLETE', captureReceiptSHA256=sha(args.capture), analysisSHA256=sha(args.analysis),
        previousPreparationReceiptSHA256=sha(previous/'receipt.json'), checksReceiptSHA256=sha(args.checks),
        projectionOriginReceiptSHA256=sha(origin/'receipt.json'), gameSHA256=sha(original),
        originalLocalInput=capture['localInputBinding'], capturedRVA=rva, actualCapturedBytes=0, actualCallerBytes=32,
        actualCallerRVA=caller_rva, actualIndirectTarget=target, actualPointerSlotRVA=slot_rva,
        additionalUnexecutedModelCandidateBytes=len(candidate), windowStartRVA=window_rva, capturedOffset=offset, windowBytes=len(candidate),
        targetInstructionBytesNewlyCaptured=False, compilerDiscoveryChangedExplicitly=True, executionEntryRoots=roots,
        originalImagePatched=False, guestStateInjected=False, nativeCodeExecuted=False, phoneUsed=False,
        completeGtaBake=False, gameplayQualified=False, canPlay=False, liveByteGuardsRequired=True,
        sourceSHA256={name:sha(ROOT/name) for name in sorted(names)})
    try:
        (out/'execution-windows.json').write_text(json.dumps(windows, indent=2)+'\n')
        (out/'execution-entry-roots.json').write_text(json.dumps(roots,indent=2)+'\n')
        new = prepare(original, args.decoder.resolve(), out/'prepared', backend_imports=True, partial=True,
            maximum_instructions=65536, large_image=True, entry_startup=True, execution_windows=windows,execution_entry_roots=roots)
        assert new['binaryAssets'] == old['binaryAssets'] and new['inputSHA256'] == old['inputSHA256']
        assert new['preparedInstructionGuardVersion'] == 2 and not new['runtimeCodeGeneration']
        ops = {str(n):op for n, op in new['operations'].items()}
        for address, op in old['operations'].items():
            assert {k:v for k,v in ops[address].items() if k!='codeWindowSHA256'} == {
                k:v for k,v in op.items() if k!='codeWindowSHA256'}, address
        assert ops[str(rva)]['guardExpectedBytes']==candidate[offset:offset+ops[str(rva)]['length']].hex()
        assert new['executionEntryRoots']==roots and all(new['translationUnits'].values())
        raw_functions = {m[1]:m[0] for m in BLOCK.finditer((raw_parent/'prepared/PreparedProgram.c').read_text())}
        proven_functions = {m[1]:m[0] for m in BLOCK.finditer((previous/'prepared/PreparedProgram.c').read_text())}
        origin_functions = {m[1]:m[0] for m in BLOCK.finditer((origin/'prepared/PreparedProgram.c').read_text())}
        names_to_inherit = {entry['function'] for entry in proof['projectionFunctions']}
        assert all(proven_functions[name] == origin_functions[name] for name in names_to_inherit)
        seen, full_copy_functions = set(), set()
        def inherit(match):
            name = match[1]
            if name in names_to_inherit:
                assert match[0] == raw_functions[name], name
                seen.add(name)
                return proven_functions[name]
            full_copy_functions.add(name)
            return match[0]
        for path in [out/'prepared/PreparedProgram.c', *(out/'prepared').glob('PreparedGroup-*.c')]:
            path.write_text(BLOCK.sub(inherit, path.read_text()))
        assert seen == names_to_inherit and len(seen) == old['nativeStateProjection']['functions']
        new['nativeStateProjection'] = {**old['nativeStateProjection'], 'inheritedByteIdenticalFunctions':True,
            'parentReceiptSHA256':sha(previous/'receipt.json'),
            'newFunctionBodiesUseOriginalFullStateCopy':sorted(full_copy_functions)}
        new['generatedSourceSHA256'] = sha(out/'prepared/PreparedProgram.c')
        for name in new['translationUnits']: new['translationUnits'][name] = sha(out/'prepared'/name)
        (out/'prepared/manifest.json').write_text(json.dumps(new, indent=2)+'\n')
        report.update(status='LOCAL_GTA_REACHED_CODE_WINDOW_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'), originalBinaryAssetsUnchanged=True,
            priorOutsideWindowInstructionSemanticsIdentical=True, preparedInstructions=new['reachableInstructions'],
            newWindowUnsupportedStops=[s for s in new['unsupportedInstructions'] if window_rva<=s['rva']<window_rva+len(candidate)],
            projectionFunctions=proof['projectionFunctions'], projectionQualification=proof['projectionQualification'],
            projectionQualificationEvidenceReusedNotRerun=True, projectionParentPath=str(raw_parent),
            exactProjectionParentReceiptSHA256=sha(previous/'receipt.json'), inheritedProjectedFunctions=len(seen),
            newlyDiscoveredFunctionsNotProjected=sorted(full_copy_functions))
        assert all(sha(ROOT/name) == digest for name,digest in report['sourceSHA256'].items())
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        report['artifactSHA256'] = {str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ['status', 'preparedInstructions', 'inheritedProjectedFunctions',
        'newlyDiscoveredFunctionsNotProjected', 'newWindowUnsupportedStops']}))


if __name__ == '__main__': main()
