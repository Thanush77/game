#!/usr/bin/env python3
"""Extend a truncated original list-helper instruction using its actual stop capture."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import prepare
from prepare_jsnow_allocation_helper import verify
from prepare_jsnow_compact_state import BLOCK
def read(p): return json.loads(Path(p).read_bytes())
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    parent = BASE / 'gta-allocation-metadata-code-v1'
    recipe = read(parent / 'receipt.json')
    old = read(parent / 'prepared/manifest.json')
    capture_path = BASE / 'gta-allocation-metadata-startup-v2/receipt.json'
    capture = read(capture_path)
    analysis_path = BASE / 'allocation-metadata-investigation-v1.json'
    analysis = read(analysis_path)
    assert capture['status'] == 'ORIGINAL_GTA_ALLOCATION_METADATA_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert analysis['status'] == 'ACTUAL_GTA_ALL_32767_METADATA_RECORDS_AND_LIST_ENTRY_VERIFIED_NOT_GAMEPLAY'
    assert analysis['captureReceiptSHA256'] == sha(capture_path)
    assert len(analysis['alteredEvidenceRejected']) == 14
    assert analysis['findings']['nextActualStop'] == '0x1412df05f'
    assert capture['preparedReceiptSHA256'] == sha(parent / 'receipt.json')
    assert recipe['manifestSHA256'] == sha(parent / 'prepared/manifest.json')
    for folder, record in ((parent, recipe), (capture_path.parent, capture), (analysis_path.parent, analysis)):
        verify(folder, record)
    view = capture['result']['terminalImageObservation']['windows'][0]
    window = view['window']
    assert view['requestAdmitted'] and window['readable'] and window['address'] == '0x1412df05f'
    code = bytes.fromhex(window['hex'])
    assert len(code) == window['bytes'] == 4096 and code[0] == 0x41
    windows = read(parent / 'execution-windows.json')
    truncated = next(w for w in windows if w['rva'] == 0x12de060)
    old_bytes = bytes.fromhex(truncated['hex'])
    assert len(old_bytes) == 4096 and old_bytes[-1:] == code[:1]
    # Do not overlap byte-version windows. The one shared original byte moves
    # from its truncated older view to the new complete observed instruction.
    truncated['hex'] = old_bytes[:-1].hex()
    windows.append(dict(rva=0x12df05f, hex=code.hex(), provenanceSHA256=sha(capture_path)))
    total = sum(len(bytes.fromhex(w['hex'])) for w in windows)
    assert len(windows) == 63 and total == 70067
    original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(original) == capture['gameSHA256'] == old['inputSHA256']
    assert sha(decoder) == old['decoderSHA256']
    out = args.output.resolve(); out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(recipe['sourceSHA256']) | set(capture['sourceSHA256']) | {
        'Scripts/prepare_jsnow_metadata_list.py', 'Scripts/inspect_jsnow_allocation_metadata.py'}
    record = dict(status='INCOMPLETE', previousPreparationReceiptSHA256=sha(parent / 'receipt.json'),
        captureReceiptSHA256=sha(capture_path), analysisSHA256=sha(analysis_path),
        sourceSHA256={n: sha(ROOT / n) for n in sorted(names)}, runtimeChanged=False, compilerChanged=False,
        originalGamePatched=False, guestStateInjected=False, liveByteGuardsRequired=True,
        executionBoundsChanged=False, defaultPreparationBoundChanged=False,
        explicitPreparationByteLimit=total, gameFrameProduced=False, gameplayQualified=False, phoneUsed=False,
        actualNewContinuationExecuted=False)
    try:
        for name in sorted(names):
            dest = out / 'sources' / name; dest.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(['cp', '-c', ROOT / name, dest], check=True)
        (out / 'execution-windows.json').write_text(json.dumps(windows, indent=2) + '\n')
        (out / 'execution-entry-roots.json').write_bytes((parent / 'execution-entry-roots.json').read_bytes())
        new = prepare(original, decoder, out / 'prepared', backend_imports=True, partial=True,
            maximum_instructions=65536, large_image=True, entry_startup=True, execution_windows=windows,
            execution_entry_roots=read(out / 'execution-entry-roots.json'), execution_window_byte_limit=total)
        new['operations'] = {str(k): v for k, v in new['operations'].items()}
        assert new['binaryAssets'] == old['binaryAssets'] and new['executionEntryRoots'] == old['executionEntryRoots']
        assert new['preparedInstructionGuardVersion'] == 2 and not new['runtimeCodeGeneration']
        replaced, hash_only = [], []
        for address, op in old['operations'].items():
            current = new['operations'][address]
            if op == current: continue
            if {k:v for k,v in op.items() if k != 'codeWindowSHA256'} == {
                k:v for k,v in current.items() if k != 'codeWindowSHA256'}:
                assert 0x12de060 <= int(address) < 0x12df05f
                hash_only.append(address); continue
            assert int(address) == 0x12df05f and op['control'] == 'unsupported' and op['codeWindowBoundary']
            assert current['bytes'] == current['guardExpectedBytes'] and len(bytes.fromhex(current['bytes'])) > 1
            assert current.get('control') != 'unsupported', 'Newly observed instruction needs separate qualification'
            replaced.append(address)
        assert replaced == [str(0x12df05f)]
        raw_parent = Path(recipe['projectionParentPath'])
        raw_functions = {m[1]:m[0] for m in BLOCK.finditer((raw_parent / 'prepared/PreparedProgram.c').read_text())}
        prior_functions = {m[1]:m[0] for m in BLOCK.finditer((parent / 'prepared/PreparedProgram.c').read_text())}
        inherited = {v['function'] for v in recipe['projectionFunctions']}; seen, full = set(), set()
        def inherit(match):
            name = match[1]
            if name in inherited:
                assert match[0] == raw_functions[name], name
                seen.add(name); return prior_functions[name]
            full.add(name); return match[0]
        for path in [out / 'prepared/PreparedProgram.c', *(out / 'prepared').glob('PreparedGroup-*.c')]:
            path.write_text(BLOCK.sub(inherit, path.read_text()))
        assert seen == inherited and len(seen) == 2825
        new['nativeStateProjection'] = {**old['nativeStateProjection'], 'parentReceiptSHA256':sha(parent / 'receipt.json'),
            'inheritedByteIdenticalFunctions':True, 'newFunctionBodiesUseOriginalFullStateCopy':sorted(full)}
        new['generatedSourceSHA256'] = sha(out / 'prepared/PreparedProgram.c')
        for name in new['translationUnits']: new['translationUnits'][name] = sha(out / 'prepared' / name)
        (out / 'prepared/manifest.json').write_text(json.dumps(new, indent=2) + '\n')
        for name in new['binaryAssets']:
            source, target = parent / 'prepared' / name, out / 'prepared' / name
            assert sha(source) == sha(target)
            temp = target.with_name(target.name + '.clone')
            subprocess.run(['cp', '-c', source, temp], check=True)
            assert sha(temp) == sha(target); temp.replace(target)
        record.update(status='ACTUAL_GTA_METADATA_LIST_CAPTURE_CONTINUATION_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out / 'prepared/manifest.json'), priorSupportedOperationsIdentical=True,
            onlyTruncatedStopReplaced=replaced, earlierWindowDigestOnlyChanges=len(hash_only),
            originalBinaryAssetsUnchanged=True, preparedInstructions=new['reachableInstructions'],
            windows=len(windows), capturedBytes=total, entryRootsUnchanged=True, inheritedProjectedFunctions=len(seen),
            projectionFunctions=recipe['projectionFunctions'], projectionQualification=recipe['projectionQualification'],
            projectionParentPath=str(raw_parent), explicitUnsupportedStops=new['unsupportedInstructions'])
        assert all(sha(ROOT / n) == digest for n,digest in record['sourceSHA256'].items())
    except BaseException as error:
        record['failure'] = type(error).__name__ + ': ' + str(error); raise
    finally:
        record['artifactSHA256'] = {str(p.relative_to(out)):sha(p) for p in out.rglob('*')
                                  if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({k:record[k] for k in ('status','preparedInstructions','windows','capturedBytes')}))


if __name__ == '__main__': main()
