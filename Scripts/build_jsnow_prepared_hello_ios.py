#!/usr/bin/env python3
"""Build/sign M3 using the existing internal diagnostic identity; never install."""
import argparse
from datetime import datetime, timezone
import fnmatch
import hashlib
import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
UDID = "00008150-0011394A0E61401C"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared-build", type=Path, required=True)
    parser.add_argument("--case", choices=("hello", "internal-functions", "indirect-functions"), default="hello")
    parser.add_argument("--profile-from", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    for name in subprocess.check_output(["ps", "-Ao", "comm="], text=True).splitlines():
        if Path(name.strip()).name in {"xcodebuild", "clang", "swiftc", "swift-frontend", "make", "cmake", "ld"}:
            raise ValueError("Build lane occupied")
    prepared = args.prepared_build.resolve()
    built = json.loads((prepared / "receipt.json").read_text())
    if built["status"] != "PASS_HOST_PREPARED_WINDOWS_HELLO_AND_ARM64_BUILD":
        raise ValueError("Qualified host preparation and ARM64 archive required")
    for name, digest in built["sourceSHA256"].items():
        if sha(ROOT / name) != digest:
            raise ValueError("Preparation source changed: " + name)
    selected = next(case for case in built["cases"] if case["name"] == args.case)
    if not selected["passed"] or selected["expectedExit"] or selected.get("expectedStatus", 0):
        raise ValueError("Successful prepared console case required")
    archive = prepared / ("libjsnow-prepared-" + args.case + ".a")
    if sha(archive) != selected.get("arm64ArchiveSHA256", built["archiveSHA256"] if args.case == "hello" else None):
        raise ValueError("Prepared archive changed")
    selected_original = prepared / (args.case + ".exe")
    selected_manifest = prepared / (args.case + "-prepared/manifest.json")
    if sha(selected_original) != selected["inputSHA256"] or sha(selected_manifest) != selected["manifestSHA256"]:
        raise ValueError("Prepared input or manifest changed")
    original = args.profile_from.resolve()
    def command_output(command):
        return subprocess.check_output(list(map(str, command)), stderr=subprocess.PIPE, timeout=30)
    command_output(["codesign", "--verify", "--deep", "--strict", original])
    profile = plistlib.loads(command_output(["security", "cms", "-D", "-i", original / "embedded.mobileprovision"]))
    rights = plistlib.loads(command_output(["codesign", "-d", "--entitlements", ":-", original]))
    permitted = profile["Entitlements"]
    if set(rights) != set(permitted) or any(rights[key] != permitted[key] for key in rights if key != "keychain-access-groups") or not rights["application-identifier"].endswith(".local.HaloCubeNode"):
        raise ValueError("Existing internal diagnostic identity required")
    if not rights.get("keychain-access-groups") or any(not any(fnmatch.fnmatchcase(group, pattern)
            for pattern in permitted.get("keychain-access-groups", [])) for group in rights["keychain-access-groups"]):
        raise ValueError("Existing account group is outside profile permissions")
    if UDID not in profile.get("ProvisionedDevices", []) or profile["ExpirationDate"].replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc):
        raise ValueError("Unexpired official profile for the connected phone required")
    certificates = {hashlib.sha1(data).hexdigest().upper() for data in profile["DeveloperCertificates"]}
    identities = command_output(["security", "find-identity", "-v", "-p", "codesigning"]).decode()
    identity = next((value for value in re.findall(r"\b[A-F0-9]{40}\b", identities) if value in certificates), None)
    if not identity:
        raise ValueError("Existing matching development key required")
    output = args.output.resolve();output.relative_to(ROOT / "Reports/local")
    output.mkdir(parents=True, exist_ok=False)
    app = output / "JSnowM3.app";app.mkdir()
    build = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    sources = [ROOT / "jsnow/Tests/PreparedHelloApp.swift", ROOT / "jsnow/Tests/DebuggerState.c", Path(__file__).resolve()]
    original_info = plistlib.loads((original / "Info.plist").read_bytes())
    original_executable = original / original_info["CFBundleExecutable"]
    receipt = {"status": "INCOMPLETE", "buildID": build, "bundleIdentifier": "local.HaloCubeNode",
        "preparedCase": args.case,
        "sourceSHA256": {str(path.relative_to(ROOT)): sha(path) for path in sources},
        "preparedBuildReceiptSHA256": sha(prepared / "receipt.json"), "preparedArchiveSHA256": sha(archive),
        "preservedDiagnosticSHA256": sha(original_executable), "installed": False,
        "protectedHALLOWIdentifier": "local.PCGameRuntime", "gameplayQualified": False, "fpsQualified": False,
        "commands": []}
    lane = ROOT / "Reports/local/wine-pipeline.log"
    with lane.open("a") as log:
        log.write("\nJSNOW PREPARED M3 IOS " + build + " sole sequential clang/Swift; " + output.name + "\n")
    def run(command, name):
        command = list(map(str, command));receipt["commands"].append(command)
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=240)
        (output / (name + ".log")).write_text(result.stdout + result.stderr)
        result.check_returncode()
        return result.stdout
    try:
        sdk = command_output(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"]).decode().strip()
        bridge = output / "bridge.h"
        bridge.write_text('#include "PreparedPE.h"\nint jn_cpu_debugger_state(void);\n')
        debugger = output / "debugger.o"
        run(["xcrun", "clang", "-target", "arm64-apple-ios18.0", "-isysroot", sdk, "-O2", "-c", sources[1], "-o", debugger], "debugger")
        run(["xcrun", "--sdk", "iphoneos", "swiftc", "-target", "arm64-apple-ios18.0", "-sdk", sdk, "-O", "-parse-as-library", "-swift-version", "5",
             "-module-cache-path", output / "module-cache", "-I", ROOT / "jsnow/Windows", "-import-objc-header", bridge,
             sources[0], debugger, archive, "-Xlinker", "-syslibroot", "-Xlinker", sdk,
             "-o", app / "HaloPlay"], "native-app")
        platform = run(["xcrun", "vtool", "-show-build", app / "HaloPlay"], "platform")
        if "platform IOS" not in platform or "sdk 18.1" not in platform:
            raise ValueError("Expected installed iPhoneOS SDK and device platform")
        shutil.copy2(selected_original, app / "hello.exe")
        shutil.copy2(selected_manifest, app / "preparation.json")
        info = {"CFBundleIdentifier": "local.HaloCubeNode", "CFBundleExecutable": "HaloPlay", "CFBundleName": "JSnowM3",
            "CFBundleDisplayName": "HALLOW Test", "CFBundlePackageType": "APPL", "CFBundleVersion": build,
            "CFBundleShortVersionString": "1.0", "MinimumOSVersion": "18.0", "UIDeviceFamily": [1],
            "LSRequiresIPhoneOS": True, "UIFileSharingEnabled": True, "UILaunchScreen": {},
            "JSnowPreparedCase": args.case,
            "UISupportedInterfaceOrientations": ["UIInterfaceOrientationPortrait", "UIInterfaceOrientationLandscapeLeft", "UIInterfaceOrientationLandscapeRight"]}
        (app / "Info.plist").write_bytes(plistlib.dumps(info))
        shutil.copy2(original / "embedded.mobileprovision", app / "embedded.mobileprovision")
        entitlements = output / "entitlements.plist";entitlements.write_bytes(plistlib.dumps(rights))
        run(["codesign", "--force", "--sign", identity, "--entitlements", entitlements, "--generate-entitlement-der", "--timestamp=none", app], "sign")
        run(["codesign", "--verify", "--deep", "--strict", app], "verify-signature")
        actual = plistlib.loads(command_output(["codesign", "-d", "--entitlements", ":-", app]))
        imports = run(["xcrun", "nm", "-u", app / "HaloPlay"], "imports")
        if actual != rights or any(token in imports for token in ("_DecodeInstruction", "_uc_emu_start", "_pthread_jit_write_protect_np")):
            raise ValueError("Unexpected execution backend or changed signing rights")
        if sha(original_executable) != receipt["preservedDiagnosticSHA256"] or any(sha(path) != receipt["sourceSHA256"][str(path.relative_to(ROOT))] for path in sources):
            raise ValueError("Preserved source/product changed")
        receipt.update(status="SIGNED_PREPARED_ARM64_HELLO_NOT_INSTALLED", app=str(app), executableSHA256=sha(app / "HaloPlay"),
            profileExpires=profile["ExpirationDate"].isoformat(), accountRightsPreserved=True,
            originalPEUnchanged=sha(app / "hello.exe") == sha(selected_original), interpreterLinked=False)
    finally:
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        with lane.open("a") as log:
            log.write("JSNOW PREPARED M3 IOS DONE " + receipt["status"] + " lane released\n")
    print(json.dumps({key: receipt[key] for key in ("status", "buildID", "app")}))


if __name__ == "__main__":
    main()
