#!/usr/bin/env python3
"""Bounded, static candidate discovery; never game execution or an image patch.

Only follow edges from version-bound code. Every additional view remains an
independent-model candidate until the native live-byte guard accepts it.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import PE, decode_program


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', type=Path, required=True)
    p.add_argument('--observation', type=Path, required=True)
    p.add_argument('--native', type=Path, required=True)
    p.add_argument('--fixtures', type=Path, required=True)
    p.add_argument('--decoder', type=Path, required=True)
    p.add_argument('--model', type=Path, action='append', required=True)
    p.add_argument('--maximum-windows', type=int, default=16)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    if not len(a.model) <= a.maximum_windows <= 64:
        p.error('Window count must remain within compiler bounds')
    out = a.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = ['Scripts/discover_jsnow_reentry_coverage.py', 'Scripts/check_jsnow_rewrite_model.py',
             'Tests/PreparedStartupRewriteModel.c', 'jsnow/Compiler/PreparePE.py']
    proof = {'status': 'INCOMPLETE', 'sourceSHA256': {n: sha(ROOT / n) for n in names},
             'gameSHA256': sha(a.input), 'nativeReceiptSHA256': sha(a.native),
             'models': [], 'stages': [], 'gameExecuted': False, 'gameFilePatched': False,
             'guestStateInjected': False, 'gameplayQualified': False}
    for n in names:
        copy = out / 'sources' / n
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes((ROOT / n).read_bytes())
    models = [path.resolve() for path in a.model]
    pe = PE(a.input.read_bytes(), True, True)
    native = json.loads(a.native.read_text())
    try:
        while True:
            windows = []
            for path in models:
                model = json.loads(path.read_text())
                if model.get('failure') or model['status'] != 'ACTUAL_NATIVE_REENTRY_WINDOW_MATCHES_INDEPENDENT_RANGE_ARITHMETIC_MODEL_NOT_GAMEPLAY':
                    raise ValueError('Qualified model required')
                if model['nativeReentryReceiptSHA256'] != sha(a.native) or model['gameSHA256'] != proof['gameSHA256']:
                    raise ValueError('Model input/provenance differs')
                for n, h in model['artifactsSHA256'].items():
                    if sha(path.parent / n) != h:
                        raise ValueError('Model artifact changed')
                raw = bytes.fromhex(model['result']['modelWindow'])
                anchor = model['result'].get('anchorWindow', raw[:32].hex() if model['result']['targetRVA'] == 0x382abbb else '')
                if anchor != native['capturedReentry']['hex'] or not 32 <= len(raw) <= 4096:
                    raise ValueError('Missing actual anchor or invalid extent')
                rva = model['result']['targetRVA']
                pe.read(rva, len(raw), 5)
                if any(rva < w['rva'] + len(w['data']) and w['rva'] < rva + len(raw) for w in windows):
                    raise ValueError('Overlapping candidate windows')
                windows.append({'rva': rva, 'data': raw, 'sha256': hashlib.sha256(raw).hexdigest(), 'provenanceSHA256': sha(path)})
            if sum(len(w['data']) for w in windows) > 65536:
                raise ValueError('Candidate byte limit exceeded')
            pe.execution_windows = windows
            operations = decode_program(pe, a.decoder.resolve(), partial=True, maximum_instructions=65536, entry_startup=True)
            versioned = {r: op for r, op in operations.items() if 'guardExpectedBytes' in op}
            edges = sorted({r for op in versioned.values() for r in op['successors'] if r not in versioned})
            unsupported = {hex(pe.base + r): op['bytes'] for r, op in versioned.items() if op.get('control') == 'unsupported'}
            stage = {'windows': len(windows), 'candidateBytes': sum(len(w['data']) for w in windows),
                     'versionBoundNodes': len(versioned), 'uncoveredEdges': [hex(pe.base + r) for r in edges],
                     'staticUnsupportedVersionNodes': unsupported}
            proof['stages'].append(stage)
            print(json.dumps(stage), flush=True)
            (out / ('operations-' + str(len(windows)) + '.json')).write_text(json.dumps(versioned, indent=2) + '\n')
            if not edges or len(models) >= a.maximum_windows:
                break
            # Static edges may be untaken. Discovery never reports them executed.
            target = edges[0]
            extent = min([256, *[w['rva'] - target for w in windows if w['rva'] > target]])
            if extent < 32:
                proof['discoveryStop'] = 'Nearby covered window needs an explicit merged view'
                break
            model_out = out / ('model-' + str(len(models) + 1))
            command = [sys.executable, str(ROOT / 'Scripts/check_jsnow_rewrite_model.py'),
                       '--observation', str(a.observation.resolve()), '--reentry', str(a.native.resolve()),
                       '--fixtures', str(a.fixtures.resolve()), '--target-rva', hex(target),
                       '--window-bytes', str(extent), '--output', str(model_out)]
            result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=90)
            (out / ('model-' + str(len(models) + 1) + '.log')).write_text(result.stdout + result.stderr)
            result.check_returncode()
            models.append(model_out / 'receipt.json')
        proof['models'] = [{'path': str(path), 'sha256': sha(path)} for path in models]
        if any(sha(ROOT / n) != h for n, h in proof['sourceSHA256'].items()):
            raise ValueError('Discovery sources changed')
        proof['status'] = 'BOUNDED_STATIC_CODE_VERSION_CANDIDATES_DISCOVERED_NOT_EXECUTED'
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')


if __name__ == '__main__':
    main()
