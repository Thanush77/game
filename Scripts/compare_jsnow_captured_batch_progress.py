"""Strict coverage proof, then the existing 274-record comparison.

Only the ancestor's obsolete coverage label is adapted in a deep comparison
view. No native API, sample or result is conditioned by this wrapper.
"""
import copy
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re

from compare_jsnow_pool_flag_progress import compare_prefix as flag_prefix
from jsnow_profile_provenance import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
BLOCK = re.compile(r'static __attribute__\(\(noinline\)\) int (block_prepared_[a-z0-9]+)\(JNPreparedCPU \*out\) \{\n.*?\n\}', re.S)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def semantic(operation):
    return {key: value for key, value in operation.items() if key != 'codeWindowSHA256'}


def functions(text):
    found = list(BLOCK.finditer(text))
    result = {match[1]: match[0] for match in found}
    assert len(result) == len(found)
    return result


def verify_batch_model(recipe, old, manifest, plan, old_windows, windows,
                       old_functions, new_functions, unit_functions, bindings):
    assert recipe['status'] == 'ACTUAL_GTA_CAPTURED_BATCH_PREPARED_NOT_EXECUTED'
    assert not recipe.get('failure')
    for key in ('runtimeChanged', 'compilerChanged', 'instructionSemanticsChanged',
                'originalGamePatched', 'guestStateInjected', 'executionBoundsChanged',
                'defaultPreparationBoundChanged', 'actualNewContinuationExecuted'):
        assert recipe[key] is False, key
    for key in ('liveByteGuardsRequired', 'regroupedCodeWindows', 'priorCapturedBytesPreserved',
                'priorSupportedOperationsIdentical', 'comparisonIgnoresOnlyCodeWindowSHA256',
                'originalBinaryAssetsUnchanged', 'entryRootsUnchanged', 'reachedStopNowCovered'):
        assert recipe[key] is True, key
    assert recipe['previousPreparationReceiptSHA256'] == bindings['oldReceiptSHA256']
    assert recipe['captureReceiptSHA256'] == bindings['beforeSHA256']
    assert recipe['coveragePlanSHA256'] == bindings['planSHA256']
    assert plan['status'] == 'CAPTURED_COVERAGE_SUBSET_PLANNED_PRIOR_GUARDS_INTACT_NOT_PREPARED_OR_EXECUTED'
    assert plan['allOverlapsAgree'] is True and plan['conflictingBytes'] == 0
    assert plan['everyPriorGuardContainedInOnePlannedWindow'] is True
    assert windows == plan['executionWindows']
    assert len(windows) == recipe['windows'] == plan['plannedWindows'] == 64
    assert sum(len(bytes.fromhex(w['hex'])) for w in windows) == recipe['capturedBytes'] == 122221
    assert recipe['explicitPreparationByteLimit'] == manifest['executionWindowByteLimit'] == 122221
    assert recipe['addedCapturedBytes'] == 52121
    assert manifest['preparedInstructionGuardVersion'] == old['preparedInstructionGuardVersion'] == 2
    assert manifest['reachableInstructions'] == recipe['preparedInstructions'] == 9041
    assert manifest['runtimeCodeGeneration'] is False and manifest['interpreterFallbackAvailable'] is False
    changing = {'reachableInstructions', 'operations', 'directFunctionCalls', 'indirectFunctionCalls',
        'returnSites', 'generatedSourceSHA256', 'executionWindowByteLimit', 'executionCodeWindows',
        'nativeDispatchGroups', 'translationUnits', 'unsupportedInstructions', 'nativeStateProjection'}
    assert set(manifest) == set(old)
    for key in set(old) - changing:
        assert manifest[key] == old[key], key
    coverage, spans = {}, []
    for window, meta in zip(windows, manifest['executionCodeWindows'], strict=True):
        data, start = bytes.fromhex(window['hex']), window['rva']
        assert 0 < len(data) <= 4096
        assert meta == dict(rva=start, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                            provenanceSHA256=window['provenanceSHA256'])
        assert all(start + index not in coverage for index in range(len(data)))
        coverage.update((start + index, value) for index, value in enumerate(data))
        spans.append((start, start + len(data)))
    prior_count = 0
    for window in old_windows:
        data = bytes.fromhex(window['hex'])
        assert bytes(coverage[window['rva'] + index] for index in range(len(data))) == data
        prior_count += len(data)
    assert prior_count == 70100
    supported, replaced, expanded, guards = 0, [], [], 0
    for address, operation in old['operations'].items():
        current = manifest['operations'][address]
        if 'guardExpectedBytes' in operation:
            start, length = int(address), operation['length']
            expected = bytes.fromhex(operation['guardExpectedBytes'])
            assert len(expected) == length
            assert sum(lo <= start and start + length <= hi for lo, hi in spans) == 1
            assert bytes(coverage[start + index] for index in range(length)) == expected
            guards += 1
        if semantic(operation) == semantic(current):
            supported += operation.get('control') != 'unsupported'
            continue
        assert operation.get('control') == 'unsupported'
        assert operation.get('codeWindowRequired') or operation.get('codeWindowBoundary')
        assert 'guardExpectedBytes' in current
        if operation.get('codeWindowBoundary'):
            assert bytes.fromhex(current['guardExpectedBytes']).startswith(bytes.fromhex(operation['guardExpectedBytes']))
            expanded.append(address)
        else:
            replaced.append(address)
    assert supported == recipe['priorSupportedOperationsCompared'] == 7036
    assert guards == 5890
    assert replaced == recipe['uncoveredStopsReplaced'] and len(replaced) == 24 and str(0x1268) in replaced
    assert expanded == recipe['boundaryStopsExpanded'] and len(expanded) == 3
    assert recipe['explicitUnsupportedStops'] == manifest['unsupportedInstructions']
    inherited = {value['function'] for value in recipe['projectionFunctions']}
    assert recipe['projectionFunctions'] == bindings['oldRecipe']['projectionFunctions']
    assert recipe['projectionQualification'] == bindings['oldRecipe']['projectionQualification']
    assert recipe['projectionParentPath'] == bindings['oldRecipe']['projectionParentPath']
    assert len(inherited) == recipe['inheritedProjectedFunctions'] == 2825
    for name in inherited:
        assert old_functions[name] == new_functions[name] == unit_functions[name], name
    full = sorted(set(new_functions) - inherited)
    assert set(unit_functions) == set(new_functions)
    for name in full:
        assert new_functions[name] == unit_functions[name]
        assert '    JNPreparedCPU local=*out,*s=&local;' in new_functions[name], name
    expected_projection = dict(old['nativeStateProjection'], parentReceiptSHA256=bindings['oldReceiptSHA256'],
        inheritedByteIdenticalFunctions=True, newFunctionBodiesUseOriginalFullStateCopy=full)
    assert manifest['nativeStateProjection'] == expected_projection
    return dict(priorSupportedOperationsCompared=supported, priorGuardedOperationsCompared=guards,
        projectedFunctionsCompared=len(inherited), remainingFunctionsRetainFullStateCopy=len(full),
        uncoveredStopsReplaced=replaced, boundaryStopsExpanded=expanded,
        oldOperationComparisonIgnoresOnly='codeWindowSHA256', priorBytesPreserved=prior_count,
        windows=64, capturedBytes=122221, unsupportedISASolved=False)


