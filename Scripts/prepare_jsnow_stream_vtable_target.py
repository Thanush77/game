#!/usr/bin/env python3
"""Admit an actually reached original vtable target inside existing captured code.

No compiler/runtime/guard change or native execution. The completed original
replay must establish the exact rejected call before this preparation can run.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import prepare
from prepare_jsnow_compact_state import BLOCK
from jsnow_btr_provenance import verify


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def reached_target(capture, manifest, windows):
    """Require an observed CONTROL stop, not a guessed future indirect target."""
    result = capture['result']
    final = result['sliceSamples'][-1]
    assert capture['status'] == 'ORIGINAL_GTA_MEMORY_BTR_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert not capture.get('failure') and result['status'] == 6
    assert result['resumeAddress'] == result['stopAddress'] == final['ip'] == '0x14194df7c'
    assert result['stopTarget'] == '0x1412dfc20'
    assert not result['interpreterInstructions'] and not result['apiTraceTruncated']
    assert not result['observationWallLimitReached'] and not result['exited']
    assert capture['originalEntryRestarted'] and not capture['guestCheckpointRestored']
    assert not capture['originalGuestInstructionsSkipped'] and not capture['originalGamePatched']
    caller = manifest['operations'][str(0x194df7c)]
    assert caller['control'] == 'indirect-call'
    assert caller['bytes'] == caller['guardExpectedBytes'] == 'ff90c8000000'
    assert caller['base'] == 0 and caller['index'] == -1 and caller['displacement'] == 200
    assert final['registers'][0] == '0x141b4b9f0'
    vtable = result['terminalImageObservation']['windows'][2]['window']
    assert vtable['readable'] and vtable['address'] == final['registers'][0]
    vtable_bytes = bytes.fromhex(vtable['hex'])
    assert len(vtable_bytes) == vtable['bytes'] >= 208
    assert struct.unpack_from('<Q', vtable_bytes, 200)[0] == int(result['stopTarget'], 16)
    target = int(result['stopTarget'], 16) - 0x140000000
    assert str(target) not in manifest['operations']
    containing = [window for window in windows if window['rva'] <= target <
                  window['rva'] + len(bytes.fromhex(window['hex']))]
    assert len(containing) == 1
    window = containing[0]
    original = bytes.fromhex(window['hex'])[target - window['rva']:]
    assert original.startswith(bytes.fromhex('488b4908488b0148ffa0c8000000'))
    observed = result['terminalImageObservation']['windows'][1]
    assert observed['requestAdmitted'] and observed['window']['readable']
    assert observed['window']['address'] == result['stopTarget']
    live = bytes.fromhex(observed['window']['hex'])
    compared = min(len(live), len(original))
    assert compared >= 14 and live[:compared] == original[:compared]
    return dict(rva=target, originalCapturedBytesCompared=compared,
        actualCallsite=result['stopAddress'], actualTarget=result['stopTarget'],
        originalTargetPrefix=original[:14].hex(), sourceWindowRVA=window['rva'],
        liveTargetCaptured=True, originalVtableSlotNowCapturedLive=True,
        liveVtableSlotAddress='0x141b4bab8', onlyTargetAdmissionMissing=True)


def descriptor_dependency(capture, windows, image_path):
    """Prepare one bounded static vtable dependency, without claiming its call.

    Admission leaves actual live pointer reads, target checks and byte guards
    in the generated code. A different live target still stops explicitly.
    """
    result = capture['result']
    descriptor = result['terminalImageObservation']['windows'][4]['window']
    assert descriptor['readable'] and descriptor['address'] == '0x141f19190'
    data = bytes.fromhex(descriptor['hex'])
    assert len(data) == descriptor['bytes'] == 1024
    vtable = struct.unpack_from('<Q', data)[0]
    assert vtable == 0x141b4b1e0
    slot = vtable + 200
    with image_path.open('rb') as source:
        source.seek(slot - 0x140000000)
        raw = source.read(8)
    assert len(raw) == 8
    target = struct.unpack('<Q', raw)[0]
    assert target == 0x1412dfc30
    rva = target - 0x140000000
    window = next(value for value in windows if value['rva'] <= rva <
                  value['rva'] + len(bytes.fromhex(value['hex'])))
    offset = rva - window['rva']
    code = bytes.fromhex(window['hex'])[offset:offset + 32]
    assert code.startswith(bytes.fromhex('48639160020000'))
    return dict(rva=rva, descriptorAddress=descriptor['address'], observedVtable=hex(vtable),
        originalImageVtableSlot=hex(slot), originalImageSlotBytes=raw.hex(),
        originalImageSlotIndependentlyCapturedLive=False, staticDependentTarget=hex(target),
        originalCapturedTargetPrefix=code.hex(), sourceWindowRVA=window['rva'],
        originalImageSHA256=sha(image_path), dependentCallObserved=False,
        livePointerReadsAndTargetAndByteGuardsRetained=True)


def bind_dependency_chain(capture, dependency):
    from inspect_jsnow_memory_btr_frontier_static import tiny_window
    path = BASE / 'memory-btr-frontier-static-v1.json'
    prediction = read(path)
    verify(BASE, prediction)
    assert prediction['status'] == 'BOUNDED_POST_BTR_ORIGINAL_UNLOCK_AND_INDIRECT_TARGET_GAP_PREDICTED_NOT_EXECUTED'
    assert prediction['activeReplayReceiptRead'] is False
    assert len(prediction['alteredEvidenceRejected']) == 20
    assert prediction['priorCaptureReceiptSHA256'] == capture['previousStartupReceiptSHA256']
    assert prediction['preparationReceiptSHA256'] == capture['preparedReceiptSHA256']
    findings = prediction['findings']
    assert findings['predictedBoundary']['address'] == capture['result']['stopAddress']
    assert findings['predictedBoundary']['stopTarget'] == capture['result']['stopTarget']
    forwarded = findings['forwardedDependency']
    assert forwarded['descriptorSlotPreservedImageValue'] == dependency['staticDependentTarget']
    assert forwarded['descriptorSlotAddress'] == dependency['originalImageVtableSlot']
    assert forwarded['ownerPlus8FromPriorSmallOwner'] == dependency['descriptorAddress']
    assert findings['smallOwnerFromPrior256ByteCaptureAndBoundedInterveningPaths'] is True
    assert findings['smallOwnerLiveAtInputIndependentlyCaptured'] is False
    owner_path = BASE / 'gta-pool-flag-startup-v1/receipt.json'
    owner = read(owner_path)
    verify(owner_path.parent, owner)
    span = findings['pointerEvidenceSpans'][0]
    assert span == dict(kind='prior live small owner +8', address='0x141f1f4d8', bytes=8,
        hex='9091f14101000000', receiptSHA256=sha(owner_path))
    assert tiny_window(owner['result'])[8:16].hex() == span['hex']
    for name, field in (
            ('pool-flag-return-investigation-v1.json', 'priorSmallOwnerInspectionSHA256'),
            ('captured-batch-path-investigation-v1.json', 'priorActualBatchInspectionSHA256'),
            ('memory-bts-progress-investigation-v1.json', 'priorActualBTSInspectionSHA256')):
        inspection_path = BASE / name
        inspection = read(inspection_path)
        verify(BASE, inspection)
        assert sha(inspection_path) == prediction[field]
        # Exact separate path proofs remain linked by their receipt hashes;
        # neither a current owner snapshot nor a live descriptor slot is invented.
        assert not inspection['rawEvidenceModified']
    assert capture['result']['sliceSamples'][-1]['registers'][1] == '0x141f1f4d0'
    return prediction, dict(frozenPredictionSHA256=sha(path), priorOwnerPointerSpan=span,
        priorOwnerPointerPreservedByBoundedPathProofs=True,
        currentOwnerPointerIndependentlyCaptured=False,
        currentDescriptorVtableCaptured=True, dependentVtableSlotIndependentlyCaptured=False,
        actualFinalOwnerRegister='0x141f1f4d0')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    parent = BASE / 'gta-memory-btr-code-v1'
    recipe = read(parent / 'receipt.json')
    old = read(parent / 'prepared/manifest.json')
    capture_path = BASE / 'gta-memory-btr-startup-v1/receipt.json'
    capture = read(capture_path)
    windows = read(parent / 'execution-windows.json')
    for folder, record in ((parent, recipe), (capture_path.parent, capture)):
        verify(folder, record)
    assert capture['preparedReceiptSHA256'] == sha(parent / 'receipt.json')
    assert capture['manifestSHA256'] == recipe['manifestSHA256'] == sha(parent / 'prepared/manifest.json')
    assert read(capture_path.parent / 'reentry.stdout') == capture['result']
    proof = reached_target(capture, old, windows)
    dependency = descriptor_dependency(capture, windows, parent / 'prepared/PreparedImage.bin')
    prediction, chain = bind_dependency_chain(capture, dependency)
    total = sum(len(bytes.fromhex(window['hex'])) for window in windows)
    assert len(windows) == 64 and total == 122221
    roots = read(parent / 'execution-entry-roots.json')
    assert roots == old['executionEntryRoots'] and len(roots) <= 62
    assert all(root['rva'] not in (proof['rva'], dependency['rva']) for root in roots)
    added = [dict(rva=value, provenanceSHA256=sha(capture_path))
             for value in (proof['rva'], dependency['rva'])]
    roots = [*roots, *added]
    original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(original) == capture['gameSHA256'] == old['inputSHA256']
    assert sha(decoder) == old['decoderSHA256']
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(recipe['sourceSHA256']) | set(capture['sourceSHA256']) | set(prediction['sourceSHA256']) | {
        'Scripts/prepare_jsnow_stream_vtable_target.py', 'Scripts/jsnow_btr_provenance.py'}
    record = dict(status='INCOMPLETE', previousPreparationReceiptSHA256=sha(parent / 'receipt.json'),
        captureReceiptSHA256=sha(capture_path), targetAdmissionEvidence=proof,
        staticDependentRootEvidence=dependency,
        staticDependencyChainEvidence=chain,
        sourceSHA256={name: sha(ROOT / name) for name in sorted(names)},
        runtimeChanged=False, compilerChanged=False, intentionalChangedSources=[],
        originalGamePatched=False, guestStateInjected=False, liveByteGuardsRequired=True,
        executionBoundsChanged=False, defaultPreparationBoundChanged=False,
        explicitPreparationByteLimit=total, executionWindowsUnchanged=True,
        existingEntryRootsPreserved=True, onlyNewEntryRootsAdded=added,
        actualNewContinuationExecuted=False, startupComplete=False, graphicsInitialized=False,
        gameFrameProduced=False, gameplayQualified=False, phoneUsed=False,
        fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    try:
        for name in sorted(names):
            destination = out / 'sources' / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(['cp', '-c', ROOT / name, destination], check=True)
        (out / 'execution-windows.json').write_bytes((parent / 'execution-windows.json').read_bytes())
        (out / 'execution-entry-roots.json').write_text(json.dumps(roots, indent=2) + '\n')
        new = prepare(original, decoder, out / 'prepared', backend_imports=True, partial=True,
            maximum_instructions=65536, large_image=True, entry_startup=True, execution_windows=windows,
            execution_entry_roots=roots, execution_window_byte_limit=total)
        new['operations'] = {str(key): value for key, value in new['operations'].items()}
        assert new['binaryAssets'] == old['binaryAssets']
        assert new['sourceSHA256'] == old['sourceSHA256']
        assert new['executionEntryRoots'] == roots
        assert new['executionCodeWindows'] == old['executionCodeWindows']
        assert new['preparedInstructionGuardVersion'] == old['preparedInstructionGuardVersion'] == 2
        assert not new['runtimeCodeGeneration'] and not new['interpreterFallbackAvailable']
        assert all(new['operations'][address] == operation for address, operation in old['operations'].items())
        assert str(proof['rva']) in new['operations']
        # Keep every independently qualified scalar body; newly discovered
        # bodies retain the original generator's full-state transaction copy.
        raw_parent = Path(recipe['projectionParentPath'])
        raw_functions = {match[1]: match[0] for match in BLOCK.finditer(
            (raw_parent / 'prepared/PreparedProgram.c').read_text())}
        prior_functions = {match[1]: match[0] for match in BLOCK.finditer(
            (parent / 'prepared/PreparedProgram.c').read_text())}
        inherited = {value['function'] for value in recipe['projectionFunctions']}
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
            temporary = target.with_name(target.name + '.clone')
            subprocess.run(['cp', '-c', source, temporary], check=True)
            assert sha(temporary) == sha(target)
            temporary.replace(target)
        record.update(status='ACTUAL_GTA_REACHED_STREAM_VTABLE_TARGET_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out / 'prepared/manifest.json'), priorSupportedOperationsIdentical=True,
            priorOperationCount=len(old['operations']), originalBinaryAssetsUnchanged=True,
            preparedInstructions=new['reachableInstructions'], windows=len(windows), capturedBytes=total,
            newOperationRVAs=sorted(set(new['operations']) - set(old['operations']), key=int),
            inheritedProjectedFunctions=len(seen), projectionFunctions=recipe['projectionFunctions'],
            projectionQualification=recipe['projectionQualification'], projectionParentPath=str(raw_parent),
            explicitUnsupportedStops=new['unsupportedInstructions'])
        assert all(sha(ROOT / name) == digest for name, digest in record['sourceSHA256'].items())
    except BaseException as error:
        record['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        record['artifactSHA256'] = {str(path.relative_to(out)): sha(path) for path in out.rglob('*')
                                  if path.is_file() and path.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({key: record[key] for key in ('status', 'preparedInstructions', 'windows',
                                                'capturedBytes', 'onlyNewEntryRootsAdded')}))


if __name__ == '__main__':
    main()
