#!/usr/bin/env python3
"""Independently inspect pinned Wine casing tables, without host Unicode casing.

This reader follows each encoded index at lookup time. The runtime data builder
is deliberately separate and expands whole encoded pages instead. These tables
are a pinned Wine data oracle, not a native Windows behavioral oracle, a guest
API qualification, or evidence of game execution.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import uuid

ROOT = Path(__file__).resolve().parents[1]
WINE = ROOT / 'ThirdParty/downloads/madeira/wine'
SORT = WINE / 'nls/sortdefault.nls'
SORT_SHA256 = '2e58e6165d423c8764af40ebd30a9567e4ca710e230f93817e36df7bed3fd433'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class CasingOracle:
    """Bound every raw table read, including per-table length-prefix boundaries."""
    def __init__(self, data):
        # Mutated test inputs may be bytearrays; snapshot them so subsequent
        # caller mutation cannot change the bytes being inspected, and UUID
        # receives its documented immutable bytes input.
        data = bytes(data)
        self.data = data
        if len(data) < 16:
            raise ValueError('Truncated NLS header')
        keys, cases, ctypes, ids = struct.unpack_from('<4I', data)
        if not (keys == 16 < cases < ctypes < ids < len(data)):
            raise ValueError('Invalid NLS section bounds')
        if any(x & 3 for x in (keys, cases, ctypes, ids)):
            raise ValueError('Unaligned NLS section')
        self.case_offset = cases
        self.case_end = ctypes
        self.words = struct.unpack('<' + str((ctypes - cases) // 2) + 'H', data[cases:ctypes])
        self.blocks = []
        self.maps = []
        at = 0
        while at < len(self.words):
            start = at
            if len(self.words) - start < 3 or self.words[start] != 1:
                raise ValueError('Unknown/truncated case block version')
            upper_length = self.words[start + 1]
            lower_prefix = start + 1 + upper_length
            if upper_length < 257 or lower_prefix >= len(self.words):
                raise ValueError('Upper table length escapes case section')
            lower_length = self.words[lower_prefix]
            end = lower_prefix + lower_length
            if lower_length < 257 or end > len(self.words):
                raise ValueError('Lower table length escapes case section')
            pair = []
            for direction, first, last in (('upper', start + 2, lower_prefix),
                                            ('lower', lower_prefix + 1, end)):
                table = self.words[first:last]
                high = table[0] >= 0x500
                if len(table) < (1280 if high else 256):
                    raise ValueError('Truncated case-map index header')
                pair.append(len(self.maps))
                self.maps.append({'direction': direction, 'blockWordOffset': start,
                                  'dataWordOffset': first, 'words': table,
                                  'highPlanes': high})
            self.blocks.append({'wordOffset': start,
                                'absoluteByteOffset': cases + 2 * start,
                                'upperLengthIncludingPrefix': upper_length,
                                'lowerLengthIncludingPrefix': lower_length,
                                'endWordOffset': end, 'mapIndices': pair})
            at = end
        if not self.blocks or at != len(self.words):
            raise ValueError('Unexpected case section tail')
        if ids > len(data) - 8:
            raise ValueError('Truncated sort ID header')
        self.version, count = struct.unpack_from('<2I', data, ids)
        if not 1 <= count <= 1024 or count > (len(data) - ids - 8) // 36:
            raise ValueError('Truncated sort GUID descriptors')
        by_offset = {b['wordOffset']: b['mapIndices'] for b in self.blocks}
        self.guids = []
        raw_ids = []
        for i in range(count):
            row = ids + 8 + 36 * i
            raw = data[row:row + 16]
            offset = struct.unpack_from('<I', data, row + 32)[0]
            if offset not in by_offset:
                raise ValueError('Sort GUID does not reference a complete case block')
            self.guids.append({'index': i, 'guid': str(uuid.UUID(bytes_le=raw)),
                               'caseMapWordOffset': offset, 'mapIndices': by_offset[offset]})
            raw_ids.append(raw)
        if raw_ids != sorted(set(raw_ids)):
            raise ValueError('Sort GUID order/uniqueness differs')

    @staticmethod
    def word(table, index):
        if not 0 <= index < len(table):
            raise ValueError('Case lookup escapes its individual encoded table')
        return table[index]

    def lookup(self, map_index, codepoint):
        if not 0 <= map_index < len(self.maps) or not 0 <= codepoint <= 0x10ffff:
            raise ValueError('Invalid case lookup input')
        entry = self.maps[map_index]
        table = entry['words']
        w = self.word
        if codepoint < 0x10000:
            level2 = w(table, codepoint >> 8) + ((codepoint >> 4) & 15)
            delta = w(table, w(table, level2) + (codepoint & 15))
            return (codepoint + delta) & 0xffff
        if not entry['highPlanes']:
            raise ValueError('Supplementary scalar requires a high-plane map')
        high = 0xd800 + ((codepoint - 0x10000) >> 10)
        low = 0xdc00 + ((codepoint - 0x10000) & 0x3ff)
        middle = w(table, 256 + high - 0xd800) + ((low >> 5) & 31)
        offset = w(table, middle) + 2 * (low & 31)
        delta = w(table, offset) | (w(table, offset + 1) << 16)
        return (codepoint + delta) & 0xffffffff

    def map_utf16(self, map_index, units, byte_reverse=False):
        if any(not 0 <= x <= 0xffff for x in units):
            raise ValueError('UTF-16 unit outside WORD')
        result = []
        at = 0
        while at < len(units):
            value = units[at]
            if (self.maps[map_index]['highPlanes'] and 0xd800 <= value <= 0xdbff
                    and at + 1 < len(units) and 0xdc00 <= units[at + 1] <= 0xdfff):
                value = 0x10000 + ((value - 0xd800) << 10) + units[at + 1] - 0xdc00
                at += 1
            value = self.lookup(map_index, value)
            if value > 0x10ffff:
                raise ValueError('Case mapping produces an invalid Unicode value')
            if value >= 0x10000:
                result.extend((0xd800 + ((value - 0x10000) >> 10),
                               0xdc00 + ((value - 0x10000) & 1023)))
            else:
                result.append(value)
            at += 1
        return [((x & 255) << 8) | (x >> 8) for x in result] if byte_reverse else result


# Fixed literals: the existing kernel32 casing fixtures explicitly cover dotted
# I, dotless I and Deseret. ASCII, surrogate and emoji literals also independently
# establish identity/unit handling. These are not Python .upper()/.lower() data.
EXAMPLES = (
    (0, 0x0069, 0x0049), (1, 0x0049, 0x0069),
    (0, 0x0131, 0x0131), (1, 0x0130, 0x0130),
    (2, 0x0069, 0x0049), (3, 0x0049, 0x0069),
    (2, 0x0131, 0x0049), (3, 0x0130, 0x0069),
    (4, 0x0069, 0x0130), (5, 0x0049, 0x0131),
    (4, 0x0131, 0x0049), (5, 0x0130, 0x0069),
    (0, 0x10431, 0x10409), (1, 0x10418, 0x10440),
    (2, 0x10431, 0x10409), (3, 0x10418, 0x10440),
    (4, 0x10431, 0x10409), (5, 0x10418, 0x10440),
    (0, 0x1f600, 0x1f600), (1, 0x0000, 0x0000),
    (0, 0xd800, 0xd800), (1, 0xdfff, 0xdfff),
)


def check_examples(oracle):
    if [b['wordOffset'] for b in oracle.blocks] != [0, 6612, 13311]:
        raise ValueError('Fixed examples require the pinned three-block model')
    examples = []
    for index, source, expected in EXAMPLES:
        actual = oracle.lookup(index, source)
        if actual != expected:
            raise ValueError(f'Fixed case example differs: map {index}, U+{source:04X}')
        examples.append({'mapIndex': index, 'source': source, 'expected': expected})
    utf16 = [
        (0, [0xd801, 0xdc31], False, [0xd801, 0xdc09]),
        (1, [0xd801, 0xdc18], False, [0xd801, 0xdc40]),
        (0, [0xd800, 0x0069, 0xdc00], False, [0xd800, 0x0049, 0xdc00]),
        (0, [0xdc00, 0xd800], False, [0xdc00, 0xd800]),
        (4, [0x0069, 0xd801, 0xdc31, 0], True, [0x3001, 0x01d8, 0x09dc, 0]),
    ]
    for index, source, reverse, expected in utf16:
        if oracle.map_utf16(index, source, reverse) != expected:
            raise ValueError('Fixed UTF-16/byte-reversal example differs')
    return examples, [{'mapIndex': i, 'sourceUnits': s, 'byteReverse': b, 'expectedUnits': e}
                      for i, s, b, e in utf16]


def inspect(data, generated=None):
    oracle = CasingOracle(data)
    examples, utf16 = check_examples(oracle)
    maps = []
    observed_pairs = []
    for i, entry in enumerate(oracle.maps):
        changes = []
        widths = Counter()
        largest = 0
        surrogate_changes = 0
        for source in range(0x110000 if entry['highPlanes'] else 0x10000):
            target = oracle.lookup(i, source)
            if target > 0x10ffff or (not 0xd800 <= source <= 0xdfff and 0xd800 <= target <= 0xdfff):
                raise ValueError('Mapping of valid scalar produces invalid scalar')
            largest = max(largest, target)
            if source != target:
                changes.append((source, target))
                widths[f'{1 if source < 0x10000 else 2}-to-{1 if target < 0x10000 else 2}'] += 1
                surrogate_changes += int(0xd800 <= source <= 0xdfff)
        observed_pairs.append(changes)
        digest = hashlib.sha256(b''.join(struct.pack('<II', *p) for p in changes)).hexdigest()
        maps.append({k: entry[k] for k in ('direction', 'blockWordOffset', 'dataWordOffset', 'highPlanes')}
                    | {'index': i, 'encodedWords': len(entry['words']), 'checkedInputs': 0x110000,
                       'nonidentityPairs': len(changes), 'nonidentityWidthCounts': dict(widths),
                       'unpairedSurrogateChanges': surrogate_changes, 'maximumTargetValue': largest,
                       'pairLittleEndianSHA256': digest, 'allReferencedTableReadsBounded': True,
                       'validScalarOutputsValid': True})
    result = {'bytes': len(data), 'nlsVersion': hex(oracle.version),
              'caseSectionByteRange': [oracle.case_offset, oracle.case_end],
              'caseSectionWords': len(oracle.words), 'caseBlocks': oracle.blocks, 'maps': maps,
              'sortGuidCount': len(oracle.guids), 'sortGuids': oracle.guids,
              'guidCaseMapCounts': dict(Counter(g['caseMapWordOffset'] for g in oracle.guids)),
              'fixedScalarExamples': examples, 'fixedUtf16Examples': utf16,
              'nativeWindowsOracleExecuted': False, 'guestLCMapStringExQualified': False,
              'gameExecuted': False, 'phoneUsed': False, 'performanceQualified': False}
    if generated is not None:
        source = generated.read_text()
        pairs_match = re.search(r'jn_casing_pairs\[\]\s*=\s*\{(.*?)\n\};', source, re.S)
        maps_match = re.search(r'jn_casing_maps\[\]\s*=\s*\{(.*?)\n\};', source, re.S)
        guids_match = re.search(r'jn_casing_sort_map\[75\]\[2\]\s*=\s*\{(.*?)\n\};', source, re.S)
        standard_match = re.search(r'jn_casing_standard_map\[2\]\s*=\s*\{(\d+),(\d+)\}', source)
        if not all((pairs_match, maps_match, guids_match, standard_match)):
            raise ValueError('Generated sparse interface missing')
        number = r'(0x[0-9a-fA-F]+|[0-9]+)'
        pair_rows = [tuple(int(x, 0) for x in row) for row in re.findall(r'\{' + number + ',' + number + r'\}', pairs_match[1])]
        descriptors = [tuple(int(x, 0) for x in row) for row in re.findall(r'\{' + number + ',' + number + ',' + number + r'\}', maps_match[1])]
        guid_rows = [tuple(int(x, 0) for x in row) for row in re.findall(r'\{' + number + ',' + number + r'\}', guids_match[1])]
        if len(descriptors) != len(observed_pairs) or len(guid_rows) != 75 or tuple(map(int, standard_match.groups())) != (0, 1):
            raise ValueError('Generated descriptor dimensions differ')
        position = 0
        for i, (first, count, high) in enumerate(descriptors):
            if first != position or count != len(observed_pairs[i]) or high != int(oracle.maps[i]['highPlanes']):
                raise ValueError('Generated sparse map span/capability differs')
            if pair_rows[first:first + count] != observed_pairs[i]:
                raise ValueError('Generated sparse map differs from independent raw oracle')
            position += count
        if position != len(pair_rows) or guid_rows != [tuple(g['mapIndices']) for g in oracle.guids]:
            raise ValueError('Generated pair tail or GUID map differs')
        result['generatedDataSHA256'] = sha(generated)
        result['generatedSparseDataExhaustivelyMatchesRaw'] = True
        result['generatedPairCount'] = len(pair_rows)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--generated', type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Output must be fresh')
    if sha(SORT) != SORT_SHA256:
        raise ValueError('Unreviewed raw casing data')
    result = inspect(SORT.read_bytes(), args.generated)
    sources = [Path(__file__), SORT, WINE / 'dlls/kernelbase/locale.c',
               WINE / 'dlls/kernel32/tests/locale.c', WINE / 'tools/make_unicode',
               WINE / 'tools/winedump/nls.c', WINE / 'LICENSE', WINE / 'COPYING.LIB',
               ROOT / 'ThirdParty/licenses/jsnow-collation/NOTICE.md',
               ROOT / 'Scripts/build_jsnow_casing_data.py',
               ROOT / 'Tests/JsnowCasingDataChecks.py']
    result['sourceSHA256'] = {str(p.relative_to(ROOT)): sha(p) for p in sources}
    result['status'] = 'PINNED_RAW_CASING_BOUNDS_AND_DATA_NOT_WINDOWS_OR_GAME_QUALIFICATION'
    with args.output.open('x') as stream:
        stream.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: result[k] for k in ('status', 'sortGuidCount', 'guidCaseMapCounts')}))


if __name__ == '__main__':
    main()
