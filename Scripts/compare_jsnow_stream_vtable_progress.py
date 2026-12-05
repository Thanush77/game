"""Prove two guarded stream-vtable roots, then retain all 276 prior API records.

Only two obsolete ancestor scope labels change in a private comparison view.
The actual target slot is live evidence; the dependent slot is original-image
evidence. Neither preparation nor the comparison fixture is a native execution.
"""
import copy
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import struct

from compare_jsnow_pool_flag_progress import compare_prefix as flag_prefix
from jsnow_btr_provenance import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
IMAGE_BASE = 0x140000000
ROOT_RVAS = (0x12dfc20, 0x12dfc30)
BLOCK = re.compile(r'static __attribute__\(\(noinline\)\) int (block_prepared_[a-z0-9]+)\(JNPreparedCPU \*out\) \{\n.*?\n\}', re.S)
SCOPE_ADAPTATION = dict(onlyObservedCodeCoverageChanged=True,
                        onlyMissingPlaceholderReplaced=[str(0x12e6dbc)])
NEW_CODE = (
    (0x12dfc20, '488b4908', [0x12dfc24]),
    (0x12dfc24, '488b01', [0x12dfc27]),
    (0x12dfc27, '48ffa0c8000000', []),
    (0x12dfc30, '48639160020000', [0x12dfc37]),
    (0x12dfc37, '8b8170020000', [0x12dfc3d]),
    (0x12dfc3d, '89849140020000', [0x12dfc44]),
    (0x12dfc44, 'ff8160020000', [0x12dfc4a]),
    (0x12dfc4a, 'c3', []),
)
SPECIAL = {
    0x12dfc30: [
        '    uint8_t *operand=jn_prepared_memory(cpu,UINT64_C(608)+cpu->reg[1],4,0);',
        '    if(!operand)return 0;',
        '    cpu->reg[2]=(uint64_t)((int64_t)(int32_t)(prepared_read(operand,4)));'],
    0x12dfc44: [
        '    uint8_t *operand=jn_prepared_memory(cpu,UINT64_C(608)+cpu->reg[1],4,1);',
        '    if(!operand)return 0;', '    unsigned saved_carry=cpu->flags&1;',
        '    uint64_t changed=prepared_alu(cpu,0,prepared_read(operand,4),1,4);',
        '    cpu->flags=(cpu->flags&~1U)|saved_carry;', '    prepared_write(operand,(changed),4);'],
}


def expected_scalar_body(address):
    """Closed, independently stated load/store semantics for the four MOVs."""
    length, expression, width, write, statement, publish = {
        0x12dfc20: (4, 'UINT64_C(8)+s->reg[1]', 8, 0,
            '    s->reg[1]=read64(mem_0);', '    out->reg[1]=s->reg[1];\n'),
        0x12dfc24: (3, 'UINT64_C(0)+s->reg[1]', 8, 0,
            '    s->reg[0]=read64(mem_0);', '    out->reg[0]=s->reg[0];\n'),
        0x12dfc37: (6, 'UINT64_C(624)+s->reg[1]', 4, 0,
            '    s->reg[0]=(uint32_t)(read32(mem_0));', '    out->reg[0]=s->reg[0];\n'),
        0x12dfc3d: (7, 'UINT64_C(576)+s->reg[1]+(s->reg[2]<<2)', 4, 1,
            '    write32(mem_0,(uint32_t)(s->reg[0]));', ''),
    }[address]
    return (f'static __attribute__((noinline)) int block_prepared_{address:x}(JNPreparedCPU *out) {{\n'
        '    if(!out)return 0;out->completed=0;\n'
        '    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||\n'
        '       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;\n'
        f'    JNPreparedCPU local=*out,*s=&local;uint64_t start=s->ip,next=start+{length};int accepted=0;\n'
        '    s->ip=start+0;\n'
        f'    uint8_t *mem_0=memory(s,{expression},{width},{write});\n'
        '    if(!mem_0)goto publish;\n' + statement + '\n'
        '    s->completed=1;\n    s->ip=next;accepted=1;\npublish:\n' + publish +
        '    out->ip=s->ip;out->completed=s->completed;return accepted;\n}')


