#!/usr/bin/env python3
"""Plan the exact paired 26-byte vtable-object initializer at the reached missing window.

This is a bounded original-Mac-first-scene dependency. Only its first address
was reached; checked ordinary loads/stores must read actual replay state.
"""
import argparse
from bisect import bisect_left, bisect_right
import copy
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
import plan_jsnow_captured_frontiers as retained
from plan_jsnow_stopped_signed_div_memory import verify
from prepare_jsnow_signed_div_memory_batch import signed_proof, conversion_proof
from plan_jsnow_stopped_cross_window_body import inherited_transfer, ALL_EXTENSIONS as PRIOR_EXTENSIONS, ORIGINAL_CONTEXT, ORIGINAL_CAPTURE
from plan_jsnow_stopped_sqrt_body import sqrt_proof, SQRT_SOURCE
from jsnow_sqrt_body_startup_prefix import compare as previous_compare, AUDIT as PREVIOUS_AUDIT
from jsnow_scalar_object_startup_prefix import compare, AUDIT
from jsnow_post_stop_requests import DECODER, DECODER_SHA256, _paired_spans, _captured, _StreamDecoder

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
IMAGE, SITE, FIRST, PREFIX = 0x140000000, 0x140bc48a0, 36580, 36719
PARENT = BASE / 'gta-observed-scalar-object-code-v1'
CAPTURE = BASE / 'gta-scalar-object-startup-v2'
BEFORE = BASE / 'gta-sqrt-body-startup-v1'
CAPTURE_SHA256 = '6c28e4c1d59383c5c8db5b0236511cd77f542200e8f7a2b4f6fe24e4d643bfe6'
PARENT_SHA256 = '0618bad6ecf25ee6086bf282dbef476be225839d1b52523d13008508156684ea'
ALL_EXTENSIONS = PRIOR_EXTENSIONS + ('capturedSqrtPSExtension',)
FORMS = ('488d05d9d7e900', '488901', '33c0', '894108', '48894118', '894120', '488bc1', 'c3')
from jsnow_initializer_capacity_profile import window_profile, PROFILE_METADATA, PROFILE_SOURCE, CAPACITY_SOURCE


