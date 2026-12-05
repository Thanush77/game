#!/usr/bin/env python3
"""Compile jsnow's isolated native CPU core from pinned, unmodified Box64.

This builds an archive, not a runnable Windows environment. No Android, guest
JIT, installation, permissions preparation, or game execution is performed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
import tarfile
import time
import sys

ROOT = Path(__file__).resolve().parents[1]
PIN = "ae3412c1bf9179b341996e18b656f11fd145f01e"
ARCHIVE_SHA = "d1cce91ee1863e3d0eca65faaa28a8c8d2e05783077e081d7857ee0df06fbee5"
SOURCE = ROOT / ("ThirdParty/downloads/jsnow-box64-" + PIN[:12]) / ("box64-" + PIN)
sys.path.insert(0, str(ROOT / "jsnow/CPU"))
from RunPollPatch import patch_run


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--platform", choices=("macos", "ios"), required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists():
        raise ValueError("A fresh output directory is required")
    archive = SOURCE.parent / "source.tar.gz"
    if sha(archive) != ARCHIVE_SHA:
        raise ValueError("Pinned source archive mismatch")
    cmake = (SOURCE / "CMakeLists.txt").read_text()
    section = re.search(r"set\(INTERPRETER\s+(.*?)\n\)", cmake, re.S)
    sources = re.findall(r'"\$\{BOX64_ROOT\}/([^\"]+)"', section.group(1))
    sources += ["src/emu/" + n for n in (
        "x64run_private.c", "x64primop.c", "x87emu_private.c",
        "x64compstrings.c", "x64shaext.c", "x64emu.c")]
    # Compile against precisely the archive's sources and headers. Never patch
    # a shared upstream tree while another runtime might depend on it.
    checked = set(sources) | {"CMakeLists.txt"}
    checked |= {str(p.relative_to(SOURCE)) for p in (SOURCE / "src").rglob("*.h")}
    prefix = "box64-" + PIN + "/"
    with tarfile.open(archive, "r:gz") as tar:
        for name in sorted(checked):
            original = tar.extractfile(prefix + name)
            if original is None or original.read() != (SOURCE / name).read_bytes():
                raise ValueError("Upstream source modified: " + name)
    sdk = "iphoneos" if args.platform == "ios" else "macosx"
    sdk_path = subprocess.check_output(
        ["xcrun", "--sdk", sdk, "--show-sdk-path"], text=True).strip()
    target = "arm64-apple-ios18.0" if args.platform == "ios" else platform.machine() + "-apple-macos14.0"
    out.mkdir(parents=True)
    poll_patch = ROOT / "jsnow/CPU/RunPollPatch.py"
    generated_run = out / "generated-x64run.c"
    generated_run.write_text(patch_run((SOURCE / "src/emu/x64run.c").read_text()))
    guard = ROOT / "jsnow/CPU/AppleBuildGuard.h"
    flags = ["-target", target, "-isysroot", sdk_path, "-O2", "-g",
             "-fno-strict-aliasing", "-fvisibility=hidden", "-D_DARWIN_C_SOURCE",
             "-UDYNAREC", "-UHAVE_TRACE", "-Wno-macro-redefined",
             "-include", str(guard)]
    flags += ["-I" + str(SOURCE / p) for p in ("src/include", "src", "src/emu")]
    report = {"scope": "Native CPU archive compilation only; no Windows or game execution",
              "sourceCommit": PIN, "archiveSHA256": ARCHIVE_SHA,
              "platform": args.platform, "target": target, "compilerFlags": flags,
              "guestJITCompiled": False, "androidBootRequiredForArchive": False,
              "windowsRuntimeQualified": False, "gameplayQualified": False,
              "fpsQualified": False, "passed": False, "files": [],
              "sourcesSHA256": {n: sha(SOURCE / n) for n in sorted(checked)},
              "guardSHA256": sha(guard), "builderSHA256": sha(Path(__file__).resolve())}
    report["pollPatchSHA256"] = sha(poll_patch)
    report["generatedInterpreterSHA256"] = sha(generated_run)
    report["interpreterModification"] = "Generated Run copy adds a public host deadline poll every4096 outer instructions; upstream tree unchanged"
    start = time.monotonic()
    try:
        objects = []
        for name in sources:
            remaining = 480 - (time.monotonic() - start)
            if remaining <= 0:
                raise TimeoutError("CPU compile exceeded its 480-second budget")
            obj = out / (Path(name).stem + ".o")
            compiled = generated_run if name == "src/emu/x64run.c" else SOURCE / name
            command = ["xcrun", "clang"] + flags + ["-c", str(compiled), "-o", str(obj)]
            with (out / (obj.stem + ".log")).open("w") as log:
                result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT,
                                        timeout=min(90, remaining))
            report["files"].append({"source": name, "returncode": result.returncode})
            if result.returncode:
                raise RuntimeError("CPU compilation failed: " + name)
            objects.append(str(obj))
        subprocess.run(["xcrun", "libtool", "-static", "-o", str(out / "libjsnow_cpu_core.a")] + objects,
                       check=True, capture_output=True, timeout=30)
        report["archiveOutputSHA256"] = sha(out / "libjsnow_cpu_core.a")
        report["passed"] = True
    except Exception as error:
        report["error"] = str(error)
        raise
    finally:
        report["elapsedSeconds"] = time.monotonic() - start
        (out / "result.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps({k: report[k] for k in ("scope", "platform", "passed", "elapsedSeconds")}))


if __name__ == "__main__":
    main()
