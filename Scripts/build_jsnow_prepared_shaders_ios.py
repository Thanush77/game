#!/usr/bin/env python3
"""Build a real native DXBC preparation/cache/GPU diagnostic; never install."""
import argparse
from datetime import datetime, timezone
import fnmatch
import hashlib
import json
from pathlib import Path
import plistlib
import re
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile-from", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    for name in subprocess.check_output(["ps", "-Ao", "comm="], text=True).splitlines():
        if Path(name.strip()).name in {"xcodebuild", "clang", "clang++", "swiftc", "swift-frontend", "make", "cmake", "ld"}:
            raise ValueError("Build lane occupied")
    output = args.output.resolve();output.relative_to(ROOT / "Reports/local")
    output.mkdir(parents=True, exist_ok=False)
    app = output / "PreparedShaders.app";app.mkdir()
    def capture(command):
        return subprocess.check_output(list(map(str, command)), stderr=subprocess.PIPE, timeout=30)
    original = args.profile_from.resolve()
    capture(["codesign", "--verify", "--deep", "--strict", original])
    rights = plistlib.loads(capture(["codesign", "-d", "--entitlements", ":-", original]))
    profile = plistlib.loads(capture(["security", "cms", "-D", "-i", original / "embedded.mobileprovision"]))
    permitted = profile["Entitlements"]
    if not rights["application-identifier"].endswith(".local.HaloCubeNode") or set(rights) != set(permitted):
        raise ValueError("Existing internal diagnostic profile required")
    if any(rights[key] != permitted[key] for key in rights if key != "keychain-access-groups") or any(
            not any(fnmatch.fnmatchcase(group, pattern) for pattern in permitted["keychain-access-groups"])
            for group in rights["keychain-access-groups"]):
        raise ValueError("Signing/account permissions do not match")
    if "00008150-0011394A0E61401C" not in profile.get("ProvisionedDevices", []) or profile["ExpirationDate"].replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc):
        raise ValueError("Unexpired official registered-device profile required")
    certificates = {hashlib.sha1(data).hexdigest().upper() for data in profile["DeveloperCertificates"]}
    identities = capture(["security", "find-identity", "-v", "-p", "codesigning"]).decode()
    identity = next((value for value in re.findall(r"\b[A-F0-9]{40}\b", identities) if value in certificates), None)
    if not identity:
        raise ValueError("Existing developer key unavailable")
    native_report = ROOT / "Reports/dxmt-ios-build.json"
    llvm_report = ROOT / "Reports/llvm15-ios-build.json"
    dxmt = json.loads(native_report.read_text());llvm = json.loads(llvm_report.read_text())
    if dxmt["status"] != "COMPILED_NOT_LINKED" or llvm["status"] != "BUILT_NOT_LINKED":
        raise ValueError("Verified native compiler objects required")
    inputs = {str(native_report.relative_to(ROOT)): sha(native_report), str(llvm_report.relative_to(ROOT)): sha(llvm_report)}
    objects = []
    for entry in dxmt["sources"]:
        if "/airconv/" not in entry["source"] and "/DXBCParser/" not in entry["source"]:
            continue
        for name, expected in {entry["source"]: entry["sourceSHA256"], entry["object"]: entry["objectSHA256"], **entry["dependencies"]}.items():
            if sha(ROOT / name) != expected:
                raise ValueError("Native compiler input differs: " + name)
            inputs[name] = expected
        objects.append(ROOT / entry["object"])
    archives = []
    for entry in llvm["archives"]:
        if sha(ROOT / entry["path"]) != entry["sha256"]:
            raise ValueError("LLVM archive differs: " + entry["path"])
        archives.append(ROOT / entry["path"]);inputs[entry["path"]] = entry["sha256"]
    compiler_id = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    (output / "PreparedShaderCompilerIdentity.h").write_text('#define JN_PREPARED_SHADER_COMPILER_ID "' + compiler_id + '"\n')
    sources = [ROOT / name for name in ["jsnow/Graphics/PreparedShaders.mm", "jsnow/Graphics/PreparedShaders.h",
        "jsnow/Tests/PreparedShaderChecks.mm", "jsnow/Tests/PreparedShadersApp.swift", "jsnow/Tests/DebuggerState.c",
        "Scripts/build_jsnow_prepared_shaders_ios.py", "Tests/Fixtures/JitFreeWinePresentProcess.c"]]
    inputs.update({str(path.relative_to(ROOT)): sha(path) for path in sources})
    fixture_text = sources[-1].read_text()
    fixtures = {}
    for variable, name in [("vs_code", "vertex.dxbc"), ("ps_colour_code", "pixel.dxbc")]:
        block = re.search(r"static const DWORD " + variable + r"\[\]\s*=\s*\{(.*?)\n\};", fixture_text, re.S)
        if not block:
            raise ValueError("Original shader fixture missing")
        words = [int(value, 16) for value in re.findall(r"\b0x[0-9a-fA-F]+\b", block[1])]
        data = struct.pack("<" + "I" * len(words), *words)
        if data[:4] != b"DXBC" or int.from_bytes(data[24:28], "little") != len(data):
            raise ValueError("Original shader container changed")
        (app / name).write_bytes(data);fixtures[name] = sha(app / name)
    for name, path in [("WINE-COPYING.LIB", ROOT / "PCGameRuntime/Fixtures/jit-free-wine-present/WINE-COPYING.LIB"),
                       ("DXMT-COPYING.GPL-3.0", ROOT / "ThirdParty/downloads/madeira/research/dxmt/COPYING.GPL-3.0")]:
        shutil.copy2(path, app / name)
    build = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    receipt = {"status": "INCOMPLETE", "buildID": build, "bundleIdentifier": "local.HaloCubeNode",
        "scope": "Native DXBC shader preparation/cache and actual GPU pixel test; not a prepared Windows process",
        "sourceSHA256": inputs, "compilerID": compiler_id, "shaderFixtureSHA256": fixtures,
        "shaderProvenance": "Unchanged DXBC arrays from existing Wine-derived presentation fixture; associated licences included",
        "installed": False, "phoneUsed": False, "mainHALLOWChanged": False,
        "fullM4Qualified": False, "gameplayQualified": False, "fpsQualified": False, "commands": []}
    def run(command, name, timeout=180):
        command = list(map(str, command));receipt["commands"].append(command)
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        (output / (name + ".log")).write_text(result.stdout + result.stderr);result.check_returncode()
        return result.stdout
    lane = ROOT / "Reports/local/wine-pipeline.log"
    with lane.open("a") as log:
        log.write("\nJSNOW M4 SHADER PREPARATION " + build + " sole sequential native build " + output.name + "\n")
    try:
        sdk = capture(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"]).decode().strip()
        base = ["xcrun", "--sdk", "iphoneos", "clang++", "-target", "arm64-apple-ios18.0", "-isysroot", sdk,
                "-std=c++20", "-O2", "-fobjc-arc", "-fblocks", "-Wall", "-Wextra", "-I", output,
                "-I", ROOT / "ThirdParty/downloads/madeira/research/dxmt/src/airconv"]
        native_objects = []
        for source in [sources[0], sources[2]]:
            obj = output / (source.stem + ".o");native_objects.append(obj)
            run([*base, "-c", source, "-o", obj], source.stem)
        debugger = output / "debugger.o"
        run(["xcrun", "clang", "-target", "arm64-apple-ios18.0", "-isysroot", sdk, "-O2", "-c", sources[4], "-o", debugger], "debugger")
        archive = output / "libprepared-shaders.a"
        run(["xcrun", "libtool", "-static", "-o", archive, *native_objects, *objects, *archives], "archive")
        bridge = output / "bridge.h"
        bridge.write_text('#include "PreparedShaders.h"\nint jn_cpu_debugger_state(void);\n')
        run(["xcrun", "--sdk", "iphoneos", "swiftc", "-target", "arm64-apple-ios18.0", "-sdk", sdk, "-O", "-parse-as-library",
            "-swift-version", "5", "-module-cache-path", output / "module-cache", "-I", ROOT / "jsnow/Graphics", "-import-objc-header", bridge,
            sources[3], debugger, archive, "-lc++", "-lz", "-lcurses", "-framework", "Metal", "-framework", "Foundation",
            "-Xlinker", "-syslibroot", "-Xlinker", sdk, "-o", app / "HaloPlay"], "app", 300)
        (app / "Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier": "local.HaloCubeNode", "CFBundleExecutable": "HaloPlay",
            "CFBundleDisplayName": "HALLOW Test", "CFBundleName": "PreparedShaders", "CFBundlePackageType": "APPL",
            "CFBundleVersion": build, "CFBundleShortVersionString": "1.0", "MinimumOSVersion": "18.0", "UIDeviceFamily": [1],
            "LSRequiresIPhoneOS": True, "UIFileSharingEnabled": True, "UILaunchScreen": {}, "UISupportedInterfaceOrientations": ["UIInterfaceOrientationPortrait"]}))
        shutil.copy2(original / "embedded.mobileprovision", app / "embedded.mobileprovision")
        rights_file = output / "rights.plist";rights_file.write_bytes(plistlib.dumps(rights))
        run(["codesign", "--force", "--sign", identity, "--entitlements", rights_file, "--generate-entitlement-der", "--timestamp=none", app], "sign")
        run(["codesign", "--verify", "--deep", "--strict", app], "verify")
        if plistlib.loads(capture(["codesign", "-d", "--entitlements", ":-", app])) != rights:
            raise ValueError("Account/signing rights changed")
        if any(sha(ROOT / name) != expected for name, expected in inputs.items()):
            raise ValueError("Build inputs changed")
        imports = run(["xcrun", "nm", "-u", app / "HaloPlay"], "imports")
        if any(symbol in imports for symbol in ("_uc_emu_start", "_DecodeInstruction", "_pthread_jit_write_protect_np")):
            raise ValueError("Unexpected interpreter/JIT dependency")
        receipt.update(status="SIGNED_SHADER_PREPARATION_DIAGNOSTIC_NOT_INSTALLED", app=str(app),
            executableSHA256=sha(app / "HaloPlay"), profileExpires=profile["ExpirationDate"].isoformat(), accountRightsPreserved=True)
    finally:
        receipt["completedUTC"] = datetime.now(timezone.utc).isoformat()
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        with lane.open("a") as log:
            log.write("JSNOW M4 SHADER PREPARATION DONE " + receipt["status"] + " lane released\n")
    print(json.dumps({key: receipt[key] for key in ("status", "buildID", "app")}))


if __name__ == "__main__":
    main()
