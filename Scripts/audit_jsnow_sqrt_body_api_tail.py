#!/usr/bin/env python3
"""Audit 154 saved calls and one observable moving heap resize after SQRTPS.

This data-only dependency of original-scene preparation starts no game, compiler
or device. Historical contracts, source and sealed observations stay unchanged.
"""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import sys
import types

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
import check_jsnow_empty_format_api_tail as metadata
import check_jsnow_virtual_range_api_tail as retained
from compare_jsnow_pointer_encoding import rol17
from jsnow_cross_window_body_startup_prefix import compare as previous_compare

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
FIRST, END = 36426, 36580
COUNTS = dict(EnterCriticalSection=26, LeaveCriticalSection=26,
              EncodePointer=41, DecodePointer=40, HeapSize=20, HeapReAlloc=1)
CYCLE = (('EnterCriticalSection', '0x141809e69'),
         ('DecodePointer', '0x1417f7ffd'), ('DecodePointer', '0x1417f800d'),
         ('HeapSize', '0x141803612'), ('EncodePointer', '0x1417f809b'),
         ('EncodePointer', '0x1417f80a8'), ('LeaveCriticalSection', '0x14180a025'))
AUXILIARY_PAIR = (('EnterCriticalSection', '0x1412df81d'), ('LeaveCriticalSection', '0x1412df8e4'))
GROW = CYCLE[:4] + (('HeapReAlloc', '0x1418054cd'), ('EncodePointer', '0x1417f808b')) + CYCLE[4:]
OBSERVED_ORDER = AUXILIARY_PAIR * 3 + CYCLE * 9 + AUXILIARY_PAIR * 3 + CYCLE * 3 + GROW + CYCLE * 7
STATUS = 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
CAPTURE_SHA256 = '872ce443fdadcfcef288f767e272a0fd30852f2be3c02c5cde2437d5d3d6ac38'
CANDIDATE_SHA256 = 'ebda7f376647e94c1e3220bb03bdbac06dc2c8be20cc847d9cbcb518dba13b30'
BEFORE_SHA256 = '4b66a7b1610443b65dbe9afd5cb1a66a34c21ff9c64cddbd4b6be3a58ca565eb'
PRIOR_AUDIT_SHA256 = 'ec4caa97a223cadd3ac2839838916449ceaa6a1fafd0c0ed25f113c10c30afa3'
RESIZE_PROOF_SHA256 = '4f6fc3ff9e5c9a4980022873fd9169420738173a5363b5854d38898f98f98206'
SQRT_PROOF_SHA256 = '485947fb1c18076da34c1048003498c8b6d63ae3623de02d0605290e16c13b22'
SQRT_ROOT = BASE / 'packed-sqrt-qualified-v1'
SQRT_SOURCE = 'Scripts/jsnow_packed_sqrt.py'

# Reuse the retained known contracts in private globals. HeapReAlloc is checked
# independently below; neither the generic KNOWN set nor historical modules
# gain an unqualified API. Its fourth register argument is a required input.
ENV = dict(retained.__dict__, FIRST=FIRST, COUNT=END-FIRST, EXPECTED=COUNTS,
           REQUIRED={**retained.REQUIRED, 'HeapReAlloc': 4})
_validate = types.FunctionType(retained.validate.__code__, ENV)
ENV['validate'] = _validate
_records = types.FunctionType(retained.records.__code__, ENV)


INHERITED = ('offlineCompilerExtension', 'unsignedDiv32Extension', 'packedIntegerFloatSiteExtension',
             'packedDoubleIntegerExtension', 'memoryUnpackExtension', 'signedDivMemory32Extension',
             'capturedPackedIntFloatExtension', 'declaredRetTransferExtension')
CONTINUATIONS = (0x140aa301c, 0x140aa3031)


