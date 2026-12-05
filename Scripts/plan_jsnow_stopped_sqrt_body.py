#!/usr/bin/env python3
"""Plan the exact reached SQRTPS and captured three-instruction suffix.

This original-Mac-first-scene dependency adds no bytes, windows, roots or return
tokens. Only the first instruction is proven reached; no math result is guessed.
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
from plan_jsnow_stopped_cross_window_body import inherited_transfer, ALL_EXTENSIONS, ORIGINAL_CONTEXT, ORIGINAL_CAPTURE
from jsnow_stack_transfer_startup_prefix import compare as previous_compare, AUDIT as PREVIOUS_AUDIT
from jsnow_cross_window_body_startup_prefix import compare, AUDIT
from jsnow_post_stop_requests import DECODER, DECODER_SHA256, _paired_spans, _captured, _StreamDecoder

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
IMAGE, SITE, FIRST, PREFIX = 0x140000000, 0x14196c448, 36399, 36426
PARENT = BASE / 'gta-observed-cross-window-body-code-v2'
CAPTURE = BASE / 'gta-cross-window-body-startup-v2'
BEFORE = BASE / 'gta-stack-transfer-startup-v1'
CAPTURE_SHA256 = '4b66a7b1610443b65dbe9afd5cb1a66a34c21ff9c64cddbd4b6be3a58ca565eb'
PARENT_SHA256 = 'a8024cccc4d4aeb71fb1f6f70592f7d69585406d806cb818870cb8d7b1cce3b7'
FORMS = ('0f51c8', 'f30f590d9d6d0800', 'f30f110d9d4bd200', 'c3')
SQRT_SOURCE = 'Scripts/jsnow_packed_sqrt.py'
SQRT_PROOF_SHA256 = '485947fb1c18076da34c1048003498c8b6d63ae3623de02d0605290e16c13b22'
API_AUDIT_SHA256 = 'ec4caa97a223cadd3ac2839838916449ceaa6a1fafd0c0ed25f113c10c30afa3'
SQRT_STATUS = 'EXACT_CAPTURED_SQRTPS_MATCHES_INTEL_AND_OWNED_CORE_WITH_EXPLICIT_REJECTIONS_NOT_GAMEPLAY'


def sqrt_proof(proof, path):
    """Require a successful fresh standalone proof; never invent its digest."""
    path = path.resolve(); path.relative_to(BASE)
    verify(path.parent, proof)
    assert sha(path) == SQRT_PROOF_SHA256
    assert proof['schema'] == 'jsnow.exact-captured-sqrtps-qualification/1' and proof['status'] == SQRT_STATUS
    assert proof['referenceInstructionAddress'] == hex(SITE) and proof['supportedForm'] == FORMS[0]
    assert proof['captureReceiptSHA256'] == CAPTURE_SHA256 == sha(CAPTURE / 'receipt.json')
    assert proof['preparedReceiptSHA256'] == PARENT_SHA256 == sha(PARENT / 'receipt.json')
    assert proof['manifestSHA256'] == sha(PARENT / 'prepared/manifest.json')
    assert proof['capturedXMM0'] == 'a4706b42000000000000000000000000'
    assert proof['hostOracleArchitecture'] == 'x86_64' and proof['hostOracleVendor'] == 'GenuineIntel'
    assert proof['sourceSHA256'][SQRT_SOURCE] == sha(ROOT / SQRT_SOURCE)
    for name in ('Scripts/check_jsnow_packed_sqrt.py', 'Tests/PreparedPackedSqrtChecks.c',
                 'Tests/PreparedPackedSqrtSessionChecks.c', 'Tests/Fixtures/JsnowPackedSqrt.S',
                 'Scripts/jsnow_post_stop_requests.py', 'Scripts/check_jsnow_constructor_batch_model.py'):
        assert proof['sourceSHA256'][name] == sha(ROOT / name)
    assert proof['decoderSHA256'] == DECODER_SHA256 == sha(DECODER)
    frozen = BASE / 'registry-runtime-v2'
    assert Path(proof['runtimeSourcePath']).resolve() == frozen
    assert proof['frozenRuntimeManifestSHA256'] == sha(frozen / 'runtime-manifest.json')
    assert proof['runtimeSHA256'] == read(frozen / 'runtime-manifest.json')['runtimeSHA256']
    assert all(sha(frozen / name) == value for name, value in proof['runtimeSHA256'].items())
    compiler = BASE / 'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
    consumed = ('PreparePE.py', 'CompileBlocks.py', 'PrepareInstructions.py', 'PrepareVectorInstructions.py',
                'PrepareFloatingInstructions.py', 'PEMetadata.py', 'PEImageStorage.py', 'PartitionPrepared.py', 'PreparedUnits.py')
    assert set(proof['compilerSourceSHA256']) == set(consumed)
    parent_sources = read(PARENT / 'prepared/manifest.json')['sourceSHA256']
    for name, digest in proof['compilerSourceSHA256'].items():
        assert sha(compiler / name) == digest == parent_sources['jsnow/Compiler/' + name]
    assert set(proof['compilerSupportSHA256']) == {'Scripts/generate_aot_block_replay.py', 'jsnow/Windows/PreparedAddressSpace.h'}
    for name, digest in proof['compilerSupportSHA256'].items():
        assert sha(compiler.parents[1] / name) == digest == parent_sources[name]
    assert [row['optimization'] for row in proof['checks']] == ['O1', 'O3']
    for row in proof['checks']:
        assert row['intelVectors'] == 262144 and row['atomicRejections'] == 3584 and row['allStickyFlagCombinations'] == 64
        assert all(row[name] is True for name in ('allNormalExponentFields', 'capturedVector', 'signedZeros',
            'fullCPUCompared', 'hostMXCSRUnchanged', 'intelHardwareOracle'))
        assert row['gameplay'] is False
    assert [row['optimization'] for row in proof['coreChecks']] == ['O1', 'O3']
    for row in proof['coreChecks']:
        assert row['realCoreCases'] == 10 and row['generatedBudgetAndGuards'] and row['lateLaneAtomicity']
        assert row['gameplay'] is False
    assert proof['otherFormsRejected'] == len(set(proof['rejectedEncodings'])) >= 70
    assert proof['arm64CompilationOnly'] and proof['hostMXCSRPreserved'] and proof['capturedVectorCheckedAsOwnedFixture']
    assert proof['nondefaultControlsRejectedBeforeEffects'] and proof['hostFloatingPointUsedByHelper'] is False
    for key in ('originalMXCSRObserved', 'actualRegisterAliasAdmitted', 'originalGameExecuted', 'originalGamePatched',
                'runtimeChanged', 'gameFrameProduced', 'phoneUsed', 'gameplayQualified', 'originalEntireMathTailQualified'):
        assert proof[key] is False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    names = ('parent', 'capture', 'qualification', 'conversions', 'structure', 'api-audit',
             'transfer-qualification', 'sqrt-qualification', 'original', 'output')
    for name in names: parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    parent, capture, qp, cqp, sqp, audit, tqp, fqp, original, out = [getattr(args, name.replace('-', '_')).resolve() for name in names]
    for path in (parent, capture, qp, cqp, sqp, audit, tqp, fqp, original, out): path.relative_to(BASE)
    assert parent == PARENT and capture == CAPTURE and audit == AUDIT and sha(audit) == API_AUDIT_SHA256
    assert sha(parent / 'receipt.json') == PARENT_SHA256 and sha(capture / 'receipt.json') == CAPTURE_SHA256
    assert not out.exists() and all(out != p and p not in out.parents for p in
        (parent, capture, BEFORE, ORIGINAL_CONTEXT, ORIGINAL_CAPTURE, qp.parent, cqp.parent, sqp.parent, tqp.parent, fqp.parent, BASE / 'registry-runtime-v2'))
    recipe = read(parent / 'receipt.json'); verify(parent, recipe)
    assert recipe['status'] == 'CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert recipe['specificCapturedCrossWindowBodyOnly'] and not recipe['runtimeChanged']
    manifest_path = parent / 'prepared/manifest.json'; manifest = read(manifest_path)
    assert sha(manifest_path) == recipe['manifestSHA256'] and sha(original) == manifest['inputSHA256']
    assert sha(DECODER) == manifest['decoderSHA256'] == DECODER_SHA256
    roots, options = read(parent / 'execution-entry-roots.json'), read(parent / 'options.json')
    retained.preserved_bindings(manifest, options, roots)
    assert sum(bool(op.get('preparationScopeStop')) for op in manifest['operations'].values()) == 10
    proof, converted, structural, api, sqrt = [read(p) for p in (qp, cqp, sqp, audit, fqp)]
    for path, record in zip((qp, cqp, sqp, audit, fqp), (proof, converted, structural, api, sqrt), strict=True): verify(path.parent, record)
    signed_proof(proof, qp); conversion_proof(converted, cqp); sqrt_proof(sqrt, fqp)
    assert qp == Path(recipe['emitterQualificationPath']).resolve() and cqp == Path(recipe['capturedConversionQualificationPath']).resolve()
    binding = inherited_transfer(manifest, recipe, tqp)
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
    assert raw['apiCalls'] - before['apiCalls'] == saved['apiDispatchDelta'] == 27
    assert raw['nativeInstructions'] - before['nativeInstructions'] == saved['nativeBudgetDelta'] == 21379
    assert raw['nativeInstructions'] == 14504700774 and raw['apiCalls'] == 36429
    assert raw['apiTrace'][FIRST:] == saved['additionalBackendRecords']
    assert not raw['apiTraceTruncated'] and not raw['interpreterInstructions'] and not raw['observationWallLimitReached']
    assert json.loads(json.dumps(previous_compare(before, raw, manifest), allow_nan=False)) == saved['comparison']
    assert api['status'] == 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    assert api['captureReceiptSHA256'] == sha(capture / 'receipt.json') and api['manifestSHA256'] == sha(manifest_path)
    assert api['records'] == sum(api['functionCounts'].values()) == 27
    assert api['firstNewRecord'] == FIRST + 1 and api['retainedPrefixRecords'] == PREFIX
    comparison = compare(raw, raw, manifest)
    assert comparison['allPriorAPIRecordsCompared'] and comparison['priorAPIRecordsCompared'] == PREFIX
    assert comparison['retainedAPITailAuditSHA256'] == sha(audit)
    assert raw['status'] == 9 and raw['stopAddress'] == raw['resumeAddress'] == hex(SITE) and raw['stopTarget'] == '0x0'
    snapshot = raw['sliceSamples'][-1]
    assert snapshot['ip'] == hex(SITE) and snapshot['xmm'][0] == 'a4706b42000000000000000000000000'
    assert len(snapshot['registers']) == 16 and snapshot['registers'][4] == '0x7000ff68'
    assert raw['postStopCodeBandCPUResultAndSnapshotUnchanged'] is True
    response_path, acquisition_path = capture / 'post-stop-responses.jsonl', capture / 'post-stop-request-plan.json'
    responses = [json.loads(line) for line in response_path.read_text().splitlines()]
    assert responses[-1]['closed'] and responses[-1]['cpuResultAndSnapshotUnchanged'] and not responses[-1]['guestExecutionResumed']
    acquisition = read(acquisition_path)
    assert acquisition['actualStop'] == SITE and not acquisition['originalGuestResumed'] and not acquisition['newRuntimePermissionsGranted']
    assert sha(acquisition_path) == saved['artifactSHA256']['post-stop-request-plan.json']
    captured_body = acquisition['body']
    assert tuple(row['hex'] for row in captured_body['instructions']) == FORMS
    assert len(captured_body['instructions']) == 4 and captured_body['bytes'] == 20 and captured_body['end'] == 'return'
    paired = _paired_spans(dict(postStopCodeBand=raw['postStopCodeBand'], responses=responses))
    pe = retained.production_pe_type()(original.read_bytes(), backend_imports=True, large_image=True, allow_exports=False)
    old_op = manifest['operations'][str(SITE - pe.base)]
    assert old_op['control'] == 'unsupported' and old_op['bytes'] == old_op['guardExpectedBytes'] == FORMS[0]
    assert old_op['length'] == 3 and old_op['successors'] == [] and not old_op.get('preparationScopeStop')
    windows = read(parent / 'execution-windows.json')
    assert len(windows) == 512 and sum(len(bytes.fromhex(w['hex'])) for w in windows) == 1695541
    complete = [w for w in windows if pe.base + w['rva'] <= SITE and SITE + 20 <= pe.base + w['rva'] + len(bytes.fromhex(w['hex']))]
    assert len(complete) == 1 and pe.base + complete[0]['rva'] == 0x14196bfbf and len(bytes.fromhex(complete[0]['hex'])) == 4090
    assert _captured(paired, SITE, 20).hex() == ''.join(FORMS)
    assert bytes.fromhex(complete[0]['hex'])[SITE-pe.base-complete[0]['rva']:SITE-pe.base-complete[0]['rva']+20].hex() == ''.join(FORMS)
    compiler = BASE / 'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
    sys.path.insert(0, str(compiler)); import PrepareInstructions as pi
    assert Path(pi.__file__).resolve() == compiler / 'PrepareInstructions.py'
    from jsnow_packed_sqrt import floating
    decoder = _StreamDecoder(); body = []
    try:
        at = SITE
        for index, form in enumerate(FORMS):
            op = decoder.one(_captured(paired, at, 15)); op['bytes'] = form
            assert op['length'] == len(form) // 2 and _captured(paired, at, op['length']).hex() == form
            row = captured_body['instructions'][index]
            assert (row['address'], row['length'], row['opcode']) == (at, op['length'], op['opcode'])
            effect = floating(op, at) if index == 0 else pi.special_instruction(op, at)
            if index < 3: assert effect is not None
            else: assert op['allowed'] and op['opcode'] == 0xc3
            body.append(dict(address=hex(at), bytes=form, decoded=op, provenReached=index == 0,
                body='captured-sqrt-tail', instructionEffectsProvenExecuted=False,
                newQualifiedSqrtEffect=index == 0, unchangedExistingFloatingPointEffect=index in (1, 2)))
            at += op['length']
        assert at == SITE + 20
        assert body[0]['decoded'] == sqrt['decoderFieldBinding']
    finally: decoder.close()
    assert all(str(int(row['address'], 16)-pe.base) not in manifest['operations'] for row in body[1:])
    multiplier, destination = _captured(paired, 0x1419f31f0, 4), _captured(paired, 0x142690ff8, 4)
    assert multiplier.hex() == '000000c0' and destination.hex() == '00000000'
    assert SITE + 11 + body[1]['decoded']['displacement'] == 0x1419f31f0
    assert SITE + 19 + body[2]['decoded']['displacement'] == 0x142690ff8
    stack = snapshot['stackMemory']; sp = int(snapshot['registers'][4], 16); stack_data = bytes.fromhex(stack['hex'])
    offset = sp - int(stack['address'], 16)
    assert stack['readable'] and 0 <= offset <= len(stack_data) - 8
    actual_return = int.from_bytes(stack_data[offset:offset+8], 'little')
    assert actual_return == 0x141804ff4 and actual_return in manifest['returnSites']
    inputs = [parent / 'receipt.json', manifest_path, parent / 'execution-windows.json', parent / 'options.json',
        parent / 'execution-entry-roots.json', capture / 'receipt.json', capture / 'reentry.stdout', response_path, acquisition_path,
        BEFORE / 'receipt.json', BEFORE / 'reentry.stdout', qp, cqp, sqp, tqp, fqp, audit, PREVIOUS_AUDIT, original, DECODER]
    evidence = {str(p.relative_to(ROOT)): sha(p) for p in inputs}
    inherited = {name: copy.deepcopy(manifest[name]) for name in ALL_EXTENSIONS}
    ledger = dict(schema='jsnow.actual-sqrt-body-capture/1', evidenceSHA256=evidence,
        actualStop=hex(SITE), actualStatus=9, sqrtBodyAddress=hex(SITE), sqrtBodyBytes=''.join(FORMS),
        oldUnsupportedPlaceholder=old_op, priorSupportedBodyReplaced=False, snapshot=snapshot, instructions=body,
        instructionRows=[dict(rva=int(row['address'], 16)-pe.base, bytes=row['bytes']) for row in body],
        capturedBodyInstructions=4, capturedBodyBytes=20, capturedBodyEnd='return',
        scalarReferences=[dict(source=body[1]['address'], address='0x1419f31f0', bytes=multiplier.hex(), access='read', pairedCurrentBytes=True),
                          dict(source=body[2]['address'], address='0x142690ff8', bytes=destination.hex(), access='write', pairedCurrentBytes=True)],
        capturedXMM0=snapshot['xmm'][0], originalMXCSRObserved=False, calculatedResultInvented=False,
        actualCallerReturn=hex(actual_return), callerReturnStackOffset=0, callerReturnAlreadyDeclared=True,
        declaredReturnBinding=binding, declaredReturnQualificationSHA256=sha(tqp),
        inheritedExtensions=inherited, inheritedExplicitStops=10, retainedPrefixRecordsCompared=PREFIX,
        apiDispatchDelta=27, newAPIRecords=27, instructionEffectsProvenExecuted=False, wholeCallerQualified=False,
        newRoots=[], codeOrDataInvented=False, newCapturedBytes=0, selectedCapturedPages=0,
        windowsByteIdentical=True, ordinaryReturnCatalogByteIdentical=True)
    encoded = core.encoded(ledger); out.mkdir(); (out / 'code-provenance.json').write_bytes(encoded)
    for name, value in (('execution-windows.json', windows), ('execution-entry-roots.json', roots),
                        ('frontiers.json', [dict(rva=SITE-pe.base, address=hex(SITE), bytes=FORMS[0], currentUnsupported=True, provenReached=True, newRootAdded=False)])):
        if name in ('execution-windows.json', 'execution-entry-roots.json'):
            (out / name).write_bytes((parent / name).read_bytes())
        else:
            (out / name).write_text(json.dumps(value, indent=2) + '\n')
    names = set(recipe['sourceSHA256']) | {'Scripts/plan_jsnow_stopped_sqrt_body.py', SQRT_SOURCE,
        'Scripts/check_jsnow_packed_sqrt.py', 'Scripts/jsnow_cross_window_body_startup_prefix.py', 'Scripts/audit_jsnow_cross_window_body_api_tail.py'}
    report = dict(status='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED', schema='jsnow.actual-sqrt-body-plan/1',
        sourceSHA256={name:sha(ROOT/name) for name in sorted(names)}, evidenceSHA256=evidence,
        previousPreparationReceiptSHA256=sha(parent / 'receipt.json'), planningParentPath=str(parent), capturePath=str(capture),
        captureReceiptSHA256=sha(capture / 'receipt.json'), manifestSHA256=sha(manifest_path), originalInputSHA256=manifest['inputSHA256'],
        decoderSHA256=manifest['decoderSHA256'], qualificationSHA256=sha(qp), capturedConversionQualificationSHA256=sha(cqp),
        structuralQualificationSHA256=sha(sqp), sqrtQualificationPath=str(fqp), sqrtQualificationSHA256=sha(fqp),
        declaredReturnQualificationPath=str(tqp), declaredReturnQualificationSHA256=sha(tqp), declaredReturnBinding=binding,
        originalDeclaredReturnContext=str(ORIGINAL_CONTEXT), originalDeclaredReturnCapture=str(ORIGINAL_CAPTURE),
        inheritedReturnPolicyEvidenceRemainsHistorical=True, apiTailAuditSHA256=sha(audit), retainedAPITailAuditSHA256=sha(audit),
        comparisonValidatedAsSerializedJSON=True, retainedPrefixRecordsCompared=PREFIX, apiDispatchDelta=27, newAPIRecords=27,
        provenanceSHA256=retained.digest(encoded), windows=512, capturedBytes=1695541, sqrtBodyAddress=hex(SITE),
        capturedBodyInstructions=4, capturedBodyBytes=20, capturedBodyEnd='return', priorSupportedBodyReplaced=False,
        selectedCapturedPages=0, newCapturedBytes=0, windowsByteIdentical=True, ordinaryReturnCatalogByteIdentical=True,
        rootListUnchanged=True, newRoots=[], inheritedExtensions=inherited, inheritedExplicitStops=10,
        priorOperations=len(manifest['operations']), staticInstructionHeadroom=131072-len(manifest['operations']),
        caps=copy.deepcopy(retained.CAPS), discoveryPerformed=False, decoderInvoked=True, decoderUsedOnlyForBoundedCapturedLayout=True,
        compilerInvoked=False, parentLeafOnlyQualification=True, wholeParentRoutineEquivalenceClaimed=False,
        instructionEmittersChanged=True, emitterScopesChanged=True, guestExecuted=False, runtimeChanged=False,
        originalGamePatched=False, gameFrameProduced=False, phoneUsed=False)
    report.update(windowsSHA256=sha(out / 'execution-windows.json'), rootListSHA256=sha(out / 'execution-entry-roots.json'))
    assert (out / 'execution-windows.json').read_bytes() == (parent / 'execution-windows.json').read_bytes()
    assert all(sha(ROOT/name) == value for name, value in evidence.items())
    assert all(sha(ROOT/name) == value for name, value in report['sourceSHA256'].items())
    report['artifactSHA256'] = {p.name:sha(p) for p in out.iterdir() if p.is_file()}
    (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key:report[key] for key in ('status', 'schema', 'windows', 'newCapturedBytes', 'retainedPrefixRecordsCompared')}))


if __name__ == '__main__': main()
