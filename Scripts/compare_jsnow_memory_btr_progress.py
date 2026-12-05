"""Prove the reached BTR preparation, then compare all 275 prior API records.

The three obsolete ancestor scope labels change only in a deep comparison
view. This wrapper never changes an API, sample, result or raw receipt.
"""
import copy
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re

from compare_jsnow_pool_flag_progress import compare_prefix as flag_prefix
from jsnow_btr_provenance import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
COMPILER = 'jsnow/Compiler/PrepareInstructions.py'
RVA = 0x17f8778
CODE = '0fba71180f'
BLOCK = re.compile(r'static __attribute__\(\(noinline\)\) int (block_prepared_[a-z0-9]+)\(JNPreparedCPU \*out\) \{\n.*?\n\}', re.S)
BTR_INSERTION = '''        if opcode==0x1ba and not operation["registerOperand"] and operation["alu"]==6:
            # Unlocked BTR memory, imm8. As with BTS, check the whole writable
            # operand first. CF receives its old bit; ZF remains unchanged and
            # undefined arithmetic flags are retained by explicit model policy.
            # The neighboring register-index and LOCK forms remain unsupported.
            width=8 if operation["rexW"] else 2 if operation["operand16"] else 4
            bit=operation["immediate"]&(width*8-1)
            expression=effective_address(operation,address)
            return [f"    uint8_t *operand=jn_prepared_memory(cpu,{expression},{width},1);",
                    "    if(!operand)return 0;",
                    f"    uint64_t previous=prepared_read(operand,{width});",
                    f"    prepared_write(operand,previous&~{C(1<<bit)},{width});",
                    f"    cpu->flags=(cpu->flags&~1U)|((previous>>{bit})&1);"]
'''
SCOPE_ADAPTATION = dict(compilerUnchanged=True, onlyObservedCodeCoverageChanged=True,
                        onlyMissingPlaceholderReplaced=[str(0x12e6dbc)])


def read(path):
    return json.loads(path.read_bytes())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    return digest(path.read_bytes())


def functions(text):
    found = list(BLOCK.finditer(text))
    result = {match[1]: match[0] for match in found}
    assert len(result) == len(found)
    return result


