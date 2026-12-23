#!/usr/bin/env python3
"""Generate sparse immutable casing data from pinned existing Wine NLS bytes.

Original generator; expands encoded pages independently of the raw oracle.
No host locale, Unicode case conversion, remote input or executable is used.
Retain Wine/Unicode data provenance and corresponding source on distribution;
see ThirdParty/licenses/jsnow-collation/NOTICE.md and Wine COPYING.LIB.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]
SORT = ROOT / 'ThirdParty/downloads/madeira/wine/nls/sortdefault.nls'
SORT_SHA256 = '2e58e6165d423c8764af40ebd30a9567e4ca710e230f93817e36df7bed3fd433'


def build(data):
    if hashlib.sha256(data).hexdigest() != SORT_SHA256:
        raise ValueError('Unreviewed immutable casing input')
    keys, cases, ctypes, ids = struct.unpack_from('<4I', data)
    if (keys, cases, ctypes, ids) != (16, 1497104, 1537144, 1546976):
        raise ValueError('Unexpected pinned casing sections')
    version, guid_count = struct.unpack_from('<2I', data, ids)
    if (version, guid_count) != (0x60305, 75):
        raise ValueError('Unexpected pinned sort descriptors')
    raw = struct.unpack('<20020H', data[cases:ctypes])
    all_pairs = []
    descriptors = []
    by_block = {}
    block = 0
    while block < len(raw):
        if raw[block] != 1:
            raise ValueError('Unexpected casing block version')
        upper_size = raw[block + 1]
        lower_at = block + 1 + upper_size
        if upper_size < 257 or lower_at >= len(raw):
            raise ValueError('Invalid encoded upper size')
        lower_size = raw[lower_at]
        block_end = lower_at + lower_size
        if lower_size < 257 or block_end > len(raw):
            raise ValueError('Invalid encoded lower size')
        by_block[block] = (len(descriptors), len(descriptors) + 1)
        for begin, end in ((block + 2, lower_at), (lower_at + 1, block_end)):
            table = raw[begin:end]
            high_planes = int(table[0] >= 1280)
            header_words = 1280 if high_planes else 256
            if len(table) < header_words:
                raise ValueError('Incomplete compressed case header')

            def row(offset, length):
                if offset < header_words or offset > len(table) - length:
                    raise ValueError('Compressed case row escapes its own table')
                return table[offset:offset + length]

            pairs = []
            # Expand complete BMP nibble rows; unlike the inspector, no lookup
            # computes three indices independently for each queried character.
            for page, middle_at in enumerate(table[:256]):
                for nibble, leaf_at in enumerate(row(middle_at, 16)):
                    base = (page << 8) | (nibble << 4)
                    for low, delta in enumerate(row(leaf_at, 16)):
                        source = base | low
                        target = (source + delta) & 0xffff
                        if source != target:
                            pairs.append((source, target))
            if high_planes:
                # A high surrogate chooses one of 1,024 rows. Its paired low
                # surrogate chooses a 32-delta leaf. Deltas are uint32, not int16.
                for high, middle_at in enumerate(table[256:1280]):
                    for low_block, leaf_at in enumerate(row(middle_at, 32)):
                        values = row(leaf_at, 64)
                        base = 0x10000 + (high << 10) + (low_block << 5)
                        for low in range(32):
                            source = base + low
                            delta = values[2 * low] | (values[2 * low + 1] << 16)
                            target = (source + delta) & 0xffffffff
                            if source != target:
                                pairs.append((source, target))
            for source, target in pairs:
                if target > 0x10ffff or (not 0xd800 <= source <= 0xdfff and 0xd800 <= target <= 0xdfff):
                    raise ValueError('Invalid mapped scalar')
            if pairs != sorted(set(pairs)):
                raise ValueError('Duplicate/out-of-order sparse case input')
            descriptors.append((len(all_pairs), len(pairs), high_planes))
            all_pairs.extend(pairs)
        block = block_end
    if block != len(raw) or list(by_block) != [0, 6612, 13311] or len(descriptors) != 6:
        raise ValueError('Pinned case block model differs')
    guid_maps = []
    for i in range(guid_count):
        word_offset, = struct.unpack_from('<I', data, ids + 8 + 36 * i + 32)
        if word_offset not in by_block:
            raise ValueError('GUID case offset does not select a whole block')
        guid_maps.append(by_block[word_offset])
    lines = [
        '/* Generated pinned Wine NLS casing data. Do not hand-edit.',
        ' * Source: ThirdParty/downloads/madeira/wine/nls/sortdefault.nls',
        ' * SHA256: ' + SORT_SHA256,
        ' * Retain generator, upstream corresponding source/licenses and',
        ' * ThirdParty/licenses/jsnow-collation/NOTICE.md on distribution.',
        ' * Data oracle only: no Windows parity or game qualification implied.',
        ' */',
        'typedef struct { uint32_t source,target; } JNCasingPair;',
        'static const JNCasingPair jn_casing_pairs[]={',
    ]
    lines.extend('  {0x%x,0x%x},' % pair for pair in all_pairs)
    lines.extend(('};', 'typedef struct { uint32_t first,count; unsigned high_planes; } JNCasingMap;',
                  'static const JNCasingMap jn_casing_maps[]={'))
    lines.extend('  {%d,%d,%d},' % item for item in descriptors)
    lines.extend(('};', 'static const uint8_t jn_casing_sort_map[75][2]={'))
    lines.extend('  {%d,%d},' % pair for pair in guid_maps)
    lines.extend(('};', 'static const uint8_t jn_casing_standard_map[2]={0,1};'))
    source = '\n'.join(lines) + '\n'
    return source, {'rawSHA256': SORT_SHA256, 'maps': len(descriptors),
                    'pairs': len(all_pairs), 'sortGuids': guid_count,
                    'descriptors': descriptors, 'runtimeDataBytes': len(all_pairs) * 8 + 6 * 12 + 75 * 2 + 2,
                    'nativeWindowsOracleExecuted': False, 'gameExecuted': False, 'phoneUsed': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Output must be fresh')
    source, result = build(SORT.read_bytes())
    with args.output.open('x') as stream:
        stream.write(source)
    result['generatedSHA256'] = hashlib.sha256(source.encode()).hexdigest()
    result['generatorSHA256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    print(json.dumps(result))


if __name__ == '__main__':
    main()
