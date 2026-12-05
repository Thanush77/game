"""Reuse one exact sealed API-baseline validation, never a new-run comparison.

The fixed baseline has 35,452 handled records. No API model, compiler, guest,
decoder, runtime session, device or network operation is invoked here. A future
observer must still compare its entire new trace and shared snapshots normally.
"""
import json
from pathlib import Path

import check_jsnow_constructor_batch_model as core

ROOT, BASE = core.ROOT, core.BASE
BASELINE = BASE / 'gta-scalar-initializer-startup-v1'
PARENT = BASE / 'gta-observed-scalar-initializer-code-v1'
CANDIDATE = BASE / 'gta-observed-array-compactor-code-v1'
TAIL = BASE / 'scalar-initializer-api-tail-audited-v1.json'
BODY = BASE / 'array-compactor-candidate-audit-v1.json'
RUNTIME = BASE / 'registry-runtime-v2'
EXTENSIONS = ('offlineCompilerExtension', 'unsignedDiv32Extension', 'packedIntegerFloatSiteExtension',
    'packedDoubleIntegerExtension', 'memoryUnpackExtension', 'signedDivMemory32Extension',
    'capturedPackedIntFloatExtension')
ANCHORS = {TAIL: 'eb9f106b07f0237cffb22d21d324771d7be09052edd86b09d9d008f67b93f5c8',
    BODY: 'd21141b9ea2924e0acc385380ee0996b19c8d23c54be2037b91a341039463908',
    RUNTIME / 'runtime-manifest.json': 'c06256d1101f20fd6a7504ae34165c2b351c7c6d6ff7614f68f0a4051c4a3a53'}
SOURCE_NAMES = ('Scripts/jsnow_sealed_baseline_validation.py',
    'Scripts/check_jsnow_sealed_baseline_validation.py', 'Scripts/check_jsnow_constructor_batch_model.py')
QUALIFICATION_STATUS = 'EXACT_SEALED_BASELINE_CACHE_OWNED_CORRUPTIONS_CHECKED_NOT_NEW_RUN_QUALIFICATION'
STATUS = 'EXACT_SEALED_BASELINE_VALIDATION_REUSED_NOT_NEW_RUN_QUALIFICATION'


class CacheRejected(ValueError):
    pass


def require(value, reason):
    if not value:
        raise CacheRejected(reason)


def _path(name, folder=ROOT):
    path = (folder / name).resolve()
    path.relative_to(folder.resolve())
    return path


def _projection(manifest, sites):
    # Keep only the metadata read by the frozen API validators, plus the exact
    # runtime/compiler/image/root/scope invariants. Do not copy the 127K graph.
    result = {name: manifest[name] for name in ('imports', 'inputSHA256', 'sourceSHA256',
        'binaryAssets', 'executionEntryRoots', 'preparedInstructionGuardVersion', *EXTENSIONS)}
    result['operations'] = {site: manifest['operations'][site] for site in sites}
    result['operationCount'] = len(manifest['operations'])
    return result


def _load(baseline_raw=None):
    """Private real-file intake; the checker mutates only its returned owned view."""
    for path, expected in ANCHORS.items():
        require(core.sha(path) == expected, 'sealed-anchor:' + path.name)
    records = {'baseline': core.read(BASELINE / 'receipt.json'),
        'parent': core.read(PARENT / 'receipt.json'), 'candidate': core.read(CANDIDATE / 'receipt.json'),
        'tail': core.read(TAIL), 'body': core.read(BODY),
        'runtime': core.read(RUNTIME / 'runtime-manifest.json')}
    embedded = records['baseline'].pop('result')
    embedded_canonical = core.digest(core.encoded(embedded))  # includes trailing newline
    raw = core.read(BASELINE / 'reentry.stdout') if baseline_raw is None else baseline_raw
    del embedded
    sites = {str(int(call['ip'], 16) - 0x140000000) for call in raw['apiTrace']}
    old = _projection(core.read(PARENT / 'prepared/manifest.json'), sites)
    new = _projection(core.read(CANDIDATE / 'prepared/manifest.json'), sites)
    return dict(records=records, raw=raw, embeddedCanonicalSHA256=embedded_canonical,
        old=old, new=new, sources={name: core.sha(ROOT / name) for name in SOURCE_NAMES})


