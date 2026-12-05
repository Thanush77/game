#!/usr/bin/env python3
"""Audit 139 saved known-API calls after the captured scalar-object body.

This data-only dependency of original-scene preparation starts no game, compiler
or device. Historical contracts, source and sealed observations stay unchanged.
"""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
import check_jsnow_empty_format_api_tail as metadata
from audit_jsnow_known_api_tail import check as known_check, model
from jsnow_sqrt_body_startup_prefix import compare as previous_compare
from plan_jsnow_stopped_scalar_object import window_profile, PROFILE_METADATA, PROFILE_SOURCE

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
FIRST, END = 36580, 36719
COUNTS = dict(EnterCriticalSection=22, LeaveCriticalSection=22,
              EncodePointer=38, DecodePointer=38, HeapSize=19)
CYCLE = (('EnterCriticalSection', '0x141809e69'),
         ('DecodePointer', '0x1417f7ffd'), ('DecodePointer', '0x1417f800d'),
         ('HeapSize', '0x141803612'), ('EncodePointer', '0x1417f809b'),
         ('EncodePointer', '0x1417f80a8'), ('LeaveCriticalSection', '0x14180a025'))
AUXILIARY_PAIR = (('EnterCriticalSection', '0x1412df81d'), ('LeaveCriticalSection', '0x1412df8e4'))
OBSERVED_ORDER = CYCLE * 14 + AUXILIARY_PAIR * 3 + CYCLE * 5
STATUS = 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
CAPTURE_SHA256 = '6c28e4c1d59383c5c8db5b0236511cd77f542200e8f7a2b4f6fe24e4d643bfe6'
CANDIDATE_SHA256 = '0618bad6ecf25ee6086bf282dbef476be225839d1b52523d13008508156684ea'
BEFORE_SHA256 = '872ce443fdadcfcef288f767e272a0fd30852f2be3c02c5cde2437d5d3d6ac38'
PRIOR_AUDIT_SHA256 = '3967ff0326eb4de1fd870f05507dc8625fe8623805ea9897d11b4d2c93e58874'


INHERITED = ('offlineCompilerExtension', 'unsignedDiv32Extension', 'packedIntegerFloatSiteExtension',
             'packedDoubleIntegerExtension', 'memoryUnpackExtension', 'signedDivMemory32Extension',
             'capturedPackedIntFloatExtension', 'declaredRetTransferExtension', 'capturedSqrtPSExtension')
CONTINUATIONS = (0x140aa301c, 0x140aa3031)


PROFILE_ROOT = BASE / 'initializer-window-profile-qualified-v1'
PROFILE_SHA256 = 'd35b2e152d053885c2033b582fafac0b3de4c95351b646e4cc30d6b9c5329852'


def context_contract(manifest, parent, profile):
    assert manifest['executionEntryRoots'] == parent['executionEntryRoots']
    assert all(manifest[name] == parent[name] for name in INHERITED)
    assert all(at in parent['returnSites'] for at in CONTINUATIONS)
    assert manifest['returnSites'] == parent['returnSites']
    extension = manifest['declaredRetTransferExtension']
    assert extension['globalReturnSitesUnchanged'] is True
    assert extension['admittedReturnSources'] == [0x140cf50c0]
    assert extension['returnSource'] == 0x140cf50c0 and extension['target'] == 0x1417f80e0
    assert extension['onlyExactSource'] is True
    assert extension['targetGuardOrder'] == 'after-ret-commit-next-dispatch'
    # This is a separately qualified offline compiler profile, not a runtime
    # quota/permission change or a new instruction/API implementation.
    assert manifest['additionalInitializerWindowProfile'] == PROFILE_METADATA
    assert manifest['constructorIntakeStaticProfile'] == dict(parent['constructorIntakeStaticProfile'], maximumWindows=513)
    assert manifest['sourceSHA256'] == dict(parent['sourceSHA256'],
        **{'jsnow/Compiler/PreparePE.py': profile['candidatePreparePESHA256']})
    assert manifest['maximumStaticInstructions'] == parent['maximumStaticInstructions'] == 131072


