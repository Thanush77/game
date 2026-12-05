#!/usr/bin/env python3
"""Re-window a guarded live-table batch around complete captured instructions.

All bytes originate in preserved prior windows or checked post-stop captures.
This is partial offline preparation, never a patched game or native game run.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from compare_jsnow_constructor_dependencies import ROOT, BASE, compare, load_dependencies, read, sha
from prepare_jsnow_compact_state import BLOCK
from jsnow_btr_provenance import verify


def merge_windows(sources, old_operations, provenance):
    merged = []
    for start, data in sorted(sources, key=lambda x: (x[0], len(x[1]))):
        assert data
        if not merged or start > merged[-1][0] + len(merged[-1][1]):
            merged.append((start, bytearray(data)))
            continue
        lo, raw = merged[-1]
        offset = start - lo
        count = min(len(data), len(raw) - offset)
        assert raw[offset:offset + count] == data[:count], 'Conflicting captured code: ' + hex(start)
        if offset + len(data) > len(raw):
            raw.extend(data[len(raw) - offset:])
    protected = sorted((int(address), int(address) + op['length']) for address, op in old_operations.items())
    result = []
    for start, raw in merged:
        offset = 0
        while offset < len(raw):
            end = start + min(offset + 4096, len(raw))
            # Moving a cut backward for one old span can place it inside
            # another overlapping interpretation. Reach a fixed point before
            # emitting a window; never split either earlier guard.
            while True:
                crossing = [lo for lo, hi in protected if lo < end < hi]
                if not crossing:
                    break
                end = min(crossing)
            assert start + offset < end <= start + offset + 4096
            data = bytes(raw[offset:end - start])
            result.append(dict(rva=start + offset, hex=data.hex(), provenanceSHA256=provenance))
            offset += len(data)
    assert len(result) <= 512
    assert sum(len(bytes.fromhex(w['hex'])) for w in result) <= 2097152
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--entries', type=int, default=128)
    args = parser.parse_args()
    assert 4 <= args.entries <= 128, 'Keep the first actual batch bounded to 128 table entries'
    evidence = load_dependencies()
    path = BASE / 'gta-constructor-dependencies-startup-v1/receipt.json'
    capture = read(path)
    verify(path.parent, capture)
    assert capture['status'] == 'ORIGINAL_GTA_CONSTRUCTOR_DEPENDENCIES_CAPTURED_SAME_EXECUTION_BOUNDARY_NOT_GAMEPLAY'
    assert capture['result'] == read(path.parent / 'reentry.stdout')
    assert compare(evidence, capture, (path.parent / 'OwnedStartupConsumer.c').read_text()) == capture['comparison']
    design_folder = BASE / 'constructor-static-profile-design-v1'
    design = read(design_folder / 'design.json')
    qualified_path = BASE / 'constructor-static-profile-qualified-v1/receipt.json'
    qualified = read(qualified_path)
    verify(qualified_path.parent, qualified)
    verify(design_folder, design)
    assert qualified['status'] == 'ISOLATED_CONSTRUCTOR_STATIC_PROFILE_DEFAULT_GRAPH_AND_8192_GUARDED_OWNED_ROOTS_QUALIFIED_NOT_NATIVE_GAMEPLAY'
    assert qualified['designSHA256'] == sha(design_folder / 'design.json')
    assert len(qualified['controls']) == 15 and qualified['allOwned8192MovAndReturnPairsByteGuarded']
    for name, digest in design['artifactSHA256'].items():
        assert sha(design_folder / name) == digest
    assert sha(ROOT / 'jsnow/Compiler/PreparePE.py') == design['activeSourceSHA256']
    candidate = design_folder / 'compiler-tree'
    parent = BASE / 'gta-stream-vtable-code-v1'
    recipe, old = read(parent / 'receipt.json'), read(parent / 'prepared/manifest.json')
    verify(parent, recipe)
    assert capture['preparedReceiptSHA256'] == sha(parent / 'receipt.json')
    original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(original) == old['inputSHA256'] and sha(decoder) == old['decoderSHA256']
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(exist_ok=False)
    # The active original parser supplies exact executable section boundaries.
    # It is data inspection only, not the candidate validation profile.
    sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
    from PreparePE import PE
    pe = PE(original.read_bytes(), backend_imports=True, large_image=True, allow_exports=False)
    sources, ledger = [], []
    for window in read(parent / 'execution-windows.json'):
        raw = bytes.fromhex(window['hex'])
        sources.append((window['rva'], raw))
        ledger.append(dict(kind='preserved-prepared-window', rva=window['rva'], bytes=len(raw),
            sha256=hashlib.sha256(raw).hexdigest(), priorProvenanceSHA256=window['provenanceSHA256'],
            preparationReceiptSHA256=sha(parent / 'receipt.json')))
    captured = list(capture['result']['constructorIntakeAtStop']['windows'])
    for batch in capture['result']['constructorDependencyIntakeAtStop']['batches']:
        captured.extend(batch['constructorIntakeAtStop']['windows'])
    for view in captured:
        window = view['window']
        if not view['requestAdmitted'] or not window['readable']:
            continue
        address, data = int(window['address'], 16), bytes.fromhex(window['hex'])
        assert len(data) == window['bytes']
        # Table/data sections are evidence, never executable windows. Only
        # original readable+executable section intersections may supply code.
        for section in pe.sections:
            if section['permissions'] & 5 != 5:
                continue
            lo, hi = max(address, pe.base + section['rva']), min(address + len(data), pe.base + section['rva'] + section['size'])
            if lo >= hi:
                continue
            part, rva = data[lo - address:hi - address], lo - pe.base
            pe.read(rva, len(part), 5)
            sources.append((rva, part))
            ledger.append(dict(kind='current-checked-live-image-read', rva=rva, bytes=len(part),
                sha256=hashlib.sha256(part).hexdigest(), captureReceiptSHA256=sha(path),
                originalReadAddress=window['address'], originalReadBytes=window['bytes']))
    ledger_record = dict(schema='jsnow.live-constructor-code-provenance/1',
        captureReceiptSHA256=sha(path), originalInputSHA256=sha(original), spans=ledger,
        originalEncryptedCodeSubstituted=False, overlappingSourcesMustAgree=True)
    ledger_path = out / 'code-provenance.json'
    ledger_path.write_text(json.dumps(ledger_record, indent=2) + '\n')
    alignment_path = BASE / 'constructor-window-alignment-v1.json'
    alignment = read(alignment_path)
    verify(BASE, alignment)
    assert alignment['status'] == 'CONTIGUOUS_LIVE_INSTRUCTION_EXTENTS_PLANNED_FOR_SAFE_REWINDOWING_NOT_EXECUTED'
    assert alignment['preparationReceiptSHA256'] == sha(BASE / 'gta-constructor-batch-code-v2/receipt.json')
    assert alignment['captureReceiptSHA256'] == sha(path)
    protected = {address: {'length': op['length']} for address, op in old['operations'].items()}
    for address, length in alignment['protectedInstructionExtents'].items():
        assert 1 <= length <= 15
        if address in protected:
            assert protected[address]['length'] <= length
        protected[address] = {'length': length}
    windows = merge_windows(sources, protected, sha(ledger_path))
    inspection = read(BASE / 'constructor-bulk-intake-investigation-v1.json')
    table = inspection['prefixInvestigation']['constructorPrefixes'][:args.entries]
    roots = read(parent / 'execution-entry-roots.json')
    original_roots = list(roots)
    admitted = {root['rva'] for root in roots}
    added = []
    for index, row in enumerate(table):
        assert row['tableIndex'] == index
        target = int(row['entry'], 16) - pe.base
        assert any(w['rva'] <= target < w['rva'] + len(bytes.fromhex(w['hex'])) for w in windows)
        if target not in admitted:
            root = dict(rva=target, provenanceSHA256=sha(BASE / 'constructor-bulk-intake-investigation-v1.json'))
            roots.append(root); added.append(root); admitted.add(target)
    total = sum(len(bytes.fromhex(w['hex'])) for w in windows)
    (out / 'execution-windows.json').write_text(json.dumps(windows, indent=2) + '\n')
    (out / 'execution-entry-roots.json').write_text(json.dumps(roots, indent=2) + '\n')
    options = dict(backend_imports=True, partial=True, maximum_instructions=65536, large_image=True,
        entry_startup=True, constructor_intake_profile=True, execution_windows=windows,
        execution_entry_roots=roots, execution_window_byte_limit=total)
    options_path = out / 'options.json'
    options_path.write_text(json.dumps(options, indent=2) + '\n')
    record = dict(status='INCOMPLETE', previousPreparationReceiptSHA256=sha(parent / 'receipt.json'),
        captureReceiptSHA256=sha(path), candidateQualificationSHA256=sha(qualified_path),
        candidateDesignSHA256=sha(design_folder / 'design.json'), codeProvenanceSHA256=sha(ledger_path),
        instructionWindowAlignmentSHA256=sha(alignment_path),
        activeCompilerChanged=False, candidateCompilerValidationProfileChanged=True,
        decoderAndInstructionEmittersUnchanged=True, runtimeChanged=False,
        originalGamePatched=False, guestStateInjected=False, liveByteGuardsRequired=True,
        nativeExecutionBoundsChanged=False, staticInstructionCeilingUnchanged=65536,
        selectedOriginalTableEntries=args.entries, originalTableTargetCount=8061,
        priorEntryRoots=original_roots, onlyNewEntryRootsAdded=added,
        windows=len(windows), capturedBytes=total, actualNewContinuationExecuted=False,
        startupComplete=False, graphicsInitialized=False, gameFrameProduced=False,
        gameplayQualified=False, phoneUsed=False, fps120Qualified=False,
        phone10PercentQualified=False, fiveHourHeatQualified=False,
        sourceSHA256={name: sha(ROOT / name) for name in (
            'Scripts/prepare_jsnow_constructor_batch_aligned.py', 'jsnow/Compiler/PreparePE.py',
            'Scripts/compare_jsnow_constructor_dependencies.py', 'Scripts/jsnow_btr_provenance.py')})
    try:
        program = ('import json,sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);'
            'from PreparePE import prepare;prepare(Path(sys.argv[2]),Path(sys.argv[3]),Path(sys.argv[4]),'
            '**json.loads(Path(sys.argv[5]).read_bytes()))')
        command = [sys.executable, '-c', program, str(candidate / 'jsnow/Compiler'), str(original),
            str(decoder), str(out / 'prepared'), str(options_path)]
        record['command'] = command
        with (out / 'prepare.stdout').open('w') as so, (out / 'prepare.stderr').open('w') as se:
            subprocess.run(command, stdout=so, stderr=se, check=True, timeout=300)
        new = read(out / 'prepared/manifest.json')
        assert new['binaryAssets'] == old['binaryAssets']
        differences = {name for name, digest in old['sourceSHA256'].items() if new['sourceSHA256'][name] != digest}
        assert differences == {'jsnow/Compiler/PreparePE.py'}
        assert new['sourceSHA256']['jsnow/Compiler/PreparePE.py'] == design['candidateSHA256']
        assert new['preparedInstructionGuardVersion'] == 2 and not new['runtimeCodeGeneration']
        assert not new['interpreterFallbackAvailable'] and new['maximumStaticInstructions'] == 65536
        checked_guards = 0
        for address, op in new['operations'].items():
            if 'guardExpectedBytes' not in op:
                continue
            rva, expected = int(address), bytes.fromhex(op['guardExpectedBytes'])
            covering = [w for w in windows if w['rva'] <= rva and rva + len(expected) <=
                        w['rva'] + len(bytes.fromhex(w['hex']))]
            if covering:
                assert len(covering) == 1
                window = covering[0]
                actual = bytes.fromhex(window['hex'])[rva - window['rva']:rva - window['rva'] + len(expected)]
                assert actual == expected and len(expected) == op['length'], address
                assert op.get('codeWindowSHA256') == hashlib.sha256(bytes.fromhex(window['hex'])).hexdigest(), address
                checked_guards += 1
            else:
                assert 'codeWindowSHA256' not in op, 'Captured guard lacks complete window: ' + address
                assert pe.read(rva, len(expected), 5) == expected and len(expected) == op['length'], address
        supported, formerly_stopped, hash_changes, made_explicit = 0, [], [], []
        for address, op in old['operations'].items():
            current = new['operations'][address]
            if op.get('control') == 'unsupported':
                old_semantic = {k: v for k, v in op.items() if k != 'codeWindowSHA256'}
                new_semantic = {k: v for k, v in current.items() if k != 'codeWindowSHA256'}
                if new_semantic != old_semantic:
                    assert op.get('codeWindowRequired') or op.get('codeWindowBoundary'), address
                    assert 'guardExpectedBytes' in current and 'codeWindowSHA256' in current, address
                    if op.get('codeWindowBoundary'):
                        assert bytes.fromhex(current['guardExpectedBytes']).startswith(bytes.fromhex(op['guardExpectedBytes'])), address
                    formerly_stopped.append(address)
                continue
            if 'guardExpectedBytes' not in op and 'guardExpectedBytes' in current:
                assert current['guardExpectedBytes'] == current['bytes'] == op['bytes'], address
                assert pe.read(int(address), op['length'], 5).hex() == current['guardExpectedBytes'], address
                assert 'codeWindowSHA256' in current, address
                made_explicit.append(address)
            else:
                assert current.get('guardExpectedBytes') == op.get('guardExpectedBytes'), address
            assert {k: v for k, v in op.items() if k not in ('codeWindowSHA256', 'guardExpectedBytes')} == {
                k: v for k, v in current.items() if k not in ('codeWindowSHA256', 'guardExpectedBytes')}, address
            supported += 1
            if current != op and address not in made_explicit:
                hash_changes.append(address)
        raw_parent = Path(recipe['projectionParentPath'])
        raw_functions = {m[1]: m[0] for m in BLOCK.finditer((raw_parent / 'prepared/PreparedProgram.c').read_text())}
        previous = {m[1]: m[0] for m in BLOCK.finditer((parent / 'prepared/PreparedProgram.c').read_text())}
        inherited = {v['function'] for v in recipe['projectionFunctions']}
        seen, full = set(), set()

        def inherit(match):
            if match[1] in inherited:
                assert match[0] == raw_functions[match[1]]
                seen.add(match[1])
                return previous[match[1]]
            full.add(match[1])
            return match[0]

        for source in [out / 'prepared/PreparedProgram.c', *(out / 'prepared').glob('PreparedGroup-*.c')]:
            source.write_text(BLOCK.sub(inherit, source.read_text()))
        assert seen == inherited and len(seen) == 2825
        current_functions = {m[1]: m[0] for m in BLOCK.finditer((out / 'prepared/PreparedProgram.c').read_text())}
        assert all(current_functions[name] == body for name, body in previous.items()), 'Earlier scalar body changed'
        new['nativeStateProjection'] = {**old['nativeStateProjection'],
            'parentReceiptSHA256': sha(parent / 'receipt.json'), 'inheritedByteIdenticalFunctions': True,
            'newFunctionBodiesUseOriginalFullStateCopy': sorted(full)}
        new['generatedSourceSHA256'] = sha(out / 'prepared/PreparedProgram.c')
        for name in new['translationUnits']:
            new['translationUnits'][name] = sha(out / 'prepared' / name)
        (out / 'prepared/manifest.json').write_text(json.dumps(new, indent=2) + '\n')
        for name in new['binaryAssets']:
            source, target = parent / 'prepared' / name, out / 'prepared' / name
            assert sha(source) == sha(target)
            temp = target.with_name(target.name + '.clone')
            subprocess.run(['cp', '-c', source, temp], check=True)
            assert sha(temp) == sha(target)
            temp.replace(target)
        record.update(status='ORIGINAL_LIVE_CONSTRUCTOR_BATCH_PARTIALLY_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out / 'prepared/manifest.json'), preparedInstructions=new['reachableInstructions'],
            priorSupportedOperationsSemanticallyIdentical=supported,
            priorOperationChangesOnlyCodeWindowDigest=hash_changes,
            priorOriginalByteGuardsMadeExplicitFromMatchingOriginalAndLiveBytes=made_explicit,
            strengthenedGuardsListedSeparatelyFromDigestOnlyChanges=True,
            priorPreparationAssertionFailureSourceSHA256=sha(BASE / 'constructor-batch-preparer-before-v2/manifest.json'),
            formerlyStoppedEntriesChangedByLiveCoverage=formerly_stopped,
            inheritedProjectedFunctions=len(seen), projectionFunctions=recipe['projectionFunctions'],
            originalCapturedInstructionGuardsChecked=checked_guards,
            allPriorScalarBodiesByteIdentical=len(previous),
            projectionQualification=recipe['projectionQualification'], projectionParentPath=str(raw_parent),
            explicitUnsupportedStops=new['unsupportedInstructions'], originalBinaryAssetsUnchanged=True)
        assert sha(original) == old['inputSHA256']
        assert all(sha(ROOT / name) == digest for name, digest in record['sourceSHA256'].items())
    except BaseException as error:
        record['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        record['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*')
                                  if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({k: record[k] for k in ('status', 'preparedInstructions', 'windows', 'capturedBytes',
                                           'selectedOriginalTableEntries', 'priorSupportedOperationsSemanticallyIdentical')}))


if __name__ == '__main__':
    main()
