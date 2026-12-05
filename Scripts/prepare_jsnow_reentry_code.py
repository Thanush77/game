#!/usr/bin/env python3
"""Prepare a bounded code-version view, preserving the original loaded image.

32 bytes are actual native capture; additional bytes are explicitly model candidates.
Every prepared version is checked against live bytes before native execution.
This command prepares source only; it does not run new game code or enable Play.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import prepare


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', type=Path, required=True)
    p.add_argument('--native', type=Path, required=True)
    p.add_argument('--model', type=Path, action='append', required=True)
    p.add_argument('--decoder', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    native = json.loads(args.native.read_text())
    models = [json.loads(path.read_text()) for path in args.model]
    if native.get('failure') or native['status'] != 'ACTUAL_ORIGINAL_NATIVE_REWRITE_REACHED_CHANGED_CODE_GUARD_NOT_GAMEPLAY':
        raise ValueError('Actual original native code-entry capture required')
    if sha(args.input) != native['gameSHA256']:
        raise ValueError('Original input differs')
    if not 1 <= len(models) <= 64:
        raise ValueError('Bounded model windows required')
    for name, digest in native['artifactsSHA256'].items():
        if sha(args.native.parent / name) != digest:
            raise ValueError('Native evidence artifact changed')
    captured = bytes.fromhex(native['capturedReentry']['hex'])
    windows = []
    for path, model in zip(args.model, models):
        if model.get('failure') or model['status'] != 'ACTUAL_NATIVE_REENTRY_WINDOW_MATCHES_INDEPENDENT_RANGE_ARITHMETIC_MODEL_NOT_GAMEPLAY':
            raise ValueError('Qualified original range/arithmetic model required')
        if model['nativeReentryReceiptSHA256'] != sha(args.native) or model['gameSHA256'] != native['gameSHA256']:
            raise ValueError('Code version/input provenance differs')
        for name, digest in model['artifactsSHA256'].items():
            if sha(path.parent / name) != digest:
                raise ValueError('Model evidence artifact changed')
        candidate = bytes.fromhex(model['result']['modelWindow'])
        anchor = bytes.fromhex(model['result'].get('anchorWindow', ''))
        if not anchor and model['result']['targetRVA'] == 0x382abbb:
            anchor = candidate[:32]
        if not 32 <= len(candidate) <= 4096 or len(captured) != 32 or anchor != captured:
            raise ValueError('Bounded captured/candidate window differs')
        windows.append({'rva': model['result']['targetRVA'], 'hex': candidate.hex(), 'provenanceSHA256': sha(path)})
    if sum(len(w['hex']) // 2 for w in windows) > 65536:
        raise ValueError('Model window total exceeds compiler bound')
    if not any(w['rva'] == 0x382abbb for w in windows):
        raise ValueError('Actually observed re-entry must be covered')
    # Coalesce small neighboring diagnostic views without changing any byte.
    # This permits an instruction to cross an arbitrary model-file boundary.
    # Overlaps must agree exactly; every contributing receipt stays sealed.
    combined=[]
    for window in sorted(windows,key=lambda w:w['rva']):
        data=bytes.fromhex(window['hex'])
        if combined:
            prior=combined[-1];start=window['rva']-prior['rva'];old_data=bytes.fromhex(prior['hex'])
            if start<=len(old_data) and max(len(old_data),start+len(data))<=4096:
                overlap=min(len(old_data)-start,len(data))
                if old_data[start:start+overlap]!=data[:overlap]:
                    raise ValueError('Overlapping model bytes disagree')
                prior['hex']=(old_data+data[overlap:]).hex() if start+len(data)>len(old_data) else old_data.hex()
                prior['sources'].append(window['provenanceSHA256'])
                continue
            if start<len(old_data):
                raise ValueError('Overlapping union exceeds bounded compiler view')
        combined.append({**window,'sources':[window['provenanceSHA256']]})
    combinations={}
    for window in combined:
        sources=window.pop('sources')
        if len(sources)>1:
            digest=hashlib.sha256(json.dumps(sources,separators=(',',':')).encode()).hexdigest()
            combinations[digest]=sources
            window['provenanceSHA256']=digest
    windows=combined
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    proof = {'status': 'INCOMPLETE', 'gameSHA256': sha(args.input),
        'nativeReceiptSHA256': sha(args.native), 'modelReceiptsSHA256': {str(p): sha(p) for p in args.model},
        'sourceSHA256': sha(Path(__file__)), 'actualCapturedBytes': 32,
        'additionalUnexecutedModelCandidateBytes': sum(len(w['hex']) // 2 for w in windows) - 32,
        'coalescedModelProvenance': combinations,
        'nativeCodeExecuted': False, 'originalImagePatched': False, 'guestStateInjected': False,
        'gameplayQualified': False, 'phoneUsed': False}
    (out / Path(__file__).name).write_bytes(Path(__file__).read_bytes())
    try:
        manifest = prepare(args.input.resolve(), args.decoder.resolve(), out / 'prepared', backend_imports=True,
            partial=True, maximum_instructions=65536, large_image=True, entry_startup=True, execution_windows=windows)
        # Input and initial image are byte-identical to the original observation;
        # only the decoding view / immutable code expectations can differ.
        prior_path = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v16-scan-continuation/prepared/manifest.json'
        prior = json.loads(prior_path.read_text())
        if prior['inputSHA256'] != manifest['inputSHA256'] or prior['binaryAssets'] != manifest['binaryAssets']:
            raise ValueError('Initial original image/assets changed')
        versioned = {a: op for a, op in manifest['operations'].items() if 'guardExpectedBytes' in op}
        if not versioned or manifest['preparedInstructionGuardVersion'] != 2:
            raise ValueError('No exact-byte code version prepared')
        proof.update(status='BOUNDED_GTA_CODE_VERSION_SOURCE_PREPARED_WITH_LIVE_BYTE_GUARDS_NOT_EXECUTED',
            manifestSHA256=sha(out / 'prepared/manifest.json'), preparedInstructions=manifest['reachableInstructions'],
            versionBoundInstructionOrStopNodes=len(versioned),
            explicitVersionBoundaryStops=[a for a, op in versioned.items() if op.get('codeWindowBoundary')],
            initialOriginalBinaryAssetsMatch=True)
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        proof['status'] = 'INCOMPLETE'
        raise
    finally:
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
    print(json.dumps(proof))


if __name__ == '__main__':
    main()
