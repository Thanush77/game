#!/usr/bin/env python3
"""Compile the original Mac video worker with two threads and source receipts."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ["CloudGaming/nativeArena/ArenaVideoHost.swift", "PCGameRuntime/Core/Arena/ArenaSimulation.swift",
           "Phase3/Sources/HaloExperiments/PixelWitness.swift",
           "PCGameRuntime/Core/Streaming/HallowStreamProtocol.swift", "PCGameRuntime/Core/Performance/HostMetrics.swift"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    processes = subprocess.check_output(["ps", "-Ao", "comm"], text=True).splitlines()
    if any(Path(p.strip()).name in {"xcodebuild", "swift-frontend", "clang", "make", "cmake"} for p in processes):
        raise SystemExit("Build lane is occupied")
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists(): raise SystemExit("Choose a fresh output; preserve earlier workers")
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    before = {name: digest(ROOT / name) for name in SOURCES}
    command = ["xcrun", "swiftc", "-O", "-parse-as-library", "-num-threads", "2", *SOURCES, "-o", str(output)]
    with (ROOT / "Reports/local/wine-pipeline.log").open("a") as log:
        log.write("\nHALLOW VIDEO " + datetime.now(timezone.utc).isoformat() + " Sole two-thread build " + output.name + "\n")
    with output.with_suffix(".build.log").open("w") as log:
        built = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=180)
    changed = [name for name, sha in before.items() if digest(ROOT / name) != sha]
    passed = built.returncode == 0 and not changed
    result = {"buildSucceeded": passed, "exitCode": built.returncode, "sourceSHA256": before,
              "changedInputs": changed, "command": command, "binarySHA256": digest(output) if passed else None}
    output.with_suffix(".build.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"buildSucceeded": passed, "output": str(output), "changedInputs": changed}))
    if not passed: raise SystemExit(1)


if __name__ == "__main__": main()