@lru_cache(maxsize=1)
def load_preparation():
    folder, prior = BASE / 'gta-captured-batch-code-v1', BASE / 'gta-pool-flag-code-v1'
    before_path = BASE / 'gta-pool-flag-startup-v1/receipt.json'
    recipe, old_recipe, before = read(folder / 'receipt.json'), read(prior / 'receipt.json'), read(before_path)
    verify(folder, recipe)
    verify(prior, old_recipe)
    verify(before_path.parent, before)
    assert before['status'] == 'ORIGINAL_GTA_POOL_FLAG_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert not before.get('failure') and before['result']['resumeAddress'] == '0x140001268'
    assert read(before_path.parent / 'reentry.stdout') == before['result']
    manifest, old = read(folder / 'prepared/manifest.json'), read(prior / 'prepared/manifest.json')
    assert sha(folder / 'prepared/manifest.json') == recipe['manifestSHA256']
    assert sha(prior / 'prepared/manifest.json') == old_recipe['manifestSHA256'] == before['manifestSHA256']
    assert before['preparedReceiptSHA256'] == sha(prior / 'receipt.json')
    plan_path = BASE / 'guarded-coverage-plan-v1.json'
    plan = read(plan_path)
    for path, value in {**plan['inputSHA256'], **plan['sourceSHA256']}.items():
        assert sha(ROOT / path) == value, path
    old_functions = functions((prior / 'prepared/PreparedProgram.c').read_text())
    new_functions = functions((folder / 'prepared/PreparedProgram.c').read_text())
    unit_functions = {}
    for name, expected in manifest['translationUnits'].items():
        path = folder / 'prepared' / name
        assert sha(path) == expected
        for function, body in functions(path.read_text()).items():
            assert function not in unit_functions
            unit_functions[function] = body
    bindings = dict(oldReceiptSHA256=sha(prior / 'receipt.json'), beforeSHA256=sha(before_path),
        planSHA256=sha(plan_path), oldRecipe=old_recipe)
    model = [recipe, old, manifest, plan, read(prior / 'execution-windows.json'),
             read(folder / 'execution-windows.json'), old_functions, new_functions, unit_functions, bindings]
    proof = verify_batch_model(*model)
    return dict(model=model, proof=proof, before=before, manifest=manifest,
        recipe=recipe, recipeSHA256=sha(folder / 'receipt.json'),
        manifestSHA256=sha(folder / 'prepared/manifest.json'), beforeSHA256=sha(before_path))


