#!/usr/bin/env python3
"""Plan the actually stopped signed DWORD memory division, without admission.

Only saved paired image bytes are decoded. The stopped operand's address is
known from RBX, but its four current bytes were NOT captured. No divisor,
quotient, remainder, whole caller behavior or later call is inferred. The next
preparation must retain every earlier instruction/API contract and explicit
stop. This plan admits no semantics; a later combined builder may admit the
division and the two recorded conversion sites only through distinct exact
instruction proofs. Their captured presence does not establish execution.
"""
import argparse
import copy
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
import plan_jsnow_captured_frontiers as retained
from plan_jsnow_observed_windows import field
from jsnow_packed_sites_startup_prefix import compare as previous_compare, AUDIT as PREVIOUS_AUDIT
from jsnow_unpack_memory_startup_prefix import compare, AUDIT
from jsnow_post_stop_requests import (
    DECODER, DECODER_SHA256, MAX_INSTRUCTIONS, MAX_BODY_BYTES,
    _paired_spans, _captured, _StreamDecoder,
)

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
SITE, FORM, PREFIX, FIRST = 0x14096240f, 'f77b24', 34977, 34897
PARENT = BASE / 'gta-observed-unpack-memory-code-v2'
CAPTURE = BASE / 'gta-unpack-memory-startup-v1'
BEFORE = BASE / 'gta-double-conversion-startup-v1'
LATER_CONVERSIONS = {0x140962454: '0f5bc9', 0x140962457: '0f5bc0'}


def verify(folder, record):
    core.verify_files(folder, record)
    for key in ('inputSHA256', 'evidenceSHA256'):
        for name, expected in record.get(key, {}).items():
            assert sha(ROOT / name) == expected, (key, name)


