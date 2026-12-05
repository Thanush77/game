#!/usr/bin/env python3
"""Reproduce borrowed-object lifetime failure, then verify the provider fix.

Uses real Foundation autorelease/deallocation and an explicit stand-in native
table on the Mac; no game, GPU performance or physical-iPhone claim.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--negative-source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists():
        raise ValueError("Fresh output required")
    out.mkdir(parents=True)
    negative = args.negative_source.read_text()
    if "code==7 || code==60 || code==11" in negative:
        raise ValueError("Negative source must predate the borrowed-string fix")
    negative = negative.replace("#if !TARGET_OS_IOS\n", "#if !TARGET_OS_IOS && !defined(PC_JF_PROVIDER_LIFETIME_TEST)\n")
    (out / "provider-negative.m").write_text(negative)
    provider = ROOT / "RuntimeDeviceProbe/JitFreeMetalProvider.m"
    test = ROOT / "Tests/JitFreeMetalProviderLifetimeTests.m"
    sources = {str(p.relative_to(ROOT)): sha(p) for p in (provider, test, Path(__file__).resolve())}
    sdk = subprocess.check_output(["xcrun", "--sdk", "macosx", "--show-sdk-path"], text=True).strip()
    flags = ["xcrun", "clang", "-target", "x86_64-apple-macos14.0", "-isysroot", sdk, "-O1", "-g",
             "-Wall", "-Wextra", "-Werror", "-I" + str(ROOT / "RuntimeDeviceProbe")]
    commands = []

    def run(command, log):
        commands.append([str(c) for c in command])
        result = subprocess.run([str(c) for c in command], capture_output=True, text=True, timeout=45)
        (out / log).write_text(result.stdout + result.stderr)
        if result.returncode:
            raise RuntimeError(log)

    run(flags + ["-fno-objc-arc", "-c", test, "-o", out / "tests.o"], "test-compile.log")
    results = []
    for label, source in (("negative", out / "provider-negative.m"), ("fixed", provider)):
        run(flags + ["-fobjc-arc", "-DPC_JF_PROVIDER_LIFETIME_TEST=1", "-c", source, "-o", out / (label + ".o")], label + "-compile.log")
        binary = out / label
        run(["xcrun", "clang", out / "tests.o", out / (label + ".o"), "-framework", "Foundation", "-framework", "Metal", "-o", binary], label + "-link.log")
        result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=10)
        (out / (label + ".jsonl")).write_text(result.stdout)
        (out / (label + ".stderr.log")).write_text(result.stderr)
        rows = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
        results.append({"variant": label, "returncode": result.returncode, "rows": rows})
    before, after = results
    def summary(record, failures):
        rows = [r for r in record["rows"] if r.get("summary")]
        return len(rows) == 1 and rows[0]["checks"] == 12 and rows[0]["failures"] == failures
    report = {"scope": "Real Foundation lifetime across ARC provider/MRC factory; stand-in native table, no GPU or GTA",
              "passed": before["returncode"] == 1 and after["returncode"] == 0 and summary(before, 3) and summary(after, 0),
              "results": results, "sourcesSHA256": sources, "negativeOriginalSHA256": sha(args.negative_source), "commands": commands}
    if any(sha(ROOT / n) != h for n, h in sources.items()):
        raise ValueError("Test sources changed")
    (out / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": report["passed"], "negativeFailures": 3, "fixedChecks": 12}))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