def compare_prefix(baseline, anchor, foundation, oldpool, default, before, after, manifest):
    evidence = load_preparation()
    assert before == evidence['before']
    assert manifest == evidence['manifest']
    recipe = evidence['recipe']
    assert after['previousStartupReceiptSHA256'] == evidence['beforeSHA256']
    assert after['preparedReceiptSHA256'] == after['capturedBatchPreparationReceiptSHA256'] == evidence['recipeSHA256']
    assert after['manifestSHA256'] == evidence['manifestSHA256']
    assert after['capturedBatchPriorSemanticsVerified'] is True
    assert type(after['capturedBatchWindowCount']) is int and after['capturedBatchWindowCount'] == 64
    assert type(after['capturedBatchBytes']) is int and after['capturedBatchBytes'] == 122221
    assert after['onlyMissingPlaceholderReplaced'] == after['uncoveredStopsReplaced'] == recipe['uncoveredStopsReplaced']
    assert after['boundaryStopsExpanded'] == recipe['boundaryStopsExpanded']
    assert after['preparedDispatchUnchanged'] is False and after['onlyObservedCodeCoverageChanged'] is True
    assert after['priorSupportedOperationsIdentical'] is True
    assert after['runtimeCSourcesUnchanged'] is True and after['compilerUnchanged'] is True
    snapshot = copy.deepcopy(after)
    view = copy.deepcopy(after)
    view['onlyMissingPlaceholderReplaced'] = [str(0x12e6dbc)]
    assert {key: value for key, value in view.items() if key != 'onlyMissingPlaceholderReplaced'} == {
        key: value for key, value in after.items() if key != 'onlyMissingPlaceholderReplaced'}
    result = flag_prefix(baseline, anchor, foundation, oldpool, default, before, view, manifest)
    assert after == snapshot
    return dict(flagPrefix=result, backendPrefixRecordsCompared=274, capturedBatchPreparation=evidence['proof'],
        comparisonOnlyCoverageLabel='onlyMissingPlaceholderReplaced', rawCoverageLabelsPreserved=True,
        rawEvidenceModified=False, apiSamplesAndResultsConditioned=False, terminalStateComparedAsEqual=False)