def context_contract(manifest, parent):
    assert manifest['executionEntryRoots'] == parent['executionEntryRoots']
    assert all(manifest[name] == parent[name] for name in INHERITED)
    assert all(at in parent['returnSites'] for at in CONTINUATIONS)
    assert manifest['returnSites'] == parent['returnSites']
    # This inherited flag describes its original site-local RET qualification.
    # The two ordinary CALL tokens were already inherited; this batch adds none.
    extension = manifest['declaredRetTransferExtension']
    assert extension['globalReturnSitesUnchanged'] is True
    assert extension['admittedReturnSources'] == [0x140cf50c0]
    assert extension['returnSource'] == 0x140cf50c0 and extension['target'] == 0x1417f80e0
    assert extension['onlyExactSource'] is True
    assert extension['targetGuardOrder'] == 'after-ret-commit-next-dispatch'
    assert manifest['capturedSqrtPSExtension'] == dict(
        schema='jsnow.exact-captured-sqrtps-extension/1', source=SQRT_SOURCE,
        sourceSHA256=sha(ROOT / SQRT_SOURCE), qualificationPath=str(SQRT_ROOT / 'receipt.json'),
        qualificationSHA256=SQRT_PROOF_SHA256, admittedAddresses=[0x14196c448],
        supportedForms={'0x14196c448': '0f51c8'}, onlyExactCapturedForm=True,
        originalMXCSRObserved=False, defaultMaskedNearestEvenSubsetOnly=True,
        actualRegisterAliasAdmitted=False)


def context_controls(manifest, parent):
    context_contract(manifest, parent)
    # Shallow descriptor mutations share the large operation map read-only.
    canonical = core.digest(core.encoded({key: manifest[key] for key in
        (*INHERITED, 'capturedSqrtPSExtension', 'returnSites', 'executionEntryRoots')}))
    rejected = []
    candidates = [
        ('entry-root-catalog', dict(manifest, executionEntryRoots=[])),
        ('missing-ordinary-continuation', dict(manifest, returnSites=[x for x in manifest['returnSites'] if x != CONTINUATIONS[0]])),
        ('extra-ordinary-return-token', dict(manifest, returnSites=sorted(set(manifest['returnSites']) | {0x140000001}))),
    ]
    for name in INHERITED:
        candidates.append(('changed-' + name, dict(manifest, **{name:dict(manifest[name], unqualifiedMutation=True)})))
    candidates.append(('changed-capturedSqrtPSExtension', dict(manifest,
        capturedSqrtPSExtension=dict(manifest['capturedSqrtPSExtension'], unqualifiedMutation=True))))
    for label, candidate in candidates:
        try:
            context_contract(candidate, parent)
        except (AssertionError, KeyError, ValueError, TypeError):
            rejected.append(label)
        else:
            raise AssertionError('corrupt context descriptor accepted: ' + label)
    assert core.digest(core.encoded({key: manifest[key] for key in
        (*INHERITED, 'capturedSqrtPSExtension', 'returnSites', 'executionEntryRoots')})) == canonical
    return dict(contextCorruptionControls=rejected, contextControlsPreserveInputDescriptors=True)



def prefix(raw, count):
    return dict(raw, apiTrace=raw['apiTrace'][:count])