def metadata(path, keys):
    return {key: field(path, key, True) for key in keys}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('parent', 'capture', 'qualification', 'structure', 'api-audit', 'original', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    parent, capture, qualification, structure, audit, original, out = [
        getattr(args, name).resolve() for name in
        ('parent', 'capture', 'qualification', 'structure', 'api_audit', 'original', 'output')]
    for path in (parent, capture, qualification, structure, audit, original, out):
        path.relative_to(BASE)
    assert parent == PARENT and capture == CAPTURE and audit == AUDIT
    assert not out.exists()
    assert all(out != protected and protected not in out.parents for protected in
               (parent, capture, BEFORE, qualification.parent, structure.parent, BASE / 'registry-runtime-v2'))
    recipe = read(parent / 'receipt.json')
    verify(parent, recipe)
    assert recipe['status'] == 'CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert recipe['specificNewMemoryUnpackOnly'] and not recipe['runtimeChanged']
    manifest_path = parent / 'prepared/manifest.json'
    manifest = read(manifest_path)
    assert sha(manifest_path) == recipe['manifestSHA256']
    assert sha(original) == manifest['inputSHA256']
    assert sha(DECODER) == manifest['decoderSHA256'] == DECODER_SHA256
    roots, options = read(parent / 'execution-entry-roots.json'), read(parent / 'options.json')
    retained.preserved_bindings(manifest, options, roots)

    proof, structural, api = [read(path) for path in (qualification, structure, audit)]
    for path, record in ((qualification, proof), (structure, structural), (audit, api)):
        verify(path.parent, record)
    assert proof['status'] == 'EXACT_RIP_UNPACK_MEMORY_EFFECT_MATCHES_INTEL_AND_OWNED_CORE_NOT_GAMEPLAY'
    extension = manifest['memoryUnpackExtension']
    assert extension['source'] == 'Scripts/jsnow_unpack_memory.py'
    assert extension['admittedAddresses'] == [0x14196aa2f, 0x14196aa57, 0x14196aa82, 0x14196aab0]
    assert extension['supportedForms'] == proof['referenceSites'] == {
        '0x14196aa2f': '0f14154ab50800', '0x14196aa57': '0f141522b50800',
        '0x14196aa82': '0f1415f7b40800', '0x14196aab0': '0f141dc9b40800'}
    assert extension['onlyExactCapturedForms'] and extension['alignedReadableM128SubsetOnly']
    assert extension['supportedDestinationRegisters'] == proof['supportedDestinationRegisters'] == [2, 3]
    assert proof['referenceBodiesIdenticalWithinDestination']
    assert extension['qualificationSHA256'] == recipe['emitterQualificationSHA256'] == sha(qualification)
    for helper in ('Scripts/jsnow_unpack_memory.py', 'Scripts/jsnow_unpack_low_memory.py'):
        assert proof['sourceSHA256'][helper] == sha(ROOT / helper)
    assert extension['sourceSHA256'] == proof['sourceSHA256'][extension['source']]
    assert [row['optimization'] for row in proof['checks']] == ['O1', 'O3']
    assert all(row['intelHardwareOracle'] and row['intelCases'] == 32768 and row['sourceAliasCases'] == 8192
               and row['rejections'] == 65536 and row['destinationRegisters'] == [2, 3] for row in proof['checks'])
    assert [row['optimization'] for row in proof['coreChecks']] == ['O1', 'O3']
    assert all(row['realCoreCases'] == 24 and row['memoryPermissionsAndInstructionGuards']
               and row['destinationRegisters'] == [2, 3] for row in proof['coreChecks'])
    assert structural['status'] == 'BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    assert structural['preparationReceiptSHA256'] == sha(parent / 'receipt.json')

    cp, raw_path = capture / 'receipt.json', capture / 'reentry.stdout'
    saved = metadata(cp, ('status', 'stage'))
    assert saved['stage'] == 'complete' and saved['status'] == 'BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY'
    saved.update(metadata(cp, (
        'sourceSHA256', 'artifactSHA256', 'preparedReceiptSHA256',
        'manifestSHA256', 'comparison', 'sharedSnapshotComparison', 'previousStartupReceiptSHA256',
        'prefixQualificationSHA256', 'structureReceiptSHA256', 'retainedAPITailAuditSHA256',
        'nativeBudgetDelta', 'apiDispatchDelta', 'additionalBackendRecords',
        'instructionCeiling', 'nativeWallSeconds', 'processDeadlineSeconds', 'targetFollowupInstructions')))
    verify(capture, saved)
    assert saved['preparedReceiptSHA256'] == sha(parent / 'receipt.json')
    assert saved['manifestSHA256'] == recipe['manifestSHA256']
    assert saved['prefixQualificationSHA256'] == sha(qualification)
    assert saved['structureReceiptSHA256'] == sha(structure)
    assert saved['previousStartupReceiptSHA256'] == sha(BEFORE / 'receipt.json')
    # The completed observation retained the old 34,897-event audit. The new
    # 80-event audit belongs to THIS capture and establishes the next prefix.
    assert saved['retainedAPITailAuditSHA256'] == sha(PREVIOUS_AUDIT)
    assert (saved['instructionCeiling'], saved['nativeWallSeconds'], saved['processDeadlineSeconds'],
            saved['targetFollowupInstructions']) == (18000000000, 1485, 1500, 4000000)
    assert saved['apiDispatchDelta'] == PREFIX - FIRST == 80
    prior = metadata(BEFORE / 'receipt.json', ('status', 'stage', 'sourceSHA256', 'artifactSHA256'))
    assert prior['stage'] == 'complete' and 'OBSERVED_NOT_GAMEPLAY' in prior['status']
    verify(BEFORE, prior)
    assert api['status'] == 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    assert api['captureReceiptSHA256'] == sha(cp) and api['manifestSHA256'] == recipe['manifestSHA256']
    assert api['records'] == sum(api['functionCounts'].values()) == PREFIX - FIRST
    assert api['firstNewRecord'] == FIRST + 1 and api['retainedPrefixRecords'] == PREFIX
    before, raw = read(BEFORE / 'reentry.stdout'), read(raw_path)
    assert len(before['apiTrace']) == FIRST and len(raw['apiTrace']) == PREFIX
    assert not raw['apiTraceTruncated'] and not raw['interpreterInstructions'] and not raw['observationWallLimitReached']
    assert raw['apiCalls'] - before['apiCalls'] == saved['apiDispatchDelta']
    assert raw['apiTrace'][FIRST:] == saved['additionalBackendRecords']
    assert raw['nativeInstructions'] - before['nativeInstructions'] == saved['nativeBudgetDelta'] == 16839
    prior_comparison = previous_compare(before, raw, manifest)
    assert json.loads(json.dumps(prior_comparison, allow_nan=False)) == saved['comparison']
    assert prior_comparison['allPriorAPIRecordsCompared'] and prior_comparison['priorAPIRecordsCompared'] == FIRST
    comparison = compare(raw, raw, manifest)
    assert comparison['allPriorAPIRecordsCompared'] and comparison['priorAPIRecordsCompared'] == PREFIX
    assert comparison['retainedAPITailAuditSHA256'] == sha(audit)
    assert comparison['newAPITailIndependentlyAudited'] is False
    assert raw['instructionCeiling'] == 18000000000 and raw['followupInstructionLimit'] == 4000000
    assert raw['status'] == 9 and int(raw['resumeAddress'], 16) == int(raw['stopAddress'], 16) == SITE
    assert int(raw['stopTarget'], 16) == 0
    snapshot = raw['sliceSamples'][-1]
    assert int(snapshot['ip'], 16) == SITE and len(snapshot['registers']) == 16
    assert [int(snapshot['registers'][n], 16) for n in (0, 2, 3)] == [0x5f0c, 0, 0x14261a1f0]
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
    capture_body = acquisition['body']
    assert capture_body['maximumInstructions'] == MAX_INSTRUCTIONS and capture_body['maximumBytes'] == MAX_BODY_BYTES
    assert len(capture_body['instructions']) == 31 and capture_body['bytes'] == 112 and capture_body['end'] == 'return'
    pe = retained.production_pe_type()(original.read_bytes(), backend_imports=True, large_image=True, allow_exports=False)
    old_op = manifest['operations'][str(SITE - pe.base)]
    assert old_op['control'] == 'unsupported' and not old_op.get('preparationScopeStop')
    assert old_op['bytes'] == old_op['guardExpectedBytes'] == FORM
    page = SITE & ~4095
    selected = [retained.admit_candidate(pe, paired, page, _captured(paired, page, 4096))]
    body, direct, references, controls, later = [], [], [], [], []
    decoder, at = _StreamDecoder(), SITE
    try:
        for row in capture_body['instructions']:
            assert row['address'] == at
            captured = _captured(paired, at, min(15, MAX_BODY_BYTES - (at - SITE)))
            op = decoder.one(captured)
            length, opcode = op['length'], op['opcode']
            assert length == row['length'] and opcode == row['opcode'] and captured[:length].hex() == row['hex']
            if at == SITE:
                assert row['hex'] == FORM and opcode == 0xf7 and op['alu'] == op['reg'] == 7
                assert length == 3 and op['width'] == 4 and not op['registerOperand']
                assert op['address64'] and not op['ripRelative'] and op['base'] == 3
                assert op['index'] == -1 and op['displacement'] == 36
                assert not any(op.get(k) for k in ('segment', 'locked', 'repeat', 'operand16', 'rex', 'rexW'))
            if at in LATER_CONVERSIONS:
                assert row['hex'] == LATER_CONVERSIONS[at] and opcode == 0x15b
                assert manifest['operations'].get(str(at - pe.base)) is None
                later.append(dict(address=hex(at), bytes=row['hex'], provenReached=False,
                    priorUndiscovered=True, admittedByThisPlan=False,
                    requiresIndependentAddressAndExactFormAdmission=True))
            body.append(dict(address=hex(at), bytes=row['hex'], decoded=op,
                provenReached=at == SITE, instructionEffectsProvenExecuted=False))
            if op.get('ripRelative'):
                address = at + length + op['displacement']
                references.append(dict(source=at, address=address,
                    classification='RIP-relative-data-or-address-candidate-not-proven-accessed'))
            conditional = 0x70 <= opcode <= 0x7f or 0x180 <= opcode <= 0x18f
            if opcode == 0xe8:
                direct.append(dict(source=at, target=at + length + op['displacement'],
                    classification='linear-body-direct-callee-candidate-not-proven-reached'))
            elif opcode in (0xe9, 0xeb) or conditional:
                controls.append(dict(source=hex(at), target=hex(at + length + op['displacement']),
                    kind='conditional-branch' if conditional else 'direct-tail-jump', provenReached=False))
            at += length
        assert at - SITE == 112 and body[-1]['decoded']['opcode'] == 0xc3
        assert [row['address'] for row in later] == list(map(hex, LATER_CONVERSIONS))
        assert direct == acquisition['directCalleeCandidates']
        assert references == [{key: row[key] for key in ('source', 'address', 'classification')}
            for row in acquisition['literalCandidates'] if
            row['classification'] == 'RIP-relative-data-or-address-candidate-not-proven-accessed']
    finally:
        decoder.close()
    operand_address = (int(snapshot['registers'][3], 16) + 36) & ((1 << 64) - 1)
    assert operand_address == 0x14261a214 and _captured(paired, operand_address, 4) == b''
    operand = dict(baseRegister=3, displacement=36, address=hex(operand_address), operandWidthBytes=4,
        pairedCurrentBytes=False, bytes=None, actualDivisorObserved=False,
        runtimePermittedReadRequired=True, provenAccessed=False,
        missingCaptureIsNotZero=True, originalImageBytesNotUsedAsCurrentOperand=True)
    dividend = dict(lowEAX='0x5f0c', highEDX='0x0', signedDividendBits='0x5f0c',
        observedRegisters=True, quotientPredicted=False, remainderPredicted=False)
    old_windows = read(parent / 'execution-windows.json')
    old_spans = [(window['rva'], bytes.fromhex(window['hex'])) for window in old_windows]
    sources = old_spans + selected
    union = retained.union_sources(sources)
    inputs = [parent / 'receipt.json', manifest_path, parent / 'execution-windows.json',
        parent / 'execution-entry-roots.json', parent / 'options.json', cp, raw_path, response_path,
        acquisition_path, BEFORE / 'receipt.json', BEFORE / 'reentry.stdout',
        qualification, structure, audit, PREVIOUS_AUDIT, original, DECODER]
    evidence = {str(path.relative_to(ROOT)): sha(path) for path in inputs}
    ledger = dict(schema='jsnow.actual-signed-div-memory-capture/1', evidenceSHA256=evidence,
        actualStop=hex(SITE), divisionAddress=hex(SITE), divisionBytes=FORM,
        memoryOperand=operand, actualDividend=dividend,
        snapshot=snapshot, originalMXCSRObserved=False, instructions=body,
        capturedBodyInstructions=len(body), capturedBodyBytes=112, capturedBodyEnd='return',
        ripRelativeCandidates=references, directCallCandidates=direct, controlTargetCandidates=controls,
        laterPackedIntegerFloatCandidates=later, laterPackedIntegerFloatSitesAdmitted=False,
        callerReturnInferred=False, actualCallerReturn=None, callerReturnStackOffset=None,
        stackRetainedWithoutReturnInference=True, retainedPrefixRecordsCompared=PREFIX,
        newAPIRecords=PREFIX - FIRST, apiDispatchDelta=80,
        parentQualificationScope='prior-four-exact-memory-unpack-sites-only',
        wholeCallerQualified=False, newRoots=[], codeOrDataInvented=False,
        calleesProvenExecuted=False, decoderBaselineAllowedIsNotCompilerAdmission=True)
    encoded = (json.dumps(ledger, sort_keys=True, separators=(',', ':')) + '\n').encode()
    provenance = retained.digest(encoded)
    windows = retained.aligned_windows(union, manifest['operations'], provenance)
    checked = retained.validate_windows(pe, sources, manifest['operations'], windows, provenance)
    identical = [(row['rva'], row['hex']) for row in windows] == [(row['rva'], row['hex']) for row in old_windows]
    out.mkdir()
    (out / 'code-provenance.json').write_bytes(encoded)
    frontiers = [dict(rva=SITE - pe.base, address=hex(SITE), bytes=FORM,
        currentUnsupported=True, currentlyUndiscovered=False, provenReached=True,
        newRootAdded=False, capturedPrefixHex=_captured(paired, SITE, 32).hex())]
    for name, value in (('execution-windows.json', windows), ('execution-entry-roots.json', roots), ('frontiers.json', frontiers)):
        (out / name).write_text(json.dumps(value, indent=2) + '\n')
    source_paths = (Path(__file__), ROOT / 'Scripts/plan_jsnow_stopped_unpack_memory_v2.py',
        ROOT / 'Scripts/plan_jsnow_observed_windows.py', ROOT / 'Scripts/plan_jsnow_captured_frontiers.py',
        ROOT / 'Scripts/jsnow_post_stop_requests.py', ROOT / 'Scripts/jsnow_packed_sites_startup_prefix.py',
        ROOT / 'Scripts/jsnow_unpack_memory_startup_prefix.py', ROOT / 'Scripts/audit_jsnow_unpack_memory_api_tail.py',
        ROOT / 'Scripts/check_jsnow_constructor_batch_model.py')
    report = dict(status='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED',
        schema='jsnow.actual-signed-div-memory-plan/1', plannerVersion=1,
        comparisonValidatedAsSerializedJSON=True, sourceSHA256={str(path.relative_to(ROOT)): sha(path) for path in source_paths},
        evidenceSHA256=evidence, previousPreparationReceiptSHA256=sha(parent / 'receipt.json'),
        planningParentPath=str(parent), capturePath=str(capture), captureReceiptSHA256=sha(cp),
        manifestSHA256=recipe['manifestSHA256'], originalInputSHA256=manifest['inputSHA256'],
        decoderSHA256=manifest['decoderSHA256'], qualificationSHA256=sha(qualification),
        structuralQualificationSHA256=sha(structure), apiTailAuditSHA256=sha(audit),
        retainedAPITailAuditSHA256=sha(audit), capturedObservationPriorAuditSHA256=sha(PREVIOUS_AUDIT),
        retainedPrefixRecordsCompared=PREFIX, newAPIRecords=PREFIX - FIRST, apiDispatchDelta=80,
        provenanceSHA256=provenance, **checked, frontiers=1, stillUnsupportedFrontiers=1,
        divisionAddress=hex(SITE), divisionBytes=FORM, memoryOperand=operand, actualDividend=dividend,
        capturedBodyInstructions=len(body), capturedBodyBytes=112, capturedBodyEnd='return',
        laterPackedIntegerFloatCandidates=later, laterPackedIntegerFloatSitesAdmitted=False,
        executionWindowsByteIdenticalExceptProvenance=identical, selectedCapturedPages=1,
        newCapturedBytes=sum(len(data) for _, data in union) - sum(len(data) for _, data in retained.union_sources(old_spans)),
        roots=len(roots), newRoots=[], rootListUnchanged=True, priorOperations=len(manifest['operations']),
        staticInstructionHeadroom=131072 - len(manifest['operations']), caps=copy.deepcopy(retained.CAPS),
        discoveryPerformed=False, decoderInvoked=True, decoderUsedOnlyForBoundedCapturedLayout=True,
        compilerInvoked=False, parentLeafOnlyQualification=True, wholeParentRoutineEquivalenceClaimed=False,
        parentQualificationScope='prior-four-exact-memory-unpack-sites-only', wholeCallerQualified=False,
        callerReturnInferred=False, guestExecuted=False, runtimeChanged=False, instructionEmittersChanged=False,
        originalGamePatched=False, gameFrameProduced=False, phoneUsed=False)
    report['windowsSHA256'] = sha(out / 'execution-windows.json')
    report['rootListSHA256'] = sha(out / 'execution-entry-roots.json')
    assert all(sha(ROOT / name) == digest for name, digest in evidence.items())
    assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
    report['artifactSHA256'] = {path.name: sha(path) for path in out.iterdir() if path.is_file()}
    (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('status', 'schema', 'frontiers', 'capturedBodyInstructions',
        'capturedBodyBytes', 'selectedCapturedPages', 'newCapturedBytes', 'retainedPrefixRecordsCompared')}, indent=2))


if __name__ == '__main__':
    main()
