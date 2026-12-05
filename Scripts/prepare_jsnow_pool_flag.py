#!/usr/bin/env python3
"""Prepare the reached 33-byte original pool-flag routine, with strict guards."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import prepare
from prepare_jsnow_compact_state import BLOCK
from jsnow_profile_provenance import verify


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    parent = BASE / 'gta-metadata-list-code-v1'
    recipe = read(parent / 'receipt.json')
    old = read(parent / 'prepared/manifest.json')
    capture_path = BASE / 'gta-vm-profile-startup-v2/receipt.json'
    capture = read(capture_path)
    result = capture['result']
    assert capture['status'] == 'ORIGINAL_GTA_VM_PROFILE_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert not capture.get('failure')
    assert result['status'] == 10
    assert result['resumeAddress'] == result['stopAddress'] == result['stopTarget'] == '0x1412e6dbc'
    assert not result['interpreterInstructions'] and not result['apiTraceTruncated']
    assert not result['observationWallLimitReached']
    assert capture['comparison']['backendPrefixRecordsCompared'] == 264
    assert capture['comparison']['successfulAllocationAndNOACCESSTailObserved']
    assert capture['preparedReceiptSHA256'] == sha(parent / 'receipt.json')
    assert capture['manifestSHA256'] == recipe['manifestSHA256'] == sha(parent / 'prepared/manifest.json')
    assert read(capture_path.parent / 'reentry.stdout') == result
    for folder, record in ((parent, recipe), (capture_path.parent, capture)):
        verify(folder, record)

    rva = 0x12e6dbc
    # Explicit encodings identify the exact routine, including its RET. There
    # is no synthetic RET, inferred padding, or admission of adjacent routines.
    instructions = [
        ('448a8904230000', 'MOV R9B, byte [RCX+0x2304]'),
        ('458ac1', 'MOV R8B, R9B'),
        ('418ac1', 'MOV AL, R9B'),
        ('4432c2', 'XOR R8B, DL'),
        ('2401', 'AND AL, 1'),
        ('4180e001', 'AND R8B, 1'),
        ('4532c1', 'XOR R8B, R9B'),
        ('44888104230000', 'MOV byte [RCX+0x2304], R8B'),
        ('c3', 'RET'),
    ]
    code = bytes.fromhex(''.join(encoding for encoding, _ in instructions))
    assert len(code) == 33
    views = result['terminalImageObservation']['windows']
    assert result['terminalImageObservation']['cpuResultAndSnapshotUnchanged']
    assert views[0] == views[1] == views[15]
    view = views[0]
    window = view['window']
    assert view['requestAdmitted'] and window['readable']
    assert window['address'] == '0x1412e6dbc' and window['bytes'] == 4096
    assert len(bytes.fromhex(window['hex'])) == 4096
    assert bytes.fromhex(window['hex'])[:len(code)] == code
    placeholder = old['operations'][str(rva)]
    assert placeholder == dict(opcode=0, kind=0, length=1, bytes='c3',
                               control='unsupported', successors=[], codeWindowRequired=True)
    assert not any(w['rva'] <= rva < w['rva'] + w['bytes'] for w in old['executionCodeWindows'])
    windows = read(parent / 'execution-windows.json')
    assert len(windows) == 63
    assert sum(len(bytes.fromhex(w['hex'])) for w in windows) == 70067
    windows.append(dict(rva=rva, hex=code.hex(), provenanceSHA256=sha(capture_path)))
    total = sum(len(bytes.fromhex(w['hex'])) for w in windows)
    assert len(windows) == 64 and total == 70100
    original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(original) == capture['gameSHA256'] == old['inputSHA256']
    assert sha(decoder) == old['decoderSHA256']
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(recipe['sourceSHA256']) | set(capture['sourceSHA256']) | {
        'Scripts/prepare_jsnow_pool_flag.py', 'Scripts/jsnow_profile_provenance.py'}
    record = dict(status='INCOMPLETE', previousPreparationReceiptSHA256=sha(parent / 'receipt.json'),
        captureReceiptSHA256=sha(capture_path), sourceSHA256={n: sha(ROOT / n) for n in sorted(names)},
        runtimeChanged=False, compilerChanged=False, originalGamePatched=False, guestStateInjected=False,
        liveByteGuardsRequired=True, executionBoundsChanged=False, defaultPreparationBoundChanged=False,
        explicitPreparationByteLimit=total, newRoutineBytes=len(code), newRoutineAddress=hex(0x140000000 + rva),
        newRoutineCodeSHA256=hashlib.sha256(code).hexdigest(),
        stopWasMissingLiveWindowNotPreviouslyAdmittedByteMutation=True,
        expectedSemantics='Return previous bit0 in AL and replace object byte at RCX+0x2304 bit0 with DL bit0; preserve other byte bits',
        expectedObservedCall=dict(object='0x141f23520', inputBit=0, flagAddress='0x141f25824', returnAddress='0x14000120b'),
        flagMemoryIndependentlySampled=False, instructionSemanticsChanged=False,
        actualNewContinuationExecuted=False, gameFrameProduced=False, gameplayQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    try:
        for name in sorted(names):
            dest = out / 'sources' / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(['cp', '-c', ROOT / name, dest], check=True)
        (out / 'execution-windows.json').write_text(json.dumps(windows, indent=2) + '\n')
        (out / 'execution-entry-roots.json').write_bytes((parent / 'execution-entry-roots.json').read_bytes())
        new = prepare(original, decoder, out / 'prepared', backend_imports=True, partial=True,
            maximum_instructions=65536, large_image=True, entry_startup=True, execution_windows=windows,
            execution_entry_roots=read(out / 'execution-entry-roots.json'), execution_window_byte_limit=total)
        new['operations'] = {str(k): v for k, v in new['operations'].items()}
        assert new['binaryAssets'] == old['binaryAssets']
        assert new['executionEntryRoots'] == old['executionEntryRoots']
        assert new['preparedInstructionGuardVersion'] == old['preparedInstructionGuardVersion'] == 2
        assert not new['runtimeCodeGeneration'] and not new['interpreterFallbackAvailable']
        replaced = []
        for address, operation in old['operations'].items():
            current = new['operations'][address]
            if operation == current:
                continue
            assert int(address) == rva and operation == placeholder
            assert current['bytes'] == current['guardExpectedBytes'] == instructions[0][0]
            replaced.append(address)
        assert replaced == [str(rva)]
        classified = []
        offset = rva
        for encoding, meaning in instructions:
            operation = new['operations'].get(str(offset))
            if operation is None:
                classified.append(dict(address=hex(0x140000000 + offset), bytes=encoding,
                                       meaning=meaning, classification='not reached by partial preparation'))
            else:
                assert operation['bytes'] == operation['guardExpectedBytes'] == encoding
                classified.append(dict(address=hex(0x140000000 + offset), bytes=encoding,
                    meaning=meaning, classification='unsupported' if operation.get('control') == 'unsupported' else 'supported'))
            offset += len(bytes.fromhex(encoding))
        unsupported = [item for item in classified if item['classification'] != 'supported']

        # Reapply exactly the 2,825 already-qualified scalar projection bodies.
        # New bodies retain the generator's full CPU-state copy behavior.
        raw_parent = Path(recipe['projectionParentPath'])
        raw_functions = {m[1]: m[0] for m in BLOCK.finditer((raw_parent / 'prepared/PreparedProgram.c').read_text())}
        prior_functions = {m[1]: m[0] for m in BLOCK.finditer((parent / 'prepared/PreparedProgram.c').read_text())}
        inherited = {v['function'] for v in recipe['projectionFunctions']}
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
        record.update(status=('ACTUAL_GTA_POOL_FLAG_CAPTURE_PREPARED_WITH_UNSUPPORTED_INSTRUCTIONS_NOT_EXECUTED'
                              if unsupported else 'ACTUAL_GTA_POOL_FLAG_CAPTURE_CONTINUATION_PREPARED_NOT_EXECUTED'),
            manifestSHA256=sha(out / 'prepared/manifest.json'), priorSupportedOperationsIdentical=True,
            onlyUncoveredStopReplaced=replaced, originalBinaryAssetsUnchanged=True,
            preparedInstructions=new['reachableInstructions'], windows=len(windows), capturedBytes=total,
            entryRootsUnchanged=True, inheritedProjectedFunctions=len(seen),
            projectionFunctions=recipe['projectionFunctions'], projectionQualification=recipe['projectionQualification'],
            projectionParentPath=str(raw_parent), explicitUnsupportedStops=new['unsupportedInstructions'],
            newRoutineInstructions=classified, newRoutineUnsupportedInstructions=unsupported,
            fullNewRoutineSupported=not unsupported)
        assert all(sha(ROOT / n) == digest for n, digest in record['sourceSHA256'].items())
    except BaseException as error:
        record['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        record['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*')
                                  if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({k: record[k] for k in ('status', 'preparedInstructions', 'windows', 'capturedBytes', 'fullNewRoutineSupported')}))


if __name__ == '__main__':
    main()
