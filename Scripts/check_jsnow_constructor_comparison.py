#!/usr/bin/env python3
"""Qualify observation-only comparison with explicitly synthetic batch data."""
import argparse
import copy
import json
from pathlib import Path
import sys

from compare_jsnow_constructor_intake import ROOT, BASE, compare, load_inputs, sha


def fixture(inputs):
    after = copy.deepcopy(inputs['before'])
    after.update(previousStartupReceiptSHA256=inputs['beforeSHA256'], preparedDispatchUnchanged=True,
        onlyNewEntryRootsAdded=[], harnessUnchanged=False, harnessUnchangedFromPrevious=False,
        harnessSHA256=inputs['expectedHarnessSHA256'],
        constructorIntakePlanSHA256=inputs['planSHA256'],
        constructorIntakeQualificationSHA256=inputs['qualificationSHA256'],
        harnessChange=dict(kind='qualified-post-stop-read-only-constructor-intake',
            previousHarnessSHA256=inputs['before']['harnessSHA256'], planSHA256=inputs['planSHA256'],
            headerSHA256=inputs['headerSHA256'], existing76TerminalReadsPreserved=True,
            insideExistingFullCPUResultSnapshotCheck=True))
    result = after['result']
    result.update(constructorIntakeCPUResultAndSnapshotUnchanged=True,
        constructorIntakePlanSHA256=inputs['planSHA256'],
        constructorIntakeAtStop=dict(requestCount=116, requestedBytes=475136, windows=[
            dict(requestAdmitted=True, window=dict(address=r['address'], bytes=r['bytes'],
                readable=False, hex='')) for r in inputs['plan']['captureRequests']]))
    return after


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    args.output.resolve().relative_to(ROOT / 'Reports/local')
    assert not args.output.exists()
    inputs = load_inputs()
    after, source = fixture(inputs), inputs['expectedHarness']
    positive = compare(inputs, after, source)
    assert positive['constructorReads']['deniedRequestIndices'] == list(range(116))
    mutations = {
        'wrongEarlierAPI': lambda x: x['result']['apiTrace'][0].update(raxAfter='0x0'),
        'wrongLaterAPI': lambda x: x['result']['apiTrace'][279].update(raxAfter='0x80'),
        'wrongOpaqueDecode': lambda x: x['result']['apiTrace'][277]['arguments'].__setitem__(0, '0x0'),
        'wrongOpaqueEncode': lambda x: x['result']['apiTrace'][280].update(raxAfter='0x0'),
        'wrongCarriedEncode': lambda x: x['result']['apiTrace'][281].update(raxBefore='0x0'),
        'wrongPlanHash': lambda x: x.update(constructorIntakePlanSHA256='0' * 64),
        'wrongHelperHash': lambda x: x['harnessChange'].update(headerSHA256='0' * 64),
        'oldCapturesDropped': lambda x: x['harnessChange'].update(existing76TerminalReadsPreserved=False),
        'preparedDispatchChanged': lambda x: x.update(preparedDispatchUnchanged=False),
        'extraRoot': lambda x: x['onlyNewEntryRootsAdded'].append(dict(rva=1)),
        'runtimeChanged': lambda x: x.update(runtimeCSourcesUnchanged=False),
        'compilerChanged': lambda x: x.update(compilerUnchanged=False),
        'checkpoint': lambda x: x.update(guestCheckpointRestored=True),
        'skip': lambda x: x.update(originalGuestInstructionsSkipped=1),
        'patched': lambda x: x.update(originalGamePatched=True),
        'ceiling': lambda x: x.update(instructionCeiling=18000000001),
        'phoneClaim': lambda x: x.update(phoneUsed=True),
        'sameHarnessClaim': lambda x: x.update(harnessUnchanged=True),
        'wrongFinalRegister': lambda x: x['result']['sliceSamples'][-1]['registers'].__setitem__(0, '0x0'),
        'wrongFinalFlags': lambda x: x['result']['sliceSamples'][-1].update(flags=0),
        'wrongFinalClock': lambda x: x['result']['finalCodeObservation']['stackMemory'].update(hex='00' * x['result']['finalCodeObservation']['stackMemory']['bytes']),
        'wrongNativeUnits': lambda x: x['result'].update(nativeInstructions=14501974167),
        'wrongNextTarget': lambda x: x['result'].update(stopTarget='0x14194df94'),
        'changedPriorDescriptor': lambda x: x['result']['terminalImageObservation']['windows'][4]['window'].update(hex='00' * 1024),
        'changedVMProtection': lambda x: x['result']['virtualMemoryAtStop']['observedAllocations'][6]['queries'][1].update(protection=4),
        'missingRequest': lambda x: x['result']['constructorIntakeAtStop']['windows'].pop(),
        'wrongReadCount': lambda x: x['result']['constructorIntakeAtStop'].update(requestCount=115),
        'wrongReadBudget': lambda x: x['result']['constructorIntakeAtStop'].update(requestedBytes=475137),
        'wrongReadAddress': lambda x: x['result']['constructorIntakeAtStop']['windows'][0]['window'].update(address='0x0'),
        'wrongReadLength': lambda x: x['result']['constructorIntakeAtStop']['windows'][0]['window'].update(bytes=4095),
        'denialInventsBytes': lambda x: x['result']['constructorIntakeAtStop']['windows'][0]['window'].update(hex='00'),
        'readableWithoutBytes': lambda x: x['result']['constructorIntakeAtStop']['windows'][0]['window'].update(readable=True),
        'stateMutation': lambda x: x['result'].update(constructorIntakeCPUResultAndSnapshotUnchanged=False),
    }
    rejected = []
    for label, mutate in mutations.items():
        bad = copy.deepcopy(after)
        mutate(bad)
        try:
            compare(inputs, bad, source)
        except AssertionError:
            rejected.append(label)
        else:
            raise AssertionError('Altered comparison fixture accepted: ' + label)
    for label, bad_source in (
        ('droppedGuestStateCheck', source.replace('if(!observer->cpu)return 14;', '/* removed */')),
        ('wrongReadOnlyHelper', source.replace('jn_constructor_intake_print(', 'wrong_capture('))):
        try:
            compare(inputs, after, bad_source)
        except AssertionError:
            rejected.append(label)
        else:
            raise AssertionError('Altered host accepted: ' + label)
    # A readable synthetic page, with every already-observed overlap copied
    # exactly, tests success admission. This is NOT newly captured game data.
    mixed = copy.deepcopy(after)
    window = mixed['result']['constructorIntakeAtStop']['windows'][0]['window']
    raw, start = bytearray([0x5a] * 4096), int(window['address'], 16)
    for observed in mixed['result']['terminalImageObservation']['windows']:
        other = observed['window']
        if not observed['requestAdmitted'] or not other['readable']:
            continue
        other_start, data = int(other['address'], 16), bytes.fromhex(other['hex'])
        lo, hi = max(start, other_start), min(start + 4096, other_start + len(data))
        if lo < hi:
            raw[lo - start:hi - start] = data[lo - other_start:hi - other_start]
    window.update(readable=True, hex=raw.hex())
    assert compare(inputs, mixed, source)['constructorReads']['readableRequests'] == 1
    bad = copy.deepcopy(mixed)
    cell = bad['result']['constructorIntakeAtStop']['windows'][0]['window']
    data = bytearray.fromhex(cell['hex'])
    offset = 0x1419b0ee8 - start
    assert 0 <= offset < len(data)
    data[offset] ^= 1
    cell['hex'] = data.hex()
    try:
        compare(inputs, bad, source)
    except AssertionError:
        rejected.append('conflictingReadOverlap')
    else:
        raise AssertionError('Conflicting overlap admitted')
    names = {str(Path(__file__).resolve().relative_to(ROOT)), 'Tests/PreparedConstructorIntake.h'}
    for module in tuple(sys.modules.values()):
        path = getattr(module, '__file__', None)
        if path and Path(path).resolve().parent == ROOT / 'Scripts':
            names.add(str(Path(path).resolve().relative_to(ROOT)))
    report = dict(status='OBSERVATION_ONLY_CONSTRUCTOR_CAPTURE_COMPARISON_QUALIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=inputs['beforeSHA256'], planSHA256=inputs['planSHA256'],
        helperQualificationSHA256=inputs['qualificationSHA256'],
        expectedDerivedHarnessSHA256=inputs['expectedHarnessSHA256'],
        positiveComparison=positive, syntheticBatchCases=2, alteredEvidenceRejected=rejected,
        sourceSHA256={n: sha(ROOT / n) for n in sorted(names)},
        syntheticBatchBytesAreNotOriginalGameCapture=True, nativeExecutionPerformed=False,
        runtimeChanged=False, compilerChanged=False, phoneUsed=False, gameFrameProduced=False)
    with args.output.open('x') as dest:
        dest.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], rejected=len(rejected), syntheticBatchCases=2)))


if __name__ == '__main__':
    main()
