#!/usr/bin/env python3
"""Bind one paired XCHG/RET stub and its separately qualified local return edge.

Only the first instruction is observed reached. The producer/target are already
guarded parent code, not claims of new execution. No global return token changes.
"""
import argparse
import copy
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
import plan_jsnow_captured_frontiers as retained
from plan_jsnow_stopped_signed_div_memory import verify, metadata
from prepare_jsnow_signed_div_memory_batch import signed_proof, conversion_proof
from jsnow_array_compactor_startup_prefix import compare as previous_compare, AUDIT as PREVIOUS_AUDIT
from jsnow_object_constructor_startup_prefix import compare, AUDIT
from jsnow_post_stop_requests import DECODER, DECODER_SHA256, _paired_spans, _captured, _StreamDecoder
from jsnow_declared_ret_transfer import bind_title

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
SITE, RET, TARGET, FIRST, PREFIX = 0x140cf50bc, 0x140cf50c0, 0x1417f80e0, 35459, 35595
PARENT, CAPTURE, BEFORE = [BASE / name for name in
    ('gta-observed-object-constructor-code-v3', 'gta-object-constructor-startup-v4', 'gta-array-compactor-startup-v1')]
EXTENSIONS = ('offlineCompilerExtension', 'unsignedDiv32Extension', 'packedIntegerFloatSiteExtension',
    'packedDoubleIntegerExtension', 'memoryUnpackExtension', 'signedDivMemory32Extension', 'capturedPackedIntFloatExtension')
TRANSFER_STATUS = 'EXACT_DECLARED_RET_TRANSFER_MATCHES_INTEL_AND_CORE_WITH_SITE_LOCAL_POLICY_NOT_GAMEPLAY'
API_AUDIT_SHA256 = '19760bfaf4914a842a0c68be15acc79b7d33a099564c539096064529d7bf435a'


