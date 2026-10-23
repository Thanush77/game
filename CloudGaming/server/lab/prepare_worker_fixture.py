#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Real worker-cache/repair/execution control with a local-file gateway.

The input is an original worker previously restored through Telegram. This run
does NOT contact Telegram, allocate a GPU provider, or run GTA. Keep its receipt
distinct from live cloud transfers and physical-phone streaming tests.
"""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

from hallow_cloud.config import HostConfig
from hallow_cloud.manifest import parse
from hallow_cloud.preparation import Preparer
from hallow_cloud.profiles import Profile
from hallow_cloud.store import Store

PART_BYTES = 65_536


class LocalFileGateway:
    def __init__(self):
        self.parts = {}; self.downloads = 0; self.bytes = 0

    async def download(self, user, message, output, size, on_bytes=None):
        path, offset, expected = self.parts[message]
        if expected != size: raise ValueError("fixture size mismatch")
        digest = hashlib.sha256(); remaining = size
        with path.open("rb") as source:
            source.seek(offset)
            while remaining:
                data = source.read(min(PART_BYTES, remaining))
                if not data: raise ValueError("fixture truncated")
                output.write(data); digest.update(data); remaining -= len(data)
                self.bytes += len(data)
                if on_bytes: on_bytes(len(data))
                await asyncio.sleep(0)
        self.downloads += 1
        return digest.hexdigest()


async def run(args):
    start = time.monotonic()
    reference = json.loads(args.receipt.read_text())
    if not PART_BYTES + 11 <= args.engine.stat().st_size <= 16 * 1024 * 1024 or reference.get("status") != "PASS":
        raise ValueError("expected a bounded original worker and a successful transfer receipt")
    original = args.engine.read_bytes()
    if len(original) != reference["bytes"] or hashlib.sha256(original).hexdigest() != reference["sha256"]:
        raise ValueError("engine does not match the earlier Telegram transfer receipt")
    args.output.mkdir(parents=True, exist_ok=False)
    gateway = LocalFileGateway()
    store = Store(args.output / "lab.db")
    host = HostConfig("local-mac-control", "127.0.0.1", args.output / "worker-cache", cache_reserve_bytes=0)
    profile = Profile("HallowArena", "Original Arena worker", ("arena-worker",), required=("arena-worker",))
    entry = {"path": "arena-worker", "size": len(original), "parts": []}
    for message, offset in enumerate(range(0, len(original), PART_BYTES), 1):
        data = original[offset:offset + PART_BYTES]
        entry["parts"].append({"offset": offset, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
        gateway.parts[message] = (args.engine, offset, len(data))
        store.put_telegram_part(1, profile.game, entry["path"], offset, len(data), message)
    manifest = parse({"version": 2, "game": profile.game, "files": [entry]})
    store.put_manifest(1, manifest)
    preparer = Preparer(store, gateway, {profile.game: profile}, parallel=2)
    try:
        root = await preparer.ensure(host, 1, profile.game)
        worker = root / "arena-worker"
        if worker.read_bytes() != original: raise ValueError("prepared worker differs")
        first_downloads, first_bytes = gateway.downloads, gateway.bytes
        await preparer.ensure(host, 1, profile.game)
        cache_downloads = gateway.downloads - first_downloads
        with worker.open("r+b") as output:
            output.seek(PART_BYTES + 10); byte = output.read(1)
            output.seek(PART_BYTES + 10); output.write(bytes([byte[0] ^ 1]))
        await preparer.ensure(host, 1, profile.game)
        if worker.read_bytes() != original: raise ValueError("repaired worker differs")
        repaired_parts, repaired_bytes = gateway.downloads - first_downloads, gateway.bytes - first_bytes
        if cache_downloads != 0 or repaired_parts != 1 or repaired_bytes != PART_BYTES:
            raise ValueError("cache reuse/targeted repair failed")
        os.chmod(worker, 0o700)
        video_report = args.output / "host.json"
        result = subprocess.run([str(worker.resolve()), "640", "30", "3", str(video_report.resolve())],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=15)
        if result.returncode: raise RuntimeError(result.stderr.decode(errors="replace")[:300])
        video = json.loads(video_report.read_text())
        if video["failures"] or not video["hardwareEncoderConfirmed"] or video["encodedFrames"] <= 0:
            raise ValueError("actual video execution did not pass")
        report = {"status": "PASS", "source": "Original worker matches the earlier cold Telegram transfer receipt",
            "transportThisRun": "Local-file fixture gateway, not a live Telegram connection",
            "executionHardware": "Development Intel Mac CPU/Metal/hardware H264; not Telegram infrastructure",
            "game": "Original Arena only; no GTA qualification", "manifestSHA256": manifest.digest,
            "engineSHA256": reference["sha256"], "engineBytes": len(original),
            "initialParts": first_downloads, "cacheReuseDownloads": cache_downloads,
            "repairParts": repaired_parts, "repairBytes": repaired_bytes,
            "fullEngineAfterRepairMatches": True, "encodedFrames": video["encodedFrames"],
            "hostFailures": video["failures"], "elapsedSeconds": time.monotonic() - start,
            "phoneUsed": False, "gpuProviderAllocated": False}
        (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report, indent=2))
    finally:
        store.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    asyncio.run(run(parser.parse_args()))