def validate_windows(pe, sources, operations, windows, old_windows, provenance):
    """Retain the old validator's checks; only this local count bound is 1024.

    Existing rows keep their own authenticated provenance. Exactly one complete
    26-byte disjoint window uses the new ledger digest. Global CAPS is untouched.
    """
    require = retained.require
    require(len(old_windows) == 513 and len(windows) == 514, 'exact-window-count')
    require(type(provenance) is str and re.fullmatch('[0-9a-f]{64}', provenance), 'ledger-digest-format')
    union = retained.union_sources(sources)
    expected = [(a + pe.base, data, '/validated-source-union') for a, data in union]
    starts, ends, values, kept, added = [], [], [], [], []
    old_by_rva = {row['rva']: row for row in old_windows}
    require(len(old_by_rva) == 513, 'old-window-rvas')
    last = -1
    for window in windows:
        require(set(window) == {'rva', 'hex', 'provenanceSHA256'}, 'window-fields')
        at, text = window['rva'], window['hex']
        require(type(at) is int and type(text) is str and re.fullmatch('[0-9a-f]+', text) and len(text) % 2 == 0, 'window-canonical-range')
        data = bytes.fromhex(text)
        require(1 <= len(data) <= 4096, 'window-byte-cap')
        retained.image_range(pe, pe.base + at, len(data)); pe.read(at, len(data), 5)
        require(at >= last, 'window-overlap')
        if at in old_by_rva:
            require(window == old_by_rva[at], 'old-window-changed'); kept.append(window)
        else:
            require(at == SITE - pe.base and text == ''.join(FORMS) and window['provenanceSHA256'] == provenance, 'new-window-scope')
            added.append(window)
        require(_captured(expected, pe.base + at, len(data)) == data, 'invented-or-changed-window-bytes')
        starts.append(at); last = at + len(data); ends.append(last); values.append(data)
    require(kept == old_windows and len(added) == 1, 'old-window-order-or-new-count')
    require(sum(map(len, values)) == sum(len(data) for _, data in union) == 1695927, 'source-union-not-preserved')
    require(sum(map(len, values)) <= 2097152, 'captured-byte-cap')
    guarded = supported = 0
    for address, op in operations.items():
        lo, hi = int(address), int(address) + op['length']
        touched = bisect_right(ends, lo) < bisect_left(starts, hi)
        if not ('guardExpectedBytes' in op or touched and op.get('control') != 'unsupported'):
            continue
        index = bisect_right(starts, lo) - 1
        require(index >= 0 and starts[index] <= lo and hi <= ends[index], 'incomplete-or-split-old-guard:' + address)
        guard = bytes.fromhex(op.get('guardExpectedBytes', op['bytes']))
        require(len(guard) == op['length'] and values[index][lo - starts[index]:hi - starts[index]] == guard, 'old-supported-or-expected-guard-changed:' + address)
        guarded += 'guardExpectedBytes' in op; supported += op.get('control') != 'unsupported'
    for at, form in zip((SITE + sum(len(bytes.fromhex(x)) for x in FORMS[:i]) for i in range(len(FORMS))), FORMS, strict=True):
        lo, hi = at - pe.base, at - pe.base + len(bytes.fromhex(form)); index = bisect_right(starts, lo) - 1
        require(index >= 0 and hi <= ends[index] and values[index][lo-starts[index]:hi-starts[index]].hex() == form, 'new-instruction-split-or-changed')
    return dict(windows=len(windows), capturedBytes=sum(map(len, values)), priorExpectedGuardsPreserved=guarded,
        priorSupportedIntersectionsCompared=supported, allOverlapsAgree=True, inventedGapBytes=0, oldInstructionCuts=0,
        priorWindowsByteIdentical=True, newInstructionSpansPreserved=8)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    names = ('parent', 'capture', 'qualification', 'conversions', 'structure', 'api-audit',
             'transfer-qualification', 'sqrt-qualification', 'window-profile-proof', 'original', 'output')
    for name in names: parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    parent, capture, qp, cqp, sqp, audit, tqp, fqp, wqp, original, out = [getattr(args, name.replace('-', '_')).resolve() for name in names]
    for path in (parent, capture, qp, cqp, sqp, audit, tqp, fqp, wqp, original, out): path.relative_to(BASE)
    assert parent == PARENT and capture == CAPTURE and audit == AUDIT
    assert sha(parent / 'receipt.json') == PARENT_SHA256 and sha(capture / 'receipt.json') == CAPTURE_SHA256
    protected = (parent, capture, BEFORE, ORIGINAL_CONTEXT, ORIGINAL_CAPTURE, qp.parent, cqp.parent, sqp.parent, tqp.parent, fqp.parent, wqp.parent, BASE / 'registry-runtime-v2', BASE / 'constructor-complete-profile-design-v1')
    assert out.parent == BASE and not out.exists() and all(out != p and p not in out.parents for p in protected)
    recipe = read(parent / 'receipt.json'); verify(parent, recipe)
    assert recipe['status'] == 'CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert recipe['specificCapturedScalarObjectOnly'] and not recipe['runtimeChanged']
    manifest_path = parent / 'prepared/manifest.json'; manifest = read(manifest_path)
    assert sha(manifest_path) == recipe['manifestSHA256'] and sha(original) == manifest['inputSHA256']
    assert sha(DECODER) == manifest['decoderSHA256'] == DECODER_SHA256
    roots, options = read(parent / 'execution-entry-roots.json'), read(parent / 'options.json')
    retained.preserved_bindings(manifest, options, roots)
    assert sum(bool(op.get('preparationScopeStop')) for op in manifest['operations'].values()) == 10
    proof, converted, structural, api, sqrt, profile = [read(p) for p in (qp, cqp, sqp, audit, fqp, wqp)]
    for path, record in zip((qp, cqp, sqp, audit, fqp, wqp), (proof, converted, structural, api, sqrt, profile), strict=True): verify(path.parent, record)
    signed_proof(proof, qp); conversion_proof(converted, cqp); sqrt_proof(sqrt, fqp)
    compiler_tree = window_profile(profile, wqp, manifest)
    assert qp == Path(recipe['emitterQualificationPath']).resolve() and cqp == Path(recipe['capturedConversionQualificationPath']).resolve()
    assert fqp == Path(recipe['sqrtQualificationPath']).resolve() and sha(fqp) == manifest['capturedSqrtPSExtension']['qualificationSHA256']
    binding = inherited_transfer(manifest, recipe, tqp)
    assert structural['status'] == 'BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    assert structural['preparationReceiptSHA256'] == sha(parent / 'receipt.json')
    saved, prior = read(capture / 'receipt.json'), read(BEFORE / 'receipt.json')
    verify(capture, saved); verify(BEFORE, prior)
    assert saved['stage'] == prior['stage'] == 'complete' and saved['status'] == prior['status'] == 'BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY'
    assert saved['preparedReceiptSHA256'] == sha(parent / 'receipt.json') and saved['manifestSHA256'] == sha(manifest_path)
    assert saved['previousStartupReceiptSHA256'] == sha(BEFORE / 'receipt.json')
    assert saved['prefixQualificationSHA256'] == sha(qp) and saved['capturedConversionQualificationSHA256'] == sha(cqp)
    assert saved['structureReceiptSHA256'] == sha(sqp) and saved['retainedAPITailAuditSHA256'] == sha(PREVIOUS_AUDIT)
    assert saved['declaredReturnQualificationSHA256'] == sha(tqp) and saved['declaredReturnBinding'] == binding
    assert saved['sqrtQualificationSHA256'] == sha(fqp)
    assert (saved['instructionCeiling'], saved['nativeWallSeconds'], saved['processDeadlineSeconds'], saved['targetFollowupInstructions']) == (18000000000, 1485, 1500, 4000000)
    before, raw = read(BEFORE / 'reentry.stdout'), read(capture / 'reentry.stdout')
    assert before == prior['result'] and raw == saved['result']
    assert len(before['apiTrace']) == FIRST and len(raw['apiTrace']) == PREFIX
    assert raw['apiCalls'] - before['apiCalls'] == saved['apiDispatchDelta'] == 139
    assert raw['nativeInstructions'] - before['nativeInstructions'] == saved['nativeBudgetDelta'] == 13428
    assert raw['nativeInstructions'] == 14504728830 and raw['apiCalls'] == 36722
    assert raw['apiTrace'][FIRST:] == saved['additionalBackendRecords']
    assert not raw['apiTraceTruncated'] and not raw['interpreterInstructions'] and not raw['observationWallLimitReached']
    assert json.loads(json.dumps(previous_compare(before, raw, manifest), allow_nan=False)) == saved['comparison']
    assert api['status'] == 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    assert api['captureReceiptSHA256'] == sha(capture / 'receipt.json') and api['manifestSHA256'] == sha(manifest_path)
    assert api['records'] == sum(api['functionCounts'].values()) == 139
    assert api['firstNewRecord'] == FIRST + 1 and api['retainedPrefixRecords'] == PREFIX
    comparison = compare(raw, raw, manifest)
    assert comparison['allPriorAPIRecordsCompared'] and comparison['priorAPIRecordsCompared'] == PREFIX
    assert comparison['retainedAPITailAuditSHA256'] == sha(audit)
    assert raw['status'] == 10 and raw['stopAddress'] == raw['resumeAddress'] == raw['stopTarget'] == hex(SITE)
    snapshot = raw['sliceSamples'][-1]
    assert snapshot['ip'] == hex(SITE) and snapshot['registers'][1] == '0x142695a10' and snapshot['registers'][4] == '0x7000fec8'
    assert raw['postStopCodeBandCPUResultAndSnapshotUnchanged'] is True
    response_path, acquisition_path = capture / 'post-stop-responses.jsonl', capture / 'post-stop-request-plan.json'
    responses = [json.loads(line) for line in response_path.read_text().splitlines()]
    assert responses[-1]['closed'] and responses[-1]['cpuResultAndSnapshotUnchanged'] and not responses[-1]['guestExecutionResumed']
    acquisition = read(acquisition_path)
    assert acquisition['actualStop'] == SITE and not acquisition['originalGuestResumed'] and not acquisition['newRuntimePermissionsGranted']
    assert sha(acquisition_path) == saved['artifactSHA256']['post-stop-request-plan.json'] and sha(response_path) == saved['artifactSHA256']['post-stop-responses.jsonl']
    captured_body = acquisition['body']
    assert tuple(row['hex'] for row in captured_body['instructions']) == FORMS
    assert len(FORMS) == 8 and captured_body['bytes'] == 26 and captured_body['end'] == 'return'
    paired = _paired_spans(dict(postStopCodeBand=raw['postStopCodeBand'], responses=responses))
    pe = retained.production_pe_type()(original.read_bytes(), backend_imports=True, large_image=True, allow_exports=False)
    old_op = manifest['operations'][str(SITE - pe.base)]
    assert old_op == dict(opcode=0, kind=0, length=1, bytes='c6', control='unsupported', successors=[], codeWindowRequired=True)
    prior_windows = read(parent / 'execution-windows.json')
    assert len(prior_windows) == 513 and sum(len(bytes.fromhex(w['hex'])) for w in prior_windows) == 1695901
    assert all(SITE + 26 <= pe.base + w['rva'] or pe.base + w['rva'] + len(bytes.fromhex(w['hex'])) <= SITE for w in prior_windows)
    full_body = _captured(paired, SITE, 26)
    assert full_body.hex() == ''.join(FORMS)
    compiler = compiler_tree / 'jsnow/Compiler'; sys.path.insert(0, str(compiler))
    import PrepareInstructions as pi
    assert sha(Path(pi.__file__)) == sha(compiler/'PrepareInstructions.py')
    decoder = _StreamDecoder(); body = []
    try:
        at = SITE
        for index, form in enumerate(FORMS):
            op = decoder.one(_captured(paired, at, 15)); op['bytes'] = form
            assert op['length'] == len(form) // 2 and _captured(paired, at, op['length']).hex() == form
            row = captured_body['instructions'][index]
            assert (row['address'], row['length'], row['opcode']) == (at, op['length'], op['opcode'])
            assert op['opcode'] in (0x8d, 0x89, 0x33, 0x8b, 0xc3) and op['ripRelative'] == (index == 0)
            if index == 0: assert op['opcode'] == 0x8d and at + op['length'] + op['displacement'] == 0x141a62080
            effect = pi.special_instruction(op, at)
            assert op['allowed'] or effect is not None
            assert (op['opcode'] == 0xc3) == (index == 7)
            body.append(dict(address=hex(at), bytes=form, decoded=op, provenReached=index == 0,
                body='captured-vtable-object', instructionEffectsProvenExecuted=False, unchangedExistingEmitter=True))
            at += op['length']
        assert at == SITE + 26
    finally: decoder.close()
    assert all(str(int(row['address'], 16) - pe.base) not in manifest['operations'] for row in body[1:])
    destination = _captured(paired, 0x142695a10, 0x24)
    assert len(destination) == 0x24 and not any(destination)
    stack = snapshot['stackMemory']; sp = int(snapshot['registers'][4], 16); stack_bytes = bytes.fromhex(stack['hex']); offset = sp-int(stack['address'], 16)
    assert stack['readable'] and offset == 64 and offset <= len(stack_bytes)-8
    actual_return = int.from_bytes(stack_bytes[offset:offset+8], 'little')
    assert actual_return == 0x1408158b6 and actual_return in manifest['returnSites']
    caller = manifest['operations'][str(actual_return-5-pe.base)]
    assert caller['control'] == 'call' and caller['callTarget'] == SITE-pe.base and caller['bytes'] == caller['guardExpectedBytes'] == 'e8eaef3a00'
    inputs = [parent / 'receipt.json', manifest_path, parent / 'execution-windows.json', parent / 'options.json',
        parent / 'execution-entry-roots.json', capture / 'receipt.json', capture / 'reentry.stdout', response_path, acquisition_path,
        BEFORE / 'receipt.json', BEFORE / 'reentry.stdout', qp, cqp, sqp, tqp, fqp, wqp, audit, PREVIOUS_AUDIT, original, DECODER]
    evidence = {str(p.relative_to(ROOT)): sha(p) for p in inputs}
    inherited = {name: copy.deepcopy(manifest[name]) for name in ALL_EXTENSIONS}
    ledger = dict(schema='jsnow.actual-vtable-object-capture/1', evidenceSHA256=evidence,
        actualStop=hex(SITE), actualStatus=10, vtableObjectAddress=hex(SITE), vtableObjectBytes=''.join(FORMS),
        oldUnsupportedPlaceholder=old_op, priorSupportedBodyReplaced=False, snapshot=snapshot, instructions=body,
        instructionRows=[dict(rva=int(row['address'], 16)-pe.base, bytes=row['bytes']) for row in body],
        capturedBodyInstructions=8, capturedBodyBytes=26, capturedBodyEnd='return',
        capturedDestination=dict(address='0x142695a10', bytes=destination.hex(), widthBytes=0x24, pairedCurrentBytes=True),
        actualCallerReturnObserved=True, actualCallerReturn=hex(actual_return), callerReturnStackOffset=offset, callerReturnAlreadyDeclared=True,
        addressReference=dict(source=hex(SITE), target='0x141a62080', dereferencedByLEA=False), calculatedResultInvented=False,
        declaredReturnBinding=binding, declaredReturnQualificationSHA256=sha(tqp),
        inheritedExtensions=inherited, inheritedExplicitStops=10, retainedPrefixRecordsCompared=PREFIX,
        apiDispatchDelta=139, newAPIRecords=139, instructionEffectsProvenExecuted=False, wholeCallerQualified=False,
        newRoots=[], codeOrDataInvented=False, newCapturedBytes=26, selectedCapturedPages=1,
        priorWindowsByteIdentical=True, ordinaryReturnCatalogByteIdentical=True)
    encoded = core.encoded(ledger); provenance = retained.digest(encoded)
    windows = sorted(prior_windows + [dict(rva=SITE-pe.base, hex=full_body.hex(), provenanceSHA256=provenance)], key=lambda w:w['rva'])
    sources = [(w['rva'], bytes.fromhex(w['hex'])) for w in prior_windows] + [(SITE-pe.base, full_body)]
    geometry = validate_windows(pe, sources, manifest['operations'], windows, prior_windows, provenance)
    out.mkdir(); (out / 'code-provenance.json').write_bytes(encoded)
    (out / 'execution-windows.json').write_text(json.dumps(windows, indent=2) + '\n')
    (out / 'execution-entry-roots.json').write_bytes((parent / 'execution-entry-roots.json').read_bytes())
    (out / 'frontiers.json').write_text(json.dumps([dict(rva=SITE-pe.base, address=hex(SITE), bytes=FORMS[0], currentUnsupported=True, provenReached=True, newRootAdded=False)], indent=2) + '\n')
    names = set(recipe['sourceSHA256']) | {'Scripts/plan_jsnow_stopped_vtable_object.py', PROFILE_SOURCE, CAPACITY_SOURCE,
        'Scripts/jsnow_scalar_object_startup_prefix.py', 'Scripts/audit_jsnow_scalar_object_api_tail.py'}
    report = dict(status='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED', schema='jsnow.actual-vtable-object-plan/1',
        sourceSHA256={name:sha(ROOT/name) for name in sorted(names)}, evidenceSHA256=evidence,
        previousPreparationReceiptSHA256=sha(parent / 'receipt.json'), planningParentPath=str(parent), capturePath=str(capture),
        captureReceiptSHA256=sha(capture / 'receipt.json'), manifestSHA256=sha(manifest_path), originalInputSHA256=manifest['inputSHA256'],
        decoderSHA256=manifest['decoderSHA256'], qualificationSHA256=sha(qp), capturedConversionQualificationSHA256=sha(cqp),
        structuralQualificationSHA256=sha(sqp), sqrtQualificationPath=str(fqp), sqrtQualificationSHA256=sha(fqp),
        windowProfileProofPath=str(wqp), windowProfileProofSHA256=sha(wqp), compilerTree=str(compiler_tree),
        declaredReturnQualificationPath=str(tqp), declaredReturnQualificationSHA256=sha(tqp), declaredReturnBinding=binding,
        originalDeclaredReturnContext=str(ORIGINAL_CONTEXT), originalDeclaredReturnCapture=str(ORIGINAL_CAPTURE),
        inheritedReturnPolicyEvidenceRemainsHistorical=True, apiTailAuditSHA256=sha(audit), retainedAPITailAuditSHA256=sha(audit),
        comparisonValidatedAsSerializedJSON=True, retainedPrefixRecordsCompared=PREFIX, apiDispatchDelta=139, newAPIRecords=139,
        provenanceSHA256=provenance, windows=514, capturedBytes=1695927, vtableObjectAddress=hex(SITE),
        capturedBodyInstructions=8, capturedBodyBytes=26, capturedBodyEnd='return', priorSupportedBodyReplaced=False,
        selectedCapturedPages=1, newCapturedBytes=26, windowsByteIdentical=False, priorWindowsByteIdentical=True,
        ordinaryReturnCatalogByteIdentical=True, windowGeometry=geometry,
        rootListUnchanged=True, newRoots=[], inheritedExtensions=inherited, inheritedExplicitStops=10,
        priorOperations=len(manifest['operations']), staticInstructionHeadroom=131072-len(manifest['operations']),
        caps=dict(retained.CAPS, maximumWindows=1024), discoveryPerformed=False, decoderInvoked=True, decoderUsedOnlyForBoundedCapturedLayout=True,
        compilerInvoked=False, parentLeafOnlyQualification=True, wholeParentRoutineEquivalenceClaimed=False,
        instructionEmittersChanged=False, emitterScopesChanged=False, compilerPreparationProfileChanged=True,
        guestExecuted=False, runtimeChanged=False, originalGamePatched=False, gameFrameProduced=False, phoneUsed=False)
    report.update(windowsSHA256=sha(out / 'execution-windows.json'), rootListSHA256=sha(out / 'execution-entry-roots.json'))
    assert all(sha(ROOT/name) == value for name, value in evidence.items())
    assert all(sha(ROOT/name) == value for name, value in report['sourceSHA256'].items())
    window_profile(profile, wqp, manifest)
    report['artifactSHA256'] = {p.name:sha(p) for p in out.iterdir() if p.is_file()}
    (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key:report[key] for key in ('status', 'schema', 'windows', 'newCapturedBytes', 'retainedPrefixRecordsCompared')}))


if __name__ == '__main__': main()