def expected_dispatch(address, encoding, successors):
    """Require guards, accounting, dynamic target checks and return behavior."""
    length = len(bytes.fromhex(encoding))
    lines = ['    if(!jn_prepared_budget(cpu,1))return 0;',
        '    static const uint8_t expected[]={' + ','.join(map(str, bytes.fromhex(encoding))) + '};',
        f'    if(!jn_prepared_instruction_guard_expected(cpu,UINT64_C({IMAGE_BASE + address}),{length},expected))return 0;']
    if address in SPECIAL:
        lines += SPECIAL[address] + ['    if(!jn_prepared_account(cpu,1))return 0;',
            f'    cpu->ip=UINT64_C({IMAGE_BASE + address + length});']
    elif address == 0x12dfc27:
        lines += ['    uint8_t *slot=jn_prepared_memory(cpu,UINT64_C(200)+cpu->reg[0],8,0);',
            '    if(!slot)return 0;', '    uint64_t target=0;memcpy(&target,slot,8);',
            '    if(!jn_prepared_indirect_jump(cpu,target) || !jn_prepared_account(cpu,1))return 0;',
            '    goto prepared_dispatch;']
    elif address == 0x12dfc4a:
        lines += ['    if(!jn_prepared_stack_return(cpu) || !jn_prepared_account(cpu,1))return 0;',
                  '    goto prepared_dispatch;']
    else:
        lines += [f'    int accepted=block_prepared_{address:x}(cpu);',
            '    if(!jn_prepared_account(cpu,cpu->completed) || !accepted)return 0;']
    lines += [f'    if(cpu->ip==UINT64_C({IMAGE_BASE + target}))goto prepared_{target:x};' for target in successors]
    return '\n' + '\n'.join(lines + ['    return 0;'])


def read(path):
    return json.loads(Path(path).read_bytes())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    return digest(Path(path).read_bytes())


def functions(text):
    found = list(BLOCK.finditer(text))
    result = {match[1]: match[0] for match in found}
    assert len(result) == len(found)
    return result


def code_at(windows, address, count):
    matches = [bytes.fromhex(w['hex'])[address - w['rva']:address - w['rva'] + count]
        for w in windows if w['rva'] <= address and
        address + count <= w['rva'] + len(bytes.fromhex(w['hex']))]
    assert len(matches) == 1
    return matches[0]


