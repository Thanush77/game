#!/usr/bin/env python3
"""Inspect the reached original vtable continuation and exact descriptor stores.

No native execution or whole-program Windows oracle. Snapshot agreement proves
the stated bounded memory relationship, not an independent instruction trace.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys

from compare_jsnow_stream_vtable_progress import compare_prefix, load_preparation
from inspect_jsnow_allocation_helper import legacy_object
from compare_jsnow_pointer_encoding import rol17
from jsnow_btr_provenance import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def establish(context, evidence, after, prediction):
    before = evidence['before']
    prefix = compare_prefix(*context, before, after, evidence['manifest'])
    assert prefix == after['comparison']
    old, new = before['result'], after['result']
    assert after['status'] == 'ORIGINAL_GTA_STREAM_VTABLE_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert after['originalEntryRestarted'] and not after['guestCheckpointRestored']
    assert not after['originalGuestInstructionsSkipped'] and not after['originalGamePatched']
    assert (after['instructionCeiling'], after['nativeWallSeconds'],
            after['processDeadlineSeconds'], after['targetFollowupInstructions']) == (18000000000, 1485, 1500, 1000000)
    assert after['harnessSHA256'] == before['harnessSHA256']
    assert after['harnessUnchangedFromPrevious'] and after['observationLimitsUnchangedFromPrevious']
    assert not new['interpreterInstructions'] and not new['apiTraceTruncated']
    assert not new['observationWallLimitReached']
    assert new['nativeInstructions'] >= old['nativeInstructions'] + 9
    assert new['sliceSamples'][-1]['instructions'] == new['nativeInstructions']
    assert new['sliceSamples'][-1]['ip'] == new['resumeAddress']
    assert new['apiCalls'] >= old['apiCalls'] and len(new['apiTrace']) >= 276
    assert new['terminalImageObservation']['cpuResultAndSnapshotUnchanged']
    assert (new['status'], new['resumeAddress'], new['stopTarget']) != (6, '0x14194df7c', '0x1412dfc20')
    old_descriptor = old['terminalImageObservation']['windows'][4]['window']
    descriptor = new['terminalImageObservation']['windows'][4]['window']
    assert old_descriptor['readable'] and descriptor['readable']
    assert descriptor['address'] == old_descriptor['address'] == '0x141f19190'
    assert descriptor['bytes'] == old_descriptor['bytes'] == 1024
    original, current = bytes.fromhex(old_descriptor['hex']), bytes.fromhex(descriptor['hex'])
    assert len(original) == len(current) == 1024
    expected = bytearray(original)
    expected[0x240:0x244] = (1).to_bytes(4, 'little')
    expected[0x260:0x264] = (1).to_bytes(4, 'little')
    assert prediction['forwardedDependency']['expectedDescriptorHexIfBothRootsAdmittedAndOriginalPathExecutes'] == expected.hex()
    assert current == expected
    assert legacy_object(old) == legacy_object(new)
    for key in ('allocationMetadataAtStop', 'secondPoolObjectAtStop', 'secondAllocationMetadataAtStop',
                'thirdPoolObjectAtStop', 'virtualMemoryAtStop'):
        assert old[key] == new[key], key
    rows = new['apiTrace'][276:]
    callback = None
    expected_names = ['EnterCriticalSection', 'DecodePointer', 'DecodePointer', 'HeapSize',
                      'EncodePointer', 'EncodePointer', 'LeaveCriticalSection']
    if len(rows) >= 7 and [row['function'] for row in rows[:7]] == expected_names:
        calls = rows[:7]
        assert all(row['handled'] == 1 for row in calls)
        assert calls[0]['arguments'][0] == calls[6]['arguments'][0] == '0x142f76700'
        seed = int(new['apiTrace'][30]['raxAfter'], 16)
        for index, pointer in ((1, 0x72002260), (2, 0x72002290)):
            assert int(calls[index]['arguments'][0], 16) == seed ^ rol17(pointer)
            assert int(calls[index]['raxAfter'], 16) == pointer
        assert calls[3]['arguments'][:3] == ['0x600000000010', '0x0', '0x72002260']
        assert calls[3]['raxAfter'] == old['apiTrace'][270]['raxAfter'] == '0x100'
        for index, pointer in ((4, 0x141998b60), (5, 0x72002298)):
            assert int(calls[index]['arguments'][0], 16) == pointer
            assert int(calls[index]['raxAfter'], 16) == seed ^ rol17(pointer)
        callback = dict(firstActualCall=277, lastActualCall=283,
            callbackFromOriginalCaller='0x141998b60', begin='0x72002260',
            oldEnd='0x72002290', newEnd='0x72002298', allocationSize=256,
            encodingSeedFromActualCall=31, actualImplementedEncodingRelationshipsChecked=True,
            fixedWindowsEncodingOracle=False, guestCallbackTablePostStateIndependentlySampled=False)
    return dict(established276RecordPrefix=prefix,
        nativeBudgetDelta=new['nativeInstructions'] - old['nativeInstructions'],
        apiDispatchDelta=new['apiCalls'] - old['apiCalls'],
        finalStatus=new['status'], finalAddress=new['resumeAddress'], finalStopTarget=new['stopTarget'],
        actualNextCodeObservation=new['finalCodeObservation'],
        exactWhole1024ByteDescriptorCompared=True, descriptorAddress=descriptor['address'],
        expectedOriginalStoreAddresses=['0x141f193d0', '0x141f193f0'],
        expectedFourByteValues=[1, 1], other1016DescriptorBytesComparedPreserved=True,
        independentInstructionTraceRecorded=False, onlyThoseStoresExecutedIndependentlyProven=False,
        targetContinuationSupportedByBoundedSnapshotAndQualifiedPreparedModel=True,
        targetAndByteGuardsRelaxed=False, originalImageDependentSlotStillNotIndependentlySampled=True,
        priorPoolsAndTablesAndSevenVMStatesPreserved=True,
        finalAllRegistersIndependentlyModeled=False,
        additionalCallbackRegistrationRelationships=callback,
        newActualAPIRecords=rows, startupComplete=False, originalGameFrame=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    path = BASE / 'gta-stream-vtable-startup-v1/receipt.json'
    after = read(path)
    assert not after.get('failure') and read(path.parent / 'reentry.stdout') == after['result']
    verify(path.parent, after)
    evidence = load_preparation()
    prediction_path = BASE / 'memory-btr-frontier-static-v1.json'
    prediction_record = read(prediction_path)
    verify(BASE, prediction_record)
    assert prediction_record['priorCaptureReceiptSHA256'] == evidence['before']['previousStartupReceiptSHA256']
    prediction = prediction_record['findings']
    context = [read(BASE / name / 'receipt.json') for name in (
        'gta-cpuid-startup-v1', 'gta-vm-forwarder-startup-v1', 'gta-allocation-helper-startup-v1',
        'gta-metadata-list-startup-v1', 'gta-second-pool-startup-v1')]
    findings = establish(context, evidence, after, prediction)
    rejected = []
    mutations = {
        'wrongEarlierAPI': lambda x: x['result']['apiTrace'][0].update(raxAfter='0x0'),
        'wrong276Argument': lambda x: x['result']['apiTrace'][275]['arguments'].__setitem__(0, '0x0'),
        'rootAdmissionChanged': lambda x: x['onlyNewEntryRootsAdded'][0].update(rva=0x12dfc21),
        'instructionSkip': lambda x: x.update(originalGuestInstructionsSkipped=1),
        'checkpointRestored': lambda x: x.update(guestCheckpointRestored=True),
        'gamePatched': lambda x: x.update(originalGamePatched=True),
        'wrongCeiling': lambda x: x.update(instructionCeiling=x['instructionCeiling'] + 1),
        'wrongSampleCount': lambda x: x['result']['sliceSamples'][-1].update(instructions=0),
        'tooFewOriginalInstructions': lambda x: x['result'].update(nativeInstructions=evidence['before']['result']['nativeInstructions'] + 8),
        'interpreterUsed': lambda x: x['result'].update(interpreterInstructions=1),
        'wallStop': lambda x: x['result'].update(observationWallLimitReached=True),
        'descriptorNotCaptured': lambda x: x['result']['terminalImageObservation']['windows'][4]['window'].update(readable=False),
        'oldVMGuardChanged': lambda x: x['result']['virtualMemoryAtStop']['observedAllocations'][6]['queries'][1].update(protection=4),
    }
    for offset, label in ((0x240, 'wrongDescriptorStore'), (0x260, 'wrongDescriptorCount'), (100, 'changedDescriptorNeighbor')):
        def mutate(x, offset=offset):
            window = x['result']['terminalImageObservation']['windows'][4]['window']
            raw = bytearray.fromhex(window['hex']); raw[offset] ^= 1; window['hex'] = raw.hex()
        mutations[label] = mutate
    if findings['additionalCallbackRegistrationRelationships']:
        mutations.update({
            'wrongNewCallback': lambda x: x['result']['apiTrace'][280]['arguments'].__setitem__(0, '0x0'),
            'wrongNewEncodedEnd': lambda x: x['result']['apiTrace'][281].update(raxAfter='0x0'),
            'wrongNewHeapSize': lambda x: x['result']['apiTrace'][279].update(raxAfter='0x80'),
        })
    for label, mutate in mutations.items():
        bad = copy.deepcopy(after)
        mutate(bad)
        try:
            establish(context, evidence, bad, prediction)
        except AssertionError:
            rejected.append(label)
        else:
            raise AssertionError('Altered actual stream-vtable evidence admitted: ' + label)
    sources = dict(after['sourceSHA256'])
    sources['Scripts/inspect_jsnow_stream_vtable_progress.py'] = sha(__file__)
    for module in tuple(sys.modules.values()):
        filename = getattr(module, '__file__', None)
        if not filename:
            continue
        filename = Path(filename).resolve()
        if filename.parent == ROOT / 'Scripts':
            name = str(filename.relative_to(ROOT))
            assert name in sources or name in prediction_record['sourceSHA256'], name
            expected = sources.get(name, prediction_record['sourceSHA256'].get(name))
            assert sha(filename) == expected, name
            sources[name] = expected
    output = dict(status='ACTUAL_GTA_STREAM_VTABLE_DESCRIPTOR_STORES_AND_NEXT_BOUNDARY_VERIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(path), previousReceiptSHA256=evidence['beforeSHA256'],
        preparationReceiptSHA256=evidence['recipeSHA256'], frozenDependencyPredictionSHA256=sha(prediction_path),
        findings=findings, alteredEvidenceRejected=rejected, sourceSHA256=sources,
        rawEvidenceModified=False, nativeExecutionPerformed=False, originalGamePatched=False,
        runtimeChanged=False, compilerChanged=False, startupComplete=False, graphicsInitialized=False,
        gameFrameProduced=False, gameplayQualified=False, phoneUsed=False,
        fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    args.output.resolve().relative_to(ROOT / 'Reports/local')
    with args.output.open('x') as destination:
        destination.write(json.dumps(output, indent=2) + '\n')
    print(json.dumps(dict(status=output['status'], rejected=len(rejected), nativeUnitDelta=findings['nativeBudgetDelta'],
                         actualBoundary=findings['finalAddress'], actualTarget=findings['finalStopTarget'])))


if __name__ == '__main__':
    main()
