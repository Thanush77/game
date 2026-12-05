#!/usr/bin/env python3
"""Admit the already qualified DIV ECX at the actual reached lookup address."""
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
START = 0x1303b04


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    parent, capture = BASE/'gta-conditional-unlock-code-v1', BASE/'gta-conditional-unlock-startup-v1'
    recipe, prior = read(parent/'receipt.json'), read(capture/'receipt.json')
    core.verify_files(parent, recipe)
    core.verify_files(capture, prior)
    assert prior['stage'] == 'complete' and prior['comparison']['all31871PriorAPIRecordsCompared']
    assert prior['result']['status'] == 9 and prior['result']['resumeAddress'] == '0x141303b04'
    old = read(parent/'prepared/manifest.json')
    assert sha(parent/'prepared/manifest.json') == recipe['manifestSHA256'] == prior['manifestSHA256']
    analysis_path = BASE/'hash-lookup-division-investigation-v1.json'
    analysis = read(analysis_path)
    assert analysis['captureReceiptSHA256'] == sha(capture/'receipt.json')
    assert analysis['manifestSHA256'] == sha(parent/'prepared/manifest.json')
    assert analysis['admissionMissing'] and analysis['hex'] == 'f7f1'
    qp = BASE/'unsigned-div32-qualified-v2/receipt.json'
    proof = read(qp)
    core.verify_files(qp.parent, proof)
    assert proof['status'] == 'DIV_ECX_EBP_INTEL_AND_REJECTED_FORMS_QUALIFIED_NOT_TITLE_INTEGRATION'
    assert proof['sourceSHA256']['Scripts/jsnow_unsigned_div32.py'] == sha(ROOT/'Scripts/jsnow_unsigned_div32.py')
    original = Path(prior['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == old['inputSHA256'] == analysis['originalSHA256']
    from jsnow_post_stop_requests import DECODER
    assert sha(DECODER) == old['decoderSHA256'] == analysis['decoderSHA256']
    assert old['operations'][str(START)] == analysis['preparedOperation']
    assert analysis['preparedOperation']['control'] == 'unsupported'
    names = ('Scripts/prepare_jsnow_hash_lookup_v2.py', 'Scripts/jsnow_unsigned_div32.py', 'Scripts/jsnow_packed_float_int.py',
        'Scripts/jsnow_packed_int_float.py', 'Scripts/jsnow_unpack_low.py', 'Scripts/jsnow_unpack_high.py',
        'Scripts/prepare_jsnow_stable_indexed_layout.py', 'Scripts/prepare_jsnow_compact_state.py',
        'Scripts/compare_jsnow_stable_indexed_progress.py', 'Scripts/check_jsnow_constructor_batch_model.py')
    report = dict(status='INCOMPLETE', previousPreparationReceiptSHA256=sha(parent/'receipt.json'),
        captureReceiptSHA256=sha(capture/'receipt.json'), investigationSHA256=sha(analysis_path),
        parentQualificationSHA256=sha(qp), sourceSHA256={n:sha(ROOT/n) for n in names},
        runtimeChanged=False, originalGamePatched=False, executionBoundsChanged=False,
        onlyNewEntryRootsAdded=[], executionWindowsChanged=False, liveByteGuardsRequired=True,
        instructionEmittersChanged=False, exactMutationWriterIdentified=False,
        gameFrameProduced=False, phoneUsed=False, actualNewContinuationExecuted=False)
    out.mkdir(exist_ok=False)
    for name in ('execution-windows.json','execution-entry-roots.json','options.json'):
        subprocess.run(['cp','-pc',parent/name,out/name], check=True)
    windows = read(out/'execution-windows.json')
    raw = bytes.fromhex(analysis['hex'])
    assert raw == b'\xf7\xf1'
    matches = [w for w in windows if w['rva'] <= START and START+2 <= w['rva']+len(bytes.fromhex(w['hex']))]
    assert len(matches) == 1
    w = matches[0]
    assert bytes.fromhex(w['hex'])[START-w['rva']:START-w['rva']+2] == raw
    options = read(out/'options.json')
    options['execution_windows'] = windows
    options['execution_window_byte_limit'] = sum(len(bytes.fromhex(w['hex'])) for w in windows)
    assert options['execution_window_byte_limit'] == old['executionWindowByteLimit']
    (out/'options.json').write_text(json.dumps(options, indent=2)+'\n')
    (out/'execution-windows.json').write_text(json.dumps(windows, indent=2)+'\n')
    try:
        compiler = BASE/'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
        sys.path.insert(0, str(compiler))
        import PreparePE
        import PrepareInstructions as pi
        from jsnow_unpack_low import install
        from jsnow_unpack_high import install as install_high
        from jsnow_packed_int_float import install as install_int_float
        from jsnow_packed_float_int import install as install_float_int
        install(pi)
        install_high(pi)
        install_int_float(pi, frozenset({0x140da65bf}))
        install_float_int(pi, frozenset(old['offlineCompilerExtension']['admittedAddresses']))
        from jsnow_unsigned_div32 import install as install_div32
        admitted = old['unsignedDiv32Extension']['admittedAddresses'] + [START+0x140000000]
        previous_special=install_div32(pi,admitted)
        assert PreparePE.special_instruction is previous_special
        PreparePE.special_instruction=pi.special_instruction
        fixed = set(map(int, read(BASE/'gta-constructor-lock-helper-code-v2/prepared/manifest.json')['operations']))
        old_groups = read(parent/'layout.json')['groups']
        state = {}
        def partition(body, operations, base, chunk_size=512):
            extra = sorted(set(operations)-fixed)
            added = sorted(set(operations)-set(map(int, old['operations'])))
            assert 0 < len(added) <= 256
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
            state.update(groups=groups, units=units, minimum=lo, maximum=hi, appendedCount=len(extra), added=added)
            return result, count
        PreparePE.partition_dispatch = partition
        PreparePE.translation_units = lambda *args, **kwargs:state['units'](*args, **kwargs)
        new = PreparePE.prepare(original, DECODER, out/'prepared', **read(out/'options.json'))
        new['operations'] = {str(k):v for k,v in new['operations'].items()}
        assert new['sourceSHA256'] == old['sourceSHA256'] and new['binaryAssets'] == old['binaryAssets']
        assert new['executionEntryRoots'] == old['executionEntryRoots']
        assert len(new['executionCodeWindows']) == len(old['executionCodeWindows'])
        semantic = lambda op:{k:v for k,v in op.items() if k != 'codeWindowSHA256'}
        changed = [int(at) for at,op in old['operations'].items() if semantic(new['operations'][at]) != semantic(op)]
        assert changed == [START]
        assert new['operations'][str(START)]['special'] == analysis['existingEmission']
        assert new['operations'][str(START)]['bytes'] == new['operations'][str(START)]['guardExpectedBytes'] == 'f7f1'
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
        new['unsignedDiv32Extension'] = dict(old['unsignedDiv32Extension'], admittedAddresses=admitted)
        new['nativeStateProjection'] = dict(old['nativeStateProjection'], parentReceiptSHA256=report['previousPreparationReceiptSHA256'], inheritedByteIdenticalFunctions=True)
        new['nativeDispatchLayout'] = dict(schema='jsnow.appended-reached-hash-lookup-layout/1',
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
        report.update(status='REACHED_HASH_LOOKUP_WITH_QUALIFIED_DIV32_ADMITTED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'), preparedInstructions=new['reachableInstructions'],
            windows=len(new['executionCodeWindows']), capturedBytes=new['executionWindowByteLimit'],
            replacedUnsupportedDispatchStops=changed, newOperationRVAs=state['added'],
            changedPriorGroups=changed_groups, unchangedPriorGroups=unchanged, newGroups=[len(old_groups)],
            newInstructionSemanticsAdded=False, newCodeWindowBytes=0,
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
