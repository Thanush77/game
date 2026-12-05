#!/usr/bin/env python3
"""Inspect the reached indirect helper without inventing a direct-call edge."""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct
import check_jsnow_constructor_batch_model as core

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    folder = BASE/'gta-next-pool-init-startup-v1'
    receipt = read(folder/'receipt.json'); core.verify_files(folder, receipt)
    assert receipt['status'] == 'ORIGINAL_GTA_NEXT_POOL_INIT_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert receipt['comparison']['all25798PriorAPIRecordsCompared']
    result = receipt['result']; assert result == read(folder/'reentry.stdout')
    assert result['status'] == 10 and result['resumeAddress'] == result['stopTarget'] == '0x141302154'
    assert not result['interpreterInstructions'] and not result['apiTraceTruncated']
    assert not result['observationWallLimitReached']
    assert receipt['originalEntryRestarted'] and not receipt['guestCheckpointRestored']
    assert receipt['originalGuestInstructionsSkipped'] == 0
    final = result['sliceSamples'][-1]
    assert final['instructions'] == result['nativeInstructions'] and final['ip'] == result['resumeAddress']
    stack = final['stackMemory']; assert stack['readable']
    offset = int(final['registers'][4], 16)-int(stack['address'], 16)
    data = bytes.fromhex(stack['hex']); assert len(data) == stack['bytes'] and 0 <= offset <= len(data)-8
    returned = struct.unpack_from('<Q', data, offset)[0]; assert returned == 0x14194ef81
    manifest = read(BASE/'gta-next-pool-init-code-v1/prepared/manifest.json')
    ops = manifest['operations']
    call = ops[str(0x194ef7c)]
    assert call['bytes'] == call['guardExpectedBytes'] == 'e85b5b9bff'
    assert call['callTarget'] == 0x1304adc  # This is NOT the final reached helper.
    jump = ops[str(0x1304aed)]
    assert jump['bytes'] == jump['guardExpectedBytes'] == '4aff24c0'
    assert jump['control'] == 'indirect-jump' and jump['base'] == 0 and jump['index'] == 8 and jump['scale'] == 3
    assert final['registers'][0] == '0x142c52908' and final['registers'][8] == '0x9'
    views = result['terminalImageObservation']['windows'][:2]
    assert all(w['requestAdmitted'] and w['window']['readable'] for w in views)
    assert views[0]['window'] == views[1]['window']
    window = views[0]['window']; assert window['address'] == '0x141302154' and window['bytes'] == 4096
    wrapper = bytes.fromhex(window['hex'])[:23]
    assert wrapper.hex() == '4883ec2833c04885c9740733d2e816f5feff4883c428c3'
    assert 0x1302161+5+struct.unpack_from('<i', wrapper, 14)[0] == 0x12f167c
    assert ops[str(0x1302154)]['codeWindowRequired'] and str(0x12f167c) in ops
    calls = result['apiTrace'][25798:]; assert len(calls) == 590 and all(c['handled'] for c in calls)
    report = dict(status='ACTUAL_ORIGINAL_GTA_INDIRECT_HELPER_BOUNDARY_INSPECTED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(folder/'receipt.json'),
        sourceSHA256={'Scripts/inspect_jsnow_original_boundary_v7.py': sha(__file__)},
        nativeInstructions=result['nativeInstructions'], apiDispatches=result['apiCalls'],
        traceRecords=len(result['apiTrace']), priorAPIRecordsCompared=25798,
        nativeBudgetDelta=receipt['nativeBudgetDelta'], apiDispatchDelta=receipt['apiDispatchDelta'],
        finalStatus=result['status'], finalAddress=result['resumeAddress'], stopTarget=result['stopTarget'],
        finalRegisters=final['registers'], finalFlags=final['flags'], finalStack=stack, stackTopWord=hex(returned),
        caller=dict(rva=0x194ef7c, bytes=call['bytes'], directTargetRVA=call['callTarget']),
        dispatch=dict(rva=0x1304aed, bytes=jump['bytes'], base=final['registers'][0],
            scaledIndex=final['registers'][8], effectiveSlot='0x142c52950',
            slotValueIndependentlyCaptured=False, immediatePredecessorTraceCaptured=False,
            observedStopIsCoverageProvenance=True, fullHandoffOracle=False),
        reachedPreparedOperation=ops[str(0x1302154)], matchedWrapperBytes=wrapper.hex(),
        directHelperCall=dict(rva=0x1302161, targetRVA=0x12f167c, alreadyPrepared=True),
        additionalFunctionCounts=dict(Counter(c['function'] for c in calls)), additionalAPIRecords=calls,
        rankedRequirements=[
            'Prepare the observed 23-byte helper with exact live guards; preserve its real call and null branch.',
            'Independently check the newly observed API signatures and compare them on the next original-entry replay.',
            'Inspect the next actual stop; the paired bytes and changing IP do not establish Windows-equivalent startup.',
            'Complete actual initialization and graphics before packaging a playable GTA title.'],
        originalEntryRestarted=True, guestInstructionsSkipped=0, guestCheckpointRestored=False,
        completeInitialization=False, graphicsInitialized=False, gameFrameProduced=False, phoneUsed=False,
        fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    out = a.output.resolve(); out.relative_to(BASE); assert not out.exists()
    out.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k: report[k] for k in ('status', 'nativeInstructions', 'apiDispatches', 'finalAddress', 'additionalFunctionCounts')}))


if __name__ == '__main__': main()