def verify_stream_model(model):
    recipe, old_recipe, old, manifest, before, bindings = (model[key] for key in
        ('recipe', 'oldRecipe', 'old', 'manifest', 'before', 'bindings'))
    assert recipe['status'] == 'ACTUAL_GTA_REACHED_STREAM_VTABLE_TARGET_PREPARED_NOT_EXECUTED'
    assert not recipe.get('failure')
    for key in ('runtimeChanged', 'compilerChanged', 'originalGamePatched', 'guestStateInjected',
                'executionBoundsChanged', 'defaultPreparationBoundChanged',
                'actualNewContinuationExecuted', 'startupComplete', 'graphicsInitialized',
                'gameFrameProduced', 'gameplayQualified', 'phoneUsed', 'fps120Qualified',
                'phone10PercentQualified', 'fiveHourHeatQualified'):
        assert recipe[key] is False, key
    for key in ('liveByteGuardsRequired', 'executionWindowsUnchanged', 'existingEntryRootsPreserved',
                'priorSupportedOperationsIdentical', 'originalBinaryAssetsUnchanged'):
        assert recipe[key] is True, key
    assert recipe['intentionalChangedSources'] == []
    assert recipe['previousPreparationReceiptSHA256'] == bindings['oldReceiptSHA256']
    assert recipe['captureReceiptSHA256'] == bindings['beforeSHA256']
    assert before['preparedReceiptSHA256'] == bindings['oldReceiptSHA256']
    assert before['manifestSHA256'] == bindings['oldManifestSHA256']
    assert before['status'] == 'ORIGINAL_GTA_MEMORY_BTR_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert not before.get('failure')
    result, final = before['result'], before['result']['sliceSamples'][-1]
    assert result['status'] == 6
    assert result['stopAddress'] == result['resumeAddress'] == final['ip'] == '0x14194df7c'
    assert result['stopTarget'] == '0x1412dfc20'
    assert result['nativeInstructions'] == 14501974064 and result['apiCalls'] == 279
    assert len(result['apiTrace']) == 276
    assert result['apiTrace'][274]['function'] == 'EnterCriticalSection'
    assert result['apiTrace'][275]['function'] == 'LeaveCriticalSection'
    assert result['apiTrace'][275]['call'] == 276
    assert not result['interpreterInstructions'] and not result['apiTraceTruncated']
    assert not result['observationWallLimitReached'] and not result['exited']
    assert before['originalEntryRestarted'] is True and before['guestCheckpointRestored'] is False
    assert not before['originalGuestInstructionsSkipped'] and before['originalGamePatched'] is False
    windows = model['windows']
    assert windows == model['oldWindows']
    assert len(windows) == recipe['windows'] == 64
    assert sum(len(bytes.fromhex(w['hex'])) for w in windows) == recipe['capturedBytes'] == 122221
    assert recipe['explicitPreparationByteLimit'] == manifest['executionWindowByteLimit'] == 122221
    assert manifest['executionCodeWindows'] == old['executionCodeWindows']
    added_roots = [dict(rva=rva, provenanceSHA256=bindings['beforeSHA256']) for rva in ROOT_RVAS]
    assert recipe['onlyNewEntryRootsAdded'] == added_roots
    assert model['oldRoots'] == old['executionEntryRoots']
    assert model['roots'] == manifest['executionEntryRoots'] == model['oldRoots'] + added_roots
    assert len({root['rva'] for root in model['roots']}) == len(model['roots']) <= 64
    assert all(str(rva) not in old['operations'] for rva in ROOT_RVAS)
    assert manifest['preparedInstructionGuardVersion'] == old['preparedInstructionGuardVersion'] == 2
    assert manifest['runtimeCodeGeneration'] is False and manifest['interpreterFallbackAvailable'] is False
    assert manifest['newCodeVersionEdgesRequireCoverage'] is True
    changing = {'reachableInstructions', 'executionEntryRoots', 'operations', 'generatedSourceSHA256',
                'translationUnits', 'nativeStateProjection'}
    assert set(manifest) == set(old)
    for key in set(old) - changing:
        assert manifest[key] == old[key], key
    assert manifest['sourceSHA256'] == old['sourceSHA256']
    for name, value in manifest['sourceSHA256'].items():
        assert recipe['sourceSHA256'][name] == old_recipe['sourceSHA256'][name] == value, name
        assert model['currentSourceSHA256'][name] == value, name
    assert manifest['binaryAssets'] == old['binaryAssets'] == model['assetDigests'] == model['oldAssetDigests']
    assert before['gameSHA256'] == manifest['inputSHA256'] == old['inputSHA256'] == model['originalSHA256']
    assert model['imageSHA256'] == manifest['binaryAssets']['PreparedImage.bin']
    # Validate the actual observed CALL and its live vtable slot independently.
    caller = old['operations'][str(0x194df7c)]
    assert caller['control'] == 'indirect-call'
    assert caller['bytes'] == caller['guardExpectedBytes'] == 'ff90c8000000'
    assert (caller['base'], caller['index'], caller['displacement']) == (0, -1, 200)
    assert final['registers'][0] == '0x141b4b9f0' and final['registers'][1] == '0x141f1f4d0'
    views = result['terminalImageObservation']['windows']
    vtable = views[2]['window']
    assert vtable['readable'] is True and vtable['address'] == '0x141b4b9f0'
    raw = bytes.fromhex(vtable['hex'])
    assert len(raw) == vtable['bytes'] >= 208
    assert struct.unpack_from('<Q', raw, 200)[0] == IMAGE_BASE + ROOT_RVAS[0]
    target = views[1]
    assert target['requestAdmitted'] is True and target['window']['readable'] is True
    assert target['window']['address'] == result['stopTarget']
    live = bytes.fromhex(target['window']['hex'])
    containing = next(w for w in windows if w['rva'] <= ROOT_RVAS[0] < w['rva'] + len(bytes.fromhex(w['hex'])))
    available = containing['rva'] + len(bytes.fromhex(containing['hex'])) - ROOT_RVAS[0]
    compared = min(len(live), available)
    assert compared >= 14 and live[:compared] == code_at(windows, ROOT_RVAS[0], compared)
    assert recipe['targetAdmissionEvidence'] == dict(rva=ROOT_RVAS[0], originalCapturedBytesCompared=compared,
        actualCallsite='0x14194df7c', actualTarget='0x1412dfc20',
        originalTargetPrefix='488b4908488b0148ffa0c8000000', sourceWindowRVA=containing['rva'],
        liveTargetCaptured=True, originalVtableSlotNowCapturedLive=True,
        liveVtableSlotAddress='0x141b4bab8', onlyTargetAdmissionMissing=True)
    descriptor = views[4]['window']
    assert descriptor['readable'] is True and descriptor['address'] == '0x141f19190'
    data = bytes.fromhex(descriptor['hex'])
    assert len(data) == descriptor['bytes'] == 1024
    assert struct.unpack_from('<Q', data)[0] == 0x141b4b1e0
    assert model['descriptorSlotBytes'] == struct.pack('<Q', IMAGE_BASE + ROOT_RVAS[1]).hex()
    dependency_window = next(w for w in windows if w['rva'] <= ROOT_RVAS[1] < w['rva'] + len(bytes.fromhex(w['hex'])))
    assert recipe['staticDependentRootEvidence'] == dict(rva=ROOT_RVAS[1], descriptorAddress='0x141f19190',
        observedVtable='0x141b4b1e0', originalImageVtableSlot='0x141b4b2a8',
        originalImageSlotBytes=model['descriptorSlotBytes'], originalImageSlotIndependentlyCapturedLive=False,
        staticDependentTarget='0x1412dfc30', originalCapturedTargetPrefix=code_at(windows, ROOT_RVAS[1], 32).hex(),
        sourceWindowRVA=dependency_window['rva'], originalImageSHA256=model['imageSHA256'],
        dependentCallObserved=False, livePointerReadsAndTargetAndByteGuardsRetained=True)
    prediction = model['prediction']
    assert prediction['status'] == 'BOUNDED_POST_BTR_ORIGINAL_UNLOCK_AND_INDIRECT_TARGET_GAP_PREDICTED_NOT_EXECUTED'
    assert prediction['activeReplayReceiptRead'] is False and len(prediction['alteredEvidenceRejected']) == 20
    assert prediction['priorCaptureReceiptSHA256'] == before['previousStartupReceiptSHA256']
    assert prediction['preparationReceiptSHA256'] == bindings['oldReceiptSHA256']
    findings = prediction['findings']
    assert findings['predictedBoundary']['address'] == result['stopAddress']
    assert findings['predictedBoundary']['stopTarget'] == result['stopTarget']
    forwarded = findings['forwardedDependency']
    assert forwarded['ownerPlus8FromPriorSmallOwner'] == descriptor['address']
    assert forwarded['descriptorSlotAddress'] == '0x141b4b2a8'
    assert forwarded['descriptorSlotPreservedImageValue'] == '0x1412dfc30'
    assert forwarded['descriptorSlotIndependentlyCaptured'] is False
    assert findings['smallOwnerFromPrior256ByteCaptureAndBoundedInterveningPaths'] is True
    assert findings['smallOwnerLiveAtInputIndependentlyCaptured'] is False
    span = dict(kind='prior live small owner +8', address='0x141f1f4d8', bytes=8,
        hex='9091f14101000000', receiptSHA256=bindings['ownerReceiptSHA256'])
    assert findings['pointerEvidenceSpans'][0] == span
    assert model['priorOwnerBytes'][8:16].hex() == span['hex']
    assert recipe['staticDependencyChainEvidence'] == dict(frozenPredictionSHA256=bindings['predictionSHA256'],
        priorOwnerPointerSpan=span, priorOwnerPointerPreservedByBoundedPathProofs=True,
        currentOwnerPointerIndependentlyCaptured=False, currentDescriptorVtableCaptured=True,
        dependentVtableSlotIndependentlyCaptured=False, actualFinalOwnerRegister='0x141f1f4d0')
    for name, field in (('flag', 'priorSmallOwnerInspectionSHA256'), ('batch', 'priorActualBatchInspectionSHA256'),
                        ('bts', 'priorActualBTSInspectionSHA256')):
        assert prediction[field] == bindings[name + 'InspectionSHA256']
        assert model['inspections'][name]['rawEvidenceModified'] is False
    assert model['inspections']['flag']['captureReceiptSHA256'] == bindings['ownerReceiptSHA256']
    assert model['inspections']['batch']['previousReceiptSHA256'] == bindings['ownerReceiptSHA256']
    assert model['inspections']['bts']['previousReceiptSHA256'] == model['inspections']['batch']['captureReceiptSHA256']
    assert model['inspections']['bts']['captureReceiptSHA256'] == before['previousStartupReceiptSHA256']
    assert recipe['priorOperationCount'] == len(old['operations']) == 9053
    for address, operation in old['operations'].items():
        assert manifest['operations'][address] == operation, address
    added = set(manifest['operations']) - set(old['operations'])
    assert added == {str(address) for address, _, _ in NEW_CODE}
    assert recipe['newOperationRVAs'] == sorted(added, key=int)
    assert manifest['reachableInstructions'] == recipe['preparedInstructions'] == len(manifest['operations']) == 9061
    for address, encoding, successors in NEW_CODE:
        operation = manifest['operations'][str(address)]
        decoded = prediction['decodedOriginalOperations'][str(address)]
        assert all(operation[key] == value for key, value in decoded.items())
        assert operation['bytes'] == operation['guardExpectedBytes'] == encoding
        assert operation['length'] == len(bytes.fromhex(encoding))
        assert operation['successors'] == successors and operation['allowed'] is True
        assert code_at(windows, address, operation['length']).hex() == encoding
        expected_control = 'indirect-jump' if address == 0x12dfc27 else 'return' if address == 0x12dfc4a else None
        assert operation.get('control') == expected_control
        expected = dict(decoded, bytes=encoding, guardExpectedBytes=encoding,
            codeWindowSHA256=digest(bytes.fromhex(dependency_window['hex'])), successors=successors)
        if expected_control:
            expected['control'] = expected_control
        if address in SPECIAL:
            expected['special'] = SPECIAL[address]
        assert operation == expected
    coverage, spans = {}, []
    for window, metadata in zip(windows, manifest['executionCodeWindows'], strict=True):
        start, raw = window['rva'], bytes.fromhex(window['hex'])
        assert 0 < len(raw) <= 4096
        assert metadata == dict(rva=start, bytes=len(raw), sha256=digest(raw), provenanceSHA256=window['provenanceSHA256'])
        assert all(start + index not in coverage for index in range(len(raw)))
        coverage.update((start + index, byte) for index, byte in enumerate(raw))
        spans.append((start, start + len(raw), digest(raw)))
    guards = 0
    for address, operation in manifest['operations'].items():
        if 'guardExpectedBytes' not in operation:
            continue
        start, expected = int(address), bytes.fromhex(operation['guardExpectedBytes'])
        assert len(expected) == operation['length']
        assert [value for lo, hi, value in spans if lo <= start and start + len(expected) <= hi] == [operation['codeWindowSHA256']]
        assert bytes(coverage[start + index] for index in range(len(expected))) == expected
        guards += 1
    assert manifest['unsupportedInstructions'] == old['unsupportedInstructions'] == recipe['explicitUnsupportedStops']
    assert len(manifest['unsupportedInstructions']) == 52
    for key in ('projectionFunctions', 'projectionQualification', 'projectionParentPath'):
        assert recipe[key] == old_recipe[key], key
    inherited = {item['function'] for item in recipe['projectionFunctions']}
    assert len(inherited) == recipe['inheritedProjectedFunctions'] == 2825
    old_functions, new_functions, unit_functions = (model[key] for key in ('oldFunctions', 'newFunctions', 'unitFunctions'))
    assert len(old_functions) == 6531
    for name, body in old_functions.items():
        assert new_functions[name] == unit_functions[name] == body, name
    assert set(unit_functions) == set(new_functions)
    assert set(new_functions) - set(old_functions) == {'block_prepared_12dfc20', 'block_prepared_12dfc24',
        'block_prepared_12dfc37', 'block_prepared_12dfc3d'}
    for address in (0x12dfc20, 0x12dfc24, 0x12dfc37, 0x12dfc3d):
        assert new_functions[f'block_prepared_{address:x}'] == expected_scalar_body(address)
    full = sorted(set(new_functions) - inherited)
    for name in full:
        assert new_functions[name] == unit_functions[name]
        assert '    JNPreparedCPU local=*out,*s=&local;' in new_functions[name], name
    assert manifest['nativeStateProjection'] == dict(old['nativeStateProjection'],
        parentReceiptSHA256=bindings['oldReceiptSHA256'], inheritedByteIdenticalFunctions=True,
        newFunctionBodiesUseOriginalFullStateCopy=full)
    assert digest(model['generatedSource'].encode()) == manifest['generatedSourceSHA256']
    assert functions(model['generatedSource']) == new_functions
    assert set(model['unitSources']) == set(manifest['translationUnits'])
    for name, source in model['unitSources'].items():
        assert digest(source.encode()) == manifest['translationUnits'][name], name
    entry = model['unitSources']['PreparedEntry.c']
    targets = re.search(r'const uint64_t jn_prepared_code_targets\[\]=\{(.*?)\};', entry, re.S)[1]
    values = list(map(int, re.findall(r'UINT64_C\((\d+)\)', targets)))
    assert len(values) == len(set(values)) == len(manifest['operations'])
    assert set(values) == {IMAGE_BASE + int(address) for address in manifest['operations']}
    for address, encoding, successors in NEW_CODE:
        marker = f'prepared_{address:x}: {{'
        assert model['generatedSource'].count(marker) == 1
        emitted = model['generatedSource'].split(marker, 1)[1].split('\n}', 1)[0]
        assert emitted == expected_dispatch(address, encoding, successors)
        compiled = [source.split(marker, 1)[1].split('\n}', 1)[0]
            for source in model['unitSources'].values() if marker in source]
        assert compiled == [emitted]
    return dict(priorOperationsComparedExactly=9053, newOperationCount=8,
        onlyNewEntryRootsAdded=added_roots, existingEntryRootsPreserved=True,
        allPriorFunctionBodiesCompared=len(old_functions), projectedFunctionsCompared=len(inherited),
        newScalarFunctionBodies=4, allInstructionGuardsCompared=guards,
        unchangedExplicitUnsupportedStops=52, windows=64, capturedBytes=122221,
        compilerAndRuntimeUnchanged=True, originalAssetsUnchanged=True,
        actualFirstVtableSlotCapturedLive=True, dependentSlotIndependentlyCapturedLive=False,
        dependentCallObserved=False, newOriginalExecutionProven=False)


