#!/usr/bin/env python3
"""Compare saved startup observations without treating changed clocks as game progress."""
import argparse
import json
from pathlib import Path

import check_jsnow_constructor_batch_model as core

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before', type=Path, required=True)
    parser.add_argument('--after', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--required-count', type=int, required=True)
    args = parser.parse_args()
    before_path, after_path = args.before.resolve(), args.after.resolve()
    output = args.output.resolve()
    for path in (before_path, after_path, output):
        path.relative_to(BASE)
    assert not output.exists()
    before, after = read(before_path), read(after_path)
    for path, receipt in ((before_path, before), (after_path, after)):
        assert receipt['stage'] == 'complete' and 'OBSERVED_NOT_GAMEPLAY' in receipt['status']
        core.verify_files(path.parent, receipt)
    assert before['gameSHA256'] == after['gameSHA256']
    assert before['compiledRuntimeSourceSHA256'] == after['compiledRuntimeSourceSHA256']
    left = {sample['instructions']:sample for sample in before['result']['sliceSamples']}
    right = {sample['instructions']:sample for sample in after['result']['sliceSamples']}
    assert len(left) == len(before['result']['sliceSamples'])
    assert len(right) == len(after['result']['sliceSamples'])
    rows = []
    for count in sorted(left.keys() & right.keys()):
        a, b = left[count], right[count]
        registers = [dict(index=index, before=x, after=y)
                     for index, (x, y) in enumerate(zip(a['registers'], b['registers'], strict=True)) if x != y]
        xmm = [index for index, (x, y) in enumerate(zip(a.get('xmm', []), b.get('xmm', []), strict=True)) if x != y]
        # A denied/uncaptured view is not evidence of equal memory contents.
        sa, sb = a.get('stackMemory', {}), b.get('stackMemory', {})
        stack_comparable = bool(sa.get('readable') and sb.get('readable') and
                                sa.get('address') == sb.get('address') and sa.get('bytes') == sb.get('bytes'))
        stack_differences = []
        if stack_comparable:
            stack_differences = [index for index, (x, y) in enumerate(zip(bytes.fromhex(sa['hex']), bytes.fromhex(sb['hex']), strict=True)) if x != y]
        row = dict(instructions=count, sameIP=a['ip'] == b['ip'], sameAPICalls=a['apiCalls'] == b['apiCalls'],
            sameFlags=a['flags'] == b['flags'], registerDifferences=registers, xmmDifferences=xmm,
            xmmCapturedBoth='xmm' in a and 'xmm' in b, stackComparable=stack_comparable,
            changedStackByteOffsets=stack_differences,
            stackEqualityClaimed=stack_comparable and not stack_differences,
            stackDifferencesAutomaticallyExcused=False)
        row['cpuFieldsEqual'] = (row['sameIP'] and row['sameAPICalls'] and row['sameFlags'] and
                                 not registers and not xmm and row['xmmCapturedBoth'])
        rows.append(row)
    required = [row for row in rows if row['instructions'] == args.required_count]
    assert len(required) == 1 and required[0]['cpuFieldsEqual']
    result = dict(status='SAVED_COMMON_STARTUP_CPU_CHECKPOINTS_COMPARED_NOT_GAMEPLAY',
        sourceSHA256={'Scripts/compare_jsnow_startup_checkpoint_states.py':sha(Path(__file__))},
        beforeReceiptSHA256=sha(before_path), afterReceiptSHA256=sha(after_path),
        requiredCPUMatchInstructions=args.required_count, requiredCPUMatch=True, rows=rows,
        commonCheckpoints=len(rows), equalCapturedCPUCheckpoints=sum(row['cpuFieldsEqual'] for row in rows),
        rawEvidenceChanged=False, wholeWindowsOracle=False, transientReturnStateObserved=False,
        constructorOutputEqualityInferredFromChangedIP=False, newGuestRun=False,
        gameFrameProduced=False, phoneUsed=False)
    output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({key:result[key] for key in ('status', 'commonCheckpoints', 'equalCapturedCPUCheckpoints', 'requiredCPUMatch')}))


if __name__ == '__main__':
    main()
