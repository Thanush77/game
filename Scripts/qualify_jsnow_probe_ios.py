#!/usr/bin/env python3
"""Install only jsnow's isolated diagnostic and qualify its physical report.

Requires the repository's sole iPhone lane. Does not change HALLOW or user data.
No debugger attach, permission preparation, guest JIT or game is performed.
"""
import argparse
import json
from pathlib import Path
import subprocess
import time

from build_jsnow_cpu import ROOT, sha
from verify_jsnow_comparison import compare_summary

DEVICE = "BAF81B3E-0311-477E-A0E2-057C31D013BA"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", required=True, type=Path)
    parser.add_argument("--windows-host-check", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--comparison-host-check", type=Path)
    args = parser.parse_args()
    package, out = args.package.resolve(), args.output.resolve()
    manifest = json.loads((package / "manifest.json").read_text())
    host = json.loads((args.windows_host_check / "result.json").read_text())
    if (manifest["bundleIdentifier"] != "local.RuntimeDeviceProbe" or manifest.get("verification") != "windows"
            or not host["passed"] or manifest["windowsHostReceiptSHA256"] != sha(args.windows_host_check / "result.json")):
        raise ValueError("Current passed authored Windows integration package required")
    app = Path(manifest["app"])
    binary = app / "jsnowCPU"
    if sha(binary) != manifest["executableSHA256"]:
        raise ValueError("Signed executable changed")
    comparison = args.comparison_host_check is not None
    if comparison and manifest.get("comparisonHostReceiptSHA256") != sha(args.comparison_host_check / "result.json"):
        raise ValueError("Current host comparison required")
    for name, digest in manifest["sourcesSHA256"].items():
        if sha(ROOT / name) != digest:
            raise ValueError("Package source changed: " + name)
    if out.exists():
        raise ValueError("Fresh output required")
    out.mkdir(parents=True)

    def run(command, log, timeout=20):
        result = subprocess.run([str(c) for c in command], capture_output=True, text=True, timeout=timeout)
        (out / log).write_text(result.stdout + result.stderr)
        if result.returncode:
            raise RuntimeError(log + ": " + str(result.returncode))
        return result.stdout

    run(["codesign", "--verify", "--deep", "--strict", app], "signature.log")
    run(["xcrun", "devicectl", "--timeout", "8", "--json-output", out / "lock.json", "device", "info", "lockState", "--device", DEVICE], "lock.log")
    if json.loads((out / "lock.json").read_text())["result"]["passcodeRequired"]:
        raise RuntimeError("iPhone is locked; unlock before installing")
    run(["xcrun", "devicectl", "--timeout", "35", "--json-output", out / "install.json", "device", "install", "app", "--device", DEVICE, app], "install.log", 45)
    run(["xcrun", "devicectl", "--timeout", "15", "--json-output", out / "launch.json", "device", "process", "launch", "--device", DEVICE, "--terminate-existing", "local.RuntimeDeviceProbe"], "launch.log")
    deadline = time.monotonic() + 40
    report = None
    while time.monotonic() < deadline:
        run(["xcrun", "devicectl", "--timeout", "8", "device", "copy", "from", "--device", DEVICE,
             "--source", "Documents/jsnow-cpu-result.json", "--destination", out / "result.json",
             "--domain-type", "appDataContainer", "--domain-identifier", "local.RuntimeDeviceProbe"], "copy-result.log")
        candidate = json.loads((out / "result.json").read_text())
        if candidate.get("buildID") == manifest["buildID"] and candidate.get("stage") in ("finished", "failed", "waitingForCooling"):
            report = candidate
            break
        time.sleep(1)
    if report is None:
        raise RuntimeError("No current finished physical report within40seconds")
    run(["xcrun", "devicectl", "--timeout", "8", "device", "copy", "from", "--device", DEVICE,
         "--source", "Documents/jsnow-cpu-cases.jsonl", "--destination", out / "cases.jsonl",
         "--domain-type", "appDataContainer", "--domain-identifier", "local.RuntimeDeviceProbe"], "copy-cases.log")
    rows = [json.loads(line) for line in (out / "cases.jsonl").read_text().splitlines()]
    cases = [r for r in rows if "case" in r]
    summaries = [r for r in rows if r.get("summary")]
    imports = run(["xcrun", "nm", "-u", binary], "native-imports.txt")
    architecture = run(["xcrun", "lipo", "-archs", binary], "architecture.txt").strip()
    symbols = {line.split()[-1] for line in imports.splitlines() if line.split()}
    checks = {
        "currentBuild": report.get("buildID") == manifest["buildID"],
        "finishedAndPassed": report.get("stage") == "finished" and report.get("passed") is True and report.get("returncode") == 0,
        "authoredWindowsSuite": report.get("verification") == "authoredWindowsPE",
        "independentCaseRowsMatch": report.get("cases") == cases,
        "sameCasesAndStatusesAsHost": len(cases) == 18 and
            [(r["case"], r["passed"], r["status"]) for r in cases] == [(r["case"], r["passed"], r["status"]) for r in host["groups"]],
        "onePassingSummary": len(summaries) == 1 and summaries[0]["groups"] == 18 and summaries[0]["failures"] == 0,
        "noDebugger": report.get("debuggerBefore") == report.get("debuggerAfter") == 0,
        "temperatureBelowSerious": report.get("initialThermalState", 99) < 2 and report.get("finalThermalState", 99) < 2,
        "sourceSeals": all(sha(ROOT / n) == h for n, h in manifest["sourcesSHA256"].items()),
        "executableSeal": sha(binary) == manifest["executableSHA256"],
        "nativeARM64": architecture == "arm64",
        "noDebuggerAttachImport": "_ptrace" not in symbols,
    }
    comparison_summary = None
    if comparison:
        run(["xcrun", "devicectl", "--timeout", "8", "device", "copy", "from", "--device", DEVICE,
             "--source", "Documents/jsnow-cpu-comparison.json", "--destination", out / "comparison.json",
             "--domain-type", "appDataContainer", "--domain-identifier", "local.RuntimeDeviceProbe"], "copy-comparison.log")
        comparison_summary = compare_summary(json.loads((out / "comparison.json").read_text()))
        checks["comparisonPassed"] = report.get("comparisonPassed") is True and report.get("comparisonReturncode") == 0
        baseline = ROOT / "ThirdParty/build/blink-interpreter-ios"
        checks["pinnedJITFreeBaseline"] = "\n#define DISABLE_JIT\n" in (baseline / "config.h").read_text() and sha(baseline / "libblink-nojit.a") == manifest["baselineArchiveSHA256"]
        # Blink's software MMU legitimately imports mmap for DATA. An imported
        # mmap symbol alone cannot establish that executable memory was requested.
    else:
        checks["noDirectExecutableMemoryRequests"] = not symbols.intersection({"_mmap", "_mprotect", "_mach_vm_protect", "_vm_protect"})
    qualification = {"scope": "Physical iPhone authored Windows PE/relocation/native-clock/TLS integration only",
        "engine": "jsnow", "buildID": manifest["buildID"], "passed": all(checks.values()), "checks": checks,
        "caseGroups": len(cases), "suiteMilliseconds": report.get("elapsedMilliseconds"),
        "timingScope": "C integration suite only, including intentional20ms loop timeout; not app/game launch or FPS",
        "sourceManifestSHA256": sha(package / "manifest.json"),
        "evidenceSHA256": {n: sha(out / n) for n in ("result.json", "cases.jsonl", "install.json", "launch.json")},
        "fullWindowsProcessQualified": False, "graphicsQualified": False, "gameplayQualified": False,
        "fpsQualified": False, "under60SecondGTAStartupQualified": False, "HALLOWChanged": False,
        "limits": host["limitations"]}
    if comparison:
        qualification["cpuCandidateCeilings"] = comparison_summary
        qualification["comparisonMemoryContracts"] = "Box64 direct pointers versus Blink checked guest MMU; not equivalent full runtime performance"
        qualification["evidenceSHA256"]["comparison.json"] = sha(out / "comparison.json")
    (out / "qualification.json").write_text(json.dumps(qualification, indent=2) + "\n")
    print(json.dumps({k: qualification[k] for k in ("scope", "buildID", "passed", "checks", "caseGroups", "suiteMilliseconds") +
        (("cpuCandidateCeilings",) if comparison else ())}, indent=2))
    if not qualification["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