def transfer_proof(proof, path, binding):
    """Require the final independent Intel/core qualification and title binding."""
    verify(path.parent, proof)
    assert proof['schema'] == 'jsnow.exact-declared-ret-transfer-qualification/1' and proof['status'] == TRANSFER_STATUS
    assert proof['titleBinding'] == binding and proof['titleBindingSHA256'] == binding['bindingSHA256']
    helper = 'Scripts/jsnow_declared_ret_transfer.py'
    assert proof['sourceSHA256'][helper] == sha(ROOT / helper)
    expected_sources = ('Scripts/jsnow_declared_ret_transfer.py', 'Scripts/check_jsnow_declared_ret_transfer.py',
        'Tests/PreparedDeclaredRetTransferSessionChecks.c', 'Tests/Fixtures/JsnowDeclaredRetTransfer.S',
        'Tests/PreparedDeclaredRetTransferIntel.S', 'Scripts/jsnow_post_stop_requests.py')
    assert set(expected_sources) <= set(proof['sourceSHA256'])
    assert proof['inheritedSourceSHA256'] and all(sha(ROOT / name) == value
        for name, value in proof['inheritedSourceSHA256'].items())
    assert [row['optimization'] for row in proof['checks']] == ['O1', 'O3']
    assert all(row['intelExactStubCasesPerVariant'] == 4096 and row['ordinaryCoreCases'] == 54
        and row['extendedCoreCases'] == 54 and row['globalReturnSitesUnchanged']
        and row['targetGuardAfterRetCommit'] for row in proof['checks'])
    assert [(row['optimization'], row['variant']) for row in proof['coreChecks']] == [
        ('O1', 'ordinary'), ('O1', 'extended'), ('O3', 'ordinary'), ('O3', 'extended')]
    assert all(row['coreCases'] == 54 and row['intelCases'] == 4096 and row['fullCPUAndStackCompared']
        and row['ordinaryReturnsAndCoreGateDelegation'] and row['targetGuardAfterRetCommit']
        and row['declaredExtension'] == (row['variant'] == 'extended')
        and row['oldABIRejectionAfterXchgQualified'] == (row['variant'] == 'ordinary')
        and row['gameplay'] is False for row in proof['coreChecks'])
    assert len(proof['bindingRejections']) == len(set(proof['bindingRejections'])) == 33
    assert proof['productionAdapterExactLineChecked'] and proof['ownedManifestOperationsIdentical']
    assert proof['hostOracleArchitecture'] == 'x86_64' and proof['hostOracleVendor'] == 'GenuineIntel'
    assert proof['hostOracleProcessTranslated'] is False
    assert proof['artifactSHA256'] and proof['arm64CompilationOnly']
    assert proof['evidenceSHA256'] and all(sha(ROOT / name) == value for name, value in proof['evidenceSHA256'].items())
    for evidence_path in (PARENT / 'receipt.json', PARENT / 'prepared/manifest.json',
                          PARENT / 'execution-windows.json', CAPTURE / 'receipt.json', CAPTURE / 'reentry.stdout'):
        assert proof['evidenceSHA256'][str(evidence_path.relative_to(ROOT))] == sha(evidence_path)
    assert proof['decoderSHA256'] == sha(DECODER) == DECODER_SHA256
    runtime = BASE / 'registry-runtime-v2'
    assert proof['runtimeManifestSHA256'] == sha(runtime / 'runtime-manifest.json')
    assert proof['runtimeSHA256'] == read(runtime / 'runtime-manifest.json')['runtimeSHA256']
    assert all(sha(runtime / name) == value for name, value in proof['runtimeSHA256'].items())
    compiler = BASE / 'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
    assert proof['compilerSourceSHA256'] and all(sha(compiler / name) == value
        for name, value in proof['compilerSourceSHA256'].items())
    assert proof['originalGameExecuted'] is False and proof['actualGameSiteAdmitted'] is False
    assert proof['globalReturnSitesUnchanged'] and proof['targetGuardAfterRetCommit']
    assert proof['frozenRuntimeEdited'] is False and proof['instructionEffectsProvenExecuted'] is False
    return helper


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('parent', 'capture', 'qualification', 'conversions', 'structure', 'api-audit',
                 'transfer-qualification', 'original', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    parent, capture, qp, cqp, sqp, audit, tqp, original, out = [getattr(args, name).resolve() for name in
        ('parent', 'capture', 'qualification', 'conversions', 'structure', 'api_audit', 'transfer_qualification', 'original', 'output')]
    for path in (parent, capture, qp, cqp, sqp, audit, tqp, original, out): path.relative_to(BASE)
    assert parent == PARENT and capture == CAPTURE and audit == AUDIT and sha(audit) == API_AUDIT_SHA256 and not out.exists()
    assert all(out != p and p not in out.parents for p in
        (parent, capture, BEFORE, qp.parent, cqp.parent, sqp.parent, tqp.parent, BASE / 'registry-runtime-v2'))
    recipe = read(parent / 'receipt.json'); verify(parent, recipe)
    assert recipe['status'] == 'CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert recipe['specificCapturedObjectConstructorOnly'] and not recipe['runtimeChanged']
    assert recipe['exactPriorOriginalGuardsPreservedBeforeEmission'] and len(recipe['originalGuardRepresentationsRetained']) == 4
    manifest_path = parent / 'prepared/manifest.json'; manifest = read(manifest_path)
    assert sha(manifest_path) == recipe['manifestSHA256'] and sha(original) == manifest['inputSHA256']
    assert sha(DECODER) == manifest['decoderSHA256'] == DECODER_SHA256
    roots, options = read(parent / 'execution-entry-roots.json'), read(parent / 'options.json')
    retained.preserved_bindings(manifest, options, roots)
    inherited = {name: copy.deepcopy(manifest[name]) for name in EXTENSIONS}
    assert sum(bool(op.get('preparationScopeStop')) for op in manifest['operations'].values()) == 10
    proof, converted, structural, api = [read(p) for p in (qp, cqp, sqp, audit)]
    for path, record in zip((qp, cqp, sqp, audit), (proof, converted, structural, api), strict=True): verify(path.parent, record)
    signed_proof(proof, qp); conversion_proof(converted, cqp)
    assert qp == Path(recipe['emitterQualificationPath']).resolve()
    assert cqp == Path(recipe['capturedConversionQualificationPath']).resolve()
    assert structural['status'] == 'BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    assert structural['preparationReceiptSHA256'] == sha(parent / 'receipt.json')
    saved = read(capture / 'receipt.json'); verify(capture, saved)
    prior = read(BEFORE / 'receipt.json'); verify(BEFORE, prior)
    assert saved['stage'] == prior['stage'] == 'complete'
    assert saved['status'] == prior['status'] == 'BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY'
    assert saved['preparedReceiptSHA256'] == sha(parent / 'receipt.json') and saved['manifestSHA256'] == sha(manifest_path)
    assert saved['previousStartupReceiptSHA256'] == sha(BEFORE / 'receipt.json')
    assert saved['prefixQualificationSHA256'] == sha(qp) and saved['capturedConversionQualificationSHA256'] == sha(cqp)
    assert saved['structureReceiptSHA256'] == sha(sqp) and saved['retainedAPITailAuditSHA256'] == sha(PREVIOUS_AUDIT)
    assert (saved['instructionCeiling'], saved['nativeWallSeconds'], saved['processDeadlineSeconds'],
            saved['targetFollowupInstructions']) == (18000000000, 1485, 1500, 4000000)
    before, raw = read(BEFORE / 'reentry.stdout'), read(capture / 'reentry.stdout')
    assert before == prior['result'] and raw == saved['result']
    assert len(before['apiTrace']) == FIRST and len(raw['apiTrace']) == PREFIX
    assert raw['apiCalls'] - before['apiCalls'] == saved['apiDispatchDelta'] == 136
    assert raw['nativeInstructions'] - before['nativeInstructions'] == saved['nativeBudgetDelta'] == 3664
    assert raw['nativeInstructions'] == 14504662605 and raw['apiCalls'] == 35598
    assert raw['apiTrace'][FIRST:] == saved['additionalBackendRecords']
    assert not raw['apiTraceTruncated'] and not raw['interpreterInstructions'] and not raw['observationWallLimitReached']
    previous = previous_compare(before, raw, manifest)
    assert json.loads(json.dumps(previous, allow_nan=False)) == saved['comparison']
    assert api['status'] == 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    assert api['captureReceiptSHA256'] == sha(capture / 'receipt.json') and api['manifestSHA256'] == sha(manifest_path)
    assert api['records'] == sum(api['functionCounts'].values()) == 136
    assert api['firstNewRecord'] == FIRST + 1 and api['retainedPrefixRecords'] == PREFIX
    comparison = compare(raw, raw, manifest)
    assert comparison['allPriorAPIRecordsCompared'] and comparison['priorAPIRecordsCompared'] == PREFIX
    assert comparison['retainedAPITailAuditSHA256'] == sha(audit)
    assert raw['status'] == 10 and raw['stopAddress'] == raw['resumeAddress'] == raw['stopTarget'] == hex(SITE)
    snapshot = raw['sliceSamples'][-1]
    assert snapshot['ip'] == hex(SITE) and len(snapshot['registers']) == 16
    assert snapshot['registers'][4:6] == ['0x7000ff60', hex(TARGET)]
    assert raw['postStopCodeBandCPUResultAndSnapshotUnchanged'] is True
    response_path, acquisition_path = capture / 'post-stop-responses.jsonl', capture / 'post-stop-request-plan.json'
    responses = [json.loads(line) for line in response_path.read_text().splitlines()]
    assert responses[-1]['closed'] and responses[-1]['cpuResultAndSnapshotUnchanged'] and not responses[-1]['guestExecutionResumed']
    acquisition = read(acquisition_path)
    assert acquisition['actualStop'] == SITE and not acquisition['originalGuestResumed'] and not acquisition['newRuntimePermissionsGranted']
    assert sha(acquisition_path) == saved['artifactSHA256']['post-stop-request-plan.json']
    assert [(row['address'], row['hex']) for row in acquisition['body']['instructions']] == [(SITE, '48872c24'), (RET, 'c3')]
    assert acquisition['body']['bytes'] == 5 and acquisition['body']['end'] == 'return'
    paired = _paired_spans(dict(postStopCodeBand=raw['postStopCodeBand'], responses=responses))
    pe = retained.production_pe_type()(original.read_bytes(), backend_imports=True, large_image=True, allow_exports=False)
    old_op = manifest['operations'][str(SITE - pe.base)]
    assert old_op == dict(opcode=0, kind=0, length=1, bytes='6c', control='unsupported', successors=[], codeWindowRequired=True)
    assert [int(key) for key in manifest['operations'] if SITE & ~4095 <= pe.base + int(key) < (SITE & ~4095) + 4096] == [SITE - pe.base]
    old_windows = read(parent / 'execution-windows.json')
    binding = bind_title(manifest, old_windows, raw)
    assert (binding['observedRSP'], binding['observedRBP'], binding['observedStackQword']) == (0x7000ff60, TARGET, 0)
    transfer_proof(read(tqp), tqp, binding)
    old_spans = [(w['rva'], bytes.fromhex(w['hex'])) for w in old_windows]
    page = SITE & ~4095; current = _captured(paired, page, 4096)
    assert len(current) == 4096 and current[SITE - page:SITE - page + 5].hex() == '48872c24c3'
    assert not any(lo < page - pe.base + 4096 and page - pe.base < lo + len(data) for lo, data in old_spans)
    selected = [retained.admit_candidate(pe, paired, page, current)]
    decoder = _StreamDecoder(); body = []
    try:
        for at, form in ((SITE, '48872c24'), (RET, 'c3')):
            op = decoder.one(_captured(paired, at, 15))
            assert op['allowed'] and op['length'] == len(form) // 2
            assert _captured(paired, at, op['length']).hex() == form
            if at == SITE:
                assert op['opcode'] == 0x87 and op['width'] == 8 and op['reg'] == 5
                assert not op['registerOperand'] and op['base'] == 4 and op['index'] == -1 and op['displacement'] == 0
            else: assert op['opcode'] == 0xc3
            body.append(dict(address=hex(at), bytes=form, decoded=op, provenReached=at == SITE,
                instructionEffectsProvenExecuted=False, existingEmitterCoverage='existing-scalar-XCHG' if at == SITE else 'qualified-site-local-RET-policy'))
    finally: decoder.close()
    compiler = BASE / 'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
    emitters = [compiler / name for name in ('CompileBlocks.py', 'PreparePE.py', 'PrepareInstructions.py')]
    assert all(sha(path) == manifest['sourceSHA256']['jsnow/Compiler/' + path.name] for path in emitters)
    inputs = [parent / 'receipt.json', manifest_path, parent / 'execution-windows.json', parent / 'options.json',
        parent / 'execution-entry-roots.json', capture / 'receipt.json', capture / 'reentry.stdout',
        response_path, acquisition_path, BEFORE / 'receipt.json', BEFORE / 'reentry.stdout',
        qp, cqp, sqp, tqp, audit, PREVIOUS_AUDIT, original, DECODER, *emitters]
    evidence = {str(p.relative_to(ROOT)): sha(p) for p in inputs}
    ledger = dict(schema='jsnow.actual-stack-transfer-capture/1', evidenceSHA256=evidence,
        actualStop=hex(SITE), actualStatus=10, stackTransferAddress=hex(SITE), stackTransferBytes='48872c24c3',
        oldUnsupportedPlaceholder=old_op, missingCurrentWindowPlaceholder=True, priorSupportedBodyReplaced=False,
        snapshot=snapshot, instructions=body, capturedBodyInstructions=2, capturedBodyBytes=5, capturedBodyEnd='return',
        declaredReturnBinding=binding, declaredReturnQualificationSHA256=sha(tqp),
        observedRSP='0x7000ff60', observedRBP=hex(TARGET), observedStackQword='0x0',
        predictedTarget=hex(TARGET), predictionIsNotObservedTransfer=True,
        newSiteLocalReturnPolicyRequiresQualification=True, inheritedEmitterScopesUnchanged=True,
        globalReturnSitesUnchanged=True, inheritedExtensions=inherited, inheritedExplicitStops=10,
        retainedPrefixRecordsCompared=PREFIX, apiDispatchDelta=136, newAPIRecords=136,
        instructionEffectsProvenExecuted=False, wholeCallerQualified=False, newRoots=[], codeOrDataInvented=False)
    encoded = core.encoded(ledger); provenance = retained.digest(encoded)
    sources = old_spans + selected; union = retained.union_sources(sources)
    windows = retained.aligned_windows(union, manifest['operations'], provenance)
    checked = retained.validate_windows(pe, sources, manifest['operations'], windows, provenance)
    new_bytes = sum(len(data) for _, data in union) - sum(len(data) for _, data in retained.union_sources(old_spans))
    assert new_bytes == 4096 and len(windows) <= 512
    out.mkdir(); (out / 'code-provenance.json').write_bytes(encoded)
    frontiers = [dict(rva=SITE - pe.base, address=hex(SITE), bytes='48872c24', currentUnsupported=True,
        provenReached=True, newRootAdded=False, codeWindowRequired=True, missingCurrentWindowPlaceholder=True)]
    for name, value in (('execution-windows.json', windows), ('execution-entry-roots.json', roots), ('frontiers.json', frontiers)):
        (out / name).write_text(json.dumps(value, indent=2) + '\n')
    names = ('Scripts/plan_jsnow_stopped_stack_transfer.py', 'Scripts/jsnow_declared_ret_transfer.py',
        'Scripts/prepare_jsnow_signed_div_memory_batch.py', 'Scripts/plan_jsnow_stopped_signed_div_memory.py',
        'Scripts/plan_jsnow_captured_frontiers.py', 'Scripts/plan_jsnow_observed_windows.py', 'Scripts/jsnow_post_stop_requests.py',
        'Scripts/jsnow_object_constructor_startup_prefix.py', 'Scripts/audit_jsnow_object_constructor_api_tail.py',
        'Scripts/jsnow_array_compactor_startup_prefix.py', 'Scripts/audit_jsnow_array_compactor_api_tail.py',
        'Scripts/check_jsnow_constructor_batch_model.py')
    report = dict(status='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED',
        schema='jsnow.actual-stack-transfer-plan/1', sourceSHA256={name: sha(ROOT / name) for name in names},
        evidenceSHA256=evidence, previousPreparationReceiptSHA256=sha(parent / 'receipt.json'), planningParentPath=str(parent),
        capturePath=str(capture), captureReceiptSHA256=sha(capture / 'receipt.json'), manifestSHA256=sha(manifest_path),
        originalInputSHA256=manifest['inputSHA256'], decoderSHA256=manifest['decoderSHA256'],
        qualificationSHA256=sha(qp), capturedConversionQualificationSHA256=sha(cqp), structuralQualificationSHA256=sha(sqp),
        declaredReturnQualificationPath=str(tqp), declaredReturnQualificationSHA256=sha(tqp), declaredReturnBinding=binding,
        apiTailAuditSHA256=sha(audit), retainedAPITailAuditSHA256=sha(audit), comparisonValidatedAsSerializedJSON=True,
        capturedObservationPriorAuditSHA256=sha(PREVIOUS_AUDIT), retainedPrefixRecordsCompared=PREFIX,
        apiDispatchDelta=136, newAPIRecords=136, provenanceSHA256=provenance, **checked,
        stackTransferAddress=hex(SITE), stackTransferBytes='48872c24c3', capturedBodyInstructions=2, capturedBodyBytes=5,
        capturedBodyEnd='return', priorSupportedBodyReplaced=False, selectedCapturedPages=1, newCapturedBytes=new_bytes,
        rootListUnchanged=True, newRoots=[], inheritedExtensions=inherited, inheritedExplicitStops=10,
        newSiteLocalReturnPolicyRequiresQualification=True, inheritedEmitterScopesUnchanged=True,
        plannedNewEmitterScope='exact-site-local-RET-0x140cf50c0-to-0x1417f80e0', existingCompilerSourcesChanged=False,
        globalReturnSitesUnchanged=True, priorOperations=len(manifest['operations']), staticInstructionHeadroom=131072-len(manifest['operations']),
        caps=copy.deepcopy(retained.CAPS), discoveryPerformed=False, decoderInvoked=True, decoderUsedOnlyForBoundedCapturedLayout=True,
        compilerInvoked=False, parentLeafOnlyQualification=True, wholeParentRoutineEquivalenceClaimed=False,
        guestExecuted=False, runtimeChanged=False, originalGamePatched=False, gameFrameProduced=False, phoneUsed=False)
    report.update(windowsSHA256=sha(out / 'execution-windows.json'), rootListSHA256=sha(out / 'execution-entry-roots.json'))
    assert all(sha(ROOT / name) == value for name, value in evidence.items())
    assert all(sha(ROOT / name) == value for name, value in report['sourceSHA256'].items())
    report['artifactSHA256'] = {p.name: sha(p) for p in out.iterdir() if p.is_file()}
    (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('status', 'schema', 'selectedCapturedPages', 'newCapturedBytes', 'retainedPrefixRecordsCompared')}))


if __name__ == '__main__': main()
