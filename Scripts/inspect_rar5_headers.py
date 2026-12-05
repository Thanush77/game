#!/usr/bin/env python3
"""Read RAR5 quick-open metadata, never extract or execute archive contents.

Input: a local byte range beginning at the QO service header, plus its
absolute offset in the original archive. A quick-open index may be partial;
its checksums do not establish archive payload integrity or authenticity.
Format: https://www.rarlab.com/technote.htm
"""
import argparse
import json
import struct
import zlib
from pathlib import Path


class Reader:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def take(self, count):
        if count < 0 or count > len(self.data) - self.pos:
            raise ValueError("Truncated metadata")
        result = self.data[self.pos:self.pos + count]
        self.pos += count
        return result

    def vint(self):
        value = 0
        for shift in range(0, 70, 7):
            byte = self.take(1)[0]
            value |= (byte & 127) << shift
            if byte < 128:
                if value >= 1 << 64:
                    raise ValueError("Oversized integer")
                return value
        raise ValueError("Unterminated integer")


def checked_block(reader):
    crc = struct.unpack("<I", reader.take(4))[0]
    start = reader.pos
    size = reader.vint()
    if size > 2 * 1024 * 1024:
        raise ValueError("Metadata exceeds 2 MiB")
    data = reader.take(size)
    if zlib.crc32(reader.data[start:reader.pos]) != crc:
        raise ValueError("Metadata CRC mismatch")
    return Reader(data)


def header(reader):
    begin = reader.pos
    body = checked_block(reader)
    kind, flags = body.vint(), body.vint()
    extra_size = body.vint() if flags & 1 else 0
    packed_size = body.vint() if flags & 2 else 0
    result = dict(type=kind, flags=flags, headerBytes=reader.pos - begin,
                  packedBytes=packed_size)
    if kind in (2, 3):
        file_flags, unpacked, attributes = body.vint(), body.vint(), body.vint()
        if file_flags & 2:
            body.take(4)
        if file_flags & 4:
            result["dataCRC32"] = f"{struct.unpack('<I', body.take(4))[0]:08x}"
        compression, host = body.vint(), body.vint()
        name = body.take(body.vint()).decode("utf-8")
        result.update(name=name, unpackedBytes=unpacked,
                      unpackedSizeKnown=not bool(file_flags & 8),
                      folder=bool(file_flags & 1), solid=bool(compression & 64),
                      compressionMethod=(compression >> 7) & 7,
                      compressionInfo=compression, hostOS=host,
                      attributes=attributes)
    if extra_size > len(body.data) - body.pos:
        raise ValueError("Extra records overlap header fields")
    extra = Reader(body.data[len(body.data) - extra_size:]) if extra_size else Reader(b"")
    types = []
    while extra.pos < len(extra.data):
        record = Reader(extra.take(extra.vint()))
        types.append(record.vint())
    result["extraTypes"] = types
    if kind in (2, 3):
        result["encrypted"] = 1 in types
        result["redirection"] = 5 in types
    return result


def quick_open(data, absolute_offset):
    reader = Reader(data)
    service = header(reader)
    if service.get("name") != "QO" or service["type"] != 3 or service["compressionMethod"] != 0:
        raise ValueError("Expected uncompressed RAR5 quick-open service")
    cache = Reader(reader.take(service["packedBytes"]))
    entries = []
    previous = -1
    while cache.pos < len(cache.data):
        item = checked_block(cache)
        flags, backward_offset, length = item.vint(), item.vint(), item.vint()
        if flags:
            raise ValueError("Unknown quick-open flags")
        location = absolute_offset - backward_offset
        if not previous < location < absolute_offset:
            raise ValueError("Invalid quick-open offset ordering")
        previous = location
        cached = Reader(item.take(length))
        parsed = header(cached)
        parsed["archiveOffset"] = location
        entries.append(parsed)
    return dict(source="RAR5 quick-open metadata (may omit entries)",
                metadataCRCVerified=True, payloadVerified=False,
                quickOpenOffset=absolute_offset, entries=entries)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("quick_open_range", type=Path)
    parser.add_argument("absolute_offset", type=int)
    args = parser.parse_args()
    if args.quick_open_range.stat().st_size > 64 * 1024 * 1024:
        parser.error("Metadata range exceeds 64 MiB")
    print(json.dumps(quick_open(args.quick_open_range.read_bytes(), args.absolute_offset), indent=2))
