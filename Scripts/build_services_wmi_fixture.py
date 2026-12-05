#!/usr/bin/env python3
"""Build one original x64 service/WMI probe; no app, game or device changes."""
from pathlib import Path
import datetime
import json
import subprocess
from build_windows_fixtures import TOOLCHAIN_NAME, ARCHIVE_SHA256, digest

ROOT = Path(__file__).resolve().parents[1]
downloads = ROOT / "ThirdParty/downloads"
archive = downloads / (TOOLCHAIN_NAME + ".tar.xz")
if not archive.is_file() or digest(archive) != ARCHIVE_SHA256:
    raise SystemExit("Pinned compiler archive missing or changed")
compiler = downloads / TOOLCHAIN_NAME / "bin/x86_64-w64-mingw32-clang++"
source = ROOT / "PCGameRuntime/Fixtures/services-wmi.cpp"
output = ROOT / "Reports/local/windows-fixtures/services-wmi.exe"
output.parent.mkdir(parents=True, exist_ok=True)
flags = ["-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", "-static", "-Wl,--no-insert-timestamp"]
libs = ["-ladvapi32", "-lole32", "-loleaut32", "-lwbemuuid", "-luser32"]
subprocess.run([str(compiler), *flags, str(source), "-o", str(output), *libs], check=True, timeout=120)
inspector = ROOT / ".build/debug/runtime-tool"
pe = json.loads(subprocess.check_output([str(inspector), "inspect", str(output)], text=True, timeout=20))
imports = sorted({entry["library"].lower() for entry in pe["imports"]})
if pe["architecture"] != "x86-64" or not {"advapi32.dll", "ole32.dll", "oleaut32.dll"}.issubset(imports):
    raise SystemExit("Unexpected probe machine or imports")
record = dict(status="COMPILED_NOT_EXECUTED", checkedAtUTC=datetime.datetime.now(datetime.timezone.utc).isoformat(),
              source=str(source.relative_to(ROOT)), sourceSHA256=digest(source),
              output=str(output.relative_to(ROOT)), outputSHA256=digest(output), bytes=output.stat().st_size,
              compilerArchiveSHA256=ARCHIVE_SHA256, flags=flags + libs, imports=imports,
              timeoutSeconds=90, physicalIPhoneTested=False, gameCodeModified=False, gameplayVerified=False)
(ROOT / "Reports/services-wmi-fixture-build.json").write_text(json.dumps(record, indent=2) + "\n")
bootstrap_source = ROOT / "PCGameRuntime/Fixtures/runtime-bootstrap.cpp"
bootstrap = output.with_name("runtime-bootstrap.exe")
subprocess.run([str(compiler.with_name("aarch64-w64-mingw32-clang++")), *flags,
                str(bootstrap_source), "-o", str(bootstrap)], check=True, timeout=120)
bootstrap_pe = json.loads(subprocess.check_output([str(inspector), "inspect", str(bootstrap)], text=True, timeout=20))
if bootstrap_pe['architecture'] != 'ARM64':
    raise SystemExit('Expected ARM64 bootstrap')
(ROOT / "Reports/runtime-bootstrap-build.json").write_text(json.dumps(dict(
    status="COMPILED_NOT_EXECUTED", sourceSHA256=digest(bootstrap_source),
    outputSHA256=digest(bootstrap), compilerArchiveSHA256=ARCHIVE_SHA256,
    imports=sorted({e['library'].lower() for e in bootstrap_pe['imports']})), indent=2) + "\n")
print("services-wmi.exe compiled and PE-inspected; not executed")
