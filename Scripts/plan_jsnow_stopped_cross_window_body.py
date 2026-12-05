#!/usr/bin/env python3
"""Plan the paired AA2FFB suffix without cutting its complete LEA span.

Only the terminal first site is proven reached. New CALL continuations are
ordinary production-decoder discoveries; the earlier declared RET proof remains
bound to its original constructor context, not to this newer observation.
"""
import argparse
import copy
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
import plan_jsnow_captured_frontiers as retained
from plan_jsnow_stopped_signed_div_memory import verify
from prepare_jsnow_signed_div_memory_batch import signed_proof, conversion_proof
from plan_jsnow_stopped_stack_transfer import transfer_proof
from jsnow_declared_ret_transfer import bind_title
from jsnow_object_constructor_startup_prefix import compare as previous_compare, AUDIT as PREVIOUS_AUDIT
from jsnow_stack_transfer_startup_prefix import compare, AUDIT
from jsnow_post_stop_requests import DECODER, DECODER_SHA256, _paired_spans, _captured, _StreamDecoder
from jsnow_instruction_span_windows import pack

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
IMAGE, SITE, FIRST, PREFIX = 0x140000000, 0x140aa2ffb, 35595, 36399
PARENT, CAPTURE, BEFORE = [BASE / name for name in
    ('gta-observed-stack-transfer-code-v1', 'gta-stack-transfer-startup-v1', 'gta-object-constructor-startup-v4')]
ORIGINAL_CONTEXT = BASE / 'gta-observed-object-constructor-code-v3'
ORIGINAL_CAPTURE = BASE / 'gta-object-constructor-startup-v4'
EXTENSIONS = ('offlineCompilerExtension', 'unsignedDiv32Extension', 'packedIntegerFloatSiteExtension',
    'packedDoubleIntegerExtension', 'memoryUnpackExtension', 'signedDivMemory32Extension', 'capturedPackedIntFloatExtension')
ALL_EXTENSIONS = EXTENSIONS + ('declaredRetTransferExtension',)
CONTINUATIONS = [0x140aa301c, 0x140aa3031]
CAPTURE_SHA256 = '61e9efc716bde9da15ecd0ecd3246cf2d641d424105581f8a97d2f4da20666c7'
PARENT_SHA256 = '7566282290fa99a2f8fa2a0ada9f8b89b1e85c4e9c247475e3c50fc4c425e817'
API_AUDIT_SHA256 = '08afae6175e8647c400f92375c4e796f2f6b6e96f18926263e7ab5d074db6ee5'
PACKING_SHA256 = '802328f477bc3051b59f9ea358fcc88f080bb7e37dc005b54f7dde38bde9fcab'
PACKER_SHA256 = '32d5feb33f0134c64be752338726ce67bbc2d203a1f78a38d6fb7543a79afb8f'
PACKER_CHECKER_SHA256 = '28acfe56df51d87dad5b0b623a115a50436883def05aa39a51749cca3c43abc7'
FORMS = ('488d058ee0fe00', '488d5908', '488bf9', '488901', '33d2', '41b880000000',
    '488bcb', 'e8b473d500', 'be10000000', '488b0b', '4885c9', '740c', '488bd3',
    'e8dbb557ff', '48832300', '4883c308', '48ffce', '75e3', '488b5c2430',
    '488b742438', '488bc7', '4883c420', '5f', 'c3')


