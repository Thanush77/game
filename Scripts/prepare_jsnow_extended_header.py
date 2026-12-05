#!/usr/bin/env python3
"""Prepare the reached extended constructor, vector eraser and exact zero branch."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK
from prepare_jsnow_stable_indexed_layout import layout_functions

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
STARTS=frozenset({0x4f27d8,0x3f6f94})
LENGTH,INSTRUCTIONS=277,66
UNKNOWN_CALLEES=frozenset({0x12f43b4})

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();current=BASE/'gta-header-initializer-code-v1';capture_dir=BASE/'gta-header-initializer-startup-v1'
    parent=read(current/'receipt.json');core.verify_files(current,parent)
    assert parent['status']=='MATCHED_ORIGINAL_HEADER_INITIALIZER_PREPARED_EXISTING_HELPERS_UNCHANGED_NOT_EXECUTED'
    old=read(current/'prepared/manifest.json');assert sha(current/'prepared/manifest.json')==parent['manifestSHA256']
    qpath=BASE/'header-initializer-qualified-v1/receipt.json';qualification=read(qpath);core.verify_files(qpath.parent,qualification)
    assert qualification['status']=='ORIGINAL_HEADER_CALLER_EXISTING_FILL_COPY_INTEL_STATE_AND_OWNED_GUARDS_QUALIFIED_NOT_GAMEPLAY'
    assert qualification['preparationReceiptSHA256']==sha(current/'receipt.json')
    capacity_path=BASE/'constructor-complete-profile-qualified-v1/receipt.json';capacity=read(capacity_path)
    core.verify_files(capacity_path.parent,capacity)
    assert sha(capacity_path)==parent['extendedProfileQualificationSHA256']
    design_dir=BASE/'constructor-complete-profile-design-v1';design=read(design_dir/'design.json')
    assert capacity['designSHA256']==sha(design_dir/'design.json')
    for name,digest in design['artifacts'].items():assert sha(design_dir/name)==digest
    capture=read(capture_dir/'receipt.json');core.verify_files(capture_dir,capture)
    result=capture['result'];assert result==read(capture_dir/'reentry.stdout')
    assert capture['status']=='ORIGINAL_GTA_HEADER_INITIALIZER_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert capture['comparison']['all30556PriorAPIRecordsCompared']
    assert capture['manifestSHA256']==sha(current/'prepared/manifest.json')
    assert result['status']==10 and result['resumeAddress']==result['stopTarget']=='0x1404f27d8'
    assert len(result['apiTrace'])==30563 and not result['apiTraceTruncated']
    investigation_path=BASE/'extended-header-investigation-v1.json';analysis=read(investigation_path)
    core.verify_files(investigation_path.parent,analysis)
    assert analysis['status']=='ORIGINAL_EXTENDED_HEADER_AND_ZERO_COUNT_DEPENDENCIES_INSPECTED_NOT_EXECUTED'
    assert analysis['captureReceiptSHA256']==sha(capture_dir/'receipt.json')
    assert analysis['captureStdoutSHA256']==sha(capture_dir/'reentry.stdout')
    assert analysis['priorPreparationReceiptSHA256']==sha(current/'receipt.json')
    assert analysis['priorManifestSHA256']==sha(current/'prepared/manifest.json')
    assert analysis['originalSHA256']==capture['gameSHA256']==old['inputSHA256']
    selected=[f for f in analysis['functions'] if f['admitNewCoverage']]
    assert [(f['rva'],len(bytes.fromhex(f['hex'])),len(f['instructions'])) for f in selected]==[(0x4f27d8,211,44),(0x3f6f94,58,18),(0x12f43ac,8,4)]
    import jsnow_post_stop_requests as reader
    spans=reader._paired_spans(result);decoded=[];ranges=[]
    for line in (capture_dir/'post-stop-responses.jsonl').read_text().splitlines():
        response=json.loads(line)
        if response.get('accepted'):
            assert response['matchedReadableCopies'] and response['first']==response['second']
            view=response['first']
            spans.append((int(view['address'],16),bytes.fromhex(view['hex']),'current-post-stop/'+str(response['sequence'])))
    for function in selected:
        start=function['rva'];raw=bytes.fromhex(function['hex'])
        assert reader._captured(spans,0x140000000+start,len(raw))==raw
        assert str(start) not in old['operations'] or old['operations'][str(start)].get('codeWindowRequired')
        position=start
        for instruction in function['instructions']:
            data=bytes.fromhex(instruction['hex']);assert instruction['rva']==position
            assert raw[position-start:position-start+len(data)]==data
            position+=len(data);decoded.append(instruction)
        assert position==start+len(raw) and function['instructions'][-1]['decode']['opcode'] in (0xe9,0xc3)
        ranges.append((start,raw))
    assert len(decoded)==INSTRUCTIONS
    original_binding=capture['localInputBinding']
    original=Path(original_binding['files'][0]['localPreparationFile'])
    assert sha(original)==old['inputSHA256']
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder)==analysis['decoderSHA256']==old['decoderSHA256']
    tail_path=BASE/'header-initializer-api-tail-qualified-v1.json';tail=read(tail_path)
    core.verify_files(tail_path.parent,tail)
    assert tail['captureReceiptSHA256']==sha(capture_dir/'receipt.json')
    assert tail['status']=='ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    packed_path=BASE/'packed-int-float-qualified-v2/receipt.json'
    assert old['offlineCompilerExtension']['qualificationSHA256']==sha(packed_path)
    out=args.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    ledger=dict(schema='jsnow.original-extended-header-captured-code/1',
        priorPreparationSHA256=sha(current/'receipt.json'),captureSHA256=sha(capture_dir/'receipt.json'),
        investigationSHA256=sha(investigation_path),originalInputSHA256=sha(original),
        addedCheckedCaptures=[dict(rva=start,hex=data.hex(),pairedCodeBand=True)for start,data in ranges],
        newExecutionRoots=[],externalHelperResultsInvented=False)
    (out/'code-provenance.json').write_text(json.dumps(ledger,indent=2)+'\n');ledger_sha=sha(out/'code-provenance.json')
    prior_windows=read(current/'execution-windows.json')
    assert not any(max(w['rva'],lo)<min(w['rva']+len(bytes.fromhex(w['hex'])),lo+len(data)) for w in prior_windows for lo,data in ranges)
    windows=sorted(prior_windows+[dict(rva=lo,hex=data.hex(),provenanceSHA256=ledger_sha)for lo,data in ranges],key=lambda w:w['rva'])
    total=sum(len(bytes.fromhex(w['hex']))for w in windows);roots=read(current/'execution-entry-roots.json')
    assert len(windows)<=512 and total<=2097152 and roots==old['executionEntryRoots']
    options=dict(backend_imports=True,partial=True,maximum_instructions=131072,large_image=True,
        entry_startup=True,constructor_intake_profile=True,extended_constructor_intake_profile=True,
        execution_windows=windows,execution_entry_roots=roots,execution_window_byte_limit=total)
    for name,value in (('execution-windows.json',windows),('execution-entry-roots.json',roots),('options.json',options)):
        (out/name).write_text(json.dumps(value,indent=2)+'\n')
    projection = read(BASE/'gta-indexed-vtable-code-v2/receipt.json')
    names = ('Scripts/prepare_jsnow_extended_header.py', 'Scripts/jsnow_packed_int_float.py',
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
            assert len(addresses) == INSTRUCTIONS-len(STARTS)+len(UNKNOWN_CALLEES) and len(operations) <= 131072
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
        assert set(map(int,changed)) == STARTS
        selected_rvas = {instruction['rva'] for instruction in decoded}
        assert set(map(int, new['operations']))-set(map(int, old['operations'])) == (selected_rvas-STARTS)|UNKNOWN_CALLEES
        assert all(new['operations'][str(f['rva'])]['guardExpectedBytes'] == f['instructions'][0]['hex'] for f in selected)
        for instruction in decoded:
            operation = new['operations'][str(instruction['rva'])]
            assert operation['bytes'] == operation['guardExpectedBytes'] == instruction['hex']
            assert operation['length'] == len(bytes.fromhex(instruction['hex']))
            assert operation.get('control') != 'unsupported'
        for target in UNKNOWN_CALLEES:
            if str(target) in old['operations']:assert new['operations'][str(target)] == old['operations'][str(target)]
            assert new['operations'][str(target)].get('codeWindowRequired')
        assert new['operations'][str(0xda65bf)] == old['operations'][str(0xda65bf)]
        for helper in [f for f in analysis['functions'] if not f['admitNewCoverage']]:
            for instruction in helper['instructions']:
                assert new['operations'][str(instruction['rva'])]==old['operations'][str(instruction['rva'])]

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
                assert {at for at in previous if previous[at] != current_sections[at]} <= STARTS
                changed_groups.append(group)
        assert changed_groups and len(changed_groups) <= len(STARTS)
        assert STARTS <= {at for g in changed_groups for at in prior_groups[g]}
        (out/'layout.json').write_text(json.dumps(dict(schema='jsnow.stable-prepared-layout/1',
                                                     groups=state['groups']), indent=2)+'\n')
        new['offlineCompilerExtension'] = old['offlineCompilerExtension']
        new['nativeStateProjection'] = dict(old['nativeStateProjection'],
            parentReceiptSHA256=receipt['previousPreparationReceiptSHA256'],
            inheritedByteIdenticalFunctions=True, newFunctionBodiesUseOriginalFullStateCopy=sorted(full))
        new['nativeDispatchLayout'] = dict(schema='jsnow.appended-original-extended-header-layout/1',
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
        # Share unchanged generated C without changing bytes or evidence paths.
        for name,digest in new['translationUnits'].items():
            if name.endswith('.c') and old['translationUnits'].get(name)==digest:
                temporary=(out/'prepared'/name).with_name(name+'.clone')
                subprocess.run(['cp','-pc',current/'prepared'/name,temporary],check=True)
                assert sha(temporary)==digest
                temporary.replace(out/'prepared'/name)
        # The successful receipt binds the exact root sources used from start
        # to finish; a concurrent source edit cannot silently gain a PASS.
        for name, digest in receipt['sourceSHA256'].items():
            assert sha(ROOT/name) == digest
        core.verify_files(investigation_path.parent, analysis)
        receipt.update(status='MATCHED_ORIGINAL_EXTENDED_HEADER_VECTOR_AND_ZERO_BRANCH_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'), preparedInstructions=new['reachableInstructions'],
            windows=len(windows), capturedBytes=total, selectedOriginalBytes=LENGTH,
            selectedOriginalInstructions=INSTRUCTIONS, replacedLiveCoverageStops=changed,
            onlyNewOperationRVAs=sorted((selected_rvas-STARTS)|UNKNOWN_CALLEES),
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