@lru_cache(maxsize=1)
def load_preparation():
    folder, prior = BASE / 'gta-stream-vtable-code-v1', BASE / 'gta-memory-btr-code-v1'
    before_path = BASE / 'gta-memory-btr-startup-v1/receipt.json'
    prediction_path = BASE / 'memory-btr-frontier-static-v1.json'
    owner_path = BASE / 'gta-pool-flag-startup-v1/receipt.json'
    recipe, old_recipe, before, prediction, owner = (read(path) for path in
        (folder / 'receipt.json', prior / 'receipt.json', before_path, prediction_path, owner_path))
    for directory, record in ((folder, recipe), (prior, old_recipe), (before_path.parent, before),
                              (BASE, prediction), (owner_path.parent, owner)):
        verify(directory, record)
    assert read(before_path.parent / 'reentry.stdout') == before['result']
    manifest, old = read(folder / 'prepared/manifest.json'), read(prior / 'prepared/manifest.json')
    assert sha(folder / 'prepared/manifest.json') == recipe['manifestSHA256']
    assert sha(prior / 'prepared/manifest.json') == old_recipe['manifestSHA256']
    bindings = dict(oldReceiptSHA256=sha(prior / 'receipt.json'), beforeSHA256=sha(before_path),
        oldManifestSHA256=sha(prior / 'prepared/manifest.json'), predictionSHA256=sha(prediction_path),
        ownerReceiptSHA256=sha(owner_path))
    inspections = {}
    for name, filename in (('flag', 'pool-flag-return-investigation-v1.json'),
                           ('batch', 'captured-batch-path-investigation-v1.json'),
                           ('bts', 'memory-bts-progress-investigation-v1.json')):
        path = BASE / filename
        inspections[name] = read(path)
        verify(BASE, inspections[name])
        bindings[name + 'InspectionSHA256'] = sha(path)
    unit_sources, unit_functions = {}, {}
    for name in manifest['translationUnits']:
        unit_sources[name] = (folder / 'prepared' / name).read_text()
        for function, body in functions(unit_sources[name]).items():
            assert function not in unit_functions
            unit_functions[function] = body
    generated = (folder / 'prepared/PreparedProgram.c').read_text()
    with (prior / 'prepared/PreparedImage.bin').open('rb') as source:
        source.seek(0x1b4b2a8)
        descriptor_slot = source.read(8)
    tiny = owner['result']['terminalImageObservation']['windows'][3]['window']
    assert tiny['readable'] is True and tiny['address'] == '0x141f1f4d0' and tiny['bytes'] == 256
    model = dict(recipe=recipe, oldRecipe=old_recipe, old=old, manifest=manifest, before=before,
        bindings=bindings, prediction=prediction, inspections=inspections,
        windows=read(folder / 'execution-windows.json'), oldWindows=read(prior / 'execution-windows.json'),
        roots=read(folder / 'execution-entry-roots.json'), oldRoots=read(prior / 'execution-entry-roots.json'),
        oldFunctions=functions((prior / 'prepared/PreparedProgram.c').read_text()),
        newFunctions=functions(generated), unitFunctions=unit_functions,
        generatedSource=generated, unitSources=unit_sources,
        currentSourceSHA256={name: sha(ROOT / name) for name in manifest['sourceSHA256']},
        assetDigests={name: sha(folder / 'prepared' / name) for name in manifest['binaryAssets']},
        oldAssetDigests={name: sha(prior / 'prepared' / name) for name in old['binaryAssets']},
        originalSHA256=sha(Path(before['localInputBinding']['files'][0]['localPreparationFile'])),
        imageSHA256=sha(prior / 'prepared/PreparedImage.bin'), descriptorSlotBytes=descriptor_slot.hex(),
        priorOwnerBytes=bytes.fromhex(tiny['hex']))
    proof = verify_stream_model(model)
    return dict(model=model, proof=proof, before=before, manifest=manifest, recipe=recipe,
        recipeSHA256=sha(folder / 'receipt.json'), manifestSHA256=sha(folder / 'prepared/manifest.json'),
        beforeSHA256=sha(before_path))