def inherited_transfer(manifest, recipe, qualification_path):
    """Recheck the immutable original RET admission, never rebind it here."""
    context, capture = read(ORIGINAL_CONTEXT / 'receipt.json'), read(ORIGINAL_CAPTURE / 'receipt.json')
    verify(ORIGINAL_CONTEXT, context); verify(ORIGINAL_CAPTURE, capture)
    original_manifest = read(ORIGINAL_CONTEXT / 'prepared/manifest.json')
    original_raw = read(ORIGINAL_CAPTURE / 'reentry.stdout')
    assert capture['stage'] == 'complete' and capture['result'] == original_raw
    assert capture['preparedReceiptSHA256'] == sha(ORIGINAL_CONTEXT / 'receipt.json')
    assert capture['manifestSHA256'] == context['manifestSHA256'] == sha(ORIGINAL_CONTEXT / 'prepared/manifest.json')
    binding = bind_title(original_manifest, read(ORIGINAL_CONTEXT / 'execution-windows.json'), original_raw)
    proof = read(qualification_path); transfer_proof(proof, qualification_path, binding)
    extension = manifest['declaredRetTransferExtension']
    assert extension == recipe['declaredRetTransferExtension']
    assert extension['binding'] == binding and extension['bindingSHA256'] == binding['bindingSHA256']
    assert extension['qualificationSHA256'] == recipe['declaredReturnQualificationSHA256'] == sha(qualification_path)
    assert Path(recipe['declaredReturnQualificationPath']).resolve() == qualification_path
    assert recipe['declaredReturnBinding'] == binding
    assert extension['source'] == 'Scripts/jsnow_declared_ret_transfer.py'
    assert extension['sourceSHA256'] == sha(ROOT / extension['source']) == proof['sourceSHA256'][extension['source']]
    assert extension['returnSource'] == 0x140cf50c0 and extension['target'] == 0x1417f80e0
    assert extension['admittedReturnSources'] == [0x140cf50c0] and extension['onlyExactSource']
    assert extension['globalReturnSitesUnchanged'] and extension['targetGuardOrder'] == 'after-ret-commit-next-dispatch'
    assert extension['target'] not in manifest['returnSites']
    return binding


