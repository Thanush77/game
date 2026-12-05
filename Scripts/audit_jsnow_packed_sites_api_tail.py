#!/usr/bin/env python3
"""Audit the 102 retained known-API calls after the remaining packed sites.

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
from jsnow_packed_site_startup_prefix import compare as previous_compare

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
FIRST, END = 34795, 34897
COUNTS = dict(EnterCriticalSection=16, LeaveCriticalSection=16,
              EncodePointer=28, DecodePointer=28, HeapSize=14)
STATUS = 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'


def validate(raw, manifest):
    trace = raw['apiTrace']
    assert len(trace) == END and raw['apiTraceTruncated'] is False
    assert dict(Counter(call['function'] for call in trace[FIRST:END])) == COUNTS
    proof = known_check(raw, manifest, FIRST, COUNTS)
    assert proof['criticalSectionEventsBalanced']
    assert trace[FIRST - 1]['lastErrorAfterReadable']
    previous_error = trace[FIRST - 1]['lastErrorAfter']
    for call in trace[FIRST:END]:
        metadata.metadata(call, trace, manifest)
        assert call['lastErrorBefore'] == previous_error
        previous_error = call['lastErrorAfter']
        assert call['outputBefore'] == call['outputAfter'] == metadata.EMPTY
    return dict(**proof, importInstructionTargetsChecked=True,
                actualAllocationAndCriticalSectionHistoryChecked=True,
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


def controls(raw, manifest):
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
    ]
    rejected = []

    def reject(label, bad, candidate=manifest):
        try:
            validate(bad, candidate)
        except (AssertionError, KeyError, ValueError, TypeError):
            rejected.append(label)
        else:
            raise AssertionError('corrupt known-API evidence accepted: ' + label)

    for label, n, mutate in cases:
        bad = dict(raw, apiTrace=list(trace))
        bad['apiTrace'][n] = copy.deepcopy(trace[n])
        mutate(bad['apiTrace'][n])
        reject(label, bad)
    reject('missing-tail-record', dict(raw, apiTrace=trace[:-1]))
    reject('truncated-trace', dict(raw, apiTraceTruncated=True))
    operation_key = str(int(trace[enter]['ip'], 16) - 0x140000000)
    for field, value in (('allowed', False), ('opcode', 1), ('guardExpectedBytes', '00')):
        candidate = dict(manifest, operations=dict(manifest['operations']))
        candidate['operations'][operation_key] = dict(candidate['operations'][operation_key], **{field: value})
        reject('prepared-' + field, raw, candidate)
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
    return dict(rejectedControls=rejected, historicalAllocationAndLockCorruptionsRejected=True,
                ownedUnusedArgumentsStackAndVoidRAXAccepted=unused_proof)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    output = parser.parse_args().output.resolve()
    output.relative_to(BASE)
    assert not output.exists()
    capture, prior = BASE / 'gta-packed-sites-startup-v1', BASE / 'gta-packed-site-startup-v1'
    prepared = BASE / 'gta-observed-packed-sites-code-v1/prepared'
    prior_audit = BASE / 'packed-site-api-tail-audited-v1.json'
    sources = ('Scripts/audit_jsnow_packed_sites_api_tail.py', 'Scripts/jsnow_packed_sites_startup_prefix.py',
               'Scripts/audit_jsnow_known_api_tail.py', 'Scripts/check_jsnow_virtual_range_api_tail.py',
               'Scripts/compare_jsnow_pointer_encoding.py', 'Scripts/check_jsnow_empty_format_api_tail.py',
               'Scripts/jsnow_packed_site_startup_prefix.py', 'Scripts/audit_jsnow_packed_site_api_tail.py')
    inputs = (capture / 'receipt.json', capture / 'reentry.stdout', prior / 'receipt.json', prior / 'reentry.stdout',
              prepared / 'manifest.json', prior_audit)
    report = dict(status='INCOMPLETE', firstNewRecord=FIRST + 1, retainedPrefixRecords=END, records=END - FIRST,
                  functionCounts=COUNTS, captureReceiptSHA256=sha(inputs[0]), priorReceiptSHA256=sha(inputs[2]),
                  manifestSHA256=sha(inputs[4]), sourceSHA256={name: sha(ROOT / name) for name in sources},
                  inputSHA256={str(path.relative_to(ROOT)): sha(path) for path in inputs},
                  newAPIImplemented=False, globalHistoricalModelMutated=False,
                  gameRerun=False, gameFrameProduced=False, phoneUsed=False)
    try:
        current, previous = read(inputs[0]), read(inputs[2])
        for path, receipt in ((capture, current), (prior, previous)):
            core.verify_files(path, receipt)
            assert receipt['stage'] == 'complete'
        assert current['previousStartupReceiptSHA256'] == sha(inputs[2])
        assert current['gameSHA256'] == previous['gameSHA256']
        assert current['manifestSHA256'] == report['manifestSHA256']
        raw, before, manifest = current['result'], previous['result'], read(inputs[4])
        assert raw == read(inputs[1]) and before == read(inputs[3]) and len(before['apiTrace']) == FIRST
        prior_proof = read(prior_audit)
        core.verify_files(prior_audit.parent, prior_proof)
        assert prior_proof['status'] == STATUS and prior_proof['records'] == 3
        assert prior_proof['captureReceiptSHA256'] == sha(prior / 'receipt.json')
        assert all(sha(ROOT / name) == digest for name, digest in prior_proof['inputSHA256'].items())
        canonical = core.digest(core.encoded(raw))
        report['proof'] = validate(raw, manifest)
        report['isolatedSelfComparison'] = records(raw, raw, manifest)
        report.update(controls(raw, manifest))
        report['prior34795RecordsCompared'] = previous_compare(before, dict(raw, apiTrace=raw['apiTrace'][:FIRST]), manifest)
        assert core.digest(core.encoded(raw)) == canonical
        assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
        assert all(sha(ROOT / name) == digest for name, digest in report['inputSHA256'].items())
        report.update(status=STATUS, rawCanonicalSHA256=canonical, rawEvidenceModified=False,
                      inventoryCountsNotAnExpectedGameSequence=True, wholeWindowsOracle=False)
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], records=report['records'], functionCounts=COUNTS,
                          rejections=len(report['rejectedControls']))))


if __name__ == '__main__':
    main()
