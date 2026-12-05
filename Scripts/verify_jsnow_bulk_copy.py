#!/usr/bin/env python3
"""Compare a no-JIT CPU component with its frozen current baseline on the Mac.

No phone tools, builds or installs. A component speedup is not whole-game FPS.
Run the existing ASan/UBSan frame-copy differential first and provide its JSON.
"""
import argparse
import hashlib
import json
from pathlib import Path
import statistics
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--checks", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    proof = json.loads(args.checks.read_text())
    if not proof["passed"]:
        raise ValueError("Current semantic differential must pass first")
    out = args.output.resolve()
    if out.exists():
        raise ValueError("Fresh output required")
    baseline = args.baseline.resolve()
    if "frame_copy_bulk(" in (baseline / "BlinkFrameCopy.inc").read_text():
        raise ValueError("Baseline must predate the bulk change")
    out.mkdir(parents=True)
    source = ROOT / "jsnow/Tests/FrameCopyBench.c"
    core = ROOT / "ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a"
    tracked = [source, core, ROOT / "Tests/BlinkUnicornAdapter.c", ROOT / "Tests/BlinkUnicornAdapter.h",
               ROOT / "Tests/BlinkFrameCopy.inc", ROOT / "Tests/BlinkMemorySearch.inc",
               ROOT / "Tests/BlinkFrameCopyTests.c", baseline / "BlinkUnicornAdapter.c",
               baseline / "BlinkUnicornAdapter.h", baseline / "BlinkFrameCopy.inc", args.checks.resolve(), Path(__file__).resolve()]
    identities = {str(p.relative_to(ROOT)): sha(p) for p in tracked}
    commands = []
    for label, adapter, defines in [
        ("baseline", baseline / "BlinkUnicornAdapter.c", []),
        ("candidate", ROOT / "Tests/BlinkUnicornAdapter.c", ["-DPC_BLINK_BULK_FRAME_COPY=1"]),
    ]:
        command = ["xcrun", "clang", "-target", "x86_64-apple-macos14.8", "-std=c11", "-O3",
                   "-Wall", "-Wextra", "-Werror", "-I" + str(ROOT / "Tests"),
                   "-I" + str(ROOT / "ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include"),
                   "-iquote", str(ROOT / "Tests"), "-iquote", str(ROOT / "ThirdParty/downloads/blink-interpreter"),
                   *defines, str(source), str(adapter), str(core), "-pthread", "-lm", "-o", str(out / label)]
        commands.append(command)
        result = subprocess.run(command, capture_output=True, text=True, timeout=120)
        (out / (label + "-build.log")).write_text(result.stdout + result.stderr)
        result.check_returncode()
    # Exclude first process runs after compilation; retain warmup receipts.
    for label in ("baseline", "candidate"):
        subprocess.run([str(out / label), str(out / (label + "-warmup.json"))], check=True, capture_output=True, timeout=120)
    runs = []
    for trial in range(5):
        for label in (["baseline", "candidate"] if trial % 2 == 0 else ["candidate", "baseline"]):
            path = out / f"{label}-{trial}.json"
            command = [str(out / label), str(path)]
            commands.append(command)
            result = subprocess.run(command, capture_output=True, text=True, timeout=120)
            (out / f"{label}-{trial}.log").write_text(result.stdout + result.stderr)
            result.check_returncode()
            data = json.loads(path.read_text())
            if not data["passed"]:
                raise ValueError("Execution/output checks failed")
            runs.append({"variant": label, "trial": trial, "result": data})
    cases = []
    for mode in range(4):
        medians = {}
        for label in ("baseline", "candidate"):
            medians[label] = statistics.median(next(c["milliseconds"] for c in r["result"]["cases"] if c["mode"] == mode)
                                               for r in runs if r["variant"] == label)
        cases.append({"mode": mode, "baselineMilliseconds": medians["baseline"],
                      "candidateMilliseconds": medians["candidate"], "speedup": medians["baseline"] / medians["candidate"],
                      "baselineWallMilliseconds": statistics.median(next(c["wallMilliseconds"] for c in r["result"]["cases"] if c["mode"] == mode) for r in runs if r["variant"] == "baseline"),
                      "candidateWallMilliseconds": statistics.median(next(c["wallMilliseconds"] for c in r["result"]["cases"] if c["mode"] == mode) for r in runs if r["variant"] == "candidate")})
    changed = [n for n, digest in identities.items() if sha(ROOT / n) != digest]
    if changed:
        raise ValueError("Source changed during measurement: " + ", ".join(changed))
    gain = sum(c["baselineMilliseconds"] for c in cases) / sum(c["candidateMilliseconds"] for c in cases)
    report = {"scope": "Optimized byte-copy CPU component on Intel Mac; not a mixed game workload or phone measurement",
              "timing": "Thread CPU time, five alternating paired process runs after excluded warmups; wall time retained separately",
              "passed": gain >= 1.2 and all(c["speedup"] >= 1 / 1.05 for c in cases),
              "semanticChecks": proof["checks"], "combinedCopyWorkloadSpeedup": gain, "cases": cases,
              "runtimeCodeGeneration": False, "physicalIPhoneTested": False, "gameplayQualified": False,
              "wholeEngine10xQualified": False, "phoneInstallApprovedByThisResult": False,
              "sourcesSHA256": identities, "commands": commands}
    (out / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("passed", "semanticChecks", "combinedCopyWorkloadSpeedup", "wholeEngine10xQualified")}))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
