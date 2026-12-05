#!/usr/bin/env python3
"""Cross-compile original Windows conformance workloads; never execute them.

Requires the pinned official LLVM-MinGW archive under ThirdParty/downloads.
This script verifies its SHA-256 before extracting/using the toolchain. It
does not install system packages, download games, sign apps or access USB.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TOOLCHAIN_NAME = "llvm-mingw-20260421-ucrt-macos-universal"
ARCHIVE_SHA256 = "bd85a3975723815cef28dbbd2ca2cb0c926f6b348a12a0453f39f7af273cb3f7"


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def main():
    downloads = ROOT / "ThirdParty/downloads"
    archive = downloads / (TOOLCHAIN_NAME + ".tar.xz")
    if not archive.is_file() or digest(archive) != ARCHIVE_SHA256:
        raise SystemExit("Missing or mismatched pinned LLVM-MinGW archive; see ThirdParty/DEPENDENCIES.md")
    toolchain = downloads / TOOLCHAIN_NAME
    if not toolchain.exists():
        with tempfile.TemporaryDirectory(prefix="llvm-mingw-stage-", dir=downloads) as temporary:
            with tarfile.open(archive, "r:xz") as reader:
                reader.extractall(temporary, filter="data")
            staged = Path(temporary) / TOOLCHAIN_NAME
            if not (staged / "bin/x86_64-w64-mingw32-clang").is_file():
                raise SystemExit("Toolchain archive layout differs from expected")
            os.rename(staged, toolchain)
    compiler = toolchain / "bin/x86_64-w64-mingw32-clang"
    cpp = toolchain / "bin/x86_64-w64-mingw32-clang++"
    version = subprocess.check_output([str(compiler), "--version"], text=True, timeout=15).splitlines()[0]
    out = ROOT / "Reports/local/windows-fixtures"
    out.mkdir(parents=True, exist_ok=True)
    # PEInspector is shared with the iOS application. It is an inspector, not
    # an attempt to run the newly generated Windows executables on this Mac.
    inspector = ROOT / ".build/debug/runtime-tool"
    if not inspector.is_file():
        subprocess.run(["swift", "build", "--product", "runtime-tool", "--jobs", "2"], cwd=ROOT, check=True)
    results = []
    minhook_archive = downloads / "minhook-v1.3.4.tar.gz"
    minhook_sha = "1aebeae4ca898330c507860acc2fca2eb335fe446a3a2b8444c3bf8b2660a14e"
    minhook = downloads / "minhook-1.3.4"
    if not minhook_archive.is_file() or digest(minhook_archive) != minhook_sha:
        raise SystemExit("Missing or mismatched official MinHook v1.3.4 archive")
    # Verify extracted source against the pinned archive before compilation.
    with tarfile.open(minhook_archive, "r:gz") as reader:
        for member in reader.getmembers():
            if member.isfile():
                path = downloads / member.name
                archived = reader.extractfile(member).read()
                if not path.is_file() or path.read_bytes() != archived:
                    raise SystemExit("MinHook source differs from pinned upstream: " + member.name)
    minhook_flags = ["-I" + str(minhook / "include"),
                     *[str(minhook / "src" / name) for name in
                       ("hook.c", "buffer.c", "trampoline.c", "hde/hde64.c")]]
    cases = [
        ("api-hooks", compiler, ".c", minhook_flags, {"kernel32.dll"}),
        ("thread-context", compiler, ".c", [], {"kernel32.dll"}),
        ("network", compiler, ".c", ["-lwininet", "-liphlpapi"], {"wininet.dll", "iphlpapi.dll"}),
        ("exec-memory", compiler, ".c", [], {"kernel32.dll"}),
        ("window-gdi", compiler, ".c", ["-luser32", "-lgdi32"], {"user32.dll", "gdi32.dll"}),
        ("d3d11-triangle", cpp, ".cpp", ["-ld3d11", "-ld3dcompiler"], {"d3d11.dll", "d3dcompiler_47.dll"}),
        ("d3d11-geometry", cpp, ".cpp", ["-ld3d11", "-ld3dcompiler"], {"d3d11.dll", "d3dcompiler_47.dll"}),
        ("d3d11-present", cpp, ".cpp", ["-ld3d11", "-ld3dcompiler", "-luser32"],
         {"d3d11.dll", "d3dcompiler_47.dll", "user32.dll"}),
    ]
    for name, cc, suffix, libs, required in cases:
        source = ROOT / "PCGameRuntime/Fixtures" / (name + suffix)
        binary = out / (name + ".exe")
        flags = ["-O2", "-Wall", "-Wextra", "-Werror", "-static", "-Wl,--no-insert-timestamp"]
        if suffix == ".cpp":
            flags += ["-std=c++17"]
        subprocess.run([str(cc), *flags, str(source), "-o", str(binary), *libs], check=True, timeout=120)
        pe = json.loads(subprocess.check_output([str(inspector), "inspect", str(binary)], text=True, timeout=20))
        libraries = sorted({entry["library"].lower() for entry in pe["imports"]})
        if pe["architecture"] != "x86-64" or pe["format"] != "PE32+" or not required.issubset(libraries):
            raise SystemExit("Compiled fixture architecture or imports differ from expected: " + name)
        results.append({"name": name, "source": str(source.relative_to(ROOT)),
                        "sourceSHA256": digest(source), "output": str(binary.relative_to(ROOT)),
                        "outputBytes": binary.stat().st_size, "outputSHA256": digest(binary),
                        "architecture": pe["architecture"], "format": pe["format"],
                        "imports": libraries, "compilerFlags": flags + libs,
                        "compiledAndInspected": True, "executed": False})
        print(name + ": compiled and PE-inspected; NOT EXECUTED", flush=True)
    report = {"scope": "MAC cross-compilation of original Windows workloads",
              "minhookVersion": "1.3.4", "minhookArchiveSHA256": minhook_sha,
              "toolchain": TOOLCHAIN_NAME, "toolchainArchiveSHA256": ARCHIVE_SHA256,
              "compiler": version, "fixtures": results, "physicalIPhoneTested": False,
              "windowsGraphicsExecutionPassed": False}
    (ROOT / "Reports/windows-fixture-build.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
