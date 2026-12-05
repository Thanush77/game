#!/usr/bin/env python3
"""Correct four SIMD comparison dispatches in the pinned UTM SE engine.

The equivalent source change is qemu-tcti-vector-comparisons.patch. Only a
read-only switch table changes, before normal development codesigning. No
gadget, platform permission, executable-memory rule, or game is modified.
"""
import hashlib
from pathlib import Path
import struct

ORIGINAL_SHA256 = 'c6245072bb2f272d15b38016d0c70e3478eddb0140924e4d3f76d24e6fab30cf'
TABLE_OFFSET = 0x2c2dd5a
ORIGINAL_TABLE = bytes.fromhex('00009c0324072407ad03b9039603a203bf03b3032407240790038a03')


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def patch(path):
    path = Path(path)
    if digest(path) != ORIGINAL_SHA256:
        raise RuntimeError('TCTI comparison fix requires exact pinned original engine')
    entries = list(struct.unpack('<14H', ORIGINAL_TABLE))
    # QEMU TCGCond values: LT=2, LE=7, LTU=10, LEU=15. Each of these
    # original arms already reverses the operands, so swapping its strict /
    # inclusive destination implements the source correction for every lane
    # width and both V64/V128, leaving GT/GE/EQ/NE untouched.
    for a, b in [(2, 7), (10, 15)]:
        entries[a-2], entries[b-2] = entries[b-2], entries[a-2]
    replacement = struct.pack('<14H', *entries)
    with path.open('r+b') as f:
        f.seek(TABLE_OFFSET)
        if f.read(len(ORIGINAL_TABLE)) != ORIGINAL_TABLE:
            raise RuntimeError('Pinned SIMD condition switch table does not match')
        f.seek(TABLE_OFFSET)
        f.write(replacement)
        f.flush()
    # Reconstruct the original digest while streaming the changed file: all
    # bytes outside the named table must still match the upstream binary.
    h = hashlib.sha256()
    with path.open('rb') as f:
        position = 0
        while block := f.read(1024*1024):
            start = max(TABLE_OFFSET, position)
            end = min(TABLE_OFFSET+len(ORIGINAL_TABLE), position+len(block))
            if start < end:
                block = (block[:start-position] + ORIGINAL_TABLE[start-TABLE_OFFSET:end-TABLE_OFFSET]
                         + block[end-position:])
            h.update(block)
            position += len(block)
    if h.hexdigest() != ORIGINAL_SHA256:
        raise RuntimeError('Engine bytes outside comparison table changed')
    return {'name': 'tcti-vector-strict-inclusive-comparisons',
            'originalSHA256': ORIGINAL_SHA256, 'patchedSHA256': digest(path),
            'fileOffset': TABLE_OFFSET, 'before': ORIGINAL_TABLE.hex(),
            'after': replacement.hex(), 'changedBytes': sum(a!=b for a,b in zip(ORIGINAL_TABLE,replacement)),
            'sourcePatch': 'ThirdParty/patches/qemu-tcti-vector-comparisons.patch',
            'upstreamSource': 'https://github.com/utmapp/qemu/blob/v10.0.12-utm/tcg/aarch64-tcti/tcg-target.c.inc'}
