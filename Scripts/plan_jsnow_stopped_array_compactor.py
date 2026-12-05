#!/usr/bin/env python3
"""Plan the paired array compactor at an actual missing-window guard stop.

The old unsupported placeholder contains an original image byte, not a supported
native implementation of the current body. Only the newly paired current page
may replace that coverage stop. Existing instruction semantics, guards, roots,
seven extension scopes, ten deliberate stops and execution bounds stay fixed.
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
from observe_jsnow_signed_div_memory_candidate import signed_proof, conversion_proof
from jsnow_signed_div_memory_startup_prefix import compare as previous_compare, AUDIT as PREVIOUS_AUDIT
from jsnow_scalar_initializer_startup_prefix import compare, AUDIT
from jsnow_post_stop_requests import DECODER, DECODER_SHA256, MAX_INSTRUCTIONS, MAX_BODY_BYTES, _paired_spans, _captured, _StreamDecoder

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
SITE, FORM, FIRST, PREFIX = 0x140a5cccc, '486381f8000000', 35420, 35452
PARENT, CAPTURE, BEFORE = [BASE / n for n in
    ('gta-observed-scalar-initializer-code-v1', 'gta-scalar-initializer-startup-v1', 'gta-signed-div-memory-startup-v1')]
EXTENSIONS = ('offlineCompilerExtension', 'unsignedDiv32Extension', 'packedIntegerFloatSiteExtension',
              'packedDoubleIntegerExtension', 'memoryUnpackExtension', 'signedDivMemory32Extension',
              'capturedPackedIntFloatExtension')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('parent', 'capture', 'qualification', 'conversions', 'structure', 'api-audit', 'original', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    parent, capture, qualification, conversions, structure, audit, original, out = [getattr(args, n).resolve() for n in
        ('parent', 'capture', 'qualification', 'conversions', 'structure', 'api_audit', 'original', 'output')]
    memory_proof = BASE / 'unpack-memory-lanes-qualified-v1/receipt.json'
    for path in (parent, capture, qualification, conversions, structure, audit, original, out): path.relative_to(BASE)
    assert parent == PARENT and capture == CAPTURE and audit == AUDIT
    assert not out.exists()
    assert all(out != p and p not in out.parents for p in
        (parent, capture, BEFORE, qualification.parent, conversions.parent, structure.parent,
         memory_proof.parent, BASE / 'registry-runtime-v2'))
    recipe = read(parent / 'receipt.json'); verify(parent, recipe)
    assert recipe['status'] == 'CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert recipe['specificCapturedScalarInitializerOnly'] and not recipe['runtimeChanged']
    manifest_path = parent / 'prepared/manifest.json'; manifest = read(manifest_path)
    assert sha(manifest_path) == recipe['manifestSHA256'] and sha(original) == manifest['inputSHA256']
    assert sha(DECODER) == manifest['decoderSHA256'] == DECODER_SHA256
    roots, options = read(parent / 'execution-entry-roots.json'), read(parent / 'options.json')
    retained.preserved_bindings(manifest, options, roots)
    inherited = {name: copy.deepcopy(manifest[name]) for name in EXTENSIONS}
    assert sum(bool(op.get('preparationScopeStop')) for op in manifest['operations'].values()) == 10
    proof, converted, structural, api, memory = [read(p) for p in (qualification, conversions, structure, audit, memory_proof)]
    for path, record in zip((qualification, conversions, structure, audit, memory_proof),
                            (proof, converted, structural, api, memory), strict=True): verify(path.parent, record)
    signed_proof(proof, qualification); conversion_proof(converted, conversions)
    assert qualification == Path(recipe['emitterQualificationPath']).resolve()
    assert conversions == Path(recipe['capturedConversionQualificationPath']).resolve()
    for name, path, record in (('signedDivMemory32Extension', qualification, proof),
                               ('capturedPackedIntFloatExtension', conversions, converted),
                               ('memoryUnpackExtension', memory_proof, memory)):
        extension = inherited[name]
        assert extension['qualificationSHA256'] == sha(path)
        assert extension['sourceSHA256'] == record['sourceSHA256'][extension['source']] == sha(ROOT / extension['source'])
    assert memory['status'] == 'EXACT_RIP_UNPACK_MEMORY_EFFECT_MATCHES_INTEL_AND_OWNED_CORE_NOT_GAMEPLAY'
    assert memory['supportedDestinationRegisters'] == [2, 3]
    assert structural['status'] == 'BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    assert structural['preparationReceiptSHA256'] == sha(parent / 'receipt.json')
    cp, raw_path = capture / 'receipt.json', capture / 'reentry.stdout'
    saved = metadata(cp, ('status', 'stage', 'sourceSHA256', 'artifactSHA256', 'preparedReceiptSHA256',
        'manifestSHA256', 'comparison', 'previousStartupReceiptSHA256', 'prefixQualificationSHA256',
        'capturedConversionQualificationSHA256', 'structureReceiptSHA256', 'retainedAPITailAuditSHA256',
        'nativeBudgetDelta', 'apiDispatchDelta', 'additionalBackendRecords', 'instructionCeiling',
        'nativeWallSeconds', 'processDeadlineSeconds', 'targetFollowupInstructions'))
    verify(capture, saved)
    assert saved['stage'] == 'complete' and saved['status'] == 'BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY'
    assert saved['preparedReceiptSHA256'] == sha(parent / 'receipt.json')
    assert saved['manifestSHA256'] == recipe['manifestSHA256']
    assert saved['prefixQualificationSHA256'] == sha(qualification)
    assert saved['capturedConversionQualificationSHA256'] == sha(conversions)
    assert saved['structureReceiptSHA256'] == sha(structure)
    assert saved['previousStartupReceiptSHA256'] == sha(BEFORE / 'receipt.json')
    assert saved['retainedAPITailAuditSHA256'] == sha(PREVIOUS_AUDIT)
    assert (saved['instructionCeiling'], saved['nativeWallSeconds'], saved['processDeadlineSeconds'],
            saved['targetFollowupInstructions']) == (18000000000, 1485, 1500, 4000000)
    prior = metadata(BEFORE / 'receipt.json', ('status', 'stage', 'sourceSHA256', 'artifactSHA256'))
    verify(BEFORE, prior); assert prior['stage'] == 'complete'
    before, raw = read(BEFORE / 'reentry.stdout'), read(raw_path)
    assert len(before['apiTrace']) == FIRST and len(raw['apiTrace']) == PREFIX
    assert not raw['apiTraceTruncated'] and not raw['interpreterInstructions'] and not raw['observationWallLimitReached']
    assert raw['apiCalls'] - before['apiCalls'] == saved['apiDispatchDelta'] == PREFIX - FIRST == 32
    assert raw['apiTrace'][FIRST:] == saved['additionalBackendRecords']
    assert raw['nativeInstructions'] - before['nativeInstructions'] == saved['nativeBudgetDelta'] == 40242
    previous = previous_compare(before, raw, manifest)
    assert json.loads(json.dumps(previous, allow_nan=False)) == saved['comparison']
    assert previous['priorAPIRecordsCompared'] == FIRST and previous['allPriorAPIRecordsCompared']
    assert api['status'] == 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    assert api['captureReceiptSHA256'] == sha(cp) and api['manifestSHA256'] == recipe['manifestSHA256']
    assert api['records'] == sum(api['functionCounts'].values()) == 32
    assert api['firstNewRecord'] == FIRST + 1 and api['retainedPrefixRecords'] == PREFIX
    comparison = compare(raw, raw, manifest)
    assert comparison['allPriorAPIRecordsCompared'] and comparison['priorAPIRecordsCompared'] == PREFIX
    assert comparison['retainedAPITailAuditSHA256'] == sha(audit)
    assert comparison['newAPITailIndependentlyAudited'] is False
    assert raw['status'] == 10 and raw['stopAddress'] == raw['resumeAddress'] == raw['stopTarget'] == hex(SITE)
    assert raw['instructionCeiling'] == 18000000000 and raw['followupInstructionLimit'] == 4000000
    snapshot = raw['sliceSamples'][-1]
    assert snapshot['ip'] == hex(SITE) and len(snapshot['registers']) == 16
    assert [int(snapshot['registers'][i], 16) for i in (1, 2, 8)] == [0x14267df00, 0x14267df00, 0x14267df00]
    assert raw['postStopCodeBandCPUResultAndSnapshotUnchanged'] is True
    response_path, acquisition_path = capture / 'post-stop-responses.jsonl', capture / 'post-stop-request-plan.json'
    responses = [json.loads(line) for line in response_path.read_text().splitlines()]
    assert responses[-1]['closed'] and responses[-1]['cpuResultAndSnapshotUnchanged']
    assert not responses[-1]['guestExecutionResumed']
    paired = _paired_spans(dict(postStopCodeBand=raw['postStopCodeBand'], responses=responses))
    acquisition = read(acquisition_path)
    assert acquisition['actualStop'] == SITE and not acquisition['originalGuestResumed']
    assert not acquisition['newRuntimePermissionsGranted']
    assert sha(acquisition_path) == saved['artifactSHA256']['post-stop-request-plan.json']
    captured_body = acquisition['body']
    assert captured_body['maximumInstructions'] == MAX_INSTRUCTIONS and captured_body['maximumBytes'] == MAX_BODY_BYTES
    assert len(captured_body['instructions']) == 17 and captured_body['bytes'] == 59 and captured_body['end'] == 'return'
    pe = retained.production_pe_type()(original.read_bytes(), backend_imports=True, large_image=True, allow_exports=False)
    old_op = manifest['operations'][str(SITE - pe.base)]
    assert old_op == dict(opcode=0, kind=0, length=1, bytes='83', control='unsupported', successors=[], codeWindowRequired=True)
    old_windows = read(parent / 'execution-windows.json')
    old_spans = [(w['rva'], bytes.fromhex(w['hex'])) for w in old_windows]
    assert not any(lo <= SITE - pe.base < lo + len(data) for lo, data in old_spans)
    selected = [retained.admit_candidate(pe, paired, SITE & ~4095, _captured(paired, SITE & ~4095, 4096))]
    assert len(selected[0][1]) == 4096 and _captured(paired, SITE, 7).hex() == FORM
    # The count is current paired guest data, never an original-image default.
    count_address = int(snapshot['registers'][1], 16) + 0xf8
    count_bytes = _captured(paired, count_address, 4)
    assert count_address == 0x14267dff8 and count_bytes == bytes(4)
    observed_count = dict(address=hex(count_address), bytes=count_bytes.hex(), operandWidthBytes=4,
        signedValue=int.from_bytes(count_bytes, 'little', signed=True), pairedCurrentBytes=True,
        instructionEffectsProvenExecuted=False)
    stack = snapshot['stackMemory']; sp = int(snapshot['registers'][4], 16)
    assert sp == 0x7000fe98 and stack['readable'] is True
    stack_bytes = bytes.fromhex(stack['hex']); stack_base = int(stack['address'], 16)
    assert len(stack_bytes) == stack['bytes'] and stack_base == sp - 64
    stack_offset = sp - stack_base
    actual_return = int.from_bytes(stack_bytes[stack_offset:stack_offset + 8], 'little')
    caller_address = 0x140a512e4
    caller = manifest['operations'][str(caller_address - pe.base)]
    assert caller['allowed'] and caller['control'] == 'call' and caller['opcode'] == 0xe8
    assert caller['length'] == 5 and caller['bytes'] == caller['guardExpectedBytes'] == 'e8e3b90000'
    assert caller['callTarget'] == SITE - pe.base
    assert caller_address + 5 + int.from_bytes(bytes.fromhex(caller['bytes'])[1:], 'little', signed=True) == SITE
    assert actual_return == caller_address + caller['length'] == 0x140a512e9
    assert any(lo <= caller_address - pe.base and caller_address - pe.base + 5 <= lo + len(data)
               and data[caller_address - pe.base - lo:caller_address - pe.base - lo + 5].hex() == caller['bytes']
               for lo, data in old_spans)
    guarded_caller = dict(address=hex(caller_address), bytes=caller['bytes'], target=hex(SITE),
        returnAddress=hex(actual_return), operation=copy.deepcopy(caller), previouslyGuarded=True,
        newlyPairedCurrentCallerBytes=False, futureExecutionInferred=False)
    expected = ('486381f8000000', '4d8bc8', '4c8d1cc1', '4d3bc3', '7416',
        '4c8bd2', '4d2bd0', '498b01', '4b89040a', '4983c108', '4d3bcb',
        '75f0', '4c2bc2', '488bc2', '49c1f803', '442981f8000000', 'c3')
    assert tuple(row['hex'] for row in captured_body['instructions']) == expected
    body, controls = [], []
    decoder, at = _StreamDecoder(), SITE
    try:
        for row in captured_body['instructions']:
            assert row['address'] == at
            captured = _captured(paired, at, min(15, MAX_BODY_BYTES - (at - SITE)))
            op = decoder.one(captured); length, opcode = op['length'], op['opcode']
            assert length == row['length'] and opcode == row['opcode'] and captured[:length].hex() == row['hex']
            assert op['allowed'] and not op['ripRelative'] and opcode not in (0xe8, 0xe9, 0xeb, 0xff)
            body.append(dict(address=hex(at), bytes=row['hex'], decoded=op,
                provenReached=at == SITE, instructionEffectsProvenExecuted=False,
                decoderBaselineAllowedIsNotCompilerAdmission=True))
            if 0x70 <= opcode <= 0x7f:
                controls.append(dict(source=hex(at), target=hex(at + length + op['displacement']),
                                     kind='conditional-branch', provenReached=False))
            at += length
        assert at - SITE == 59 and body[-1]['decoded']['opcode'] == 0xc3
        assert controls == [dict(source='0x140a5ccdd', target='0x140a5ccf5', kind='conditional-branch', provenReached=False),
                            dict(source='0x140a5ccf3', target='0x140a5cce5', kind='conditional-branch', provenReached=False)]
        assert acquisition['directCalleeCandidates'] == [] and acquisition['literalCandidates'] == []
    finally: decoder.close()
    memory_accesses = [
        dict(source='0x140a5cccc', baseRegister='RCX', displacement=0xf8, operandWidthBytes=4, access='read'),
        dict(source='0x140a5cce5', baseRegister='R9', displacement=0, operandWidthBytes=8, access='read'),
        dict(source='0x140a5cce8', baseRegister='R10', indexRegister='R9', scale=1,
             displacement=0, operandWidthBytes=8, access='write'),
        dict(source='0x140a5ccff', baseRegister='RCX', displacement=0xf8,
             operandWidthBytes=4, access='read-modify-write')]
    for access in memory_accesses:
        access.update(provenAccessed=False, runtimePermissionCheckRequired=True)
    sources = old_spans + selected; union = retained.union_sources(sources)
    inputs = [parent / 'receipt.json', manifest_path, parent / 'execution-windows.json',
        parent / 'execution-entry-roots.json', parent / 'options.json', cp, raw_path, response_path, acquisition_path,
        BEFORE / 'receipt.json', BEFORE / 'reentry.stdout', qualification, conversions, memory_proof, structure,
        audit, PREVIOUS_AUDIT, original, DECODER]
    evidence = {str(p.relative_to(ROOT)): sha(p) for p in inputs}
    ledger = dict(schema='jsnow.actual-array-compactor-capture/1', evidenceSHA256=evidence,
        actualStop=hex(SITE), actualStatus=10, arrayCompactorAddress=hex(SITE), arrayCompactorBytes=FORM,
        oldUnsupportedPlaceholder=copy.deepcopy(old_op), missingCurrentWindowPlaceholder=True,
        priorSupportedBodyReplaced=False, previousExpectedPlaceholderBytes='83', pairedCurrentPrefixBytes=FORM,
        snapshot=snapshot, instructions=body, capturedBodyInstructions=17, capturedBodyBytes=59, capturedBodyEnd='return',
        controlTargetCandidates=controls, directCallCandidates=[], ripRelativeCandidates=[],
        memoryAccessCandidates=memory_accesses, fixedCountAccessEndOffsetExclusive=0xfc,
        dynamicCopyRangeBoundedByPlan=False, observedCount=observed_count,
        runtimePermittedReadsAndWritesRequired=True,
        inheritedExtensions=inherited, inheritedExplicitStops=10,
        callerReturnInferred=False, actualCallerReturn=hex(actual_return), callerReturnStackOffset=0,
        callerReturnCorroborated=True, guardedCaller=guarded_caller, returnRequiresCheckedStackRead=True,
        stackRetainedWithoutReturnInference=True, retainedPrefixRecordsCompared=PREFIX,
        newAPIRecords=32, apiDispatchDelta=32, newRoots=[], codeOrDataInvented=False,
        instructionEffectsProvenExecuted=False, wholeCallerQualified=False,
        parentQualificationScope='prior-exact-memory-unpack-signed-division-and-self-conversion-forms-only')
    encoded = core.encoded(ledger); provenance = retained.digest(encoded)
    windows = retained.aligned_windows(union, manifest['operations'], provenance)
    checked = retained.validate_windows(pe, sources, manifest['operations'], windows, provenance)
    new_bytes = sum(len(data) for _, data in union) - sum(len(data) for _, data in retained.union_sources(old_spans))
    assert new_bytes == 4096
    out.mkdir(); (out / 'code-provenance.json').write_bytes(encoded)
    frontiers = [dict(rva=SITE - pe.base, address=hex(SITE), bytes=FORM, currentUnsupported=True,
        currentlyUndiscovered=False, provenReached=True, newRootAdded=False, instructionSupportUnknown=True,
        codeWindowRequired=True, missingCurrentWindowPlaceholder=True, oldUnsupportedPlaceholder=old_op,
        capturedPrefixHex=_captured(paired, SITE, 32).hex())]
    for name, value in (('execution-windows.json', windows), ('execution-entry-roots.json', roots), ('frontiers.json', frontiers)):
        (out / name).write_text(json.dumps(value, indent=2) + '\n')
    source_names = ('Scripts/plan_jsnow_stopped_array_compactor.py', 'Scripts/plan_jsnow_stopped_signed_div_memory.py',
        'Scripts/observe_jsnow_signed_div_memory_candidate.py', 'Scripts/plan_jsnow_observed_windows.py',
        'Scripts/plan_jsnow_captured_frontiers.py', 'Scripts/jsnow_post_stop_requests.py',
        'Scripts/jsnow_scalar_initializer_startup_prefix.py', 'Scripts/audit_jsnow_scalar_initializer_api_tail.py',
        'Scripts/jsnow_signed_div_memory_startup_prefix.py', 'Scripts/audit_jsnow_signed_div_memory_api_tail.py',
        'Scripts/check_jsnow_constructor_batch_model.py')
    report = dict(status='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED',
        schema='jsnow.actual-array-compactor-plan/1', plannerVersion=1, comparisonValidatedAsSerializedJSON=True,
        sourceSHA256={n: sha(ROOT / n) for n in source_names}, evidenceSHA256=evidence,
        previousPreparationReceiptSHA256=sha(parent / 'receipt.json'), planningParentPath=str(parent),
        capturePath=str(capture), captureReceiptSHA256=sha(cp), manifestSHA256=recipe['manifestSHA256'],
        originalInputSHA256=manifest['inputSHA256'], decoderSHA256=manifest['decoderSHA256'],
        qualificationSHA256=sha(qualification), capturedConversionQualificationSHA256=sha(conversions),
        inheritedMemoryUnpackQualificationSHA256=sha(memory_proof), structuralQualificationSHA256=sha(structure),
        apiTailAuditSHA256=sha(audit), retainedAPITailAuditSHA256=sha(audit),
        capturedObservationPriorAuditSHA256=sha(PREVIOUS_AUDIT), retainedPrefixRecordsCompared=PREFIX,
        newAPIRecords=32, apiDispatchDelta=32, provenanceSHA256=provenance, **checked,
        arrayCompactorAddress=hex(SITE), arrayCompactorBytes=FORM, capturedBodyInstructions=17,
        capturedBodyBytes=59, capturedBodyEnd='return', missingCurrentWindowPlaceholder=True,
        fixedCountAccessEndOffsetExclusive=0xfc, dynamicCopyRangeBoundedByPlan=False,
        observedCount=observed_count, runtimePermittedReadsAndWritesRequired=True,
        priorSupportedBodyReplaced=False, frontiers=1, stillUnsupportedFrontiers=1, selectedCapturedPages=1,
        newCapturedBytes=new_bytes, roots=len(roots), newRoots=[], rootListUnchanged=True,
        inheritedExtensions=inherited, inheritedExplicitStops=10, priorOperations=len(manifest['operations']),
        staticInstructionHeadroom=131072 - len(manifest['operations']), caps=copy.deepcopy(retained.CAPS),
        discoveryPerformed=False, decoderInvoked=True, decoderUsedOnlyForBoundedCapturedLayout=True,
        compilerInvoked=False, parentLeafOnlyQualification=True, wholeParentRoutineEquivalenceClaimed=False,
        callerReturnInferred=False, callerReturnCorroborated=True, actualCallerReturn=hex(actual_return),
        callerReturnStackOffset=0, guardedCaller=guarded_caller, returnRequiresCheckedStackRead=True, guestExecuted=False, runtimeChanged=False, instructionEmittersChanged=False,
        emitterScopesChanged=False, originalGamePatched=False, gameFrameProduced=False, phoneUsed=False)
    report.update(windowsSHA256=sha(out / 'execution-windows.json'), rootListSHA256=sha(out / 'execution-entry-roots.json'))
    assert all(sha(ROOT / n) == h for n, h in evidence.items())
    assert all(sha(ROOT / n) == h for n, h in report['sourceSHA256'].items())
    report['artifactSHA256'] = {p.name: sha(p) for p in out.iterdir() if p.is_file()}
    (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('status', 'schema', 'capturedBodyInstructions', 'capturedBodyBytes',
        'selectedCapturedPages', 'newCapturedBytes', 'retainedPrefixRecordsCompared')}, indent=2))


if __name__ == '__main__': main()
