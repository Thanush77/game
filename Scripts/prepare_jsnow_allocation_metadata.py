#!/usr/bin/env python3
"""Prepare two observed original allocation routines with guarded byte provenance."""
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
from prepare_jsnow_compact_state import BLOCK
from prepare_jsnow_allocation_helper import verify


def read(path): return json.loads(Path(path).read_bytes())
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    parent = BASE / 'gta-allocation-helper-code-v2'
    recipe = read(parent / 'receipt.json')
    old = read(parent / 'prepared/manifest.json')
    capture_path = BASE / 'gta-allocation-helper-startup-v1/receipt.json'
    capture = read(capture_path)
    analysis_path = BASE / 'allocation-helper-investigation-v1.json'
    analysis = read(analysis_path)
    earlier_path = BASE / 'gta-adjacent-constructors-startup-v1/receipt.json'
    earlier = read(earlier_path)
    assert capture['status'] == 'ORIGINAL_GTA_ALLOCATION_HELPER_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert analysis['status'] == 'ACTUAL_GTA_ALLOCATION_HELPER_NEXT_CALL_AND_CODE_FRONTIERS_VERIFIED_NOT_GAMEPLAY'
    assert analysis['captureReceiptSHA256'] == sha(capture_path)
    assert len(analysis['alteredEvidenceRejected']) == 12
    assert analysis['findings']['nextActualStop'] == '0x1412dde88'
    assert capture['preparedReceiptSHA256'] == sha(parent / 'receipt.json')
    assert recipe['manifestSHA256'] == sha(parent / 'prepared/manifest.json')
    for folder, record in ((parent, recipe), (capture_path.parent, capture),
                           (analysis_path.parent, analysis), (earlier_path.parent, earlier)):
        verify(folder, record)

    windows = read(parent / 'execution-windows.json')
    added = []
    for receipt_path, record, address, count in (
        (capture_path, capture, 0x1412dde88, 132),
        (earlier_path, earlier, 0x1412e403c, 255),
    ):
        view = record['result']['terminalImageObservation']['windows'][0]
        observed = view['window']
        offset = address - int(observed['address'], 16)
        data = bytes.fromhex(observed['hex'])
        assert view['requestAdmitted'] and observed['readable']
        assert 0 <= offset and offset + count <= len(data)
        code = data[offset:offset + count]
        assert code[-1] == 0xc3, hex(address)
        window = dict(rva=address - 0x140000000, hex=code.hex(), provenanceSHA256=sha(receipt_path))
        windows.append(window)
        added.append(dict(address=hex(address), bytes=count, captureReceiptSHA256=sha(receipt_path),
                          codeSHA256=hashlib.sha256(code).hexdigest(), originallyExecuted=False))
    total = sum(len(bytes.fromhex(w['hex'])) for w in windows)
    assert len(windows) == 62 and total == 65972
    original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(original) == capture['gameSHA256'] == old['inputSHA256']
    assert sha(decoder) == old['decoderSHA256']
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(recipe['sourceSHA256']) | set(capture['sourceSHA256']) | {
        'Scripts/prepare_jsnow_allocation_metadata.py', 'Scripts/inspect_jsnow_allocation_helper.py'}
    record = dict(status='INCOMPLETE', previousPreparationReceiptSHA256=sha(parent / 'receipt.json'),
        captureReceiptSHA256=sha(capture_path), analysisSHA256=sha(analysis_path),
        earlierCaptureReceiptSHA256=sha(earlier_path), addedRoutines=added,
        sourceSHA256={n: sha(ROOT / n) for n in sorted(names)}, runtimeChanged=False,
        compilerChanged=False, originalGamePatched=False, guestStateInjected=False,
        liveByteGuardsRequired=True, executionBoundsChanged=False, defaultPreparationBoundChanged=False,
        explicitPreparationByteLimit=total, gameFrameProduced=False, gameplayQualified=False,
        actualNewRoutinesExecuted=False, phoneUsed=False)
    try:
        for name in sorted(names):
            dest = out / 'sources' / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(['cp', '-c', ROOT / name, dest], check=True)
        (out / 'execution-windows.json').write_text(json.dumps(windows, indent=2) + '\n')
        (out / 'execution-entry-roots.json').write_bytes((parent / 'execution-entry-roots.json').read_bytes())
        roots = read(out / 'execution-entry-roots.json')
        new = prepare(original, decoder, out / 'prepared', backend_imports=True, partial=True,
            maximum_instructions=65536, large_image=True, entry_startup=True,
            execution_windows=windows, execution_entry_roots=roots, execution_window_byte_limit=total)
        # Normalize JSON and in-memory operation keys before any comparison.
        new['operations'] = {str(k): v for k, v in new['operations'].items()}
        assert new['binaryAssets'] == old['binaryAssets']
        assert new['executionEntryRoots'] == old['executionEntryRoots']
        assert new['preparedInstructionGuardVersion'] == 2 and not new['runtimeCodeGeneration']
        replaced = []
        for address, op in old['operations'].items():
            current = new['operations'][address]
            if current == op: continue
            assert int(address) == 0x12dde88 and op['control'] == 'unsupported' and op['codeWindowRequired']
            assert current['bytes'] == current['guardExpectedBytes'] == '48895c2408'
            replaced.append(address)
        assert replaced == [str(0x12dde88)]
        assert new['operations'][str(0x12e403c)].get('control') != 'unsupported'
        assert new['operations'][str(0x12df00c)].get('control') != 'unsupported'
        # This capture ends mid-instruction. Keep its unsupported stop explicit.
        assert new['operations'][str(0x12df05f)]['control'] == 'unsupported'
        raw_parent = Path(recipe['projectionParentPath'])
        raw_functions = {m[1]: m[0] for m in BLOCK.finditer((raw_parent / 'prepared/PreparedProgram.c').read_text())}
        prior_functions = {m[1]: m[0] for m in BLOCK.finditer((parent / 'prepared/PreparedProgram.c').read_text())}
        inherited = {v['function'] for v in recipe['projectionFunctions']}
        seen, full = set(), set()
        def inherit(match):
            name = match[1]
            if name in inherited:
                assert match[0] == raw_functions[name], name
                seen.add(name)
                return prior_functions[name]
            full.add(name)
            return match[0]
        for path in [out / 'prepared/PreparedProgram.c', *(out / 'prepared').glob('PreparedGroup-*.c')]:
            path.write_text(BLOCK.sub(inherit, path.read_text()))
        assert seen == inherited and len(seen) == 2825
        new['nativeStateProjection'] = {**old['nativeStateProjection'],
            'parentReceiptSHA256': sha(parent / 'receipt.json'), 'inheritedByteIdenticalFunctions': True,
            'newFunctionBodiesUseOriginalFullStateCopy': sorted(full)}
        new['generatedSourceSHA256'] = sha(out / 'prepared/PreparedProgram.c')
        for name in new['translationUnits']: new['translationUnits'][name] = sha(out / 'prepared' / name)
        (out / 'prepared/manifest.json').write_text(json.dumps(new, indent=2) + '\n')
        for name in new['binaryAssets']:
            source, target = parent / 'prepared' / name, out / 'prepared' / name
            assert sha(source) == sha(target)
            temp = target.with_name(target.name + '.clone')
            subprocess.run(['cp', '-c', source, temp], check=True)
            assert sha(temp) == sha(target)
            temp.replace(target)
        record.update(status='TWO_ORIGINAL_GTA_ALLOCATION_METADATA_ROUTINES_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out / 'prepared/manifest.json'), priorSupportedOperationsIdentical=True,
            onlyUncoveredStopReplaced=replaced, originalBinaryAssetsUnchanged=True,
            preparedInstructions=new['reachableInstructions'], windows=len(windows), capturedBytes=total,
            entryRootsUnchanged=True, inheritedProjectedFunctions=len(seen),
            projectionFunctions=recipe['projectionFunctions'], projectionQualification=recipe['projectionQualification'],
            projectionParentPath=str(raw_parent), explicitUnsupportedStops=new['unsupportedInstructions'],
            nextBitListCaptureBoundary='0x1412df05f', metadataRecordCount=32767,
            metadataRecordBytes=13, metadataLoopInstructionsPerRecord=21,
            metadataLoopInstructionLowerBound=32767 * 21)
        assert all(sha(ROOT / n) == digest for n, digest in record['sourceSHA256'].items())
    except BaseException as error:
        record['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        record['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*')
                                  if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({k: record[k] for k in ('status', 'preparedInstructions', 'windows', 'capturedBytes')}))


if __name__ == '__main__': main()
