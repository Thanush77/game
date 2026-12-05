#!/usr/bin/env python3
"""Build the pinned candidate's CPU libraries for iOS; never install or execute.

Source and submodule retrieval are separate, explicit steps. No game files,
signing credentials, devices or application targets are accessed here.
"""
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "ThirdParty/downloads/madeira/FEX"
PIN = "0f8edf8f6383ae8085e0ffac511c789cdae97514"
DEPENDENCIES = {
    "External/fmt": "407c905e45ad75fc29bf0f9bb7c5c2fd3475976f",
    "External/xxhash": "e626a72bc2321cd320e953a0ccf1584cad60f363",
    "External/range-v3": "ca1388fb9da8e69314dda222dc7b139ca84e092f",
    "External/unordered_dense": "3234af2c03549bc85656bfd3a86993bf1cd8aef1",
}
PATCH = ROOT / "ThirdParty/patches/fex-ios-build-fixes.patch"


def read(command):
    return subprocess.check_output(command, cwd=ROOT, text=True, timeout=30).strip()


def main():
    report = {
        "checkedAtUTC": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "scope": "MAC cross-compilation of candidate FEX CPU libraries for iOS ARM64",
        "sourceCommit": PIN, "dependencyCommits": DEPENDENCIES,
        "result": "NOT_STARTED", "linkedIntoApp": False,
        "guestInstructionsExecuted": False, "physicalIPhoneTested": False,
    }
    code = 1
    log = ROOT / "Reports/local/fex-ios-build.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    try:
        for directory, pin in [(SOURCE, PIN), *((SOURCE / k, v) for k, v in DEPENDENCIES.items())]:
            if read(["git", "-C", str(directory), "rev-parse", "HEAD"]) != pin:
                raise RuntimeError("Unexpected source commit: " + str(directory.relative_to(ROOT)))
            if directory != SOURCE and read(["git", "-C", str(directory), "diff", "--name-only", "HEAD"]):
                raise RuntimeError("Tracked source changes require an explicitly recorded patch")
        diff_command = ["git", "-C", str(SOURCE), "diff", "--binary", "HEAD", "--", ".", ":(exclude)External"]
        patch_data = PATCH.read_bytes()
        observed = subprocess.check_output(diff_command, timeout=30)
        if not observed:
            subprocess.run(["git", "-C", str(SOURCE), "apply", "--check", str(PATCH)], check=True, timeout=30)
            subprocess.run(["git", "-C", str(SOURCE), "apply", str(PATCH)], check=True, timeout=30)
            observed = subprocess.check_output(diff_command, timeout=30)
        if observed != patch_data:
            raise RuntimeError("FEX changes differ from the recorded patch; preserve and review them")
        report["patch"] = {"path": str(PATCH.relative_to(ROOT)), "sha256": hashlib.sha256(patch_data).hexdigest()}
        adapter = ROOT / "ThirdParty/Compat/FEXAtomicRef.h"
        report["atomicAdapterSHA256"] = hashlib.sha256(adapter.read_bytes()).hexdigest()
        report["xcode"] = read(["xcodebuild", "-version"])
        cmake = str(ROOT / ".venv/bin/cmake")
        source = str(SOURCE.relative_to(ROOT))
        build = source + "/build-ios"
        configure = [cmake, "-S", source, "-B", build, "-G", "Unix Makefiles",
            "-DCMAKE_SYSTEM_NAME=iOS", "-DCMAKE_SYSTEM_PROCESSOR=arm64",
            "-DCMAKE_OSX_ARCHITECTURES=arm64", "-DCMAKE_OSX_SYSROOT=iphoneos",
            "-DCMAKE_OSX_DEPLOYMENT_TARGET=17.0", "-DCMAKE_BUILD_TYPE=Release",
            "-DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY",
            "-DCMAKE_CXX_FLAGS=-I" + str(ROOT / "ThirdParty/Compat"),
            "-DBUILD_TESTING=OFF", "-DBUILD_THUNKS=OFF", "-DBUILD_FEXCONFIG=OFF",
            "-DBUILD_FEX_LINUX_TESTS=OFF", "-DENABLE_FEX_ALLOCATOR=OFF",
            "-DENABLE_ASSERTIONS=OFF", "-DENABLE_CCACHE=OFF", "-DENABLE_LTO=OFF",
            "-DENABLE_OFFLINE_TELEMETRY=OFF", "-DTUNE_CPU=none",
            "-DCMAKE_DISABLE_FIND_PACKAGE_fmt=TRUE",
            "-DCMAKE_DISABLE_FIND_PACKAGE_range-v3=TRUE",
            "-DCMAKE_DISABLE_FIND_PACKAGE_unordered_dense=TRUE"]
        compile_command = [cmake, "--build", build, "--target", "FEXCore", "FEXCore_Base", "JemallocLibs", "--parallel", "2"]
        report["commands"] = [[".venv/bin/cmake", *c[1:]] for c in [configure, compile_command]]
        with log.open("w") as output:
            for stage, command in [("configure", configure), ("compile", compile_command)]:
                report["stage"] = stage
                print(stage + ": " + str(log.relative_to(ROOT)), flush=True)
                subprocess.run(command, cwd=ROOT, stdout=output, stderr=subprocess.STDOUT,
                               check=True, timeout=1800)
        libraries = []
        for name in ["FEXCore/Source/libFEXCore.a", "FEXCore/Source/libFEXCore_Base.a",
                     "FEXCore/Source/libJemallocLibs.a", "External/fmt/libfmt.a",
                     "External/cephes/libcephes_128bit.a", "External/xxhash/cmake_unofficial/libxxhash.a",
                     "External/SoftFloat-3e/libsoftfloat_3e.a"]:
            library = SOURCE / "build-ios" / name
            architectures = read(["lipo", "-archs", str(library)])
            if architectures != "arm64":
                raise RuntimeError("Unexpected CPU library architecture: " + architectures)
            with library.open("rb") as stream:
                checksum = hashlib.file_digest(stream, "sha256").hexdigest()
            libraries.append({"path": str(library.relative_to(ROOT)), "bytes": library.stat().st_size,
                              "architecture": architectures, "sha256": checksum})
        report["libraries"] = libraries
        report["result"] = "COMPILED_NOT_EXECUTED"
        code = 0
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        report["result"] = "BLOCKED"
        report["error"] = str(error)
        print(str(error), file=sys.stderr)
    finally:
        report["log"] = str(log.relative_to(ROOT))
        (ROOT / "Reports/fex-ios-build.json").write_text(json.dumps(report, indent=2) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
