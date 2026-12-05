#!/usr/bin/env python3
"""Build typed immutable comparison tables from pinned existing NLS data.

Original generator. Names/default inheritance follow the reviewed Wine model;
the source sorting file supplies only its explicit locale-to-GUID facts.
No executable code, network access or host locale calls are generated.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import uuid

ROOT = Path(__file__).resolve().parents[1]
WINE = ROOT / 'ThirdParty/downloads/madeira/wine'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build(reference):
    nls = WINE / 'nls/locale.nls'
    sorts = WINE / 'nls/sortdefault.nls'
    expected = {nls: '868e5d3a3f115c2649706f566f9741aa3e2c6927c10b3f07d5e4c76b0e403115',
                sorts: '2e58e6165d423c8764af40ebd30a9567e4ca710e230f93817e36df7bed3fd433',
                reference: '81fcfa1e5ed3e3a94d329959ff7d97d522ddf9d653d2c4d6ddcccc5cd4df663f'}
    for p, h in expected.items():
        if sha(p) != h:
            raise ValueError('Unreviewed collation data: ' + str(p))
    data = sorts.read_bytes()

    def read(fmt, at, buf=data):
        size = struct.calcsize('<' + fmt)
        if not 0 <= at <= len(buf) - size:
            raise ValueError('Out-of-bounds immutable NLS field')
        return struct.unpack_from('<' + fmt, buf, at)

    keys_at, cases_at, _, ids_at = read('4I', 0)
    version, count = read('2I', ids_at)
    if version != 0x60305 or count != 75:
        raise ValueError('Unreviewed NLS model version')
    keys = read(str((cases_at - keys_at) // 4) + 'I', keys_at)
    guids = [read('16s5I', ids_at + 8 + 36 * i) for i in range(count)]
    guid_ids = {str(uuid.UUID(bytes_le=g[0])): i for i, g in enumerate(guids)}
    at = ids_at + 8 + 36 * count
    expansions, = read('I', at)
    exp = [read('2H', at + 4 + 4 * i) for i in range(expansions)]
    at += 4 + 4 * expansions
    ncompr, = read('I', at)
    compr = [read('I10H', at + 4 + 24 * i) for i in range(ncompr)]
    payload = at + 4 + 24 * ncompr
    ends = [payload + 2 * c[0] + sum(n * (4 + 2 * ((i + 3) // 2 * 2)) for i, n in enumerate(c[3:])) for c in compr]
    end = max(ends)
    compression_data = read(str((end - payload) // 2) + 'H', payload)
    multiple, = read('I', end)
    at = end + 4 + ((2 * multiple + 3) // 4 * 4)
    njamo, = read('I', at)
    jamo = [read('8B', at + 4 + i * 8) for i in range(njamo)]
    if at + 4 + 8 * njamo != len(data):
        raise ValueError('Unrecognized NLS tail')
    for g in guids:
        if g[1] & ~0x71 or g[2] != 0xffffffff and g[2] >= ncompr:
            raise ValueError('Invalid sort descriptor')
    # Every character lookup used by the immutable maps is bounded. Expansion
    # chains must terminate and must have the left-hand leaf shape this engine
    # supports; reject data instead of looping or indexing arbitrary memory.
    maps = {0} | {g[i] for g in guids for i in (3, 4) if g[i]}
    longest = 0
    for exception in maps:
        def weight(ch):
            index = keys[exception + (ch >> 8)] + (ch & 255) if exception else ch
            if index >= len(keys):
                raise ValueError('Invalid weight page')
            return keys[index]
        if exception and exception + 256 > len(keys):
            raise ValueError('Invalid exception index')
        for page in range(256):
            if exception and keys[exception + page] + 256 > len(keys):
                raise ValueError('Invalid exception page')
        for ch in range(65536):
            value = weight(ch)
            if (value >> 8) & 255 != 2:
                continue
            index = (value >> 16) & 0x3fff
            seen = set()
            leaves = 1
            while True:
                if index >= len(exp) or index in seen:
                    raise ValueError('Invalid or cyclic expansion')
                seen.add(index)
                left, right = exp[index]
                if (weight(left) >> 8) & 255 == 2:
                    raise ValueError('Nested left expansion is outside engine model')
                leaves += 1
                value = weight(right)
                if (value >> 8) & 255 != 2:
                    break
                index = value >> 16
            longest = max(longest, leaves)
    if longest > 3:
        raise ValueError('Expansion exceeds bounded weight capacities')

    explicit = {}
    overrides = []
    part = section = group = sub = None
    sections = {'DEFAULT', 'RELEASE', 'REVERSEDIACRITICS', 'DOUBLECOMPRESSION', 'INVERSECASING',
                'MULTIPLEWEIGHTS', 'EXPANSION', 'COMPATIBILITY', 'COMPRESSION', 'EXCEPTION', 'JAMOSORT'}
    normalize = lambda s: s.lower().replace('_', '-')
    with reference.open(encoding='utf-8-sig') as f:
        for line in f:
            words = line.split(';', 1)[0].split()
            if not words:
                continue
            tag = words[0]
            if tag in ('SORTKEY', 'SORTTABLES'):
                part = tag
            elif tag in ('ENDSORTKEY', 'ENDSORTTABLES'):
                part = section = None
            elif tag in sections:
                section = tag
                group = None
            elif part == 'SORTTABLES' and tag == 'SORTGUID':
                if section != 'COMPRESSION' or sub or group is None:
                    group = words[1].lower()
                    sub = None
            elif part == 'SORTTABLES' and section == 'COMPRESSION' and tag in ('TWO', 'THREE', 'FOUR', 'FIVE', 'SIX', 'SEVEN', 'EIGHT'):
                sub = tag
            elif part == 'SORTTABLES' and tag == 'LOCALENAME':
                name = normalize(words[1])
                if name in explicit and explicit[name] != group:
                    # Compression GUIDs can share a table; later EXCEPTION
                    # sections select the locale's own descriptor. Preserve
                    # the producer's ordered override and report it explicitly.
                    overrides.append((name, explicit[name], group, section))
                explicit[name] = group

    locale_data = nls.read_bytes()
    u16 = lambda a: read('H', a, locale_data)[0]
    u32 = lambda a: read('I', a, locale_data)[0]
    header = u32(16)
    stride, n = u16(header + 34), u16(header + 40)
    rows, index, strings = (header + u32(header + off) for off in (36, 48, 64))

    def text(offset):
        at = strings + offset * 2
        size = u16(at)
        if size >= 85 or u16(at + 2 + size * 2):
            raise ValueError('Invalid locale name string')
        s = locale_data[at + 2:at + 2 + size * 2].decode('utf-16le')
        if not s.isascii() or any(not (c.isalnum() or c in '-_') for c in s):
            raise ValueError('Unsupported locale name alphabet')
        return normalize(s)

    entries = {}
    for i in range(n):
        at = index + i * 8
        name = text(u16(at))
        row = rows + u16(at + 2) * stride
        value = (u32(at + 4), text(u32(row)), text(u32(row + 0xb8)))
        if name in entries and entries[name] != value:
            raise ValueError('Ambiguous normalized locale name')
        entries[name] = value
    selected = {}
    for name in entries:
        current = name
        seen = set()
        while current:
            if current in seen:
                raise ValueError('Cyclic locale parent')
            seen.add(current)
            if current in explicit:
                break
            lcid, canonical, parent = entries[current]
            current = canonical if (lcid >> 16) & 15 else parent
            if current not in entries:
                raise ValueError('Unresolved locale parent: ' + current)
        selected[name] = guid_ids[explicit[current]] if current else guid_ids['00000001-57ee-1e5c-00b4-d0000bb1e11e']

    lines = ['/* Generated pinned Wine NLS data; see jsnow-collation/NOTICE.md. */']
    def array(ctype, name, values, width=12):
        lines.append(f'static const {ctype} {name}[]={{')
        for i in range(0, len(values), width):
            lines.append('  ' + ','.join(values[i:i + width]) + ',')
        lines.append('};')
    array('UINT', 'jn_sort_keys', [hex(x) for x in keys])
    array('struct sortguid', 'jn_sort_guids', ['{{{' + ','.join(hex(x) for x in g[0]) + '}},' + ','.join(hex(x) for x in g[1:]) + '}' for g in guids], 1)
    array('struct sort_expansion', 'jn_sort_expansions', ['{{%d,%d}}' % x for x in exp])
    array('struct sort_compression', 'jn_sort_compressions', ['{%d,%d,%d,{%s}}' % (*c[:3], ','.join(map(str, c[3:]))) for c in compr], 1)
    lines.append('_Alignas(4) static const WCHAR jn_sort_compression_data[]={')
    for i in range(0, len(compression_data), 16):
        lines.append('  ' + ','.join(hex(x) for x in compression_data[i:i + 16]) + ',')
    lines.append('};')
    array('struct jamo_sort', 'jn_sort_jamo', ['{%d,%d,%d,%d,%d,{%s}}' % (*j[:5], ','.join(map(str, j[5:]))) for j in jamo], 1)
    lines.append('static const struct { const UINT *keys;const struct sort_expansion *expansions;UINT compr_count;const struct sort_compression *compressions;const WCHAR *compr_data;const struct jamo_sort *jamo; } sort={jn_sort_keys,jn_sort_expansions,%d,jn_sort_compressions,jn_sort_compression_data,jn_sort_jamo};' % ncompr)
    lines.append('static const struct { const char *name;unsigned sort; } jn_sort_names[]={')
    lines += ['{%s,%d},' % (json.dumps(name), selected[name]) for name in sorted(selected)]
    lines.append('};')
    return '\n'.join(lines) + '\n', {'nlsVersion': hex(version), 'localeNames': len(selected),
           'sortGuids': len(guids), 'maximumExpansionLeaves': longest,
           'orderedMappingOverrides': overrides,
           'sourceSHA256': {str(p.relative_to(ROOT)): h for p, h in expected.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    source, summary = build(args.reference.resolve())
    with args.output.open('x') as f:
        f.write(source)
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
