#!/usr/bin/env python3
"""Audit exact two-body coverage, unchanged old code and a qualified local RET.

This compares source lowering and immutable evidence. Independent behavior
qualification belongs to the separately required Intel/core proof, not this audit.
"""
import argparse
from bisect import bisect_right
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_signed_div_memory_batch import signed_proof, conversion_proof
from prepare_jsnow_object_constructor_batch_v3 import ORIGINAL_GUARD_FORMS, GUARD_DIAGNOSIS
from plan_jsnow_stopped_stack_transfer import transfer_proof
from jsnow_declared_ret_transfer import bind_title, return_lines

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
IMAGE, PC, RET, TARGET = 0x140000000, 0x140cf50bc, 0x140cf50c0, 0x1417f80e0
EXTENSIONS = ('offlineCompilerExtension', 'unsignedDiv32Extension', 'packedIntegerFloatSiteExtension',
    'packedDoubleIntegerExtension', 'memoryUnpackExtension', 'signedDivMemory32Extension', 'capturedPackedIntFloatExtension')


def semantic(operation):
    return {key: value for key, value in operation.items() if key != 'codeWindowSHA256'}


def normalized(text):
    return [line.strip() for line in text.splitlines() if line.strip()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('candidate', 'plan', 'output'): parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    candidate, plan_dir, output = [getattr(args, name).resolve() for name in ('candidate', 'plan', 'output')]
    for path in (candidate, plan_dir, output): path.relative_to(BASE)
    assert not output.exists()
    assert all(output != protected and protected not in output.parents
        for protected in (candidate, plan_dir, BASE / 'registry-runtime-v2'))
    recipe, plan = read(candidate / 'receipt.json'), read(plan_dir / 'receipt.json')
    core.verify_files(candidate, recipe); core.verify_files(plan_dir, plan)
    assert recipe['status'] == 'CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert plan['status'] == 'CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED'
    assert plan['schema'] == 'jsnow.actual-stack-transfer-plan/1' and plan['comparisonValidatedAsSerializedJSON']
    assert plan['selectedCapturedPages'] == 1 and plan['newCapturedBytes'] == 4096
    for record in (recipe, plan):
        assert all(sha(ROOT / name) == value for name, value in record['sourceSHA256'].items())
        assert all(sha(ROOT / name) == value for name, value in record['evidenceSHA256'].items())
    parent = Path(plan['planningParentPath']).resolve(); parent.relative_to(BASE)
    assert parent == BASE / 'gta-observed-object-constructor-code-v3'
    assert parent not in output.parents
    previous = read(parent / 'receipt.json'); core.verify_files(parent, previous)
    assert recipe['previousPreparationReceiptSHA256'] == plan['previousPreparationReceiptSHA256'] == sha(parent / 'receipt.json')
    assert recipe['planningReceiptSHA256'] == sha(plan_dir / 'receipt.json')
    assert Path(recipe['planningPath']).resolve() == plan_dir and Path(recipe['preparationParentPath']).resolve() == parent
    old, new = [read(path / 'prepared/manifest.json') for path in (parent, candidate)]
    assert sha(parent / 'prepared/manifest.json') == previous['manifestSHA256'] == plan['manifestSHA256']
    assert sha(candidate / 'prepared/manifest.json') == recipe['manifestSHA256']
    assert new['sourceSHA256'] == old['sourceSHA256'] and new['binaryAssets'] == old['binaryAssets']
    assert new['inputSHA256'] == old['inputSHA256'] == plan['originalInputSHA256']
    assert new['executionEntryRoots'] == old['executionEntryRoots'] == read(plan_dir / 'execution-entry-roots.json')
    assert new['returnSites'] == old['returnSites']
    assert new['maximumStaticInstructions'] == old['maximumStaticInstructions'] == 131072
    assert recipe['specificCapturedStackTransferOnly'] and recipe['capturedStackTransferInstructions'] == 2 and recipe['capturedStackTransferBytes'] == 5
    assert recipe['instructionEmittersChanged'] and recipe['emitterScopesChanged'] and not recipe['existingCompilerSourcesChanged']
    assert recipe['newEmitterScope'] == 'exact-site-local-RET-0x140cf50c0-to-0x1417f80e0'
    assert not recipe['runtimeChanged'] and recipe['globalReturnSitesUnchanged']
    assert recipe['priorOriginalGuardsMadeExplicit'] == [] and recipe['exactPriorOriginalGuardsPreservedBeforeEmission']
    diagnosis = read(GUARD_DIAGNOSIS)
    assert recipe['guardRepresentationDiagnosisSHA256'] == sha(GUARD_DIAGNOSIS)
    assert len(recipe['originalGuardRepresentationsRetained']) == 4
    for row in diagnosis['rows']:
        key = str(row['rva'])
        assert row['rva'] in ORIGINAL_GUARD_FORMS and old['operations'][key] == new['operations'][key] == row['old']
        assert row['old']['bytes'] == ORIGINAL_GUARD_FORMS[row['rva']] and 'guardExpectedBytes' not in row['old']
    for name in EXTENSIONS: assert new[name] == old[name]
    assert recipe['inheritedExtensionMetadata'] == {name: old[name] for name in EXTENSIONS}
    qualification_path = Path(recipe['emitterQualificationPath']).resolve()
    conversion_path = Path(recipe['capturedConversionQualificationPath']).resolve()
    structural_path = Path(recipe['parentStructuralQualificationPath']).resolve()
    transfer_path = Path(recipe['declaredReturnQualificationPath']).resolve()
    for path in (qualification_path, conversion_path, structural_path, transfer_path): path.relative_to(BASE)
    assert all(path.parent not in output.parents for path in
        (qualification_path, conversion_path, structural_path, transfer_path))
    qualification, conversion, structural = [read(path) for path in (qualification_path, conversion_path, structural_path)]
    signed_proof(qualification, qualification_path); conversion_proof(conversion, conversion_path)
    core.verify_files(structural_path.parent, structural)
    assert structural['status'] == 'BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    assert structural['preparationReceiptSHA256'] == sha(parent / 'receipt.json')
    assert recipe['emitterQualificationSHA256'] == plan['qualificationSHA256'] == sha(qualification_path)
    assert recipe['capturedConversionQualificationSHA256'] == plan['capturedConversionQualificationSHA256'] == sha(conversion_path)
    assert plan['structuralQualificationSHA256'] == sha(structural_path)
    capture = Path(plan['capturePath']).resolve()
    assert capture == BASE / 'gta-object-constructor-startup-v4'
    assert capture not in output.parents
    actual = read(capture / 'receipt.json'); core.verify_files(capture, actual)
    assert actual['stage'] == 'complete' and actual['status'] == 'BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY'
    assert actual['preparedReceiptSHA256'] == sha(parent / 'receipt.json') and actual['manifestSHA256'] == previous['manifestSHA256']
    assert sha(capture / 'receipt.json') == plan['captureReceiptSHA256'] == recipe['captureReceiptSHA256']
    raw = read(capture / 'reentry.stdout'); assert raw == actual['result']
    assert len(raw['apiTrace']) == 35595 and actual['apiDispatchDelta'] == 136
    binding = bind_title(old, read(parent / 'execution-windows.json'), raw)
    assert binding == recipe['declaredReturnBinding'] == plan['declaredReturnBinding']
    transfer_proof(read(transfer_path), transfer_path, binding)
    assert sha(transfer_path) == recipe['declaredReturnQualificationSHA256'] == plan['declaredReturnQualificationSHA256']
    extension = new['declaredRetTransferExtension']
    assert extension == recipe['declaredRetTransferExtension']
    assert extension == dict(schema='jsnow.site-local-declared-ret-transfer/1', source='Scripts/jsnow_declared_ret_transfer.py',
        sourceSHA256=sha(ROOT / 'Scripts/jsnow_declared_ret_transfer.py'), qualificationSHA256=sha(transfer_path),
        bindingSHA256=binding['bindingSHA256'], returnSource=RET, target=TARGET, admittedReturnSources=[RET],
        onlyExactSource=True, globalReturnSitesUnchanged=True, targetGuardOrder='after-ret-commit-next-dispatch', binding=binding)
    ledger = read(plan_dir / 'code-provenance.json')
    assert ledger['schema'] == 'jsnow.actual-stack-transfer-capture/1' and ledger['declaredReturnBinding'] == binding
    assert ledger['retainedPrefixRecordsCompared'] == plan['retainedPrefixRecordsCompared'] == 35595
    assert ledger['apiDispatchDelta'] == plan['apiDispatchDelta'] == 136
    assert ledger['inheritedExtensions'] == {name: old[name] for name in EXTENSIONS}
    assert [(row['address'], row['bytes'], row['provenReached']) for row in ledger['instructions']] == [(hex(PC), '48872c24', True), (hex(RET), 'c3', False)]
    placeholder = old['operations'][str(PC - IMAGE)]
    assert placeholder == ledger['oldUnsupportedPlaceholder'] == dict(opcode=0, kind=0, length=1, bytes='6c', control='unsupported', successors=[], codeWindowRequired=True)
    changes = [int(address) for address, operation in old['operations'].items() if semantic(operation) != semantic(new['operations'][address])]
    added = sorted(set(map(int, new['operations'])) - set(map(int, old['operations'])))
    assert changes == recipe['replacedCoverageStops'] == [PC - IMAGE]
    assert added == recipe['newOperationRVAs'] == [RET - IMAGE]
    assert len(new['operations']) == len(old['operations']) + 1 <= 131072
    inherited = [int(address) for address, op in old['operations'].items() if op.get('preparationScopeStop')]
    assert len(inherited) == 10 and sorted(inherited) == recipe['inheritedExplicitStops']
    assert all(semantic(old['operations'][str(at)]) == semantic(new['operations'][str(at)]) for at in inherited)
    groups, prior_groups = [read(path / 'layout.json')['groups'] for path in (candidate, parent)]
    assert groups[:len(prior_groups)] == prior_groups
    owners = {at: group for group, members in enumerate(groups) for at in members}
    assert len(owners) == sum(map(len, groups)) == len(new['operations'])
    old_supported = 0
    for group, addresses in enumerate(prior_groups):
        paths = [path / 'prepared' / f'PreparedGroup-{group}.c' for path in (parent, candidate)]
        assert sha(paths[0]) == old['translationUnits'][paths[0].name] and sha(paths[1]) == new['translationUnits'][paths[1].name]
        before, after = [sections(path.read_text()) for path in paths]
        assert set(before) == set(after) == set(addresses)
        for at in addresses:
            if old['operations'][str(at)].get('control') != 'unsupported':
                assert semantic(old['operations'][str(at)]) == semantic(new['operations'][str(at)])
                assert old['operations'][str(at)].get('guardExpectedBytes') == new['operations'][str(at)].get('guardExpectedBytes')
                assert before[at] == after[at], hex(at)
                old_supported += 1
    old_functions = core.functions((parent / 'prepared/PreparedProgram.c').read_text())
    new_functions = core.functions((candidate / 'prepared/PreparedProgram.c').read_text())
    assert all(new_functions.get(name) == body for name, body in old_functions.items())
    # Header compatibility is required for reuse of previously compiled objects.
    for path in (parent / 'prepared').glob('*.h'):
        assert (candidate / 'prepared' / path.name).read_bytes() == path.read_bytes()
    windows = read(candidate / 'execution-windows.json')
    assert windows == read(plan_dir / 'execution-windows.json') and len(windows) <= 512
    starts = [window['rva'] for window in windows]; spans = [bytes.fromhex(window['hex']) for window in windows]
    assert sum(map(len, spans)) <= 2097152
    compiler = BASE / 'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
    for name, value in old['sourceSHA256'].items():
        if name.startswith('jsnow/Compiler/') and (compiler / Path(name).name).is_file(): assert sha(compiler / Path(name).name) == value
    sys.path.insert(0, str(compiler))
    from CompileBlocks import C, compile_block
    from PrepareInstructions import special_instruction
    bodies, damaged_controls = [], []
    for row in ledger['instructions']:
        at = int(row['address'], 16); rva = at - IMAGE; operation = new['operations'][str(rva)]
        decoded = dict(row['decoded'], bytes=row['bytes'])
        assert all(operation[key] == value for key, value in decoded.items())
        assert operation['bytes'] == operation['guardExpectedBytes'] == row['bytes']
        assert not row['instructionEffectsProvenExecuted']
        index = bisect_right(starts, rva) - 1; expected_bytes = bytes.fromhex(row['bytes'])
        assert index >= 0 and rva + len(expected_bytes) <= starts[index] + len(spans[index])
        assert spans[index][rva - starts[index]:rva - starts[index] + len(expected_bytes)] == expected_bytes
        assert operation['codeWindowSHA256'] == hashlib.sha256(spans[index]).hexdigest()
        unit = candidate / 'prepared' / f'PreparedGroup-{owners[rva]}.c'
        assert sha(unit) == new['translationUnits'][unit.name]
        body = sections(unit.read_text())[rva]
        expected = ['if(!jn_prepared_budget(cpu,1))return 0;',
            'static const uint8_t expected[]={' + ','.join(map(str, expected_bytes)) + '};',
            f'if(!jn_prepared_instruction_guard_expected(cpu,{C(at)},{decoded["length"]},expected))return 0;']
        helper = None
        if at == RET:
            assert operation['control'] == 'return' and operation['successors'] == []
            expected += normalized('\n'.join(return_lines(RET, TARGET))) + ['goto prepared_dispatch;']
        else:
            assert at == PC and decoded['opcode'] == 0x87 and decoded['width'] == 8
            effect = special_instruction(decoded, at)
            if effect is not None:
                assert operation['special'] == effect
                expected += normalized('\n'.join(effect)) + ['if(!jn_prepared_account(cpu,1))return 0;', f'cpu->ip={C(RET)};']
            else:
                assert 'special' not in operation and 'control' not in operation
                name = f'prepared_{rva:x}'
                compiled = compile_block(dict(address=at, code=row['bytes'], operations=[decoded]), name, 1)
                compiled = compiled[:compiled.index(f'static unsigned batch_{name}(')].replace('PCAotReplayState', 'JNPreparedCPU')
                compiled = compiled.split('static inline __attribute__((always_inline)) int fixed_', 1)[0]
                compiled = compiled.replace('static inline __attribute__((always_inline)) int block_', 'static __attribute__((noinline)) int block_')
                helper = core.functions(compiled)[f'block_{name}']
                assert new_functions[f'block_{name}'] == core.functions(unit.read_text())[f'block_{name}'] == helper
                expected += [f'int accepted=block_{name}(cpu);', 'if(!jn_prepared_account(cpu,cpu->completed) || !accepted)return 0;']
            assert operation['successors'] == [RET - IMAGE]
            transfer = f'goto prepared_{RET - IMAGE:x};' if owners[rva] == owners[RET - IMAGE] else 'return 2;'
            expected += [f'if(cpu->ip=={C(RET)}){transfer}']
        expected += ['return 0;', '}']
        def matches(text): return normalized(text) == expected
        assert matches(body), hex(at)
        mutations = {'budget': body.replace(expected[0], ''), 'guard': body.replace(expected[2], ''),
            'byte': body.replace(expected[1], expected[1].replace('{', '{255,', 1)),
            'account': body.replace('jn_prepared_account(cpu,', 'jn_rejected_account(cpu,'),
            'effect': body.replace(expected[3], 'return 0;')}
        if at == RET:
            mutations.update({'wrong-source': body.replace(C(RET), C(RET + 1)), 'wrong-target': body.replace(C(TARGET), C(TARGET + 1)),
                'no-membership': body.replace('if(!declared_ret_prepared)', 'if(0)'),
                'no-ordinary-fallback': body.replace('jn_prepared_stack_return(cpu)', 'jn_rejected_stack_return(cpu)'),
                'no-core-transfer': body.replace('jn_prepared_indirect_jump(cpu,declared_ret_target)', 'jn_rejected_indirect_jump(cpu,declared_ret_target)'),
                'wrong-stack-commit': body.replace('declared_ret_rsp+8', 'declared_ret_rsp+16'),
                'wrong-dispatch': body.replace('goto prepared_dispatch;', 'return 2;')})
        else:
            mutations['wrong-successor'] = body.replace(f'if(cpu->ip=={C(RET)})', f'if(cpu->ip=={C(RET + 1)})')
        for label, damaged in mutations.items():
            assert damaged != body and not matches(damaged), (hex(at), label)
            damaged_controls.append(dict(address=hex(at), mutation=label))
        if helper:
            assert helper.replace('{', '{ return 0;', 1) != helper
            damaged_controls.append(dict(address=hex(at), mutation='scalar-helper-body'))
        bodies.append(dict(address=hex(at), bytes=row['bytes'], unit=unit.name, unitSHA256=sha(unit),
            metadataComparedToIndependentCapturedDecode=True, declaredReturn=at == RET))
    sources = [Path(__file__), ROOT / 'Scripts/prepare_jsnow_stack_transfer_batch.py',
        ROOT / 'Scripts/plan_jsnow_stopped_stack_transfer.py', ROOT / 'Scripts/jsnow_declared_ret_transfer.py',
        ROOT / 'Scripts/check_jsnow_constructor_batch_model.py', ROOT / 'Scripts/compare_jsnow_stable_indexed_progress.py',
        ROOT / 'Scripts/prepare_jsnow_object_constructor_batch_v3.py']
    inputs = [path / 'prepared/manifest.json' for path in (parent, candidate)] + [parent / 'receipt.json', candidate / 'receipt.json',
        plan_dir / 'receipt.json', plan_dir / 'code-provenance.json', qualification_path, conversion_path, structural_path, transfer_path,
        capture / 'receipt.json', capture / 'reentry.stdout', GUARD_DIAGNOSIS]
    report = dict(status='BATCH_COVERAGE_PRIOR_SEMANTICS_AND_GUARDED_BYTES_AUDITED_NOT_RUNTIME_QUALIFIED',
        sourceSHA256={str(path.relative_to(ROOT)): sha(path) for path in sources},
        evidenceSHA256={str(path.relative_to(ROOT)): sha(path) for path in inputs},
        priorOperations=len(old['operations']), currentOperations=len(new['operations']), newOperations=1, changedOldUnsupportedStops=1,
        changedStopsNowSupported=1, priorSupportedOperationSemanticsUnchanged=True, priorOriginalGuardsMadeExplicit=[],
        inheritedExplicitStopsPreserved=10, priorSupportedBodiesByteCompared=old_supported,
        priorScalarFunctionsByteCompared=len(old_functions), supportedNewOrChangedInstructions=2, newOrChangedExplicitUnsupported=[],
        inheritedExtensionMetadataByteIdentical=True, inheritedExtensionCount=7, newQualifiedExtensionCount=1,
        exactPriorOriginalGuardsPreservedBeforeEmission=True, globalReturnSitesByteIdentical=True, commonHeadersByteIdentical=True,
        declaredReturnQualificationSHA256=sha(transfer_path), declaredReturnBindingSHA256=binding['bindingSHA256'],
        generatedStackTransferBodies=bodies, generatedBodyCorruptionsRejected=damaged_controls,
        capturedStackTransferInstructions=2, capturedStackTransferBytes=5,
        formerFrontierCoverage=[dict(rva=PC - IMAGE, supported=True)], oldRootListPreserved=True,
        maximumStaticInstructions=131072, remainingStaticHeadroom=131072-len(new['operations']),
        runtimeChanged=False, instructionEmitterChanged=True, existingCompilerSourcesChanged=False,
        guestExecuted=False, compilerInvoked=False, nativeCompilerInvoked=False, frozenSourceLoweringInvoked=True,
        newInstructionBehaviorIndependentlyQualified=True, wholeNewCallerBehaviorQualified=False,
        wholeWindowsOracle=False, gameFrameProduced=False, phoneUsed=False)
    assert all(sha(ROOT / name) == value for name, value in report['sourceSHA256'].items())
    assert all(sha(ROOT / name) == value for name, value in report['evidenceSHA256'].items())
    output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], newOperations=1, generatedBodies=len(bodies), bodyCorruptions=len(damaged_controls))))


if __name__ == '__main__': main()
