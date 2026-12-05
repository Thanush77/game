#!/usr/bin/env python3
"""Compare two sealed original-entry continuations using existing checks.

Use one parameterized evidence reader instead of a new copy for each small
coverage addition. This neither executes guest code nor proves game completion.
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
    parser.add_argument('--before', type=Path, required=True)
    parser.add_argument('--after', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    before_dir, after_dir, output = [p.resolve() for p in (args.before,args.after,args.output)]
    for p in (before_dir,after_dir,output):
        p.relative_to(BASE)
    assert before_dir != after_dir and not output.exists()
    inputs = [p/n for p in (before_dir,after_dir) for n in ('receipt.json','reentry.stdout')]
    sources = [Path(__file__), ROOT/'Scripts/compare_jsnow_owner_link_progress.py',
               ROOT/'Scripts/qualify_jsnow_owner_link_snapshot_differences.py',
               ROOT/'Scripts/compare_jsnow_nullable_slot_progress.py',
               ROOT/'Scripts/check_jsnow_constructor_batch_model.py']
    report = dict(status='INCOMPLETE',
                  sourceSHA256={str(p.relative_to(ROOT)):sha(p) for p in sources},
                  evidenceSHA256={str(p.relative_to(ROOT)):sha(p) for p in inputs},
                  rawEvidenceModified=False, guestExecuted=False, compilerInvoked=False,
                  wholeWindowsOracle=False, newPerInstructionTraceAvailable=False,
                  gameFrameProduced=False, phoneUsed=False)
    try:
        before, after = read(before_dir/'receipt.json'), read(after_dir/'receipt.json')
        for directory, receipt in ((before_dir,before),(after_dir,after)):
            assert receipt['stage']=='complete' and 'OBSERVED_NOT_GAMEPLAY' in receipt['status']
            core.verify_files(directory,receipt)
            assert receipt['originalEntryRestarted'] and not receipt['guestCheckpointRestored']
            assert not receipt['originalGamePatched'] and receipt['liveByteGuardsRequired']
            assert receipt['result']==read(directory/'reentry.stdout')
        assert after['previousStartupReceiptSHA256']==sha(before_dir/'receipt.json')
        for k in ('gameSHA256','compiledRuntimeSourceSHA256','instructionCeiling',
                  'nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions'):
            assert before[k]==after[k], k
        a,b=before['result'],after['result']
        assert not b['interpreterInstructions'] and not b['apiTraceTruncated']
        assert not b['observationWallLimitReached']
        count=len(a['apiTrace'])
        assert after['comparison']['allPriorAPIRecordsCompared']
        assert after['comparison']['priorAPIRecordsCompared']==count
        assert after['nativeBudgetDelta']==b['nativeInstructions']-a['nativeInstructions']>=0
        assert after['apiDispatchDelta']==b['apiCalls']-a['apiCalls']>=0
        assert after['additionalBackendRecords']==b['apiTrace'][count:]
        left,right=index(a['sliceSamples']),index(b['sliceSamples'])
        common=sorted(left.keys() & right.keys())
        report['commonSnapshotDifferences']=[dict(checkpoint=list(k),differences=difference(left[k],right[k]))
                                             for k in common if left[k]!=right[k]]
        # Reuse the exact clock/address rule already qualified independently.
        # Other register, flag, vector, memory-probe or stack changes reject.
        report['snapshotProof']=check_snapshots(a,b)
        report.update(
            status='SEALED_PREPARED_CONTINUATION_AND_EXACT_SHARED_SNAPSHOTS_CHECKED_NOT_GAMEPLAY',
            commonCheckpoints=len(common), priorAPIRecordsCompared=count,
            nativeBudgetDelta=after['nativeBudgetDelta'], apiDispatchDelta=after['apiDispatchDelta'],
            additionalBackendRecords=after['additionalBackendRecords'],
            finalBoundaryComparison={k:dict(previous=a[k],current=b[k]) for k in
                                     ('status','resumeAddress','stopTarget','nativeInstructions','apiCalls')},
            finalSnapshotDifferences=difference(a['sliceSamples'][-1],b['sliceSamples'][-1]),
            finalSnapshotIsDifferentProgramPoint=a['resumeAddress']!=b['resumeAddress'],
            newAPITailIndependentlyAudited=False,
            startupCompletionInferredFromCounters=False)
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        assert all(sha(ROOT/n)==h for n,h in report['evidenceSHA256'].items())
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error)
        raise
    finally:
        output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('status','commonCheckpoints','priorAPIRecordsCompared',
                                         'nativeBudgetDelta','apiDispatchDelta')}))


if __name__=='__main__':
    main()
