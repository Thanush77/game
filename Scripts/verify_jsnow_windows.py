#!/usr/bin/env python3
"""Check the native jsnow bridge against an existing authored Windows PE.

PE mapping, DIR64 relocation, imported native clocks and static TLS lifecycle;
not full Wine process initialization, graphics, GTA, or performance validation.
"""
import argparse
import json
from pathlib import Path
import subprocess
import time

from build_jsnow_cpu import ROOT, SOURCE, PIN, sha
from make_jit_free_tls_fixture import fixture

SOURCES = ["jsnow/CPU/ApplePrototypeHost.c", "jsnow/Windows/TrustedPEBridge.c",
           "RuntimeDeviceProbe/JitFreePEImage.c", "jsnow/Tests/WindowsFixtureChecks.c",
           "Tests/JitFreeNativeClock.c"]
HEADERS = ["jsnow/CPU/CPUPrototype.h", "jsnow/CPU/TrustedSession.h",
           "jsnow/Windows/TrustedPEBridge.h", "jsnow/Tests/WindowsFixtureChecks.h",
           "RuntimeDeviceProbe/JitFreePEImage.h", "RuntimeDeviceProbe/JitFreeWineBridge.h"]
FIXTURE = ROOT / "PCGameRuntime/Fixtures/jit-free-tls-x64.exe"


def validate_core(core, platform):
    receipt = json.loads((core / "result.json").read_text())
    if not receipt["passed"] or receipt["platform"] != platform or receipt["sourceCommit"] != PIN:
        raise ValueError("Matching native CPU archive required")
    if receipt["builderSHA256"] != sha(ROOT / "Scripts/build_jsnow_cpu.py"):
        raise ValueError("Core build script changed")
    if receipt["guardSHA256"] != sha(ROOT / "jsnow/CPU/AppleBuildGuard.h"):
        raise ValueError("Build guard changed")
    if receipt.get("pollPatchSHA256") != sha(ROOT / "jsnow/CPU/RunPollPatch.py") or receipt.get("generatedInterpreterSHA256") != sha(core / "generated-x64run.c"):
        raise ValueError("Host polling overlay changed")
    if receipt["archiveOutputSHA256"] != sha(core / "libjsnow_cpu_core.a"):
        raise ValueError("Core archive changed")
    for name, digest in receipt["sourcesSHA256"].items():
        if sha(SOURCE / name) != digest:
            raise ValueError("Upstream source changed: " + name)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    core, out = args.core.resolve(), args.output.resolve()
    receipt = validate_core(core, "macos")
    if out.exists():
        raise ValueError("Fresh output required")
    if FIXTURE.read_bytes() != fixture()[0]:
        raise ValueError("The exact existing authored Windows fixture is required")
    tracked = SOURCES + HEADERS + ["Scripts/verify_jsnow_windows.py", "Scripts/make_jit_free_tls_fixture.py"]
    source_hashes = {n: sha(ROOT / n) for n in tracked}
    out.mkdir(parents=True)
    begin = time.monotonic()
    flags = receipt["compilerFlags"] + ["-I" + str(ROOT / "jsnow/CPU"), "-Wall", "-Wextra", "-Werror",
        "-fsanitize=address,undefined", "-fno-omit-frame-pointer"]
    objects = []
    for name in SOURCES:
        obj = out / (Path(name).stem + ".o")
        with (out / (obj.stem + ".log")).open("w") as log:
            subprocess.run(["xcrun", "clang"] + flags + ["-c", str(ROOT / name), "-o", str(obj)],
                           check=True, stdout=log, stderr=subprocess.STDOUT, timeout=45)
        objects.append(str(obj))
    binary = out / "jsnow-windows-checks"
    with (out / "link.log").open("w") as log:
        subprocess.run(["xcrun", "clang", "-target", receipt["target"], "-fsanitize=address,undefined"] + objects +
                       [str(core / "libjsnow_cpu_core.a"), "-Wl,-dead_strip", "-pthread", "-lm", "-o", str(binary)],
                       check=True, stdout=log, stderr=subprocess.STDOUT, timeout=30)
    try:
        result = subprocess.run([str(binary), str(FIXTURE)], capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired as error:
        def decoded(value):
            return value.decode(errors="replace") if isinstance(value, bytes) else value or ""
        result = subprocess.CompletedProcess(error.cmd, 124, decoded(error.stdout), decoded(error.stderr) + "\nHost deadline:30seconds\n")
    (out / "cases.jsonl").write_text(result.stdout)
    (out / "execution.stderr.log").write_text(result.stderr)
    rows = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
    cases = [r for r in rows if "case" in r]
    summaries = [r for r in rows if r.get("summary")]
    imports = subprocess.check_output(["xcrun", "nm", "-u", str(binary)], text=True)
    (out / "imports.txt").write_text(imports)
    memory_imports = [s for s in ("_mprotect", "_mach_vm_protect", "_vm_protect", "_mmap")
                      if any(line.split() and line.split()[-1] == s for line in imports.splitlines())]
    report = {"scope": "Mac native trusted Windows PE/clock/TLS integration; not GTA or a complete Windows process",
              "passed": result.returncode == 0 and len(cases) == 18 and all(r["passed"] for r in cases)
                        and len(summaries) == 1 and summaries[0]["failures"] == 0 and not memory_imports,
              "returncode": result.returncode, "groups": cases, "sourceCommit": PIN,
              "coreReceiptSHA256": sha(core / "result.json"), "binarySHA256": sha(binary),
              "fixtureSHA256": sha(FIXTURE), "sourcesSHA256": source_hashes,
              "addressSanitizer": True, "undefinedBehaviorSanitizer": True,
              "upstreamCPUArchiveInstrumented": False, "nativeExecutableMemoryImports": memory_imports,
              "elapsedSeconds": time.monotonic() - begin, "guestJITCompiled": False,
              "fullWindowsProcessQualified": False, "graphicsQualified": False,
              "gameplayQualified": False, "fpsQualified": False,
              "limitations": ["Only repository-authored trusted PE fixtures; raw CPU data accesses are not fenced",
                  "Native callbacks and long REP operations are not arbitrarily preemptible; polls every4096 outer instructions",
                  "Two imported clock services; no full process manager, OS threading, native graphics or uploaded games",
                  "No backend speed comparison or iPhone performance claim"]}
    if any(sha(ROOT / n) != h for n, h in source_hashes.items()):
        raise ValueError("Sources changed during verification")
    (out / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("scope", "passed", "returncode", "elapsedSeconds", "groups")}, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
