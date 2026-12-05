#!/usr/bin/env python3
"""Prepare two captured original constructor bodies under the existing bounds."""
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
from replay_jsnow_zero_initializer import verify


def read(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('capture', 'analysis', 'output'): p.add_argument('--' + n, type=Path, required=True)
    a = p.parse_args()
    capture, analysis = read(a.capture), read(a.analysis)
    parent = BASE / 'gta-zero-initializer-code-v1'
    recipe = read(parent / 'receipt.json')
    old = read(parent / 'prepared/manifest.json')
    assert analysis['status'] == 'ACTUAL_GTA_ZERO_INITIALIZER_AND_CALLER_STATE_VERIFIED_NOT_GAMEPLAY'
    assert analysis['captureReceiptSHA256'] == sha(a.capture)
    assert len(analysis['alteredEvidenceRejected']) == 12
    assert capture['status'] == 'ORIGINAL_GTA_ZERO_INITIALIZER_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert capture['preparedReceiptSHA256'] == sha(parent / 'receipt.json')
    assert analysis['findings']['nextActualStop'] == '0x1412ddf9c'
    assert capture['result']['sliceSamples'][-1]['registers'][1:3] == ['0x141f1b4d0', '0x2000']
    assert capture['result']['sliceSamples'][-1]['registers'][8] == '0x10000000'
    for folder, record in ((a.capture.parent, capture), (parent, recipe), (a.analysis.parent, analysis)):
        verify(folder, record)
    window = capture['result']['terminalImageObservation']['windows'][0]
    assert window['requestAdmitted'] and window['window']['readable']
    assert window['window']['address'] == '0x1412ddf9c'
    live = bytes.fromhex(window['window']['hex'])
    code = live[:194]  # First constructor + adjacent direct-call target, excluding padding.
    assert code[:2].hex() == '4053' and code[175] == 0xc3
    assert code[176:].hex() == '488d059dd9860048890183614800488bc1c3'
    assert 0x1412ddf9c + len(code) == 0x1412de05e
    for caller, target in ((0x1103, 0x12ddf9c), (0x1131, 0x12de04c)):
        op = old['operations'][str(caller)]
        assert op['control'] == 'call' and op['callTarget'] == target
        assert op['bytes'] == op['guardExpectedBytes']
    prior = next(w for w in old['executionCodeWindows'] if w['rva'] == 0x12de060)
    old_window = next(w for w in read(parent / 'execution-windows.json') if w['rva'] == prior['rva'])
    overlap_offset = prior['rva'] - 0x12ddf9c
    overlap = live[overlap_offset:]
    assert overlap == bytes.fromhex(old_window['hex'])[:len(overlap)]
    windows = read(parent / 'execution-windows.json')
    windows.append(dict(rva=0x12ddf9c, hex=code.hex(),
                        provenanceSHA256=sha(a.capture)))
    assert len(windows) == 59 and sum(len(bytes.fromhex(w['hex'])) for w in windows) == 65214 <= 65536
    roots = read(parent / 'execution-entry-roots.json')
    original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == old['inputSHA256'] == capture['gameSHA256']
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder) == old['decoderSHA256']
    out = a.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(recipe['sourceSHA256']) | {'Scripts/prepare_jsnow_adjacent_constructors.py',
                                         'Scripts/inspect_jsnow_zero_initializer.py',
                                         'Scripts/replay_jsnow_zero_initializer.py'}
    r = dict(status='INCOMPLETE', captureReceiptSHA256=sha(a.capture),
        analysisSHA256=sha(a.analysis), previousPreparationReceiptSHA256=sha(parent / 'receipt.json'),
        sourceSHA256={n: sha(ROOT / n) for n in sorted(names)}, originalGamePatched=False,
        runtimeChanged=False, compilerChanged=False, guestStateInjected=False,
        liveByteGuardsRequired=True, phoneUsed=False, gameFrameProduced=False, gameplayQualified=False)
    try:
        for n in sorted(names):
            target = out / 'sources' / n
            target.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(['cp', '-c', ROOT / n, target], check=True)
        (out / 'execution-windows.json').write_text(json.dumps(windows, indent=2) + '\n')
        (out / 'execution-entry-roots.json').write_bytes((parent / 'execution-entry-roots.json').read_bytes())
        new = prepare(original, decoder, out / 'prepared', backend_imports=True, partial=True,
                      maximum_instructions=65536, large_image=True, entry_startup=True,
                      execution_windows=windows, execution_entry_roots=roots)
        assert new['binaryAssets'] == old['binaryAssets'] and new['executionEntryRoots'] == old['executionEntryRoots']
        assert not new['runtimeCodeGeneration']
        replaced = []
        for n, op in old['operations'].items():
            current = new['operations'][int(n)]
            if current != op:
                assert int(n) in (0x12ddf9c, 0x12de04c)
                assert op['control'] == 'unsupported' and op['codeWindowRequired']
                assert current['bytes'] == current['guardExpectedBytes'] == ('4053' if int(n) == 0x12ddf9c else '488d059dd98600')
                replaced.append(n)
        assert set(replaced) == {str(0x12ddf9c), str(0x12de04c)}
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
            'parentReceiptSHA256': sha(parent / 'receipt.json'),
            'inheritedByteIdenticalFunctions': True,
            'newFunctionBodiesUseOriginalFullStateCopy': sorted(full)}
        new['generatedSourceSHA256'] = sha(out / 'prepared/PreparedProgram.c')
        for n in new['translationUnits']: new['translationUnits'][n] = sha(out / 'prepared' / n)
        (out / 'prepared/manifest.json').write_text(json.dumps(new, indent=2) + '\n')
        for n in new['binaryAssets']:
            source, target = parent / 'prepared' / n, out / 'prepared' / n
            assert sha(source) == sha(target)
            temp = target.with_name(target.name + '.clone')
            subprocess.run(['cp', '-c', source, temp], check=True)
            assert sha(temp) == sha(target)
            temp.replace(target)
        r.update(status='ACTUAL_GTA_TWO_ADJACENT_CONSTRUCTORS_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out / 'prepared/manifest.json'),
            priorSupportedOperationsIdentical=True, onlyUncoveredStopReplaced=replaced,
            originalBinaryAssetsUnchanged=True, preparedInstructions=new['reachableInstructions'],
            windows=len(windows), capturedBytes=sum(len(bytes.fromhex(w['hex'])) for w in windows),
            newWindowBytes=len(code), entryRootsUnchanged=True,
            inheritedProjectedFunctions=len(seen), projectionFunctions=recipe['projectionFunctions'],
            projectionQualification=recipe['projectionQualification'], projectionParentPath=str(raw_parent),
            explicitUnsupportedStops=new['unsupportedInstructions'],
            capturedCallerReturn=analysis['findings']['nextSavedReturn'], incomingObject='0x141f1b4d0',
            incomingGranularity=8192, incomingFlags='0x10000000',
            constructorEntries=['0x1412ddf9c', '0x1412de04c'], constructorBodyBytes=[176, 18],
            nextDirectCallee='0x1412e3ce4', nextDirectCalleeLiveBytesAvailable=False,
            actualConstructorsExecuted=False)
        assert r['windows'] == len(new['executionCodeWindows']) == 59
        assert r['capturedBytes'] == sum(w['bytes'] for w in new['executionCodeWindows']) == 65214
        frozen = BASE / 'adjacent-constructors-preparer-before-v2'
        record = read(frozen / 'manifest.json')
        earlier = BASE / 'gta-adjacent-constructors-code-v1/receipt.json'
        assert record['earlierReceiptSHA256'] == sha(earlier)
        for n, d in record['filesSHA256'].items(): assert sha(frozen / n) == d
        r['earlierIncorrectReportingReceiptSHA256'] = sha(earlier)
        r['earlierReportingSourceManifestSHA256'] = sha(frozen / 'manifest.json')
        r['earlierPreparationReportingQualified'] = False
        assert all(sha(ROOT / n) == d for n, d in r['sourceSHA256'].items())
    except BaseException as error:
        r['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        r['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*')
                               if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(r, indent=2) + '\n')
    print(json.dumps({k: r[k] for k in ('status', 'preparedInstructions', 'windows', 'capturedBytes', 'newWindowBytes')}))


if __name__ == '__main__': main()
