#!/usr/bin/env python3
"""Prepare only the paired captured original 108-byte array reset routine."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK
from prepare_jsnow_stable_indexed_layout import layout_functions

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
START = 0x746c34


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    parent, capture = BASE/'gta-object16-code-v1', BASE/'gta-object16-startup-v2'
    recipe, prior = read(parent/'receipt.json'), read(capture/'receipt.json')
    core.verify_files(parent, recipe)
    core.verify_files(capture, prior)
    assert prior['stage'] == 'complete' and prior['comparison']['all32506PriorAPIRecordsCompared']
    assert prior['result']['status'] == 10 and prior['result']['resumeAddress'] == '0x140746c34'
    old = read(parent/'prepared/manifest.json')
    assert sha(parent/'prepared/manifest.json') == recipe['manifestSHA256'] == prior['manifestSHA256']
    analysis_path = BASE/'pointer-array-reset-investigation-v1.json'
    analysis = read(analysis_path)
    core.verify_files(BASE, analysis)
    for name,digest in analysis['evidenceSHA256'].items():
        assert sha(ROOT/name)==digest
    assert analysis['status']=='INCOMPLETE_SOURCE_SCOPED_ARRAY_RESET_FORENSICS_FULL_API_TRACE_UNQUALIFIED_NOT_GAMEPLAY'
    assert not analysis['unknownInstructions'] and not analysis['newBodyExecuted']
    assert analysis['captureReceiptSHA256'] == sha(BASE/'gta-object16-startup-v1/receipt.json')
    assert analysis['fullAPITraceQualified'] is False
    # Incomplete v1 is forensic byte/state evidence only. This new preparation
    # requires the separately completed v2 capture and full new API-tail audit.
    from jsnow_post_stop_requests import _paired_spans, _captured
    paired = _paired_spans(prior['result'])
    paired += _paired_spans(dict(responses=[json.loads(line) for line in (capture/'post-stop-responses.jsonl').read_text().splitlines()]))
    assert _captured(paired, START+0x140000000,108).hex() == analysis['hex']
    for item in analysis['currentPairedGlobals']:
        assert _captured(paired,int(item['address'],16),item['bytes']).hex()==item['hex']
    for item in analysis['existingGuardedHelperClosure']:
        op=item['operation']
        assert _captured(paired,item['rva']+0x140000000,op['length']).hex()==op['guardExpectedBytes']
    assert analysis['preparationReceiptSHA256'] == sha(parent/'receipt.json')
    assert analysis['boundedOfflinePreparationPermittedOnlyWithConstantExpectedBytes']
    qp = BASE/'object16-qualified-v1/receipt.json'
    proof = read(qp)
    core.verify_files(qp.parent, proof)
    assert proof['preparationReceiptSHA256'] == sha(parent/'receipt.json')
    assert proof['status']=='CURRENT_OBJECT16_INITIALIZER_INTEL_STATE_ROUTING_AND_ARM64_QUALIFIED_NOT_GAMEPLAY'
    tail_path=BASE/'object16-api-tail-qualified-v1.json'
    tail=read(tail_path);core.verify_files(BASE,tail)
    for name,digest in tail['evidenceSHA256'].items():assert sha(ROOT/name)==digest
    assert tail['status']=='OBJECT16_FULL_NEW_API_TAIL_CONTRACTS_AUDITED_NOT_GAMEPLAY'
    assert tail['captureReceiptSHA256']==sha(capture/'receipt.json') and tail['records']==len(prior['result']['apiTrace'])-32506
    original = Path(prior['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == old['inputSHA256'] == analysis['originalSHA256']
    from jsnow_post_stop_requests import DECODER
    assert sha(DECODER) == old['decoderSHA256'] == analysis['decoderSHA256']
    selected = {i['rva'] for i in analysis['instructions']}
    assert len(selected) == 28 and selected & set(map(int, old['operations'])) == {START}
    names = ('Scripts/prepare_jsnow_pointer_array_reset.py', 'Scripts/jsnow_unsigned_div32.py', 'Scripts/jsnow_packed_float_int.py',
        'Scripts/jsnow_packed_int_float.py', 'Scripts/jsnow_unpack_low.py', 'Scripts/jsnow_unpack_high.py',
        'Scripts/prepare_jsnow_stable_indexed_layout.py', 'Scripts/prepare_jsnow_compact_state.py',
        'Scripts/compare_jsnow_stable_indexed_progress.py', 'Scripts/check_jsnow_constructor_batch_model.py',
        'jsnow/Compiler/PartitionPrepared.py', 'jsnow/Compiler/PreparedUnits.py')
    report = dict(status='INCOMPLETE', previousPreparationReceiptSHA256=sha(parent/'receipt.json'),
        captureReceiptSHA256=sha(capture/'receipt.json'), investigationSHA256=sha(analysis_path),
        parentQualificationSHA256=sha(qp), previousTailQualificationSHA256=sha(tail_path), sourceSHA256={n:sha(ROOT/n) for n in names},
        runtimeChanged=False, originalGamePatched=False, executionBoundsChanged=False,
        onlyNewEntryRootsAdded=[], executionWindowsChanged=True, liveByteGuardsRequired=True,
        sourceForensicCaptureIncomplete=True, completeReplayAndFullNewAPITailRequired=True,
        allNonzeroArrayAndAllocatorPathsQualified=False,
        instructionEmittersChanged=False, exactMutationWriterIdentified=False,
        gameFrameProduced=False, phoneUsed=False, actualNewContinuationExecuted=False)
    out.mkdir(exist_ok=False)
    (out/'preparer-source.py').write_bytes(Path(__file__).read_bytes())
    for name in ('execution-windows.json','execution-entry-roots.json','options.json'):
        subprocess.run(['cp','-pc',parent/name,out/name], check=True)
    windows = read(out/'execution-windows.json')
    raw = bytes.fromhex(analysis['hex'])
    assert len(raw) == 108 and not any(w['rva'] < START+108 and START < w['rva']+len(bytes.fromhex(w['hex'])) for w in windows)
    windows.append(dict(rva=START, hex=raw.hex(), provenanceSHA256=sha(analysis_path)))
    options = read(out/'options.json')
    options['execution_windows'] = windows
    options['execution_window_byte_limit'] = sum(len(bytes.fromhex(w['hex'])) for w in windows)
    assert options['execution_window_byte_limit'] == old['executionWindowByteLimit']+108
    (out/'options.json').write_text(json.dumps(options, indent=2)+'\n')
    (out/'execution-windows.json').write_text(json.dumps(windows, indent=2)+'\n')
    try:
        compiler = BASE/'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
        sys.path.insert(0, str(compiler))
        import PreparePE
        import PrepareInstructions as pi
        assert sha(compiler/'PreparePE.py') == old['sourceSHA256']['jsnow/Compiler/PreparePE.py']
        for name in ('jsnow/Compiler/PartitionPrepared.py','jsnow/Compiler/PreparedUnits.py'):
            assert sha(ROOT/name) == old['sourceSHA256'][name]
        from jsnow_unpack_low import install
        from jsnow_unpack_high import install as install_high
        from jsnow_packed_int_float import install as install_int_float
        from jsnow_packed_float_int import install as install_float_int
        install(pi)
        install_high(pi)
        install_int_float(pi, frozenset({0x140da65bf}))
        install_float_int(pi, frozenset(old['offlineCompilerExtension']['admittedAddresses']))
        from jsnow_unsigned_div32 import install as install_div32
        previous_special=install_div32(pi,old['unsignedDiv32Extension']['admittedAddresses'])
        assert PreparePE.special_instruction is previous_special
        PreparePE.special_instruction=pi.special_instruction
        fixed = set(map(int, read(BASE/'gta-constructor-lock-helper-code-v2/prepared/manifest.json')['operations']))
        old_groups = read(parent/'layout.json')['groups']
        state = {}
        def partition(body, operations, base, chunk_size=512):
            extra = sorted(set(operations)-fixed)
            added = sorted(set(operations)-set(map(int, old['operations'])))
            assert set(added) == selected-{START} and len(added) == 27
            groups = old_groups+[added]
            p, units, _ = layout_functions(groups)
            result, count = p(body, operations, base, chunk_size)
            lo, hi = min(extra)+base, max(extra)+base
            key = '        switch(jn_prepared_target_groups[low]) {'
            replacement = (f'        size_t group;\n        if(cpu->ip>UINT64_C({hi}))group=(low-{len(extra)})/512;\n'
                f'        else if(cpu->ip<UINT64_C({lo}))group=low/512;\n'
                '        else group=jn_prepared_target_groups[low];\n        switch(group) {')
            assert result.count(key) == 1
            index = result.index(key)
            result[index:index+1] = replacement.splitlines()
            owners = {a:g for g, values in enumerate(groups) for a in values}
            for index, address in enumerate(sorted(operations)):
                assert ((index-len(extra))//512 if address+base>hi else index//512 if address+base<lo else owners[address]) == owners[address]
            state.update(groups=groups, units=units, minimum=lo, maximum=hi, appendedCount=len(extra))
            return result, count
        PreparePE.partition_dispatch = partition
        PreparePE.translation_units = lambda *args, **kwargs:state['units'](*args, **kwargs)
        new = PreparePE.prepare(original, DECODER, out/'prepared', **read(out/'options.json'))
        new['operations'] = {str(k):v for k,v in new['operations'].items()}
        assert new['sourceSHA256'] == old['sourceSHA256'] and new['binaryAssets'] == old['binaryAssets']
        assert new['executionEntryRoots'] == old['executionEntryRoots']
        assert len(new['executionCodeWindows']) == len(old['executionCodeWindows'])+1
        semantic = lambda op:{k:v for k,v in op.items() if k != 'codeWindowSHA256'}
        changed = [int(at) for at,op in old['operations'].items() if semantic(new['operations'][at]) != semantic(op)]
        assert changed == [START]
        for item in analysis['instructions']:
            op = new['operations'][str(item['rva'])]
            assert op['bytes'] == op['guardExpectedBytes'] == item['hex'] and op.get('control') != 'unsupported'
        projection = read(BASE/'gta-indexed-vtable-code-v2/receipt.json')
        baseline = core.functions((Path(projection['projectionParentPath'])/'prepared/PreparedProgram.c').read_text())
        previous = core.functions((parent/'prepared/PreparedProgram.c').read_text())
        inherited = {v['function'] for v in projection['projectionFunctions']}
        seen = set()
        def preserve(match):
            name = match[1]
            if name in previous:
                if match[0] != previous[name]:
                    assert name in inherited and match[0] == baseline[name]
                seen.add(name)
                return previous[name]
            return match[0]
        for path in [out/'prepared/PreparedProgram.c', *(out/'prepared').glob('PreparedGroup-*.c')]:
            path.write_text(BLOCK.sub(preserve, path.read_text()))
        assert seen == set(previous)
        unchanged, changed_groups = [], []
        for group in range(len(old_groups)):
            a,b = parent/'prepared'/f'PreparedGroup-{group}.c', out/'prepared'/f'PreparedGroup-{group}.c'
            if sha(a) == sha(b):
                unchanged.append(group)
            else:
                left,right = sections(a.read_text()), sections(b.read_text())
                assert set(left) == set(right) == set(old_groups[group])
                assert {at for at in left if left[at] != right[at]} == {START}
                changed_groups.append(group)
        assert len(changed_groups) == 1 and START in old_groups[changed_groups[0]]
        (out/'layout.json').write_text(json.dumps(dict(schema='jsnow.stable-prepared-layout/1', groups=state['groups']), indent=2)+'\n')
        new['offlineCompilerExtension'] = old['offlineCompilerExtension']
        new['unsignedDiv32Extension'] = old['unsignedDiv32Extension']
        new['nativeStateProjection'] = dict(old['nativeStateProjection'], parentReceiptSHA256=report['previousPreparationReceiptSHA256'], inheritedByteIdenticalFunctions=True)
        new['nativeDispatchLayout'] = dict(schema='jsnow.appended-current-pointer-array-reset-layout/1',
            layoutSHA256=sha(out/'layout.json'), basePreparationReceiptSHA256=report['previousPreparationReceiptSHA256'],
            oldGroupMembershipUnchanged=True, unchangedPriorGroups=unchanged, changedPriorGroups=changed_groups,
            newGroups=[len(old_groups)], outsideAppendedRangeFastPath={k:state[k] for k in ('minimum','maximum','appendedCount')})
        new['generatedSourceSHA256'] = sha(out/'prepared/PreparedProgram.c')
        new['translationUnits'] = {n:sha(out/'prepared'/n) for n in new['translationUnits']}
        (out/'prepared/manifest.json').write_text(json.dumps(new, indent=2)+'\n')
        for name,digest in {**new['binaryAssets'], **{n:d for n,d in new['translationUnits'].items() if old['translationUnits'].get(n) == d}}.items():
            destination = out/'prepared'/name
            assert sha(destination) == digest
            temp = destination.with_name(destination.name+'.clone')
            subprocess.run(['cp','-pc',parent/'prepared'/name,temp], check=True)
            temp.replace(destination)
        assert all(sha(ROOT/n) == digest for n,digest in report['sourceSHA256'].items())
        report.update(status='MATCHED_CURRENT_POINTER_ARRAY_RESET_WITH_EXISTING_EMITTERS_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'), preparedInstructions=new['reachableInstructions'],
            windows=len(new['executionCodeWindows']), capturedBytes=new['executionWindowByteLimit'],
            replacedLiveChangedCodeStops=changed, newOperationRVAs=sorted(selected-{START}),
            changedPriorGroups=changed_groups, unchangedPriorGroups=unchanged, newGroups=[len(old_groups)],
            selectedOriginalInstructions=28, selectedCurrentBytes=108,
            actualExistingBackendUnchanged=True, fixtureModelsUsedInGame=False)
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        report['artifactSHA256'] = {str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('status','preparedInstructions','windows','capturedBytes','changedPriorGroups')}))


if __name__ == '__main__':
    main()