def compare_prefix(baseline, anchor, foundation, oldpool, default, before, after, manifest):
    evidence = load_preparation()
    assert before == evidence['before'] and manifest == evidence['manifest']
    assert after['previousStartupReceiptSHA256'] == evidence['beforeSHA256']
    assert after['preparedReceiptSHA256'] == after['streamVtablePreparationReceiptSHA256'] == evidence['recipeSHA256']
    assert after['manifestSHA256'] == evidence['manifestSHA256']
    assert after['compilerUnchanged'] is True and after['runtimeCSourcesUnchanged'] is True
    assert after['onlyObservedCodeCoverageChanged'] is False and after['onlyMissingPlaceholderReplaced'] == []
    assert after['onlyNewEntryRootsAdded'] == evidence['recipe']['onlyNewEntryRootsAdded']
    assert after['existingEntryRootsPreserved'] is True
    assert after['preparedDispatchUnchanged'] is False
    assert after['priorSupportedOperationsIdentical'] is True and after['capturedCodeWindowsUnchanged'] is True
    old_trace, new_trace = before['result']['apiTrace'], after['result']['apiTrace']
    assert len(old_trace) == 276 and len(new_trace) >= 276
    assert old_trace[274:276] == new_trace[274:276]
    snapshot = copy.deepcopy(after)
    view = copy.deepcopy(after)
    view.update(copy.deepcopy(SCOPE_ADAPTATION))
    assert {key: value for key, value in view.items() if key not in SCOPE_ADAPTATION} == {
        key: value for key, value in after.items() if key not in SCOPE_ADAPTATION}
    assert view['result'] == after['result'] and view['commands'] == after['commands']
    result = flag_prefix(baseline, anchor, foundation, oldpool, default, before, view, manifest)
    assert result['backendPrefixRecordsCompared'] == 274 and after == snapshot
    return dict(flagPrefix=result, backendPrefixRecordsCompared=276,
        streamVtablePreparation=evidence['proof'], comparisonOnlyScopeLabels=sorted(SCOPE_ADAPTATION),
        additionalRecords275And276StrictlyEqual=True, rawScopeLabelsPreserved=True,
        rawEvidenceModified=False, apiSamplesAndResultsConditioned=False, terminalStateComparedAsEqual=False)
