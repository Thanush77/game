#!/usr/bin/env python3
"""Prepare the actual 17-byte three-word initializer, with unchanged bounds."""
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


def read(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('capture', 'analysis', 'output'): p.add_argument('--' + n, type=Path, required=True)
    a = p.parse_args()
    capture, analysis = read(a.capture), read(a.analysis)
    parent = BASE / 'gta-vm-forwarder-code-v2'
    recipe = read(parent / 'receipt.json')
    old = read(parent / 'prepared/manifest.json')
    assert analysis['status'] == 'ACTUAL_GTA_SECOND_VM_ALLOCATION_AND_PRIOR_CONSUMER_STATE_VERIFIED_NOT_GAMEPLAY'
    assert analysis['captureReceiptSHA256'] == sha(a.capture)
    assert len(analysis['alteredEvidenceRejected']) == 10
    assert capture['preparedReceiptSHA256'] == sha(parent / 'receipt.json')
    assert analysis['nextStatus'] == 10 and analysis['nextAddress'] == '0x1407d7380'
    assert analysis['actualReturnAddress'] == '0x1400010d5'
    assert analysis['actualIncomingRegisters'][1] == '0x141f19168'
    before = BASE / 'vm-forwarder-driver-before-v2'
    frozen = read(before / 'manifest.json')
    changed_driver = 'Scripts/replay_jsnow_vm_forwarder.py'
    assert analysis['driverBeforeManifestSHA256'] == sha(before / 'manifest.json')
    assert frozen['captureReceiptSHA256'] == sha(a.capture)
    for folder, r in ((a.capture.parent, capture), (parent, recipe)):
        for n, d in r['artifactSHA256'].items(): assert sha(folder / n) == d, n
        for n, d in r['sourceSHA256'].items():
            source = before / n if folder == a.capture.parent and n == changed_driver else ROOT / n
            assert sha(source) == d, n
    for n, d in analysis['sourceSHA256'].items(): assert sha(ROOT / n) == d, n
    window = capture['result']['terminalImageObservation']['windows'][0]
    assert window['requestAdmitted'] and window['window']['readable']
    assert window['window']['address'] == '0x1407d7380'
    code = bytes.fromhex(window['window']['hex'])[:17]
    assert code.hex() == analysis['nextCapturedPrefixHex'] == '33c04889014889410848894110488bc1c3'
    call = old['operations'][str(0x1400010d0 - 0x140000000)]
    assert call['control'] == 'call' and call['callTarget'] == 0x7d7380
    assert call['bytes'] == call['guardExpectedBytes']
    windows = read(parent / 'execution-windows.json')
    windows.append(dict(rva=0x1407d7380 - 0x140000000, hex=code.hex(),
                        provenanceSHA256=sha(a.capture)))
    assert len(windows) == 58 and sum(len(bytes.fromhex(w['hex'])) for w in windows) == 65020 <= 65536
    roots = read(parent / 'execution-entry-roots.json')
    original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == old['inputSHA256'] == capture['gameSHA256']
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder) == old['decoderSHA256']
    out = a.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(recipe['sourceSHA256']) | {'Scripts/prepare_jsnow_zero_initializer.py',
                                         'Scripts/inspect_jsnow_vm_forwarder.py'}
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
                assert int(n) == 0x1407d7380 - 0x140000000
                assert op['control'] == 'unsupported' and op['codeWindowRequired']
                assert current['bytes'] == current['guardExpectedBytes'] == '33c0'
                replaced.append(n)
        assert replaced == [str(0x1407d7380 - 0x140000000)]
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
        r.update(status='ACTUAL_GTA_THREE_WORD_ZERO_INITIALIZER_PREPARED_NOT_EXECUTED',
            manifestSHA256=sha(out / 'prepared/manifest.json'),
            priorSupportedOperationsIdentical=True, onlyUncoveredStopReplaced=replaced,
            originalBinaryAssetsUnchanged=True, preparedInstructions=new['reachableInstructions'],
            windows=58, capturedBytes=65020, newWindowBytes=17, entryRootsUnchanged=True,
            inheritedProjectedFunctions=len(seen), projectionFunctions=recipe['projectionFunctions'],
            projectionQualification=recipe['projectionQualification'], projectionParentPath=str(raw_parent),
            explicitUnsupportedStops=new['unsupportedInstructions'],
            capturedCallerReturn='0x1400010d5', incomingObject='0x141f19168',
            expectedZeroWriteBytes=24, expectedReturnRegister='RCX',
            actualHelperExecuted=False)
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
