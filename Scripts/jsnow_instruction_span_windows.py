"""Pack captured bytes without cutting independently decoded instruction spans.

This is offline byte geometry, not decoding, code admission or guest execution.
The caller supplies authenticated spans and must separately qualify generated
code. Original operation/guard metadata is never returned or modified.
"""
from bisect import bisect_left, bisect_right
import re

import plan_jsnow_captured_frontiers as retained


def require(value, message):
    if not value:
        raise ValueError(message)


def pack(union, old_operations, instruction_rows, provenance):
    require(type(union) is list and union and retained.union_sources(union) == union,
            'canonical-source-union-required')
    require(type(old_operations) is dict, 'old-operation-map-required')
    require(type(instruction_rows) is list and 0 < len(instruction_rows) <= 256,
            'bounded-instruction-spans-required')
    require(type(provenance) is str and re.fullmatch('[0-9a-f]{64}', provenance),
            'provenance-digest-required')
    old_spans = retained.operation_spans(old_operations)
    starts = [lo for lo, _ in old_spans]
    maxima = []
    for _, hi in old_spans:
        maxima.append(max(hi, maxima[-1] if maxima else 0))
    source_starts = [lo for lo, _ in union]
    protected = dict(old_operations)
    rows = []
    for row in instruction_rows:
        require(type(row) is dict and set(row) == {'rva', 'bytes'}, 'instruction-span-fields')
        at, text = row['rva'], row['bytes']
        require(type(at) is int and at >= 0 and type(text) is str and
                re.fullmatch('[0-9a-f]+', text) and len(text) % 2 == 0,
                'canonical-instruction-span-required')
        data = bytes.fromhex(text)
        require(1 <= len(data) <= 15, 'instruction-span-length')
        end = at + len(data)
        source = bisect_right(source_starts, at) - 1
        require(source >= 0, 'instruction-outside-source')
        lo, raw = union[source]
        require(end <= lo + len(raw) and raw[at-lo:end-lo] == data,
                'instruction-bytes-not-complete-captured-span')
        index = bisect_left(starts, end) - 1
        while index >= 0 and maxima[index] > at:
            old_lo, old_hi = old_spans[index]
            if old_lo < end and at < old_hi:
                old = old_operations[str(old_lo)]
                exact = old_lo == at and old_hi == end and old['bytes'] == text
                boundary = (old_lo == at and old_hi < end and
                    old.get('control') == 'unsupported' and old.get('codeWindowBoundary') is True and
                    old.get('guardExpectedBytes') == old['bytes'] and text.startswith(old['bytes']))
                require(exact or boundary, 'new-span-overlaps-different-old-instruction')
            index -= 1
        rows.append((at, end))
        # This temporary map is used ONLY for interval packing. It is never a
        # replacement operation, a new byte guard or input to code preparation.
        protected[str(at)] = dict(length=len(data), bytes=text)
    rows.sort()
    require(all(a[1] <= b[0] for a, b in zip(rows, rows[1:])),
            'duplicate-or-overlapping-instruction-spans')
    windows = retained.aligned_windows(union, protected, provenance)
    require(0 < len(windows) <= retained.CAPS['maximumWindows'], 'window-count-cap')
    window_starts = [w['rva'] for w in windows]
    for lo, hi in rows:
        index = bisect_right(window_starts, lo) - 1
        require(index >= 0 and hi <= windows[index]['rva'] + len(bytes.fromhex(windows[index]['hex'])),
                'new-instruction-span-split')
    require(retained.union_sources([(w['rva'], bytes.fromhex(w['hex'])) for w in windows]) == union,
            'captured-source-union-changed')
    return windows
