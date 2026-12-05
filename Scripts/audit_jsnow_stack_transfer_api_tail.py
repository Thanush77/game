#!/usr/bin/env python3
"""Audit the 804 saved known-API calls after the captured stack transfer.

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
from jsnow_object_constructor_startup_prefix import compare as previous_compare

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
FIRST, END = 35595, 36399
COUNTS = dict(EnterCriticalSection=117, LeaveCriticalSection=117,
              EncodePointer=228, DecodePointer=228, HeapSize=114)
CYCLE = (('EnterCriticalSection', '0x141809e69'),
         ('DecodePointer', '0x1417f7ffd'), ('DecodePointer', '0x1417f800d'),
         ('HeapSize', '0x141803612'), ('EncodePointer', '0x1417f809b'),
         ('EncodePointer', '0x1417f80a8'), ('LeaveCriticalSection', '0x14180a025'))
AUXILIARY_PAIR = (('EnterCriticalSection', '0x1412df81d'), ('LeaveCriticalSection', '0x1412df8e4'))
OBSERVED_ORDER = CYCLE * 104 + AUXILIARY_PAIR * 3 + CYCLE * 10
STATUS = 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
CAPTURE_SHA256 = '61e9efc716bde9da15ecd0ecd3246cf2d641d424105581f8a97d2f4da20666c7'
CANDIDATE_SHA256 = '7566282290fa99a2f8fa2a0ada9f8b89b1e85c4e9c247475e3c50fc4c425e817'
BEFORE_SHA256 = '1e16826061cef2dc519df9f6257762152297534f91ccb28186dfef53b4d4e966'
PRIOR_AUDIT_SHA256 = '19760bfaf4914a842a0c68be15acc79b7d33a099564c539096064529d7bf435a'


def prefix(raw, count):
    return dict(raw, apiTrace=raw['apiTrace'][:count])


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
    return dict(**proof, importInstructionTargetsChecked=True,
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
    auxiliary = FIRST + 104 * len(CYCLE)
    assert [(c['function'], c['ip']) for c in trace[auxiliary:auxiliary + 6]] == list(AUXILIARY_PAIR * 3)
    auxiliary_history = next(n for n, call in enumerate(trace[:FIRST])
        if call['function'].startswith('InitializeCriticalSection') and
        call['arguments'][0] == trace[auxiliary]['arguments'][0])
    assert int(trace[enter]['raxBefore'], 16) and int(trace[auxiliary]['raxBefore'], 16)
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
    ]
    rejected = []

    def reject(label, bad, candidate=manifest):
        try:
            validate(bad, candidate)
        except (AssertionError, KeyError, ValueError, TypeError):
            rejected.append(label)
        else:
            raise AssertionError('corrupt stack-transfer API evidence accepted: ' + label)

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
    output = parser.parse_args().output.resolve()
    output.relative_to(BASE)
    assert not output.exists(), 'Never overwrite failed or successful evidence'
    capture, prior = BASE / 'gta-stack-transfer-startup-v1', BASE / 'gta-object-constructor-startup-v4'
    prepared = BASE / 'gta-observed-stack-transfer-code-v1/prepared'
    context = BASE / 'gta-observed-object-constructor-code-v3'
    transfer_root = BASE / 'declared-ret-transfer-qualified-v1'
    prior_audit = BASE / 'object-constructor-api-tail-audited-v1.json'
    assert all(output != path and path not in output.parents
               for path in (capture, prior, prepared.parent, context, transfer_root,
                            BASE / 'registry-runtime-v2', BASE / 'local-source-v1'))
    sources = ('Scripts/audit_jsnow_stack_transfer_api_tail.py', 'Scripts/jsnow_stack_transfer_startup_prefix.py',
               'Scripts/check_jsnow_constructor_batch_model.py', 'Scripts/audit_jsnow_known_api_tail.py',
               'Scripts/check_jsnow_virtual_range_api_tail.py', 'Scripts/compare_jsnow_pointer_encoding.py',
               'Scripts/check_jsnow_empty_format_api_tail.py', 'Scripts/jsnow_object_constructor_startup_prefix.py',
               'Scripts/audit_jsnow_object_constructor_api_tail.py')
    inputs = (capture / 'receipt.json', capture / 'reentry.stdout', prior / 'receipt.json', prior / 'reentry.stdout',
              prepared / 'manifest.json', prepared.parent / 'receipt.json', prior_audit)
    report = dict(status='INCOMPLETE', firstNewRecord=FIRST + 1, retainedPrefixRecords=END, records=END - FIRST,
                  functionCounts=COUNTS, captureReceiptSHA256=sha(inputs[0]), priorReceiptSHA256=sha(inputs[2]),
                  manifestSHA256=sha(inputs[4]), preparationReceiptSHA256=sha(inputs[5]),
                  retainedHistorical136TailAuditSHA256=sha(prior_audit),
                  sourceSHA256={name: sha(ROOT / name) for name in sources},
                  inputSHA256={str(p.relative_to(ROOT)): sha(p) for p in inputs},
                  newAPIImplemented=False, globalHistoricalModelMutated=False,
                  gameRerun=False, gameFrameProduced=False, phoneUsed=False)
    try:
        current, previous, candidate = read(inputs[0]), read(inputs[2]), read(inputs[5])
        assert (report['captureReceiptSHA256'], report['preparationReceiptSHA256'],
                report['priorReceiptSHA256'], sha(prior_audit)) == (
                    CAPTURE_SHA256, CANDIDATE_SHA256, BEFORE_SHA256, PRIOR_AUDIT_SHA256)
        for folder, receipt in ((capture, current), (prior, previous), (prepared.parent, candidate)):
            core.verify_files(folder, receipt)
        assert current['stage'] == previous['stage'] == 'complete'
        assert current['status'] == previous['status'] == 'BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY'
        assert candidate['status'] == 'CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
        assert current['previousStartupReceiptSHA256'] == sha(inputs[2])
        assert current['preparedReceiptSHA256'] == sha(inputs[5])
        assert Path(current['preparationDirectory']).resolve() == prepared.parent
        assert current['gameSHA256'] == previous['gameSHA256']
        assert current['manifestSHA256'] == report['manifestSHA256']
        raw, before, manifest = current['result'], previous['result'], read(inputs[4])
        assert raw == read(inputs[1]) and before == read(inputs[3]) and len(before['apiTrace']) == FIRST
        assert current['artifactSHA256']['reentry.stdout'] == sha(inputs[1])
        assert previous['artifactSHA256']['reentry.stdout'] == sha(inputs[3])
        assert candidate['artifactSHA256']['prepared/manifest.json'] == report['manifestSHA256']
        assert candidate['manifestSHA256'] == report['manifestSHA256']
        assert current['localInputBinding'] == previous['localInputBinding']
        assert manifest['inputSHA256'] == current['gameSHA256']
        assert current['additionalBackendRecords'] == raw['apiTrace'][FIRST:]
        assert raw['status'] == 9 and raw['stopAddress'] == raw['resumeAddress'] == '0x140aa2ffb'
        assert raw['stopTarget'] == '0x0'
        assert current['apiDispatchDelta'] == END - FIRST == raw['apiCalls'] - before['apiCalls']
        assert current['nativeBudgetDelta'] == raw['nativeInstructions'] - before['nativeInstructions'] == 16790
        assert raw['nativeInstructions'] == 14504679395 and raw['apiCalls'] == 36402
        assert raw['interpreterInstructions'] == 0 and raw['observationWallLimitReached'] is False
        stop = manifest['operations'][str(0x140aa2ffb - 0x140000000)]
        assert stop['control'] == 'unsupported' and stop['codeWindowBoundary'] is True
        assert stop['bytes'] == stop['guardExpectedBytes'] == '488d058ee0' and stop['length'] == 5
        assert stop['successors'] == []
        assert (current['instructionCeiling'], current['nativeWallSeconds'], current['processDeadlineSeconds'],
                current['targetFollowupInstructions']) == (18000000000, 1485, 1500, 4000000)
        assert all(current[key] == previous[key] for key in (
            'instructionCeiling', 'nativeWallSeconds', 'processDeadlineSeconds', 'targetFollowupInstructions'))
        assert current['compiledRuntimeChanged'] is False
        assert current['compiledRuntimeSourceSHA256'] == previous['compiledRuntimeSourceSHA256']
        runtime = Path(current['actualCompiledSourceRoot']).resolve()
        assert runtime == BASE / 'registry-runtime-v2'
        assert all(sha(runtime / name) == value for name, value in current['compiledRuntimeSourceSHA256'].items())
        assert Path(candidate['preparationParentPath']).resolve() == context
        context_receipt = read(context / 'receipt.json'); core.verify_files(context, context_receipt)
        assert candidate['previousPreparationReceiptSHA256'] == previous['preparedReceiptSHA256'] == sha(context / 'receipt.json')
        assert candidate['captureReceiptSHA256'] == sha(inputs[2])
        context_manifest = read(context / 'prepared/manifest.json')
        assert sha(context / 'prepared/manifest.json') == previous['manifestSHA256'] == context_receipt['manifestSHA256']
        roots = read(prepared.parent / 'execution-entry-roots.json')
        assert roots == manifest['executionEntryRoots'] == context_manifest['executionEntryRoots']
        assert roots == read(context / 'execution-entry-roots.json')
        assert read(prepared.parent / 'options.json')['execution_entry_roots'] == roots
        assert manifest['returnSites'] == context_manifest['returnSites']
        inherited = ('offlineCompilerExtension', 'unsignedDiv32Extension', 'packedIntegerFloatSiteExtension',
                     'packedDoubleIntegerExtension', 'memoryUnpackExtension', 'signedDivMemory32Extension',
                     'capturedPackedIntFloatExtension')
        assert all(manifest[name] == context_manifest[name] for name in inherited)
        extension = manifest['declaredRetTransferExtension']
        assert extension == candidate['declaredRetTransferExtension']
        assert extension['returnSource'] == 0x140cf50c0 and extension['target'] == 0x1417f80e0
        assert extension['admittedReturnSources'] == [0x140cf50c0] and extension['onlyExactSource'] is True
        assert extension['globalReturnSitesUnchanged'] is True and extension['targetGuardOrder'] == 'after-ret-commit-next-dispatch'
        transfer_path = Path(candidate['declaredReturnQualificationPath']).resolve(); transfer_path.relative_to(BASE)
        assert transfer_path == transfer_root / 'receipt.json'
        assert sha(transfer_path) == candidate['declaredReturnQualificationSHA256'] == extension['qualificationSHA256']
        transfer = read(transfer_path); core.verify_files(transfer_path.parent, transfer)
        assert transfer['status'] == 'EXACT_DECLARED_RET_TRANSFER_MATCHES_INTEL_AND_CORE_WITH_SITE_LOCAL_POLICY_NOT_GAMEPLAY'
        assert extension['sourceSHA256'] == transfer['sourceSHA256'][extension['source']] == sha(ROOT / extension['source'])
        assert current['declaredReturnQualificationSHA256'] == sha(transfer_path)
        original_paths = []
        for item in current['localInputBinding']['files']:
            original = Path(item['localPreparationFile']).resolve(); original.relative_to(BASE)
            assert sha(original) == item['sha256'] and original.stat().st_size == item['bytes']
            original_paths.append(original)
        context_inputs = [context / 'receipt.json', context / 'prepared/manifest.json',
                          context / 'execution-entry-roots.json', prepared.parent / 'execution-entry-roots.json',
                          prepared.parent / 'options.json', transfer_path, *original_paths,
                          *(runtime / name for name in current['compiledRuntimeSourceSHA256'])]
        report['inputSHA256'].update({str(path.relative_to(ROOT)): sha(path) for path in context_inputs})
        report.update(contextRootCatalogBound=True, sevenInheritedScopesAndLocalRetPolicyUnchanged=True,
                      originalLocalInputsBoundWithoutFullGameIntegrityClaim=True,
                      unchangedCompiledRuntimeAndExecutionBoundsBound=True,
                      declaredReturnQualificationReceiptBoundOnly=True,
                      currentStopRemainsUnsupported=True)
        retained = read(prior_audit); core.verify_files(prior_audit.parent, retained)
        assert retained['status'] == STATUS and retained['records'] == 136
        assert retained['retainedPrefixRecords'] == FIRST
        assert current['retainedAPITailAuditSHA256'] == sha(prior_audit)
        assert retained['captureReceiptSHA256'] == sha(prior / 'receipt.json')
        assert all(sha(ROOT / name) == digest for name, digest in retained['inputSHA256'].items())
        canonical = core.digest(core.encoded(raw))
        report['proof'] = validate(raw, manifest)
        report['isolatedSelfComparison'] = records(raw, raw, manifest)
        report['prior35595RecordsCompared'] = previous_compare(before, prefix(raw, FIRST), manifest)
        assert json.loads(json.dumps(report['prior35595RecordsCompared'], allow_nan=False)) == current['comparison']
        report.update(controls(raw, before, manifest))
        assert core.digest(core.encoded(raw)) == canonical
        assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
        assert all(sha(ROOT / name) == digest for name, digest in report['inputSHA256'].items())
        report.update(status=STATUS, rawCanonicalSHA256=canonical, rawEvidenceModified=False,
                      historical136TailAuditRetainedThroughCurrentFullComparison=True,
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
