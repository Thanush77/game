#!/usr/bin/env python3
"""Preserve a time-bounded original-entry attempt without claiming continuation.

Exact shared JSNOW observations are compared; this is not a Windows oracle,
an instruction-by-instruction trace or qualification of the unvisited setter.
"""
import copy
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha


def compare(previous, current):
    assert current['apiTrace']
    count = len(current['apiTrace'])
    assert count < len(previous['apiTrace'])
    assert current['apiTrace'] == previous['apiTrace'][:count]
    def indexed(raw):
        result = {}
        for sample in raw['sliceSamples']:
            key = (sample['instructions'], sample['apiCalls'])
            assert key not in result and len(sample['registers']) == 16
            result[key] = sample
        return result
    left, right = indexed(previous), indexed(current)
    shared = sorted(left.keys() & right.keys())
    assert shared
    assert all(left[key] == right[key] for key in shared)
    return dict(apiRecordsCompared=count, byteEqualSharedSnapshots=len(shared),
                sharedCheckpoints=[list(key) for key in shared])


def main():
    prior = BASE/'gta-type-factory-startup-v1'
    attempt = BASE/'gta-owner-link-startup-v1'
    output = BASE/'owner-link-wall-bound-prefix-comparison-v1.json'
    assert not output.exists()
    inputs = [prior/'receipt.json', prior/'reentry.stdout', attempt/'receipt.json',
              attempt/'reentry.stdout', attempt/'post-stop-responses.jsonl',
              BASE/'owner-link-qualified-v1/receipt.json',
              BASE/'owner-link-active-host-observation-v1.json']
    report = dict(status='INCOMPLETE', sourceSHA256={str(Path(__file__).relative_to(ROOT)): sha(Path(__file__))},
                  evidenceSHA256={str(p.relative_to(ROOT)): sha(p) for p in inputs},
                  wholeWindowsOracle=False, gameFrameProduced=False, phoneUsed=False,
                  newOwnerSetterReached=False, newContinuationVerified=False,
                  fullPriorAPIComparisonCompleted=False, rawEvidenceModified=False,
                  causalHostBottleneckProved=False)
    try:
        before, receipt = read(prior/'receipt.json'), read(attempt/'receipt.json')
        previous, current = read(prior/'reentry.stdout'), read(attempt/'reentry.stdout')
        assert before['result'] == previous and receipt['result'] == current
        assert before['stage'] == 'complete' and receipt['status'] == 'INCOMPLETE'
        assert receipt['finishedUTC'] and receipt['failure'].startswith('AssertionError:')
        assert receipt['previousStartupReceiptSHA256'] == sha(prior/'receipt.json')
        assert receipt['hostBuildExecuted'] and not receipt['buildReusedNotRerun']
        assert sha(attempt/'owned-startup') == receipt['hostSHA256']
        assert sha(attempt/'reentry.stdout') == receipt['artifactSHA256']['reentry.stdout']
        assert receipt['gameSHA256'] == before['gameSHA256']
        assert current['status'] == 5 and current['observationWallLimitReached']
        assert not current['prefixTargetReached'] and not current['interpreterInstructions']
        assert not current['apiTraceTruncated']
        assert current['nativeInstructions'] < previous['nativeInstructions']
        for key in ('instructionCeiling', 'nativeWallSeconds', 'processDeadlineSeconds', 'targetFollowupInstructions'):
            assert receipt[key] == before[key]
        closure = json.loads((attempt/'post-stop-responses.jsonl').read_text().splitlines()[-1])
        assert closure['postStopReadsClosure'] and closure['closed']
        assert closure['pumpStatus'] == 0 and closure['requests'] == 0
        assert closure['cpuResultAndSnapshotUnchanged'] and not closure['guestExecutionResumed']
        proof = compare(previous, current)
        assert proof['apiRecordsCompared'] == 25 and proof['byteEqualSharedSnapshots'] == 26
        rejected = []
        for kind in ('api-result', 'snapshot-register'):
            changed = copy.deepcopy(current)
            if kind == 'api-result':
                changed['apiTrace'][0]['raxAfter'] = 'altered-control'
            else:
                key = tuple(proof['sharedCheckpoints'][0])
                sample = next(s for s in changed['sliceSamples'] if (s['instructions'], s['apiCalls']) == key)
                sample['registers'][0] = 'altered-control'
            try:
                compare(previous, changed)
            except AssertionError:
                rejected.append(kind)
            else:
                raise AssertionError('changed evidence accepted: '+kind)
        report.update(status='ORIGINAL_ENTRY_WALL_BOUND_PREFIX_ONLY_COMPARED_NO_NEW_CONTINUATION',
                      proof=proof, rejectedControls=rejected,
                      finalBoundary={key: current[key] for key in ('status', 'resumeAddress', 'nativeInstructions', 'apiCalls')},
                      priorHandledRecords=len(previous['apiTrace']),
                      parentElapsedSeconds=receipt['reentryElapsedSeconds'],
                      hostBuildElapsedSeconds=receipt['host-buildElapsedSeconds'],
                      boundedReaderClosedUnchanged=True)
        assert all(sha(ROOT/name) == digest for name, digest in report['evidenceSHA256'].items())
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({key: report[key] for key in ('status', 'proof', 'rejectedControls')}))


if __name__ == '__main__':
    main()
