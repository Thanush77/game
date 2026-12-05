#!/usr/bin/env python3
"""Exercise extraction correctness/containment with original stored RAR5 fixtures.

Format reference: https://www.rarlab.com/technote.htm . No game data, USB,
network, device mutations or executable payloads are used by these tests.
"""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / "Reports/local/extract-android-game"


def vint(n):
    result = bytearray()
    while n >= 128:
        result.append((n & 127) | 128)
        n >>= 7
    return bytes(result + bytes([n]))


def header(body):
    encoded = vint(len(body)) + body
    return struct.pack("<I", zlib.crc32(encoded)) + encoded


def entry(name, data=b"fixture", *, crc=None, declared=None, redirect=None, directory=False):
    name = name.encode()
    extra = b""
    if redirect:
        kind, target = redirect
        target = target.encode()
        record = vint(5) + vint(kind) + vint(0) + vint(len(target)) + target
        extra = vint(len(record)) + record
    body = vint(2) + vint(2 | bool(extra))
    if extra:
        body += vint(len(extra))
    body += vint(len(data)) + vint(4 | directory) + vint(len(data) if declared is None else declared)
    body += vint(16 if directory else 32) + struct.pack("<I", zlib.crc32(data) if crc is None else crc)
    body += vint(0) + vint(0) + vint(len(name)) + name + extra
    return header(body) + data


def archive(*entries):
    return b"Rar!\x1a\x07\x01\x00" + header(b"\x01\x00\x00") + b"".join(entries) + header(b"\x05\x00\x00")


def run_case(root, label, content, *, valid=False, existing=False, error_contains=None):
    source = root / (label + ".rar")
    source.write_bytes(content)
    destination = root / label
    if existing:
        destination.mkdir()
        (destination / "keep.txt").write_text("original")
    p = subprocess.run([str(BINARY), "--local-test", str(source), str(destination)],
                       capture_output=True, text=True, timeout=30)
    if valid:
        assert p.returncode == 0, (label, p.stderr)
        report = json.loads(p.stdout)
        assert report["extractionCompleted"] and report["localFixtureTest"] and not report["gameExecuted"]
    else:
        assert p.returncode != 0, (label, "unsafe input accepted", p.stdout)
        if error_contains:
            assert error_contains in p.stderr, (label, "unexpected rejection", p.stderr)
        if existing:
            assert (destination / "keep.txt").read_text() == "original"
        else:
            assert not destination.exists(), (label, "failed extraction was committed")
    assert source.read_bytes() == content, "Original archive modified"
    return destination


def main():
    results = []
    with tempfile.TemporaryDirectory(prefix="pcgame-extract-tests-") as temporary:
        root = Path(temporary)
        payload = bytes(range(256)) * 5000  # crosses the 1 MiB source-read boundary
        destination = run_case(root, "valid", archive(
            entry("Game", b"", directory=True), entry("Game/data.bin", payload),
            entry("Game/empty.txt", b""), entry("Game/config/settings.txt", b"original fixture\n")
        ), valid=True)
        assert (destination / "Game/data.bin").read_bytes() == payload
        records = [json.loads(s) for s in (destination / ".transfer-manifest.jsonl").read_text().splitlines()]
        assert len(records) == 3
        for record in records:
            data = (destination / record["path"]).read_bytes()
            assert record["bytes"] == len(data) and record["sha256"] == hashlib.sha256(data).hexdigest()
        results.append("stored RAR5: directory, multi-chunk data, empty file and hashes")

        cases = [
            ("traversal", archive(entry("../escape.bin")), "Unsafe Windows path"),
            ("absolute", archive(entry(str(root / "escape-absolute.bin"))), "Absolute or empty"),
            ("windows-drive", archive(entry("C:\\escape.bin")), "Unsupported filename"),
            ("case-collision", archive(entry("Game/a"), entry("game/b")), "case-colliding"),
            ("duplicate-file", archive(entry("Game/a"), entry("Game/a")), "Duplicate"),
            ("bad-crc", archive(entry("Game/a", b"original", crc=0)), "Checksum"),
            ("truncated-data", archive(entry("Game/a", payload))[:500], None),
            ("oversized-output", archive(entry("Game/a", b"", declared=64 * 1024 * 1024 + 1)), "extraction bound"),
            ("symbolic-link", archive(entry("Game/link", b"", redirect=(1, "../../escape-link"))), "linked entry"),
            ("hard-link", archive(entry("Game/link", b"", redirect=(4, "../../escape-link"))), "linked entry"),
            ("device-name", archive(entry("Game/NUL.txt")), "device filename"),
        ]
        for label, content, reason in cases:
            run_case(root, label, content, error_contains=reason)
            results.append(label + " rejected without committing output")
        run_case(root, "existing", archive(entry("Game/data", b"replacement")), existing=True, error_contains="already exists")
        results.append("existing destination preserved")
        assert not (root / "escape.bin").exists()
        assert not (root / "escape-absolute.bin").exists()
        assert not (root / "escape-link").exists()

    report = {"scope": "MAC TEST — original local RAR5 fixtures", "testsPassed": len(results),
              "results": results, "androidFullTransferTested": False,
              "gameExecuted": False, "compressedGameEntriesTested": False}
    (ROOT / "Reports/streaming-extraction-tests.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
