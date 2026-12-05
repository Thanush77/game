#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Reprepare the exact reached LOCK XADD without changing execution windows.

Only the qualified atomic memory-add encoding is newly admitted. Original guards, image,
return whitelist and all inherited projection functions stay unchanged.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import prepare
from PrepareInstructions import special_instruction
from prepare_jsnow_local_gta_code import add_window, verify_artifacts
from prepare_jsnow_compact_state import BLOCK


def read(path): return json.loads(Path(path).read_bytes())
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['capture', 'analysis', 'previous', 'projection-proof', 'instruction-checks', 'decoder', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    capture, analysis = read(args.capture), read(args.analysis)
    assert capture['status'] == 'LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY' and not capture.get('failure')
    assert analysis['status'] == 'ACTUAL_ORIGINAL_GTA_NEW_CODE_WINDOW_PROGRESS_VERIFIED_NOT_GAMEPLAY'
    assert analysis['captureReceiptSHA256'] == sha(args.capture)
    verify_artifacts(args.capture.parent, capture)
    qualification = read(args.instruction_checks)
    assert qualification['status'] == 'EXACT_LOCKED_XADD32_MATCHES_INTEL_AND_CHECKED_MEMORY_NOT_GAMEPLAY'
    assert qualification['priorCaptureSHA256'] == sha(args.capture)
    assert qualification['priorAnalysisSHA256'] == sha(args.analysis)
    verify_artifacts(args.instruction_checks.parent, qualification)
    changed = {'jsnow/Compiler/PrepareInstructions.py'}
    assert set(qualification['intentionalChangedSources']) == changed
    for name, digest in qualification['sourceSHA256'].items():
        assert sha(ROOT/name) == digest, name
    before = ROOT/'Reports/local/jsnow-gta-intake-20261109/locked-xadd-before-v1'
    assert sha(before/'manifest.json') == qualification['sourceBeforeManifestSHA256']
    frozen = read(before/'manifest.json')
    assert frozen['captureReceiptSHA256'] == sha(args.capture)
    for name, digest in capture['sourceSHA256'].items():
        assert sha(args.capture.parent/'sources'/name) == digest, name
        assert sha(before/name if name in changed else ROOT/name) == digest, name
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
    assert result['status'] == 9 and not result['observationWallLimitReached']
    assert not result['interpreterInstructions'] and not result['apiTraceTruncated']
    view = result['finalCodeObservation']['imageProbes'][-1]
    assert view['readable'] and view['bytes'] == 32 and view['address'] == result['resumeAddress'] == '0x1418104c7'
    actual = bytes.fromhex(view['hex'])
    assert len(actual) == 32
    rva = int(view['address'], 16) - 0x140000000
    assert actual.startswith(bytes.fromhex('f00fc101')) and not result['missingFunction']
    old_entry = old['operations'][str(rva)]
    assert old_entry['bytes'] == 'f00fc101' and old_entry['control'] == 'unsupported'
    assert old_entry['length'] == 4 and old_entry['guardExpectedBytes'] == 'f00fc101'
    assert any(w['rva'] <= rva and rva+32 <= w['rva']+len(bytes.fromhex(w['hex']))
        and bytes.fromhex(w['hex'])[rva-w['rva']:rva-w['rva']+32] == actual for w in windows)
    out = args.output.resolve()
    out.relative_to(ROOT/'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(capture['sourceSHA256']) | set(qualification['sourceSHA256']) | {
        str(Path(__file__).resolve().relative_to(ROOT)), 'Scripts/prepare_jsnow_compact_state.py'}
    report = dict(status='INCOMPLETE', captureReceiptSHA256=sha(args.capture), analysisSHA256=sha(args.analysis),
        previousPreparationReceiptSHA256=sha(previous/'receipt.json'),
        instructionQualificationPath=str(args.instruction_checks.resolve()),
        instructionQualificationSHA256=sha(args.instruction_checks),
        intentionalChangedCompilerSources=sorted(changed),
        projectionOriginReceiptSHA256=sha(origin/'receipt.json'), gameSHA256=sha(original),
        originalLocalInput=capture['localInputBinding'], capturedRVA=rva, actualCapturedBytes=32,
        additionalUnexecutedModelCandidateBytes=0, windowBytes=4, executionWindowsUnchanged=True,
        originalImagePatched=False, guestStateInjected=False, nativeCodeExecuted=False, phoneUsed=False,
        completeGtaBake=False, gameplayQualified=False, canPlay=False, liveByteGuardsRequired=True,
        sourceSHA256={name:sha(ROOT/name) for name in sorted(names)})
    try:
        (out/'execution-windows.json').write_text(json.dumps(windows, indent=2)+'\n')
        new = prepare(original, args.decoder.resolve(), out/'prepared', backend_imports=True, partial=True,
            maximum_instructions=65536, large_image=True, entry_startup=True, execution_windows=windows)
        assert new['binaryAssets'] == old['binaryAssets'] and new['inputSHA256'] == old['inputSHA256']
        assert new['preparedInstructionGuardVersion'] == 2 and not new['runtimeCodeGeneration']
        ops = {str(n):op for n, op in new['operations'].items()}
        for address, op in old['operations'].items():
            if int(address) == rva:
                expected={k:v for k,v in op.items() if k!='control'}
                expected['special']=special_instruction(op,int(view['address'],16))
                expected['successors']=[rva+4]
                assert ops[address]==expected,address
            else:
                assert ops[address] == op, address
        added=set(ops)-set(old['operations'])
        assert all(any(w['rva']<=int(address) and int(address)+ops[address]['length']<=w['rva']+len(bytes.fromhex(w['hex'])) for w in windows)for address in added)
        report['newlyDiscoveredInstructionCount']=len(added)
        assert new['executionCodeWindows'] == old['executionCodeWindows']
        assert ops[str(rva)]['guardExpectedBytes'] == actual[:ops[str(rva)]['length']].hex()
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
            newWindowUnsupportedStops=[v for v in new['unsupportedInstructions'] if str(v['rva']) not in old['operations']], staticUnsupportedStopsRetained=new['unsupportedInstructions'],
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
