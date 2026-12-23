#!/usr/bin/env python3
"""Read-only inventory for a possible date/time compatibility requirement.

This consumes the exact existing Wine locale pack, not user supplied files.
It adds no runtime data, exported API, date formatter or game execution.
Offsets follow the retained winternl.h, locale.c and make_unicode producer.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]
WINE = ROOT / 'ThirdParty/downloads/madeira/wine'
PACK_SHA = '868e5d3a3f115c2649706f566f9741aa3e2c6927c10b3f07d5e4c76b0e403115'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    source = WINE / 'nls/locale.nls'
    if sha(source) != PACK_SHA:
        raise ValueError('Only the pinned existing pack is admitted')
    data = source.read_bytes()

    def extent(at, count, width):
        if at < 0 or count < 0 or width <= 0 or at > len(data) or count * width > len(data) - at:
            raise ValueError('Referenced NLS extent is outside the pack')

    def value(at, code='I'):
        extent(at, 1, struct.calcsize('<' + code))
        return struct.unpack_from('<' + code, data, at)[0]

    header = value(16)
    if value(header + 8) != 7 or value(header + 12) != 0x5344534e:
        raise ValueError('Unrecognized existing locale layout')
    count, stride = value(header + 32, 'H'), value(header + 34, 'H')
    rows = header + value(header + 36)
    names_count, names_at = value(header + 40, 'H'), header + value(header + 48)
    calendars_count, calendar_stride = value(header + 56, 'H'), value(header + 58, 'H')
    calendars_at, strings = header + value(header + 60), header + value(header + 64)
    if stride != 0x148 or calendar_stride != 0x48:
        raise ValueError('Record layouts differ from the inspected producer')
    extent(rows, count, stride)
    extent(names_at, names_count, 8)
    extent(calendars_at, calendars_count, calendar_stride)

    def units(index):
        at = strings + 2 * index
        n = value(at, 'H')
        extent(at + 2, n + 1, 2)
        if value(at + 2 + 2 * n, 'H'):
            raise ValueError('Length-prefixed string lacks its terminal NUL')
        return list(struct.unpack_from('<' + str(n) + 'H', data, at + 2))

    def text(index):
        return b''.join(x.to_bytes(2, 'little') for x in units(index)).decode('utf-16le', errors='strict')

    def array(index):
        at = strings + 2 * index
        n = value(at, 'H')
        extent(at + 2, n, 4)
        return [text(value(at + 2 + 4 * i)) for i in range(n)]

    arrays = {
        'shortDates': 0x5c, 'longDates': 0x60, 'yearMonths': 0x64,
        'monthDays': 0x140, 'times': 0x58, 'shortTimes': 0x118,
        'daysMondayFirst': 0xbc, 'abbreviatedDaysMondayFirst': 0xc0,
        'months': 0xc4, 'abbreviatedMonths': 0xc8,
        'genitiveMonths': 0xcc, 'abbreviatedGenitiveMonths': 0xd0,
    }
    records = []
    for i in range(count):
        at = rows + i * stride
        rec = {'row': i, 'canonicalName': text(value(at)),
               'calendarIds': units(value(at + 0x7c)),
               'readingLayout': value(at + 0xe2, 'H'),
               'era': text(value(at + 0x108)), 'abbreviatedEra': text(value(at + 0x10c)),
               'am': text(value(at + 0x4c)), 'pm': text(value(at + 0x50))}
        for name, offset in arrays.items():
            rec[name] = array(value(at + offset))
        for key in ('daysMondayFirst', 'abbreviatedDaysMondayFirst'):
            if len(rec[key]) != 7:
                raise ValueError('Unexpected day-name cardinality')
        for key in ('months', 'abbreviatedMonths'):
            if len(rec[key]) != 13:
                raise ValueError('Unexpected month-name cardinality')
        for key in ('genitiveMonths', 'abbreviatedGenitiveMonths'):
            if len(rec[key]) not in (0, 13):
                raise ValueError('Unexpected optional genitive cardinality')
        if not rec['calendarIds'] or any(x < 1 or x > calendars_count for x in rec['calendarIds']):
            raise ValueError('Unknown referenced calendar')
        if rec['readingLayout'] not in (0, 1, 2, 3):
            raise ValueError('Unknown reading layout')
        if any(not rec[x] for x in ('shortDates', 'longDates', 'yearMonths', 'monthDays', 'times')):
            raise ValueError('Missing required pattern array')
        records.append(rec)

    names = []
    seen = set()
    for i in range(names_count):
        at = names_at + 8 * i
        name, row, lcid = text(value(at, 'H')), value(at + 2, 'H'), value(at + 4)
        folded = name.lower().replace('_', '-')
        if row >= count or folded in seen:
            raise ValueError('Invalid or ambiguous name-to-row mapping')
        seen.add(folded)
        names.append({'name': name, 'row': row, 'lcid': hex(lcid), 'alias': bool(lcid & 0x80000000)})

    sources = [source, WINE / 'include/winternl.h', WINE / 'dlls/kernelbase/locale.c',
               WINE / 'dlls/kernel32/tests/locale.c', WINE / 'tools/make_unicode', WINE / 'COPYING.LIB']
    result = {
        'status': 'PINNED_DATE_TIME_METADATA_INVENTORIED_NOT_FORMATTER_OR_WINDOWS_OR_GTA_QUALIFICATION',
        'inspectorSHA256': sha(Path(__file__)),
        'sourceSHA256': {str(p.relative_to(ROOT)): sha(p) for p in sources},
        'dataBytes': len(data), 'localeRows': count, 'nameIndexEntries': names_count,
        'calendarRecords': calendars_count,
        'defaultCalendarCounts': dict(Counter(str(r['calendarIds'][0]) for r in records)),
        'readingLayoutCounts': dict(Counter(str(r['readingLayout']) for r in records)),
        'genitiveMonthRows': sum(bool(r['genitiveMonths']) for r in records),
        'maximumDatePatternUnits': max(len(s.encode('utf-16le')) // 2 for r in records
                                       for key in ('shortDates', 'longDates', 'yearMonths', 'monthDays') for s in r[key]),
        'nameToRow': names, 'records': records,
        'formattingImplemented': False, 'calendarConversionImplemented': False,
        'newExportPublished': False, 'windowsOracleExecuted': False,
        'phoneUsed': False, 'gameplayQualified': False,
    }
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    with out.open('x') as f:
        f.write(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k not in ('sourceSHA256', 'nameToRow', 'records')}))


if __name__ == '__main__':
    main()
