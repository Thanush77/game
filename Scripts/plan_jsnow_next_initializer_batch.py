#!/usr/bin/env python3
"""Read saved original startup evidence; write a bounded next-64 acquisition plan.

No decoder/compiler, guest execution, code admission, API implementation or
phone operation. Static successors do not establish that a branch will execute.
"""
from collections import deque
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
IMAGE = 0x140000000
CAPTURE = BASE / 'gta-initializer-decision-startup-v1'
PRIOR = BASE / 'gta-initializer-dependencies-startup-v1'
PREPARED = BASE / 'gta-initializer-code-v1'
OUT = BASE / 'initializer-next64-coverage-v1'
FIRST_SLOT, COUNT = 0x1419b4758, 64
SHARED_HANDOFF = 0x17f80e0


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def observations(value, pointer=''):
    if isinstance(value, dict):
        if value.get('readable') and 'address' in value and 'hex' in value:
            yield int(value['address'], 16), bytes.fromhex(value['hex']), pointer
        for key, child in value.items():
            yield from observations(child, pointer + '/' + key)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from observations(child, pointer + '/' + str(index))


def main():
    raw, prior = read(CAPTURE / 'reentry.stdout'), read(PRIOR / 'reentry.stdout')
    capture_receipt = read(CAPTURE / 'receipt.json')
    assert capture_receipt['result'] == raw and read(PRIOR / 'receipt.json')['result'] == prior
    assert raw['resumeAddress'] == prior['resumeAddress'] == '0x140d9f92c'
    assert raw['postStopCodeBandCPUResultAndSnapshotUnchanged']
    manifest_path = PREPARED / 'prepared/manifest.json'
    manifest = read(manifest_path)
    assert sha(manifest_path) == read(PREPARED / 'receipt.json')['manifestSHA256']
    assert manifest['inputSHA256'] == capture_receipt['gameSHA256']
    ops = {int(at): operation for at, operation in manifest['operations'].items()}
    unsupported = {entry['rva'] for entry in manifest['unsupportedInstructions']}
    current_spans, prior_spans = list(observations(raw)), list(observations(prior))

    def observation(at, length, spans):
        return next(((data[at - first:at - first + length], pointer)
                     for first, data, pointer in spans
                     if first <= at and at + length <= first + len(data)), None)

    def source(at, length):
        found = observation(at, length, current_spans)
        if found is None:
            return dict(address=hex(at), bytes=length, captured=False)
        data, pointer = found
        earlier = observation(at, length, prior_spans)
        # Repeated captures are reported separately from paired reads in one run.
        return dict(address=hex(at), bytes=length, captured=True,
                    captureJSONPointer=pointer, sha256=hashlib.sha256(data).hexdigest(),
                    sameRunPairedRead=pointer.startswith('/postStopCodeBand/'),
                    matchingPriorSameStopCapture=earlier is not None and earlier[0] == data,
                    priorJSONPointer=None if earlier is None else earlier[1])

    final = raw['sliceSamples'][-1]
    rsp = int(final['registers'][4], 16)
    stack_first = int(final['stackMemory']['address'], 16)
    stack = bytes.fromhex(final['stackMemory']['hex'])
    word = lambda at: struct.unpack_from('<Q', stack, at - stack_first)[0]
    assert word(rsp) == 0x140d9d625 and word(rsp + 48) == 0x141956ccc
    assert word(rsp + 40) == FIRST_SLOT - 8
    assert ops[0xd9d5f8]['control'] == 'push' and ops[0xd9d5fa]['bytes'] == '4883ec20'
    assert ops[0x1956cc7]['callTarget'] == 0xd9d5f8
    assert ops[0x1804ff8]['bytes'] == '483bdf'
    assert int(final['registers'][7], 16) == 0x1419c0ac8
    table, table_pointer = observation(FIRST_SLOT - 8, (COUNT + 1) * 8, current_spans)
    assert struct.unpack_from('<Q', table)[0] == 0x141956cbc
    rows, all_frontiers = [], {}
    for index in range(COUNT):
        slot = FIRST_SLOT + index * 8
        target = struct.unpack_from('<Q', table, (index + 1) * 8)[0]
        root = target - IMAGE
        pending, previous = deque([root]), {root: None}
        visited, frontiers, indirect, handoffs = set(), [], [], []
        while pending:
            at = pending.popleft()
            if at in visited:
                continue
            visited.add(at)
            assert len(visited) <= 10000, 'Bounded static closure only'
            if at == SHARED_HANDOFF:
                handoffs.append(hex(at + IMAGE)); continue
            operation = ops.get(at)
            if operation is None or at in unsupported or operation.get('codeWindowRequired') or operation.get('codeWindowBoundary'):
                kind = ('missing-live-code' if operation is None or operation.get('codeWindowRequired')
                        or operation.get('codeWindowBoundary') else 'existing-unsupported-instruction')
                path, cursor = [], at
                while cursor is not None:
                    path.append(cursor); cursor = previous[cursor]
                path.reverse()
                calls = [dict(source=hex(a + IMAGE), target=hex(z + IMAGE))
                         for a, z in zip(path, path[1:]) if ops[a].get('callTarget') == z]
                record = dict(address=hex(at + IMAGE), rva=at, kind=kind, directCallPath=calls,
                              manifestBytes=None if operation is None else operation['bytes'],
                              capturedPrefixEvidence=source(at + IMAGE, 32))
                frontiers.append(record); all_frontiers[at] = record
                continue
            if operation.get('control') in ('indirect-call', 'indirect-jump', 'import-call', 'import-tail-call'):
                indirect.append(dict(address=hex(at + IMAGE), kind=operation['control'])); continue
            for successor in operation.get('successors', []):
                if successor not in previous:
                    previous[successor] = at
                if successor not in visited:
                    pending.append(successor)
        rows.append(dict(indexAfterActiveSlot=index + 1, slot=hex(slot), target=hex(target),
                         manifestEntryBytes=ops[root]['bytes'], preparedGraphNodes=len(visited),
                         sharedPreparedRegistrationHandoffs=handoffs,
                         unresolvedIndirectTransfers=indirect, staticFrontiers=frontiers,
                         dynamicExecutionOrBranchSelectionProven=False))
    missing = sorted(at for at, value in all_frontiers.items() if value['kind'] == 'missing-live-code')
    assert missing == [0x1e60c, 0x35d0c4, 0x49e7d0, 0x49e808]
    assert all(not source(IMAGE + at, 1)['captured'] for at in missing)
    assert all_frontiers[0x17fa4a0]['kind'] == 'existing-unsupported-instruction'
    assert all_frontiers[0x17fa4a0]['manifestBytes'] == '480fc311'
    band = raw['postStopCodeBand']
    assert (band['maximumPages'], band['backPages'], band['copies']) == (32, 8, 2)
    explicit = [entry['rva'] for entry in band['explicitDependencies']]
    assert explicit == [0x4000, 0x14e000]

    def incidental(stop):
        start = max(0, ((stop - IMAGE) & ~4095) - 8 * 4096)
        limit = min(manifest['imageBytes'], start + 32 * 4096)
        return dict(stop=hex(stop), automaticFirst=hex(IMAGE + start),
                    automaticEndExclusive=hex(IMAGE + limit), explicitPages=[hex(IMAGE + x) for x in explicit],
                    coverage=[dict(address=hex(IMAGE + at), requested=start <= at < limit
                        or any(page <= at < page + 4096 for page in explicit)) for at in missing])

    pages = sorted({at & ~4095 for at in missing})
    report = dict(schema='jsnow.next64-original-initializer-acquisition-plan/1',
        status='SAVED_ORIGINAL_NEXT64_STATIC_CLOSURES_AND_EXACT_READ_REQUESTS_PLANNED_NOT_EXECUTED',
        createdUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={str(Path(__file__).relative_to(ROOT)):sha(Path(__file__))},
        evidenceSHA256={str(path.relative_to(ROOT)):sha(path) for path in
            [CAPTURE/'receipt.json', CAPTURE/'reentry.stdout', PRIOR/'receipt.json', PRIOR/'reentry.stdout',
             PREPARED/'receipt.json', manifest_path,
             ROOT/'Tests/PreparedCodeBandObservation.h',
             BASE/'gta-object-reset-startup-v1/sources/Tests/PreparedCodeBandObservation.h']},
        originalExecutableSHA256=manifest['inputSHA256'],
        activeCallChain=dict(initializer=hex(IMAGE + 0xd9f92c), rsp=hex(rsp),
            initializerReturn=dict(stackAddress=hex(rsp), value=hex(word(rsp))),
            constructorSavedRBX=dict(stackAddress=hex(rsp + 40), value=hex(word(rsp + 40))),
            constructorParentReturn=dict(stackAddress=hex(rsp + 48), value=hex(word(rsp + 48))),
            staleBelowRSPValue=dict(stackAddress=hex(rsp - 16), value=hex(word(rsp - 16)),
                                   establishesActiveParent=False),
            initializerLoopEnd=hex(int(final['registers'][7], 16)), endPointerIsNotNextSlot=True),
        tableSlice=dict(first=hex(FIRST_SLOT - 8), bytes=len(table), hex=table.hex(),
                        currentCaptureJSONPointer=table_pointer,
                        evidence=source(FIRST_SLOT - 8, len(table)), entryCountIncludingActive=65),
        closureMethod='Follow prepared static successors; stop at missing code, unsupported instructions and indirect transfers. Existing shared registration17f80e0 remains a handoff, not fully expanded or newly qualified.',
        next64=rows, uniqueFrontiers=list(all_frontiers.values()),
        movnti=dict(address=hex(IMAGE + 0x17fa4a0), bytes='480fc311',
            kind='Existing unsupported MOVNTI, not a missing-code placeholder',
            evidence=source(IMAGE + 0x17fa4a0, 32),
            actuallyReached=False, implementationProposed=False),
        pairedReadRequests=[dict(rva=page, address=hex(IMAGE + page), bytes=4096, copies=2,
            originalDirectFrontiers=[hex(IMAGE + at) for at in missing if at & ~4095 == page]) for page in pages],
        maximumAdditionalRequests=6, maximumAdditionalRequestedBytes=24576,
        currentSavedStopIncidentalPlan=incidental(IMAGE + 0xd9f92c),
        conditionalNextStopIncidentalPlan=incidental(IMAGE + 0x1e60c),
        activeRunResultRead=False,
        acquisitionRules=['Use the actual completed stop before deciding which existing automatic pages can be reused.',
            'Pair exact checked image reads; preserve denied reads, result, CPU, snapshot and internal quota.',
            'Decode only complete captured instructions; follow direct dependencies within existing bounds.',
            'Keep unknown callees, indirect targets, APIs and unsupported instructions explicit; never invent returns.',
            'Do not interpret table order or a static branch as actual execution.'],
        sameRunPairedVsRepeatedCaptureDistinguished=True,
        compilerOrRuntimeChanged=False, originalAssetsModified=False, executionRootsAdded=False,
        nativeExecutionBoundsChanged=False, newOriginalExecution=False, phoneUsed=False,
        gameFrameProduced=False, gameplayQualified=False, fps120Qualified=False,
        phone10PercentQualified=False, fiveHourHeatQualified=False,
        firstSceneLimit='Startup batching cannot supply original live draw state, resource/module/file integration, signed iOS code delivery or original graphics/gameplay evidence.')
    OUT.mkdir(exist_ok=False)
    (OUT/'plan.json').write_text(json.dumps(report, indent=2) + '\n')
    (OUT/Path(__file__).name).write_bytes(Path(__file__).read_bytes())
    print(json.dumps(dict(path=str(OUT/'plan.json'), nextEntries=len(rows), missingCodeFrontiers=len(missing),
                         proposedPages=[hex(IMAGE + p) for p in pages], proposedPairedBytes=24576)))


if __name__ == '__main__':
    main()
