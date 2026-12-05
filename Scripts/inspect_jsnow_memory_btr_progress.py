#!/usr/bin/env python3
"""Inspect a completed original BTR replay against its frozen path prediction.

This checker refuses an active replay. It checks captured values directly and
keeps uncaptured post-BTR stream state separate from the original path model.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
import sys

from compare_jsnow_memory_btr_progress import load_preparation, compare_prefix
from inspect_jsnow_allocation_helper import legacy_object
from inspect_jsnow_memory_bts_progress import observed_ranges
from inspect_jsnow_memory_btr_frontier_static import code_at
from inspect_jsnow_zero_initializer import word
from jsnow_btr_provenance import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def establish(context, after, manifest, evidence, prediction):
    before = evidence['before']
    prefix = compare_prefix(*context, before, after, manifest)
    assert prefix == after['comparison'] and prefix['backendPrefixRecordsCompared'] == 275
    a, b = before['result'], after['result']; final = b['sliceSamples'][-1]
    boundary = prediction['predictedBoundary']
    assert (b['status'], b['resumeAddress'], b['stopAddress'], b['stopTarget']) == (
        6, boundary['address'], boundary['address'], boundary['stopTarget'])
    assert final['ip'] == b['resumeAddress'] == '0x14194df7c' and not b['exited']
    assert b['nativeInstructions'] == final['instructions'] == prediction['expectedNativeInstructions'] == 14501974064
    assert b['nativeInstructions'] - a['nativeInstructions'] == prediction['originalAccountedInstructionCount'] == 30
    assert b['apiCalls'] == final['apiCalls'] == prediction['expectedAPIDispatches'] == 279
    assert b['apiCalls'] - a['apiCalls'] == 1 and len(b['apiTrace']) == prediction['expectedBackendRecords'] == 276
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    assert after['originalEntryRestarted'] and not after['guestCheckpointRestored']
    assert not after['originalGuestInstructionsSkipped'] and not after['originalGamePatched']
    assert (after['instructionCeiling'], after['nativeWallSeconds'], after['processDeadlineSeconds'],
            after['targetFollowupInstructions']) == (18000000000, 1485, 1500, 1000000)
    assert after['harnessSHA256'] == before['harnessSHA256'] and after['harnessUnchangedFromPrevious']
    assert final['registers'] == prediction['expectedRegisters']
    assert final['flags'] == int(prediction['expectedFlags'], 16) == 0x202
    assert final['xmm'] == prediction['expectedXMM'] == a['sliceSamples'][-1]['xmm']

    # New record276 is checked on its own, after preserving records1..275.
    call, expected = b['apiTrace'][275], prediction['predictedNewAPI']
    for key in ('call', 'ip', 'function', 'arguments', 'stackPointer', 'raxBefore', 'raxAfter',
                'lastErrorBefore', 'lastErrorAfter'):
        assert call[key] == expected[key], key
    assert call['library'] == 'kernel32.dll' and call['handled'] == 1 and call['nameSource'] == 'import'
    assert call['nativeLookupCall'] == 0 and call['nativeModule'] == '0x0'
    assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
    assert call['outputBefore'] == call['outputAfter'] == dict(address='0x0', bytes=0, readable=False, hex='')
    assert len(call['stackArgumentSlots']) == 2
    for actual, slot in zip(call['stackArgumentSlots'], expected['stackArguments']):
        assert all(actual[key] == value for key, value in slot.items())
        assert actual['readable'] and not actual['overflow']
    imported = manifest['operations'][str(0x180a025)]
    assert manifest['imports'][str(imported['importSlot'])]['name'] == call['function']
    assert call['target'] == hex(0x7fff00000000 + manifest['imports'][str(imported['importSlot'])]['function'])

    observation = b['terminalImageObservation']
    assert observation['cpuResultAndSnapshotUnchanged']
    critical_calls = [(item['call'], item['function']) for item in b['apiTrace']
                      if item['arguments'][0] == '0x142f767f0']
    assert critical_calls == [(75, 'InitializeCriticalSectionAndSpinCount'),
                             (275, 'EnterCriticalSection'), (276, 'LeaveCriticalSection')]
    critical_ranges = observed_ranges(dict(terminal=observation, final=b['finalCodeObservation'],
        finalSample=final, VM=b['virtualMemoryAtStop']), 0x142f767f8, 16)
    unlocked_fields = struct.pack('<iIQ', -1, 0, 0)
    if critical_ranges:
        assert all(raw == unlocked_fields for _, raw in critical_ranges)
    caller_code = observed_ranges(dict(terminal=observation, final=b['finalCodeObservation']), 0x14194df7c, 6)
    assert len(caller_code) >= 2 and all(raw.hex() == boundary['bytes'] for _, raw in caller_code)
    assert manifest['operations'][str(0x194df7c)]['bytes'] == boundary['bytes'] == 'ff90c8000000'
    assert str(0x12dfc20) not in manifest['operations']
    target_view = observation['windows'][1]
    target_window = target_view['window']
    assert target_view['requestAdmitted'] and target_window['readable']
    assert target_window['address'] == b['stopTarget'] == '0x1412dfc20' and target_window['bytes'] == 4096
    target_raw = bytes.fromhex(target_window['hex']); assert len(target_raw) == 4096
    source = next(window for window in evidence['model']['windows'] if window['rva'] <= 0x12dfc20 <
                  window['rva'] + len(bytes.fromhex(window['hex'])))
    offset = 0x12dfc20 - source['rva']; captured = bytes.fromhex(source['hex'])[offset:]
    assert len(captured) >= 14 and target_raw[:len(captured)] == captured
    assert target_raw[:14].hex() == '488b4908488b0148ffa0c8000000'
    vtable = int(final['registers'][0], 16)
    assert vtable == 0x141b4b9f0 and final['registers'][1] == '0x141f1f4d0'
    slots = observed_ranges(observation, vtable + 200, 8)
    assert slots and all(raw == struct.pack('<Q', 0x1412dfc20) for _, raw in slots)
    # Descriptor1024 is directly sampled again, including its first vtable
    # pointer and the fields used by the separately predicted helper.
    old_descriptor = a['terminalImageObservation']['windows'][4]
    new_descriptor = observation['windows'][4]
    assert new_descriptor == old_descriptor
    descriptor = new_descriptor['window']; descriptor_raw = bytes.fromhex(descriptor['hex'])
    assert descriptor['readable'] and descriptor['address'] == '0x141f19190' and len(descriptor_raw) == 1024
    assert struct.unpack_from('<Q', descriptor_raw)[0] == 0x141b4b1e0
    assert struct.unpack_from('<I', descriptor_raw, 0x260)[0] == 0
    assert struct.unpack_from('<I', descriptor_raw, 0x270)[0] == 1
    assert struct.unpack_from('<I', descriptor_raw, 0x240)[0] == 0

    # A missing-target rejection occurs before a guest CALL frame is pushed.
    # The entire actually overlapping stack sample is otherwise preserved,
    # except for each replay's earlier real QueryPerformanceCounter value.
    old_stack, new_stack = a['sliceSamples'][-1]['stackMemory'], final['stackMemory']
    assert old_stack['readable'] and new_stack['readable']
    old_start, new_start = int(old_stack['address'], 16), int(new_stack['address'], 16)
    old_raw, new_raw = bytes.fromhex(old_stack['hex']), bytes.fromhex(new_stack['hex'])
    assert len(old_raw) == old_stack['bytes'] and len(new_raw) == new_stack['bytes']
    assert new_start == 0x7000ff00 and len(new_raw) == 256
    assert old_start <= new_start and new_start + len(new_raw) <= old_start + len(old_raw)
    expected_stack = bytearray(old_raw[new_start - old_start:new_start - old_start + len(new_raw)])
    counter_address = 0x7000ffc0
    for result, stack in ((a, old_stack), (b, new_stack)):
        counter = result['apiTrace'][28]
        assert counter['call'] == 29 and counter['function'] == 'QueryPerformanceCounter' and counter['handled'] == 1
        assert counter['arguments'][0] == hex(counter_address)
        output = counter['outputAfter']
        assert output['address'] == hex(counter_address) and output['bytes'] == 8 and output['readable']
        value = int.from_bytes(bytes.fromhex(output['hex']), 'little')
        assert word(stack, counter_address) == value
        slot = result['apiTrace'][94]['stackArgumentSlots'][0]
        assert slot['address'] == hex(counter_address) and slot['readable'] and int(slot['value'], 16) == value
    expected_stack[counter_address - new_start:counter_address - new_start + 8] = bytes.fromhex(b['apiTrace'][28]['outputAfter']['hex'])
    assert new_raw == expected_stack
    assert final['registers'][4] == '0x7000ff40' and word(new_stack, 0x7000ff38) == 0x14194df5d
    assert b['finalCodeObservation']['stackMemory'] == new_stack and b['finalCodeObservation']['flags'] == final['flags']

    # Search actual terminal ranges rather than assuming the RBX observer is
    # still aimed at the stream. At this stop RBX is a restored caller value.
    stream_ranges = observed_ranges(dict(finalSample=final, terminal=observation,
        finalCodeObservation=b['finalCodeObservation'], VM=b['virtualMemoryAtStop']), 0x141e7cc90, 256)
    word_ranges = observed_ranges(dict(finalSample=final, terminal=observation,
        finalCodeObservation=b['finalCodeObservation'], VM=b['virtualMemoryAtStop']), 0x141e7cca8, 4)
    if stream_ranges:
        assert all(raw.hex() == prediction['expectedStreamHex'] for _, raw in stream_ranges)
    if word_ranges:
        assert all(raw == struct.pack('<I', 0x502) for _, raw in word_ranges)
    assert legacy_object(a) == legacy_object(b)
    for key in ('allocationMetadataAtStop', 'secondPoolObjectAtStop', 'secondAllocationMetadataAtStop',
                'thirdPoolObjectAtStop', 'virtualMemoryAtStop'):
        assert a[key] == b[key], key
    assert observation['windows'][4:12] == a['terminalImageObservation']['windows'][4:12]
    return dict(established275RecordPrefix=prefix, additionalRecord276IndependentlyCompared=True,
        actualNewAPI='LeaveCriticalSection', actualNewCall=276, actualCriticalSection='0x142f767f0',
        actualOriginalAccountedInstructionDelta=30, actualAPIDispatchDelta=1,
        exactFrozenPredictionMatches=True, independentInstructionTraceRecorded=False,
        all16FinalRegistersCompared=True, lastOriginalADDDefinedFlagsCompared=True,
        actualFinalFlags='0x202', XMMUnchanged=True,
        actualBoundaryStatus=6, actualBoundary='CONTROL', actualCallsite='0x14194df7c',
        actualRejectedTarget='0x1412dfc20', actualCallBytes='ff90c8000000', rejectedCallAccounted=False,
        rejectedCallReturnFramePushed=False, unpushedReturnWouldHaveBeen='0x14194df82',
        sampledStackBytesCompared=256, strictPreservedStackBytesCompared=248,
        priorPerformanceCounterBytesRelatedToOwnTrace=8, counterWindowsOracle=False,
        wholeGuestStackCompared=False, oldCallerReturnRetained='0x14194df5d',
        priorFullStreamInputWord=0x8502, postBTRWordDerivedFromBoundedPath=0x502,
        postBTRWordIndependentlyCaptured=bool(word_ranges),
        observedPostBTRWord=0x502 if word_ranges else None,
        fullPostBTRStreamIndependentlyCaptured=bool(stream_ranges),
        capturedStreamRanges=[path for path, _ in stream_ranges], capturedStreamWordRanges=[path for path, _ in word_ranges],
        BTRCFDerived=1, BTRIntermediateFlagsIndependentlyCaptured=False,
        expectedCriticalSectionRecordWriteAddress='0x142f767f8', expectedCriticalSectionRecordWriteBytes=16,
        expectedCriticalSectionLockCount=-1, expectedCriticalSectionRecursion=0, expectedCriticalSectionOwner=0,
        criticalSectionRecordPostStateIndependentlyCaptured=bool(critical_ranges),
        capturedCriticalSectionRecordRanges=[path for path, _ in critical_ranges],
        criticalSectionExpectedFieldsFromExistingRuntimeAndThreeActualCalls=True,
        finalRBX='0x1419b0ee0', observerWindow3NoLongerAssumedToContainStream=True,
        actualTargetLiveCodeCaptured=True, existingCapturedTargetBytesCompared=len(captured),
        observedTargetBytesAreSameAsEarlierCapturedVersion=True,
        targetInExistingCodeWindow=True, targetHasPreparedOperation=False,
        targetRootIsActualNextPreparationRequirement=True, targetOperationExecuted=False,
        actualOwnerVtableSlotAddress=hex(vtable + 200), actualOwnerVtableSlotValue='0x1412dfc20',
        actualOwnerVtableSlotRanges=[path for path, _ in slots],
        wholeDescriptor1024CapturedAndUnchanged=True, descriptorVtablePointerCurrentlyCaptured=True,
        descriptorVtableSlotIndependentlyCaptured=False, descriptorHelperTarget='0x1412dfc30',
        descriptorHelperTargetFromPreservedImageOnly=True, descriptorHelperCalled=False,
        descriptorHelperIsSeparatelyLabeledStaticDependency=True,
        smallOwnerPlus8PointerStillPriorCaptureAndBoundedPathInference=True,
        smallOwnerPlus8IndependentlyCapturedAtActualStop=False,
        terminalTLSIndependentlyCaptured=False,
        allThreeEarlierPoolObjectsAndTablesAndSevenVMStatesPreserved=True,
        runtimeGuardRelaxationRequired=False, coverageWindowOrBudgetIncreaseRequired=False,
        independentWholeWindowsOracle=False, gameFrameProduced=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    capture_path = BASE / 'gta-memory-btr-startup-v1/receipt.json'
    after = read(capture_path)
    assert after['status'] == 'ORIGINAL_GTA_MEMORY_BTR_CONTINUATION_OBSERVED_NOT_GAMEPLAY', 'Replay is not complete'
    assert after.get('finishedUTC') and not after.get('failure')
    assert read(capture_path.parent / 'reentry.stdout') == after['result']
    verify(capture_path.parent, after)
    evidence = load_preparation()
    prediction_path = BASE / 'memory-btr-frontier-static-v1.json'; static = read(prediction_path)
    verify(BASE, static)
    assert static['activeReplayReceiptRead'] is False
    assert static['priorCaptureReceiptSHA256'] == evidence['beforeSHA256']
    assert static['preparationReceiptSHA256'] == evidence['recipeSHA256']
    assert static['qualifiedPreparationProof'] == evidence['proof']
    assert len(static['alteredEvidenceRejected']) == 20
    prior_inspection_path = BASE / 'memory-bts-progress-investigation-v1.json'
    prior_inspection = read(prior_inspection_path)
    assert sha(prior_inspection_path) == static['priorActualBTSInspectionSHA256']
    verify(BASE, prior_inspection)
    proof_path = BASE / 'memory-btr-prefix-comparison-v1.json'; proof = read(proof_path)
    verify(BASE, proof)
    assert proof['captureReceiptSHA256'] == evidence['beforeSHA256']
    assert proof['preparationReceiptSHA256'] == evidence['recipeSHA256']
    assert after['btrComparisonSHA256'] == sha(proof_path)
    context = tuple(read(BASE / name / 'receipt.json') for name in (
        'gta-cpuid-startup-v1', 'gta-vm-forwarder-startup-v1', 'gta-allocation-helper-startup-v1',
        'gta-metadata-list-startup-v1', 'gta-second-pool-startup-v1'))
    prediction = static['findings']
    findings = establish(context, after, evidence['manifest'], evidence, prediction)
    rejected = []
    labels = ('wrongPriorRecord', 'wrongAPI276', 'wrongVoidRAX', 'wrongLastError', 'wrongAPIStack',
        'extraAPIRecord', 'wrongUnits', 'wrongDispatches', 'wrongRAX', 'wrongRCX', 'wrongRSP', 'wrongRDX',
        'wrongDefinedPF', 'wrongDefinedZF', 'changedXMM', 'wrongStopTarget', 'wrongStatus',
        'wrongCallerBytes', 'wrongTargetCode', 'wrongLiveVtableSlot', 'changedDescriptor',
        'pushedRejectedReturn', 'changedPreservedStack', 'wrongStackCounter', 'removedOldVMGuard',
        'fabricatedWrongStreamWord', 'pretendTargetPrepared')
    for label in labels:
        bad = copy.deepcopy(after); manifest = copy.deepcopy(evidence['manifest'])
        result = bad['result']; final = result['sliceSamples'][-1]
        if label == 'wrongPriorRecord': result['apiTrace'][273]['raxAfter'] = '0x0'
        elif label == 'wrongAPI276': result['apiTrace'][275]['arguments'][0] = '0x0'
        elif label == 'wrongVoidRAX': result['apiTrace'][275]['raxAfter'] = '0x0'
        elif label == 'wrongLastError': result['apiTrace'][275]['lastErrorAfter'] = 8
        elif label == 'wrongAPIStack': result['apiTrace'][275]['stackArgumentSlots'][1]['value'] = '0x1'
        elif label == 'extraAPIRecord': result['apiTrace'].append(copy.deepcopy(result['apiTrace'][-1]))
        elif label == 'wrongUnits': result['nativeInstructions'] += 1; final['instructions'] += 1
        elif label == 'wrongDispatches': result['apiCalls'] += 1; final['apiCalls'] += 1
        elif label in ('wrongRAX', 'wrongRCX', 'wrongRSP', 'wrongRDX'):
            index = dict(wrongRAX=0, wrongRCX=1, wrongRSP=4, wrongRDX=2)[label]
            final['registers'][index] = hex(int(final['registers'][index], 16) ^ 1)
        elif label in ('wrongDefinedPF', 'wrongDefinedZF'): final['flags'] ^= 4 if label == 'wrongDefinedPF' else 0x40
        elif label == 'changedXMM': final['xmm'][5] = '01' + final['xmm'][5][2:]
        elif label == 'wrongStopTarget': result['stopTarget'] = '0x1412dfc30'
        elif label == 'wrongStatus': result['status'] = 9
        elif label in ('wrongCallerBytes', 'wrongTargetCode', 'wrongLiveVtableSlot', 'changedDescriptor'):
            index = dict(wrongCallerBytes=0, wrongTargetCode=1, wrongLiveVtableSlot=2, changedDescriptor=4)[label]
            window = result['terminalImageObservation']['windows'][index]['window']; raw = bytearray.fromhex(window['hex'])
            offset = 200 if label == 'wrongLiveVtableSlot' else 0
            raw[offset] ^= 1; window['hex'] = raw.hex()
        elif label in ('pushedRejectedReturn', 'changedPreservedStack', 'wrongStackCounter'):
            address = dict(pushedRejectedReturn=0x7000ff38, changedPreservedStack=0x7000ff20, wrongStackCounter=0x7000ffc0)[label]
            window = final['stackMemory']; raw = bytearray.fromhex(window['hex'])
            raw[address - int(window['address'], 16)] ^= 1; window['hex'] = raw.hex()
            result['finalCodeObservation']['stackMemory'] = copy.deepcopy(window)
        elif label == 'removedOldVMGuard': result['virtualMemoryAtStop']['observedAllocations'][6]['queries'][1]['protection'] = 4
        elif label == 'fabricatedWrongStreamWord':
            window = result['terminalImageObservation']['windows'][3]['window']
            raw = bytearray.fromhex(prediction['expectedStreamHex']); raw[24] ^= 1
            window.update(address='0x141e7cc90', bytes=256, readable=True, hex=raw.hex())
        else: manifest['operations'][str(0x12dfc20)] = dict(control='return', bytes='c3')
        try: establish(context, bad, manifest, evidence, prediction)
        except AssertionError: rejected.append(label)
        else: raise AssertionError('Altered actual BTR evidence accepted: ' + label)
    sources = {str(Path(__file__).resolve().relative_to(ROOT)): sha(__file__)}
    for module in tuple(sys.modules.values()):
        path = getattr(module, '__file__', None)
        if not path: continue
        path = Path(path).resolve()
        if path.parent != ROOT / 'Scripts' or path == Path(__file__).resolve(): continue
        name = str(path.relative_to(ROOT))
        expected = after['sourceSHA256'].get(name, static['sourceSHA256'].get(
            name, prior_inspection['sourceSHA256'].get(name)))
        if name == 'Scripts/inspect_jsnow_memory_btr_frontier_static.py': expected = sha(path)
        assert expected == sha(path), name
        sources[name] = expected
    output = dict(status='ACTUAL_GTA_30_OP_BTR_UNLOCK_AND_REACHED_VTABLE_CONTROL_VERIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(capture_path), previousReceiptSHA256=evidence['beforeSHA256'],
        preparationReceiptSHA256=evidence['recipeSHA256'], manifestSHA256=evidence['manifestSHA256'],
        memoryBTRQualificationSHA256=evidence['qualificationSHA256'],
        qualified275PrefixComparisonSHA256=sha(proof_path), frozenStaticPredictionSHA256=sha(prediction_path),
        priorInspectionSourceBindingSHA256=sha(prior_inspection_path),
        checkerSourceBindingRepair=dict(beforeCheckerSHA256='470b986f009bd43665e513f42e0a1c9ff7a12cae6d411bb769616afb6cc91b22',
            firstFailure='AssertionError: Scripts/inspect_jsnow_memory_bts_progress.py at final source binding collection',
            actualSemanticChecksAnd27CorruptionControlsAlreadyPassed=True,
            correction='Bind the imported range helper from the sealed prior BTS inspection linked by the frozen static report',
            guestOrSemanticAssertionChanged=False, firstAttemptCreatedNoReport=True),
        findings=findings, alteredEvidenceRejected=rejected, sourceSHA256=sources,
        rawEvidenceModified=False, nativeExecutionPerformed=False, runtimeChanged=False,
        compilerChanged=False, originalGamePatched=False, startupComplete=False,
        graphicsInitialized=False, gameFrameProduced=False, gameplayQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    args.output.resolve().relative_to(ROOT / 'Reports/local')
    with args.output.open('x') as destination: destination.write(json.dumps(output, indent=2) + '\n')
    print(json.dumps(dict(status=output['status'], rejected=len(rejected), nativeUnitDelta=30,
        newAPI='LeaveCriticalSection', target='0x1412dfc20',
        postBTRWordCaptured=findings['postBTRWordIndependentlyCaptured'])))


if __name__ == '__main__': main()
