#!/usr/bin/env python3
"""Run original atomic adapter tests on Mac; cross-compile for iOS only."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Reports/local"
OUT.mkdir(parents=True, exist_ok=True)
SOURCE = "Scripts/test_fex_atomic_ref.cpp"
FLAGS = ["-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror", "-I", "ThirdParty/Compat"]

def run(args):
    return subprocess.check_output(args, cwd=ROOT, text=True, stderr=subprocess.STDOUT, timeout=60)

run(["clang++", *FLAGS, "-mcx16", "-pthread", SOURCE, "-o", str(OUT / "test-fex-atomic-ref")])
result = run([str(OUT / "test-fex-atomic-ref")])
run(["xcrun", "--sdk", "iphoneos", "clang++", "-target", "arm64-apple-ios17.0", *FLAGS,
     "-c", SOURCE, "-o", str(OUT / "test-fex-atomic-ref-ios.o")])
architecture = run(["lipo", "-archs", str(OUT / "test-fex-atomic-ref-ios.o")]).strip()
symbols = run(["nm", "-u", str(OUT / "test-fex-atomic-ref-ios.o")])
assert architecture == "arm64"
assert "__atomic_" not in symbols, "Unexpected out-of-line atomic runtime dependency"
report = {"scope": "Original FEX atomic adapter tests, not guest execution",
          "macExecutionPassed": True, "macOutput": result.strip(),
          "iosCrossCompilePassed": True, "iosArchitecture": architecture,
          "unresolvedAtomicLibraryCalls": False, "physicalIPhoneExecuted": False,
          "adapterSHA256": hashlib.sha256((ROOT / "ThirdParty/Compat/FEXAtomicRef.h").read_bytes()).hexdigest(),
          "testSourceSHA256": hashlib.sha256((ROOT / SOURCE).read_bytes()).hexdigest()}
(ROOT / "Reports/fex-atomic-adapter.json").write_text(json.dumps(report, indent=2) + "\n")
print(result, end="")
print("iOS ARM64 object compiled; physical execution not tested.")
