#!/usr/bin/env python3
"""Plan captured code coverage without preparing, decoding or executing code.

All previous captured bytes are mandatory. Cuts inside previously guarded
operations are forbidden. Per-component and global dynamic programs maximize
covered bytes under the unchanged window count/size ceilings. Unknown gaps and
conflicting observations are never filled or selected.
"""
import argparse
from collections import deque
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
IMAGE_BASE = 0x140000000
MAX_WINDOWS, MAX_WINDOW_BYTES, MAX_TOTAL_BYTES = 64, 4096, 262144
NEG = -10**12


def require(value, reason):
    if not value:
        raise ValueError(reason)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def components(ranges):
    merged = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(end, merged[-1][1])
        else:
            merged.append([start, end])
    return merged


def model(sources, guards, width=MAX_WINDOW_BYTES):
    known, owner, required = {}, {}, set()
    overlaps = 0
    for index, source in enumerate(sources):
        data = bytes.fromhex(source['hex'])
        start = source['address']
        require(type(start) is int and start >= 0 and 1 <= len(data) <= width,
                'source-window-range')
        for offset, value in enumerate(data):
            address = start + offset
            if address in known:
                require(known[address] == value, 'captured-byte-conflict:' + hex(address))
                overlaps += 1
            else:
                known[address], owner[address] = value, index
            if source['kind'] == 'prior':
                required.add(address)
    forbidden = set()
    for guard in guards:
        start, end = guard['address'], guard['address'] + guard['length']
        expected = bytes.fromhex(guard['hex'])
        require(guard['length'] == len(expected) and expected, 'prior-guard-length')
        require(all(a in required for a in range(start, end)), 'prior-guard-not-admitted')
        require(bytes(known[a] for a in range(start, end)) == expected, 'prior-guard-byte-conflict')
        forbidden.update(range(start + 1, end))
    groups = components((s['address'], s['address'] + len(bytes.fromhex(s['hex']))) for s in sources)
    return dict(known=known, owner=owner, required=required, forbidden=forbidden,
                groups=groups, overlapBytesCompared=overlaps)


def component_choices(start, end, required, forbidden, width, count_limit):
    """Exact interval DP; skipped bytes must be optional and endpoints valid."""
    length = end - start
    mandatory = [start + i in required for i in range(length)]
    valid = [start + i not in forbidden for i in range(length + 1)]
    require(valid[0] and valid[-1], 'component-edge-inside-prior-guard')
    # Minimum complete-cover count with valid cuts, greedily reaching furthest.
    cursor, full_count = 0, 0
    while cursor < length:
        next_cursor = min(length, cursor + width)
        while next_cursor > cursor and not valid[next_cursor]:
            next_cursor -= 1
        require(next_cursor > cursor, 'prior-guard-exceeds-window-width')
        cursor, full_count = next_cursor, full_count + 1
    previous = [0] * (length + 1)
    for i in range(1, length + 1):
        previous[i] = previous[i - 1] if not mandatory[i - 1] else NEG
    scores, decisions = {0: previous[-1]}, [None]
    for count in range(1, min(count_limit, full_count) + 1):
        current, choice, queue = [NEG] * (length + 1), [-1] * (length + 1), deque()
        for position in range(1, length + 1):
            candidate = position - 1
            if valid[candidate] and previous[candidate] >= 0:
                value = previous[candidate] - candidate
                while queue and queue[-1][1] < value:
                    queue.pop()
                queue.append((candidate, value))
            while queue and queue[0][0] < position - width:
                queue.popleft()
            if not mandatory[position - 1] and current[position - 1] >= 0:
                current[position], choice[position] = current[position - 1], 0
            if valid[position] and queue and position + queue[0][1] > current[position]:
                current[position] = position + queue[0][1]
                choice[position] = queue[0][0] + 1
        scores[count] = current[-1]
        decisions.append(choice)
        previous = current
    alternatives = {}
    for count, score in scores.items():
        if score < 0:
            continue
        position, remaining, intervals = length, count, []
        while remaining:
            selected = decisions[remaining][position]
            require(selected >= 0, 'interval-dp-backtrack')
            if selected == 0:
                position -= 1
            else:
                beginning = selected - 1
                intervals.append([start + beginning, start + position])
                position, remaining = beginning, remaining - 1
        require(not any(mandatory[:position]), 'interval-dp-missing-prefix')
        alternatives[count] = dict(bytes=score, intervals=list(reversed(intervals)))
    return alternatives, full_count


