#!/usr/bin/env python3
"""Prepare a provenance-bound batch of captured GTA code, preserving old semantics."""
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
from jsnow_profile_provenance import verify


def read(p):
    return json.loads(Path(p).read_bytes())


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def semantic(operation):
    # Regrouping identical observed bytes changes their containing-window hash,
    # not the instruction or the runtime's exact-byte/executable-page checks.
    return {k: v for k, v in operation.items() if k != 'codeWindowSHA256'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    plan_path = BASE / 'guarded-coverage-plan-v1.json'
    plan = read(plan_path)
    assert plan['status'] == 'CAPTURED_COVERAGE_SUBSET_PLANNED_PRIOR_GUARDS_INTACT_NOT_PREPARED_OR_EXECUTED'
    for name, digest in plan['inputSHA256'].items():
        assert sha(ROOT / name) == digest, name
    for name, digest in plan['sourceSHA256'].items():
        assert sha(ROOT / name) == digest, name
    assert plan['allOverlapsAgree'] and plan['conflictingBytes'] == 0
    assert plan['everyPriorGuardContainedInOnePlannedWindow']
    parent = ROOT / plan['previousPreparation']
    recipe = read(parent / 'receipt.json')
    old = read(parent / 'prepared/manifest.json')
    capture_path = BASE / 'gta-pool-flag-startup-v1/receipt.json'
    capture = read(capture_path)
    verify(parent, recipe)
    verify(capture_path.parent, capture)
    assert capture['status'] == 'ORIGINAL_GTA_POOL_FLAG_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert not capture.get('failure') and capture['result']['status'] == 10
    assert capture['result']['resumeAddress'] == '0x140001268'
    assert capture['preparedReceiptSHA256'] == sha(parent / 'receipt.json')
    assert capture['manifestSHA256'] == sha(parent / 'prepared/manifest.json')
    assert read(capture_path.parent / 'reentry.stdout') == capture['result']
    assert capture['comparison']['backendPrefixRecordsCompared'] == 274
    original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(original) == capture['gameSHA256'] == old['inputSHA256']
    assert sha(decoder) == old['decoderSHA256']
    windows = plan['executionWindows']
    assert len(windows) == plan['plannedWindows'] == 64
    total = sum(len(bytes.fromhex(w['hex'])) for w in windows)
    assert total == plan['plannedBytes'] == 122221 and total <= 262144
    # Bind the just-reached stop independently to the earlier capture-derived
    # plan. Never admit different bytes merely because addresses agree.
    view = capture['result']['finalCodeObservation']['imageProbes'][-1]
    assert view['address'] == '0x140001268' and view['readable'] and view['bytes'] == 32
    current = next(w for w in windows if w['rva'] <= 0x1268 < w['rva'] + len(bytes.fromhex(w['hex'])))
    offset = 0x1268 - current['rva']
    assert bytes.fromhex(current['hex'])[offset:offset + 32] == bytes.fromhex(view['hex'])
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(recipe['sourceSHA256']) | set(capture['sourceSHA256']) | {
        'Scripts/prepare_jsnow_captured_batch.py', 'Scripts/plan_jsnow_captured_coverage.py',
        'Scripts/jsnow_profile_provenance.py'}
    record = dict(status='INCOMPLETE', previousPreparationReceiptSHA256=sha(parent / 'receipt.json'),
        captureReceiptSHA256=sha(capture_path), coveragePlanSHA256=sha(plan_path),
        sourceSHA256={n: sha(ROOT / n) for n in sorted(names)}, runtimeChanged=False,
        compilerChanged=False, instructionSemanticsChanged=False, originalGamePatched=False,
        guestStateInjected=False, liveByteGuardsRequired=True, executionBoundsChanged=False,
        defaultPreparationBoundChanged=False, explicitPreparationByteLimit=total,
        regroupedCodeWindows=True, priorCapturedBytesPreserved=True,
        stopWasMissingLiveWindowNotPreviouslyAdmittedByteMutation=True,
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
        prior_supported = 0
        replaced, boundary_expanded = [], []
        for address, operation in old['operations'].items():
            current_op = new['operations'][address]
            if semantic(operation) == semantic(current_op):
                prior_supported += operation.get('control') != 'unsupported'
                continue
            assert operation.get('control') == 'unsupported', (address, operation, current_op)
            assert operation.get('codeWindowRequired') or operation.get('codeWindowBoundary'), (address, operation, current_op)
            assert 'guardExpectedBytes' in current_op
            if operation.get('codeWindowBoundary'):
                assert bytes.fromhex(current_op['guardExpectedBytes']).startswith(bytes.fromhex(operation['guardExpectedBytes']))
                boundary_expanded.append(address)
            else:
                replaced.append(address)
        assert str(0x1268) in replaced

        # Preserve the already-qualified projection bodies byte for byte. Every
        # newly emitted body retains the generator's full CPU-state copy.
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
        record.update(status='ACTUAL_GTA_CAPTURED_BATCH_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out / 'prepared/manifest.json'), priorSupportedOperationsIdentical=True,
            priorSupportedOperationsCompared=prior_supported, comparisonIgnoresOnlyCodeWindowSHA256=True,
            uncoveredStopsReplaced=replaced, boundaryStopsExpanded=boundary_expanded,
            originalBinaryAssetsUnchanged=True, preparedInstructions=new['reachableInstructions'],
            windows=len(windows), capturedBytes=total, addedCapturedBytes=plan['safelyAddedCapturedBytes'],
            entryRootsUnchanged=True, inheritedProjectedFunctions=len(seen),
            projectionFunctions=recipe['projectionFunctions'], projectionQualification=recipe['projectionQualification'],
            projectionParentPath=str(raw_parent), explicitUnsupportedStops=new['unsupportedInstructions'],
            reachedStopNowCovered=True, newStopOperation=new['operations'][str(0x1268)])
        assert all(sha(ROOT / n) == digest for n, digest in record['sourceSHA256'].items())
    except BaseException as error:
        record['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        record['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*')
                                  if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({k: record[k] for k in ('status', 'preparedInstructions', 'windows', 'capturedBytes',
        'priorSupportedOperationsCompared', 'uncoveredStopsReplaced', 'boundaryStopsExpanded')}))


if __name__ == '__main__':
    main()
