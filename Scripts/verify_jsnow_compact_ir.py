#!/usr/bin/env python3
"""Compare the opt-in compact executor with the frozen optimized interpreter.

Host-only authored mixed workloads; not a GTA or JIT speed comparison. This
script preserves negative results and does not build or install a phone app.
"""
import argparse
import hashlib
import json
from pathlib import Path
import statistics
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline", type=Path, required=True)
    p.add_argument("--checks", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--linked", action="store_true", help="Use checked backward register traces")
    a = p.parse_args()
    proof = json.loads(a.checks.read_text())
    if not proof["passed"] or proof["cases"] < 202519:
        raise ValueError("Passing current semantic differential required")
    out = a.output.resolve()
    if out.exists():
        raise ValueError("Fresh output required")
    out.mkdir(parents=True)
    baseline = a.baseline.resolve()
    inputs = [ROOT / n for n in ("jsnow/CPU/IRFormat.h", "jsnow/CPU/IRLowering.inc", "jsnow/CPU/IRExecute.inc",
              "Tests/BlinkUnicornAdapter.c", "Tests/BlinkUnicornAdapter.h", "jsnow/Tests/IRBench.c",
              "jsnow/CPU/IRRun.inc",
              "jsnow/CPU/IRFlags.inc",
              "Tests/BlinkFrameCopy.inc", "Tests/BlinkMemorySearch.inc", "Tests/BlinkPredecodedFormTests.c",
              "ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a")]
    inputs += [baseline / "BlinkUnicornAdapter.c", baseline / "BlinkUnicornAdapter.h", a.checks.resolve(), Path(__file__).resolve()]
    inventory = {str(v.relative_to(ROOT)): sha(v) for v in inputs}
    (out / "inputs.json").write_text(json.dumps(inventory, indent=2) + "\n")
    commands = []
    candidate_defines = ["-DPC_JSNOW_COMPACT_IR=1"] + (["-DPC_JSNOW_LINKED_IR=1"] if a.linked else [])
    for name, source, defines in (("baseline", baseline / "BlinkUnicornAdapter.c", []),
                                  ("candidate", ROOT / "Tests/BlinkUnicornAdapter.c", candidate_defines)):
        cmd = ["xcrun", "clang", "-target", "x86_64-apple-macos14.8", "-std=c11", "-O3", "-Wall", "-Wextra", "-Werror",
               "-I" + str(ROOT / "Tests"), "-I" + str(ROOT / "ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include"),
               "-iquote", str(ROOT / "Tests"), "-iquote", str(ROOT / "ThirdParty/downloads/blink-interpreter"),
               *defines, str(ROOT / "jsnow/Tests/IRBench.c"), str(source),
               str(ROOT / "ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a"), "-pthread", "-lm", "-o", str(out / name)]
        commands.append(cmd)
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        (out / (name + "-build.log")).write_text(r.stdout + r.stderr)
        r.check_returncode()
    results = {"baseline": [], "candidate": []}
    for trial in range(6):
        for name in (["baseline", "candidate"] if trial % 2 == 0 else ["candidate", "baseline"]):
            dest = out / f"{name}-{trial}.json"
            r = subprocess.run([str(out / name), str(dest)], capture_output=True, text=True, timeout=45)
            (out / f"{name}-{trial}.log").write_text(r.stdout + r.stderr)
            r.check_returncode()
            data = json.loads(dest.read_text())
            if not data["passed"]:
                raise ValueError("Wrong benchmark outputs")
            if trial:
                results[name].append(data)
    cases = []
    for k in range(3):
        med = {n: statistics.median(r["cases"][k]["cpuMilliseconds"] for r in values) for n, values in results.items()}
        cases.append({"workload": results["candidate"][0]["cases"][k]["workload"], "baselineCPUms": med["baseline"],
                      "candidateCPUms": med["candidate"], "speedup": med["baseline"] / med["candidate"],
                      "compactIRInstructions": results["candidate"][0]["cases"][k]["compactIRInstructions"]})
    if not cases[0]["compactIRInstructions"]:
        raise ValueError("Compact executor not exercised")
    if a.linked and any(c["compactIRInstructions"] for c in cases[1:]):
        raise ValueError("Mixed workloads must retain the original executor in this isolated candidate")
    if any(sha(ROOT / n) != digest for n, digest in inventory.items()):
        raise ValueError("Source changed during measurement")
    gain = sum(c["baselineCPUms"] for c in cases) / sum(c["candidateCPUms"] for c in cases)
    report = {"scope": "Mac authored CPU workloads, not GTA, A19 or JIT comparison", "semanticCases": proof["cases"],
              "correctnessPassed": True, "cases": cases, "combinedSpeedup": gain,
              "hostPerformanceGatePassed": gain >= 1.2 and all(c["speedup"] >= 1 / 1.05 for c in cases),
              "runtimeNativeCodeGeneration": False, "physicalPhoneTested": False,
              "gameplayQualified": False, "fasterThanJITQualified": False,
              "linkedRegisterTraces": a.linked,
              "timing": "Thread CPU time; five alternating paired processes after excluded warmups",
              "sourcesSHA256": inventory, "compileCommands": commands}
    (out / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("correctnessPassed", "combinedSpeedup", "hostPerformanceGatePassed")}))


if __name__ == "__main__":
    main()
