#!/usr/bin/env python3
"""Verify CPU budget accounting/real format reuse locally. Never operates a phone."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import build_hallow_gamestream as core

ROOT = Path(__file__).resolve().parents[1]
FILES = ["CloudGaming/gameStream/HallowStreamCPUUsage.swift",
         "CloudGaming/gameStream/HallowStreamDisplayFormat.swift",
         "CloudGaming/gameStream/resource_probe.swift", "Scripts/test_hallow_stream_resources.py"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if any(Path(p.strip()).name in {"xcodebuild", "swiftc", "swift-frontend", "make", "cmake", "clang", "ld"}
           for p in core.output(["ps", "-Ao", "comm"]).splitlines()):
        raise SystemExit("Build lane occupied")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    receipt = {"status": "INCOMPLETE", "startedUTC": datetime.now(timezone.utc).isoformat(),
               "sourceSHA256": {n: core.sha(ROOT / n) for n in FILES}, "commands": [],
               "phoneUsed": False, "gameplayQualified": False, "phoneBudgetQualified": False}
    lane = ROOT / "Reports/local/wine-pipeline.log"
    with lane.open("a") as log:
        log.write("\nHALLOW STREAM RESOURCES " + receipt["startedUTC"] + " sole swiftc threads2\n")
    def run(command, name):
        command = list(map(str, command)); receipt["commands"].append(command)
        with (out / name).open("w") as log:
            subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)
    try:
        run(["xcrun", "swiftc", "-parse-as-library", "-swift-version", "5", "-O",
             "-num-threads", "2", "-target", "x86_64-apple-macos13.0",
             *[ROOT / n for n in FILES[:3]], "-o", out / "resource-probe"], "build.log")
        run([out / "resource-probe"], "controls.json")
        receipt["controls"] = json.loads((out / "controls.json").read_text())
        if receipt["controls"]["status"] != "PASS":
            raise RuntimeError("Resource controls failed")
        if any(core.sha(ROOT / n) != h for n, h in receipt["sourceSHA256"].items()):
            raise RuntimeError("Sources changed during verification")
        receipt["binarySHA256"] = core.sha(out / "resource-probe")
        receipt["status"] = "PASS"
    finally:
        receipt["completedUTC"] = datetime.now(timezone.utc).isoformat()
        (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        with lane.open("a") as log:
            log.write("HALLOW STREAM RESOURCES DONE " + receipt["status"] + " lane released\n")
    print(json.dumps({"status": receipt["status"], "receipt": str(out / "receipt.json")}))


if __name__ == "__main__":
    main()
