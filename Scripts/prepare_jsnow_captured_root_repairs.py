#!/usr/bin/env python3
"""Repair three captured instruction cuts and admit one matched CRT fragment.

Apply after the companion-constructor preparation with --parent. This is an
offline coverage repair: the existing captured byte union, supported semantics,
scalar bodies and group membership remain intact. It does not execute the game
or establish whole-graph Windows equivalence, the first scene or a playable bake.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK
from prepare_jsnow_constructor_batch_aligned import merge_windows
from prepare_jsnow_stable_indexed_layout import layout_functions

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
IMAGE_BASE = 0x140000000
ROOT_RVA, ROOT_SLOT = 0x19ae000, 0x1419bb948
FRAGMENT_BYTES = 3072
FRAGMENT_SHA256 = '49d7f4033faceb21c18a88e39350516fba0733a323591feaeec284d4352c2af9'
REPAIRS = ((0x1976fb4, '488b05fdbc2d01', 58, '488b05fdbc'),
           (0x197efb4, '488d0d29890200', 66, '488d0d2989'),
           (0x1987fb8, '33c9', 75, '33'))
PROFILE = dict(maximumWindows=512, maximumRoots=8192, maximumCapturedBytes=2097152,
               maximumStaticInstructions=131072, defaultLimitsUnchanged=True,
               runtimeLimitsChanged=False)


def base_folder(value):
    path = BASE/value if not value.is_absolute() and len(value.parts) == 1 else value
    path = path.resolve()
    path.relative_to(BASE)
    return path


def checked_window(view, address, count):
    window = view['window']
    assert view['requestAdmitted'] and window['readable']
    assert int(window['address'], 16) == address and window['bytes'] == count
    raw = bytes.fromhex(window['hex'])
    assert len(raw) == count
    return raw


def capture_evidence(folder):
    receipt = read(folder/'receipt.json')
    core.verify_files(folder, receipt)
    result = receipt['result']
    assert result == read(folder/'reentry.stdout')
    assert result['constructorIntakeCPUResultAndSnapshotUnchanged']
    assert result['constructorDependencyIntakeCPUResultAndSnapshotUnchanged']
    fragment = checked_window(result['constructorDependencyIntakeAtStop']['batches'][1]
                              ['constructorIntakeAtStop']['windows'][61],
                              IMAGE_BASE+ROOT_RVA, FRAGMENT_BYTES)
    assert hashlib.sha256(fragment).hexdigest() == FRAGMENT_SHA256
    pages = {}
    for rva, expected, index, _ in REPAIRS:
        address = (IMAGE_BASE+rva) & ~4095
        page = checked_window(result['constructorIntakeAtStop']['windows'][index], address, 4096)
        offset = IMAGE_BASE+rva-address
        assert page[offset:offset+len(bytes.fromhex(expected))].hex() == expected
        pages[rva] = page
    # The root remains tied to its original table slot, including captures
    # where only a 3072-byte code fragment (rather than a full page) exists.
    table_values = []
    views = list(result['constructorIntakeAtStop']['windows'])
    for batch in result['constructorDependencyIntakeAtStop']['batches']:
        views.extend(batch['constructorIntakeAtStop']['windows'])
    for view in views:
        window = view['window']
        if not view['requestAdmitted'] or not window['readable']:
            continue
        address = int(window['address'], 16)
        raw = bytes.fromhex(window['hex'])
        assert len(raw) == window['bytes']
        if address <= ROOT_SLOT and ROOT_SLOT+8 <= address+len(raw):
            table_values.append(struct.unpack_from('<Q', raw, ROOT_SLOT-address)[0])
    assert table_values and all(v == IMAGE_BASE+ROOT_RVA for v in table_values)
    return receipt, fragment, pages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parent', type=Path, required=True,
                        help='Prepared BASE folder, normally gta-companion-object-code-v1')
    parser.add_argument('--capture', type=Path, default=BASE/'gta-byte-flags-startup-v1')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    parent, capture_dir, out = map(base_folder, (args.parent, args.capture, args.output))
    assert parent != out and not out.exists()
    recipe = read(parent/'receipt.json')
    core.verify_files(parent, recipe)
    assert not recipe.get('failure') and recipe['status'].endswith('PREPARED_NOT_EXECUTED')
    old = read(parent/'prepared/manifest.json')
    assert sha(parent/'prepared/manifest.json') == recipe['manifestSHA256']
    assert old['constructorIntakeStaticProfile'] == PROFILE
    assert old['maximumStaticInstructions'] == 131072
    assert old['runtimeCodeGeneration'] is False and old['interpreterFallbackAvailable'] is False
    assert old['preparedInstructionGuardVersion'] == 2
    old_roots = read(parent/'execution-entry-roots.json')
    assert old['executionEntryRoots'] == old_roots
    assert len({x['rva'] for x in old_roots}) == len(old_roots) < 8192
    assert ROOT_RVA not in {x['rva'] for x in old_roots}
    assert str(ROOT_RVA) not in old['operations']
    for rva, _, _, truncated in REPAIRS:
        operation = old['operations'][str(rva)]
        assert operation.get('codeWindowBoundary') and operation['control'] == 'unsupported'
        assert operation['bytes'] == operation['guardExpectedBytes'] == truncated
        assert operation['length'] == len(bytes.fromhex(truncated))

    capture, fragment, pages = capture_evidence(capture_dir)
    assert capture['status'] == 'ORIGINAL_GTA_BYTE_FLAGS_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert capture['comparison']['all28121PriorAPIRecordsCompared']
    result = capture['result']
    assert result['status'] == 10 and result['stopTarget'] == result['resumeAddress'] == '0x140333e70'
    assert len(result['apiTrace']) == 28583 and all(c['handled'] for c in result['apiTrace'])
    tail_path = BASE/'byte-flags-api-tail-qualified-v1/receipt.json'
    tail = read(tail_path)
    core.verify_files(tail_path.parent, tail)
    assert tail['status'] == 'BYTE_FLAGS_NEXT_462_SUCCESSFUL_RECORDS_QUALIFIED_NOT_GAMEPLAY'
    assert tail['captureReceiptSHA256'] == sha(capture_dir/'receipt.json')
    captures = [dict(folder=str(capture_dir), receiptSHA256=sha(capture_dir/'receipt.json'))]
    for name in ('gta-object-clear-startup-v1', 'gta-six-record-startup-v1'):
        folder = BASE/name
        earlier, same_fragment, same_pages = capture_evidence(folder)
        assert earlier['gameSHA256'] == capture['gameSHA256'] == old['inputSHA256']
        assert same_fragment == fragment and same_pages == pages
        captures.append(dict(folder=str(folder), receiptSHA256=sha(folder/'receipt.json')))
    original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == old['inputSHA256']
    old_windows = read(parent/'execution-windows.json')
    sources = [(w['rva'], bytes.fromhex(w['hex'])) for w in old_windows]
    assert core.span_bytes(sources, ROOT_RVA, FRAGMENT_BYTES) == fragment
    for rva, expected, _, _ in REPAIRS:
        assert core.span_bytes(sources, rva, len(bytes.fromhex(expected))).hex() == expected
        # Every retained byte overlapping the checked page must agree. No
        # extra captured code is admitted by this repair.
        page_rva, page = rva & ~4095, pages[rva]
        for lo, raw in sources:
            first, last = max(lo, page_rva), min(lo+len(raw), page_rva+4096)
            if first < last:
                assert raw[first-lo:last-lo] == page[first-page_rva:last-page_rva]

    design_dir = BASE/'constructor-complete-profile-design-v1'
    design = read(design_dir/'design.json')
    capacity_path = BASE/'constructor-complete-profile-qualified-v1/receipt.json'
    capacity = read(capacity_path)
    core.verify_files(capacity_path.parent, capacity)
    assert capacity['status'] == 'ISOLATED_EXTENDED_CONSTRUCTOR_PROFILE_DEFAULTS_AND_OVER_65536_GUARDED_OPS_QUALIFIED_NOT_NATIVE_GAMEPLAY'
    assert capacity['designSHA256'] == sha(design_dir/'design.json')
    assert sha(ROOT/'jsnow/Compiler/PreparePE.py') == design['activeCompilerSHA256']
    for name, digest in design['artifacts'].items():
        assert sha(design_dir/name) == digest
    candidate = design_dir/'compiler-tree/jsnow/Compiler'
    assert old['sourceSHA256']['jsnow/Compiler/PreparePE.py'] == design['candidateSHA256']
    decoder = ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder) == old['decoderSHA256']
    out.mkdir(exist_ok=False)
    ledger = dict(schema='jsnow.matched-captured-root-window-repairs/1',
                  parentPreparationReceiptSHA256=sha(parent/'receipt.json'),
                  originalSHA256=sha(original), captures=captures,
                  wholePriorAPIPrefixQualificationSHA256=sha(tail_path),
                  root=dict(rva=ROOT_RVA, tableSlotAddress=hex(ROOT_SLOT), bytes=FRAGMENT_BYTES,
                            sha256=FRAGMENT_SHA256, matchedRootPrefixHex=fragment[:15].hex(),
                            captureLocation='constructorDependencyIntakeAtStop.batches[1].constructorIntakeAtStop.windows[61]'),
                  repairs=[dict(rva=rva, hex=expected, captureWindow=index,
                                previousTruncatedHex=truncated)
                           for rva, expected, index, truncated in REPAIRS],
                  priorWindows=[dict(rva=w['rva'], bytes=len(bytes.fromhex(w['hex'])),
                                     sha256=hashlib.sha256(bytes.fromhex(w['hex'])).hexdigest(),
                                     provenanceSHA256=w['provenanceSHA256']) for w in old_windows],
                  byteUnionUnchanged=True, noGapBytesInvented=True,
                  liveByteGuardsRequired=True, wholeInitializationNotEstablished=True)
    (out/'code-provenance.json').write_text(json.dumps(ledger, indent=2)+'\n')
    ledger_sha = sha(out/'code-provenance.json')
    # Preserve every unrelated preparation boundary. A global repack also
    # repairs other truncated operations, which is outside this narrow change.
    # Isolate each complete instruction in its own small window instead.
    windows = [dict(w, provenanceSHA256=ledger_sha) for w in old_windows]
    for rva, expected, _, _ in REPAIRS:
        end = rva+len(bytes.fromhex(expected))
        selected = [i for i,w in enumerate(windows)
                    if max(w['rva'],rva)<min(w['rva']+len(bytes.fromhex(w['hex'])),end)]
        assert len(selected)==2 and selected[1]==selected[0]+1
        left,right = (windows[i] for i in selected)
        left_raw,right_raw = bytes.fromhex(left['hex']),bytes.fromhex(right['hex'])
        assert left['rva']+len(left_raw)==right['rva']
        combined=left_raw+right_raw;first=left['rva'];last=first+len(combined)
        assert first<rva<right['rva']<end<last
        assert combined[rva-first:end-first].hex()==expected
        replacement=[dict(rva=lo,hex=combined[lo-first:hi-first].hex(),provenanceSHA256=ledger_sha)
                     for lo,hi in ((first,rva),(rva,end),(end,last)) if lo<hi]
        assert all(len(bytes.fromhex(w['hex']))<=4096 for w in replacement)
        windows[selected[0]:selected[-1]+1]=replacement
    merge_proof = core.validate_merge(sources, old['operations'], windows, ledger_sha)
    total = sum(len(bytes.fromhex(w['hex'])) for w in windows)
    assert total == sum(len(raw) for _, raw in sources)
    assert len(windows) <= 512 and total <= 2097152
    roots = old_roots+[dict(rva=ROOT_RVA, provenanceSHA256=ledger_sha)]
    options = dict(backend_imports=True, partial=True, maximum_instructions=131072,
                   large_image=True, entry_startup=True, constructor_intake_profile=True,
                   extended_constructor_intake_profile=True, execution_windows=windows,
                   execution_entry_roots=roots, execution_window_byte_limit=total)
    for name, value in (('execution-windows.json', windows), ('execution-entry-roots.json', roots),
                        ('options.json', options)):
        (out/name).write_text(json.dumps(value, indent=2)+'\n')
    names = ('Scripts/prepare_jsnow_captured_root_repairs.py',
             'Scripts/check_jsnow_constructor_batch_model.py',
             'Scripts/prepare_jsnow_constructor_batch_aligned.py',
             'Scripts/prepare_jsnow_stable_indexed_layout.py',
             'Scripts/prepare_jsnow_compact_state.py',
             'Scripts/compare_jsnow_stable_indexed_progress.py',
             'Scripts/jsnow_unpack_low.py', 'Scripts/jsnow_unpack_high.py')
    receipt = dict(status='INCOMPLETE', previousPreparationReceiptSHA256=sha(parent/'receipt.json'),
                   parentPreparationPath=str(parent), captureReceiptSHA256=sha(capture_dir/'receipt.json'),
                   codeProvenanceSHA256=ledger_sha, extendedProfileQualificationSHA256=sha(capacity_path),
                   sourceSHA256={name:sha(ROOT/name) for name in names}, mergeProof=merge_proof,
                   onlyNewEntryRootsAdded=[ROOT_RVA], activeCompilerChanged=False,
                   instructionEmittersChanged=False, offlineInstructionExtensionInherited=True,
                   runtimeChanged=False, executionBoundsChanged=False, originalGamePatched=False,
                   liveByteGuardsRequired=True, actualNewContinuationExecuted=False,
                   phoneUsed=False, gameFrameProduced=False)
    try:
        sys.path.insert(0, str(candidate))
        import PrepareInstructions
        import PreparePE
        assert Path(PreparePE.__file__).resolve() == (candidate/'PreparePE.py').resolve()
        from jsnow_unpack_low import install
        from jsnow_unpack_high import install as install_high
        install(PrepareInstructions)
        install_high(PrepareInstructions)
        prior_groups = read(parent/'layout.json')['groups']
        prior_members = [at for members in prior_groups for at in members]
        assert all(0 < len(members) <= 512 for members in prior_groups)
        assert len(prior_members) == len(set(prior_members))
        assert set(prior_members) == set(map(int, old['operations']))
        state = {}

        def partition(body, operations, base, chunk_size=512):
            addresses = sorted(set(operations)-set(map(int, old['operations'])))
            assert addresses and len(operations) <= 131072
            groups = prior_groups+[addresses[i:i+512] for i in range(0, len(addresses), 512)]
            partition_fn, units_fn, _ = layout_functions(groups)
            new_body, count = partition_fn(body, operations, base, chunk_size)
            state.update(groups=groups, units=units_fn)
            return new_body, count

        def units(*args, **kwargs):
            return state['units'](*args, **kwargs)

        PreparePE.partition_dispatch, PreparePE.translation_units = partition, units
        new = PreparePE.prepare(original, decoder, out/'prepared', **options)
        new['operations'] = {str(k):v for k, v in new['operations'].items()}
        assert new['sourceSHA256'] == old['sourceSHA256'] and new['binaryAssets'] == old['binaryAssets']
        assert new['constructorIntakeStaticProfile'] == PROFILE
        semantic = lambda op:{k:v for k, v in op.items() if k != 'codeWindowSHA256'}
        changed = [at for at, op in old['operations'].items()
                   if semantic(new['operations'][at]) != semantic(op)]
        assert set(changed) == {str(rva) for rva, _, _, _ in REPAIRS}
        for rva, expected, _, _ in REPAIRS:
            operation = new['operations'][str(rva)]
            assert operation['bytes'] == operation['guardExpectedBytes'] == expected
            assert operation['length'] == len(bytes.fromhex(expected))
            assert operation.get('control') != 'unsupported'
        root_operation = new['operations'][str(ROOT_RVA)]
        assert root_operation['bytes'] == root_operation['guardExpectedBytes']
        assert fragment[:15].hex().startswith(root_operation['bytes'])
        assert root_operation.get('control') != 'unsupported'
        for at in set(new['operations'])-set(old['operations']):
            operation = new['operations'][at]
            assert operation.get('control') == 'unsupported' or operation.get('guardExpectedBytes') == operation['bytes']

        # Preserve original compact specializations and every full-state body
        # introduced by subsequent preparations, including the companion.
        projection = read(BASE/'gta-indexed-vtable-code-v2/receipt.json')
        raw_parent = Path(projection['projectionParentPath'])
        raw_functions = core.functions((raw_parent/'prepared/PreparedProgram.c').read_text())
        inherited = {value['function'] for value in projection['projectionFunctions']}
        old_functions = core.functions((parent/'prepared/PreparedProgram.c').read_text())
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
            left = parent/'prepared'/f'PreparedGroup-{group}.c'
            right = out/'prepared'/f'PreparedGroup-{group}.c'
            if sha(left) == sha(right):
                unchanged_groups.append(group)
            else:
                previous, current = sections(left.read_text()), sections(right.read_text())
                assert set(previous) == set(current) == set(prior_groups[group])
                assert {at for at in previous if previous[at] != current[at]} <= set(map(int, changed))
                changed_groups.append(group)
        owners = {at:group for group, members in enumerate(prior_groups) for at in members}
        assert set(changed_groups) == {owners[int(at)] for at in changed}
        (out/'layout.json').write_text(json.dumps(dict(schema='jsnow.stable-prepared-layout/1',
                                                     groups=state['groups']), indent=2)+'\n')
        new['offlineCompilerExtension'] = old['offlineCompilerExtension']
        new['nativeStateProjection'] = dict(old['nativeStateProjection'],
            parentReceiptSHA256=receipt['previousPreparationReceiptSHA256'],
            inheritedByteIdenticalFunctions=True, newFunctionBodiesUseOriginalFullStateCopy=sorted(full))
        new['nativeDispatchLayout'] = dict(schema='jsnow.appended-captured-root-repairs-layout/1',
            layoutSHA256=sha(out/'layout.json'), basePreparationReceiptSHA256=receipt['previousPreparationReceiptSHA256'],
            oldGroupMembershipUnchanged=True, oldGroupsByteIdentical=False,
            unchangedPriorGroups=unchanged_groups, changedPriorGroups=changed_groups,
            newGroups=list(range(len(prior_groups), len(state['groups']))))
        new['capturedRootWindowRepairEvidence'] = dict(provenanceSHA256=ledger_sha,
            repairedBoundaryRVAs=[rva for rva, _, _, _ in REPAIRS], newRootRVA=ROOT_RVA,
            byteUnionUnchanged=True, nativeExecutionLimitsChanged=False)
        new['generatedSourceSHA256'] = sha(out/'prepared/PreparedProgram.c')
        new['translationUnits'] = {name:sha(out/'prepared'/name) for name in new['translationUnits']}
        (out/'prepared/manifest.json').write_text(json.dumps(new, indent=2)+'\n')
        for name, digest in new['binaryAssets'].items():
            destination = out/'prepared'/name
            assert sha(destination) == digest
            temporary = destination.with_name(destination.name+'.clone')
            subprocess.run(['cp', '-c', parent/'prepared'/name, temporary], check=True)
            temporary.replace(destination)
        receipt.update(status='MATCHED_CAPTURED_ROOT_AND_THREE_WINDOW_REPAIRS_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'), preparedInstructions=new['reachableInstructions'],
            windows=len(windows), capturedBytes=total, replacedLiveCoverageStops=changed,
            onlyNewOperationRVAs=sorted(set(map(int, new['operations']))-set(map(int, old['operations']))),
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