def context_controls(manifest, parent, profile):
    context_contract(manifest, parent, profile)
    # Shallow descriptor mutations share the large operation map read-only.
    canonical = core.digest(core.encoded({key: manifest[key] for key in
        (*INHERITED, 'returnSites', 'executionEntryRoots', 'additionalInitializerWindowProfile', 'constructorIntakeStaticProfile', 'sourceSHA256', 'maximumStaticInstructions')}))
    rejected = []
    candidates = [
        ('entry-root-catalog', dict(manifest, executionEntryRoots=[])),
        ('missing-ordinary-continuation', dict(manifest, returnSites=[x for x in manifest['returnSites'] if x != CONTINUATIONS[0]])),
        ('extra-ordinary-return-token', dict(manifest, returnSites=sorted(set(manifest['returnSites']) | {0x140000001}))),
    ]
    for name in INHERITED:
        candidates.append(('changed-' + name, dict(manifest, **{name:dict(manifest[name], unqualifiedMutation=True)})))
    candidates += [
        ('unqualified-window-profile', dict(manifest, additionalInitializerWindowProfile={})),
        ('changed-static-cap', dict(manifest, maximumStaticInstructions=131073)),
        ('unqualified-compiler-delta', dict(manifest, sourceSHA256=dict(parent['sourceSHA256']))),
        ('changed-profile-geometry', dict(manifest, constructorIntakeStaticProfile=dict(manifest['constructorIntakeStaticProfile'], maximumWindows=514))),
    ]
    for label, candidate in candidates:
        try:
            context_contract(candidate, parent, profile)
        except (AssertionError, KeyError, ValueError, TypeError):
            rejected.append(label)
        else:
            raise AssertionError('corrupt context descriptor accepted: ' + label)
    assert core.digest(core.encoded({key: manifest[key] for key in
        (*INHERITED, 'returnSites', 'executionEntryRoots', 'additionalInitializerWindowProfile', 'constructorIntakeStaticProfile', 'sourceSHA256', 'maximumStaticInstructions')})) == canonical
    return dict(contextCorruptionControls=rejected, contextControlsPreserveInputDescriptors=True)



def prefix(raw, count):
    return dict(raw, apiTrace=raw['apiTrace'][:count])


def pointer_progression(raw):
    """Retain the observed live allocation and cursor arithmetic, not payloads."""
    trace = raw['apiTrace']
    prior_resize = next(c for c in reversed(trace[:FIRST]) if c['function'] == 'HeapReAlloc' and c['raxAfter'] != '0x0')
    assert prior_resize['call'] == 36527
    assert prior_resize['arguments'] == ['0x600000000010', '0x0', '0x72007160', '0x4000']
    assert prior_resize['raxAfter'] == '0x7200a160'
    prior_end = next(c for c in reversed(trace[:FIRST]) if c['ip'] == CYCLE[5][1] and c['function'] == 'EncodePointer')
    base, cursor = metadata.word(prior_resize['raxAfter']), metadata.word(prior_end['arguments'][0])
    assert cursor == 0x7200d1a0
    index, registrations = FIRST, 0
    while index < END:
        if trace[index]['ip'] == AUXILIARY_PAIR[0][1]:
            index += 2
            continue
        assert metadata.word(trace[index+1]['raxAfter']) == base
        assert metadata.word(trace[index+2]['raxAfter']) == cursor
        assert list(map(metadata.word, trace[index+3]['arguments'][:3])) == [0x600000000010, 0, base]
        assert metadata.word(trace[index+3]['raxAfter']) == 0x4000
        assert metadata.word(trace[index+5]['arguments'][0]) == cursor + 8
        cursor += 8; registrations += 1; index += len(CYCLE)
    assert registrations == 19 and cursor == 0x7200d238 and cursor <= base + 0x4000
    return dict(retainedResizeCall=36527, retainedLiveBase=hex(base), requestedBytes=0x4000,
        initialCursor='0x7200d1a0', finalCursor=hex(cursor), registrations=registrations,
        newAllocationOrResizeObserved=False, copiedPayloadQualified=False)


def validate(raw, manifest):
    trace = raw['apiTrace']
    assert len(trace) == END and raw['apiTraceTruncated'] is False
    assert dict(Counter(call['function'] for call in trace[FIRST:END])) == COUNTS
    # This is the observed saved path, not a prediction of future game calls.
    assert [(c['function'], c['ip']) for c in trace[FIRST:END]] == list(OBSERVED_ORDER)
    proof = known_check(raw, manifest, FIRST, COUNTS)
    assert proof['criticalSectionEventsBalanced']
    assert trace[FIRST - 1]['lastErrorAfterReadable']
    previous_error = trace[FIRST - 1]['lastErrorAfter']
    for call in trace[FIRST:END]:
        metadata.metadata(call, trace, manifest)
        metadata.word(call['raxBefore']); metadata.word(call['raxAfter'])
        for field in ('lastErrorBefore', 'lastErrorAfter'):
            assert type(call[field]) is int and 0 <= call[field] <= 0xffffffff
        assert call['lastErrorBefore'] == previous_error
        previous_error = call['lastErrorAfter']
        assert call['outputBefore'] == call['outputAfter'] == metadata.EMPTY
    return dict(**proof, encodedCursorProgression=pointer_progression(raw), importInstructionTargetsChecked=True,
                actualAllocationAndCriticalSectionHistoryChecked=True,
                auxiliaryLockLifetimeAndThreeBalancedPairsChecked=True,
                observedCallOrderAndSitesChecked=True,
                lastErrorContinuityChecked=True, noOutputPointerArguments=True,
                lockRAXPreservationIsRetainedPolicyNotWindowsReturnValue=True,
                rawEvidenceModified=False)


