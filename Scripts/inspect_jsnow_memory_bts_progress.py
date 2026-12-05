#!/usr/bin/env python3
"""Check the actual 60-op BTS/stream setup and its reached BTR boundary.

The BTS compiler is read from its pre-BTR freeze. No current compiler is
substituted into old evidence, and no native/guest instructions are run.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
import sys

from compare_jsnow_memory_bts_progress import functions, verify_bts_model, SCOPE_ADAPTATION
from compare_jsnow_pool_flag_progress import compare_prefix as flag_prefix
from inspect_jsnow_allocation_helper import legacy_object
from inspect_jsnow_memory_bts_frontier_static import establish as static_establish
from inspect_jsnow_zero_initializer import word
from jsnow_btr_provenance import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
COMPILER = 'jsnow/Compiler/PrepareInstructions.py'
STREAM = 0x141e7cc90


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def frozen_preparation(capture_path):
    """Rebuild the old pure comparator model using the exact frozen compiler.

    The old comparator's disk loader intentionally reads the current compiler.
    Its pure model checker remains reusable after root adds the next opcode.
    """
    folder, prior = BASE / 'gta-memory-bts-code-v2', BASE / 'gta-captured-batch-code-v1'
    before_path = BASE / 'gta-captured-batch-startup-v1/receipt.json'
    qualification_path = BASE / 'memory-bts-qualified-v2/receipt.json'
    freeze_path = BASE / 'memory-bts-before-v1/manifest.json'
    btr_freeze_path = BASE / 'memory-btr-before-v1/manifest.json'
    recipe, old_recipe, before, qualification = (read(path) for path in
        (folder / 'receipt.json', prior / 'receipt.json', before_path, qualification_path))
    for directory, record in ((folder, recipe), (prior, old_recipe),
                              (before_path.parent, before), (qualification_path.parent, qualification)):
        verify(directory, record)
    btr_freeze = read(btr_freeze_path)
    frozen_compiler = btr_freeze_path.parent / COMPILER
    assert btr_freeze['priorCaptureSHA256'] == sha(capture_path)
    assert btr_freeze['filesSHA256'][COMPILER] == sha(frozen_compiler) == recipe['sourceSHA256'][COMPILER]
    manifest, old = read(folder / 'prepared/manifest.json'), read(prior / 'prepared/manifest.json')
    assert sha(folder / 'prepared/manifest.json') == recipe['manifestSHA256']
    assert sha(prior / 'prepared/manifest.json') == old_recipe['manifestSHA256'] == before['manifestSHA256']
    assert sha(folder / 'prepared/PreparedProgram.c') == manifest['generatedSourceSHA256']
    assert read(before_path.parent / 'reentry.stdout') == before['result']
    unit_functions = {}
    for name, expected in manifest['translationUnits'].items():
        path = folder / 'prepared' / name
        assert sha(path) == expected
        for function, body in functions(path.read_text()).items():
            assert function not in unit_functions
            unit_functions[function] = body
    for name, expected in manifest['binaryAssets'].items():
        assert sha(folder / 'prepared' / name) == expected
    bindings = dict(oldReceiptSHA256=sha(prior / 'receipt.json'), beforeSHA256=sha(before_path),
        qualificationSHA256=sha(qualification_path), freezeSHA256=sha(freeze_path))
    model = dict(recipe=recipe, oldRecipe=old_recipe, old=old, manifest=manifest,
        qualification=qualification, freeze=read(freeze_path), bindings=bindings,
        oldCompiler=(freeze_path.parent / COMPILER).read_text(), newCompiler=frozen_compiler.read_text(),
        windows=read(folder / 'execution-windows.json'), oldWindows=read(prior / 'execution-windows.json'),
        oldFunctions=functions((prior / 'prepared/PreparedProgram.c').read_text()),
        newFunctions=functions((folder / 'prepared/PreparedProgram.c').read_text()), unitFunctions=unit_functions)
    proof = verify_bts_model(model)
    assert before['gameSHA256'] == manifest['inputSHA256'] == old['inputSHA256']
    assert sha(Path(before['localInputBinding']['files'][0]['localPreparationFile'])) == before['gameSHA256']
    return dict(before=before, manifest=manifest, windows=model['windows'], recipe=recipe, proof=proof,
        recipeSHA256=sha(folder / 'receipt.json'), manifestSHA256=sha(folder / 'prepared/manifest.json'),
        beforeSHA256=sha(before_path), qualificationSHA256=sha(qualification_path),
        frozenCompilerSHA256=sha(frozen_compiler), frozenCompilerManifestSHA256=sha(btr_freeze_path))


def prefix_from_frozen_model(context, after, manifest, evidence):
    # Same strict scope and 275th-record checks as the qualified wrapper; only
    # its current-source loader is replaced by frozen_preparation above.
    baseline, anchor, foundation, oldpool, default = context
    before = evidence['before']
    assert manifest == evidence['manifest']
    assert after['previousStartupReceiptSHA256'] == evidence['beforeSHA256']
    assert after['preparedReceiptSHA256'] == evidence['recipeSHA256']
    assert after['manifestSHA256'] == evidence['manifestSHA256']
    assert after['memoryBTSQualificationSHA256'] == evidence['qualificationSHA256']
    assert after['compilerUnchanged'] is False and after['onlyObservedCodeCoverageChanged'] is False
    assert after['onlyMissingPlaceholderReplaced'] == []
    assert after['onlyReachedUnsupportedInstructionChanged'] == [str(0x17f870e)]
    assert after['priorSupportedOperationsIdentical'] is True and after['capturedCodeWindowsUnchanged'] is True
    assert after['preparedDispatchUnchanged'] is False and after['runtimeCSourcesUnchanged'] is True
    old_trace, new_trace = before['result']['apiTrace'], after['result']['apiTrace']
    assert len(old_trace) == 275 and len(new_trace) >= 275
    assert old_trace[274]['call'] == 275 and old_trace[274]['function'] == 'EnterCriticalSection'
    assert old_trace[274] == new_trace[274]
    snapshot = copy.deepcopy(after)
    view = copy.deepcopy(after); view.update(copy.deepcopy(SCOPE_ADAPTATION))
    assert {key: value for key, value in view.items() if key not in SCOPE_ADAPTATION} == {
        key: value for key, value in after.items() if key not in SCOPE_ADAPTATION}
    assert view['result'] == after['result'] and view['commands'] == after['commands']
    result = flag_prefix(baseline, anchor, foundation, oldpool, default, before, view, manifest)
    assert result['backendPrefixRecordsCompared'] == 274 and after == snapshot
    return dict(flagPrefix=result, backendPrefixRecordsCompared=275,
        reachedMemoryBTSPreparation=evidence['proof'], comparisonOnlyScopeLabels=sorted(SCOPE_ADAPTATION),
        additionalRecord275StrictlyEqual=True, rawScopeLabelsPreserved=True,
        rawEvidenceModified=False, apiSamplesAndResultsConditioned=False, terminalStateComparedAsEqual=False)


def observed_ranges(tree, address, count, path='terminal'):
    """Return only actual readable windows that cover the entire fixed range."""
    found = []
    if isinstance(tree, dict):
        if all(key in tree for key in ('address', 'bytes', 'readable', 'hex')) and tree['readable']:
            start = int(tree['address'], 16); raw = bytes.fromhex(tree['hex'])
            assert len(raw) == tree['bytes'], path
            if start <= address and address + count <= start + len(raw):
                found.append((path, raw[address - start:address - start + count]))
        for key, value in tree.items():
            if isinstance(value, (dict, list)):
                found.extend(observed_ranges(value, address, count, path + '.' + str(key)))
    elif isinstance(tree, list):
        for index, value in enumerate(tree):
            found.extend(observed_ranges(value, address, count, path + '[' + str(index) + ']'))
    return found


def establish(context, after, evidence, prediction):
    before, manifest = evidence['before'], evidence['manifest']
    prefix = prefix_from_frozen_model(context, after, manifest, evidence)
    assert prefix == after['comparison']
    a, b = before['result'], after['result']
    final = b['sliceSamples'][-1]
    assert b['status'] == 9 and b['resumeAddress'] == b['stopAddress'] == final['ip'] == '0x1417f8778'
    assert b['stopTarget'] == '0x0' and not b['exited']
    assert b['nativeInstructions'] == final['instructions'] == prediction['expectedNativeInstructions'] == 14501974034
    assert b['nativeInstructions'] - a['nativeInstructions'] == prediction['exactOriginalInstructionCount'] == 60
    assert b['apiCalls'] == final['apiCalls'] == a['apiCalls'] == prediction['expectedAPIDispatches'] == 278
    assert len(b['apiTrace']) == len(a['apiTrace']) == 275
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    assert after['originalEntryRestarted'] and not after['guestCheckpointRestored']
    assert not after['originalGuestInstructionsSkipped'] and not after['originalGamePatched']
    assert (after['instructionCeiling'], after['nativeWallSeconds'], after['processDeadlineSeconds'],
            after['targetFollowupInstructions']) == (18000000000, 1485, 1500, 1000000)
    assert after['harnessSHA256'] == before['harnessSHA256'] and after['harnessUnchangedFromPrevious']
    assert final['registers'] == prediction['expectedRegisters']
    assert final['flags'] == int(prediction['expectedFlags'], 16) == 0x287
    assert final['xmm'] == prediction['expectedXMM'] == a['sliceSamples'][-1]['xmm']

    observation = b['terminalImageObservation']
    assert observation['cpuResultAndSnapshotUnchanged']
    streams = observed_ranges(observation, STREAM, 256)
    assert streams, 'The final stream is not captured; no observed whole-stream claim is allowed'
    expected_stream = bytes.fromhex(prediction['expectedStreamHex'])
    assert len(expected_stream) == 256
    assert all(raw == expected_stream for _, raw in streams)
    current_words = observed_ranges(dict(finalSample=final, terminalImageObservation=observation,
                                         finalCodeObservation=b['finalCodeObservation']), STREAM + 24, 4)
    assert current_words and all(raw == struct.pack('<I', 0x8502) for _, raw in current_words)
    current_word = struct.unpack_from('<I', expected_stream, 24)[0]
    assert current_word == 0x8502 and current_word & 0x8000
    assert int(final['registers'][1], 16) + 24 == STREAM + 24 == 0x141e7cca8
    btr = manifest['operations'][str(0x17f8778)]
    assert btr['control'] == 'unsupported' and btr['bytes'] == btr['guardExpectedBytes'] == '0fba71180f'
    assert btr['alu'] == 6 and btr['base'] == 1 and btr['displacement'] == 24 and btr['immediate'] == 15
    codes = observed_ranges(dict(terminalImageObservation=observation,
                                 finalCodeObservation=b['finalCodeObservation']), 0x1417f8778, 5)
    assert len(codes) >= 2 and all(raw.hex() == btr['bytes'] for _, raw in codes)
    assert b['finalCodeObservation']['stackMemory'] == final['stackMemory']
    assert b['finalCodeObservation']['flags'] == final['flags']

    # The snapshot changed its start because RSP advanced. Compare its entire
    # actual overlap, with four final original stack writes and each run's
    # independently traced performance counter (call29), rather than hiding an
    # unexplained word mismatch or requiring two clocks to return equal ticks.
    old_stack, new_stack = a['sliceSamples'][-1]['stackMemory'], final['stackMemory']
    assert old_stack['readable'] and new_stack['readable']
    start_old, start_new = int(old_stack['address'], 16), int(new_stack['address'], 16)
    old_raw, new_raw = bytes.fromhex(old_stack['hex']), bytes.fromhex(new_stack['hex'])
    assert len(old_raw) == old_stack['bytes'] and len(new_raw) == new_stack['bytes']
    low, high = max(start_old, start_new), min(start_old + len(old_raw), start_new + len(new_raw))
    assert (low, high, high - low) == (0x7000feb8, 0x70010000, 328)
    expected_stack = bytearray(old_raw[low - start_old:high - start_old])
    writes = prediction['expectedFinalStackWrites']
    assert len(writes) == 4
    for address, value in writes.items():
        struct.pack_into('<Q', expected_stack, int(address, 16) - low, int(value, 16))
        assert word(new_stack, int(address, 16)) == int(value, 16)
    counter_address = 0x7000ffc0
    for result, stack in ((a, old_stack), (b, new_stack)):
        call = result['apiTrace'][28]
        assert call['call'] == 29 and call['function'] == 'QueryPerformanceCounter' and call['handled'] == 1
        assert call['arguments'][0] == hex(counter_address)
        output = call['outputAfter']
        assert output['address'] == hex(counter_address) and output['bytes'] == 8 and output['readable']
        counter = int.from_bytes(bytes.fromhex(output['hex']), 'little')
        assert word(stack, counter_address) == counter
        slot = result['apiTrace'][94]['stackArgumentSlots'][0]
        assert slot['address'] == hex(counter_address) and slot['readable'] and int(slot['value'], 16) == counter
    expected_stack[counter_address - low:counter_address - low + 8] = bytes.fromhex(b['apiTrace'][28]['outputAfter']['hex'])
    assert new_raw[low - start_new:high - start_new] == expected_stack
    assert word(new_stack, int(final['registers'][4], 16)) == 0x1417f88bc

    assert legacy_object(a) == legacy_object(b)
    for key in ('allocationMetadataAtStop', 'secondPoolObjectAtStop', 'secondAllocationMetadataAtStop',
                'thirdPoolObjectAtStop', 'virtualMemoryAtStop'):
        assert a[key] == b[key], key
    assert observation['windows'][4:12] == a['terminalImageObservation']['windows'][4:12]
    return dict(established275RecordPrefix=prefix, originalInstructionsInBoundedActualPath=60,
        exactPathPredictionMatchesCountAndFinalState=True, independentInstructionTraceRecorded=False,
        newAPIDispatches=0, actualBTSExecutionSupportedByOriginalPathAndMemory=True,
        reachedBTSAddress='0x1417f870e', reachedBTSBytes='0fba6b180f',
        qualifiedIntelAndPermissionEvidenceRechecked=True, originalInputWord=2,
        intermediatePostBTSWordDerived=0x8002, intermediatePostBTSWordIndependentlyCaptured=False,
        all16FinalRegistersCompared=True, lastDefinedCMPFlagsCompared=True, actualFinalFlags='0x287',
        XMMUnchanged=True, whole256ByteStreamCompared=True, streamAddress=hex(STREAM),
        fullStreamCapturedRanges=[path for path, _ in streams],
        explicitFinalStreamStoreBytes=28, otherStreamBytesComparedPreserved=228,
        actualFinalStreamFlags=current_word, actualFinalStreamFlagsBytes='02850000',
        actualBufferPointer='0x141f25850', actualBufferSize=512, actualByteCount=0,
        capturedFlagWordRanges=[path for path, _ in current_words],
        finalSampledStackOverlapBytesCompared=328, finalOriginalStackWriteBytesCompared=32,
        unchangedStackOverlapBytesCompared=288, priorPerformanceCounterBytesRelatedToOwnTrace=8,
        performanceCounterIndependentWindowsOracle=False, wholeGuestStackCompared=False,
        originalCallerReturnAddress='0x1417f88bc', returnStackAddress='0x7000fef8',
        nextActualInstructionAddress='0x1417f8778', nextActualInstructionBytes=btr['bytes'],
        nextActualInstruction='BTR dword [RCX+24],15', nextEffectiveAddress='0x141e7cca8',
        currentBit15=1, expectedBTRWordIfExecuted=current_word & ~0x8000, expectedBTRCFIfExecuted=1,
        reachedBTRNotExecuted=True, reachedBTRIntelQualificationPerformedByThisInspector=False,
        actualNextRequirement='Qualify the reached unlocked memory BTR immediate write; preserve checked access, full operand rejection and code/page guards',
        allThreeEarlierPoolObjectsAndTablesAndSevenVMStatesPreserved=True,
        terminalTLSAndEarlierGlobalStoresIndependentlyCaptured=False,
        independentWholeWindowsOracle=False, observedGameFrame=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    capture_path = BASE / 'gta-memory-bts-startup-v1/receipt.json'
    after = read(capture_path)
    assert after['status'] == 'ORIGINAL_GTA_MEMORY_BTS_CONTINUATION_OBSERVED_NOT_GAMEPLAY' and not after.get('failure')
    assert read(capture_path.parent / 'reentry.stdout') == after['result']
    verify(capture_path.parent, after)
    evidence = frozen_preparation(capture_path)
    proof_path = BASE / 'memory-bts-prefix-comparison-v1.json'; proof = read(proof_path)
    assert proof['status'] == 'REACHED_MEMORY_BTS_AND_275_RECORD_PREFIX_COMPARISON_QUALIFIED_NOT_GAMEPLAY'
    assert proof['captureReceiptSHA256'] == evidence['beforeSHA256'] and len(proof['alteredEvidenceRejected']) == 53
    assert after['btsComparisonSHA256'] == sha(proof_path)
    verify(BASE, proof)
    prediction_path = BASE / 'memory-bts-frontier-static-v1.json'; static = read(prediction_path)
    verify(BASE, static)
    assert static['activeReplayReceiptRead'] is False
    assert static['priorCaptureReceiptSHA256'] == evidence['beforeSHA256']
    assert static['preparationReceiptSHA256'] == evidence['recipeSHA256']
    assert static['qualifiedPreparationProof'] == evidence['proof']
    with (BASE / 'gta-memory-bts-code-v2/prepared/PreparedImage.bin').open('rb') as image:
        image.seek(STREAM - 0x140000000); original = image.read(256)
    prediction = static_establish(evidence['before'], evidence['manifest'], evidence['windows'], original)
    assert prediction == static['findings']
    context = tuple(read(BASE / name / 'receipt.json') for name in (
        'gta-cpuid-startup-v1', 'gta-vm-forwarder-startup-v1', 'gta-allocation-helper-startup-v1',
        'gta-metadata-list-startup-v1', 'gta-second-pool-startup-v1'))
    findings = establish(context, after, evidence, prediction)
    rejected = []
    labels = ('wrongPriorRecord', 'wrongAPI275', 'newAPIRecord', 'wrongUnits', 'wrongDispatchCount',
              'wrongRAX', 'wrongRCX', 'wrongRSP', 'wrongR14', 'wrongDefinedCF', 'wrongDefinedZF',
              'changedXMM', 'wrongStreamFlags', 'changedStreamNeighbor', 'wrongStreamBuffer',
              'wrongStreamSize', 'missingStreamCapture', 'wrongBTRBytes', 'wrongBTRBit',
              'wrongStackReturn', 'wrongStackSavedSize', 'changedPreservedStackByte',
              'wrongStackCounter', 'removedOldVMGuard', 'changedThirdPoolByte')
    for label in labels:
        bad, changed = copy.deepcopy(after), copy.deepcopy(evidence)
        result = bad['result']; final = result['sliceSamples'][-1]
        if label == 'wrongPriorRecord': result['apiTrace'][273]['raxAfter'] = '0x0'
        elif label == 'wrongAPI275': result['apiTrace'][274]['arguments'][0] = '0x0'
        elif label == 'newAPIRecord': result['apiTrace'].append(copy.deepcopy(result['apiTrace'][-1]))
        elif label == 'wrongUnits': result['nativeInstructions'] += 1; final['instructions'] += 1
        elif label == 'wrongDispatchCount': result['apiCalls'] += 1; final['apiCalls'] += 1
        elif label in ('wrongRAX', 'wrongRCX', 'wrongRSP', 'wrongR14'):
            index = dict(wrongRAX=0, wrongRCX=1, wrongRSP=4, wrongR14=14)[label]
            final['registers'][index] = hex(int(final['registers'][index], 16) ^ 1)
        elif label in ('wrongDefinedCF', 'wrongDefinedZF'): final['flags'] ^= 1 if label == 'wrongDefinedCF' else 0x40
        elif label == 'changedXMM': final['xmm'][4] = '01' + final['xmm'][4][2:]
        elif label in ('wrongStreamFlags', 'changedStreamNeighbor', 'wrongStreamBuffer', 'wrongStreamSize'):
            window = result['terminalImageObservation']['windows'][3]['window']; raw = bytearray.fromhex(window['hex'])
            offset = dict(wrongStreamFlags=24, changedStreamNeighbor=100, wrongStreamBuffer=16, wrongStreamSize=36)[label]
            raw[offset] ^= 1; window['hex'] = raw.hex()
        elif label == 'missingStreamCapture':
            window = result['terminalImageObservation']['windows'][3]['window']; window['readable'] = False; window['hex'] = ''
        elif label == 'wrongBTRBytes':
            window = result['terminalImageObservation']['windows'][0]['window']; window['hex'] = '90' + window['hex'][2:]
        elif label == 'wrongBTRBit': changed['manifest']['operations'][str(0x17f8778)]['immediate'] = 14
        elif label in ('wrongStackReturn', 'wrongStackSavedSize', 'changedPreservedStackByte', 'wrongStackCounter'):
            address = dict(wrongStackReturn=0x7000fef8, wrongStackSavedSize=0x7000ff08,
                           changedPreservedStackByte=0x7000ff20, wrongStackCounter=0x7000ffc0)[label]
            window = final['stackMemory']; raw = bytearray.fromhex(window['hex']); raw[address - int(window['address'], 16)] ^= 1
            window['hex'] = raw.hex(); result['finalCodeObservation']['stackMemory'] = copy.deepcopy(window)
        elif label == 'removedOldVMGuard': result['virtualMemoryAtStop']['observedAllocations'][6]['queries'][1]['protection'] = 4
        else:
            pool = result['thirdPoolObjectAtStop']
            def corrupt_first_window(tree):
                if isinstance(tree, dict):
                    if tree.get('readable') and tree.get('hex'):
                        tree['hex'] = ('01' if tree['hex'][:2] != '01' else '02') + tree['hex'][2:]; return True
                    return any(corrupt_first_window(value) for value in tree.values())
                if isinstance(tree, list): return any(corrupt_first_window(value) for value in tree)
                return False
            assert corrupt_first_window(pool)
        try: establish(context, bad, changed, prediction)
        except AssertionError: rejected.append(label)
        else: raise AssertionError('Altered BTS evidence accepted: ' + label)
    sources = {str(Path(__file__).resolve().relative_to(ROOT)): sha(__file__)}
    for module in tuple(sys.modules.values()):
        path = getattr(module, '__file__', None)
        if not path: continue
        path = Path(path).resolve()
        if path.parent != ROOT / 'Scripts' or path == Path(__file__).resolve(): continue
        name = str(path.relative_to(ROOT)); expected = after['sourceSHA256'].get(name, static['sourceSHA256'].get(name))
        if name in ('Scripts/jsnow_btr_provenance.py', 'Scripts/inspect_jsnow_memory_bts_frontier_static.py'):
            expected = sha(path)
        assert expected == sha(path), name
        sources[name] = expected
    output = dict(status='ACTUAL_GTA_60_OP_BTS_STREAM_SETUP_AND_REACHED_BTR_VERIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(capture_path), previousReceiptSHA256=evidence['beforeSHA256'],
        preparationReceiptSHA256=evidence['recipeSHA256'], manifestSHA256=evidence['manifestSHA256'],
        memoryBTSQualificationSHA256=evidence['qualificationSHA256'],
        qualified275PrefixComparisonSHA256=sha(proof_path), frozenStaticPredictionSHA256=sha(prediction_path),
        compilerBoundFromPreBTRFreeze=True, compilerSourceSHA256=evidence['frozenCompilerSHA256'],
        compilerBeforeBTRManifestSHA256=evidence['frozenCompilerManifestSHA256'],
        qualified275WrapperRecheckedWithFrozenPureModel=True, oldComparerOrClosureModified=False,
        findings=findings, alteredEvidenceRejected=rejected, sourceSHA256=sources,
        rawEvidenceModified=False, runtimeChanged=False, compilerChanged=False,
        nativeExecutionPerformed=False, originalGamePatched=False, startupComplete=False,
        graphicsInitialized=False, gameFrameProduced=False, gameplayQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    args.output.resolve().relative_to(ROOT / 'Reports/local')
    with args.output.open('x') as destination: destination.write(json.dumps(output, indent=2) + '\n')
    print(json.dumps(dict(status=output['status'], rejected=len(rejected), nativeUnitDelta=60,
        fullStreamBytes=256, stackOverlapBytes=328, nextInstruction='0x1417f8778',
        nextEffectiveAddress='0x141e7cca8', observedWord=0x8502, expectedBTRWord=0x502)))


if __name__ == '__main__': main()
