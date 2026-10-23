#!/usr/bin/env python3
"""Qualify bounded GameStream H264 conversion with sanitizers and real Mac video."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import select
import subprocess
import time
import build_hallow_gamestream as core

ROOT = Path(__file__).resolve().parents[1]
FILES = ["CloudGaming/gameStream/HallowH264Adapter.h", "CloudGaming/gameStream/HallowH264Adapter.c",
         "CloudGaming/gameStream/test_h264_adapter.c", "CloudGaming/gameStream/h264_decode_probe.swift",
         "PCGameRuntime/Core/Streaming/HallowStreamProtocol.swift", "Scripts/test_hallow_gamestream_media.py",
         "Scripts/build_hallow_gamestream.py", "CloudGaming/gameStream/source-lock.json"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--worker", type=Path, required=True)
    p.add_argument("--worker-receipt", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    processes = core.output(["ps", "-Ao", "comm"]).splitlines()
    if any(Path(x.strip()).name in {"xcodebuild", "swift-frontend", "clang", "make", "cmake", "ld"} for x in processes):
        raise SystemExit("Build lane occupied")
    worker = a.worker.resolve()
    previous = json.loads(a.worker_receipt.read_text())
    expected = previous.get("binarySHA256", previous.get("workerSHA256"))
    if not expected or core.sha(worker) != expected:
        raise SystemExit("Worker does not match sealed build receipt")
    source = ROOT / "ThirdParty/downloads/moonlight-common-c-421bd74"
    lock = json.loads(core.LOCK.read_text())
    upstream = core.fingerprint(source, lock)
    inputs = {name: core.sha(ROOT / name) for name in FILES}
    folder = a.output.resolve(); folder.mkdir(parents=True, exist_ok=False)
    report = {"date": "2026-10-24", "status": "INCOMPLETE", "sourceSHA256": inputs,
              "upstreamRevision": lock["revision"], "upstreamSourceFiles": len(upstream),
              "workerSHA256": expected, "commands": [], "phoneUsed": False,
              "liveGameStreamSession": False, "telegramGPUExecution": False, "gtaGameplay": False}
    def run(command, name, timeout=180):
        report["commands"].append(command)
        with (folder / name).open("w") as log:
            subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=timeout)
    with (ROOT / "Reports/local/wine-pipeline.log").open("a") as log:
        log.write("\nHALLOW H264 " + datetime.now(timezone.utc).isoformat() + " Sole lane: sequential clang, Swift threads2, real Mac media " + folder.name + "\n")
    try:
        includes = ["-I", str(source / "src"), "-I", str(ROOT / "CloudGaming/gameStream")]
        adapter = str(ROOT / FILES[1]); test = str(ROOT / FILES[2])
        flags = ["xcrun", "clang", "-std=c11", "-Wall", "-Wextra", "-Werror", *includes]
        run([*flags, adapter, test, "-O1", "-g", "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
             "-o", str(folder / "adapter-tests")], "sanitizer-build.log")
        run([str(folder / "adapter-tests")], "sanitizer-tests.json")
        report["sanitizerControls"] = json.loads((folder / "sanitizer-tests.json").read_text())
        sdk = core.output(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"])
        run([*flags, adapter, test, "-O2", "-target", "arm64-apple-ios17.0", "-isysroot", sdk,
             "-o", str(folder / "adapter-tests-ios")], "ios-link.log")
        report["iosLinkedPlatform"] = core.output(["xcrun", "vtool", "-show-build", str(folder / "adapter-tests-ios")])
        if "platform IOS\n" not in report["iosLinkedPlatform"]:
            raise RuntimeError("iOS target check failed")
        run([*flags, adapter, "-O2", "-c", "-o", str(folder / "adapter.o")], "adapter-build.log")
        probe = folder / "hardware-decode-probe"
        run(["xcrun", "swiftc", "-O", "-parse-as-library", "-num-threads", "2",
             "-import-objc-header", str(ROOT / FILES[0]), *includes, str(ROOT / FILES[3]),
             str(ROOT / FILES[4]), str(folder / "adapter.o"), "-o", str(probe)], "probe-build.log")
        # Keep stdin open until the worker's own deadline; EOF requests early exit.
        with (folder / "host.stderr.log").open("w") as error:
            process = subprocess.Popen([str(worker), "640", "30", "2", str(folder / "host.json")],
                                       stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=error, bufsize=0)
            try:
                frames = []
                deadline = time.monotonic() + 15
                def read_exact(size):
                    value = bytearray()
                    while len(value) < size:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0: raise RuntimeError("Worker fixture timed out")
                        if not select.select([process.stdout], [], [], min(.25, remaining))[0]: continue
                        part = os.read(process.stdout.fileno(), size - len(value))
                        if not part: break
                        value.extend(part)
                    return bytes(value)
                while True:
                    prefix = read_exact(4)
                    if not prefix: break
                    if len(prefix) != 4: raise RuntimeError("Short worker frame prefix")
                    size = int.from_bytes(prefix, "big")
                    if not 0 < size <= 3_000_000: raise RuntimeError("Worker frame exceeds bound")
                    data = read_exact(size)
                    if len(data) != size: raise RuntimeError("Short worker frame")
                    message = json.loads(data)
                    if message["kind"] == "frame": frames.append(message)
                    if len(frames) > 240: raise RuntimeError("Too many fixture frames")
                if process.wait(timeout=10): raise RuntimeError("Hardware encoder worker failed")
            finally:
                if process.poll() is None: process.kill(); process.wait()
                process.stdin.close(); process.stdout.close()
        host = json.loads((folder / "host.json").read_text())
        if not host["hardwareEncoderConfirmed"] or host["failures"] or len(frames) < 30:
            raise RuntimeError("Hardware frame fixture failed")
        fixture = folder / "hardware-frames.json"; fixture.write_text(json.dumps(frames))
        run([str(probe), str(fixture)], "hardware-decode.json")
        report["hardwareDecode"] = json.loads((folder / "hardware-decode.json").read_text())
        report["hardwareEncoder"] = {k: host[k] for k in ("encodedFrames", "failures", "hardwareEncoderConfirmed", "width", "height")}
        if core.fingerprint(source, lock) != upstream or any(core.sha(ROOT / n) != h for n, h in inputs.items()) or core.sha(worker) != expected:
            raise RuntimeError("Source/worker changed during qualification")
        report["artifactSHA256"] = {path.name: core.sha(path) for path in
                                   [folder / "adapter-tests", folder / "adapter-tests-ios", folder / "adapter.o", probe, fixture]}
        report["limitations"] = ["Original Mac Arena encoding/decoding control only", "No successful GameStream host connection, iPhone media run, GTA or Telegram GPU", "No latency, thermal, battery or five-hour qualification"]
        report["status"] = "PASS"
    finally:
        (folder / "receipt.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"status": report["status"], "hardwareDecode": report["hardwareDecode"], "receipt": str(folder / "receipt.json")}))


if __name__ == "__main__": main()