def choose(model_, width=MAX_WINDOW_BYTES, count_limit=MAX_WINDOWS):
    groups, alternatives, full_counts = model_['groups'], [], []
    states = {0: (0, [])}
    for start, end in groups:
        choices, full_count = component_choices(start, end, model_['required'],
                                               model_['forbidden'], width, count_limit)
        alternatives.append(choices)
        full_counts.append(full_count)
        following = {}
        for used, (covered, allocation) in states.items():
            for count, choice in choices.items():
                if used + count > count_limit:
                    continue
                candidate = covered + choice['bytes'], allocation + [count]
                # At equal coverage prefer earlier address groups. This is a
                # reproducible byte-coverage tie break, not a gameplay ranking.
                if used + count not in following or candidate > following[used + count]:
                    following[used + count] = candidate
        states = following
    require(states, 'no-safe-window-allocation')
    used, (covered, allocation) = max(states.items(), key=lambda item: (item[1][0], -item[0]))
    intervals = [interval for choices, count in zip(alternatives, allocation)
                 for interval in choices[count]['intervals']]
    return dict(intervals=intervals, bytes=covered, windows=used, allocation=allocation,
                fullCounts=full_counts,
                minimumMandatoryWindows=sum(min(c) for c in alternatives))


def validate_plan(model_, intervals, guards, width=MAX_WINDOW_BYTES,
                  count_limit=MAX_WINDOWS, byte_limit=MAX_TOTAL_BYTES):
    require(len(intervals) <= count_limit, 'planned-window-count')
    require(sum(end - start for start, end in intervals) <= byte_limit, 'planned-total-byte-limit')
    covered, previous = set(), None
    for start, end in sorted(intervals):
        require(0 < end - start <= width, 'planned-window-size')
        require(previous is None or previous <= start, 'planned-window-overlap')
        require(start not in model_['forbidden'] and end not in model_['forbidden'],
                'planned-cut-inside-prior-instruction')
        require(all(address in model_['known'] for address in range(start, end)), 'planned-invented-gap')
        covered.update(range(start, end))
        previous = end
    require(model_['required'] <= covered, 'planned-prior-bytes-missing')
    for guard in guards:
        require(any(start <= guard['address'] and guard['address'] + guard['length'] <= end
                    for start, end in intervals), 'planned-prior-instruction-split')
    return covered


