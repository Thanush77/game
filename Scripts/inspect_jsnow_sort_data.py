#!/usr/bin/env python3
"""Read-only inventory of the existing Wine sort pack; no comparison runtime.

The schema is checked against the local Wine producer, consumer and winedump
sources, which are sealed in the output. This establishes data availability and
bounds only, never Windows equivalence or a supported guest API.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import uuid

ROOT = Path(__file__).resolve().parents[1]
WINE = ROOT / 'ThirdParty/downloads/madeira/wine'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(data):
    def span(offset, size, start=0, end=None):
        end = len(data) if end is None else end
        if not (start <= offset <= end and 0 <= size <= end - offset):
            raise ValueError(f'Out-of-range sort data: {offset}+{size} in {start}..{end}')
        return data[offset:offset + size]

    def unpack(fmt, offset):
        return struct.unpack(fmt, span(offset, struct.calcsize(fmt)))

    keys, cases, ctypes, ids = unpack('<4I', 0)
    if not (keys == 16 < cases < ctypes < ids < len(data)) or any(x % 4 for x in (keys, cases, ctypes, ids)):
        raise ValueError('Unrecognized sort pack sections')
    span(keys, 65536 * 4, keys, cases)
    version, guid_count = unpack('<2I', ids)
    if not 1 <= guid_count <= 1024:
        raise ValueError('Unexpected sort GUID count')
    guid_start = ids + 8
    span(guid_start, guid_count * 36)
    guids = []
    raw_guids = []
    exception_offsets = set()
    for i in range(guid_count):
        offset = guid_start + 36 * i
        raw = span(offset, 16)
        raw_guids.append(raw)
        flags, compression, exception, linguistic, casemap = unpack('<5I', offset + 16)
        if flags & ~0x71:
            raise ValueError('Unknown sort GUID flags')
        span(cases + 2 * casemap, 4, cases, ctypes)
        exception_offsets.update(x for x in (exception, linguistic) if x)
        guids.append({'guid': str(uuid.UUID(bytes_le=raw)), 'flags': flags,
                      'compression': compression, 'exception': exception,
                      'linguisticException': linguistic, 'caseMap': casemap})
    if raw_guids != sorted(set(raw_guids)):
        raise ValueError('Sort GUID search order or uniqueness differs')
    # Validate every page referenced by each non-default character-weight map.
    for exception in exception_offsets:
        offset = keys + 4 * exception
        span(offset, 256 * 4, keys, cases)
        for page in unpack('<256I', offset):
            span(keys + page * 4, 256 * 4, keys, cases)
    offset = guid_start + 36 * guid_count
    expansion_count, = unpack('<I', offset)
    span(offset + 4, 4 * expansion_count)
    offset += 4 + 4 * expansion_count
    compression_count, = unpack('<I', offset)
    if not 1 <= compression_count <= 1024:
        raise ValueError('Unexpected compression table count')
    headers = offset + 4
    payload = headers + 24 * compression_count
    span(headers, 24 * compression_count)
    ends = []
    rows = 0
    lengths = Counter()
    for i in range(compression_count):
        row = unpack('<I10H', headers + 24 * i)
        begin = payload + 2 * row[0]
        counts = row[3:]
        size = sum(count * (4 + 2 * ((n + 3) // 2 * 2)) for n, count in enumerate(counts))
        span(begin, size)
        ends.append(begin + size)
        rows += sum(counts)
        lengths.update({n + 2: count for n, count in enumerate(counts) if count})
    # UINT_MAX is the producer's explicit no-compression sentinel; the consumer
    # rejects that index before reading a compression record.
    if any(g['compression'] != 0xffffffff and g['compression'] >= compression_count for g in guids):
        raise ValueError('Sort GUID references unavailable compression table')
    offset = max(ends)
    multiple_count, = unpack('<I', offset)
    span(offset + 4, 2 * multiple_count)
    offset += 4 + ((2 * multiple_count + 3) // 4 * 4)
    jamo_count, = unpack('<I', offset)
    span(offset + 4, 8 * jamo_count)
    if offset + 4 + 8 * jamo_count != len(data):
        raise ValueError('Unexpected sort pack tail')
    base = unpack('<65536I', keys)
    return {'bytes': len(data), 'nlsVersion': hex(version),
            'sectionOffsets': {'keys': keys, 'caseMaps': cases, 'characterTypes': ctypes, 'sortIds': ids},
            'baseBmpWeights': len(base), 'baseScriptCounts': dict(sorted(Counter((x >> 8) & 255 for x in base).items())),
            'sortGuidCount': guid_count, 'sortGuids': guids,
            'uniqueExceptionMaps': len(exception_offsets), 'allReferencedExceptionPagesInBounds': True,
            'expansionCount': expansion_count, 'compressionTableCount': compression_count,
            'compressionRows': rows, 'compressionLengths': dict(sorted(lengths.items())),
            'multipleWeightCount': multiple_count, 'jamoRecords': jamo_count,
            'completeRuntimeFormatOrLocaleMappingValidated': False,
            'guestComparisonImplemented': False, 'windowsOracleExecuted': False,
            'gameExecuted': False, 'phoneUsed': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    sources = [Path(__file__), WINE / 'nls/sortdefault.nls',
               WINE / 'dlls/kernelbase/locale.c', WINE / 'dlls/kernel32/tests/locale.c',
               WINE / 'tools/winedump/nls.c', WINE / 'tools/make_unicode',
               WINE / 'LICENSE', WINE / 'COPYING.LIB']
    result = inventory(sources[1].read_bytes())
    result['sourceSHA256'] = {str(p.relative_to(ROOT)): sha(p) for p in sources}
    result['status'] = 'EXISTING_SORT_PACK_BOUNDS_AND_DATA_INVENTORY_NOT_COMPARESTRINGEX_QUALIFICATION'
    with args.output.open('x') as stream:
        stream.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: result[k] for k in ('status', 'bytes', 'sortGuidCount', 'compressionRows')}))


if __name__ == '__main__':
    main()
