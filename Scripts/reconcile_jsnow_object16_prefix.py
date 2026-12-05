#!/usr/bin/env python3
"""Compare only the complete retained Object16 prefix; keep full trace incomplete.

No guest execution, runtime change or repair of the historical receipt occurs.
The existing replay contracts receive an explicitly scoped in-memory prefix view.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True

import check_jsnow_constructor_batch_model as core
from replay_jsnow_object16 import compare_prefix, compare_tail
from check_jsnow_field_reset_api_tail import records as compare56
from check_jsnow_record_array_api_tail import records as compare593
from check_jsnow_empty_format_api_tail import records as compare180
from check_jsnow_leap_year_api_tail import records as compare585
from audit_jsnow_known_api_tail import model
# Preload the two lazy imports in compare_prefix so their complete retained
# dependency closure is source-bound before any records are compared.
import jsnow_virtual_range_prefix
import check_jsnow_initializer_api_tail

ROOT, BASE = core.ROOT, core.BASE
CAPTURE = BASE/'gta-object16-startup-v1'
PRIOR = BASE/'gta-leap-year-startup-v2'
PREPARATION = BASE/'gta-object16-code-v1'
OUTPUT = BASE/'object16-prefix-reconciliation-v1.json'
COUNT, CAPACITY = 32506, 32768
STATUS = 'PRIOR_PREFIX_ONLY_COMPARED_FULL_TRACE_INCOMPLETE_NOT_GAMEPLAY'


def require(value, reason):
    if not value:
        raise ValueError(reason)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def bound_json(path, expected=None):
    data = Path(path).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    require(expected is None or digest == expected, 'input-digest:'+str(path))
    return json.loads(data), digest


def complete_prefix(raw, count, source_truncated):
    """Never clear truncation before proving a complete numbered prefix exists."""
    require(type(count) is int and count > 0, 'positive-prefix-count')
    require(type(source_truncated) is bool and raw.get('apiTraceTruncated') is source_truncated,
            'source-truncation-flag')
    trace = raw.get('apiTrace')
    require(type(trace) is list and len(trace) >= count, 'short-or-absent-prefix')
    for index in range(count):
        record = trace[index]
        require(type(record) is dict and type(record.get('call')) is int and record['call'] == index+1,
                'gapped-duplicated-or-reordered-prefix:'+str(index+1))
    return dict(raw, apiTrace=trace[:count], apiTraceTruncated=False,
                apiTracePrefixProjection=dict(firstRecord=1, lastRecord=count,
                    sourceTraceTruncated=source_truncated, sourceRetainedRecords=len(trace),
                    completeWithinPrefix=True, fullTraceComplete=False,
                    flagFalseMeaning='Only this explicitly bounded contiguous prefix is complete'))


def prefix_digest(raw, count):
    digest = hashlib.sha256()
    encoder = json.JSONEncoder(sort_keys=True, separators=(',', ':'))
    for record in raw['apiTrace'][:count]:
        for fragment in encoder.iterencode(record):
            digest.update(fragment.encode())
        digest.update(b'\n')
    return digest.hexdigest()


def structural_controls():
    owned = dict(apiTraceTruncated=True, apiTrace=[dict(call=i) for i in range(1, 5)])
    projected = complete_prefix(owned, 4, True)
    require(owned['apiTraceTruncated'] is True and projected['apiTraceTruncated'] is False,
            'owned-projection-must-not-mutate-source')
    rejected = []
    def reject(name, raw, count=4, truncated=True):
        try:
            complete_prefix(raw, count, truncated)
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError('invalid prefix admitted:'+name)
    reject('short-prefix', dict(owned, apiTrace=owned['apiTrace'][:3]))
    reject('gapped-prefix', dict(owned, apiTrace=[dict(call=i) for i in (1, 2, 4, 5)]))
    reject('duplicated-prefix-record', dict(owned, apiTrace=[dict(call=i) for i in (1, 2, 2, 4)]))
    reject('reordered-prefix', dict(owned, apiTrace=[dict(call=i) for i in (1, 3, 2, 4)]))
    reject('boolean-record-number', dict(owned, apiTrace=[dict(call=True), *owned['apiTrace'][1:]]))
    reject('source-flag-cleared', dict(owned, apiTraceTruncated=False))
    reject('trace-not-array', dict(owned, apiTrace=None))
    reject('boolean-prefix-bound', owned, count=True)
    return dict(ownedCompletePrefixAccepted=True, ownedSourceFlagPreserved=True,
                rejectedControls=rejected, fullTraceValidationClaimed=False)


def observer_proof(capture, previous, evidence):
    require(capture['diagnosticObserverCapacity'] == CAPACITY, 'observer-capacity-receipt')
    require(capture['compiledObserverSourceSHA256'] == previous['compiledObserverSourceSHA256'],
            'observer-changed-from-prior')
    texts = {}
    for key, suffix in [('header', 'h'), ('source', 'c')]:
        name = 'runtime-sources/Tests/PreparedStartupObserverExpanded.'+suffix
        path = CAPTURE/name
        digest = sha(path)
        require(digest == capture['artifactSHA256'][name] == capture['compiledObserverSourceSHA256'][key],
                'compiled-observer-source-binding:'+key)
        evidence[str(path.relative_to(ROOT))] = digest
        texts[key] = path.read_text()
    source = texts['source']
    capacity_branch = '''    if(observer->count>=JN_STARTUP_API_LIMIT) {
        observer->truncated=1;
        /* Trace exhaustion must never disable the explicitly selected barrier. */
        if(withhold)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,target);
        return observer->backend.invoke(observer->backend.context,cpu,target);
    }
    JNStartupAPICall *call=observer->calls+observer->count++;'''
    require(source.count(capacity_branch) == 1, 'observer-append-before-capacity-contract')
    require(source.count('observer->count++') == 1 and source.count('memset(observer,0,sizeof(*observer))') == 1,
            'observer-append-and-session-reset-shape')
    require('#define JN_STARTUP_API_LIMIT 32768U' in texts['header'], 'compiled-observer-capacity')
    require('for(unsigned index=0;index<observer->count;index++)' in source and
            'index+1,(unsigned long long)call->ip' in source,
            'observer-array-order-numbering')
    return dict(frozenCompiledObserverComparedToPrior=True, capacity=CAPACITY,
                appendOnlyUntilCapacity=True, exhaustionLeavesStoredPrefixIntact=True,
                printedCallNumberIsStoredArrayIndexPlusOne=True,
                basis='Bound compiled observer source: capacity branch, single append, array-order printer',
                missingRecordValuesOrCountInferred=False)


def compare_contracts(before, after, manifest, counts):
    # Exact contract functions and interval boundaries used by the retained
    # replay_jsnow_object16.py comparison. No validator or globals are changed.
    _, compare7 = model(30556, counts['next7'])
    _, compare314 = model(30563, counts['next314'])
    _, compare390 = model(30877, counts['next390'])
    _, compare417 = model(31267, counts['next417'])
    _, compare3 = model(31864, counts['next3'])
    _, compare4 = model(31867, counts['next4'])
    _, compare2 = model(31871, counts['next2'])
    _, compare48 = model(31873, counts['next48'])
    prefix = lambda value, count: dict(value, apiTrace=value['apiTrace'][:count])
    comparisons = dict(earlier29654=compare_prefix(before, after, manifest))
    for name, end, compare in [
        ('next253', 29907, compare_tail), ('next56', 29963, compare56),
        ('next593', 30556, compare593), ('next7', 30563, compare7),
        ('next314', 30877, compare314), ('next390', 31267, compare390),
        ('next417', 31684, compare417), ('next180', 31864, compare180),
        ('next3', 31867, compare3), ('next4', 31871, compare4),
        ('next2', 31873, compare2), ('next48', 31921, compare48),
        ('next585', COUNT, compare585)]:
        comparisons[name] = compare(prefix(before, end), prefix(after, end), manifest)
    return comparisons


def contract_sources(capture):
    sources, bindings = {}, {}
    for module in list(sys.modules.values()):
        filename = getattr(module, '__file__', None)
        if not filename:
            continue
        path = Path(filename).resolve()
        if not path.is_relative_to(ROOT/'Scripts') or path.suffix != '.py':
            continue
        name = str(path.relative_to(ROOT))
        sources[name] = sha(path)
        if path == Path(__file__).resolve():
            continue
        expected = capture['sourceSHA256'].get(name)
        if expected is not None:
            require(sources[name] == expected, 'retained-contract-source:'+name)
            bindings[name] = 'capture.sourceSHA256'
        else:
            frozen = 'runtime-sources/'+name
            require(sources[name] == capture['artifactSHA256'][frozen] == sha(CAPTURE/frozen),
                    'retained-frozen-contract-source:'+name)
            bindings[name] = 'capture.artifactSHA256/'+frozen
    return sources, bindings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    output = parser.parse_args().output.resolve()
    require(output == OUTPUT and not output.exists(), 'fresh-fixed-supplemental-output-required')
    report = dict(schema='jsnow.object16-prefix-reconciliation/1', status='INCOMPLETE',
                  originalReceiptChanged=False, historicalModelsChanged=False,
                  rawEvidenceModified=False, fullTraceComplete=False, fullIntegrationQualified=False,
                  uncapturedRecordsAudited=False, retainedPostPrefixRecordsAudited=False,
                  guestExecuted=False, gameFrameProduced=False, gameplayQualified=False,
                  phoneUsed=False, wholeWindowsOracle=False, copiedResizePayloadQualified=False)
    evidence = {}
    def load(path, expected=None):
        value, digest = bound_json(path, expected)
        evidence[str(path.relative_to(ROOT))] = digest
        return value
    try:
        capture = load(CAPTURE/'receipt.json')
        previous = load(PRIOR/'receipt.json', capture['previousStartupReceiptSHA256'])
        recipe = load(PREPARATION/'receipt.json', capture['preparedReceiptSHA256'])
        require(capture['status'] == 'INCOMPLETE' and capture['failure'] == 'AssertionError: ' and
                capture['stage'] == 'guest-stopped-post-stop-diagnostics', 'retained-failure-identity')
        require('comparison' not in capture, 'failed-run-did-not-complete-comparison')
        require(previous['status'] == 'ORIGINAL_GTA_LEAP_YEAR_CONTINUATION_OBSERVED_NOT_GAMEPLAY' and
                previous['stage'] == 'complete' and previous['comparison']['all31921PriorAPIRecordsCompared'],
                'prior-completed-calendar-identity')
        require(recipe['status'] == 'MATCHED_CURRENT_OBJECT16_WITH_EXISTING_EMITTERS_PREPARED_NOT_EXECUTED' and
                recipe['captureReceiptSHA256'] == capture['previousStartupReceiptSHA256'], 'preparation-ancestry')
        require(capture['manifestSHA256'] == recipe['manifestSHA256'] and
                capture['gameSHA256'] == previous['gameSHA256'], 'capture-preparation-title-identity')
        qualification = load(BASE/'object16-qualified-v1/receipt.json', capture['object16QualificationSHA256'])
        require(qualification['preparationReceiptSHA256'] == capture['preparedReceiptSHA256'] and
                qualification['status'] == 'CURRENT_OBJECT16_INITIALIZER_INTEL_STATE_ROUTING_AND_ARM64_QUALIFIED_NOT_GAMEPLAY',
                'object16-qualification-identity')
        raw = load(CAPTURE/'reentry.stdout', capture['artifactSHA256']['reentry.stdout'])
        before = load(PRIOR/'reentry.stdout', previous['artifactSHA256']['reentry.stdout'])
        require(raw == capture.pop('result') and before == previous.pop('result'), 'exact-raw-main-result-equality')
        require(raw['apiTraceTruncated'] is True and before['apiTraceTruncated'] is False,
                'raw-truncation-flags-must-remain-explicit')
        require(len(raw['apiTrace']) == CAPACITY and len(before['apiTrace']) == COUNT,
                'retained-prefix-and-capacity-counts')
        require(raw['status'] == 10 and raw['resumeAddress'] == '0x140746c34' and
                raw['nativeInstructions'] == 14504281463 and raw['apiCalls'] == 32922,
                'actual-object16-terminal-result')
        require(raw['interpreterInstructions'] == 0 and raw['observationWallLimitReached'] is False and
                raw['instructionCeiling'] == 18000000000 and raw['followupInstructionLimit'] == 4000000,
                'unchanged-execution-observation-bounds')
        require(before['status'] == 10 and before['resumeAddress'] == '0x140813d5c', 'prior-terminal-boundary')
        for key in ('instructionCeiling', 'nativeWallSeconds', 'processDeadlineSeconds', 'targetFollowupInstructions'):
            require(capture[key] == previous[key], 'execution-bound-changed:'+key)
        replayer = ROOT/'Scripts/replay_jsnow_object16.py'
        require(sha(replayer) == capture['sourceSHA256']['Scripts/replay_jsnow_object16.py'], 'failure-source-binding')
        require(replayer.read_text().count("assert not raw['interpreterInstructions'] and not raw['apiTraceTruncated']") == 1,
                'exact-failed-truncation-assertion')
        observer = observer_proof(capture, previous, evidence)
        # Number every retained record structurally, but audit API semantics only
        # through COUNT. This does not reconstruct anything after capacity.
        complete_prefix(raw, CAPACITY, True)
        left, right = complete_prefix(before, COUNT, False), complete_prefix(raw, COUNT, True)
        digests = dict(prior=prefix_digest(before, COUNT), current=prefix_digest(raw, COUNT))
        proof_specs = [
            ('next7', 'header-initializer-api-tail-qualified-v1.json', 'apiTailQualificationSHA256'),
            ('next390', 'settings-tail-api-tail-qualified-v1.json', 'known390TailQualificationSHA256'),
            ('next417', 'word-initializer-api-tail-qualified-v1.json', 'known417TailQualificationSHA256'),
            ('next180', 'empty-format-api-tail-qualified-v2.json', 'extended180TailQualificationSHA256'),
            ('next3', 'conditional-lock-api-tail-qualified-v1.json', None),
            ('next4', 'hash-insert-api-tail-qualified-v1.json', 'previousInsertionTailQualificationSHA256'),
            ('next2', 'conditional-unlock-api-tail-qualified-v1.json', 'previousUnlockTailQualificationSHA256'),
            ('next48', 'hash-lookup-api-tail-qualified-v1.json', 'previousLookupTailQualificationSHA256'),
            ('next585', 'leap-year-api-tail-qualified-v2.json', 'previousCalendarTailQualificationSHA256')]
        counts = {}
        for name, filename, key in proof_specs:
            proof = load(BASE/filename, capture[key] if key else None)
            if name in ('next7', 'next390', 'next417', 'next3', 'next4', 'next2', 'next48'):
                counts[name] = proof['functionCounts']
                require(counts[name] == previous['comparison'][name]['functionCounts'], 'prior-contract-counts:'+name)
            if name == 'next585':
                require(proof['captureReceiptSHA256'] == capture['previousStartupReceiptSHA256'] and proof['records'] == 585,
                        'calendar-tail-proof-binding')
        extended = load(BASE/'gta-extended-header-reconciled-v1/receipt.json')
        counts['next314'] = extended['knownTailProof']['functionCounts']
        require(counts['next314'] == previous['comparison']['next314']['functionCounts'], 'prior-314-count-binding')
        manifest = load(PREPARATION/'prepared/manifest.json', capture['manifestSHA256'])
        require(manifest['inputSHA256'] == capture['gameSHA256'] and
                manifest['reachableInstructions'] == 124992, 'actual-prepared-manifest')
        sources, source_bindings = contract_sources(capture)
        report['comparison'] = compare_contracts(left, right, manifest, counts)
        require(contract_sources(capture)[0] == sources, 'contract-import-closure-changed')
        controls = structural_controls()
        for name, changes in [('actual-prefix-unhandled-last-record', dict(handled=0)),
                              ('actual-prefix-wrong-last-import-target', dict(target='0x0'))]:
            trace = right['apiTrace'].copy()
            trace[-1] = dict(trace[-1], **changes)
            altered = dict(right, apiTrace=trace)
            try:
                compare585(left, altered, manifest)
            except (ValueError, AssertionError, KeyError, TypeError):
                controls['rejectedControls'].append(name)
            else:
                raise AssertionError('altered captured prefix accepted:'+name)
        require(digests == dict(prior=prefix_digest(before, COUNT), current=prefix_digest(raw, COUNT)) and
                raw['apiTraceTruncated'] is True and before['apiTraceTruncated'] is False,
                'models-mutated-source-evidence')
        require(all(sha(ROOT/name) == digest for name, digest in sources.items()), 'source-changed-during-comparison')
        require(all(sha(ROOT/name) == digest for name, digest in evidence.items()), 'evidence-changed-during-comparison')
        report.update(status=STATUS, comparedRecords=COUNT, all32506PriorAPIRecordsComparedWithinExplicitPrefix=True,
            rawCaptureStatus=capture['status'], rawCaptureStage=capture['stage'], rawCaptureFailure=capture['failure'],
            rawTraceTruncated=True, rawRetainedRecords=CAPACITY, rawRetainedAfterComparedPrefix=CAPACITY-COUNT,
            rawResultExactlyMatchesBoundReentryStdout=True, missingTailValues=None, missingTailRecordCount=None,
            fullTraceValidationPassed=False, retainedFailurePreserved=True,
            scope=dict(firstRecord=1, lastRecord=COUNT, completeWithinPrefix=True,
                sourceTraceTruncated=True, validatorViewTraceTruncated=False,
                projectionOnly=True, projectionPersistedAsRawEvidence=False,
                reason='Frozen observer appends until capacity; complete call numbers 1..32506 are retained',
                exclusions=['Records after 32506 are not semantically audited',
                            'Records absent after capacity are not reconstructed or audited',
                            'No complete Object16 integration, startup, scene or gameplay claim']),
            observerPrefixSemantics=observer, prefixCanonicalSHA256=digests,
            controls=controls, evidenceSHA256=evidence, sourceSHA256=sources,
            retainedContractSourceBindings=source_bindings,
            rawBoundary=dict(status=raw['status'], resumeAddress=raw['resumeAddress'],
                nativeInstructions=raw['nativeInstructions'], apiCalls=raw['apiCalls']))
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        report['evidenceSHA256'] = evidence
        raise
    finally:
        output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({key:report[key] for key in ('status', 'comparedRecords', 'rawTraceTruncated', 'rawRetainedRecords')}))


if __name__ == '__main__':
    main()