def _bindings(view):
    """Every recorded source/input/evidence/artifact digest remains authoritative."""
    records = view['records']
    paths = {'baseline': BASELINE / 'receipt.json', 'parent': PARENT / 'receipt.json',
        'candidate': CANDIDATE / 'receipt.json', 'tail': TAIL, 'body': BODY,
        'runtime': RUNTIME / 'runtime-manifest.json'}
    bindings = dict(ANCHORS)

    def add(path, expected):
        path = path.resolve()
        path.relative_to(ROOT)
        require(path not in bindings or bindings[path] == expected, 'conflicting-file-binding:' + str(path))
        bindings[path] = expected

    # These are independently sealed edges, rather than hashes chosen by the
    # in-memory baseline/current-manifest projection being validated.
    tail, body = records['tail'], records['body']
    add(paths['baseline'], tail['captureReceiptSHA256'])
    add(paths['parent'], tail['preparationReceiptSHA256'])
    for name in ('baseline', 'parent', 'candidate', 'tail', 'body', 'runtime'):
        record, folder = records[name], paths[name].parent
        for field in ('sourceSHA256', 'inputSHA256', 'evidenceSHA256'):
            for filename, expected in record.get(field, {}).items():
                add(_path(filename), expected)
        for filename, expected in record.get('artifactSHA256', {}).items():
            add(_path(filename, folder), expected)
    for name, expected in view['sources'].items():
        add(_path(name), expected)
    for name, expected in records['baseline']['compiledRuntimeSourceSHA256'].items():
        add(_path(name, RUNTIME), expected)
    require(paths['candidate'] in bindings, 'candidate-receipt-edge-missing')
    return bindings


