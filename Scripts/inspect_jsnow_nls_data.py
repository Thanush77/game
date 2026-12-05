#!/usr/bin/env python3
"""Inventory the existing Wine locale data; no runtime/export or game execution.

Original read-only format inspector. Field offsets are documented by Wine's
winternl.h and make_unicode producer; this does not copy a locale engine or
claim that Wine's dataset equals a particular Windows installation.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]
WINE = ROOT / 'ThirdParty/downloads/madeira/wine'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    source = WINE / 'nls/locale.nls'
    data = source.read_bytes()

    def field(at, code):
        size = struct.calcsize('<' + code)
        if at < 0 or at > len(data) - size:
            raise ValueError('NLS field outside file')
        return struct.unpack_from('<' + code, data, at)[0]

    def extent(at, count, size):
        if at < 0 or count < 0 or size < 0 or at > len(data) or count * size > len(data) - at:
            raise ValueError('NLS array outside file')

    locale = field(16, 'I')
    if field(locale + 8, 'I') != 7 or field(locale + 12, 'I') != 0x5344534e:
        raise ValueError('Unknown locale format; do not guess')
    count, stride = field(locale + 32, 'H'), field(locale + 34, 'H')
    rows = locale + field(locale + 36, 'I')
    names = field(locale + 40, 'H')
    index = locale + field(locale + 48, 'I')
    strings = locale + field(locale + 64, 'I')
    if stride < 328 or not count or not names:
        raise ValueError('Invalid locale record layout')
    extent(rows, count, stride);extent(index, names, 8)
    records = [];aliases = 0;seen = set()
    for i in range(names):
        item = index + i * 8
        text, row, lcid = field(item, 'H'), field(item + 2, 'H'), field(item + 4, 'I')
        if row >= count:
            raise ValueError('Invalid locale row reference')
        start = strings + 2 * text
        length = field(start, 'H')
        if length >= 85 or field(start + 2 + 2 * length, 'H'):
            raise ValueError('Invalid length-prefixed locale name')
        extent(start + 2, length, 2)
        name = data[start + 2:start + 2 + length * 2].decode('utf-16le', errors='strict')
        if not name.isascii() or any(not (c.isalnum() or c in '-_') for c in name) or name in seen:
            raise ValueError('Unknown or duplicate locale name')
        seen.add(name)
        if lcid & 0x80000000:
            aliases += 1;continue
        specific = field(rows + row * stride + 24, 'H')
        if specific not in (0, 1):
            raise ValueError('Unknown neutral/specific classification')
        flags = 4 if ((lcid >> 16) & 15) or '_' in name else 1 | (32 if specific else 16)
        records.append({'name': name, 'flags': flags, 'lcid': hex(lcid), 'row': row})
    sources = [source, WINE / 'include/winternl.h', WINE / 'dlls/kernelbase/locale.c',
               WINE / 'dlls/kernel32/tests/locale.c', WINE / 'tools/make_unicode', WINE / 'COPYING.LIB']
    result = {'status': 'EXISTING_LOCALE_DATA_INVENTORIED_NOT_RUNTIME_OR_WINDOWS_OR_GAMEPLAY_QUALIFICATION',
              'inspectorSHA256': sha(Path(__file__)),
              'sourceSHA256': {str(p.relative_to(ROOT)): sha(p) for p in sources},
              'dataBytes': len(data), 'localeRows': count, 'nameIndexEntries': names,
              'skippedAliases': aliases, 'enumerationEntries': len(records),
              'flagsCounts': dict(Counter(str(r['flags']) for r in records)),
              'maximumNameCharacters': max(len(r['name']) for r in records),
              'records': records,
              'dataAttribution': 'Existing Wine-generated NLS data; preserve Wine/Unicode/CLDR source and notices before redistribution',
              'datasetEqualsSpecificWindowsInstallation': False, 'callbackDeliveryImplemented': False,
              'newExportPublished': False, 'phoneUsed': False, 'gameplayQualified': False}
    output = args.output.resolve();output.relative_to(ROOT / 'Reports/local')
    with output.open('x') as stream:
        stream.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: value for key, value in result.items() if key not in ('records', 'sourceSHA256')}))


if __name__ == '__main__':
    main()