def verify_btr_model(model):
    recipe, old, manifest = (model[key] for key in ('recipe', 'old', 'manifest'))
    qualification, bindings = model['qualification'], model['bindings']
    assert recipe['status'] == 'ACTUAL_GTA_REACHED_MEMORY_BTR_PREPARED_NOT_EXECUTED'
    assert not recipe.get('failure')
    for key in ('runtimeChanged', 'originalGamePatched', 'guestStateInjected',
                'executionBoundsChanged', 'defaultPreparationBoundChanged',
                'actualNewContinuationExecuted', 'gameFrameProduced', 'phoneUsed'):
        assert recipe[key] is False, key
    for key in ('compilerChanged', 'liveByteGuardsRequired', 'executionWindowsUnchanged',
                'priorSupportedOperationsIdentical', 'originalBinaryAssetsUnchanged', 'entryRootsUnchanged'):
        assert recipe[key] is True, key
    assert recipe['intentionalChangedSources'] == [COMPILER]
    assert recipe['previousPreparationReceiptSHA256'] == bindings['oldReceiptSHA256']
    assert recipe['captureReceiptSHA256'] == bindings['beforeSHA256']
    assert recipe['instructionQualificationSHA256'] == bindings['qualificationSHA256']
    assert recipe['newInstructionAddress'] == hex(0x140000000 + RVA)
    assert recipe['newInstructionBytes'] == CODE
    assert recipe['onlyReachedUnsupportedInstructionChanged'] == [str(RVA)]
    assert qualification['status'] == 'REACHED_MEMORY_BTR_IMMEDIATE_MATCHES_INTEL_AND_CHECKED_WRITES_NOT_GAMEPLAY'
    assert not qualification.get('failure')
    assert qualification['captureReceiptSHA256'] == bindings['beforeSHA256']
    assert qualification['sourceBeforeManifestSHA256'] == bindings['freezeSHA256']
    assert qualification['actualInstructionAddress'] == recipe['newInstructionAddress']
    assert qualification['actualInstructionBytes'] == CODE
    assert qualification['intentionalChangedSources'] == [COMPILER]
    assert qualification['onlyUnlockedMemoryBTRImmediateAdded'] is True
    assert qualification['undefinedArithmeticFlagsPreservedByPolicy'] is True
    assert qualification['ZFUnchangedRequired'] is True
    assert qualification['actualNewGTAInstructionExecuted'] is False
    assert qualification['gameFrameProduced'] is False and qualification['phoneUsed'] is False
    assert qualification['supportedEncodingCount'] == 120
    assert len(qualification['unsupportedEncodingsRejected']) == 213
    assert len(set(qualification['unsupportedEncodingsRejected'])) == 213
    assert qualification['arm64ObjectSHA256'] and qualification['reusedCoreGuardBinarySHA256']
    expected_cases = {'zero': (11, 1, 0), 'one': (11, 1, 0),
                      'readonly': (2, 0, 3), 'null': (2, 0, 3), 'short': (2, 0, 3)}
    assert len(qualification['peCases']) == len(expected_cases)
    assert {case['case'] for case in qualification['peCases']} == set(expected_cases)
    for case in qualification['peCases']:
        assert case['passed'] is True and case['checks'] == 24
        assert case['interpreterInstructions'] == 0 and case['resumptionChecked'] is True
        assert (case['nativeInstructions'], case['apiCalls'], case['expectedStatus']) == expected_cases[case['case']]
    assert len(qualification['hardwareAndPermissionChecks']) == 2
    for check, optimization in zip(qualification['hardwareAndPermissionChecks'], ('O1', 'O3'), strict=True):
        assert check['optimization'] == optimization
        for key, value in dict(intelBTRVectors=240, hardwareMatchedAddressFlagCases=1440,
                readOnlyRejections=480, originalEncodingOwnedCases=4, writableImageRIPCases=4,
                invalidAddressRejections=14, protectedAndCrossPageRejections=8).items():
            assert type(check[key]) is int and check[key] == value, key
        for key in ('unchangedRegistersAndZF', 'undefinedFlagsPreservedByPolicy',
                    'full128ByteGuardsChecked', 'rejectedWritesAtomic'):
            assert check[key] is True, key
        assert check['gameExecuted'] is False
    assert qualification['coreGuards']['cases'] == 5
    assert all(qualification['coreGuards'][key] is True for key in
               ('permissionChangesReal', 'reservedGapAtomicity', 'nxEnforced', 'staleCodeRejected', 'sessionIsolation'))
    freeze = model['freeze']
    assert freeze['priorCaptureSHA256'] == bindings['beforeSHA256']
    assert freeze['filesSHA256'] == {COMPILER: old['sourceSHA256'][COMPILER]}
    assert digest(model['oldCompiler'].encode()) == freeze['filesSHA256'][COMPILER]
    assert model['newCompiler'].count(BTR_INSERTION) == 1
    assert model['newCompiler'].replace(BTR_INSERTION, '', 1) == model['oldCompiler']
    new_compiler_sha = digest(model['newCompiler'].encode())
    assert new_compiler_sha == manifest['sourceSHA256'][COMPILER]
    assert recipe['sourceSHA256'][COMPILER] == qualification['sourceSHA256'][COMPILER] == new_compiler_sha
    assert manifest['sourceSHA256'] == dict(old['sourceSHA256'], **{COMPILER: new_compiler_sha})
    for name, value in manifest['sourceSHA256'].items():
        assert recipe['sourceSHA256'][name] == qualification['sourceSHA256'][name] == value, name
    windows = model['windows']
    assert windows == model['oldWindows']
    assert len(windows) == recipe['windows'] == 64
    assert sum(len(bytes.fromhex(w['hex'])) for w in windows) == recipe['capturedBytes'] == 122221
    assert recipe['explicitPreparationByteLimit'] == manifest['executionWindowByteLimit'] == 122221
    assert manifest['executionCodeWindows'] == old['executionCodeWindows']
    assert manifest['preparedInstructionGuardVersion'] == old['preparedInstructionGuardVersion'] == 2
    assert manifest['runtimeCodeGeneration'] is False and manifest['interpreterFallbackAvailable'] is False
    changing = {'reachableInstructions', 'operations', 'sourceSHA256', 'generatedSourceSHA256',
                'translationUnits', 'unsupportedInstructions', 'nativeStateProjection'}
    assert set(manifest) == set(old)
    for key in set(old) - changing:
        assert manifest[key] == old[key], key
    assert manifest['reachableInstructions'] == recipe['preparedInstructions'] == 9053
    assert old['reachableInstructions'] == len(old['operations']) == 9044
    assert len(manifest['operations']) == 9053
    coverage, spans = {}, []
    for window, metadata in zip(windows, manifest['executionCodeWindows'], strict=True):
        start, data = window['rva'], bytes.fromhex(window['hex'])
        assert 0 < len(data) <= 4096
        assert metadata == dict(rva=start, bytes=len(data), sha256=digest(data), provenanceSHA256=window['provenanceSHA256'])
        assert all(start + index not in coverage for index in range(len(data)))
        coverage.update((start + index, byte) for index, byte in enumerate(data))
        spans.append((start, start + len(data), digest(data)))
    unchanged, supported, guards = 0, 0, 0
    for address, operation in old['operations'].items():
        current = manifest['operations'][address]
        if int(address) != RVA:
            assert current == operation, address
            unchanged += 1
            supported += operation.get('control') != 'unsupported'
        else:
            assert operation['control'] == 'unsupported' and operation['successors'] == []
            assert operation['bytes'] == operation['guardExpectedBytes'] == CODE
            assert {k: v for k, v in current.items() if k not in ('special', 'successors')} == {
                k: v for k, v in operation.items() if k not in ('control', 'successors')}
            assert current['successors'] == [RVA + 5]
            assert current['special'] == [
                '    uint8_t *operand=jn_prepared_memory(cpu,UINT64_C(24)+cpu->reg[1],4,1);',
                '    if(!operand)return 0;', '    uint64_t previous=prepared_read(operand,4);',
                '    prepared_write(operand,previous&~UINT64_C(32768),4);',
                '    cpu->flags=(cpu->flags&~1U)|((previous>>15)&1);']
        guards += 'guardExpectedBytes' in operation
    added = set(manifest['operations']) - set(old['operations'])
    continuation = (
        (0x17f877d, '482bca', [0x17f8780]),
        (0x17f8780, '48b8abaaaaaaaaaaaa2a', [0x17f878a]),
        (0x17f878a, '48f7e9', [0x17f878d]),
        (0x17f878d, '48c1fa03', [0x17f8791]),
        (0x17f8791, '488bca', [0x17f8794]),
        (0x17f8794, '48c1e93f', [0x17f8798]),
        (0x17f8798, '4803ca', [0x17f879b]),
        (0x17f879b, '83c110', [0x17f879e]),
        (0x17f879e, 'e971180100', [0x180a014]),
    )
    assert added == {str(address) for address, _, _ in continuation}
    for address, expected, successors in continuation:
        operation = manifest['operations'][str(address)]
        assert operation['bytes'] == operation['guardExpectedBytes'] == expected
        assert operation['successors'] == successors and operation['allowed'] is True
        assert operation.get('control') != 'unsupported'
    for address, operation in manifest['operations'].items():
        if 'guardExpectedBytes' not in operation:
            continue
        start, expected = int(address), bytes.fromhex(operation['guardExpectedBytes'])
        assert len(expected) == operation['length']
        containing = [value for lo, hi, value in spans if lo <= start and start + len(expected) <= hi]
        assert containing == [operation['codeWindowSHA256']]
        assert bytes(coverage[start + index] for index in range(len(expected))) == expected
    assert manifest['unsupportedInstructions'] == [item for item in old['unsupportedInstructions'] if item['rva'] != RVA]
    assert recipe['explicitUnsupportedStops'] == manifest['unsupportedInstructions']
    assert len(manifest['unsupportedInstructions']) == 52
    inherited = {item['function'] for item in recipe['projectionFunctions']}
    old_recipe = model['oldRecipe']
    for key in ('projectionFunctions', 'projectionQualification', 'projectionParentPath'):
        assert recipe[key] == old_recipe[key], key
    assert len(inherited) == recipe['inheritedProjectedFunctions'] == 2825
    old_functions, new_functions, unit_functions = (model[key] for key in ('oldFunctions', 'newFunctions', 'unitFunctions'))
    assert len(old_functions) == 6525
    assert set(new_functions) - set(old_functions) == {'block_prepared_17f877d', 'block_prepared_17f8780', 'block_prepared_17f8791',
        'block_prepared_17f8798', 'block_prepared_17f879b', 'block_prepared_17f879e'}
    for name, body in old_functions.items():
        assert body == new_functions[name] == unit_functions[name], name
    assert set(unit_functions) == set(new_functions)
    full = sorted(set(new_functions) - inherited)
    for name in full:
        assert new_functions[name] == unit_functions[name]
        assert '    JNPreparedCPU local=*out,*s=&local;' in new_functions[name], name
    assert manifest['nativeStateProjection'] == dict(old['nativeStateProjection'],
        parentReceiptSHA256=bindings['oldReceiptSHA256'], inheritedByteIdenticalFunctions=True,
        newFunctionBodiesUseOriginalFullStateCopy=full)
    return dict(priorOperationsComparedExactly=unchanged, priorSupportedOperationsCompared=supported,
        priorGuardedOperationsPreserved=guards, onlyReachedUnsupportedInstructionChanged=[str(RVA)],
        newContinuationOperations=sorted(added, key=int), allPriorFunctionBodiesCompared=len(old_functions),
        projectedFunctionsCompared=len(inherited), remainingFunctionsRetainFullStateCopy=len(full),
        windows=64, capturedBytes=122221, compilerChangeOnlyUnlockedMemoryBTRImmediate=True,
        otherUnsupportedInstructionsRetained=52, newOriginalExecutionProven=False)