def _validate(view, digest=core.sha):
    """Pure contract seam with an owned digest reader; public reuse uses real SHA."""
    bindings = _bindings(view)
    for path, expected in bindings.items():
        require(digest(path) == expected, 'file-digest:' + str(path.relative_to(ROOT)))
    r, raw, old, new = view['records'], view['raw'], view['old'], view['new']
    before, parent, candidate, tail, body, runtime = [r[name] for name in
        ('baseline', 'parent', 'candidate', 'tail', 'body', 'runtime')]
    require(before['stage'] == 'complete' and before['status'] == 'BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY', 'baseline-status')
    require(raw['apiTraceTruncated'] is False and len(raw['apiTrace']) == 35452, 'exact-baseline-count')
    require(raw['status'] == 10 and raw['stopAddress'] == raw['resumeAddress'] == '0x140a5cccc', 'exact-baseline-stop')
    canonical = core.digest(core.encoded(raw))
    require(canonical == view['embeddedCanonicalSHA256'] == tail['rawCanonicalSHA256'], 'canonical-baseline-raw-including-newline')
    require(tail['status'] == 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY', 'tail-status')
    require(tail['records'] == 32 and tail['firstNewRecord'] == 35421 and tail['retainedPrefixRecords'] == 35452, 'tail-extent')
    require(sum(tail['functionCounts'].values()) == 32, 'tail-counts')
    require(tail['prior35420RecordsCompared']['allPriorAPIRecordsCompared'] is True and
        tail['prior35420RecordsCompared']['priorAPIRecordsCompared'] == 35420, 'retained-prefix-proof')
    require(tail['prior35420RecordsCompared'] == before['comparison'], 'saved-retained-comparison')
    require(tail['isolatedSelfComparison']['records'] == 32 and
        tail['isolatedSelfComparison']['knownRecordComparison']['recordsWithRawDifferences'] == 0, 'sealed-tail-self-comparison')
    require(before['apiDispatchDelta'] == 32 and before['additionalBackendRecords'] == raw['apiTrace'][35420:], 'baseline-tail-link')
    old_path, new_path = PARENT / 'prepared/manifest.json', CANDIDATE / 'prepared/manifest.json'
    old_sha, new_sha = bindings[old_path], bindings[new_path]
    require(tail['manifestSHA256'] == before['manifestSHA256'] == parent['manifestSHA256'] == old_sha, 'old-manifest-binding')
    require(candidate['manifestSHA256'] == new_sha, 'new-manifest-binding')
    require(before['preparedReceiptSHA256'] == tail['preparationReceiptSHA256'] == candidate['previousPreparationReceiptSHA256'] == bindings[PARENT / 'receipt.json'], 'parent-receipt-binding')
    require(candidate['captureReceiptSHA256'] == tail['captureReceiptSHA256'] == bindings[BASELINE / 'receipt.json'], 'capture-receipt-binding')
    require(Path(before['preparationDirectory']).resolve() == PARENT and
        Path(candidate['preparationParentPath']).resolve() == PARENT, 'fixed-parent-path')
    require(body['status'] == 'BATCH_COVERAGE_PRIOR_SEMANTICS_AND_GUARDED_BYTES_AUDITED_NOT_RUNTIME_QUALIFIED', 'body-audit-status')
    require(body['evidenceSHA256'][str(old_path.relative_to(ROOT))] == old_sha and
        body['evidenceSHA256'][str(new_path.relative_to(ROOT))] == new_sha, 'body-audit-manifest-edges')
    require(body['priorSupportedOperationSemanticsUnchanged'] is True and
        body['priorSupportedBodiesByteCompared'] == 125819 and body['inheritedExplicitStopsPreserved'] == 10, 'prior-body-audit')
    require(body['capturedArrayCompactorInstructions'] == 17 and body['capturedArrayCompactorBytes'] == 59, 'body-audit-scope')
    require(old['imports'] == new['imports'] and len(old['imports']) == 445, 'exact-full-import-table')
    sites = {str(int(call['ip'], 16) - 0x140000000) for call in raw['apiTrace']}
    require(set(old['operations']) == set(new['operations']) == sites and len(sites) == 102, 'exact-dispatch-site-set')
    require(all(old['operations'][site] == new['operations'][site] for site in sites), 'exact-dispatch-operation-metadata')
    require(old['inputSHA256'] == new['inputSHA256'] == before['gameSHA256'], 'original-input-binding')
    for key in ('sourceSHA256', 'binaryAssets', 'executionEntryRoots', 'preparedInstructionGuardVersion'):
        require(old[key] == new[key], 'unchanged-manifest:' + key)
    require(all(old[name] == new[name] for name in EXTENSIONS), 'all-seven-scopes-unchanged')
    require(candidate['inheritedExtensionMetadata'] == {name: old[name] for name in EXTENSIONS}, 'recipe-scope-binding')
    require(body['inheritedExtensionMetadataByteIdentical'] and body['inheritedExtensionCount'] == 7 and
        candidate['allInheritedExtensionsByteIdentical'], 'scope-audit')
    require(candidate['instructionEmittersChanged'] is False and candidate['emitterScopesChanged'] is False and
        candidate['runtimeChanged'] is False and parent['runtimeChanged'] is False and body['runtimeChanged'] is False, 'unchanged-emitter-runtime-policy')
    require(candidate['entryRootsChanged'] is False and candidate['executionBoundsChanged'] is False, 'unchanged-roots-and-bounds')
    require(Path(before['actualCompiledSourceRoot']).resolve() == RUNTIME and
        before['compiledRuntimeSourceSHA256'] == runtime['runtimeSHA256'], 'exact-frozen-runtime-sources')
    return dict(status=STATUS, validationKind='cached-exact-baseline-only', baselineValidationReused=True,
        baselineRawCanonicalSHA256=canonical, canonicalEncodingIncludesTrailingNewline=True,
        baselineReceiptSHA256=bindings[BASELINE / 'receipt.json'], retainedPrefixRecords=35452,
        sealedTailAuditSHA256=ANCHORS[TAIL], candidateBodyAuditSHA256=ANCHORS[BODY],
        parentManifestSHA256=old_sha, candidateManifestSHA256=new_sha,
        dispatchOperationCount=102, fullImportCount=445, inheritedExtensionCount=7,
        recomputedAPIComparison=False, newRunEvidenceValidated=False,
        fullNewRunAPIComparisonRequired=True, fullNewRunSnapshotComparisonRequired=True,
        runtimeRoot=str(RUNTIME), runtimeSourceSHA256=before['compiledRuntimeSourceSHA256'],
        guestExecuted=False, gameExecuted=False, phoneUsed=False, performanceImprovementMeasured=False)


def reuse(qualification_path, baseline_raw):
    """Require the fresh owned qualifier and exact baseline; never accept newRaw."""
    path = Path(qualification_path).resolve()
    path.relative_to(BASE)
    proof = core.read(path)
    require(proof['schema'] == 'jsnow.sealed-baseline-cache-qualification/1' and
        proof['status'] == QUALIFICATION_STATUS, 'cache-qualification-required')
    require(proof['fullNewRunAPIComparisonRequired'] and proof['fullNewRunSnapshotComparisonRequired'] and
        proof['newRunEvidenceValidated'] is False, 'qualification-scope')
    require(proof['ownedControlCount'] == len(proof['ownedChecks']) == 43 and
        proof['ownedRejectedControls'] == sum(row['rejected'] for row in proof['ownedChecks']) == 42,
        'owned-qualification-controls')
    core.verify_files(path.parent, proof)
    for name, expected in proof['inputSHA256'].items():
        require(core.sha(_path(name)) == expected, 'qualification-input-digest:' + name)
    view = _load(baseline_raw)
    require(view['sources'] == proof['sourceSHA256'], 'cache-source-qualification-binding')
    require({str(name.relative_to(ROOT)): value for name, value in _bindings(view).items()} ==
        proof['inputSHA256'], 'exact-qualified-file-set')
    result = _validate(view)
    require(result == proof['rootValidation'], 'exact-qualified-baseline-result')
    return result
