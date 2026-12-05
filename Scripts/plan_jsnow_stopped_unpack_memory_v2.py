#!/usr/bin/env python3
"""Plan four captured RIP-relative UNPCKLPS sites, without admission.

The prospective address is not evidence. A completed exact stop, unchanged full
API history, current paired code and all sixteen operand bytes are mandatory.
Body length/end come from the retained bounded acquisition, never a guessed
function boundary or caller return. This planner does not qualify semantics. Version 2 compares the full retained
comparison in the same JSON value domain used by the observer receipt.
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
from jsnow_packed_sites_startup_prefix import compare, AUDIT
from jsnow_post_stop_requests import (
    DECODER, DECODER_SHA256, MAX_INSTRUCTIONS, MAX_BODY_BYTES,
    _paired_spans, _captured, _StreamDecoder,
)

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
SITE, FORM, OPERAND, PREFIX = 0x14196aa2f, '0f14154ab50800', 0x1419f5f80, 34897
SITES = {SITE: FORM, 0x14196aa57: '0f141522b50800',
         0x14196aa82: '0f1415f7b40800', 0x14196aab0: '0f141dc9b40800'}
PARENT = BASE / 'gta-observed-double-conversion-code-v1'
CAPTURE = BASE / 'gta-double-conversion-startup-v1'
BEFORE = BASE / 'gta-packed-sites-startup-v1'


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
               (parent, capture, BEFORE, qualification.parent, structure.parent))
    recipe = read(parent / 'receipt.json')
    verify(parent, recipe)
    assert recipe['status'] == 'CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert recipe['specificNewFloatingConversionsOnly'] and not recipe['runtimeChanged']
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
    assert proof['status'] == 'EXACT_PACKED_DOUBLE_INTEGER_CONVERSIONS_MATCH_INTEL_WITH_EXPLICIT_REJECTIONS_NOT_GAMEPLAY'
    assert proof['supportedForms'] == ['660fe6c2', 'f30fe6d0']
    assert [row['optimization'] for row in proof['checks']] == ['O1', 'O3']
    assert all(row['intelHardwareOracle'] for row in proof['checks'])
    assert [row['optimization'] for row in proof['coreChecks']] == ['O1', 'O3']
    assert all(row['realCoreCases'] == 10 and row['generatedBudgetAndGuards'] and row['bothForms']
               for row in proof['coreChecks'])
    # This standalone proof has no GTA preparationReceiptSHA256. Its exact
    # helper and qualification are instead bound by the actual parent manifest.
    extension = manifest['packedDoubleIntegerExtension']
    assert extension['admittedAddresses'] == [0x1417fa18b, 0x1417fa197]
    assert extension['supportedForms'] == {'0x1417fa18b': '660fe6c2', '0x1417fa197': 'f30fe6d0'}
    assert extension['onlyExactCapturedForms'] and extension['defaultMaskedMXCSRSubsetOnly']
    assert extension['qualificationSHA256'] == recipe['emitterQualificationSHA256'] == sha(qualification)
    assert extension['sourceSHA256'] == proof['sourceSHA256'][extension['source']] == sha(ROOT / extension['source'])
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
    assert saved['retainedAPITailAuditSHA256'] == sha(audit)
    assert (saved['instructionCeiling'], saved['nativeWallSeconds'], saved['processDeadlineSeconds'],
            saved['targetFollowupInstructions']) == (18000000000, 1485, 1500, 4000000)
    assert saved['apiDispatchDelta'] == 0 and saved['additionalBackendRecords'] == []
    prior = metadata(BEFORE / 'receipt.json', ('status', 'stage', 'sourceSHA256', 'artifactSHA256', 'manifestSHA256'))
    assert prior['stage'] == 'complete' and 'OBSERVED_NOT_GAMEPLAY' in prior['status']
    verify(BEFORE, prior)
    # The historical audit belongs to BEFORE, not this zero-event continuation.
    assert api['status'] == 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    assert api['captureReceiptSHA256'] == sha(BEFORE / 'receipt.json')
    assert api['manifestSHA256'] == prior['manifestSHA256']
    assert api['records'] == sum(api['functionCounts'].values()) == 102
    assert api['firstNewRecord'] == 34796 and api['retainedPrefixRecords'] == PREFIX
    before, raw = read(BEFORE / 'reentry.stdout'), read(raw_path)
    assert len(before['apiTrace']) == len(raw['apiTrace']) == PREFIX
    assert not raw['apiTraceTruncated'] and not raw['interpreterInstructions'] and not raw['observationWallLimitReached']
    assert raw['apiCalls'] == before['apiCalls'] and raw['nativeInstructions'] - before['nativeInstructions'] == saved['nativeBudgetDelta'] >= 0
    comparison = compare(before, raw, manifest)
    # Receipt JSON stringifies integer FLS-slot keys. Compare the exact JSON
    # value, preserving every record/result while matching that serialization.
    assert json.loads(json.dumps(comparison, allow_nan=False)) == saved['comparison']
    assert comparison['allPriorAPIRecordsCompared'] and comparison['priorAPIRecordsCompared'] == PREFIX
    assert comparison['retainedAPITailAuditSHA256'] == sha(audit)
    assert comparison['newAPITailIndependentlyAudited'] is False
    assert raw['instructionCeiling'] == 18000000000 and raw['followupInstructionLimit'] == 4000000
    assert raw['status'] == 9 and int(raw['resumeAddress'], 16) == int(raw['stopAddress'], 16) == SITE
    assert int(raw['stopTarget'], 16) == 0
    snapshot = raw['sliceSamples'][-1]
    assert int(snapshot['ip'], 16) == SITE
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
    assert 0 < len(capture_body['instructions']) <= MAX_INSTRUCTIONS and 0 < capture_body['bytes'] <= MAX_BODY_BYTES
    assert capture_body['end'] in ('return', 'unconditional-or-indirect-transfer',
        'paired-code-or-body-byte-bound', 'body-byte-bound', 'instruction-count-bound')
    pe = retained.production_pe_type()(original.read_bytes(), backend_imports=True, large_image=True, allow_exports=False)
    site_rows = []
    for address, form in SITES.items():
        old_op = manifest['operations'].get(str(address - pe.base))
        if address == SITE:
            assert old_op['control'] == 'unsupported' and not old_op.get('preparationScopeStop')
            assert old_op['bytes'] == old_op['guardExpectedBytes'] == form
        else:
            assert old_op is None
        site_rows.append(dict(address=hex(address), bytes=form, provenReached=address == SITE,
            instructionEffectsProvenExecuted=False, priorUnsupported=old_op is not None,
            priorUndiscovered=old_op is None))
    page = SITE & ~4095
    selected = [retained.admit_candidate(pe, paired, page, _captured(paired, page, 4096))]
    assert len(selected[0][1]) == 4096
    operand_bytes = _captured(paired, OPERAND, 16)
    assert len(operand_bytes) == 16 and OPERAND % 16 == 0
    body, direct, references, controls, decoded_sites = [], [], [], [], []
    decoder, at = _StreamDecoder(), SITE
    try:
        for row in capture_body['instructions']:
            assert row['address'] == at
            captured = _captured(paired, at, min(15, MAX_BODY_BYTES - (at - SITE)))
            op = decoder.one(captured)
            length, opcode = op['length'], op['opcode']
            assert length == row['length'] and opcode == row['opcode'] and captured[:length].hex() == row['hex']
            if opcode == 0x114 and not op['registerOperand']:
                assert at in SITES and row['hex'] == SITES[at] and length == 7
                assert op['ripRelative'] and not op['registerOperand'] and not op['repeat'] and not op['operand16']
                assert not op['locked'] and not op['segment'] and not op['rex']
                assert op['reg'] == (3 if at == 0x14196aab0 else 2)
                assert at + length + op['displacement'] == OPERAND
                decoded_sites.append(at)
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
        assert at - SITE == capture_body['bytes']
        assert decoded_sites == list(SITES)
        last = body[-1]['decoded']
        if capture_body['end'] == 'return':
            assert last['opcode'] in (0xc2, 0xc3)
        elif capture_body['end'] == 'unconditional-or-indirect-transfer':
            assert last['opcode'] in (0xe9, 0xeb) or last['opcode'] == 0xff and last.get('alu') in (2, 3, 4, 5)
        elif capture_body['end'] == 'instruction-count-bound':
            assert len(body) == MAX_INSTRUCTIONS
        elif capture_body['end'] == 'body-byte-bound':
            assert at - SITE == MAX_BODY_BYTES
        else:
            assert not _captured(paired, at, min(15, MAX_BODY_BYTES - (at - SITE)))
        assert direct == acquisition['directCalleeCandidates']
        assert references == [{key: row[key] for key in ('source', 'address', 'classification')}
            for row in acquisition['literalCandidates'] if
            row['classification'] == 'RIP-relative-data-or-address-candidate-not-proven-accessed']
    finally:
        decoder.close()

    old_windows = read(parent / 'execution-windows.json')
    old_spans = [(window['rva'], bytes.fromhex(window['hex'])) for window in old_windows]
    sources = old_spans + selected
    union = retained.union_sources(sources)
    inputs = [parent / 'receipt.json', manifest_path, parent / 'execution-windows.json',
        parent / 'execution-entry-roots.json', parent / 'options.json', cp, raw_path, response_path,
        acquisition_path, BEFORE / 'receipt.json', BEFORE / 'reentry.stdout',
        qualification, structure, audit, original, DECODER]
    evidence = {str(path.relative_to(ROOT)): sha(path) for path in inputs}
    operand = dict(address=hex(OPERAND), bytes=operand_bytes.hex(), operandWidthBytes=16,
        pairedCurrentBytes=True, alignmentBytes=16, provenAccessed=False)
    ledger = dict(schema='jsnow.actual-unpack-memory-capture/1', evidenceSHA256=evidence,
        actualStop=hex(SITE), memoryUnpackAddress=hex(SITE), memoryUnpackBytes=FORM, memoryOperand=operand,
        memoryUnpackAddresses=list(map(hex, SITES)), memoryUnpackSites=site_rows,
        snapshot=snapshot, instructions=body, capturedBodyInstructions=len(body),
        capturedBodyBytes=capture_body['bytes'], capturedBodyEnd=capture_body['end'],
        ripRelativeCandidates=references, directCallCandidates=direct, controlTargetCandidates=controls,
        callerReturnInferred=False, actualCallerReturn=None, callerReturnStackOffset=None,
        stackRetainedWithoutReturnInference=True, historicalAuditAppliesToPriorCaptureOnly=True,
        retainedPrefixRecordsCompared=PREFIX, newAPIRecords=0, apiDispatchDelta=0,
        parentQualificationScope='prior-two-exact-double-integer-conversions-only',
        wholeMathRoutineQualified=False, newRoots=[], codeOrDataInvented=False,
        calleesProvenExecuted=False, decoderBaselineAllowedIsNotCompilerAdmission=True)
    encoded = (json.dumps(ledger, sort_keys=True, separators=(',', ':')) + '\n').encode()
    provenance = retained.digest(encoded)
    windows = retained.aligned_windows(union, manifest['operations'], provenance)
    checked = retained.validate_windows(pe, sources, manifest['operations'], windows, provenance)
    identical = [(row['rva'], row['hex']) for row in windows] == [(row['rva'], row['hex']) for row in old_windows]
    out.mkdir()
    (out / 'code-provenance.json').write_bytes(encoded)
    frontiers = [dict(rva=address - pe.base, address=hex(address), bytes=form,
        currentUnsupported=address == SITE, currentlyUndiscovered=address != SITE,
        provenReached=address == SITE, newRootAdded=False,
        capturedPrefixHex=_captured(paired, address, 32).hex()) for address, form in SITES.items()]
    for name, value in (('execution-windows.json', windows), ('execution-entry-roots.json', roots), ('frontiers.json', frontiers)):
        (out / name).write_text(json.dumps(value, indent=2) + '\n')
    source_paths = (Path(__file__), ROOT / 'Scripts/plan_jsnow_stopped_unpack_memory.py',
        ROOT / 'Scripts/plan_jsnow_stopped_double_conversions.py',
        ROOT / 'Scripts/plan_jsnow_observed_windows.py', ROOT / 'Scripts/plan_jsnow_captured_frontiers.py',
        ROOT / 'Scripts/jsnow_post_stop_requests.py', ROOT / 'Scripts/jsnow_packed_sites_startup_prefix.py',
        ROOT / 'Scripts/check_jsnow_constructor_batch_model.py')
    report = dict(status='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED',
        schema='jsnow.actual-unpack-memory-plan/1', plannerVersion=2, comparisonValidatedAsSerializedJSON=True, sourceSHA256={str(path.relative_to(ROOT)): sha(path) for path in source_paths},
        evidenceSHA256=evidence, previousPreparationReceiptSHA256=sha(parent / 'receipt.json'),
        planningParentPath=str(parent), capturePath=str(capture), captureReceiptSHA256=sha(cp),
        manifestSHA256=recipe['manifestSHA256'], originalInputSHA256=manifest['inputSHA256'],
        decoderSHA256=manifest['decoderSHA256'], qualificationSHA256=sha(qualification),
        structuralQualificationSHA256=sha(structure), apiTailAuditSHA256=sha(audit),
        retainedAPITailAuditSHA256=sha(audit), historicalAuditAppliesToPriorCaptureOnly=True,
        retainedPrefixRecordsCompared=PREFIX, newAPIRecords=0, apiDispatchDelta=0,
        provenanceSHA256=provenance, **checked, frontiers=len(SITES), stillUnsupportedFrontiers=1,
        memoryUnpackAddress=hex(SITE), memoryUnpackBytes=FORM, memoryOperand=operand,
        memoryUnpackAddresses=list(map(hex, SITES)), previouslyUndiscoveredMemoryUnpackSites=len(SITES)-1,
        capturedBodyInstructions=len(body), capturedBodyBytes=capture_body['bytes'], capturedBodyEnd=capture_body['end'],
        executionWindowsByteIdenticalExceptProvenance=identical, selectedCapturedPages=1,
        newCapturedBytes=sum(len(data) for _, data in union) - sum(len(data) for _, data in retained.union_sources(old_spans)),
        roots=len(roots), newRoots=[], rootListUnchanged=True, priorOperations=len(manifest['operations']),
        staticInstructionHeadroom=131072 - len(manifest['operations']), caps=copy.deepcopy(retained.CAPS),
        discoveryPerformed=False, decoderInvoked=True, decoderUsedOnlyForBoundedCapturedLayout=True,
        compilerInvoked=False, parentLeafOnlyQualification=True, wholeParentRoutineEquivalenceClaimed=False,
        parentQualificationScope='prior-two-exact-double-integer-conversions-only', wholeMathRoutineQualified=False,
        callerReturnInferred=False, guestExecuted=False, runtimeChanged=False, instructionEmittersChanged=False,
        originalGamePatched=False, gameFrameProduced=False, phoneUsed=False)
    report['windowsSHA256'] = sha(out / 'execution-windows.json')
    report['rootListSHA256'] = sha(out / 'execution-entry-roots.json')
    assert all(sha(ROOT / name) == digest for name, digest in evidence.items())
    assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
    report['artifactSHA256'] = {path.name: sha(path) for path in out.iterdir() if path.is_file()}
    (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('status', 'windows', 'capturedBytes',
        'selectedCapturedPages', 'newCapturedBytes', 'memoryUnpackAddress', 'capturedBodyInstructions',
        'capturedBodyBytes', 'capturedBodyEnd')}))


if __name__ == '__main__':
    main()
