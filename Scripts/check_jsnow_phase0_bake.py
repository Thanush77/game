#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check original gameplay input and malformed-container rejection offline."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import tempfile

from jsnow_qc_bake import program, read_pak_member

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'pak', 'mac-bake', 'ios-bake', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    checks = []

    def accepted(label, condition):
        if not condition:
            raise AssertionError(label)
        checks.append(label)

    def rejected(label, callback):
        try:
            callback()
        except ValueError:
            checks.append(label)
        else:
            raise AssertionError('Accepted malformed input: ' + label)

    def digest(path):
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()

    compiler = (args.source / 'common/pr_comp.h').read_text()
    enum = compiler[compiler.index('    OP_DONE,'):compiler.index('    OP_NUMOPS')]
    names = re.findall(r'\bOP_[A-Z0-9_]+\b', enum)
    original_hash = digest(args.pak)
    original = read_pak_member(args.pak, 'progs.dat')
    header, statements = program(original, names)
    accepted('actual original program has 22,216 statements', len(statements) == 22216)
    accepted('actual original program has 2,152 functions', header[9] == 2152)

    def changed_int(index, value):
        data = bytearray(original)
        struct.pack_into('<i', data, index * 4, value)
        return data

    for label, index, value in [
        ('wrong bytecode version', 0, 7), ('wrong ABI CRC', 1, 0),
        ('empty statement section', 3, 0), ('global count too small', 13, 27),
        ('negative statement offset', 2, -1),
        ('statement section outside file', 2, len(original)),
        ('overlapping definition and statement sections', 4, header[2]),
    ]:
        rejected(label, lambda i=index, v=value: program(changed_int(i, v), names))
    rejected('truncated program header', lambda: program(original[:59], names))
    data = bytearray(original)
    struct.pack_into('<H', data, header[2], 65535)
    rejected('unsupported opcode', lambda: program(data, names))
    for label, opcode, operands in [
        ('conditional before start', 'OP_IF', (0, -1, 0)),
        ('inverse conditional before start', 'OP_IFNOT', (0, -1, 0)),
        ('jump before start', 'OP_GOTO', (-1, 0, 0)),
        ('jump beyond end', 'OP_GOTO', (32767, 0, 0)),
    ]:
        data = bytearray(original)
        struct.pack_into('<Hhhh', data, header[2], names.index(opcode), *operands)
        rejected(label, lambda d=data: program(d, names))

    # Tiny containers isolate file-format bounds; no original asset is changed.
    def pak_bytes(entries, payload=b'x', directory_offset=13):
        directory = b''.join(struct.pack('<56sii', name, start, count)
                             for name, start, count in entries)
        return struct.pack('<4sii', b'PACK', directory_offset, len(directory)) + payload + directory

    with tempfile.TemporaryDirectory(dir=out) as directory:
        fixture = Path(directory) / 'fixture.pak'
        fixture.write_bytes(pak_bytes([(b'progs.dat', 12, 1)]))
        accepted('bounded member extraction', read_pak_member(fixture, 'progs.dat') == b'x')
        rejected('member byte limit', lambda: read_pak_member(fixture, 'progs.dat', limit=0))
        rejected('missing required member', lambda: read_pak_member(fixture, 'missing'))
        for label, entries in [
            ('parent path', [(b'../progs.dat', 12, 1)]),
            ('absolute path', [(b'/progs.dat', 12, 1)]),
            ('backslash path', [(b'a\\progs.dat', 12, 1)]),
            ('duplicate names', [(b'progs.dat', 12, 1), (b'progs.dat', 12, 1)]),
            ('negative member size', [(b'progs.dat', 12, -1)]),
            ('member crosses directory', [(b'progs.dat', 12, 2)]),
            ('member outside file', [(b'progs.dat', 100000, 1)]),
        ]:
            fixture.write_bytes(pak_bytes(entries))
            rejected(label, lambda: read_pak_member(fixture, 'progs.dat'))
        fixture.write_bytes(b'PACK')
        rejected('truncated PAK header', lambda: read_pak_member(fixture, 'progs.dat'))

    for name in ('jsnow_qc_baked.inc', 'pr_exec.c', 'pr_edict.c', 'gameplay-bake.json', 'original-progs.dat'):
        accepted('identical Mac/iOS preparation: ' + name,
                 digest(args.mac_bake / 'overlays' / name) == digest(args.ios_bake / 'overlays' / name))
    accepted('original PAK unchanged', digest(args.pak) == original_hash)
    source_paths = [Path(__file__).resolve(), ROOT/'Scripts/jsnow_qc_bake.py', args.source/'common/pr_comp.h']
    receipt = {
        'status': 'PHASE0_BAKE_INPUT_AND_REJECTION_CHECKS_VERIFIED',
        'checks': checks, 'checkCount': len(checks),
        'sourceSHA256': {str(p.resolve().relative_to(ROOT)): digest(p) for p in source_paths},
        'originalPakSHA256': original_hash,
        'originalProgramSHA256': hashlib.sha256(original).hexdigest(),
        'scope': 'Bounded QuakeC/PAK input profile and cross-target source identity; not all game execution paths',
        'phoneUsed': False, 'fps120Qualified': False,
    }
    (out/'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps({'status': receipt['status'], 'checks': len(checks)}))


if __name__ == '__main__':
    main()