def records(before, after, manifest):
    assert all(len(raw['apiTrace']) >= END and raw['apiTraceTruncated'] is False
               for raw in (before, after))
    projected = [dict(raw, apiTrace=raw['apiTrace'][:END]) for raw in (before, after)]
    proofs = [validate(raw, manifest) for raw in projected]
    assert proofs[0] == proofs[1]
    _, compare = model(FIRST, COUNTS)
    return dict(**proofs[0], knownRecordComparison=compare(*projected, manifest),
                requiredArgumentsAndResultsCompared=True,
                unusedRegistersAndStackValuesNotAPIInputs=True,
                laterRecordsAudited=False)


def controls(raw, before, manifest):
    trace = raw['apiTrace']
    index = {name: next(n for n in range(FIRST, END) if trace[n]['function'] == name)
             for name in COUNTS}
    enter, leave, encode, decode, heap = [index[name] for name in
        ('EnterCriticalSection', 'LeaveCriticalSection', 'EncodePointer', 'DecodePointer', 'HeapSize')]
    allocation = next(n for n, call in enumerate(trace[:FIRST])
                      if call['function'] == 'HeapReAlloc' and call['raxAfter'] == trace[heap]['arguments'][2])
    critical = next(n for n, call in enumerate(trace[:FIRST])
                    if call['function'].startswith('InitializeCriticalSection') and
                    call['arguments'][0] == trace[enter]['arguments'][0])
    auxiliary = FIRST + 14 * len(CYCLE)
    assert [(c['function'], c['ip']) for c in trace[auxiliary:auxiliary + 6]] == list(AUXILIARY_PAIR * 3)
    auxiliary_history = next(n for n, call in enumerate(trace[:FIRST])
        if call['function'].startswith('InitializeCriticalSection') and
        call['arguments'][0] == trace[auxiliary]['arguments'][0])
    assert int(trace[enter]['raxBefore'], 16) and int(trace[auxiliary]['raxBefore'], 16)
    seed = metadata.word(trace[30]['raxAfter'])
    def encode_value(call, value):
        from compare_jsnow_pointer_encoding import rol17
        call['arguments'][0] = hex(value); call['raxAfter'] = hex(seed ^ rol17(value))
    def decode_value(call, value):
        from compare_jsnow_pointer_encoding import rol17
        call['arguments'][0] = hex(seed ^ rol17(value)); call['raxAfter'] = hex(value)
    cases = [
        ('unhandled', enter, lambda c: c.update(handled=0)),
        ('call-ordinal', enter, lambda c: c.update(call=1)),
        ('wrong-function', enter, lambda c: c.update(function='UnqualifiedNewAPI')),
        ('wrong-IP', enter, lambda c: c.update(ip='0x140000000')),
        ('import-target', enter, lambda c: c.update(target='0x0')),
        ('import-library', enter, lambda c: c.update(library='')),
        ('import-name-source', enter, lambda c: c.update(nameSource='observedGetProcAddress')),
        ('import-lookup', enter, lambda c: c.update(nativeLookupCall=1)),
        ('import-module', enter, lambda c: c.update(nativeModule='0x1')),
        ('enter-unknown-lock', enter, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('leave-unknown-lock', leave, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('lock-VOID-RAX-policy', enter, lambda c: c.update(raxAfter='0x0')),
        ('encode-input', encode, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('encode-result', encode, lambda c: c.update(raxAfter='0x0')),
        ('decode-input', decode, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('decode-result', decode, lambda c: c.update(raxAfter='0x0')),
        ('heap-size-result', heap, lambda c: c.update(raxAfter='0x3001')),
        ('heap-handle', heap, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('heap-flags', heap, lambda c: c['arguments'].__setitem__(1, '0x1')),
        ('heap-unknown-allocation', heap, lambda c: c['arguments'].__setitem__(2, '0x72007161')),
        ('allocation-history-size', allocation, lambda c: c['arguments'].__setitem__(3, '0x4001')),
        ('critical-initialization-history', critical, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('pointer-seed-history', 30, lambda c: c.update(raxAfter='0x0')),
        ('unreadable-error-before', enter, lambda c: c.update(lastErrorBeforeReadable=False)),
        ('unreadable-error-after', enter, lambda c: c.update(lastErrorAfterReadable=False)),
        ('error-before', enter, lambda c: c.update(lastErrorBefore=1)),
        ('error-after', enter, lambda c: c.update(lastErrorAfter=1)),
        ('prior-error-continuity', FIRST - 1, lambda c: c.update(lastErrorAfter=1)),
        ('unexpected-output-before', encode, lambda c: c['outputBefore'].update(bytes=1)),
        ('unexpected-output-after', encode, lambda c: c['outputAfter'].update(bytes=1)),
        ('stack-position', enter, lambda c: c['stackArgumentSlots'][0].update(position=6)),
        ('stack-address', enter, lambda c: c['stackArgumentSlots'][0].update(address='0x70000000')),
        ('stack-unreadable', enter, lambda c: c['stackArgumentSlots'][0].update(readable=False)),
        ('stack-overflow', enter, lambda c: c['stackArgumentSlots'][0].update(overflow=True)),
        ('auxiliary-enter-unknown-lock', auxiliary, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('auxiliary-leave-wrong-known-lock', auxiliary + 1,
            lambda c: c['arguments'].__setitem__(0, trace[enter]['arguments'][0])),
        ('auxiliary-VOID-RAX-policy', auxiliary, lambda c: c.update(raxAfter='0x0')),
        ('auxiliary-initialization-history', auxiliary_history, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('auxiliary-error-unreadable', auxiliary, lambda c: c.update(lastErrorBeforeReadable=False)),
        ('auxiliary-error-after', auxiliary, lambda c: c.update(lastErrorAfter=1)),
        ('auxiliary-unexpected-output', auxiliary, lambda c: c['outputBefore'].update(bytes=1)),
        ('auxiliary-stack-address', auxiliary, lambda c: c['stackArgumentSlots'][0].update(address='0x0')),
        ('coherent-stale-base-decode', decode, lambda c: decode_value(c, 0x72007160)),
        ('coherent-skipped-cursor-decode', decode+1, lambda c: decode_value(c, 0x7200d1a8)),
        ('coherent-skipped-cursor-encode', encode+1, lambda c: encode_value(c, 0x7200d1b0)),
        ('last-live-size', END-4, lambda c: c.update(raxAfter='0x3000')),
    ]
    rejected = []

    def reject(label, bad, candidate=manifest):
        try:
            validate(bad, candidate)
        except (AssertionError, KeyError, ValueError, TypeError):
            rejected.append(label)
        else:
            raise AssertionError('corrupt scalar-object API evidence accepted: ' + label)

    for label, n, mutate in cases:
        bad = dict(raw, apiTrace=list(trace))
        bad['apiTrace'][n] = copy.deepcopy(trace[n])
        mutate(bad['apiTrace'][n])
        reject(label, bad)
    reject('missing-tail-record', dict(raw, apiTrace=trace[:-1]))
    reject('truncated-trace', dict(raw, apiTraceTruncated=True))
    swapped = dict(raw, apiTrace=list(trace))
    assert trace[decode]['function'] == trace[decode+1]['function'] == 'DecodePointer'
    for a, b in ((decode, decode + 1), (decode + 1, decode)):
        swapped['apiTrace'][a] = dict(trace[b], call=a + 1)
    reject('same-function-decode-sites-reordered', swapped)
    for label, a, b in (('auxiliary-leave-before-enter', auxiliary, auxiliary + 1),
                        ('main-and-auxiliary-enter-sites-reordered', FIRST, auxiliary)):
        swapped = dict(raw, apiTrace=list(trace))
        swapped['apiTrace'][a] = dict(trace[b], call=a + 1)
        swapped['apiTrace'][b] = dict(trace[a], call=b + 1)
        reject(label, swapped)
    operation_key = str(int(trace[enter]['ip'], 16) - 0x140000000)
    for field, value in (('allowed', False), ('opcode', 1), ('guardExpectedBytes', '00')):
        candidate = dict(manifest, operations=dict(manifest['operations']))
        candidate['operations'][operation_key] = dict(candidate['operations'][operation_key], **{field: value})
        reject('prepared-' + field, raw, candidate)
    auxiliary_key = str(int(trace[auxiliary]['ip'], 16) - 0x140000000)
    for field, value in (('allowed', False), ('opcode', 1), ('guardExpectedBytes', '00')):
        candidate = dict(manifest, operations=dict(manifest['operations']))
        candidate['operations'][auxiliary_key] = dict(candidate['operations'][auxiliary_key], **{field: value})
        reject('prepared-auxiliary-' + field, raw, candidate)
    slot = str(manifest['operations'][auxiliary_key]['importSlot'])
    candidate = dict(manifest, imports=dict(manifest['imports']))
    candidate['imports'][slot] = dict(candidate['imports'][slot], function=0)
    reject('prepared-auxiliary-import-function', raw, candidate)
    for name in ('HeapSize', 'EncodePointer', 'DecodePointer'):
        key = str(metadata.word(trace[index[name]]['ip'])-0x140000000)
        slot = str(manifest['operations'][key]['importSlot'])
        candidate = dict(manifest, imports=dict(manifest['imports']))
        candidate['imports'][slot] = dict(candidate['imports'][slot], function=0)
        reject('prepared-' + name + '-import-function', raw, candidate)
    retained_rejected = []
    for n in (0, 30, 35, 76, 78, FIRST - 1):
        bad = prefix(raw, FIRST)
        bad['apiTrace'][n] = dict(trace[n], call=0)
        try:
            previous_compare(before, bad, manifest)
        except (AssertionError, KeyError, ValueError, TypeError):
            retained_rejected.append(dict(record=n + 1, corruption='call-ordinal'))
        else:
            raise AssertionError('corrupt retained record accepted: ' + str(n + 1))
    resize_controls = [
        ('heap', lambda c:c['arguments'].__setitem__(0, '0x0')),
        ('flags', lambda c:c['arguments'].__setitem__(1, '0x8')),
        ('old-pointer', lambda c:c['arguments'].__setitem__(2, '0x0')),
        ('required-size', lambda c:c['arguments'].__setitem__(3, '0x4001')),
        ('returned-base', lambda c:c.update(raxAfter='0x7200a170')),
        ('import-target', lambda c:c.update(target='0x0')),
        ('last-error', lambda c:c.update(lastErrorAfter=1)),
    ]
    for label, mutate in resize_controls:
        bad = prefix(raw, FIRST); bad['apiTrace'][allocation] = copy.deepcopy(trace[allocation])
        mutate(bad['apiTrace'][allocation])
        try: previous_compare(before, bad, manifest)
        except (AssertionError, KeyError, ValueError, TypeError):
            retained_rejected.append(dict(record=allocation+1, corruption='retained-resize-' + label))
        else: raise AssertionError('corrupt retained resize accepted: ' + label)
    unused = dict(raw, apiTrace=list(trace))
    required = dict(EnterCriticalSection=1, LeaveCriticalSection=1, EncodePointer=1, DecodePointer=1, HeapSize=3)
    for n in range(FIRST, END):
        call = copy.deepcopy(trace[n])
        unused['apiTrace'][n] = call
        for argument in range(required[call['function']], 4):
            call['arguments'][argument] = '0xdeadbeef12345678'
        call['raxBefore'] = '0x123456789abcdef0'
        if call['function'] in ('EnterCriticalSection', 'LeaveCriticalSection'):
            call['raxAfter'] = call['raxBefore']
        for slot in call['stackArgumentSlots']:
            slot['value'] = '0xffffffffffffffff'
    unused_proof = records(raw, unused, manifest)
    assert unused_proof['knownRecordComparison']['recordsWithRawDifferences'] == END - FIRST
    # A different opaque pointer secret is valid when each encode/decode is
    # consistent with that run's earlier EncodePointer(NULL). These are owned
    # vectors, not replacements for captured outcomes.
    from compare_jsnow_pointer_encoding import rol17
    different_secret = dict(raw, apiTrace=list(trace))
    secret = int(trace[30]['raxAfter'], 16) ^ 0x123456789
    different_secret['apiTrace'][30] = dict(trace[30], raxAfter=hex(secret))
    for n in range(FIRST, END):
        call = trace[n]
        if call['function'] == 'EncodePointer':
            different_secret['apiTrace'][n] = dict(call, raxAfter=hex(secret ^ rol17(int(call['arguments'][0], 16))))
        elif call['function'] == 'DecodePointer':
            changed = dict(call, arguments=list(call['arguments']))
            changed['arguments'][0] = hex(secret ^ rol17(int(call['raxAfter'], 16)))
            different_secret['apiTrace'][n] = changed
    secret_proof = records(raw, different_secret, manifest)
    assert secret_proof['knownRecordComparison']['recordsWithRawDifferences'] == COUNTS['EncodePointer'] + COUNTS['DecodePointer']
    return dict(rejectedControls=rejected, retainedPrefixCorruptionControls=retained_rejected,
                historicalAllocationAndLockCorruptionsRejected=True,
                ownedUnusedArgumentsStackAndVoidRAXAccepted=unused_proof,
                ownedDifferentOpaquePointerSecretAccepted=secret_proof,
                ownedPointerVectorsAreNotCapturedGameOutcomes=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    output = parser.parse_args().output.resolve(); output.relative_to(BASE)
    assert not output.exists(), 'Never overwrite failed or successful evidence'
    capture, prior = BASE/'gta-scalar-object-startup-v2', BASE/'gta-sqrt-body-startup-v1'
    candidate, context = BASE/'gta-observed-scalar-object-code-v1', BASE/'gta-observed-sqrt-body-code-v1'
    prior_audit, profile_path = BASE/'sqrt-body-api-tail-audited-v1.json', PROFILE_ROOT/'receipt.json'
    transfer_root, sqrt_root = BASE/'declared-ret-transfer-qualified-v1', BASE/'packed-sqrt-qualified-v1'
    protected = (capture, prior, candidate, context, PROFILE_ROOT, transfer_root, sqrt_root,
                 BASE/'registry-runtime-v2', BASE/'local-source-v1', BASE/'constructor-complete-profile-design-v1')
    assert all(output != path and path not in output.parents for path in protected)
    sources = ('Scripts/audit_jsnow_scalar_object_api_tail.py', 'Scripts/jsnow_scalar_object_startup_prefix.py',
        'Scripts/check_jsnow_constructor_batch_model.py', 'Scripts/check_jsnow_virtual_range_api_tail.py',
        'Scripts/check_jsnow_empty_format_api_tail.py', 'Scripts/audit_jsnow_known_api_tail.py',
        'Scripts/compare_jsnow_pointer_encoding.py', 'Scripts/jsnow_sqrt_body_startup_prefix.py',
        'Scripts/audit_jsnow_sqrt_body_api_tail.py', 'Scripts/plan_jsnow_stopped_scalar_object.py', PROFILE_SOURCE)
    inputs = [capture/'receipt.json', capture/'reentry.stdout', prior/'receipt.json', prior/'reentry.stdout',
        candidate/'receipt.json', candidate/'prepared/manifest.json', context/'receipt.json',
        context/'prepared/manifest.json', prior_audit, profile_path]
    report = dict(status='INCOMPLETE', firstNewRecord=FIRST+1, retainedPrefixRecords=END,
        records=END-FIRST, functionCounts=COUNTS, captureReceiptSHA256=sha(inputs[0]),
        priorReceiptSHA256=sha(inputs[2]), preparationReceiptSHA256=sha(inputs[4]), manifestSHA256=sha(inputs[5]),
        retainedHistorical154TailAuditSHA256=sha(prior_audit), windowProfileProofSHA256=sha(profile_path),
        sourceSHA256={name:sha(ROOT/name) for name in sources},
        inputSHA256={str(path.relative_to(ROOT)):sha(path) for path in inputs},
        newAPIImplemented=False, genericKnownSetChanged=False, globalHistoricalModelMutated=False,
        actualResizePayloadCaptured=False, copiedPayloadQualified=False, newResizeObserved=False,
        gameRerun=False, gameFrameProduced=False, phoneUsed=False)
    try:
        assert (sha(inputs[0]),sha(inputs[4]),sha(inputs[2]),sha(prior_audit),sha(profile_path)) == (
            CAPTURE_SHA256,CANDIDATE_SHA256,BEFORE_SHA256,PRIOR_AUDIT_SHA256,PROFILE_SHA256)
        current, previous, recipe, parent_receipt = [read(path) for path in (inputs[0],inputs[2],inputs[4],inputs[6])]
        for folder, receipt in ((capture,current),(prior,previous),(candidate,recipe),(context,parent_receipt)):
            core.verify_files(folder,receipt)
        assert current['stage'] == previous['stage'] == 'complete'
        assert current['status'] == previous['status'] == 'BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY'
        assert recipe['status'] == 'CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
        assert current['previousStartupReceiptSHA256'] == sha(inputs[2])
        assert current['preparedReceiptSHA256'] == sha(inputs[4])
        assert Path(current['preparationDirectory']).resolve() == candidate
        assert current['gameSHA256'] == previous['gameSHA256']
        assert recipe['specificCapturedScalarObjectOnly'] and recipe['capturedScalarObjectInstructions'] == 78
        assert recipe['capturedScalarObjectBytes'] == 360 and recipe['runtimeChanged'] is False
        assert recipe['instructionEmittersChanged'] is recipe['emitterScopesChanged'] is False
        assert recipe['existingCompilerSourcesChanged'] and recipe['compilerPreparationProfileChanged'] and recipe['onlyPreparePECompilerSourceChanged']
        assert recipe['executionBoundsChanged'] is False
        assert recipe['ordinaryCallContinuationsAdded'] == current['ordinaryCallContinuationsAdded'] == []
        assert recipe['globalReturnSitesByteIdentical'] is current['globalReturnSitesByteIdentical'] is True
        assert recipe['captureReceiptSHA256'] == sha(inputs[2])
        assert recipe['previousPreparationReceiptSHA256'] == previous['preparedReceiptSHA256'] == sha(inputs[6])
        assert Path(recipe['preparationParentPath']).resolve() == context
        raw, before, manifest, parent = [read(path) for path in (inputs[1],inputs[3],inputs[5],inputs[7])]
        assert current['result'] == raw and previous['result'] == before
        assert current['artifactSHA256']['reentry.stdout'] == sha(inputs[1])
        assert previous['artifactSHA256']['reentry.stdout'] == sha(inputs[3])
        assert current['manifestSHA256'] == recipe['manifestSHA256'] == report['manifestSHA256']
        assert recipe['artifactSHA256']['prepared/manifest.json'] == report['manifestSHA256']
        assert parent_receipt['manifestSHA256'] == previous['manifestSHA256'] == sha(inputs[7])
        assert manifest['inputSHA256'] == current['gameSHA256']
        assert current['localInputBinding'] == previous['localInputBinding']
        assert len(before['apiTrace']) == FIRST and current['additionalBackendRecords'] == raw['apiTrace'][FIRST:]
        assert raw['status'] == 10 and raw['stopAddress'] == raw['resumeAddress'] == raw['stopTarget'] == '0x140bc48a0'
        assert current['apiDispatchDelta'] == raw['apiCalls']-before['apiCalls'] == 139
        assert current['nativeBudgetDelta'] == raw['nativeInstructions']-before['nativeInstructions'] == 13428
        assert raw['nativeInstructions'] == 14504728830 and raw['apiCalls'] == 36722
        assert not raw['interpreterInstructions'] and raw['observationWallLimitReached'] is False
        limits = ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions')
        assert tuple(current[key] for key in limits) == (18000000000,1485,1500,4000000)
        assert all(current[key] == previous[key] for key in limits)
        assert current['compiledRuntimeChanged'] is False
        assert current['compiledRuntimeSourceSHA256'] == previous['compiledRuntimeSourceSHA256']
        runtime = Path(current['actualCompiledSourceRoot']).resolve()
        assert runtime == BASE/'registry-runtime-v2'
        assert all(sha(runtime/name) == value for name,value in current['compiledRuntimeSourceSHA256'].items())
        roots = read(candidate/'execution-entry-roots.json')
        assert roots == manifest['executionEntryRoots'] == parent['executionEntryRoots'] == read(context/'execution-entry-roots.json')
        assert read(candidate/'options.json')['execution_entry_roots'] == roots
        profile = read(profile_path); compiler_tree = window_profile(profile,profile_path,parent)
        assert current['windowProfileProofSHA256'] == recipe['windowProfileProofSHA256'] == sha(profile_path)
        assert Path(current['windowProfileProofPath']).resolve() == Path(recipe['windowProfileProofPath']).resolve() == profile_path
        assert Path(current['compilerTree']).resolve() == Path(recipe['compilerTree']).resolve() == compiler_tree
        context_contract(manifest,parent,profile); report.update(context_controls(manifest,parent,profile))
        assert current['allNineInheritedExtensionsByteIdentical'] and recipe['allNineInheritedExtensionsByteIdentical']
        assert recipe['inheritedExtensionMetadata'] == {name:manifest[name] for name in INHERITED}
        assert manifest['capturedSqrtPSExtension'] == recipe['capturedSqrtPSExtension'] == current['capturedSqrtPSExtension']
        windows, old_windows = read(candidate/'execution-windows.json'), read(context/'execution-windows.json')
        assert len(windows) == 513 and len(old_windows) == 512
        assert [row for row in windows if row['rva'] != 0x6a8048] == old_windows
        assert [row for row in windows if row['rva'] == 0x6a8048] == [dict(rva=0x6a8048,
            hex=''.join(row['bytes'] for row in read(Path(recipe['planningPath'])/'code-provenance.json')['instructions']),
            provenanceSHA256=read(Path(recipe['planningPath'])/'receipt.json')['provenanceSHA256'])]
        assert sum(len(bytes.fromhex(row['hex'])) for row in windows) == 1695901
        assert all(sum(bool(op.get('preparationScopeStop')) for op in value['operations'].values()) == 10 for value in (manifest,parent))
        transfer_path = Path(recipe['declaredReturnQualificationPath']).resolve()
        assert transfer_path == transfer_root/'receipt.json'
        transfer = read(transfer_path);core.verify_files(transfer_root,transfer)
        assert transfer['status'] == 'EXACT_DECLARED_RET_TRANSFER_MATCHES_INTEL_AND_CORE_WITH_SITE_LOCAL_POLICY_NOT_GAMEPLAY'
        extension = manifest['declaredRetTransferExtension']
        assert extension == recipe['declaredRetTransferExtension'] == parent['declaredRetTransferExtension']
        assert sha(transfer_path) == recipe['declaredReturnQualificationSHA256'] == current['declaredReturnQualificationSHA256'] == extension['qualificationSHA256']
        assert extension['sourceSHA256'] == transfer['sourceSHA256'][extension['source']] == sha(ROOT/extension['source'])
        assert current['declaredReturnBinding'] == recipe['declaredReturnBinding']
        sqrt_path = sqrt_root/'receipt.json';sqrt = read(sqrt_path);core.verify_files(sqrt_root,sqrt)
        assert sha(sqrt_path) == recipe['sqrtQualificationSHA256'] == current['sqrtQualificationSHA256'] == manifest['capturedSqrtPSExtension']['qualificationSHA256']
        originals = []
        for item in current['localInputBinding']['files']:
            path = Path(item['localPreparationFile']).resolve();path.relative_to(BASE)
            assert sha(path) == item['sha256'] and path.stat().st_size == item['bytes'];originals.append(path)
        extra = [context/'execution-entry-roots.json',context/'options.json',context/'execution-windows.json',
            candidate/'execution-entry-roots.json',candidate/'options.json',candidate/'execution-windows.json',
            Path(recipe['planningPath'])/'receipt.json',Path(recipe['planningPath'])/'code-provenance.json',transfer_path,sqrt_path,*originals,
            *(runtime/name for name in current['compiledRuntimeSourceSHA256']),
            *(compiler_tree/name for name in profile['candidateTreeSHA256'])]
        report['inputSHA256'].update({str(path.relative_to(ROOT)):sha(path) for path in extra})
        report.update(nineInheritedExtensionsUnchanged=True,qualifiedExtensionCount=9,ordinaryReturnCatalogByteIdentical=True,
            historicalLocalRetPolicyUnchanged=True,unchangedCompiledRuntimeAndExecutionBoundsBound=True,
            offlineWindowProfileQualifiedSeparately=True,offlineWindowProfileIsNotRuntimeAdmission=True,
            onlyQualifiedPreparePECompilerSourceDelta=True,priorWindowsByteIdentical=True,
            originalLocalInputsBoundWithoutFullGameIntegrityClaim=True)
        retained_audit = read(prior_audit);core.verify_files(prior_audit.parent,retained_audit)
        assert retained_audit['status'] == STATUS and retained_audit['records'] == 154
        assert retained_audit['retainedPrefixRecords'] == FIRST
        assert current['retainedAPITailAuditSHA256'] == sha(prior_audit)
        assert retained_audit['captureReceiptSHA256'] == sha(prior/'receipt.json')
        assert all(sha(ROOT/name) == digest for name,digest in retained_audit['inputSHA256'].items())
        canonical = core.digest(core.encoded(raw))
        report['proof'] = validate(raw,manifest)
        report['isolatedSelfComparison'] = records(raw,raw,manifest)
        report['prior36580RecordsCompared'] = previous_compare(before,prefix(raw,FIRST),manifest)
        assert json.loads(json.dumps(report['prior36580RecordsCompared'],allow_nan=False)) == current['comparison']
        report.update(controls(raw,before,manifest))
        assert core.digest(core.encoded(raw)) == canonical
        assert all(sha(ROOT/name) == value for name,value in report['sourceSHA256'].items())
        assert all(sha(ROOT/name) == value for name,value in report['inputSHA256'].items())
        window_profile(profile,profile_path,parent)
        report.update(status=STATUS,rawCanonicalSHA256=canonical,rawEvidenceModified=False,
            historical154TailAuditRetainedThroughCurrentFullComparison=True,wholeWindowsOracle=False,
            inventoryCountsNotAnExpectedGameSequence=True)
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error);raise
    finally:
        output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],records=report['records'],functionCounts=COUNTS,
        rejections=len(report['rejectedControls']),retainedRejections=len(report['retainedPrefixCorruptionControls']))))


if __name__ == '__main__':main()
