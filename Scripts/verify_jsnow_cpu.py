#!/usr/bin/env python3
"""Verify native jsnow CPU fixtures and original Wine leaf routines on the Mac.

No Windows process or game is launched. The original DLL is mapped as data;
only the two named CPU-only routines are entered by the interpreter.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import time

from build_jsnow_cpu import ROOT, SOURCE, PIN, sha
from test_wine_export_iat import mapped_pe

NTDLL = ROOT / "ThirdParty/build/wine-interpreter-x64/dlls/ntdll/x86_64-windows/ntdll.dll"
NTDLL_SHA = "2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b"


def export(image, directory, wanted):
    address, length = directory
    if not address or address + length > len(image) or length < 40:
        raise ValueError("Invalid original export directory")
    function_count, name_count, funcs, names, ordinals = struct.unpack_from("<IIIII", image, address + 20)
    if (funcs + 4 * function_count > len(image) or names + 4 * name_count > len(image)
            or ordinals + 2 * name_count > len(image)):
        raise ValueError("Invalid original export tables")
    for i in range(name_count):
        ptr = struct.unpack_from("<I", image, names + 4*i)[0]
        if ptr >= len(image):
            raise ValueError("Invalid original export name")
        end = image.index(0, ptr)
        if image[ptr:end].decode("ascii") == wanted:
            ordinal = struct.unpack_from("<H", image, ordinals + 2*i)[0]
            if ordinal >= function_count:
                raise ValueError("Invalid export ordinal")
            entry = struct.unpack_from("<I", image, funcs + 4*ordinal)[0]
            if entry >= len(image) or address <= entry < address + length:
                raise ValueError("Invalid or forwarded export")
            return entry
    raise ValueError("Missing original routine: " + wanted)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    core, out = args.core.resolve(), args.output.resolve()
    if out.exists():
        raise ValueError("A fresh output is required")
    receipt = json.loads((core / "result.json").read_text())
    if not receipt["passed"] or receipt["platform"] != "macos" or receipt["sourceCommit"] != PIN:
        raise ValueError("A passed native Mac CPU archive is required")
    if receipt["builderSHA256"] != sha(ROOT / "Scripts/build_jsnow_cpu.py"):
        raise ValueError("Core build script changed after compilation")
    if receipt["guardSHA256"] != sha(ROOT / "jsnow/CPU/AppleBuildGuard.h"):
        raise ValueError("Native build guard changed")
    if receipt.get("pollPatchSHA256") != sha(ROOT / "jsnow/CPU/RunPollPatch.py") or receipt.get("generatedInterpreterSHA256") != sha(core / "generated-x64run.c"):
        raise ValueError("Host polling overlay changed")
    if receipt["archiveOutputSHA256"] != sha(core / "libjsnow_cpu_core.a"):
        raise ValueError("Core archive changed")
    for name, digest in receipt["sourcesSHA256"].items():
        if sha(SOURCE / name) != digest:
            raise ValueError("Core source changed: " + name)
    if sha(NTDLL) != NTDLL_SHA:
        raise ValueError("The exact original AMD64 Wine DLL is required")
    image, directories, preferred, machine = mapped_pe(NTDLL)
    if machine != 0x8664:
        raise ValueError("AMD64 Wine required")
    names = ("RtlComputeCrc32", "RtlCompareMemory")
    entries = [export(image, directories[0], n) for n in names]
    out.mkdir(parents=True)
    (out / "original-wine-image.bin").write_bytes(image)
    flags = receipt["compilerFlags"] + ["-I" + str(ROOT / "jsnow/CPU")]
    sources = [ROOT / "jsnow/CPU/ApplePrototypeHost.c", ROOT / "jsnow/Tests/CPUChecks.c"]
    objects = []
    start = time.monotonic()
    for source in sources:
        obj = out / (source.stem + ".o")
        with (out / (source.stem + ".log")).open("w") as log:
            subprocess.run(["xcrun", "clang"] + flags + ["-Wall", "-Wextra", "-Werror", "-c", str(source), "-o", str(obj)],
                           check=True, stdout=log, stderr=subprocess.STDOUT, timeout=45)
        objects.append(str(obj))
    binary = out / "jsnow-cpu-checks"
    with (out / "link.log").open("w") as log:
        subprocess.run(["xcrun", "clang", "-target", receipt["target"]] + objects +
                       [str(core / "libjsnow_cpu_core.a"), "-Wl,-dead_strip", "-pthread", "-lm", "-o", str(binary)],
                       check=True, stdout=log, stderr=subprocess.STDOUT, timeout=30)
    command = [str(binary), str(out / "original-wine-image.bin")] + [str(n) for n in entries]
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    (out / "execution.jsonl").write_text(result.stdout)
    (out / "execution.stderr.log").write_text(result.stderr)
    cases = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
    groups = [c for c in cases if "case" in c]
    summaries = [c for c in cases if c.get("summary")]
    imports = subprocess.check_output(["xcrun", "nm", "-u", str(binary)], text=True)
    (out / "imports.txt").write_text(imports)
    executable_memory_imports = [s for s in ("_mprotect", "_mach_vm_protect", "_vm_protect", "_mmap")
                                 if any(line.split() and line.split()[-1] == s for line in imports.splitlines())]
    report = {"scope": "Native Mac CPU-only execution, not an iPhone, Windows process, or game",
              "passed": result.returncode == 0 and len(groups) == 15 and len(summaries) == 1
                        and summaries[0]["failures"] == 0 and all(c["passed"] for c in groups)
                        and not executable_memory_imports,
              "returncode": result.returncode, "groups": groups, "sourceCommit": PIN,
              "coreReceiptSHA256": sha(core / "result.json"), "binarySHA256": sha(binary),
              "sourcesSHA256": {str(s.relative_to(ROOT)): sha(s) for s in sources + [ROOT / "jsnow/CPU/CPUPrototype.h", ROOT / "jsnow/CPU/TrustedSession.h", Path(__file__).resolve()]},
              "originalWineDLLSHA256": NTDLL_SHA, "exportRVAs": dict(zip(names, entries)),
              "nativeExecutableMemoryImports": executable_memory_imports,
              "elapsedSeconds": time.monotonic() - start, "guestJITCompiled": False,
              "windowsProcessQualified": False, "physicalIPhoneTested": False,
              "graphicsQualified": False, "gameplayQualified": False, "fpsQualified": False,
              "limitations": ["Trusted fixtures only; no validated loader for arbitrary uploads",
                              "Windows/Linux services, CPUID and general signal delivery are not provided",
                              "Direct host addresses; guest data-access fencing is not implemented",
                              "Serial execution; no Windows thread or callback lifecycle",
                              "Host timing cannot establish iPhone speed or game FPS"]}
    (out / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("scope", "passed", "returncode", "elapsedSeconds", "groups")}, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