@lru_cache(maxsize=1)
def load_preparation():
    folder, prior = BASE / 'gta-memory-btr-code-v1', BASE / 'gta-memory-bts-code-v2'
    before_path = BASE / 'gta-memory-bts-startup-v1/receipt.json'
    qualification_path = BASE / 'memory-btr-qualified-v1/receipt.json'
    freeze_path = BASE / 'memory-btr-before-v1/manifest.json'
    recipe, old_recipe, before, qualification = (read(path) for path in
        (folder / 'receipt.json', prior / 'receipt.json', before_path, qualification_path))
    # Earlier BTS/batch loaders bind historical compiler text; do not call them.
    for directory, record in ((folder, recipe), (prior, old_recipe),
                              (before_path.parent, before), (qualification_path.parent, qualification)):
        verify(directory, record)
    assert before['status'] == 'ORIGINAL_GTA_MEMORY_BTS_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert not before.get('failure') and before['result']['status'] == 9
    assert before['result']['resumeAddress'] == before['result']['stopAddress'] == '0x1417f8778'
    assert not before['result']['interpreterInstructions'] and not before['result']['apiTraceTruncated']
    assert not before['result']['observationWallLimitReached']
    assert read(before_path.parent / 'reentry.stdout') == before['result']
    assert before['preparedReceiptSHA256'] == sha(prior / 'receipt.json')
    manifest, old = read(folder / 'prepared/manifest.json'), read(prior / 'prepared/manifest.json')
    assert sha(folder / 'prepared/manifest.json') == recipe['manifestSHA256']
    assert sha(prior / 'prepared/manifest.json') == old_recipe['manifestSHA256'] == before['manifestSHA256']
    assert sha(folder / 'prepared/PreparedProgram.c') == manifest['generatedSourceSHA256']
    unit_functions = {}
    for name, expected in manifest['translationUnits'].items():
        path = folder / 'prepared' / name
        assert sha(path) == expected
        for function, body in functions(path.read_text()).items():
            assert function not in unit_functions
            unit_functions[function] = body
    bindings = dict(oldReceiptSHA256=sha(prior / 'receipt.json'), beforeSHA256=sha(before_path),
        qualificationSHA256=sha(qualification_path), freezeSHA256=sha(freeze_path))
    model = dict(recipe=recipe, oldRecipe=old_recipe, old=old, manifest=manifest,
        qualification=qualification, freeze=read(freeze_path), bindings=bindings,
        oldCompiler=(freeze_path.parent / COMPILER).read_text(), newCompiler=(ROOT / COMPILER).read_text(),
        windows=read(folder / 'execution-windows.json'), oldWindows=read(prior / 'execution-windows.json'),
        oldFunctions=functions((prior / 'prepared/PreparedProgram.c').read_text()),
        newFunctions=functions((folder / 'prepared/PreparedProgram.c').read_text()), unitFunctions=unit_functions)
    proof = verify_btr_model(model)
    probe = before['result']['finalCodeObservation']['imageProbes'][-1]
    assert probe['readable'] is True and probe['address'] == '0x1417f8778'
    assert bytes.fromhex(probe['hex']).startswith(bytes.fromhex(CODE))
    assert before['gameSHA256'] == manifest['inputSHA256'] == old['inputSHA256']
    assert sha(Path(before['localInputBinding']['files'][0]['localPreparationFile'])) == before['gameSHA256']
    return dict(model=model, proof=proof, before=before, manifest=manifest, recipe=recipe,
        recipeSHA256=sha(folder / 'receipt.json'), manifestSHA256=sha(folder / 'prepared/manifest.json'),
        beforeSHA256=sha(before_path), qualificationSHA256=sha(qualification_path), freezeSHA256=sha(freeze_path))


