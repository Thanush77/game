#!/usr/bin/env python3
"""Strict iOS dynamic-library link check; no installation or execution."""
import datetime
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "ThirdParty/downloads/madeira/FEX"
BUILD = SOURCE / "build-ios"
OUT = ROOT / "Reports/local"
report = {"checkedAtUTC": datetime.datetime.now(datetime.timezone.utc).isoformat(),
          "scope": "iOS ARM64 link check of candidate FEX context API",
          "executed": False, "linkedIntoApp": False, "result": "NOT_STARTED"}
libraries = [BUILD / relative for relative in [
    "FEXCore/Source/libFEXCore.a", "FEXCore/Source/libFEXCore_Base.a",
    "FEXCore/Source/libJemallocLibs.a", "External/fmt/libfmt.a",
    "External/cephes/libcephes_128bit.a", "External/xxhash/cmake_unofficial/libxxhash.a",
    "External/SoftFloat-3e/libsoftfloat_3e.a",
]]
code = 1
try:
    missing = [str(path.relative_to(ROOT)) for path in libraries if not path.is_file()]
    if missing:
        report["missingLibraries"] = missing
        raise RuntimeError("Required candidate archives are missing")
    # Reuse the actual successful core compile flags so generated headers,
    # architecture definitions and library configuration match the archives.
    entries = json.loads((BUILD / "compile_commands.json").read_text())
    entry = next(item for item in entries if item["file"].endswith("/Interface/Context/Context.cpp"))
    import shlex
    command = entry.get("arguments") or shlex.split(entry["command"])
    flags = command[1:]
    flags.pop(flags.index("-o") + 1); flags.remove("-o")
    flags.remove("-c"); flags.remove(entry["file"])
    flags = [f for f in flags if f not in ["-fvisibility=hidden", "-fvisibility-inlines-hidden"]]
    out = OUT / "libFEXLinkCheck.dylib"
    args = [command[0], *flags, "-dynamiclib", "-Wl,-undefined,error",
            str(ROOT / "Scripts/fex_ios_link_check.cpp"), str(ROOT / "ThirdParty/Compat/FEXAppleCache.cpp"),
            *(str(p) for p in libraries), "-o", str(out)]
    result = subprocess.run(args, cwd=entry["directory"], text=True, capture_output=True, timeout=120)
    (OUT / "fex-ios-link.log").write_text(result.stdout + result.stderr)
    report["exitCode"] = result.returncode
    report["result"] = "LINKED_NOT_EXECUTED" if result.returncode == 0 else "BLOCKED"
    report["log"] = "Reports/local/fex-ios-link.log"
    report["libraries"] = [str(p.relative_to(ROOT)) for p in libraries]
    report["cacheBridgeSHA256"] = hashlib.sha256((ROOT / "ThirdParty/Compat/FEXAppleCache.cpp").read_bytes()).hexdigest()
    if result.returncode:
        print(result.stderr[-12000:])
    else:
        report["outputArchitecture"] = subprocess.check_output(["lipo", "-archs", str(out)], text=True).strip()
    code = result.returncode
except (RuntimeError, OSError, subprocess.SubprocessError, StopIteration, ValueError) as error:
    report["result"] = "BLOCKED"
    report["error"] = str(error)
    print(str(error))
finally:
    (ROOT / "Reports/fex-ios-link.json").write_text(json.dumps(report, indent=2) + "\n")
raise SystemExit(code)
