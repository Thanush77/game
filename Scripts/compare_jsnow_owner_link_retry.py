#!/usr/bin/env python3
"""Compare a completed sealed-binary retry with the last verified GTA boundary.

This is read-only evidence checking, not a Windows/game oracle. A timed-out
retry cannot be promoted to continuation, and raw differences remain visible.
"""
import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
from compare_jsnow_owner_link_progress import index, difference
from qualify_jsnow_owner_link_snapshot_differences import check as check_snapshots

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    capture, output = args.capture.resolve(), args.output.resolve()
    capture.relative_to(BASE)
    output.relative_to(BASE)
    assert not output.exists()
    previous = BASE/'gta-type-factory-startup-v1'
    original_attempt = BASE/'gta-owner-link-startup-v1'
    inputs = [previous/'receipt.json', previous/'reentry.stdout', capture/'receipt.json',
              capture/'reentry.stdout', original_attempt/'receipt.json',
              BASE/'owner-link-qualified-v1/receipt.json']
    sources = [Path(__file__), ROOT/'Scripts/compare_jsnow_owner_link_progress.py',
               ROOT/'Scripts/qualify_jsnow_owner_link_snapshot_differences.py',
               ROOT/'Scripts/compare_jsnow_nullable_slot_progress.py']
    report = dict(status='INCOMPLETE', sourceSHA256={str(p.relative_to(ROOT)): sha(p) for p in sources},
                  evidenceSHA256={str(p.relative_to(ROOT)): sha(p) for p in inputs},
                  wholeWindowsOracle=False, changedAddressesAloneAreCorrectnessProof=False,
                  rawEvidenceModified=False, gameFrameProduced=False, phoneUsed=False)
    try:
        before, after, sealed = read(previous/'receipt.json'), read(capture/'receipt.json'), read(original_attempt/'receipt.json')
        assert after['stage'] == before['stage'] == 'complete'
        assert after['status'] == 'ORIGINAL_GTA_OWNER_LINK_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
        assert after['comparison']['allPriorAPIRecordsCompared']
        assert after['comparison']['priorAPIRecordsCompared'] == 33105
        assert after['previousStartupReceiptSHA256'] == sha(previous/'receipt.json')
        assert after['buildReusedNotRerun'] and not after['hostBuildExecuted']
        assert after['reusedBuildReceiptSHA256'] == sha(original_attempt/'receipt.json')
        assert after['hostSHA256'] == sealed['hostSHA256'] == sha(original_attempt/'owned-startup')
        assert after['reusedHostPath'] == str(original_attempt/'owned-startup')
        assert after['executedCommands'] == [sealed['commands'][-1]]
        assert before['gameSHA256'] == after['gameSHA256'] == sealed['gameSHA256']
        for name in ('instructionCeiling', 'nativeWallSeconds', 'processDeadlineSeconds', 'targetFollowupInstructions'):
            assert before[name] == after[name] == sealed[name]
        a, b = read(previous/'reentry.stdout'), read(capture/'reentry.stdout')
        assert before['result'] == a and after['result'] == b
        assert a['status'] == 6 and a['resumeAddress'] == '0x1407d30e8' and a['stopTarget'] == '0x1407d575c'
        assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
        left, right = index(a['sliceSamples']), index(b['sliceSamples'])
        common = sorted(left.keys() & right.keys())
        report['commonSnapshotDifferences'] = [dict(checkpoint=list(key), differences=difference(left[key], right[key]))
                                               for key in common if left[key] != right[key]]
        report['commonCheckpoints'] = len(common)
        report['snapshotProof'] = check_snapshots(a, b)
        report['finalBoundaryComparison'] = {name: dict(previous=a[name], current=b[name]) for name in
                                            ('status', 'resumeAddress', 'nativeInstructions', 'apiCalls')}
        report['finalSnapshotDifferences'] = difference(a['sliceSamples'][-1], b['sliceSamples'][-1])
        report['finalSnapshotIsDifferentProgramPoint'] = True
        report['additionalBackendRecords'] = after['additionalBackendRecords']
        report.update(status='SEALED_OWNER_LINK_RETRY_AND_EXACT_SHARED_SNAPSHOT_CLOCK_DIFFERENCES_CHECKED_NOT_GAMEPLAY',
                      nativeBudgetDelta=after['nativeBudgetDelta'], apiDispatchDelta=after['apiDispatchDelta'],
                      all33105PriorAPIRecordsCompared=True,
                      newPerInstructionTraceAvailable=False,
                      newAPITailIndependentlyAudited=False)
        assert all(sha(ROOT/name) == digest for name, digest in report['sourceSHA256'].items())
        assert all(sha(ROOT/name) == digest for name, digest in report['evidenceSHA256'].items())
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k: report[k] for k in ('status', 'commonCheckpoints', 'nativeBudgetDelta', 'apiDispatchDelta')}))


if __name__ == '__main__':
    main()
