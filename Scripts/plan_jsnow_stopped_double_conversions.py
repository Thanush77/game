#!/usr/bin/env python3
"""Plan two exact captured packed-double forms; do not admit their semantics.

Only the first site is proven reached. This is a middle-of-math capture ending
at a JMP, not an observed function return. Stack bytes are retained without
interpreting a caller return. Decoder output describes bounded layout only.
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
from jsnow_post_stop_requests import DECODER, DECODER_SHA256, _paired_spans, _captured, _StreamDecoder

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
SITES = (0x1417fa18b, 0x1417fa197)
FORMS = ('660fe6c2', 'f30fe6d0')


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
    assert not out.exists()
    assert all(out != protected and protected not in out.parents
               for protected in (parent, capture, qualification.parent, structure.parent))
    recipe = read(parent / 'receipt.json')
    core.verify_files(parent, recipe)
    assert recipe['status'] == 'CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    cp, raw_path = capture / 'receipt.json', capture / 'reentry.stdout'
    metadata = {key: field(cp, key, True) for key in (
        'status', 'stage', 'sourceSHA256', 'artifactSHA256', 'preparedReceiptSHA256',
        'manifestSHA256', 'comparison', 'sharedSnapshotComparison')}
    assert metadata['stage'] == 'complete' and 'OBSERVED_NOT_GAMEPLAY' in metadata['status']
    assert metadata['comparison']['allPriorAPIRecordsCompared']
    core.verify_files(capture, metadata)
    assert metadata['preparedReceiptSHA256'] == sha(parent / 'receipt.json')
    assert metadata['manifestSHA256'] == recipe['manifestSHA256']
    proof, structural, api = [read(path) for path in (qualification, structure, audit)]
    for path, record in ((qualification, proof), (structure, structural), (audit, api)):
        core.verify_files(path.parent, record)
    assert proof['status'] == 'EXACT_REACHED_PACKED_INTEGER_FLOAT_SITE_MATCHES_QUALIFIED_EMITTER_NOT_GAMEPLAY'
    assert proof['supportedBytes'] == '0f5bc0' and proof['allFourGeneratedSitesChecked']
    assert structural['status'] == 'BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    assert proof['preparationReceiptSHA256'] == structural['preparationReceiptSHA256'] == sha(parent / 'receipt.json')
    assert proof['manifestSHA256'] == recipe['manifestSHA256']
    assert api['status'] == 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    assert api['captureReceiptSHA256'] == sha(cp) and api['manifestSHA256'] == recipe['manifestSHA256']
    assert api['records'] == sum(api['functionCounts'].values()) == 102
    assert api['firstNewRecord'] == 34796 and api['retainedPrefixRecords'] == 34897

    manifest = read(parent / 'prepared/manifest.json')
    assert sha(parent / 'prepared/manifest.json') == recipe['manifestSHA256']
    assert sha(original) == manifest['inputSHA256']
    assert sha(DECODER) == manifest['decoderSHA256'] == DECODER_SHA256
    roots, options = read(parent / 'execution-entry-roots.json'), read(parent / 'options.json')
    retained.preserved_bindings(manifest, options, roots)
    pe = retained.production_pe_type()(original.read_bytes(), backend_imports=True,
                                       large_image=True, allow_exports=False)
    ip = int(field(raw_path, 'resumeAddress'), 16)
    assert ip == SITES[0]
    assert field(raw_path, 'status') == 9 and int(field(raw_path, 'stopTarget'), 16) == 0
    snapshot = field(raw_path, 'sliceSamples')[-1]
    assert int(snapshot['ip'], 16) == ip
    assert field(raw_path, 'postStopCodeBandCPUResultAndSnapshotUnchanged') is True
    responses = [json.loads(line) for line in (capture / 'post-stop-responses.jsonl').read_text().splitlines()]
    assert responses[-1]['closed'] and responses[-1]['cpuResultAndSnapshotUnchanged']
    assert not responses[-1]['guestExecutionResumed']
    paired = _paired_spans(dict(postStopCodeBand=field(raw_path, 'postStopCodeBand'), responses=responses))
    acquisition_path = capture / 'post-stop-request-plan.json'
    acquisition = read(acquisition_path)
    assert acquisition['actualStop'] == ip and not acquisition['originalGuestResumed']
    assert not acquisition['newRuntimePermissionsGranted']
    assert sha(acquisition_path) == metadata['artifactSHA256']['post-stop-request-plan.json']
    assert acquisition['body']['end'] == 'unconditional-or-indirect-transfer'

    # Only the actual stopped code page is selected. Scalar data and possible
    # branch/callee targets are evidence, never invented execution windows.
    page = ip & ~4095
    page_bytes = _captured(paired, page, 4096)
    assert len(page_bytes) == 4096
    selected = [retained.admit_candidate(pe, paired, page, page_bytes)]
    notes = [dict(address=hex(ip), page=hex(page), reason='actual stopped packed-double conversion page')]
    body, direct_calls, branch_targets, references = [], [], [], []
    decoder, at = _StreamDecoder(), ip
    try:
        for index, row in enumerate(acquisition['body']['instructions']):
            assert row['address'] == at
            captured = _captured(paired, at, 15)
            assert len(captured) == 15
            op = decoder.one(captured)
            length = op['length']
            assert captured[:length].hex() == row['hex'] and length == row['length'] and op['opcode'] == row['opcode']
            body.append(dict(address=hex(at), bytes=row['hex'], decoded=op,
                             provenReached=at == ip, instructionEffectsProvenExecuted=False))
            opcode = op['opcode']
            if op.get('ripRelative'):
                # These five memory operands are MOVSD XMM,m64. Generic decoder
                # width is not an SSE operand-width oracle; bind the exact F2
                # encoding/prefix and require eight actual paired bytes.
                assert opcode == 0x110 and op['repeat'] == 2 and not op['operand16']
                assert not op['registerOperand'] and length == 8 and row['hex'].startswith('f20f10')
                address = at + length + op['displacement']
                value = _captured(paired, address, 8)
                assert len(value) == 8
                references.append(dict(source=hex(at), address=hex(address), bytes=value.hex(),
                    operandWidthBytes=8, operationIndex=index, access='read', pairedCurrentBytes=True,
                    instructionForm='f20f10-xmm-m64', provenAccessed=False))
            conditional = 0x70 <= opcode <= 0x7f or 0x180 <= opcode <= 0x18f
            if opcode in (0xe8, 0xe9, 0xeb) or conditional:
                target = at + length + op['displacement']
                if opcode == 0xe8:
                    direct_calls.append(dict(source=at, target=target,
                        classification='linear-body-direct-callee-candidate-not-proven-reached'))
                else:
                    prior = manifest['operations'].get(str(target - pe.base))
                    target_bytes = _captured(paired, target, 15)
                    assert len(target_bytes) == 15
                    branch_targets.append(dict(source=hex(at), target=hex(target),
                        kind='conditional-branch' if conditional else 'direct-tail-jump',
                        classification='captured-control-target-candidate-not-proven-reached',
                        capturedPrefixHex=target_bytes.hex(), previouslyPrepared=prior is not None,
                        priorControl=prior.get('control') if prior else None, provenReached=False))
            at += length
        assert len(body) == 42 and at - ip == acquisition['body']['bytes'] == 189
        assert body[-1]['decoded']['opcode'] == 0xe9 and body[-1]['bytes'] == 'e9e4000000'
        conversions = [row for row in body if row['decoded']['opcode'] == 0x1e6]
        assert [(int(row['address'], 16), row['bytes']) for row in conversions] == list(zip(SITES, FORMS))
        original_op = manifest['operations'][str(SITES[0] - pe.base)]
        assert original_op['control'] == 'unsupported' and not original_op.get('preparationScopeStop')
        assert original_op['bytes'] == original_op['guardExpectedBytes'] == FORMS[0]
        assert str(SITES[1] - pe.base) not in manifest['operations']
        assert direct_calls == acquisition['directCalleeCandidates'] == []
        assert len(branch_targets) == 5
        assert [row['operationIndex'] for row in references] == [1, 9, 10, 30, 37]
        acquired_references = {(row['source'], row['address']) for row in acquisition['literalCandidates']
                               if row['classification'] == 'RIP-relative-data-or-address-candidate-not-proven-accessed'}
        assert acquired_references == {(int(row['source'], 16), int(row['address'], 16)) for row in references}
        tail = [row for row in acquisition['literalCandidates']
                if row['classification'] == 'direct-tail-target-candidate-not-proven-reached']
        assert len(tail) == 1 and tail[0]['source'] == int(body[-1]['address'], 16)
        assert tail[0]['address'] == int(branch_targets[-1]['target'], 16)
    finally:
        decoder.close()

    old_windows = read(parent / 'execution-windows.json')
    assert len(old_windows) == 505
    old_spans = [(window['rva'], bytes.fromhex(window['hex'])) for window in old_windows]
    sources = old_spans + selected
    union = retained.union_sources(sources)
    inputs = [parent / 'receipt.json', parent / 'prepared/manifest.json',
              parent / 'execution-windows.json', parent / 'execution-entry-roots.json', parent / 'options.json', cp,
              raw_path, capture / 'post-stop-responses.jsonl', acquisition_path,
              qualification, structure, audit, original, DECODER]
    evidence = {str(path.relative_to(ROOT)): sha(path) for path in inputs}
    conversion_sites = [dict(address=hex(address), bytes=encoded,
        provenReached=index == 0, instructionEffectsProvenExecuted=False,
        previouslyUnsupported=index == 0, previouslyUndiscovered=index == 1)
        for index, (address, encoded) in enumerate(zip(SITES, FORMS))]
    ledger = dict(schema='jsnow.actual-packed-double-conversion-capture/1', evidenceSHA256=evidence,
        actualStop=hex(ip), conversionAddresses=list(map(hex, SITES)), conversionSites=conversion_sites,
        callerReturnInferred=False, actualCallerReturn=None, callerReturnStackOffset=None,
        stackRetainedWithoutReturnInference=True, originalMXCSRObserved=False, snapshot=snapshot,
        instructions=body, scalarReferences=references, directCallCandidates=direct_calls,
        controlTargetCandidates=branch_targets, candidateNotes=notes,
        parentQualificationScope='prior-exact-0f5bc0-conversions-only', wholeMathRoutineQualified=False,
        newRoots=[], codeOrDataInvented=False, calleesProvenExecuted=False,
        decoderBaselineAllowedIsNotCompilerAdmission=True)
    encoded = (json.dumps(ledger, sort_keys=True, separators=(',', ':')) + '\n').encode()
    provenance = retained.digest(encoded)
    windows = retained.aligned_windows(union, manifest['operations'], provenance)
    checked = retained.validate_windows(pe, sources, manifest['operations'], windows, provenance)
    assert [(window['rva'], window['hex']) for window in windows] == [
        (window['rva'], window['hex']) for window in old_windows]
    assert checked['capturedBytes'] == sum(len(data) for _, data in old_spans) == 1670965
    frontiers = [dict(rva=address - pe.base, address=hex(address), bytes=form,
        currentUnsupported=index == 0, currentlyUndiscovered=index == 1,
        provenReached=index == 0, newRootAdded=False,
        capturedPrefixHex=_captured(paired, address, 32).hex())
        for index, (address, form) in enumerate(zip(SITES, FORMS))]
    out.mkdir()
    (out / 'code-provenance.json').write_bytes(encoded)
    for name, value in (('execution-windows.json', windows), ('execution-entry-roots.json', roots),
                        ('frontiers.json', frontiers)):
        (out / name).write_text(json.dumps(value, indent=2) + '\n')
    source_paths = (Path(__file__), ROOT / 'Scripts/plan_jsnow_stopped_packed_conversion.py',
                    ROOT / 'Scripts/plan_jsnow_observed_windows.py', ROOT / 'Scripts/plan_jsnow_captured_frontiers.py',
                    ROOT / 'Scripts/jsnow_post_stop_requests.py')
    report = dict(status='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED',
        schema='jsnow.actual-packed-double-conversion-plan/1',
        sourceSHA256={str(path.relative_to(ROOT)): sha(path) for path in source_paths},
        evidenceSHA256=evidence, previousPreparationReceiptSHA256=sha(parent / 'receipt.json'),
        planningParentPath=str(parent), captureReceiptSHA256=sha(cp), manifestSHA256=recipe['manifestSHA256'],
        originalInputSHA256=manifest['inputSHA256'], decoderSHA256=manifest['decoderSHA256'],
        qualificationSHA256=sha(qualification), structuralQualificationSHA256=sha(structure), apiTailAuditSHA256=sha(audit),
        provenanceSHA256=provenance, **checked, frontiers=2, stillUnsupportedFrontiers=1,
        executionWindowsByteIdenticalExceptProvenance=True,
        previouslyUndiscoveredConversionSites=1, conversionAddresses=list(map(hex, SITES)),
        selectedCapturedPages=1,
        newCapturedBytes=sum(len(data) for _, data in union)-sum(len(data) for _, data in retained.union_sources(old_spans)),
        roots=len(roots), newRoots=[], rootListUnchanged=True, priorOperations=len(manifest['operations']),
        staticInstructionHeadroom=131072-len(manifest['operations']), caps=copy.deepcopy(retained.CAPS),
        discoveryPerformed=False, decoderInvoked=True, decoderUsedOnlyForBoundedCapturedLayout=True,
        compilerInvoked=False, parentLeafOnlyQualification=True, wholeParentRoutineEquivalenceClaimed=False,
        parentQualificationScope='prior-exact-0f5bc0-conversions-only', wholeMathRoutineQualified=False,
        callerReturnInferred=False, guestExecuted=False, runtimeChanged=False, instructionEmittersChanged=False,
        originalGamePatched=False, gameFrameProduced=False, phoneUsed=False)
    report['windowsSHA256'] = sha(out / 'execution-windows.json')
    report['rootListSHA256'] = sha(out / 'execution-entry-roots.json')
    assert all(sha(ROOT / name) == digest for name, digest in evidence.items())
    assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
    report['artifactSHA256'] = {path.name: sha(path) for path in out.iterdir() if path.is_file()}
    (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('status', 'windows', 'capturedBytes',
        'selectedCapturedPages', 'newCapturedBytes', 'staticInstructionHeadroom', 'conversionAddresses')}))


if __name__ == '__main__':
    main()