def compare_prefix(baseline, anchor, foundation, oldpool, default, before, after, manifest):
    evidence = load_preparation()
    assert before == evidence['before'] and manifest == evidence['manifest']
    assert after['previousStartupReceiptSHA256'] == evidence['beforeSHA256']
    assert after['preparedReceiptSHA256'] == evidence['recipeSHA256']
    assert after['manifestSHA256'] == evidence['manifestSHA256']
    assert after['memoryBTRQualificationSHA256'] == evidence['qualificationSHA256']
    assert after['compilerUnchanged'] is False
    assert after['onlyObservedCodeCoverageChanged'] is False
    assert after['onlyMissingPlaceholderReplaced'] == []
    assert after['onlyReachedUnsupportedInstructionChanged'] == [str(RVA)]
    assert after['priorSupportedOperationsIdentical'] is True
    assert after['capturedCodeWindowsUnchanged'] is True
    assert after['preparedDispatchUnchanged'] is False and after['runtimeCSourcesUnchanged'] is True
    old_trace, new_trace = before['result']['apiTrace'], after['result']['apiTrace']
    assert len(old_trace) == 275 and len(new_trace) >= 275
    assert old_trace[274]['call'] == 275 and old_trace[274]['function'] == 'EnterCriticalSection'
    assert old_trace[274] == new_trace[274]
    snapshot = copy.deepcopy(after)
    view = copy.deepcopy(after)
    view.update(copy.deepcopy(SCOPE_ADAPTATION))
    assert {key: value for key, value in view.items() if key not in SCOPE_ADAPTATION} == {
        key: value for key, value in after.items() if key not in SCOPE_ADAPTATION}
    assert view['result'] == after['result'] and view['commands'] == after['commands']
    result = flag_prefix(baseline, anchor, foundation, oldpool, default, before, view, manifest)
    assert result['backendPrefixRecordsCompared'] == 274
    assert after == snapshot
    return dict(flagPrefix=result, backendPrefixRecordsCompared=275,
        reachedMemoryBTRPreparation=evidence['proof'], comparisonOnlyScopeLabels=sorted(SCOPE_ADAPTATION),
        additionalRecord275StrictlyEqual=True, rawScopeLabelsPreserved=True,
        rawEvidenceModified=False, apiSamplesAndResultsConditioned=False, terminalStateComparedAsEqual=False)
