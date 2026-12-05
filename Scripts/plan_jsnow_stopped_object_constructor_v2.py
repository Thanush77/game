#!/usr/bin/env python3
"""Plan one paired object constructor and callee, with typed memory operands.

The old unsupported placeholder contains an original image byte, not a supported
native implementation of the current body. Only the newly paired current pages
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
from jsnow_scalar_initializer_startup_prefix import compare as previous_compare, AUDIT as PREVIOUS_AUDIT
from jsnow_array_compactor_startup_prefix import compare, AUDIT
from jsnow_post_stop_requests import DECODER, DECODER_SHA256, MAX_INSTRUCTIONS, MAX_BODY_BYTES, _paired_spans, _captured, _StreamDecoder

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
SITE, FORM, CALLEE, FIRST, PREFIX = 0x140a52450, '48895c2408', 0x140a53224, 35452, 35459
PARENT, CAPTURE, BEFORE = [BASE / n for n in
    ('gta-observed-array-compactor-code-v1', 'gta-array-compactor-startup-v1', 'gta-scalar-initializer-startup-v1')]
EXTENSIONS = ('offlineCompilerExtension', 'unsignedDiv32Extension', 'packedIntegerFloatSiteExtension',
              'packedDoubleIntegerExtension', 'memoryUnpackExtension', 'signedDivMemory32Extension',
              'capturedPackedIntFloatExtension')
PRIOR_PLANNER = ROOT / 'Scripts/plan_jsnow_stopped_object_constructor.py'
PRIOR_PLANNER_SHA256 = '8fc23d822ede6fd0e9cbb7ac0837ffe3961dd3de0f20c26d16d5580a24d5016b'
FAILURE_DIAGNOSTIC = BASE / 'observed-object-constructor-plan-v1-failure/diagnostic.json'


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
    assert sha(PRIOR_PLANNER) == PRIOR_PLANNER_SHA256
    diagnostic = read(FAILURE_DIAGNOSTIC)
    assert diagnostic['status'] == 'FROZEN_PLANNER_REJECTED_VALID_CAPTURED_BYTE_ACCESSES_BEFORE_PREPARATION'
    assert diagnostic['sourceSHA256'] == PRIOR_PLANNER_SHA256
    assert not diagnostic['gameExecuted'] and not diagnostic['runtimeChanged']
    assert not out.exists()
    assert all(out != p and p not in out.parents for p in
        (parent, capture, BEFORE, qualification.parent, conversions.parent, structure.parent, FAILURE_DIAGNOSTIC.parent,
         memory_proof.parent, BASE / 'registry-runtime-v2'))
    recipe = read(parent / 'receipt.json'); verify(parent, recipe)
    assert recipe['status'] == 'CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert recipe['specificCapturedArrayCompactorOnly'] and not recipe['runtimeChanged']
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
    assert raw['apiCalls'] - before['apiCalls'] == saved['apiDispatchDelta'] == PREFIX - FIRST == 7
    assert raw['apiTrace'][FIRST:] == saved['additionalBackendRecords']
    assert raw['nativeInstructions'] - before['nativeInstructions'] == saved['nativeBudgetDelta'] == 1862
    previous = previous_compare(before, raw, manifest)
    assert json.loads(json.dumps(previous, allow_nan=False)) == saved['comparison']
    assert previous['priorAPIRecordsCompared'] == FIRST and previous['allPriorAPIRecordsCompared']
    assert api['status'] == 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    assert api['captureReceiptSHA256'] == sha(cp) and api['manifestSHA256'] == recipe['manifestSHA256']
    assert api['records'] == sum(api['functionCounts'].values()) == 7
    assert api['firstNewRecord'] == FIRST + 1 and api['retainedPrefixRecords'] == PREFIX
    comparison = compare(raw, raw, manifest)
    assert comparison['allPriorAPIRecordsCompared'] and comparison['priorAPIRecordsCompared'] == PREFIX
    assert comparison['retainedAPITailAuditSHA256'] == sha(audit)
    assert comparison['newAPITailIndependentlyAudited'] is False
    assert raw['status'] == 10 and raw['stopAddress'] == raw['resumeAddress'] == raw['stopTarget'] == hex(SITE)
    assert raw['instructionCeiling'] == 18000000000 and raw['followupInstructionLimit'] == 4000000
    snapshot = raw['sliceSamples'][-1]
    assert snapshot['ip'] == hex(SITE) and len(snapshot['registers']) == 16
    object_address = int(snapshot['registers'][1], 16)
    assert object_address == 0x14267ee20 and int(snapshot['registers'][2], 16) == 1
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
    assert len(captured_body['instructions']) == 30 and captured_body['bytes'] == 104 and captured_body['end'] == 'return'
    pe = retained.production_pe_type()(original.read_bytes(), backend_imports=True, large_image=True, allow_exports=False)
    old_op = manifest['operations'][str(SITE - pe.base)]
    assert old_op == dict(opcode=0, kind=0, length=1, bytes='56', control='unsupported', successors=[], codeWindowRequired=True)
    assert str(CALLEE - pe.base) not in manifest['operations']
    old_windows = read(parent / 'execution-windows.json')
    old_spans = [(w['rva'], bytes.fromhex(w['hex'])) for w in old_windows]
    assert not any(lo < page - pe.base + 4096 and page - pe.base < lo + len(data)
                   for page in (SITE & ~4095, CALLEE & ~4095) for lo, data in old_spans)
    selected = [retained.admit_candidate(pe, paired, page, _captured(paired, page, 4096))
                for page in (SITE & ~4095, CALLEE & ~4095)]
    assert all(len(data) == 4096 for _, data in selected) and _captured(paired, SITE, 5).hex() == FORM
    object_bytes = _captured(paired, object_address, 0x68)
    assert len(object_bytes) == 0x68
    observed_fields = []
    for displacement, width, expected, name in ((0, 4, 0, 'status'), (4, 8, 5, 'mode-and-adjacent-dword'),
                                               (0x10, 4, 0, 'scalar-bits'), (0x18, 1, 0, 'byte-state'),
                                               (0x58, 4, 0, 'timer'), (0x65, 1, 0, 'byte-option')):
        data = object_bytes[displacement:displacement + width]
        assert int.from_bytes(data, 'little') == expected
        observed_fields.append(dict(name=name, address=hex(object_address + displacement),
            displacement=displacement, operandWidthBytes=width, bytes=data.hex(), value=expected,
            pairedCurrentBytes=True, instructionEffectsProvenExecuted=False))
    observed_object = dict(address=hex(object_address), bytes=object_bytes.hex(), operandWidthBytes=0x68,
        pairedCurrentBytes=True, fields=observed_fields, readableDoesNotGrantWritePermission=True)
    stack = snapshot['stackMemory']; sp = int(snapshot['registers'][4], 16)
    assert sp == 0x7000ff08 and stack['readable'] is True
    stack_bytes = bytes.fromhex(stack['hex']); stack_base = int(stack['address'], 16)
    assert len(stack_bytes) == stack['bytes'] and stack_base == sp - 64
    stack_offset = sp - stack_base
    actual_return = int.from_bytes(stack_bytes[stack_offset:stack_offset + 8], 'little')
    caller_address = 0x1405c5edd
    caller = manifest['operations'][str(caller_address - pe.base)]
    assert caller['allowed'] and caller['control'] == 'call' and caller['opcode'] == 0xe8
    assert caller['length'] == 5 and caller['bytes'] == caller['guardExpectedBytes'] == 'e86ec54800'
    assert caller['callTarget'] == SITE - pe.base
    assert caller_address + 5 + int.from_bytes(bytes.fromhex(caller['bytes'])[1:], 'little', signed=True) == SITE
    assert actual_return == caller_address + caller['length'] == 0x1405c5ee2
    assert any(lo <= caller_address - pe.base and caller_address - pe.base + 5 <= lo + len(data)
               and data[caller_address - pe.base - lo:caller_address - pe.base - lo + 5].hex() == caller['bytes']
               for lo, data in old_spans)
    guarded_caller = dict(address=hex(caller_address), bytes=caller['bytes'], target=hex(SITE),
        returnAddress=hex(actual_return), operation=copy.deepcopy(caller), previouslyGuarded=True,
        newlyPairedCurrentCallerBytes=False, futureExecutionInferred=False)
    constructor_forms = ('48895c2408', '57', '4883ec20', '33ff', '488bd9', '84d2',
        '7413', 'e8bc0d0000', '40887b64', '897b58', '897b10', '40887b18', '893b',
        '48c7430405000000', '897b0c', '897b14', '48897b1c', '48897b24', '48897b2c',
        '48897b34', '48897b3c', '48897b44', '48897b4c', '897b54', '48897b5c',
        '40887b65', '488b5c2430', '4883c420', '5f', 'c3')
    callee_forms = ('48895c2408', '57', '4883ec40', '83795800', '488bd9', '760c',
        'e89c088900', '8bf8', '2b7b58', 'eb02', '33ff', '8b0b', '85c9', '7442',
        '837b0405', '743c', 'f30f104b10', '0f2f0d2f1cf700', '722e', '8a4365',
        '4c8d0d7255af01', '448bc7', '88442430', '488d050921af01', '4889442428',
        '488d05f859af01', '4889442420', 'e8cbe36300', '837b5800', '7607', '017b44',
        '83635800', '83631000', 'c6431800', '488b5c2450', '4883c440', '5f', 'c3')
    assert tuple(row['hex'] for row in captured_body['instructions']) == constructor_forms
    body, bodies, controls, direct_calls, rip_references, memory_accesses = [], [], [], [], [], []
    decoder = _StreamDecoder()
    try:
        for name, start, forms, total in (('constructor', SITE, constructor_forms, 104),
                                          ('direct-callee', CALLEE, callee_forms, 137)):
            at, rows = start, []
            for index, form in enumerate(forms):
                captured = _captured(paired, at, min(15, MAX_BODY_BYTES - (at - start)))
                op = decoder.one(captured); length, opcode = op['length'], op['opcode']
                assert captured[:length].hex() == form and length == len(form) // 2
                if name == 'constructor':
                    saved_row = captured_body['instructions'][index]
                    assert (saved_row['address'], saved_row['length'], saved_row['opcode']) == (at, length, opcode)
                if opcode == 0x110:
                    assert form == 'f30f104b10' and op['repeat'] == 3 and not op['operand16']
                    assert not op['registerOperand'] and op['reg'] == 1 and op['base'] == 3 and op['displacement'] == 0x10
                    coverage = 'existing-PrepareVectorInstructions.vector_instruction-MOVSS-memory'
                elif opcode == 0x12f:
                    assert form == '0f2f0d2f1cf700' and not op['repeat'] and not op['operand16']
                    assert op['ripRelative'] and op['reg'] == 1 and not op['registerOperand']
                    coverage = 'existing-PrepareFloatingInstructions.floating_instruction-COMISS-memory'
                else:
                    assert op['allowed'], (hex(at), form)
                    coverage = 'existing-production-scalar-or-control-lowering'
                row = dict(address=hex(at), bytes=form, decoded=op, body=name,
                    provenReached=at == SITE, instructionEffectsProvenExecuted=False,
                    existingEmitterCoverage=coverage, decoderBaselineAllowedIsNotCompilerAdmission=True)
                body.append(row); rows.append(row)
                if opcode in (0xe8, 0xeb) or 0x70 <= opcode <= 0x7f:
                    target = at + length + op['displacement']
                    target_row = dict(source=hex(at), target=hex(target), provenReached=False,
                        kind='direct-call' if opcode == 0xe8 else 'direct-jump' if opcode == 0xeb else 'conditional-branch')
                    (direct_calls if opcode == 0xe8 else controls).append(target_row)
                if op['ripRelative']:
                    target = at + length + op['displacement']; reads = opcode == 0x12f
                    data = _captured(paired, target, 4) if reads else b''
                    assert not reads or (target == 0x1419c4e8c and data == b'')
                    rip_references.append(dict(source=hex(at), address=hex(target),
                        kind='memory-read' if reads else 'address-only', operandWidthBytes=4 if reads else 0,
                        bytes=None, pairedCurrentBytes=False, provenAccessed=False,
                        missingEvidence=reads, addressMaterializationDoesNotReadTarget=not reads))
                # A decoder base field alone does not establish a memory
                # operand. Classify the exact MOV/ALU forms before using it;
                # LEA materializes an address, while direct control and stack
                # instructions have no explicit object-memory operand here.
                access = None
                if opcode in (0x8a, 0x8b, 0x2b, 0x110, 0x12f):
                    access = 'read'
                elif opcode in (0x88, 0x89, 0xc6, 0xc7):
                    access = 'write'
                elif opcode == 1:
                    access = 'read-modify-write'
                elif opcode == 0x83:
                    access = 'read' if op['alu'] == 7 else 'read-modify-write'
                explicit_memory = access is not None and not op['registerOperand']
                row['explicitOperandKind'] = ('address-only' if opcode == 0x8d else
                    'memory-' + access if explicit_memory else
                    'register-only' if op['registerOperand'] else 'control-or-implicit-stack')
                is_object = explicit_memory and not op['ripRelative'] and (
                    op['base'] == 3 or at == 0x140a5322e)
                if is_object:
                    assert op['index'] == -1
                    width = 4 if opcode == 0x110 else op['width']
                    if opcode == 0x8a:
                        assert at == 0x140a5325f and form == '8a4365' and width == 1 and access == 'read'
                    if opcode == 0xc6:
                        assert at == 0x140a5329e and form == 'c6431800' and width == 1 and access == 'write'
                    memory_accesses.append(dict(source=hex(at), body=name, baseRegister='RCX' if at == 0x140a5322e else 'RBX',
                        displacement=op['displacement'], operandWidthBytes=width, access=access,
                        provenAccessed=False, runtimePermissionCheckRequired=True))
                at += length
            assert at - start == total and rows[-1]['decoded']['opcode'] == 0xc3
            bodies.append(dict(name=name, address=hex(start), instructionCount=len(rows), bytes=total,
                end='return', instructionAddresses=[row['address'] for row in rows],
                provenReached=start == SITE, instructionEffectsProvenExecuted=False))
        assert len(body) == 68 and sum(b['bytes'] for b in bodies) == 241
        assert acquisition['directCalleeCandidates'] == [dict(source=0x140a52463, target=CALLEE,
            classification='linear-body-direct-callee-candidate-not-proven-reached')]
        assert acquisition['literalCandidates'] == []
        assert [(r['source'], r['target']) for r in direct_calls] == [
            ('0x140a52463', hex(CALLEE)), ('0x140a53237', '0x1412e3ad8'), ('0x140a53288', '0x141091658')]
        assert str(0x1091658) not in manifest['operations']
        assert max(row['displacement'] + row['operandWidthBytes'] for row in memory_accesses) == 0x66
        assert len(memory_accesses) == 29
        assert sum(row['body'] == 'constructor' for row in memory_accesses) == 18
        assert sum(row['body'] == 'direct-callee' for row in memory_accesses) == 11
        assert {kind: sum(row['access'] == kind for row in memory_accesses)
                for kind in ('read', 'write', 'read-modify-write')} == {'read': 7, 'write': 19, 'read-modify-write': 3}
        expected_object = [
            (0x140a52468, 'RBX', 0x64, 1, 'write'), (0x140a5246c, 'RBX', 0x58, 4, 'write'),
            (0x140a5246f, 'RBX', 0x10, 4, 'write'), (0x140a52472, 'RBX', 0x18, 1, 'write'),
            (0x140a52476, 'RBX', 0, 4, 'write'), (0x140a52478, 'RBX', 4, 8, 'write'),
            (0x140a52480, 'RBX', 0xc, 4, 'write'), (0x140a52483, 'RBX', 0x14, 4, 'write'),
            (0x140a52486, 'RBX', 0x1c, 8, 'write'), (0x140a5248a, 'RBX', 0x24, 8, 'write'),
            (0x140a5248e, 'RBX', 0x2c, 8, 'write'), (0x140a52492, 'RBX', 0x34, 8, 'write'),
            (0x140a52496, 'RBX', 0x3c, 8, 'write'), (0x140a5249a, 'RBX', 0x44, 8, 'write'),
            (0x140a5249e, 'RBX', 0x4c, 8, 'write'), (0x140a524a2, 'RBX', 0x54, 4, 'write'),
            (0x140a524a5, 'RBX', 0x5c, 8, 'write'), (0x140a524a9, 'RBX', 0x65, 1, 'write'),
            (0x140a5322e, 'RCX', 0x58, 4, 'read'), (0x140a5323e, 'RBX', 0x58, 4, 'read'),
            (0x140a53245, 'RBX', 0, 4, 'read'), (0x140a5324b, 'RBX', 4, 4, 'read'),
            (0x140a53251, 'RBX', 0x10, 4, 'read'), (0x140a5325f, 'RBX', 0x65, 1, 'read'),
            (0x140a5328d, 'RBX', 0x58, 4, 'read'), (0x140a53293, 'RBX', 0x44, 4, 'read-modify-write'),
            (0x140a53296, 'RBX', 0x58, 4, 'read-modify-write'),
            (0x140a5329a, 'RBX', 0x10, 4, 'read-modify-write'), (0x140a5329e, 'RBX', 0x18, 1, 'write')]
        assert [(int(row['source'], 16), row['baseRegister'], row['displacement'],
                 row['operandWidthBytes'], row['access']) for row in memory_accesses] == expected_object
        decoded_rows = {row['address']: row for row in body}
        assert len(diagnostic['objectAccessRows']) == 29
        for row in diagnostic['objectAccessRows']:
            assert decoded_rows[row['address']]['bytes'] == row['bytes']
            assert decoded_rows[row['address']]['decoded'] == row['decoded']
        assert [(row['address'], row['bytes']) for row in diagnostic['failingRows']] == [
            ('0x140a5325f', '8a4365'), ('0x140a5329e', 'c6431800')]
        boundaries = {row['address'] for row in body}
        assert all(row['target'] in boundaries for row in controls)
    finally: decoder.close()
    clock = manifest['operations'][str(0x12e3ad8)]
    assert clock['control'] == 'import-tail' and clock['bytes'] == clock['guardExpectedBytes'] == '48ff25750f5f00'
    assert manifest['imports'][str(clock['importSlot'])]['name'] == 'timeGetTime'
    assert manifest['imports'][str(clock['importSlot'])]['library'] == 'winmm.dll'
    compiler = BASE / 'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
    emitter_sources = [compiler / name for name in ('CompileBlocks.py', 'PreparePE.py', 'PrepareInstructions.py',
                                                   'PrepareVectorInstructions.py', 'PrepareFloatingInstructions.py')]
    assert all(sha(path) == manifest['sourceSHA256']['jsnow/Compiler/' + path.name] for path in emitter_sources)
    assert _captured(paired, 0x141091658, 1) == b''
    dependencies = [dict(source='0x140a53256', address='0x1419c4e8c', kind='uncaptured-memory-operand',
        instructionBytes='0f2f0d2f1cf700', operandWidthBytes=4, bytes=None, pairedCurrentBytes=False,
        provenReached=False, terminalStopRequiredBeforeEffect=False,
        existingCheckedRuntimeReadPermittedIfReached=True),
        dict(source='0x140a53288', address='0x141091658', kind='uncaptured-direct-callee',
        bytes=None, pairedCurrentBytes=False, previouslyPrepared=False,
        provenReached=False, terminalStopRequiredBeforeEffect=True)]
    for row in body:
        row['dependencyAdmission'] = ('existing-checked-runtime-read-with-uncaptured-observation'
            if row['address'] == '0x140a53256' else 'existing-emitter-subject-to-normal-guards')
    sources = old_spans + selected; union = retained.union_sources(sources)
    inputs = [parent / 'receipt.json', manifest_path, parent / 'execution-windows.json',
        parent / 'execution-entry-roots.json', parent / 'options.json', cp, raw_path, response_path, acquisition_path,
        BEFORE / 'receipt.json', BEFORE / 'reentry.stdout', qualification, conversions, memory_proof, structure,
        audit, PREVIOUS_AUDIT, original, DECODER, PRIOR_PLANNER, FAILURE_DIAGNOSTIC, *emitter_sources]
    evidence = {str(p.relative_to(ROOT)): sha(p) for p in inputs}
    ledger = dict(schema='jsnow.actual-object-constructor-capture/1', evidenceSHA256=evidence,
        actualStop=hex(SITE), actualStatus=10, objectConstructorAddress=hex(SITE), objectConstructorBytes=FORM,
        directCalleeAddress=hex(CALLEE), directCalleePreviouslyUndiscovered=True, directCalleeOldUnsupportedPlaceholder=None,
        oldUnsupportedPlaceholder=copy.deepcopy(old_op), missingCurrentWindowPlaceholder=True,
        priorSupportedBodyReplaced=False, previousExpectedPlaceholderBytes='56', pairedCurrentPrefixBytes=FORM,
        snapshot=snapshot, instructions=body, bodies=bodies, capturedBodyInstructions=30, capturedBodyBytes=104,
        capturedBodyEnd='return', capturedCalleeInstructions=38, capturedCalleeBytes=137, capturedCalleeEnd='return',
        totalCapturedInstructions=68, totalCapturedBodyBytes=241,
        controlTargetCandidates=controls, directCallCandidates=direct_calls, ripRelativeCandidates=rip_references,
        memoryAccessCandidates=memory_accesses, maximumObjectAccessEndOffsetExclusive=0x66,
        objectMemoryAccessCounts=dict(constructor=18, directCallee=11, read=7, write=19, readModifyWrite=3),
        memoryOperandClassificationVersion=2, addressOnlyAndControlExcludedFromObjectMemory=True,
        observedObject=observed_object, observedObjectFields=observed_fields,
        actualLowByteDL=1, conditionalDirectCalleeProvenReached=False,
        unobservedDependencies=dependencies, requiredDependencyStops=[dependencies[1]], missingDependencyValuesInferred=False,
        wholeTransitiveMemoryFootprintKnown=False, runtimePermittedReadsAndWritesRequired=True,
        existingEmitterClassificationIsNotEmissionOrExecutionProof=True,
        calleeFloatingPointSubset='finite-normal-or-zero-operands-default-masked-MXCSR-with-sticky-flags-only',
        originalMXCSRObserved=False,
        inheritedExtensions=inherited, inheritedExplicitStops=10,
        callerReturnInferred=False, actualCallerReturn=hex(actual_return), callerReturnStackOffset=0,
        callerReturnCorroborated=True, guardedCaller=guarded_caller, returnRequiresCheckedStackRead=True,
        stackRetainedWithoutReturnInference=True, retainedPrefixRecordsCompared=PREFIX,
        newAPIRecords=7, apiDispatchDelta=7, newRoots=[], codeOrDataInvented=False,
        instructionEffectsProvenExecuted=False, wholeCallerQualified=False,
        parentQualificationScope='prior-exact-memory-unpack-signed-division-and-self-conversion-forms-only')
    encoded = core.encoded(ledger); provenance = retained.digest(encoded)
    windows = retained.aligned_windows(union, manifest['operations'], provenance)
    checked = retained.validate_windows(pe, sources, manifest['operations'], windows, provenance)
    new_bytes = sum(len(data) for _, data in union) - sum(len(data) for _, data in retained.union_sources(old_spans))
    assert new_bytes == 8192
    out.mkdir(); (out / 'code-provenance.json').write_bytes(encoded)
    frontiers = [dict(rva=SITE - pe.base, address=hex(SITE), bytes=FORM, currentUnsupported=True,
        currentlyUndiscovered=False, provenReached=True, newRootAdded=False, instructionSupportUnknown=True,
        codeWindowRequired=True, missingCurrentWindowPlaceholder=True, oldUnsupportedPlaceholder=old_op,
        capturedPrefixHex=_captured(paired, SITE, 32).hex())]
    for name, value in (('execution-windows.json', windows), ('execution-entry-roots.json', roots), ('frontiers.json', frontiers)):
        (out / name).write_text(json.dumps(value, indent=2) + '\n')
    source_names = ('Scripts/plan_jsnow_stopped_object_constructor_v2.py', 'Scripts/plan_jsnow_stopped_object_constructor.py',
        'Scripts/plan_jsnow_stopped_signed_div_memory.py',
        'Scripts/observe_jsnow_signed_div_memory_candidate.py', 'Scripts/plan_jsnow_observed_windows.py',
        'Scripts/plan_jsnow_captured_frontiers.py', 'Scripts/jsnow_post_stop_requests.py',
        'Scripts/jsnow_array_compactor_startup_prefix.py', 'Scripts/audit_jsnow_array_compactor_api_tail.py',
        'Scripts/jsnow_scalar_initializer_startup_prefix.py', 'Scripts/audit_jsnow_scalar_initializer_api_tail.py',
        'Scripts/check_jsnow_constructor_batch_model.py')
    report = dict(status='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED',
        schema='jsnow.actual-object-constructor-plan/1', plannerVersion=2, comparisonValidatedAsSerializedJSON=True,
        priorPlannerSourceSHA256=PRIOR_PLANNER_SHA256, priorPlannerEvidencePreserved=True,
        sourceSHA256={n: sha(ROOT / n) for n in source_names}, evidenceSHA256=evidence,
        previousPreparationReceiptSHA256=sha(parent / 'receipt.json'), planningParentPath=str(parent),
        capturePath=str(capture), captureReceiptSHA256=sha(cp), manifestSHA256=recipe['manifestSHA256'],
        originalInputSHA256=manifest['inputSHA256'], decoderSHA256=manifest['decoderSHA256'],
        qualificationSHA256=sha(qualification), capturedConversionQualificationSHA256=sha(conversions),
        inheritedMemoryUnpackQualificationSHA256=sha(memory_proof), structuralQualificationSHA256=sha(structure),
        apiTailAuditSHA256=sha(audit), retainedAPITailAuditSHA256=sha(audit),
        capturedObservationPriorAuditSHA256=sha(PREVIOUS_AUDIT), retainedPrefixRecordsCompared=PREFIX,
        newAPIRecords=7, apiDispatchDelta=7, provenanceSHA256=provenance, **checked,
        objectConstructorAddress=hex(SITE), objectConstructorBytes=FORM, directCalleeAddress=hex(CALLEE),
        capturedBodyInstructions=30, capturedBodyBytes=104, capturedBodyEnd='return',
        capturedCalleeInstructions=38, capturedCalleeBytes=137, capturedCalleeEnd='return',
        totalCapturedInstructions=68, totalCapturedBodyBytes=241, missingCurrentWindowPlaceholder=True,
        maximumObjectAccessEndOffsetExclusive=0x66, observedObjectFields=observed_fields,
        objectMemoryAccessCounts=dict(constructor=18, directCallee=11, read=7, write=19, readModifyWrite=3),
        memoryOperandClassificationVersion=2, addressOnlyAndControlExcludedFromObjectMemory=True,
        actualLowByteDL=1, conditionalDirectCalleeProvenReached=False,
        unobservedDependencies=dependencies, requiredDependencyStops=[dependencies[1]], missingDependencyValuesInferred=False,
        runtimePermittedReadsAndWritesRequired=True, wholeTransitiveMemoryFootprintKnown=False,
        existingEmitterClassificationIsNotEmissionOrExecutionProof=True,
        priorSupportedBodyReplaced=False, frontiers=1, stillUnsupportedFrontiers=1, selectedCapturedPages=2,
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
