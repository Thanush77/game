#!/usr/bin/env python3
"""Prepare the reached memory BTS with unchanged captured bytes and earlier semantics."""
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
from jsnow_bts_provenance import verify


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    parent = BASE / 'gta-captured-batch-code-v1'
    recipe = read(parent / 'receipt.json')
    old = read(parent / 'prepared/manifest.json')
    capture_path = BASE / 'gta-captured-batch-startup-v1/receipt.json'
    capture = read(capture_path)
    result = capture['result']
    assert capture['status'] == 'ORIGINAL_GTA_CAPTURED_BATCH_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert not capture.get('failure') and result['status'] == 9
    assert result['resumeAddress'] == result['stopAddress'] == '0x1417f870e'
    assert not result['interpreterInstructions'] and not result['apiTraceTruncated']
    assert not result['observationWallLimitReached']
    assert capture['comparison']['backendPrefixRecordsCompared'] == 274
    assert capture['preparedReceiptSHA256'] == sha(parent / 'receipt.json')
    assert capture['manifestSHA256'] == recipe['manifestSHA256'] == sha(parent / 'prepared/manifest.json')
    assert read(capture_path.parent / 'reentry.stdout') == result
    qualification_path = BASE / 'memory-bts-qualified-v2/receipt.json'
    qualification = read(qualification_path)
    assert qualification['status'] == 'REACHED_MEMORY_BTS_IMMEDIATE_MATCHES_INTEL_AND_CHECKED_WRITES_NOT_GAMEPLAY'
    assert qualification['captureReceiptSHA256'] == sha(capture_path)
    assert len(qualification['peCases']) == 5 and qualification['arm64ObjectSHA256']
    for folder, record in ((parent, recipe), (capture_path.parent, capture), (qualification_path.parent, qualification)):
        verify(folder, record)
    rva = 0x17f870e
    code = bytes.fromhex('0fba6b180f')
    operation = old['operations'][str(rva)]
    assert operation['bytes'] == operation['guardExpectedBytes'] == code.hex()
    assert operation['control'] == 'unsupported'
    probe = result['finalCodeObservation']['imageProbes'][-1]
    assert probe['readable'] and probe['address'] == '0x1417f870e' and bytes.fromhex(probe['hex']).startswith(code)
    windows = read(parent / 'execution-windows.json')
    total = sum(len(bytes.fromhex(w['hex'])) for w in windows)
    assert len(windows) == 64 and total == 122221
    original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(original) == capture['gameSHA256'] == old['inputSHA256']
    assert sha(decoder) == old['decoderSHA256']
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(recipe['sourceSHA256']) | set(capture['sourceSHA256']) | set(qualification['sourceSHA256']) | {
        'Scripts/prepare_jsnow_memory_bts.py', 'Scripts/jsnow_bts_provenance.py'}
    record = dict(status='INCOMPLETE', previousPreparationReceiptSHA256=sha(parent / 'receipt.json'),
        captureReceiptSHA256=sha(capture_path), instructionQualificationSHA256=sha(qualification_path),
        sourceSHA256={n: sha(ROOT / n) for n in sorted(names)},
        runtimeChanged=False, compilerChanged=True, intentionalChangedSources=['jsnow/Compiler/PrepareInstructions.py'],
        originalGamePatched=False, guestStateInjected=False, liveByteGuardsRequired=True,
        executionBoundsChanged=False, defaultPreparationBoundChanged=False,
        explicitPreparationByteLimit=total, executionWindowsUnchanged=True,
        newInstructionAddress=hex(0x140000000 + rva), newInstructionBytes=code.hex(),
        expectedSemantics='Set selected memory bit; CF receives old bit, ZF unchanged; other undefined arithmetic flags retained by policy',
        actualNewContinuationExecuted=False, startupComplete=False, graphicsInitialized=False,
        gameFrameProduced=False, gameplayQualified=False, phoneUsed=False, fps120Qualified=False,
        phone10PercentQualified=False, fiveHourHeatQualified=False)
    try:
        for name in sorted(names):
            dest = out / 'sources' / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(['cp', '-c', ROOT / name, dest], check=True)
        (out / 'execution-windows.json').write_text(json.dumps(windows, indent=2) + '\n')
        (out / 'execution-entry-roots.json').write_bytes((parent / 'execution-entry-roots.json').read_bytes())
        new = prepare(original, decoder, out / 'prepared', backend_imports=True, partial=True,
            maximum_instructions=65536, large_image=True, entry_startup=True, execution_windows=windows,
            execution_entry_roots=read(out / 'execution-entry-roots.json'), execution_window_byte_limit=total)
        new['operations'] = {str(k): v for k, v in new['operations'].items()}
        assert new['binaryAssets'] == old['binaryAssets']
        assert new['executionEntryRoots'] == old['executionEntryRoots']
        assert new['preparedInstructionGuardVersion'] == old['preparedInstructionGuardVersion'] == 2
        assert not new['runtimeCodeGeneration'] and not new['interpreterFallbackAvailable']
        replaced = []
        for address, operation in old['operations'].items():
            current = new['operations'][address]
            if operation == current:
                continue
            assert int(address) == rva and operation['control'] == 'unsupported'
            assert current['bytes'] == current['guardExpectedBytes'] == code.hex()
            assert current.get('control') != 'unsupported'
            replaced.append(address)
        assert replaced == [str(rva)]
        assert new['executionCodeWindows'] == old['executionCodeWindows']
        # Reapply exactly the 2,825 already-qualified scalar projection bodies.
        # New bodies retain the generator's full CPU-state copy behavior.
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
        for name in new['translationUnits']:
            new['translationUnits'][name] = sha(out / 'prepared' / name)
        (out / 'prepared/manifest.json').write_text(json.dumps(new, indent=2) + '\n')
        for name in new['binaryAssets']:
            source, target = parent / 'prepared' / name, out / 'prepared' / name
            assert sha(source) == sha(target)
            temp = target.with_name(target.name + '.clone')
            subprocess.run(['cp', '-c', source, temp], check=True)
            assert sha(temp) == sha(target)
            temp.replace(target)
        record.update(status='ACTUAL_GTA_REACHED_MEMORY_BTS_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out / 'prepared/manifest.json'), priorSupportedOperationsIdentical=True,
            onlyReachedUnsupportedInstructionChanged=replaced, originalBinaryAssetsUnchanged=True,
            preparedInstructions=new['reachableInstructions'], windows=len(windows), capturedBytes=total,
            entryRootsUnchanged=True, inheritedProjectedFunctions=len(seen),
            projectionFunctions=recipe['projectionFunctions'], projectionQualification=recipe['projectionQualification'],
            projectionParentPath=str(raw_parent), explicitUnsupportedStops=new['unsupportedInstructions'])
        assert all(sha(ROOT / n) == digest for n, digest in record['sourceSHA256'].items())
    except BaseException as error:
        record['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        record['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*')
                                  if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({k: record[k] for k in ('status', 'preparedInstructions', 'windows', 'capturedBytes', 'onlyReachedUnsupportedInstructionChanged')}))


if __name__ == '__main__':
    main()