def qualify(real_sources, real_guards, real_model, result):
    controls = []
    raw = bytes(range(12)).hex()
    owned_sources = [dict(kind='prior', address=4, hex=bytes(range(4, 8)).hex()),
                     dict(kind='capture', address=0, hex=raw[:12]),
                     dict(kind='capture', address=6, hex=raw[12:])]
    owned_guards = [dict(address=4, length=4, hex=bytes(range(4, 8)).hex())]
    owned = model(owned_sources, owned_guards, width=6)
    choice = choose(owned, width=6, count_limit=2)
    validate_plan(owned, choice['intervals'], owned_guards, width=6, count_limit=2)
    require(choice['bytes'] == 10 and sum(choice['fullCounts']) == 3,
            'owned-exact-cut-constrained-optimum')
    # Independent exhaustive interval pairs for this 12-byte fixture.
    brute = 0
    candidates = [(s, e) for s in range(13) for e in range(s + 1, min(12, s + 6) + 1)
                  if s not in owned['forbidden'] and e not in owned['forbidden']]
    for first in candidates:
        for second in candidates:
            if first[1] <= second[0] and any(s <= 4 and 8 <= e for s, e in (first, second)):
                brute = max(brute, first[1] - first[0] + second[1] - second[0])
    require(brute == choice['bytes'], 'owned-independent-exhaustive-optimum')
    controls.append(dict(passed='owned forbidden instruction cut reduces 12-byte/two-window bound to independently enumerated 10-byte optimum'))
    gap_sources = [dict(kind='prior', address=0, hex='01020304'),
                   dict(kind='prior', address=10, hex='05060708')]
    gap_model = model(gap_sources, [], width=6)
    gap_choice = choose(gap_model, width=6, count_limit=2)
    require(gap_choice['bytes'] == 8 and gap_choice['intervals'] == [[0, 4], [10, 14]],
            'owned-no-gap-invention')
    controls.append(dict(passed='owned disconnected known bytes retain unknown gap and both mandatory intervals'))

    def reject(label, call, expected):
        try:
            call()
        except ValueError as error:
            require(expected in str(error), 'negative-control-wrong-rejection:' + label)
            controls.append(dict(rejected=label, reason=str(error)))
        else:
            raise AssertionError('Altered input admitted: ' + label)

    reject('owned unknown gap merged', lambda: validate_plan(gap_model, [[0, 14]], [], width=20), 'invented-gap')
    reject('owned insufficient windows', lambda: choose(gap_model, width=6, count_limit=1), 'no-safe-window')
    reject('owned prior instruction split', lambda: validate_plan(owned, [[0, 6], [6, 12]], owned_guards,
           width=6, count_limit=2), 'cut-inside-prior')
    changed = copy.deepcopy(real_sources)
    old_addresses = real_model['required']
    selected = next(s for s in changed if s['kind'] == 'capture' and s['address'] in old_addresses)
    data = bytearray.fromhex(selected['hex']); data[0] ^= 1; selected['hex'] = data.hex()
    reject('original captured overlap changed', lambda: model(changed, real_guards), 'captured-byte-conflict')
    bad_guard = copy.deepcopy(real_guards)
    data = bytearray.fromhex(bad_guard[0]['hex']); data[0] ^= 1; bad_guard[0]['hex'] = data.hex()
    reject('original prior expected bytes changed', lambda: model(real_sources, bad_guard), 'prior-guard-byte-conflict')
    bad_guard = copy.deepcopy(real_guards); bad_guard[0]['length'] += 1
    reject('original prior guard length changed', lambda: model(real_sources, bad_guard), 'prior-guard-length')
    changed = copy.deepcopy(result['intervals']); changed.pop(0)
    reject('original mandatory interval omitted', lambda: validate_plan(real_model, changed, real_guards), 'prior-bytes-missing')
    changed = copy.deepcopy(result['intervals']); changed.append(changed[0])
    reject('original duplicate interval', lambda: validate_plan(real_model, changed, real_guards), 'window-count')
    changed = copy.deepcopy(result['intervals']); changed[0][1] = changed[0][0] + 4097
    reject('original oversized interval', lambda: validate_plan(real_model, changed, real_guards), 'window-size')
    reject('original total-byte allowance too small', lambda: validate_plan(real_model,
           result['intervals'], real_guards, byte_limit=result['bytes'] - 1), 'total-byte-limit')
    changed = copy.deepcopy(result['intervals'])
    optional = next(i for i, (s, e) in enumerate(changed)
                    if not any(a in old_addresses for a in range(s, e)))
    changed.pop(optional)
    selected_guard = next(g for g in real_guards if g['length'] > 1)
    for index, (start, end) in enumerate(changed):
        if start <= selected_guard['address'] and selected_guard['address'] + selected_guard['length'] <= end:
            cut = selected_guard['address'] + 1
            changed[index:index + 1] = [[start, cut], [cut, end]]
            break
    reject('original split guarded instruction with count still valid', lambda: validate_plan(
           real_model, changed, real_guards), 'cut-inside-prior')
    return controls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve(); output.relative_to(ROOT / 'Reports/local')
    require(not output.exists(), 'fresh-plan-output-required')
    evidence = output.with_name(output.stem + '-evidence')
    evidence.mkdir(mode=0o700, parents=False, exist_ok=False)
    script = Path(__file__).resolve()
    (evidence / script.name).write_bytes(script.read_bytes())
    inputs = {}
    report = dict(status='INCOMPLETE', inputSHA256=inputs, sourceSHA256={str(script.relative_to(ROOT)): sha(script.read_bytes())},
        preparePEInvoked=False, decoderInvoked=False, nativeBuildInvoked=False,
        guestExecuted=False, existingInputsModified=False, executionBoundsChanged=False,
        compilerChanged=False, instructionSemanticsChanged=False, unsupportedISASolved=False,
        firstSceneQualified=False, phoneUsed=False)

    def bind(relative, expected=None):
        path = ROOT / relative
        require(path.is_file() and not path.is_symlink(), 'regular-input-required:' + relative)
        value = sha(path.read_bytes())
        require(expected is None or value == expected, 'input-hash:' + relative)
        inputs[relative] = value
        return read(path)

    try:
        prefix = str((BASE / 'gta-pool-flag-code-v1').relative_to(ROOT))
        capture_path = str((BASE / 'gta-vm-profile-startup-v2/receipt.json').relative_to(ROOT))
        parent = bind(prefix + '/receipt.json')
        manifest = bind(prefix + '/prepared/manifest.json', parent['manifestSHA256'])
        windows = bind(prefix + '/execution-windows.json', parent['artifactSHA256']['execution-windows.json'])
        roots = bind(prefix + '/execution-entry-roots.json', parent['artifactSHA256']['execution-entry-roots.json'])
        capture = bind(capture_path, parent['captureReceiptSHA256'])
        require(len(windows) == 64 and sum(len(bytes.fromhex(w['hex'])) for w in windows) == 70100,
                'qualified-64-window-70100-byte-parent')
        require(manifest['preparedInstructionGuardVersion'] == 2 and manifest['executionWindowByteLimit'] == 70100,
                'qualified-prior-window-policy')
        views = capture['result']['terminalImageObservation']
        require(views['cpuResultAndSnapshotUnchanged'] is True and len(views['windows']) == 76,
                'qualified-terminal-observation')
        sources = []
        for index, (window, meta) in enumerate(zip(windows, manifest['executionCodeWindows'], strict=True)):
            data = bytes.fromhex(window['hex'])
            require(meta == dict(rva=window['rva'], bytes=len(data), sha256=sha(data),
                                 provenanceSHA256=window['provenanceSHA256']), 'prior-manifest-window-identity')
            sources.append(dict(kind='prior', index=index, address=IMAGE_BASE + window['rva'],
                hex=window['hex'], sourceInput=prefix + '/execution-windows.json',
                originalProvenanceSHA256=window['provenanceSHA256'], sourceRowSHA256=sha(canonical(window))))
        for index, view in enumerate(views['windows'][12:], 12):
            window = view['window']
            require(view['requestAdmitted'] is True and window['readable'] is True
                    and window['bytes'] == len(bytes.fromhex(window['hex'])) == 4096,
                    'readable-admitted-4096-byte-capture')
            sources.append(dict(kind='capture', index=index, address=int(window['address'], 0),
                hex=window['hex'], sourceInput=capture_path, sourceRowSHA256=sha(canonical(view))))
        guards = [dict(address=IMAGE_BASE + int(rva), length=operation['length'],
                       hex=operation['guardExpectedBytes'],
                       oldOperationSHA256=sha(canonical(operation)))
                  for rva, operation in manifest['operations'].items() if 'guardExpectedBytes' in operation]
        state = model(sources, guards)
        result = choose(state)
        covered = validate_plan(state, result['intervals'], guards)
        require(len(covered) == result['bytes'] and len(state['required']) == 70100,
                'planned-coverage-count')
        for root in roots:
            require(IMAGE_BASE + root['rva'] in covered, 'prior-entry-root-uncovered')
        report['controls'] = qualify(sources, guards, state, result)
        proposed, provenance = [], []
        for start, end in result['intervals']:
            data = bytes(state['known'][address] for address in range(start, end))
            segments, cursor = [], start
            while cursor < end:
                owner = state['owner'][cursor]
                stop = cursor + 1
                while stop < end and state['owner'][stop] == owner:
                    stop += 1
                source = sources[owner]
                segments.append(dict(address=hex(cursor), bytes=stop - cursor,
                    sourceKind=source['kind'], sourceIndex=source['index'],
                    sourceOffset=cursor - source['address'], sourceInput=source['sourceInput'],
                    sourceInputSHA256=inputs[source['sourceInput']], sourceRowSHA256=source['sourceRowSHA256'],
                    originalProvenanceSHA256=source.get('originalProvenanceSHA256')))
                cursor = stop
            facts = dict(address=hex(start), bytes=len(data), sha256=sha(data), segments=segments)
            proof = sha(canonical(facts))
            proposed.append(dict(rva=start - IMAGE_BASE, hex=data.hex(), provenanceSHA256=proof))
            provenance.append(dict(provenanceSHA256=proof, **facts))
        groups = []
        for (start, end), count, full_count in zip(state['groups'], result['allocation'], result['fullCounts']):
            kept = sum(max(0, min(e, end) - max(s, start)) for s, e in result['intervals'])
            old = sum(address in state['required'] for address in range(start, end))
            groups.append(dict(address=hex(start), endExclusive=hex(end), capturedUnionBytes=end - start,
                priorBytes=old, selectedWindows=count, selectedBytes=kept,
                addedBytes=kept - old, omittedBytes=end - start - kept,
                completeCoverageWindowsWithInstructionCuts=full_count))
        report.update(status='CAPTURED_COVERAGE_SUBSET_PLANNED_PRIOR_GUARDS_INTACT_NOT_PREPARED_OR_EXECUTED',
            constraints=dict(maxWindows=MAX_WINDOWS, maxWindowBytes=MAX_WINDOW_BYTES, maxTotalBytes=MAX_TOTAL_BYTES,
                priorRequestedPreparationByteLimit=70100, existingBoundsModified=False,
                candidateBytesWithinExistingCeiling=True, candidateNeedsExplicitPreparationRequest=True),
            captureReceipt=capture_path, previousPreparation=prefix,
            previousOperationsSHA256=sha(canonical(manifest['operations'])),
            priorGuardedOperations=len(guards), priorGuardExpectedBytesUnchanged=True,
            everyPriorGuardContainedInOnePlannedWindow=True, priorEntryRootsUnchanged=True,
            priorCodeVersionsPreserved=True, allOverlapsAgree=True,
            overlapBytesCompared=state['overlapBytesCompared'], conflictingBytes=0,
            completeUnionBytes=len(state['known']), completeUnionComponents=len(state['groups']),
            completeUnionMinimumWindowsIgnoringInstructionCuts=sum((e - s + 4095) // 4096 for s, e in state['groups']),
            completeUnionWindowsWithInstructionCuts=sum(result['fullCounts']),
            minimumWindowsForPriorBytesWithCapturedBridges=result['minimumMandatoryWindows'],
            priorBytes=70100, plannedWindows=len(proposed), plannedBytes=len(covered),
            safelyAddedCapturedBytes=len(covered) - 70100, omittedCapturedUnionBytes=len(state['known']) - len(covered),
            optimization='Exact byte-position DP with mandatory prior bytes and forbidden prior-instruction cuts, then exact 64-window allocation; equal-byte ties prefer earlier address groups',
            groups=groups, executionWindows=proposed, intervalProvenance=provenance)
        for path, expected in inputs.items():
            require(sha((ROOT / path).read_bytes()) == expected, 'input-changed-during-plan:' + path)
        report['sourceSnapshotSHA256'] = sha((evidence / script.name).read_bytes())
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('status', 'plannedWindows', 'plannedBytes',
        'safelyAddedCapturedBytes', 'completeUnionBytes', 'completeUnionMinimumWindowsIgnoringInstructionCuts',
        'completeUnionWindowsWithInstructionCuts', 'priorGuardedOperations')}))


if __name__ == '__main__':
    main()