def packing_proof(proof, path):
    """Require root's data-only geometry proof over these exact sealed inputs."""
    verify(path.parent, proof)
    assert path == BASE / 'instruction-span-windows-qualified-v1/receipt.json'
    assert sha(path) == PACKING_SHA256
    assert proof['schema'] == 'jsnow.instruction-span-window-qualification/1'
    assert proof['status'] == 'INSTRUCTION_SPAN_WINDOW_PACKING_CHECKED_NOT_PREPARED_OR_EXECUTED'
    required = ('Scripts/jsnow_instruction_span_windows.py', 'Scripts/check_jsnow_instruction_span_windows.py',
                'Scripts/plan_jsnow_captured_frontiers.py', 'Scripts/jsnow_post_stop_requests.py')
    assert set(required) <= set(proof['sourceSHA256'])
    assert proof['sourceSHA256'][required[0]] == sha(ROOT / required[0]) == PACKER_SHA256
    assert proof['sourceSHA256'][required[1]] == sha(ROOT / required[1]) == PACKER_CHECKER_SHA256
    assert proof['decoderSHA256'] == sha(DECODER) == DECODER_SHA256 and proof['decodedActualInstructions'] == 24
    assert proof['caps'] == retained.CAPS and proof['ownedPositiveCases'] >= 240
    assert len(proof['rejectedControls']) == len(set(proof['rejectedControls'])) >= 20
    for name in ('guestExecuted', 'codePrepared', 'originalGamePatched', 'instructionSemanticsQualified', 'phoneUsed', 'gameplayQualified'):
        assert proof[name] is False
    for evidence in (PARENT / 'receipt.json', CAPTURE / 'receipt.json', PARENT / 'prepared/manifest.json',
                     PARENT / 'execution-windows.json', CAPTURE / 'reentry.stdout', CAPTURE / 'post-stop-request-plan.json',
                     BASE / 'local-source-v1/Source/GTA5.exe', DECODER):
        assert proof['evidenceSHA256'][str(evidence.relative_to(ROOT))] == sha(evidence)
    result = proof['actualResult']
    assert result['oldWindows'] == 510 and 0 < result['newWindows'] <= 512
    assert (result['oldCapturedBytes'], result['newCapturedBytes'], result['addedCapturedBytes']) == (1691445, 1695541, 4096)
    assert result['protectedInstructionSpans'] == 24
    assert all(result[name] for name in ('wholeOldUnionPreserved', 'oldGuardsPreserved', 'fullNewSpansContained',
                                       'oldBoundaryFragmentReproduced', 'oldOperationMetadataUnchanged'))
    packed_path = path.parent / 'packed-windows.json'
    assert proof['artifactSHA256']['packed-windows.json'] == sha(packed_path)
    packed = read(packed_path)
    assert len(packed) == result['newWindows'] and sum(len(bytes.fromhex(w['hex'])) for w in packed) == result['newCapturedBytes']
    return packed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('parent', 'capture', 'qualification', 'conversions', 'structure', 'api-audit',
                 'transfer-qualification', 'packing-qualification', 'original', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    parent, capture, qp, cqp, sqp, audit, tqp, pqp, original, out = [getattr(args, name).resolve() for name in
        ('parent', 'capture', 'qualification', 'conversions', 'structure', 'api_audit',
         'transfer_qualification', 'packing_qualification', 'original', 'output')]
    for path in (parent, capture, qp, cqp, sqp, audit, tqp, pqp, original, out): path.relative_to(BASE)
    assert parent == PARENT and capture == CAPTURE and audit == AUDIT and sha(audit) == API_AUDIT_SHA256
    assert sha(parent / 'receipt.json') == PARENT_SHA256 and sha(capture / 'receipt.json') == CAPTURE_SHA256
    assert not out.exists() and all(out != p and p not in out.parents for p in
        (parent, capture, BEFORE, ORIGINAL_CONTEXT, qp.parent, cqp.parent, sqp.parent, tqp.parent, pqp.parent, BASE / 'registry-runtime-v2'))
    recipe = read(parent / 'receipt.json'); verify(parent, recipe)
    assert recipe['status'] == 'CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert recipe['specificCapturedStackTransferOnly'] and not recipe['runtimeChanged']
    assert recipe['exactPriorOriginalGuardsPreservedBeforeEmission'] and len(recipe['originalGuardRepresentationsRetained']) == 4
    manifest_path = parent / 'prepared/manifest.json'; manifest = read(manifest_path)
    assert sha(manifest_path) == recipe['manifestSHA256'] and sha(original) == manifest['inputSHA256']
    assert sha(DECODER) == manifest['decoderSHA256'] == DECODER_SHA256
    roots, options = read(parent / 'execution-entry-roots.json'), read(parent / 'options.json')
    retained.preserved_bindings(manifest, options, roots)
    inherited = {name: copy.deepcopy(manifest[name]) for name in ALL_EXTENSIONS}
    assert sum(bool(op.get('preparationScopeStop')) for op in manifest['operations'].values()) == 10
    proof, converted, structural, api = [read(p) for p in (qp, cqp, sqp, audit)]
    for path, record in zip((qp, cqp, sqp, audit), (proof, converted, structural, api), strict=True): verify(path.parent, record)
    signed_proof(proof, qp); conversion_proof(converted, cqp)
    assert qp == Path(recipe['emitterQualificationPath']).resolve() and cqp == Path(recipe['capturedConversionQualificationPath']).resolve()
    binding = inherited_transfer(manifest, recipe, tqp)
    qualified_windows = packing_proof(read(pqp), pqp)
    assert structural['status'] == 'BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    assert structural['preparationReceiptSHA256'] == sha(parent / 'receipt.json')
    saved, prior = read(capture / 'receipt.json'), read(BEFORE / 'receipt.json')
    verify(capture, saved); verify(BEFORE, prior)
    assert saved['stage'] == prior['stage'] == 'complete'
    assert saved['status'] == prior['status'] == 'BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY'
    assert saved['preparedReceiptSHA256'] == sha(parent / 'receipt.json') and saved['manifestSHA256'] == sha(manifest_path)
    assert saved['previousStartupReceiptSHA256'] == sha(BEFORE / 'receipt.json')
    assert saved['prefixQualificationSHA256'] == sha(qp) and saved['capturedConversionQualificationSHA256'] == sha(cqp)
    assert saved['structureReceiptSHA256'] == sha(sqp) and saved['retainedAPITailAuditSHA256'] == sha(PREVIOUS_AUDIT)
    assert saved['declaredReturnQualificationSHA256'] == sha(tqp) and saved['declaredReturnBinding'] == binding
    assert (saved['instructionCeiling'], saved['nativeWallSeconds'], saved['processDeadlineSeconds'], saved['targetFollowupInstructions']) == (18000000000, 1485, 1500, 4000000)
    before, raw = read(BEFORE / 'reentry.stdout'), read(capture / 'reentry.stdout')
    assert before == prior['result'] and raw == saved['result']
    assert len(before['apiTrace']) == FIRST and len(raw['apiTrace']) == PREFIX
    assert raw['apiCalls'] - before['apiCalls'] == saved['apiDispatchDelta'] == 804
    assert raw['nativeInstructions'] - before['nativeInstructions'] == saved['nativeBudgetDelta'] == 16790
    assert raw['nativeInstructions'] == 14504679395 and raw['apiCalls'] == 36402
    assert raw['apiTrace'][FIRST:] == saved['additionalBackendRecords']
    assert not raw['apiTraceTruncated'] and not raw['interpreterInstructions'] and not raw['observationWallLimitReached']
    previous = previous_compare(before, raw, manifest)
    assert json.loads(json.dumps(previous, allow_nan=False)) == saved['comparison']
    assert api['status'] == 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    assert api['captureReceiptSHA256'] == sha(capture / 'receipt.json') and api['manifestSHA256'] == sha(manifest_path)
    assert api['records'] == sum(api['functionCounts'].values()) == 804
    assert api['firstNewRecord'] == FIRST + 1 and api['retainedPrefixRecords'] == PREFIX
    comparison = compare(raw, raw, manifest)
    assert comparison['allPriorAPIRecordsCompared'] and comparison['priorAPIRecordsCompared'] == PREFIX
    assert comparison['retainedAPITailAuditSHA256'] == sha(audit)
    assert raw['status'] == 9 and raw['stopAddress'] == raw['resumeAddress'] == hex(SITE) and raw['stopTarget'] == '0x0'
    snapshot = raw['sliceSamples'][-1]
    assert snapshot['ip'] == hex(SITE) and len(snapshot['registers']) == 16
    assert snapshot['registers'][1] == '0x14268c270' and snapshot['registers'][4] == '0x7000ff10'
    assert raw['postStopCodeBandCPUResultAndSnapshotUnchanged'] is True
    response_path, acquisition_path = capture / 'post-stop-responses.jsonl', capture / 'post-stop-request-plan.json'
    responses = [json.loads(line) for line in response_path.read_text().splitlines()]
    assert responses[-1]['closed'] and responses[-1]['cpuResultAndSnapshotUnchanged'] and not responses[-1]['guestExecutionResumed']
    acquisition = read(acquisition_path)
    assert acquisition['actualStop'] == SITE and not acquisition['originalGuestResumed'] and not acquisition['newRuntimePermissionsGranted']
    assert sha(acquisition_path) == saved['artifactSHA256']['post-stop-request-plan.json']
    captured_body = acquisition['body']
    assert tuple(row['hex'] for row in captured_body['instructions']) == FORMS
    assert len(captured_body['instructions']) == 24 and captured_body['bytes'] == 86 and captured_body['end'] == 'return'
    paired = _paired_spans(dict(postStopCodeBand=raw['postStopCodeBand'], responses=responses))
    pe = retained.production_pe_type()(original.read_bytes(), backend_imports=True, large_image=True, allow_exports=False)
    old_op = manifest['operations'][str(SITE - pe.base)]
    assert old_op['control'] == 'unsupported' and old_op['codeWindowBoundary'] and not old_op.get('preparationScopeStop')
    assert old_op['bytes'] == old_op['guardExpectedBytes'] == '488d058ee0' and old_op['length'] == 5 and old_op['successors'] == []
    old_windows = read(parent / 'execution-windows.json')
    old_spans = [(w['rva'], bytes.fromhex(w['hex'])) for w in old_windows]
    page = 0x140aa3000; current = _captured(paired, page, 4096)
    assert len(current) == 4096 and _captured(paired, SITE, 7).hex() == FORMS[0]
    assert not any(lo < page - pe.base + 4096 and page - pe.base < lo + len(data) for lo, data in old_spans)
    selected = [retained.admit_candidate(pe, paired, page, current)]
    decoder = _StreamDecoder(); body, calls, controls = [], [], []
    try:
        at = SITE
        for index, form in enumerate(FORMS):
            op = decoder.one(_captured(paired, at, 15))
            assert op['allowed'] and op['length'] == len(form) // 2 and _captured(paired, at, op['length']).hex() == form
            row = captured_body['instructions'][index]
            assert (row['address'], row['length'], row['opcode']) == (at, op['length'], op['opcode'])
            body.append(dict(address=hex(at), bytes=form, decoded=op, provenReached=at == SITE,
                body='cross-window-suffix', instructionEffectsProvenExecuted=False,
                existingEmitterCoverage='unchanged-production-scalar-or-control-lowering'))
            if op['opcode'] == 0xe8:
                calls.append(dict(source=hex(at), target=hex(at + op['length'] + op['displacement']),
                    returnAddress=hex(at + op['length']), provenReached=False))
            elif 0x70 <= op['opcode'] <= 0x7f:
                controls.append(dict(source=hex(at), target=hex(at + op['length'] + op['displacement']), provenReached=False))
            at += op['length']
        assert at == 0x140aa3051 and body[-1]['bytes'] == 'c3'
    finally: decoder.close()
    assert [int(row['returnAddress'], 16) for row in calls] == CONTINUATIONS
    assert [(row['source'], row['target']) for row in calls] == [('0x140aa3017', '0x1417fa3d0'), ('0x140aa302c', '0x14001e60c')]
    assert all(address not in manifest['returnSites'] for address in CONTINUATIONS)
    assert all(row['target'] in {r['address'] for r in body} for row in controls)
    assert manifest['operations'][str(0x1e60c)] == dict(opcode=0, kind=0, length=1, bytes='0d', control='unsupported', successors=[], codeWindowRequired=True)
    assert not any(lo <= 0x1e60c < lo + len(data) for lo, data in old_spans + selected)
    first_callee = manifest['operations'][str(0x17fa3d0)]
    assert first_callee['bytes'] == first_callee['guardExpectedBytes'] == '4c8bd9' and first_callee.get('control') != 'unsupported'
    object_bytes = _captured(paired, 0x14268c270, 0x88)
    assert len(object_bytes) == 0x88 and object_bytes == bytes(0x88)
    # All inherited expected-byte spans, including the existing fill helper,
    # are independently checked against the old+new immutable source union.
    stack = snapshot['stackMemory']; sp = int(snapshot['registers'][4], 16); stack_data = bytes.fromhex(stack['hex'])
    offset = sp + 0x28 - int(stack['address'], 16)
    assert stack['readable'] and 0 <= offset <= len(stack_data) - 8
    actual_return = int.from_bytes(stack_data[offset:offset + 8], 'little')
    caller = manifest['operations'][str(0x196bc3d)]
    assert caller['bytes'] == caller['guardExpectedBytes'] == 'e8aa7313ff' and caller['control'] == 'call'
    assert caller['callTarget'] == 0xaa2fec and actual_return == 0x14196bc42
    guarded_caller = dict(address='0x14196bc3d', bytes=caller['bytes'], target='0x140aa2fec',
        returnAddress=hex(actual_return), operation=copy.deepcopy(caller), previouslyGuarded=True, newlyPairedCurrentCallerBytes=False)
    compiler = BASE / 'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
    emitters = [compiler / name for name in ('CompileBlocks.py', 'PreparePE.py', 'PrepareInstructions.py')]
    assert all(sha(path) == manifest['sourceSHA256']['jsnow/Compiler/' + path.name] for path in emitters)
    inputs = [parent / 'receipt.json', manifest_path, parent / 'execution-windows.json', parent / 'options.json',
        parent / 'execution-entry-roots.json', capture / 'receipt.json', capture / 'reentry.stdout', response_path, acquisition_path,
        BEFORE / 'receipt.json', BEFORE / 'reentry.stdout', qp, cqp, sqp, tqp, pqp, audit, PREVIOUS_AUDIT, original, DECODER,
        ORIGINAL_CONTEXT / 'receipt.json', ORIGINAL_CONTEXT / 'prepared/manifest.json', ORIGINAL_CONTEXT / 'execution-windows.json',
        ORIGINAL_CAPTURE / 'receipt.json', ORIGINAL_CAPTURE / 'reentry.stdout', *emitters]
    evidence = {str(p.relative_to(ROOT)): sha(p) for p in inputs}
    instruction_rows = [dict(rva=int(row['address'], 16)-pe.base, bytes=row['bytes']) for row in body]
    ledger = dict(schema='jsnow.actual-cross-window-body-capture/1', evidenceSHA256=evidence,
        actualStop=hex(SITE), actualStatus=9, crossWindowBodyAddress=hex(SITE), crossWindowBodyBytes=''.join(FORMS),
        oldUnsupportedPlaceholder=old_op, priorSupportedBodyReplaced=False, snapshot=snapshot, instructions=body,
        instructionRows=instruction_rows, capturedBodyInstructions=24, capturedBodyBytes=86, capturedBodyEnd='return',
        directCallCandidates=calls, controlTargetCandidates=controls, ordinaryCallContinuations=list(map(hex, CONTINUATIONS)),
        ordinaryReturnCatalogGrowthRequired=True, inheritedReturnCatalogEntriesPreserved=True,
        originalDeclaredReturnContext=str(ORIGINAL_CONTEXT), originalDeclaredReturnCapture=str(ORIGINAL_CAPTURE),
        declaredReturnBinding=binding, declaredReturnQualificationSHA256=sha(tqp), inheritedReturnPolicyEvidenceRemainsHistorical=True,
        conditionalCalleeAddress='0x14001e60c', conditionalCalleeAdmitted=False, conditionalCalleeProvenReached=False,
        firstCalleeAddress='0x1417fa3d0', firstCalleeAlreadyPrepared=True, firstCalleeProvenReached=False,
        objectAddress='0x14268c270', observedObjectBytes=object_bytes.hex(), pairedCurrentObjectBytes=True,
        maximumLocalObjectAccessEndOffsetExclusive=0x88, objectReadDoesNotGrantWritePermission=True,
        callerReturnCorroborated=True, callerReturnInferred=False, actualCallerReturn=hex(actual_return), callerReturnStackOffset=0x28,
        guardedCaller=guarded_caller, inheritedExtensions=inherited, inheritedExplicitStops=10,
        retainedPrefixRecordsCompared=PREFIX, apiDispatchDelta=804, newAPIRecords=804,
        instructionEffectsProvenExecuted=False, wholeCallerQualified=False, newRoots=[], codeOrDataInvented=False)
    encoded = core.encoded(ledger); provenance = retained.digest(encoded)
    sources = old_spans + selected; union = retained.union_sources(sources)
    windows = pack(union, manifest['operations'], instruction_rows, provenance)
    assert [(w['rva'], w['hex']) for w in windows] == [(w['rva'], w['hex']) for w in qualified_windows]
    checked = retained.validate_windows(pe, sources, manifest['operations'], windows, provenance)
    new_bytes = sum(len(data) for _, data in union) - sum(len(data) for _, data in retained.union_sources(old_spans))
    assert new_bytes == 4096 and len(windows) <= 512
    for row in instruction_rows:
        expected = bytes.fromhex(row['bytes'])
        covering = [w for w in windows if w['rva'] <= row['rva'] and row['rva'] + len(expected) <= w['rva'] + len(bytes.fromhex(w['hex']))]
        assert len(covering) == 1
    out.mkdir(); (out / 'code-provenance.json').write_bytes(encoded)
    frontiers = [dict(rva=SITE-pe.base, address=hex(SITE), bytes=FORMS[0], currentUnsupported=True,
        provenReached=True, newRootAdded=False, codeWindowBoundary=True, oldExpectedFragment='488d058ee0')]
    for name, value in (('execution-windows.json', windows), ('execution-entry-roots.json', roots), ('frontiers.json', frontiers)):
        (out / name).write_text(json.dumps(value, indent=2) + '\n')
    names = ('Scripts/plan_jsnow_stopped_cross_window_body.py', 'Scripts/jsnow_instruction_span_windows.py',
        'Scripts/plan_jsnow_stopped_stack_transfer.py', 'Scripts/jsnow_declared_ret_transfer.py',
        'Scripts/prepare_jsnow_signed_div_memory_batch.py', 'Scripts/plan_jsnow_stopped_signed_div_memory.py',
        'Scripts/plan_jsnow_captured_frontiers.py', 'Scripts/plan_jsnow_observed_windows.py', 'Scripts/jsnow_post_stop_requests.py',
        'Scripts/jsnow_stack_transfer_startup_prefix.py', 'Scripts/audit_jsnow_stack_transfer_api_tail.py',
        'Scripts/jsnow_object_constructor_startup_prefix.py', 'Scripts/audit_jsnow_object_constructor_api_tail.py',
        'Scripts/check_jsnow_constructor_batch_model.py')
    report = dict(status='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED',
        schema='jsnow.actual-cross-window-body-plan/1', sourceSHA256={name: sha(ROOT/name) for name in names}, evidenceSHA256=evidence,
        previousPreparationReceiptSHA256=sha(parent / 'receipt.json'), planningParentPath=str(parent), capturePath=str(capture),
        captureReceiptSHA256=sha(capture / 'receipt.json'), manifestSHA256=sha(manifest_path), originalInputSHA256=manifest['inputSHA256'],
        decoderSHA256=manifest['decoderSHA256'], qualificationSHA256=sha(qp), capturedConversionQualificationSHA256=sha(cqp),
        structuralQualificationSHA256=sha(sqp), packingQualificationPath=str(pqp), packingQualificationSHA256=sha(pqp),
        declaredReturnQualificationPath=str(tqp), declaredReturnQualificationSHA256=sha(tqp), declaredReturnBinding=binding,
        originalDeclaredReturnContext=str(ORIGINAL_CONTEXT), originalDeclaredReturnCapture=str(ORIGINAL_CAPTURE),
        inheritedReturnPolicyEvidenceRemainsHistorical=True, apiTailAuditSHA256=sha(audit), retainedAPITailAuditSHA256=sha(audit),
        comparisonValidatedAsSerializedJSON=True, retainedPrefixRecordsCompared=PREFIX, apiDispatchDelta=804, newAPIRecords=804,
        provenanceSHA256=provenance, **checked, crossWindowBodyAddress=hex(SITE), capturedBodyInstructions=24, capturedBodyBytes=86,
        capturedBodyEnd='return', ordinaryCallContinuations=list(map(hex, CONTINUATIONS)), ordinaryReturnCatalogGrowthRequired=True,
        inheritedReturnCatalogEntriesPreserved=True, priorSupportedBodyReplaced=False, selectedCapturedPages=1, newCapturedBytes=new_bytes,
        rootListUnchanged=True, newRoots=[], inheritedExtensions=inherited, inheritedExplicitStops=10,
        conditionalCalleeAdmitted=False, priorOperations=len(manifest['operations']), staticInstructionHeadroom=131072-len(manifest['operations']),
        caps=copy.deepcopy(retained.CAPS), discoveryPerformed=False, decoderInvoked=True, decoderUsedOnlyForBoundedCapturedLayout=True,
        compilerInvoked=False, parentLeafOnlyQualification=True, wholeParentRoutineEquivalenceClaimed=False,
        instructionEmittersChanged=False, emitterScopesChanged=False, guestExecuted=False, runtimeChanged=False,
        originalGamePatched=False, gameFrameProduced=False, phoneUsed=False)
    report.update(windowsSHA256=sha(out / 'execution-windows.json'), rootListSHA256=sha(out / 'execution-entry-roots.json'))
    assert all(sha(ROOT/name) == value for name, value in evidence.items())
    assert all(sha(ROOT/name) == value for name, value in report['sourceSHA256'].items())
    report['artifactSHA256'] = {p.name: sha(p) for p in out.iterdir() if p.is_file()}
    (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('status', 'schema', 'windows', 'newCapturedBytes', 'retainedPrefixRecordsCompared')}))


if __name__ == '__main__': main()
