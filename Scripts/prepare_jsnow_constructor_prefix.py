#!/usr/bin/env python3
"""Admit three live-table initializers already inside qualified code windows.

This changes only guarded entry coverage. The next initializer's unknown
direct callee remains an explicit missing-code stop, not a successful stub.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import prepare
from prepare_jsnow_compact_state import BLOCK
from jsnow_btr_provenance import verify


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    parent = BASE / 'gta-stream-vtable-code-v1'
    recipe, old = read(parent / 'receipt.json'), read(parent / 'prepared/manifest.json')
    capture_path = BASE / 'gta-stream-vtable-startup-v1/receipt.json'
    capture = read(capture_path)
    for folder, record in ((parent, recipe), (capture_path.parent, capture)):
        verify(folder, record)
    assert capture['status'] == 'ORIGINAL_GTA_STREAM_VTABLE_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert capture['result'] == read(capture_path.parent / 'reentry.stdout')
    assert capture['preparedReceiptSHA256'] == sha(parent / 'receipt.json')
    assert capture['manifestSHA256'] == recipe['manifestSHA256'] == sha(parent / 'prepared/manifest.json')
    result = capture['result']
    assert result['status'] == 6 and result['stopAddress'] == result['resumeAddress'] == '0x141804ff2'
    assert result['stopTarget'] == '0x14194dfc0'
    table = result['terminalImageObservation']['windows'][3]
    assert table['requestAdmitted'] and table['window']['readable']
    assert table['window']['address'] == result['sliceSamples'][-1]['registers'][3] == '0x1419b0ee8'
    table_bytes = bytes.fromhex(table['window']['hex'])
    assert len(table_bytes) == table['window']['bytes'] == 256
    targets = struct.unpack_from('<QQQ', table_bytes)
    assert targets == (0x14194dfc0, 0x14194df94, 0x14194dff0)
    windows = read(parent / 'execution-windows.json')
    roots = read(parent / 'execution-entry-roots.json')
    assert roots == old['executionEntryRoots'] and len(roots) == 8
    evidence = []
    for index, target in enumerate(targets):
        rva = target - 0x140000000
        assert str(rva) not in old['operations'] and all(root['rva'] != rva for root in roots)
        containing = [w for w in windows if w['rva'] <= rva < w['rva'] + len(bytes.fromhex(w['hex']))]
        assert len(containing) == 1
        evidence.append(dict(tableSlot=hex(0x1419b0ee8 + index * 8), liveTarget=hex(target),
            codeWindowRVA=containing[0]['rva'], codeProvenanceSHA256=containing[0]['provenanceSHA256'],
            actuallyRejectedCall=index == 0, futureLiveTableTargetNotYetCalled=index != 0))
    added = [dict(rva=target - 0x140000000, provenanceSHA256=sha(capture_path)) for target in targets]
    roots += added
    original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(original) == old['inputSHA256'] == capture['gameSHA256']
    assert sha(decoder) == old['decoderSHA256']
    total = sum(len(bytes.fromhex(w['hex'])) for w in windows)
    assert len(windows) == 64 and total == 122221
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(recipe['sourceSHA256']) | set(capture['sourceSHA256']) | {'Scripts/prepare_jsnow_constructor_prefix.py'}
    record = dict(status='INCOMPLETE', previousPreparationReceiptSHA256=sha(parent / 'receipt.json'),
        captureReceiptSHA256=sha(capture_path), liveTableTargetEvidence=evidence,
        sourceSHA256={name: sha(ROOT / name) for name in sorted(names)},
        runtimeChanged=False, compilerChanged=False, originalGamePatched=False, guestStateInjected=False,
        liveByteGuardsRequired=True, executionBoundsChanged=False, defaultPreparationBoundChanged=False,
        explicitPreparationByteLimit=total, executionWindowsUnchanged=True,
        existingEntryRootsPreserved=True, onlyNewEntryRootsAdded=added,
        actualNewContinuationExecuted=False, startupComplete=False, graphicsInitialized=False,
        gameFrameProduced=False, gameplayQualified=False, phoneUsed=False,
        fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    try:
        for name in sorted(names):
            dest = out / 'sources' / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(['cp', '-c', ROOT / name, dest], check=True)
        (out / 'execution-windows.json').write_bytes((parent / 'execution-windows.json').read_bytes())
        (out / 'execution-entry-roots.json').write_text(json.dumps(roots, indent=2) + '\n')
        new = prepare(original, decoder, out / 'prepared', backend_imports=True, partial=True,
            maximum_instructions=65536, large_image=True, entry_startup=True,
            execution_windows=windows, execution_entry_roots=roots, execution_window_byte_limit=total)
        new['operations'] = {str(key): value for key, value in new['operations'].items()}
        assert new['sourceSHA256'] == old['sourceSHA256'] and new['binaryAssets'] == old['binaryAssets']
        assert new['executionCodeWindows'] == old['executionCodeWindows']
        assert new['executionEntryRoots'] == roots
        assert new['preparedInstructionGuardVersion'] == 2 and not new['runtimeCodeGeneration']
        assert not new['interpreterFallbackAvailable']
        assert all(new['operations'][address] == op for address, op in old['operations'].items())
        assert all(str(root['rva']) in new['operations'] for root in added)
        raw_parent = Path(recipe['projectionParentPath'])
        raw_functions = {m[1]: m[0] for m in BLOCK.finditer((raw_parent / 'prepared/PreparedProgram.c').read_text())}
        prior_functions = {m[1]: m[0] for m in BLOCK.finditer((parent / 'prepared/PreparedProgram.c').read_text())}
        inherited = {value['function'] for value in recipe['projectionFunctions']}
        seen, full = set(), set()

        def inherit(match):
            name = match[1]
            if name in inherited:
                assert match[0] == raw_functions[name], name
                seen.add(name)
                return prior_functions[name]
            full.add(name)
            return match[0]

        for path in [out / 'prepared/PreparedProgram.c', *(out / 'prepared').glob('PreparedGroup-*.c')]:
            path.write_text(BLOCK.sub(inherit, path.read_text()))
        assert seen == inherited and len(seen) == 2825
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
        record.update(status='THREE_LIVE_TABLE_GTA_CONSTRUCTOR_ROOTS_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out / 'prepared/manifest.json'), priorSupportedOperationsIdentical=True,
            priorOperationCount=len(old['operations']), originalBinaryAssetsUnchanged=True,
            preparedInstructions=new['reachableInstructions'], windows=len(windows), capturedBytes=total,
            newOperationRVAs=sorted(set(new['operations']) - set(old['operations']), key=int),
            inheritedProjectedFunctions=len(seen), projectionFunctions=recipe['projectionFunctions'],
            projectionQualification=recipe['projectionQualification'], projectionParentPath=str(raw_parent),
            explicitUnsupportedStops=new['unsupportedInstructions'])
        assert all(sha(ROOT / name) == digest for name, digest in record['sourceSHA256'].items())
    except BaseException as error:
        record['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        record['artifactSHA256'] = {str(path.relative_to(out)): sha(path) for path in out.rglob('*')
                                  if path.is_file() and path.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({key: record[key] for key in ('status', 'preparedInstructions', 'windows',
                                                'capturedBytes', 'newOperationRVAs')}))


if __name__ == '__main__':
    main()