def resize_history(raw):
    """Retained flags-zero moving-growth contract, with this exact observed path.

    As in the qualified leap-year audit, no copied payload window exists here.
    This checks requested sizes, live ownership and the returned address only.
    """
    allocations, heap, event = {}, None, None
    for index, call in enumerate(raw['apiTrace']):
        args = list(map(metadata.word, call['arguments'])); returned = metadata.word(call['raxAfter'])
        name = call['function']
        if name == 'GetProcessHeap': heap = returned
        elif name == 'HeapAlloc' and returned:
            assert args[0] == heap and returned not in allocations
            allocations[returned] = args[2]
        elif name == 'HeapReAlloc' and returned:
            assert args[0] == heap and args[2] in allocations
            old_size = allocations[args[2]]
            if index >= FIRST:
                assert event is None and index + 1 == 36527
                assert args == [0x600000000010, 0, 0x72007160, 0x4000]
                assert old_size == 0x3000 and returned == 0x7200a160
                assert args[3] > old_size > 0 and returned != args[2] and returned % 16 == 0
                assert returned <= (1 << 64) - args[3]
                assert all(returned + args[3] <= at or at + size <= returned
                           for at, size in allocations.items())
                assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
                assert call['lastErrorBefore'] == call['lastErrorAfter'] == 0
                assert call['outputBefore'] == call['outputAfter'] == metadata.EMPTY
                event = dict(call=index+1, heap=hex(heap), old=hex(args[2]), oldRequestedBytes=old_size,
                    new=hex(returned), newRequestedBytes=args[3], flags=0, actualPayloadCompared=False)
            allocations.pop(args[2]); allocations[returned] = args[3]
        elif name == 'HeapFree' and returned and args[2]:
            assert args[2] in allocations
            allocations.pop(args[2])
    assert event is not None and int(event['old'], 16) not in allocations
    assert allocations[int(event['new'], 16)] == event['newRequestedBytes']
    later = [c for c in raw['apiTrace'][event['call']:END] if c['function'] == 'HeapSize']
    assert len(later) == 7
    assert all(c['arguments'][:3] == [event['heap'], '0x0', event['new']] and
               metadata.word(c['raxAfter']) == event['newRequestedBytes'] for c in later)
    return dict(resize=event, laterSizeObservations=7, memoryPreservationNotObservable=True,
                zeroExtensionNotRequested=True, failedResizeNotObserved=True)


def pointer_progression(raw):
    """Check the observed encoded base/cursor arithmetic, never list payloads."""
    trace = raw['apiTrace']
    prior_base = next(c for c in reversed(trace[:FIRST]) if c['function'] == 'DecodePointer'
                      and c['ip'] == '0x1417f7ffd')
    prior_end = next(c for c in reversed(trace[:FIRST]) if c['function'] == 'EncodePointer'
                     and c['ip'] == '0x1417f80a8')
    base, cursor = metadata.word(prior_base['raxAfter']), metadata.word(prior_end['arguments'][0])
    initial_base, initial_cursor = base, cursor
    index, registrations, moves = FIRST, 0, 0
    while index < END:
        if trace[index]['ip'] == AUXILIARY_PAIR[0][1]: index += 2; continue
        assert trace[index]['ip'] == CYCLE[0][1]
        assert metadata.word(trace[index+1]['raxAfter']) == base
        assert metadata.word(trace[index+2]['raxAfter']) == cursor
        assert metadata.word(trace[index+3]['arguments'][2]) == base
        grow = trace[index+4]['function'] == 'HeapReAlloc'
        if grow:
            assert cursor-base == 0x3000
            new_base = metadata.word(trace[index+4]['raxAfter'])
            cursor = new_base + cursor-base; base = new_base; moves += 1
            assert metadata.word(trace[index+5]['arguments'][0]) == base
        end = trace[index+(7 if grow else 5)]
        assert end['ip'] == CYCLE[5][1] and metadata.word(end['arguments'][0]) == cursor+8
        cursor += 8; registrations += 1; index += 9 if grow else 7
    assert registrations == 20 and moves == 1 and base <= cursor <= base+0x4000
    return dict(initialBase=hex(initial_base), initialCursor=hex(initial_cursor), finalBase=hex(base),
                finalCursor=hex(cursor), registrations=20, moves=1, copiedPayloadQualified=False)


