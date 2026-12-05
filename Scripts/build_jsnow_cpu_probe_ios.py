#!/usr/bin/env python3
"""Build/sign an isolated jsnow CPU diagnostic; never install it automatically."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess

from build_jsnow_cpu import ROOT, SOURCE, PIN, sha
from verify_jsnow_cpu import NTDLL, NTDLL_SHA, export
from test_wine_export_iat import mapped_pe
from verify_jsnow_windows import FIXTURE, SOURCES as WINDOWS_SOURCES, HEADERS as WINDOWS_HEADERS, validate_core
from verify_jsnow_comparison import COMPARISON_SOURCES, COMPARISON_HEADERS, BLINK, INCLUDES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", required=True, type=Path)
    parser.add_argument("--host-check", required=True, type=Path)
    parser.add_argument("--profile", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--windows-host-check", type=Path, help="Include the authored Windows PE integration suite after its host verification passes")
    parser.add_argument("--comparison-host-check", type=Path, help="Include the host-checked CPU candidate comparison")
    args = parser.parse_args()
    core, host, out = args.core.resolve(), args.host_check.resolve(), args.output.resolve()
    receipt = validate_core(core, "ios")
    host_receipt = json.loads((host / "result.json").read_text())
    if not receipt["passed"] or receipt["platform"] != "ios" or receipt["sourceCommit"] != PIN:
        raise ValueError("Qualified iOS CPU compilation required")
    if not host_receipt["passed"] or len(host_receipt["groups"]) != 15:
        raise ValueError("Passing host execution check required")
    for name, digest in host_receipt["sourcesSHA256"].items():
        if sha(ROOT / name) != digest: raise ValueError("Host fixture source changed: " + name)
    if receipt["builderSHA256"] != sha(ROOT / "Scripts/build_jsnow_cpu.py") or receipt["guardSHA256"] != sha(ROOT / "jsnow/CPU/AppleBuildGuard.h"):
        raise ValueError("CPU build sources changed")
    if sha(core / "libjsnow_cpu_core.a") != receipt["archiveOutputSHA256"]:
        raise ValueError("CPU archive changed")
    for name, digest in receipt["sourcesSHA256"].items():
        if sha(SOURCE / name) != digest: raise ValueError("Core source changed: " + name)
    if sha(NTDLL) != NTDLL_SHA: raise ValueError("Original Wine DLL mismatch")
    windows_receipt = None
    if args.windows_host_check:
        windows_receipt = json.loads((args.windows_host_check / "result.json").read_text())
        if not windows_receipt["passed"] or len(windows_receipt["groups"]) != 18 or windows_receipt["fixtureSHA256"] != sha(FIXTURE):
            raise ValueError("Passing current authored Windows PE host verification required")
        for name, digest in windows_receipt["sourcesSHA256"].items():
            if sha(ROOT / name) != digest: raise ValueError("Windows integration source changed: " + name)
    comparison_receipt = None
    baseline_archive = None
    if args.comparison_host_check:
        if not windows_receipt: raise ValueError("Windows integration check is required before comparing CPU candidates")
        comparison_receipt = json.loads((args.comparison_host_check / "result.json").read_text())
        if not comparison_receipt["passed"]: raise ValueError("Passing host comparison required")
        for name,digest in comparison_receipt["sourceSHA256"].items():
            if sha(ROOT / name) != digest: raise ValueError("Comparison source changed: " + name)
        baseline_archive = ROOT / "ThirdParty/build/blink-interpreter-ios/libblink-nojit.a"
        baseline_manifest = json.loads((ROOT / "Reports/local/interpreter-cpu-20261005/ios/build-manifest.json").read_text())
        if sha(baseline_archive) != baseline_manifest["blinkArchiveSha256"]:
            raise ValueError("Original pinned native baseline archive changed")
    profile = plistlib.loads(subprocess.check_output(["security", "cms", "-D", "-i", str(args.profile)], stderr=subprocess.DEVNULL))
    if profile["Entitlements"]["application-identifier"] != "5D24ZUVL72.local.RuntimeDeviceProbe":
        raise ValueError("Only the isolated diagnostic profile is allowed")
    if profile["ExpirationDate"] <= datetime.now(timezone.utc).replace(tzinfo=None):
        raise ValueError("Profile expired")
    ids = subprocess.check_output(["security", "find-identity", "-v", "-p", "codesigning"], text=True)
    allowed = {hashlib.sha1(c).hexdigest().upper() for c in profile["DeveloperCertificates"]}
    identity = next((s for s in re.findall(r"\b[0-9A-F]{40}\b", ids) if s in allowed), None)
    if not identity: raise ValueError("Matching development identity unavailable")
    if out.exists(): raise ValueError("Fresh output required")
    out.mkdir(parents=True)
    app = out / "jsnowCPU.app"; app.mkdir()
    image, directories, _, machine = mapped_pe(NTDLL)
    if machine != 0x8664: raise ValueError("Original AMD64 Wine image required")
    (app / "original-wine-image.bin").write_bytes(image)
    config = {"crcEntry": export(image,directories[0],"RtlComputeCrc32"),
        "compareEntry": export(image,directories[0],"RtlCompareMemory"),
        "imageSHA256": hashlib.sha256(image).hexdigest(), "verification": "cpu"}
    if windows_receipt:
        shutil.copyfile(FIXTURE, app / "authored-windows-tls.exe")
        config.update(verification="windows", windowsFixtureSHA256=sha(FIXTURE))
    config["compareBackends"] = comparison_receipt is not None
    (app / "cpu-config.json").write_text(json.dumps(config, indent=2) + "\n")
    build = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    info = {"CFBundleIdentifier": "local.RuntimeDeviceProbe", "CFBundleExecutable": "jsnowCPU",
            "CFBundleName": "jsnow CPU Prototype", "CFBundleDisplayName": "jsnow CPU Prototype",
            "CFBundlePackageType": "APPL", "CFBundleVersion": build, "CFBundleShortVersionString": "0.1",
            "MinimumOSVersion": "18.0", "LSRequiresIPhoneOS": True, "UIDeviceFamily": [1,2],
            "UILaunchScreen": {}, "UISupportedInterfaceOrientations": ["UIInterfaceOrientationPortrait", "UIInterfaceOrientationLandscapeLeft", "UIInterfaceOrientationLandscapeRight"]}
    if windows_receipt:
        info["CFBundleName"] = info["CFBundleDisplayName"] = "jsnow Windows Prototype"
    (app / "Info.plist").write_bytes(plistlib.dumps(info))
    compile_sources = [ROOT / n for n in ("jsnow/CPU/ApplePrototypeHost.c", "jsnow/Tests/CPUChecks.c", "jsnow/Tests/DebuggerState.c")]
    if windows_receipt:
        compile_sources += [ROOT / n for n in WINDOWS_SOURCES if n != "jsnow/CPU/ApplePrototypeHost.c"]
    if comparison_receipt:
        compile_sources += [ROOT / n for n in COMPARISON_SOURCES if ROOT / n not in compile_sources]
    sources = list(compile_sources)
    sources += [ROOT / n for n in ("jsnow/Tests/CPUChecks.h", "jsnow/Tests/CPUProbe.swift", "jsnow/CPU/CPUPrototype.h")]
    sources += [ROOT / "jsnow/CPU/TrustedSession.h"]
    if windows_receipt:
        sources += [ROOT / n for n in WINDOWS_HEADERS if ROOT / n not in sources]
    if comparison_receipt:
        sources += [ROOT / n for n in COMPARISON_HEADERS if ROOT / n not in sources]
    source_hashes = {str(p.relative_to(ROOT)): sha(p) for p in sources + [Path(__file__).resolve()]}
    objects = []
    commands = []
    def run(command, log, timeout=60):
        commands.append([str(p) for p in command])
        with (out / log).open("w") as f:
            subprocess.run(command, stdout=f, stderr=subprocess.STDOUT, check=True, timeout=timeout)
    for src in compile_sources:
        obj = out / (src.stem + ".o"); objects.append(str(obj))
        flags = list(receipt["compilerFlags"])
        if src.name == "BlinkUnicornAdapter.c":
            flags = ["-target", receipt["target"], "-isysroot", receipt["compilerFlags"][3], "-O2", "-g", "-std=c11",
                     "-iquote", str(ROOT / "ThirdParty/build/blink-interpreter-ios"), "-iquote", str(BLINK)]
        if comparison_receipt:
            flags += ["-I"+str(INCLUDES), "-I"+str(ROOT / "Tests")]
        run(["xcrun", "clang"] + flags + ["-I"+str(ROOT / "jsnow/CPU"),
            "-DJN_CPU_EMBEDDED", "-Wall", "-Wextra", "-Werror", "-c", str(src), "-o", str(obj)], src.stem+".log")
    sdk = subprocess.check_output(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"], text=True).strip()
    bridge = out / "probe-bridge.h"
    bridge.write_text('#include "' + str(ROOT / "jsnow/Tests/CPUChecks.h") + '"\n' +
        ('#include "' + str(ROOT / "jsnow/Tests/WindowsFixtureChecks.h") + '"\n' if windows_receipt else
         'static inline int jn_windows_verify(const char *a, const char *b) { (void)a; (void)b; return -1; }\n') +
        ('#include "' + str(ROOT / "jsnow/Tests/BackendComparison.h") + '"\n' if comparison_receipt else
         'static inline int jn_backend_compare(const char *a) { (void)a; return -1; }\n'))
    run(["xcrun", "--sdk", "iphoneos", "swiftc", "-target", "arm64-apple-ios18.0", "-sdk", sdk,
         "-O", "-parse-as-library", "-swift-version", "5", "-module-cache-path", str(out / "module-cache"),
         "-import-objc-header", str(bridge), str(ROOT / "jsnow/Tests/CPUProbe.swift")]
        + objects + [str(core / "libjsnow_cpu_core.a")] + ([str(baseline_archive)] if baseline_archive else []) +
        ["-Xlinker", "-dead_strip", "-o", str(app / "jsnowCPU")], "swift-build.log", 120)
    licenses = app / "licenses"; licenses.mkdir()
    shutil.copyfile(SOURCE / "LICENSE", licenses / "box64-MIT.txt")
    shutil.copyfile(ROOT / "ThirdParty/downloads/madeira/wine/COPYING.LIB", licenses / "wine-LGPL.txt")
    if windows_receipt:
        shutil.copyfile(ROOT / "ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/qemu/COPYING", licenses / "HALLOW-GPL2-or-later.txt")
    if comparison_receipt:
        shutil.copyfile(BLINK / "LICENSE", licenses / "blink-ISC.txt")
    shutil.copyfile(args.profile, app / "embedded.mobileprovision")
    keys = ("application-identifier", "com.apple.developer.team-identifier", "get-task-allow", "keychain-access-groups")
    ent = out / "entitlements.plist"; ent.write_bytes(plistlib.dumps({k:profile["Entitlements"][k] for k in keys if k in profile["Entitlements"]}))
    run(["codesign", "--force", "--sign", identity, "--entitlements", str(ent), str(app)], "codesign.log", 120)
    run(["codesign", "--verify", "--deep", "--strict", str(app)], "verify-signature.log")
    if any(sha(ROOT / name) != digest for name,digest in source_hashes.items()):
        raise ValueError("Native probe sources changed during build")
    manifest = {"scope": "Isolated authored Windows PE/clock/TLS diagnostic" if windows_receipt else "Isolated physical CPU diagnostic only", "engine": "jsnow", "buildID": build,
                "bundleIdentifier": "local.RuntimeDeviceProbe", "app": str(app), "sourceCommit": PIN,
                "coreReceiptSHA256": sha(core / "result.json"), "hostReceiptSHA256": sha(host / "result.json"),
                "sourcesSHA256": source_hashes, "executableSHA256": sha(app / "jsnowCPU"),
                "profileUUID": profile["UUID"], "profileExpiration": profile["ExpirationDate"].isoformat()+"Z",
                "commands": commands, "installed": False, "guestJITCompiled": False,
                "gameplayQualified": False, "fpsQualified": False}
    manifest["verification"] = config["verification"]
    if windows_receipt:
        manifest["windowsHostReceiptSHA256"] = sha(args.windows_host_check / "result.json")
        manifest["windowsFixtureSHA256"] = sha(FIXTURE)
    if comparison_receipt:
        manifest["comparisonHostReceiptSHA256"] = sha(args.comparison_host_check / "result.json")
        manifest["baselineArchiveSHA256"] = sha(baseline_archive)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print(json.dumps({k:manifest[k] for k in ("scope", "engine", "buildID", "app", "installed")},indent=2))


if __name__ == "__main__":
    main()
