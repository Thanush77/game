#!/usr/bin/env python3
"""Audit the 32 saved known-API calls after the captured scalar initializer.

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
from jsnow_signed_div_memory_startup_prefix import compare as previous_compare

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
FIRST, END = 35420, 35452
COUNTS = dict(EnterCriticalSection=6, LeaveCriticalSection=6,
              EncodePointer=8, DecodePointer=8, HeapSize=4)
CYCLE = (('EnterCriticalSection', '0x141809e69'),
         ('DecodePointer', '0x1417f7ffd'), ('DecodePointer', '0x1417f800d'),
         ('HeapSize', '0x141803612'), ('EncodePointer', '0x1417f809b'),
         ('EncodePointer', '0x1417f80a8'), ('LeaveCriticalSection', '0x14180a025'))
AUXILIARY = (('EnterCriticalSection', '0x1412df81d'), ('LeaveCriticalSection', '0x1412df8e4'))
STATUS = 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'


def prefix(raw, count):
    return dict(raw, apiTrace=raw['apiTrace'][:count])


def validate(raw, manifest):
    trace = raw['apiTrace']
    assert len(trace) == END and raw['apiTraceTruncated'] is False
    assert dict(Counter(call['function'] for call in trace[FIRST:END])) == COUNTS
    # This is the observed saved path, not a prediction of future game calls.
    assert [(c['function'], c['ip']) for c in trace[FIRST:END]] == list(CYCLE) + list(AUXILIARY) * 2 + list(CYCLE) * 3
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
    return dict(**proof, importInstructionTargetsChecked=True,
                actualAllocationAndCriticalSectionHistoryChecked=True,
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
    other_lock = next(n for n in range(FIRST, END) if trace[n]['function'] == 'EnterCriticalSection'
                      and trace[n]['arguments'][0] != trace[enter]['arguments'][0])
    other_critical = next(n for n, c in enumerate(trace[:FIRST]) if c['function'].startswith('InitializeCriticalSection')
                          and c['arguments'][0] == trace[other_lock]['arguments'][0])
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
        ('auxiliary-unknown-lock', other_lock, lambda c: c['arguments'].__setitem__(0, '0x0')),
        ('auxiliary-lock-initialization-history', other_critical, lambda c: c['arguments'].__setitem__(0, '0x0')),
    ]
    rejected = []

    def reject(label, bad, candidate=manifest):
        try:
            validate(bad, candidate)
        except (AssertionError, KeyError, ValueError, TypeError):
            rejected.append(label)
        else:
            raise AssertionError('corrupt scalar-initializer API evidence accepted: ' + label)

    for label, n, mutate in cases:
        bad = dict(raw, apiTrace=list(trace))
        bad['apiTrace'][n] = copy.deepcopy(trace[n])
        mutate(bad['apiTrace'][n])
        reject(label, bad)
    reject('missing-tail-record', dict(raw, apiTrace=trace[:-1]))
    reject('truncated-trace', dict(raw, apiTraceTruncated=True))
    swapped = dict(raw, apiTrace=list(trace))
    for a, b in ((FIRST + 1, FIRST + 2), (FIRST + 2, FIRST + 1)):
        swapped['apiTrace'][a] = dict(trace[b], call=a + 1)
    reject('same-function-decode-sites-reordered', swapped)
    operation_key = str(int(trace[enter]['ip'], 16) - 0x140000000)
    for field, value in (('allowed', False), ('opcode', 1), ('guardExpectedBytes', '00')):
        candidate = dict(manifest, operations=dict(manifest['operations']))
        candidate['operations'][operation_key] = dict(candidate['operations'][operation_key], **{field: value})
        reject('prepared-' + field, raw, candidate)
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
    return dict(rejectedControls=rejected, retainedPrefixCorruptionControls=retained_rejected,
                historicalAllocationAndLockCorruptionsRejected=True,
                ownedUnusedArgumentsStackAndVoidRAXAccepted=unused_proof)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    output = parser.parse_args().output.resolve()
    output.relative_to(BASE)
    assert not output.exists(), 'Never overwrite failed or successful evidence'
    capture, prior = BASE / 'gta-scalar-initializer-startup-v1', BASE / 'gta-signed-div-memory-startup-v1'
    prepared = BASE / 'gta-observed-scalar-initializer-code-v1/prepared'
    prior_audit = BASE / 'signed-div-memory-api-tail-audited-v1.json'
    sources = ('Scripts/audit_jsnow_scalar_initializer_api_tail.py', 'Scripts/jsnow_scalar_initializer_startup_prefix.py',
               'Scripts/check_jsnow_constructor_batch_model.py', 'Scripts/audit_jsnow_known_api_tail.py',
               'Scripts/check_jsnow_virtual_range_api_tail.py', 'Scripts/compare_jsnow_pointer_encoding.py',
               'Scripts/check_jsnow_empty_format_api_tail.py', 'Scripts/jsnow_signed_div_memory_startup_prefix.py',
               'Scripts/audit_jsnow_signed_div_memory_api_tail.py')
    inputs = (capture / 'receipt.json', capture / 'reentry.stdout', prior / 'receipt.json', prior / 'reentry.stdout',
              prepared / 'manifest.json', prepared.parent / 'receipt.json', prior_audit)
    report = dict(status='INCOMPLETE', firstNewRecord=FIRST + 1, retainedPrefixRecords=END, records=END - FIRST,
                  functionCounts=COUNTS, captureReceiptSHA256=sha(inputs[0]), priorReceiptSHA256=sha(inputs[2]),
                  manifestSHA256=sha(inputs[4]), preparationReceiptSHA256=sha(inputs[5]),
                  retainedHistorical443TailAuditSHA256=sha(prior_audit),
                  sourceSHA256={name: sha(ROOT / name) for name in sources},
                  inputSHA256={str(p.relative_to(ROOT)): sha(p) for p in inputs},
                  newAPIImplemented=False, globalHistoricalModelMutated=False,
                  gameRerun=False, gameFrameProduced=False, phoneUsed=False)
    try:
        current, previous, candidate = read(inputs[0]), read(inputs[2]), read(inputs[5])
        for folder, receipt in ((capture, current), (prior, previous), (prepared.parent, candidate)):
            core.verify_files(folder, receipt)
        assert current['stage'] == previous['stage'] == 'complete'
        assert current['previousStartupReceiptSHA256'] == sha(inputs[2])
        assert current['preparedReceiptSHA256'] == sha(inputs[5])
        assert Path(current['preparationDirectory']).resolve() == prepared.parent
        assert current['gameSHA256'] == previous['gameSHA256']
        assert current['manifestSHA256'] == report['manifestSHA256']
        raw, before, manifest = current['result'], previous['result'], read(inputs[4])
        assert raw == read(inputs[1]) and before == read(inputs[3]) and len(before['apiTrace']) == FIRST
        assert raw['status'] == 10 and raw['stopAddress'] == '0x140a5cccc'
        assert current['apiDispatchDelta'] == END - FIRST == raw['apiCalls'] - before['apiCalls']
        assert raw['interpreterInstructions'] == 0
        retained = read(prior_audit); core.verify_files(prior_audit.parent, retained)
        assert retained['status'] == STATUS and retained['records'] == 443
        assert retained['retainedPrefixRecords'] == FIRST
        assert current['retainedAPITailAuditSHA256'] == sha(prior_audit)
        assert retained['captureReceiptSHA256'] == sha(prior / 'receipt.json')
        assert all(sha(ROOT / name) == digest for name, digest in retained['inputSHA256'].items())
        canonical = core.digest(core.encoded(raw))
        report['proof'] = validate(raw, manifest)
        report['isolatedSelfComparison'] = records(raw, raw, manifest)
        report['prior35420RecordsCompared'] = previous_compare(before, prefix(raw, FIRST), manifest)
        assert json.loads(json.dumps(report['prior35420RecordsCompared'], allow_nan=False)) == current['comparison']
        report.update(controls(raw, before, manifest))
        assert core.digest(core.encoded(raw)) == canonical
        assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
        assert all(sha(ROOT / name) == digest for name, digest in report['inputSHA256'].items())
        report.update(status=STATUS, rawCanonicalSHA256=canonical, rawEvidenceModified=False,
                      historical443TailAuditRetainedThroughCurrentFullComparison=True,
                      inventoryCountsNotAnExpectedGameSequence=True, wholeWindowsOracle=False)
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], records=report['records'], functionCounts=COUNTS,
                          rejections=len(report['rejectedControls']),
                          retainedRejections=len(report['retainedPrefixCorruptionControls']))))


if __name__ == '__main__':
    main()