def validate(raw, manifest):
    trace = raw['apiTrace']
    assert len(trace) == END and raw['apiTraceTruncated'] is False
    assert dict(Counter(call['function'] for call in trace[FIRST:END])) == COUNTS
    # This is the observed saved path, not a prediction of future game calls.
    assert [(c['function'], c['ip']) for c in trace[FIRST:END]] == list(OBSERVED_ORDER)
    proof = _validate(raw, manifest)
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
    return dict(**proof, allocationHistory=resize_history(raw), encodedCursorProgression=pointer_progression(raw),
                importInstructionTargetsChecked=True,
                actualAllocationAndCriticalSectionHistoryChecked=True,
                auxiliaryLockLifetimeAndSixBalancedPairsChecked=True,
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
    for left, right in zip(projected[0]['apiTrace'][FIRST:], projected[1]['apiTrace'][FIRST:], strict=True):
        if left['function'] == 'HeapReAlloc': assert left['raxAfter'] == right['raxAfter']
    return dict(**proofs[0], knownRecordComparison=_records(*projected, manifest),
                requiredArgumentsAndResultsCompared=True,
                unusedRegistersAndStackValuesNotAPIInputs=True,
                laterRecordsAudited=False)


def controls(raw, before, manifest):
    trace = raw['apiTrace']
    index = {name: next(n for n in range(FIRST, END) if trace[n]['function'] == name)
             for name in COUNTS}
    enter, leave, encode, decode, heap = [index[name] for name in
        ('EnterCriticalSection', 'LeaveCriticalSection', 'EncodePointer', 'DecodePointer', 'HeapSize')]
    enter = next(n for n in range(FIRST, END) if trace[n]['ip'] == CYCLE[0][1])
    leave = next(n for n in range(FIRST, END) if trace[n]['ip'] == CYCLE[-1][1])
    allocation = next(n for n, call in enumerate(trace[:FIRST])
                      if call['function'] == 'HeapReAlloc' and call['raxAfter'] == trace[heap]['arguments'][2])
    critical = next(n for n, call in enumerate(trace[:FIRST])
                    if call['function'].startswith('InitializeCriticalSection') and
                    call['arguments'][0] == trace[enter]['arguments'][0])
    auxiliary = FIRST
    assert [(c['function'], c['ip']) for c in trace[auxiliary:auxiliary + 6]] == list(AUXILIARY_PAIR * 3)
    auxiliary_history = next(n for n, call in enumerate(trace[:FIRST])
        if call['function'].startswith('InitializeCriticalSection') and
        call['arguments'][0] == trace[auxiliary]['arguments'][0])
    assert int(trace[enter]['raxBefore'], 16) and int(trace[auxiliary]['raxBefore'], 16)
    resize = index['HeapReAlloc']
    later_size = next(n for n in range(resize+1, END) if trace[n]['function'] == 'HeapSize')
    base_encode = resize+1
    later_decode = next(n for n in range(resize+1, END)
                        if trace[n]['ip'] == '0x1417f7ffd')
    seed = metadata.word(trace[30]['raxAfter'])

    def encoded(call, value):
        call['arguments'][0] = hex(value)
        call['raxAfter'] = hex(seed ^ rol17(value))

    def decoded(call, value):
        call['arguments'][0] = hex(seed ^ rol17(value))
        call['raxAfter'] = hex(value)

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
        ('allocation-history-size', allocation, lambda c: c['arguments'].__setitem__(3, '0x3001')),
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
        ('resize-unhandled', resize, lambda c: c.update(handled=0)),
        ('resize-ordinal', resize, lambda c: c.update(call=1)),
        ('resize-IP', resize, lambda c: c.update(ip='0x140000000')),
        ('resize-import-target', resize, lambda c: c.update(target='0x0')),
        ('resize-import-library', resize, lambda c: c.update(library='')),
        ('resize-import-lookup', resize, lambda c: c.update(nativeLookupCall=1)),
        ('resize-import-name-source', resize, lambda c: c.update(nameSource='observedGetProcAddress')),
        ('resize-heap', resize, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('resize-zero-flag-unobserved', resize, lambda c: c['arguments'].__setitem__(1, '0x8')),
        ('resize-in-place-flag-unobserved', resize, lambda c: c['arguments'].__setitem__(1, '0x10')),
        ('resize-old-pointer', resize, lambda c: c['arguments'].__setitem__(2, '0x72007161')),
        ('resize-required-R9', resize, lambda c: c['arguments'].__setitem__(3, '0x5000')),
        ('resize-null', resize, lambda c: c.update(raxAfter='0x0')),
        ('resize-unaligned', resize, lambda c: c.update(raxAfter='0x7200a161')),
        ('resize-old-alias', resize, lambda c: c.update(raxAfter='0x72007160')),
        ('resize-live-allocation-alias', resize, lambda c: c.update(raxAfter='0x72002000')),
        ('resize-range-overflow', resize, lambda c: c.update(raxAfter='0xfffffffffffffff0')),
        ('resize-error-before-unreadable', resize, lambda c: c.update(lastErrorBeforeReadable=False)),
        ('resize-error-after-unreadable', resize, lambda c: c.update(lastErrorAfterReadable=False)),
        ('resize-error-before', resize, lambda c: c.update(lastErrorBefore=1)),
        ('resize-error-after', resize, lambda c: c.update(lastErrorAfter=1)),
        ('resize-invented-output', resize, lambda c: c['outputAfter'].update(readable=True)),
        ('resize-stack-address', resize, lambda c: c['stackArgumentSlots'][0].update(address='0x0')),
        ('post-resize-size', later_size, lambda c: c.update(raxAfter='0x3000')),
        ('post-resize-stale-base', later_size, lambda c: c['arguments'].__setitem__(2, '0x72007160')),
        ('coherent-old-base-encoded', base_encode, lambda c: encoded(c, 0x72007160)),
        ('coherent-stale-base-decoded', later_decode, lambda c: decoded(c, 0x72007160)),
        ('coherent-first-end-skips-slot', encode+1,
            lambda c: encoded(c, metadata.word(trace[encode+1]['arguments'][0])+8)),
        ('coherent-moved-end-skips-slot', resize+3,
            lambda c: encoded(c, metadata.word(trace[resize+3]['arguments'][0])+8)),
    ]
    rejected = []

    def reject(label, bad, candidate=manifest):
        try:
            validate(bad, candidate)
        except (AssertionError, KeyError, ValueError, TypeError):
            rejected.append(label)
        else:
            raise AssertionError('corrupt sqrt-body API evidence accepted: ' + label)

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
                        ('main-and-auxiliary-enter-sites-reordered', enter, auxiliary)):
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
    resize_key = str(metadata.word(trace[resize]['ip']) - 0x140000000)
    for field, value in (('allowed', False), ('opcode', 1), ('guardExpectedBytes', '00')):
        candidate = dict(manifest, operations=dict(manifest['operations']))
        candidate['operations'][resize_key] = dict(candidate['operations'][resize_key], **{field: value})
        reject('prepared-resize-' + field, raw, candidate)
    slot = str(manifest['operations'][resize_key]['importSlot'])
    candidate = dict(manifest, imports=dict(manifest['imports']))
    candidate['imports'][slot] = dict(candidate['imports'][slot], function=0)
    reject('prepared-resize-import-function', raw, candidate)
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
    unused = dict(raw, apiTrace=list(trace))
    required = dict(EnterCriticalSection=1, LeaveCriticalSection=1, EncodePointer=1,
                    DecodePointer=1, HeapSize=3, HeapReAlloc=4)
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
                requiredResizeArgumentsResultHistoryAndEncodingCorruptionsRejected=True,
                ownedUnusedArgumentsStackAndVoidRAXAccepted=unused_proof,
                ownedDifferentOpaquePointerSecretAccepted=secret_proof,
                ownedPointerVectorsAreNotCapturedGameOutcomes=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    output = parser.parse_args().output.resolve(); output.relative_to(BASE)
    assert not output.exists(), 'Never overwrite failed or successful evidence'
    capture, prior = BASE / 'gta-sqrt-body-startup-v1', BASE / 'gta-cross-window-body-startup-v2'
    candidate = BASE / 'gta-observed-sqrt-body-code-v1'
    context = BASE / 'gta-observed-cross-window-body-code-v2'
    transfer_root = BASE / 'declared-ret-transfer-qualified-v1'
    prior_audit = BASE / 'cross-window-body-api-tail-audited-v1.json'
    resize_proof = BASE / 'leap-year-api-tail-qualified-v2.json'
    protected = (capture, prior, candidate, context, transfer_root, SQRT_ROOT,
                 BASE / 'registry-runtime-v2', BASE / 'local-source-v1',
                 BASE / 'constructor-complete-profile-design-v1')
    assert all(output != path and path not in output.parents for path in protected)
    sources = ('Scripts/audit_jsnow_sqrt_body_api_tail.py', 'Scripts/jsnow_sqrt_body_startup_prefix.py',
        'Scripts/check_jsnow_constructor_batch_model.py', 'Scripts/check_jsnow_virtual_range_api_tail.py',
        'Scripts/check_jsnow_empty_format_api_tail.py', 'Scripts/compare_jsnow_pointer_encoding.py',
        'Scripts/check_jsnow_leap_year_api_tail.py', 'Scripts/jsnow_cross_window_body_startup_prefix.py',
        'Scripts/audit_jsnow_cross_window_body_api_tail.py', SQRT_SOURCE, 'Scripts/check_jsnow_packed_sqrt.py')
    inputs = (capture / 'receipt.json', capture / 'reentry.stdout', prior / 'receipt.json', prior / 'reentry.stdout',
              candidate / 'prepared/manifest.json', candidate / 'receipt.json', prior_audit,
              SQRT_ROOT / 'receipt.json', resize_proof)
    report = dict(status='INCOMPLETE', firstNewRecord=FIRST+1, retainedPrefixRecords=END, records=END-FIRST,
        functionCounts=COUNTS, captureReceiptSHA256=sha(inputs[0]), priorReceiptSHA256=sha(inputs[2]),
        manifestSHA256=sha(inputs[4]), preparationReceiptSHA256=sha(inputs[5]),
        retainedHistorical27TailAuditSHA256=sha(prior_audit),
        observableResizeContractReceiptSHA256=sha(resize_proof), sqrtQualificationSHA256=sha(inputs[7]),
        sourceSHA256={name:sha(ROOT/name) for name in sources},
        inputSHA256={str(path.relative_to(ROOT)):sha(path) for path in inputs},
        newAPIImplemented=False, genericKnownSetChanged=False, globalHistoricalModelMutated=False,
        actualResizePayloadCaptured=False, copiedPayloadQualified=False, zeroExtensionNotRequested=True,
        gameRerun=False, gameFrameProduced=False, phoneUsed=False)
    try:
        assert (report['captureReceiptSHA256'], report['preparationReceiptSHA256'], report['priorReceiptSHA256'],
                sha(prior_audit), sha(inputs[7]), sha(resize_proof)) == (
                    CAPTURE_SHA256, CANDIDATE_SHA256, BEFORE_SHA256, PRIOR_AUDIT_SHA256,
                    SQRT_PROOF_SHA256, RESIZE_PROOF_SHA256)
        current, previous, recipe = read(inputs[0]), read(inputs[2]), read(inputs[5])
        for folder, receipt in ((capture,current), (prior,previous), (candidate,recipe)):
            core.verify_files(folder, receipt)
        assert current['stage'] == previous['stage'] == 'complete'
        assert current['status'] == previous['status'] == 'BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY'
        assert recipe['status'] == 'CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
        assert current['previousStartupReceiptSHA256'] == sha(inputs[2])
        assert current['preparedReceiptSHA256'] == sha(inputs[5])
        assert Path(current['preparationDirectory']).resolve() == candidate
        assert current['gameSHA256'] == previous['gameSHA256']
        assert recipe['specificCapturedSqrtBodyOnly'] and recipe['runtimeChanged'] is False
        assert recipe['instructionEmittersChanged'] and recipe['emitterScopesChanged']
        assert recipe['existingCompilerSourcesChanged'] is False and recipe['executionBoundsChanged'] is False
        assert recipe['ordinaryCallContinuationsAdded'] == current['ordinaryCallContinuationsAdded'] == []
        assert recipe['globalReturnSitesByteIdentical'] is current['globalReturnSitesByteIdentical'] is True
        assert current['manifestSHA256'] == recipe['manifestSHA256'] == report['manifestSHA256']
        assert recipe['captureReceiptSHA256'] == sha(inputs[2])
        assert recipe['previousPreparationReceiptSHA256'] == previous['preparedReceiptSHA256'] == sha(context/'receipt.json')
        assert Path(recipe['preparationParentPath']).resolve() == context
        raw, before, manifest = read(inputs[1]), read(inputs[3]), read(inputs[4])
        assert current['result'] == raw and previous['result'] == before
        assert current['artifactSHA256']['reentry.stdout'] == sha(inputs[1])
        assert previous['artifactSHA256']['reentry.stdout'] == sha(inputs[3])
        assert recipe['artifactSHA256']['prepared/manifest.json'] == report['manifestSHA256']
        assert manifest['inputSHA256'] == current['gameSHA256']
        assert current['localInputBinding'] == previous['localInputBinding']
        assert len(before['apiTrace']) == FIRST and current['additionalBackendRecords'] == raw['apiTrace'][FIRST:]
        assert raw['status'] == 10 and raw['stopAddress'] == raw['resumeAddress'] == raw['stopTarget'] == '0x1406a8048'
        assert current['apiDispatchDelta'] == raw['apiCalls']-before['apiCalls'] == 154
        assert current['nativeBudgetDelta'] == raw['nativeInstructions']-before['nativeInstructions'] == 14628
        assert raw['nativeInstructions'] == 14504715402 and raw['apiCalls'] == 36583
        assert not raw['interpreterInstructions'] and raw['observationWallLimitReached'] is False
        assert (current['instructionCeiling'],current['nativeWallSeconds'],current['processDeadlineSeconds'],
                current['targetFollowupInstructions']) == (18000000000,1485,1500,4000000)
        assert all(current[key] == previous[key] for key in (
            'instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions'))
        assert current['compiledRuntimeChanged'] is False
        assert current['compiledRuntimeSourceSHA256'] == previous['compiledRuntimeSourceSHA256']
        runtime = Path(current['actualCompiledSourceRoot']).resolve()
        assert runtime == BASE/'registry-runtime-v2'
        assert all(sha(runtime/name) == value for name,value in current['compiledRuntimeSourceSHA256'].items())
        context_receipt = read(context/'receipt.json');core.verify_files(context,context_receipt)
        parent = read(context/'prepared/manifest.json')
        assert sha(context/'prepared/manifest.json') == previous['manifestSHA256'] == context_receipt['manifestSHA256']
        roots = read(candidate/'execution-entry-roots.json')
        assert roots == manifest['executionEntryRoots'] == parent['executionEntryRoots'] == read(context/'execution-entry-roots.json')
        assert read(candidate/'options.json')['execution_entry_roots'] == roots
        assert (candidate/'execution-windows.json').read_bytes() == (context/'execution-windows.json').read_bytes()
        context_contract(manifest,parent);report.update(context_controls(manifest,parent))
        assert manifest['capturedSqrtPSExtension'] == recipe['capturedSqrtPSExtension'] == current['capturedSqrtPSExtension']
        sqrt = read(inputs[7]);core.verify_files(SQRT_ROOT,sqrt)
        assert sqrt['schema'] == 'jsnow.exact-captured-sqrtps-qualification/1'
        assert sqrt['status'] == 'EXACT_CAPTURED_SQRTPS_MATCHES_INTEL_AND_OWNED_CORE_WITH_EXPLICIT_REJECTIONS_NOT_GAMEPLAY'
        assert sqrt['captureReceiptSHA256'] == sha(inputs[2])
        assert sqrt['preparedReceiptSHA256'] == sha(context/'receipt.json')
        assert sqrt['sourceSHA256'][SQRT_SOURCE] == sha(ROOT/SQRT_SOURCE)
        assert current['sqrtQualificationSHA256'] == recipe['sqrtQualificationSHA256'] == sha(inputs[7])
        transfer_path = Path(recipe['declaredReturnQualificationPath']).resolve()
        assert transfer_path == transfer_root/'receipt.json'
        transfer = read(transfer_path);core.verify_files(transfer_root,transfer)
        assert transfer['status'] == 'EXACT_DECLARED_RET_TRANSFER_MATCHES_INTEL_AND_CORE_WITH_SITE_LOCAL_POLICY_NOT_GAMEPLAY'
        extension = manifest['declaredRetTransferExtension']
        assert extension == recipe['declaredRetTransferExtension'] == parent['declaredRetTransferExtension']
        assert sha(transfer_path) == recipe['declaredReturnQualificationSHA256'] == current['declaredReturnQualificationSHA256'] == extension['qualificationSHA256']
        assert extension['sourceSHA256'] == transfer['sourceSHA256'][extension['source']] == sha(ROOT/extension['source'])
        retained_resize = read(resize_proof);core.verify_files(resize_proof.parent,retained_resize)
        assert retained_resize['status'] == 'LEAP_YEAR_585_API_RECORDS_AND_OBSERVABLE_RESIZE_HISTORY_AUDITED_NOT_GAMEPLAY'
        assert retained_resize['sourceSHA256']['Scripts/check_jsnow_leap_year_api_tail.py'] == sha(ROOT/'Scripts/check_jsnow_leap_year_api_tail.py')
        assert retained_resize['actualResizePayloadCaptured'] is retained_resize['copiedPayloadQualified'] is False
        originals = []
        for item in current['localInputBinding']['files']:
            path = Path(item['localPreparationFile']).resolve();path.relative_to(BASE)
            assert sha(path) == item['sha256'] and path.stat().st_size == item['bytes'];originals.append(path)
        extra = [context/'receipt.json',context/'prepared/manifest.json',context/'execution-entry-roots.json',
            context/'options.json',context/'execution-windows.json',candidate/'execution-entry-roots.json',
            candidate/'options.json',candidate/'execution-windows.json',transfer_path,*originals,
            *(runtime/name for name in current['compiledRuntimeSourceSHA256'])]
        report['inputSHA256'].update({str(path.relative_to(ROOT)):sha(path) for path in extra})
        report.update(eightInheritedExtensionsUnchanged=True,newCapturedSqrtExtensionBound=True,
            qualifiedExtensionCount=9,ordinaryReturnCatalogByteIdentical=True,
            historicalLocalRetPolicyUnchanged=True,unchangedCompiledRuntimeAndExecutionBoundsBound=True,
            originalLocalInputsBoundWithoutFullGameIntegrityClaim=True,declaredReturnQualificationReceiptBoundOnly=True)
        retained_audit = read(prior_audit);core.verify_files(prior_audit.parent,retained_audit)
        assert retained_audit['status'] == STATUS and retained_audit['records'] == 27
        assert retained_audit['retainedPrefixRecords'] == FIRST
        assert current['retainedAPITailAuditSHA256'] == sha(prior_audit)
        assert retained_audit['captureReceiptSHA256'] == sha(prior/'receipt.json')
        assert all(sha(ROOT/name) == digest for name,digest in retained_audit['inputSHA256'].items())
        canonical = core.digest(core.encoded(raw))
        report['proof'] = validate(raw,manifest)
        report['isolatedSelfComparison'] = records(raw,raw,manifest)
        report['prior36426RecordsCompared'] = previous_compare(before,prefix(raw,FIRST),manifest)
        assert json.loads(json.dumps(report['prior36426RecordsCompared'],allow_nan=False)) == current['comparison']
        report.update(controls(raw,before,manifest))
        assert core.digest(core.encoded(raw)) == canonical
        assert all(sha(ROOT/name) == value for name,value in report['sourceSHA256'].items())
        assert all(sha(ROOT/name) == value for name,value in report['inputSHA256'].items())
        report.update(status=STATUS,rawCanonicalSHA256=canonical,rawEvidenceModified=False,
            historical27TailAuditRetainedThroughCurrentFullComparison=True,
            observableMovingResizeContractReused=True,wholeWindowsOracle=False,
            inventoryCountsNotAnExpectedGameSequence=True)
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error);raise
    finally:
        output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],records=report['records'],functionCounts=COUNTS,
        rejections=len(report['rejectedControls']),retainedRejections=len(report['retainedPrefixCorruptionControls']))))


if __name__ == '__main__':main()
