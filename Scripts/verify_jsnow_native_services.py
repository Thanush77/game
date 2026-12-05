#!/usr/bin/env python3
"""Check native Wine service forwarding against the unchanged AMD64 routines.

One host suite, plus ARM64 iOS compilation. No app installation, JIT setup,
game modification, network access, or device performance claim.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ["Tests/JitFreeNativeMemoryBoundaryTests.c", "Tests/JitFreeNativeMemoryProbe.c",
           "RuntimeDeviceProbe/JitFreePEImage.c", "Tests/BlinkUnicornAdapter.c"]
INPUTS = SOURCES + ["Tests/JitFreeNativeMemoryProbe.h", "Tests/BlinkUnicornAdapter.h",
                   "RuntimeDeviceProbe/JitFreePEImage.h", "Tests/JitFreeGtaStartupProbe.c",
                   "PCGameRuntime/Fixtures/jit-free-wine-process/ntdll.dll",
                   "ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a",
                   "Scripts/verify_jsnow_native_services.py"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.relative_to(ROOT / "Reports/local")
    out.mkdir(parents=True, exist_ok=False)
    identities = {name: sha(ROOT / name) for name in INPUTS}
    commands = []

    def run(command, name, timeout=120, env=None):
        commands.append(command)
        result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=timeout)
        (out / (name + ".stdout.log")).write_text(result.stdout)
        (out / (name + ".stderr.log")).write_text(result.stderr)
        result.check_returncode()
        return result

    start = time.monotonic()
    include = ["-ITests", "-IRuntimeDeviceProbe",
               "-IThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include",
               "-iquote", "ThirdParty/downloads/blink-interpreter"]
    compile_command = ["xcrun", "clang", "-target", "x86_64-apple-macos14.8", "-std=c11",
                       "-Wall", "-Wextra", "-Werror", "-O1", "-g", "-fsanitize=address,undefined",
                       "-fno-omit-frame-pointer", "-DPC_BLINK_BLOCK_DISPATCH=1"]
    run(compile_command + include + SOURCES + [INPUTS[-2], "-pthread", "-lm", "-o", str(out / "checks")], "host-build")
    checks = run([str(out / "checks"), INPUTS[-3]], "host-checks",
                 env=dict(os.environ, ASAN_OPTIONS="halt_on_error=1", UBSAN_OPTIONS="halt_on_error=1"))
    rows = [json.loads(line) for line in checks.stdout.splitlines() if line.startswith("{")]
    if len(rows) != 1 or not rows[0].get("passed") or rows[0]["originalNtdllDifferentialCases"] < 200:
        raise ValueError("Expected original-Wine native service differential did not complete")
    sdk = subprocess.check_output(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"], text=True).strip()
    ios_object = out / "native-services-arm64.o"
    run(["xcrun", "clang", "-target", "arm64-apple-ios18.0", "-isysroot", sdk, "-std=c11",
         "-O3", "-Wall", "-Wextra", "-Werror"] + include +
        ["-c", "Tests/JitFreeNativeMemoryProbe.c", "-o", str(ios_object)], "ios-compile")
    imports = run(["xcrun", "nm", "-u", str(ios_object)], "ios-imports").stdout
    symbols = {line.split()[-1] for line in imports.splitlines() if line.split()}
    executable_apis = sorted(symbols & {"_mmap", "_mprotect", "_vm_protect", "_mach_vm_protect",
                                       "_pthread_jit_write_protect_np", "_ptrace", "_task_for_pid"})
    if executable_apis:
        raise ValueError("Unexpected executable-memory/debugging API in native service object")
    changed = [name for name, digest in identities.items() if sha(ROOT / name) != digest]
    if changed:
        raise ValueError("Source changed during validation: " + ", ".join(changed))
    report = dict(rows[0], scope="Host Wine native-service ABI differential and ARM64 iOS compilation; not gameplay or performance",
                  elapsedSeconds=time.monotonic()-start, sourcesSHA256=identities,
                  originalWineFixtureSHA256=identities[INPUTS[-3]], commands=commands,
                  addressSanitizer=True, undefinedBehaviorSanitizer=True,
                  upstreamCPUArchiveInstrumented=False, arm64ObjectSHA256=sha(ios_object),
                  nativeObjectExecutableMemoryImports=executable_apis,
                  nativeServices=["memcpy", "memmove", "memset", "RtlCompareMemory", "RtlCompareMemoryUlong"],
                  runtimeCodeGeneration=False, helperAppRequired=False, newUserPermissionRequired=False,
                  gameFilesModified=False, phoneTested=False, gameSpeedupMeasured=False,
                  gameplayQualified=False, fpsQualified=False, thermalImprovementQualified=False)
    (out / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("passed", "checks", "originalNtdllDifferentialCases", "elapsedSeconds", "phoneTested", "fpsQualified")}))


if __name__ == "__main__":
    main()
