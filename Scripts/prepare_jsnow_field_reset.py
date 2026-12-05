#!/usr/bin/env python3
"""Prepare only the reached, paired 252-byte original field-reset routine.

The two unknown callees retain explicit missing-code stops. The exact packed
conversion previously admitted at 0x140da65bf is inherited unchanged; this
preparation adds no instruction emitter, root, runtime behavior or native limit.
It is not evidence of a completed initializer, first scene or playable bake.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK
from prepare_jsnow_stable_indexed_layout import layout_functions

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
START, LENGTH, INSTRUCTIONS = 0x35d0c4, 252, 65
IMAGE_BASE = 0x140000000
UNKNOWN_CALLEES = frozenset({0x12d18d0, 0x1e60c})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--investigation', type=Path,
                        default=BASE/'reached-field-reset-investigation-v1/analysis.json')
    args = parser.parse_args()
    current, capture_dir = BASE/'gta-initializer-code-v1', BASE/'gta-initializer-followup-v1'
    parent = read(current/'receipt.json')
    core.verify_files(current, parent)
    assert parent['status'] == 'MATCHED_ORIGINAL_INITIALIZER_AND_EXACT_CONVERSION_PREPARED_NOT_EXECUTED'
    old = read(current/'prepared/manifest.json')
    assert sha(current/'prepared/manifest.json') == parent['manifestSHA256']
    capacity_path = BASE/'constructor-complete-profile-qualified-v1/receipt.json'
    capacity = read(capacity_path)
    core.verify_files(capacity_path.parent, capacity)
    assert capacity['status'] == 'ISOLATED_EXTENDED_CONSTRUCTOR_PROFILE_DEFAULTS_AND_OVER_65536_GUARDED_OPS_QUALIFIED_NOT_NATIVE_GAMEPLAY'
    assert sha(capacity_path) == parent['extendedProfileQualificationSHA256']
    design_dir = BASE/'constructor-complete-profile-design-v1'
    design = read(design_dir/'design.json')
    assert capacity['designSHA256'] == sha(design_dir/'design.json')
    assert sha(ROOT/'jsnow/Compiler/PreparePE.py') == design['activeCompilerSHA256']
    for name, digest in design['artifacts'].items():
        assert sha(design_dir/name) == digest
    qpath = BASE/'initializer-qualified-v1/receipt.json'
    qualification = read(qpath)
    core.verify_files(qpath.parent, qualification)
    assert qualification['status'] == 'ORIGINAL_INITIALIZER_AND_HELPERS_INTEL_RETURNS_BOUNDED_HANDOFFS_AND_GUARDS_QUALIFIED_NOT_GAMEPLAY'
    assert qualification['preparationReceiptSHA256'] == sha(current/'receipt.json')
    packed_path = BASE/'packed-int-float-qualified-v2/receipt.json'
    packed = read(packed_path)
    core.verify_files(packed_path.parent, packed)
    assert packed['status'] == 'EXACT_PACKED_INTEGER_FLOAT_CONVERSION_MATCHES_INTEL_WITH_EXPLICIT_CONTROL_REJECTIONS_NOT_GAMEPLAY'
    assert old['offlineCompilerExtension']['source'] == 'Scripts/jsnow_packed_int_float.py'
    assert old['offlineCompilerExtension']['sha256'] == sha(ROOT/'Scripts/jsnow_packed_int_float.py')
    assert old['offlineCompilerExtension']['qualificationSHA256'] == sha(packed_path)

    capture = read(capture_dir/'receipt.json')
    core.verify_files(capture_dir, capture)
    assert capture['status'] == 'ORIGINAL_GTA_INITIALIZER_FOLLOWUP_OBSERVED_NOT_GAMEPLAY'
    assert capture['preparedReceiptSHA256'] == sha(current/'receipt.json')
    assert capture['manifestSHA256'] == sha(current/'prepared/manifest.json')
    assert capture['comparison']['all29654PriorAPIRecordsCompared']
    result = capture['result']
    assert result == read(capture_dir/'reentry.stdout')
    assert result['status'] == 10 and result['resumeAddress'] == result['stopTarget'] == hex(IMAGE_BASE+START)
    assert len(result['apiTrace']) == 29907 and all(call['handled'] for call in result['apiTrace'])
    assert result['postStopCodeBandCPUResultAndSnapshotUnchanged']
    tail_path = BASE/'initializer-followup-api-tail-qualified-v1/receipt.json'
    tail = read(tail_path)
    core.verify_files(tail_path.parent, tail)
    assert tail['status'] == 'INITIALIZER_FOLLOWUP_NEXT_253_HANDLED_API_RECORDS_QUALIFIED_NOT_GAMEPLAY'
    assert tail['captureReceiptSHA256'] == sha(capture_dir/'receipt.json')
    investigation_path = args.investigation.resolve()
    investigation_path.relative_to(BASE)
    analysis = read(investigation_path)
    core.verify_files(investigation_path.parent, analysis)
    assert analysis['status'] == 'PAIRED_REACHED_ORIGINAL_FIELD_RESET_INSPECTED_NOT_PREPARED_OR_EXECUTED'
    assert analysis['captureReceiptSHA256'] == sha(capture_dir/'receipt.json')
    assert analysis['captureStdoutSHA256'] == sha(capture_dir/'reentry.stdout')
    assert analysis['priorPreparationReceiptSHA256'] == sha(current/'receipt.json')
    assert analysis['priorManifestSHA256'] == sha(current/'prepared/manifest.json')
    assert analysis['decoderSHA256'] == old['decoderSHA256']
    assert analysis['originalSHA256'] == capture['gameSHA256'] == old['inputSHA256']
    assert len(analysis['selectedOriginalCode']) == 1
    selected = analysis['selectedOriginalCode'][0]
    assert selected['rva'] == START
    raw = bytes.fromhex(selected['hex'])
    assert len(raw) == LENGTH and raw[:3].hex() == '488bc4' and raw[-1:] == b'\xc3'
    decoded = analysis['decodedFunction']['instructions']
    assert len(decoded) == INSTRUCTIONS
    position = START
    for instruction in decoded:
        assert instruction['rva'] == position
        data = bytes.fromhex(instruction['hex'])
        assert 1 <= len(data) <= 15
        assert raw[position-START:position-START+len(data)] == data
        position += len(data)
    assert position == START+LENGTH
    assert decoded[-1]['rva'] == 0x35d1bf and decoded[-1]['hex'] == 'c3'
    references = analysis['decodedFunction']['controlEdges']
    assert {edge['targetRVA'] for edge in references} == UNKNOWN_CALLEES
    assert len(references) == 3 and not analysis['unknownInstructionLowerings']
    assert sorted(edge['targetRVA'] for edge in references) == [0x1e60c, 0x12d18d0, 0x12d18d0]
    assert all(edge['kind'] == 'conditional-call-handoff-not-executed' for edge in references)
    page = result['postStopCodeBand']['pages'][8]
    assert page['requestAdmitted'] and page['first'] == page['second'] and page['first']['readable']
    assert page['first']['address'] == '0x14035d000' and page['first']['bytes'] == 4096
    page_data = bytes.fromhex(page['first']['hex'])
    assert len(page_data) == 4096
    offset = START+IMAGE_BASE-int(page['first']['address'], 16)
    assert page_data[offset:offset+LENGTH] == raw
    stop = old['operations'][str(START)]
    assert stop.get('codeWindowRequired') and stop['control'] == 'unsupported'
    assert stop['bytes'] == '62' and stop['length'] == 1
    for target in UNKNOWN_CALLEES:
        operation = old['operations'][str(target)]
        assert operation.get('codeWindowRequired') and operation['control'] == 'unsupported'
    original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == old['inputSHA256']
    decoder = ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder) == old['decoderSHA256']

    out = args.output.resolve()
    out.relative_to(BASE)
    out.mkdir(exist_ok=False)
    ledger = dict(schema='jsnow.original-field-reset-captured-code/1',
                  priorPreparationSHA256=sha(current/'receipt.json'), captureSHA256=sha(capture_dir/'receipt.json'),
                  investigationSHA256=sha(investigation_path), originalInputSHA256=sha(original),
                  addedCheckedCaptures=[dict(receiptSHA256=sha(capture_dir/'receipt.json'), pageIndex=8,
                      copy=copy, rva=START, hex=raw.hex(), capturedBytes=4096, selectedBytes=LENGTH)
                      for copy in (0, 1)],
                  exactReachedFunctionBytesOnly=True, originalReferences=references,
                  unknownDirectCalleesRetainCoverageStops=sorted(UNKNOWN_CALLEES),
                  inheritedStackBitsNotReplaced=True, declaredIndirectRoots=[])
    (out/'code-provenance.json').write_text(json.dumps(ledger, indent=2)+'\n')
    ledger_sha = sha(out/'code-provenance.json')
    prior_windows = read(current/'execution-windows.json')
    # The reached function has no old admitted span. Preserve every prior
    # window byte/boundary/provenance rather than re-windowing unrelated code.
    assert not any(max(window['rva'], START) < min(window['rva']+len(bytes.fromhex(window['hex'])), START+LENGTH)
                   for window in prior_windows)
    windows = sorted(prior_windows+[dict(rva=START, hex=raw.hex(), provenanceSHA256=ledger_sha)],
                     key=lambda window:window['rva'])
    total = sum(len(bytes.fromhex(window['hex'])) for window in windows)
    assert len(windows) <= 512 and total <= 2097152
    roots = read(current/'execution-entry-roots.json')
    assert roots == old['executionEntryRoots'] and len(roots) <= 8192
    options = dict(backend_imports=True, partial=True, maximum_instructions=131072,
                   large_image=True, entry_startup=True, constructor_intake_profile=True,
                   extended_constructor_intake_profile=True, execution_windows=windows,
                   execution_entry_roots=roots, execution_window_byte_limit=total)
    for name, value in (('execution-windows.json', windows), ('execution-entry-roots.json', roots),
                        ('options.json', options)):
        (out/name).write_text(json.dumps(value, indent=2)+'\n')
    projection = read(BASE/'gta-indexed-vtable-code-v2/receipt.json')
    names = ('Scripts/prepare_jsnow_field_reset.py', 'Scripts/jsnow_packed_int_float.py',
             'Scripts/jsnow_unpack_low.py', 'Scripts/jsnow_unpack_high.py',
             'Scripts/check_jsnow_constructor_batch_model.py', 'Scripts/prepare_jsnow_stable_indexed_layout.py',
             'Scripts/prepare_jsnow_compact_state.py', 'Scripts/compare_jsnow_stable_indexed_progress.py')
    receipt = dict(status='INCOMPLETE', previousPreparationReceiptSHA256=sha(current/'receipt.json'),
                   captureReceiptSHA256=sha(capture_dir/'receipt.json'), codeProvenanceSHA256=ledger_sha,
                   actualParentInvestigationSHA256=sha(investigation_path),
                   apiTailQualificationSHA256=sha(tail_path), parentQualificationSHA256=sha(qpath),
                   qualifiedPackedConversionSHA256=sha(packed_path),
                   extendedProfileQualificationSHA256=sha(capacity_path),
                   sourceSHA256={name:sha(ROOT/name) for name in names},
                   activeCompilerChanged=False, instructionEmittersChanged=False,
                   offlineInstructionExtensionInherited=True, inheritedPackedConversionUnchanged=True,
                   runtimeChanged=False, executionBoundsChanged=False, originalGamePatched=False,
                   liveByteGuardsRequired=True, onlyNewEntryRootsAdded=[],
                   unknownDirectCalleesStillExplicitStops=sorted(UNKNOWN_CALLEES),
                   inheritedStackBitsNotReplaced=True, actualNewContinuationExecuted=False,
                   phoneUsed=False, gameFrameProduced=False)
    try:
        candidate = design_dir/'compiler-tree/jsnow/Compiler'
        sys.path.insert(0, str(candidate))
        import PrepareInstructions
        import PreparePE
        assert Path(PreparePE.__file__).resolve() == (candidate/'PreparePE.py').resolve()
        from jsnow_unpack_low import install
        from jsnow_unpack_high import install as install_high
        from jsnow_packed_int_float import install as install_packed
        install(PrepareInstructions)
        install_high(PrepareInstructions)
        install_packed(PrepareInstructions, frozenset({0x140da65bf}))
        fixed = set(map(int, read(BASE/'gta-constructor-lock-helper-code-v2/prepared/manifest.json')['operations']))
        prior_groups = read(current/'layout.json')['groups']
        members = [address for group in prior_groups for address in group]
        assert len(members) == len(set(members)) and set(members) == set(map(int, old['operations']))
        state = {}

        def partition(body, operations, base, chunk_size=512):
            extra = sorted(set(operations)-fixed)
            addresses = sorted(set(operations)-set(map(int, old['operations'])))
            assert len(addresses) == INSTRUCTIONS-1 and len(operations) <= 131072
            groups = prior_groups+[addresses]
            partition_fn, units_fn, _ = layout_functions(groups)
            new_body, count = partition_fn(body, operations, base, chunk_size)
            lo, hi = min(extra)+base, max(extra)+base
            key = '        switch(jn_prepared_target_groups[low]) {'
            replacement = (f'        size_t group;\n        if(cpu->ip>UINT64_C({hi}))group=(low-{len(extra)})/512;\n'
                           f'        else if(cpu->ip<UINT64_C({lo}))group=low/512;\n'
                           '        else group=jn_prepared_target_groups[low];\n        switch(group) {')
            assert new_body.count(key) == 1
            at = new_body.index(key)
            new_body[at:at+1] = replacement.splitlines()
            owners = {address:group for group, values in enumerate(groups) for address in values}
            for index, address in enumerate(sorted(operations)):
                assert ((index-len(extra))//512 if address+base > hi else index//512
                        if address+base < lo else owners[address]) == owners[address]
            state.update(groups=groups, units=units_fn, minimum=lo, maximum=hi, appendedCount=len(extra))
            return new_body, count

        def units(*args, **kwargs):
            return state['units'](*args, **kwargs)

        PreparePE.partition_dispatch, PreparePE.translation_units = partition, units
        new = PreparePE.prepare(original, decoder, out/'prepared', **options)
        new['operations'] = {str(key):value for key, value in new['operations'].items()}
        assert new['sourceSHA256'] == old['sourceSHA256'] and new['binaryAssets'] == old['binaryAssets']
        assert new['constructorIntakeStaticProfile'] == old['constructorIntakeStaticProfile']
        assert new['maximumStaticInstructions'] == old['maximumStaticInstructions'] == 131072
        assert new['executionEntryRoots'] == old['executionEntryRoots']
        semantic = lambda operation:{key:value for key, value in operation.items() if key != 'codeWindowSHA256'}
        changed = [at for at, operation in old['operations'].items()
                   if semantic(new['operations'][at]) != semantic(operation)]
        assert changed == [str(START)]
        selected_rvas = {instruction['rva'] for instruction in decoded}
        assert set(map(int, new['operations']))-set(map(int, old['operations'])) == selected_rvas-{START}
        assert new['operations'][str(START)]['guardExpectedBytes'] == '488bc4'
        for instruction in decoded:
            operation = new['operations'][str(instruction['rva'])]
            assert operation['bytes'] == operation['guardExpectedBytes'] == instruction['hex']
            assert operation['length'] == len(bytes.fromhex(instruction['hex']))
            assert operation.get('control') != 'unsupported'
        for target in UNKNOWN_CALLEES:
            assert new['operations'][str(target)] == old['operations'][str(target)]
            assert new['operations'][str(target)].get('codeWindowRequired')
        assert new['operations'][str(0xda65bf)] == old['operations'][str(0xda65bf)]

        raw_parent = Path(projection['projectionParentPath'])
        raw_functions = core.functions((raw_parent/'prepared/PreparedProgram.c').read_text())
        old_functions = core.functions((current/'prepared/PreparedProgram.c').read_text())
        inherited = {value['function'] for value in projection['projectionFunctions']}
        seen, full = set(), set()

        def inherit(match):
            name = match[1]
            if name in old_functions:
                if match[0] != old_functions[name]:
                    assert name in inherited and match[0] == raw_functions[name]
                seen.add(name)
                return old_functions[name]
            full.add(name)
            return match[0]

        for path in [out/'prepared/PreparedProgram.c', *(out/'prepared').glob('PreparedGroup-*.c')]:
            path.write_text(BLOCK.sub(inherit, path.read_text()))
        assert seen == set(old_functions)
        functions = core.functions((out/'prepared/PreparedProgram.c').read_text())
        assert all(functions.get(name) == body for name, body in old_functions.items())
        unchanged_groups, changed_groups = [], []
        for group in range(len(prior_groups)):
            left, right = current/'prepared'/f'PreparedGroup-{group}.c', out/'prepared'/f'PreparedGroup-{group}.c'
            if sha(left) == sha(right):
                unchanged_groups.append(group)
            else:
                previous, current_sections = sections(left.read_text()), sections(right.read_text())
                assert set(previous) == set(current_sections) == set(prior_groups[group])
                assert {at for at in previous if previous[at] != current_sections[at]} == {START}
                changed_groups.append(group)
        assert len(changed_groups) == 1 and START in prior_groups[changed_groups[0]]
        (out/'layout.json').write_text(json.dumps(dict(schema='jsnow.stable-prepared-layout/1',
                                                     groups=state['groups']), indent=2)+'\n')
        new['offlineCompilerExtension'] = old['offlineCompilerExtension']
        new['nativeStateProjection'] = dict(old['nativeStateProjection'],
            parentReceiptSHA256=receipt['previousPreparationReceiptSHA256'],
            inheritedByteIdenticalFunctions=True, newFunctionBodiesUseOriginalFullStateCopy=sorted(full))
        new['nativeDispatchLayout'] = dict(schema='jsnow.appended-original-field-reset-layout/1',
            layoutSHA256=sha(out/'layout.json'), basePreparationReceiptSHA256=receipt['previousPreparationReceiptSHA256'],
            oldGroupMembershipUnchanged=True, oldGroupsByteIdentical=False,
            unchangedPriorGroups=unchanged_groups, changedPriorGroups=changed_groups,
            newGroups=[len(prior_groups)],
            outsideAppendedRangeFastPath={key:state[key] for key in ('minimum', 'maximum', 'appendedCount')})
        new['generatedSourceSHA256'] = sha(out/'prepared/PreparedProgram.c')
        new['translationUnits'] = {name:sha(out/'prepared'/name) for name in new['translationUnits']}
        (out/'prepared/manifest.json').write_text(json.dumps(new, indent=2)+'\n')
        for name, digest in new['binaryAssets'].items():
            destination = out/'prepared'/name
            assert sha(destination) == digest
            temporary = destination.with_name(destination.name+'.clone')
            subprocess.run(['cp', '-c', current/'prepared'/name, temporary], check=True)
            temporary.replace(destination)
        # The successful receipt binds the exact root sources used from start
        # to finish; a concurrent source edit cannot silently gain a PASS.
        for name, digest in receipt['sourceSHA256'].items():
            assert sha(ROOT/name) == digest
        core.verify_files(investigation_path.parent, analysis)
        receipt.update(status='MATCHED_ORIGINAL_FIELD_RESET_PREPARED_WITH_UNKNOWN_CALLEE_STOPS_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'), preparedInstructions=new['reachableInstructions'],
            windows=len(windows), capturedBytes=total, selectedOriginalBytes=LENGTH,
            selectedOriginalInstructions=INSTRUCTIONS, replacedLiveCoverageStops=changed,
            onlyNewOperationRVAs=sorted(selected_rvas-{START}),
            priorScalarBodiesPreserved=len(old_functions), unchangedPriorGroups=unchanged_groups,
            changedPriorGroups=changed_groups, explicitUnsupportedStops=new['unsupportedInstructions'])
    except BaseException as error:
        receipt['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        (out/'preparer-source.py').write_bytes(Path(__file__).read_bytes())
        receipt['artifactSHA256'] = {str(path.relative_to(out)):sha(path) for path in out.rglob('*')
                                    if path.is_file() and path.name != 'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps({key:receipt[key] for key in ('status', 'preparedInstructions', 'windows',
                                                  'capturedBytes', 'replacedLiveCoverageStops')}))


if __name__ == '__main__':
    main()
