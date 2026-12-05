#!/usr/bin/env python3
"""Qualify bounded native callback ordering locally; no phone or game operation."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import build_hallow_gamestream as core

ROOT = Path(__file__).resolve().parents[1]
FILES = ["CloudGaming/gameStream/HallowStreamFrameOrder.swift",
         "CloudGaming/gameStream/frame_order_probe.swift",
         "CloudGaming/gameStream/HallowGameStreamPlayer.swift",
         "Scripts/test_hallow_stream_frame_order.py"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if any(Path(p.strip()).name in {"xcodebuild", "swiftc", "swift-frontend", "make", "cmake", "clang", "clang++", "ld"}
           for p in core.output(["ps", "-Ao", "comm"]).splitlines()):
        raise SystemExit("Build lane occupied")
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=False)
    receipt = {"status":"INCOMPLETE", "startedUTC":datetime.now(timezone.utc).isoformat(),
        "sourceSHA256":{n:core.sha(ROOT/n) for n in FILES}, "commands":[],
        "phoneUsed":False, "physicalDecoderUsed":False, "gameExecuted":False,
        "telegramExecutionQualified":False, "gameplay120Qualified":False, "phoneBudgetQualified":False}
    lane = ROOT / "Reports/local/wine-pipeline.log"
    with lane.open("a") as log:
        log.write("\nHALLOW FRAME ORDER " + receipt["startedUTC"] + " sole swiftc ASan threads2 " + out.name + "\n")
    def run(command, name):
        command = list(map(str,command)); receipt["commands"].append(command)
        with (out/name).open("w") as log:
            subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=120)
    try:
        run(["xcrun","swiftc","-parse-as-library","-swift-version","5","-O","-g","-sanitize=address",
             "-num-threads","2","-target","x86_64-apple-macos13.0",*[ROOT/n for n in FILES[:2]],
             "-o",out/"frame-order-probe"],"build.log")
        run([out/"frame-order-probe"],"controls.json")
        receipt["controls"] = json.loads((out/"controls.json").read_text())
        if receipt["controls"]["status"] != "PASS_FRAME_ORDER_CONTROLS_ONLY":
            raise RuntimeError("Frame ordering controls failed")
        if any(core.sha(ROOT/n) != h for n,h in receipt["sourceSHA256"].items()):
            raise RuntimeError("Sources changed during verification")
        receipt["binarySHA256"] = core.sha(out/"frame-order-probe")
        receipt["status"] = "PASS_LOCAL_FRAME_ORDER_ONLY"
    finally:
        receipt["completedUTC"] = datetime.now(timezone.utc).isoformat()
        (out/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
        with lane.open("a") as log:
            log.write("HALLOW FRAME ORDER DONE " + receipt["status"] + " " + out.name + " lane released\n")
    print(json.dumps({"status":receipt["status"],"tests":receipt["controls"]["tests"],"receipt":str(out/"receipt.json")}))


if __name__ == "__main__":
    main()
