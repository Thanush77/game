#!/usr/bin/env python3
"""Protect complete decoded instructions when splitting contiguous live intake."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def live_bytes(windows, address, count):
    data = bytearray()
    while len(data) < count:
        current = address + len(data)
        matches = [w for w in windows if w['rva'] <= current < w['rva'] + len(bytes.fromhex(w['hex']))]
        assert len(matches) == 1, 'Missing or ambiguous contiguous live window'
        window = matches[0]
        raw, offset = bytes.fromhex(window['hex']), current - window['rva']
        take = min(count - len(data), len(raw) - offset)
        assert take > 0
        data += raw[offset:offset + take]
    return bytes(data)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    args.output.resolve().relative_to(ROOT / 'Reports/local')
    assert not args.output.exists()
    folder = BASE / 'gta-constructor-batch-code-v2'
    recipe, manifest = read(folder / 'receipt.json'), read(folder / 'prepared/manifest.json')
    assert recipe['status'] == 'ORIGINAL_LIVE_CONSTRUCTOR_BATCH_PARTIALLY_PREPARED_NOT_EXECUTED'
    assert sha(folder / 'prepared/manifest.json') == recipe['manifestSHA256']
    windows = read(folder / 'execution-windows.json')
    for window, metadata in zip(windows, manifest['executionCodeWindows'], strict=True):
        raw = bytes.fromhex(window['hex'])
        assert metadata == dict(rva=window['rva'], bytes=len(raw),
            sha256=hashlib.sha256(raw).hexdigest(), provenanceSHA256=window['provenanceSHA256'])
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder) == manifest['decoderSHA256']
    boundaries = [(int(address), op) for address, op in manifest['operations'].items() if op.get('codeWindowBoundary')]
    requests, candidates = [], []
    for address, op in boundaries:
        try:
            full = live_bytes(windows, address, 15)
        except AssertionError:
            continue  # Real missing bytes stay explicit stops.
        assert full.startswith(bytes.fromhex(op['guardExpectedBytes']))
        requests.append(full.hex())
        candidates.append((address, op, full))
    run = subprocess.run([str(decoder), '--stream'], input=''.join(line + '\n' for line in requests),
        text=True, capture_output=True, timeout=15, check=True)
    decoded = [json.loads(line)['operations'] for line in run.stdout.splitlines()]
    assert len(decoded) == len(candidates)
    extents = {address: op['length'] for address, op in manifest['operations'].items()}
    repairs = []
    for (address, prefix, raw), operations in zip(candidates, decoded, strict=True):
        assert len(operations) == 1
        op = operations[0]
        length = op['length']
        assert prefix['length'] < length <= 15
        extents[str(address)] = length
        repairs.append(dict(rva=address, priorPrefixBytes=prefix['guardExpectedBytes'],
            completeOriginalLiveBytes=raw[:length].hex(), completeLength=length,
            decodedOperation=op, bytesAlreadyCapturedAcrossAdjacentWindows=True,
            actualGuestExecutionObserved=False))
    assert any(r['rva'] == 0x194dffb and r['completeLength'] == 7 for r in repairs)
    report = dict(status='CONTIGUOUS_LIVE_INSTRUCTION_EXTENTS_PLANNED_FOR_SAFE_REWINDOWING_NOT_EXECUTED',
        preparationReceiptSHA256=sha(folder / 'receipt.json'), manifestSHA256=sha(folder / 'prepared/manifest.json'),
        captureReceiptSHA256=recipe['captureReceiptSHA256'], decoderSHA256=sha(decoder),
        protectedInstructionExtents=extents, repairedArtificialWindowPrefixes=repairs,
        newCodeBytesCaptured=False, originalEncryptedBytesSubstituted=False,
        runtimeChanged=False, decoderOrEmitterChanged=False, sourceCodePatched=False,
        nativeExecutionPerformed=False, phoneUsed=False, gameFrameProduced=False,
        sourceSHA256={'Scripts/plan_jsnow_constructor_alignment.py': sha(__file__)})
    with args.output.open('x') as dest:
        dest.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], completeInstructionExtents=len(extents),
        repairedArtificialPrefixes=len(repairs))))


if __name__ == '__main__':
    main()
