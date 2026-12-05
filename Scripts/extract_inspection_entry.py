#!/usr/bin/env python3
"""Extract one bounded, independent RAR5 file block for static inspection.

The input block is a read-only byte range copied from an Android archive.
Its real header must match the previously inspected quick-open entry.
This makes a temporary one-entry archive; it never executes the output.
Use the tested Homebrew libarchive 3.8.1 bsdtar, not macOS bsdtar 3.5.3.
"""
import argparse
import hashlib
import json
import resource
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path, PurePosixPath

from inspect_rar5_headers import Reader, header

LIMIT = 64 * 1024 * 1024


def record(body):
    if len(body) >= 128:
        raise ValueError("Only small wrapper headers are supported")
    data = bytes([len(body)]) + body
    return struct.pack("<I", zlib.crc32(data)) + data


def extract(block_path, index_path, entry_name, output_path, bsdtar):
    if block_path.stat().st_size > LIMIT or index_path.stat().st_size > LIMIT:
        raise ValueError("Inspection input exceeds 64 MiB")
    expected = [e for e in json.loads(index_path.read_text())["entries"] if e.get("name") == entry_name]
    if len(expected) != 1:
        raise ValueError("Entry must be unique in the inspected index")
    expected = expected[0]
    block = block_path.read_bytes()
    actual = header(Reader(block))
    if actual != {k: v for k, v in expected.items() if k != "archiveOffset"}:
        raise ValueError("Cached and actual archive headers differ")
    if (actual["type"] != 2 or actual["solid"] or actual["encrypted"]
            or actual["redirection"] or actual["folder"] or actual["flags"] & 24
            or not actual["unpackedSizeKnown"] or not 0 < actual["unpackedBytes"] <= LIMIT
            or "dataCRC32" not in actual
            or len(block) != actual["headerBytes"] + actual["packedBytes"]):
        raise ValueError("Entry is not supported for independent bounded inspection")
    path = PurePosixPath(entry_name)
    if path.is_absolute() or ".." in path.parts or "\\" in entry_name or "\0" in entry_name:
        raise ValueError("Unsafe archive entry path")
    version = subprocess.run([str(bsdtar), "--version"], capture_output=True, text=True,
                             check=True, timeout=10).stdout.strip()
    if not version.startswith("bsdtar 3.8.1 "):
        raise ValueError("This inspection helper requires the verified libarchive 3.8.1 tool")

    def limits():
        resource.setrlimit(resource.RLIMIT_FSIZE, (actual["unpackedBytes"],) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (30, 30))

    created = False
    try:
        with tempfile.TemporaryDirectory(prefix="pcgame-inspect-") as temp:
            wrapper = Path(temp) / "entry.rar"
            with wrapper.open("wb") as f:
                f.write(b"Rar!\x1a\x07\x01\x00")
                f.write(record(b"\x01\x00\x00"))
                f.write(block)
                f.write(record(b"\x05\x00\x00"))
            with output_path.open("xb") as out:
                created = True
                subprocess.run([str(bsdtar), "-xOf", str(wrapper), "--", entry_name],
                               stdout=out, stderr=subprocess.PIPE, timeout=45,
                               check=True, preexec_fn=limits)
        if output_path.stat().st_size != actual["unpackedBytes"]:
            raise ValueError("Extracted size mismatch")
        data = output_path.read_bytes()
        if f"{zlib.crc32(data):08x}" != actual["dataCRC32"]:
            raise ValueError("Extracted data CRC mismatch")
        return dict(entry=entry_name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                    archiveOffset=expected["archiveOffset"], actualHeaderMatchesQuickOpen=True,
                    crc32Verified=True, executed=False, extractor=version)
    except BaseException:
        if created:
            output_path.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("block", type=Path)
    parser.add_argument("index", type=Path)
    parser.add_argument("entry")
    parser.add_argument("output", type=Path)
    parser.add_argument("--bsdtar", type=Path, default=Path("/usr/local/opt/libarchive/bin/bsdtar"))
    args = parser.parse_args()
    print(json.dumps(extract(args.block, args.index, args.entry, args.output, args.bsdtar), indent=2))
