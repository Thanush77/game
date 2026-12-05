#!/usr/bin/env python3
"""Run authored CPU candidate ceilings; no Windows or game performance claim."""
import argparse
import json
from pathlib import Path
import statistics
import subprocess

from build_jsnow_cpu import ROOT, sha
from verify_jsnow_windows import validate_core

BLINK = ROOT / "ThirdParty/downloads/blink-interpreter"
INCLUDES = ROOT / "ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include"
COMPARISON_SOURCES = ["jsnow/CPU/ApplePrototypeHost.c", "jsnow/Tests/BackendComparison.c", "Tests/BlinkUnicornAdapter.c"]
COMPARISON_HEADERS = ["jsnow/CPU/CPUPrototype.h", "jsnow/CPU/TrustedSession.h", "jsnow/Tests/BackendComparison.h",
                      "Tests/BlinkUnicornAdapter.h", "Tests/BlinkFloat80.h", "RuntimeDeviceProbe/JitFreeFastClock.h"]


def compare_summary(report):
    trials = report["trials"]
    if len(trials) != 30 or report.get("passed") is not True or any(t.get("passed") is not True for t in trials):
        raise ValueError("All30 candidate/reference checks must pass")
    summary = []
    for name in ("register-xorshift", "integer-memory", "SSE-packed-float"):
        row = {"workload": name}
        for backend in ("box64-direct", "blink-checked-mmu"):
            samples = [t["milliseconds"] for t in trials if t["workload"] == name and t["backend"] == backend and not t["warmup"]]
            if len(samples) != 4 or min(samples) <= 0:
                raise ValueError("Missing/invalid alternating timing trials")
            row[backend + "MedianMs"] = statistics.median(samples)
        row["box64SpeedRatioAgainstCheckedBlink"] = row["blink-checked-mmuMedianMs"] / row["box64-directMedianMs"]
        summary.append(row)
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    core, out = args.core.resolve(), args.output.resolve()
    receipt = validate_core(core, "macos")
    archive = BLINK / "o/opt/blink/blink.a"
    if subprocess.check_output(["git", "-C", str(BLINK), "rev-parse", "HEAD"], text=True).strip() != "f006a4fc6f9b8de9272504fdff0dbbe5ce5dc580":
        raise ValueError("Pinned existing Blink core required")
    if "\n#define DISABLE_JIT\n" not in (BLINK / "config.h").read_text():
        raise ValueError("Baseline JIT must remain compiled out")
    if out.exists():
        raise ValueError("Fresh output required")
    out.mkdir(parents=True)
    tracked = COMPARISON_SOURCES + COMPARISON_HEADERS + ["Scripts/verify_jsnow_comparison.py"]
    seals = {n: sha(ROOT / n) for n in tracked}
    objects = []
    for name in COMPARISON_SOURCES:
        obj = out / (Path(name).stem + ".o")
        if name == "Tests/BlinkUnicornAdapter.c":
            flags = ["-target", receipt["target"], "-isysroot", receipt["compilerFlags"][3], "-O2", "-std=c11", "-g", "-iquote", str(BLINK)]
        else:
            flags = receipt["compilerFlags"] + ["-I" + str(ROOT / "jsnow/CPU")]
        flags += ["-I" + str(INCLUDES), "-I" + str(ROOT / "Tests"), "-Wall", "-Wextra", "-Werror"]
        with (out / (obj.stem + ".log")).open("w") as log:
            subprocess.run(["xcrun", "clang"] + flags + ["-c", str(ROOT / name), "-o", str(obj)], check=True, stdout=log, stderr=subprocess.STDOUT, timeout=90)
        objects.append(str(obj))
    binary = out / "jsnow-cpu-ceilings"
    with (out / "link.log").open("w") as log:
        subprocess.run(["xcrun", "clang", "-target", receipt["target"]] + objects +
            [str(core / "libjsnow_cpu_core.a"), str(archive), "-pthread", "-lm", "-o", str(binary)], check=True, stdout=log, stderr=subprocess.STDOUT, timeout=30)
    result = subprocess.run([str(binary), str(out / "comparison.json")], capture_output=True, text=True, timeout=40)
    (out / "execution.log").write_text(result.stdout + result.stderr)
    report = json.loads((out / "comparison.json").read_text())
    summary = compare_summary(report)
    if any(sha(ROOT / n) != h for n, h in seals.items()):
        raise ValueError("Comparison source changed")
    report = {"scope": "Mac host CPU candidate ceilings; not iPhone/game evidence; memory contracts differ",
              "passed": result.returncode == 0, "sourceSHA256": seals,
              "box64CoreReceiptSHA256": sha(core / "result.json"), "baselineArchiveSHA256": sha(archive),
              "binarySHA256": sha(binary), "fixtureResults": summary,
              "gameplayQualified": False, "fpsQualified": False}
    (out / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("scope", "passed", "fixtureResults")}, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
