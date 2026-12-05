#!/usr/bin/env python3
"""Trace the unchanged static return path after original image processing.

This does not execute the path or establish the bytes eventually written there.
It distinguishes a future code-version requirement from a guessed new opcode.
"""
import argparse
import bisect
import json
from pathlib import Path
import subprocess

from analyze_jsnow_startup_phase import sha
from analyze_jsnow_startup_stream import varint

ROOT = Path(__file__).resolve().parents[1]
BASE = 0x140000000


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observation', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    folder = args.observation.resolve()
    receipt = json.loads((folder / 'receipt.json').read_text())
    prepared = folder / 'prepared'
    if receipt['status'] != 'ORIGINAL_OWNED_PE_NATIVE_STARTUP_OBSERVED' or sha(prepared / 'manifest.json') != receipt['manifestSHA256']:
        raise ValueError('Completed sealed observation required')
    manifest = json.loads((prepared / 'manifest.json').read_text())
    for name, digest in manifest['binaryAssets'].items():
        if sha(prepared / name) != digest:
            raise ValueError('Original asset changed')
    image = (prepared / 'PreparedImage.bin').read_bytes()
    ops = {int(a): op for a, op in manifest['operations'].items()}
    position, offset, length, ranges = 0x3774000, 0, 0, []
    while position < len(image):
        gap, position = varint(image, position)
        offset = (offset + length + gap) & 0xffffffff
        if offset == 0xffffffff:
            break
        length, position = varint(image, position)
        ranges.append((offset, length))
    else:
        raise ValueError('Missing range sentinel')
    starts = [a for a, _ in ranges]
    address, path = 0x39d6e8a, []
    for _ in range(64):
        op = ops[address]
        if image[address:address + op['length']].hex() != op['bytes']:
            raise ValueError('Original instruction identity differs')
        index = bisect.bisect_right(starts, address) - 1
        selected = index >= 0 and address < ranges[index][0] + ranges[index][1]
        path.append({'address': hex(BASE + address), 'bytes': op['bytes'],
            'selectedByWriter': selected, 'control': op.get('control', 'ordinary')})
        if op.get('control') == 'unsupported':
            break
        # Decoder's generic allow flag excludes instructions implemented by a
        # prepared special emitter (including the observed MOVUPD restores).
        if not (op['allowed'] or op.get('special')) or len(op['successors']) != 1 or selected:
            raise ValueError('Static return path needs separate investigation')
        address = op['successors'][0]
    else:
        raise ValueError('Static path exceeds bounded profile')
    if address != 0x382abbb or not path[-1]['selectedByWriter']:
        raise ValueError('Different static re-entry boundary')
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    dependencies = [Path(__file__), ROOT / 'Scripts/analyze_jsnow_startup_phase.py', ROOT / 'Scripts/analyze_jsnow_startup_stream.py']
    for source in dependencies:
        (out / source.name).write_bytes(source.read_bytes())
    groups = []
    for item in sorted(path, key=lambda item: int(item['address'], 16)):
        start = int(item['address'], 16)
        end = start + len(bytes.fromhex(item['bytes']))
        if groups and start == groups[-1][1]:
            groups[-1][1] = end
        else:
            groups.append([start, end])
    disassembly = []
    tool = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/llvm-objdump'
    for start, end in groups:
        p = subprocess.run([tool, '--disassemble', '--start-address=' + hex(start), '--stop-address=' + hex(end),
            prepared / 'PreparedOriginal.bin'], capture_output=True, text=True, check=True, timeout=15)
        disassembly.append(p.stdout)
    (out / 'original-return-path.asm').write_text('\n'.join(disassembly))
    result = {'status': 'STATIC_POST_PROCESSING_REENTRY_TARGET_IS_WITHIN_REWRITE_RANGES_NOT_EXECUTED',
        'sourceSHA256': {str(p.relative_to(ROOT)): sha(p) for p in dependencies},
        'observationReceiptSHA256': sha(folder / 'receipt.json'), 'gameSHA256': receipt['gameSHA256'],
        'path': path, 'target': hex(BASE + address), 'originalTargetBytes': ops[address]['bytes'],
        'targetIncludedInWriterRanges': True, 'precedingPathOutsideWriterRanges': True,
        'conditions': 'Processing routine must return normally and original stack/vector restores must succeed. Neither is fully observed.',
        'futureTargetBytesCaptured': False, 'targetExecuted': False,
        'nextRequirement': 'Capture actual bytes at this boundary, then prepare exact code versions through a supported delivery path; retain CODE_CHANGED and permissions.',
        'unsupportedOpcodeImplementationJustified': False,
        'startupComplete': False, 'gameplayQualified': False, 'phoneUsed': False}
    (out / 'analysis.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: result[k] for k in ['status', 'target', 'originalTargetBytes', 'conditions']}))


if __name__ == '__main__':
    main()
