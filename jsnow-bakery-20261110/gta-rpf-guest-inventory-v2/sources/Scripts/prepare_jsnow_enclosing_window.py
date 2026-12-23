#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Extend an existing bounded window around an interior actual code capture.

The actual stopped bytes anchor a bounded arithmetic-model candidate. Original
image bytes are never replaced. Each candidate instruction still requires its
live byte/execute guard; newly discovered functions retain full CPU-state copies.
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
    for name in ['capture', 'analysis', 'previous', 'projection-proof', 'model', 'decoder', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    capture, analysis = read(args.capture), read(args.analysis)
    assert capture['status'] == 'LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY' and not capture.get('failure')
    assert analysis['status'] == 'ACTUAL_ORIGINAL_GTA_NEW_CODE_WINDOW_PROGRESS_VERIFIED_NOT_GAMEPLAY'
    assert analysis['captureReceiptSHA256'] == sha(args.capture)
    verify_artifacts(args.capture.parent, capture)
    for name, digest in capture['sourceSHA256'].items():
        assert sha(ROOT/name) == sha(args.capture.parent/'sources'/name) == digest, name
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
    assert result['status'] == 10 and not result['observationWallLimitReached']
    assert not result['interpreterInstructions'] and not result['apiTraceTruncated']
    view = result['finalCodeObservation']['imageProbes'][-1]
    assert view['readable'] and view['bytes'] == 32 and view['address'] == result['resumeAddress'] == result['stopTarget']
    actual = bytes.fromhex(view['hex'])
    assert len(actual) == 32
    rva = int(view['address'], 16) - 0x140000000
    model = read(args.model)
    verify_artifacts(args.model.parent, model)
    assert model['status'] == 'ACTUAL_NATIVE_REENTRY_WINDOW_MATCHES_INDEPENDENT_RANGE_ARITHMETIC_MODEL_NOT_GAMEPLAY'
    assert model['gameSHA256'] == sha(original)
    window_rva = model['result']['targetRVA']
    for name, digest in model['sourceSHA256'].items(): assert sha(ROOT/name) == digest, name
    candidate = bytes.fromhex(model['result']['modelWindow'])
    offset = rva - window_rva
    assert 32 <= len(candidate) <= 4096 and 0 <= offset <= len(candidate)-32
    assert candidate[offset:offset+32] == actual
    # The new view must extend an existing view from its exact original start.
    # This retains the 4KiB view bound while covering a reached continuation
    # and the direct callee named inside its actual captured bytes.
    parent_window = next(w for w in windows if w['rva'] == window_rva)
    assert len(bytes.fromhex(parent_window['hex'])) <= len(candidate)
    assert candidate[:len(bytes.fromhex(parent_window['hex']))] == bytes.fromhex(parent_window['hex'])
    assert window_rva == 0x180ff08 and rva == 0x18107ba
    assert actual[:8].hex() == '488bcbe87ef8ffff'
    displacement = int.from_bytes(actual[4:8], 'little', signed=True)
    direct_callee = rva + 8 + displacement
    assert direct_callee == 0x1810040 and window_rva <= direct_callee < window_rva+len(candidate)
    provenance = hashlib.sha256((sha(args.capture) + sha(args.model)).encode('ascii')).hexdigest()
    add_window(windows, dict(rva=window_rva, hex=candidate.hex(), provenanceSHA256=provenance))
    assert len(windows) <= 64 and sum(len(bytes.fromhex(w['hex'])) for w in windows) <= 65536
    out = args.output.resolve()
    out.relative_to(ROOT/'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(capture['sourceSHA256']) | set(model['sourceSHA256']) | {
        str(Path(__file__).resolve().relative_to(ROOT)), 'Scripts/prepare_jsnow_compact_state.py'}
    report = dict(status='INCOMPLETE', captureReceiptSHA256=sha(args.capture), analysisSHA256=sha(args.analysis),
        previousPreparationReceiptSHA256=sha(previous/'receipt.json'), modelReceiptSHA256=sha(args.model),
        projectionOriginReceiptSHA256=sha(origin/'receipt.json'), gameSHA256=sha(original),
        originalLocalInput=capture['localInputBinding'], capturedRVA=rva, actualCapturedBytes=32,
        candidateWindowRVA=window_rva, actualCapturedOffset=offset,
        directCalleeFromActualCapture=hex(0x140000000+direct_callee),
        calleeBytesNotSeparatelyCaptured=True,
        bytesOutsideNewActualCapture=len(candidate)-32,
        priorCandidateWindowBytes=len(bytes.fromhex(parent_window['hex'])), windowBytes=len(candidate),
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
            if window_rva <= int(address) < window_rva+len(candidate): continue
            assert {k:v for k,v in ops[address].items() if k!='codeWindowSHA256'} == {
                k:v for k,v in op.items() if k!='codeWindowSHA256'}, address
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
