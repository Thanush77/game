#!/usr/bin/env python3
"""Build/sign the original prepared Windows game using the existing diagnostic identity."""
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
    parser.add_argument("--host-proof", type=Path, required=True)
    parser.add_argument("--profile-from", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    for name in subprocess.check_output(["ps", "-Ao", "comm="], text=True).splitlines():
        if Path(name.strip()).name in {"xcodebuild", "clang", "swiftc", "swift-frontend", "make", "cmake", "ld"}:
            raise ValueError("Build lane occupied")
    host = args.host_proof.resolve()
    proof = json.loads((host / "receipt.json").read_text())
    manifest = json.loads((host / "prepared/manifest.json").read_text())
    if not proof.get("originalGameInputRenderingAndExitDemonstrated") or proof["result"]["status"] or manifest["unsupportedInstructions"]:
        raise ValueError("Original Windows game input/render/exit host proof required")
    sources = dict(proof["sourceSHA256"])
    sources.update(manifest["sourceSHA256"])
    for name in ("jsnow/Tests/PreparedGameApp.swift", "jsnow/Tests/DebuggerState.c", "Scripts/build_jsnow_prepared_game_ios.py"):
        sources[name] = sha(ROOT / name)
    for name, digest in sources.items():
        if sha(ROOT / name) != digest:
            raise ValueError("Source seal changed: " + name)
    if sha(host / "prepared/PreparedProgram.c") != manifest["generatedSourceSHA256"]:
        raise ValueError("Prepared native source changed")
    original = args.profile_from.resolve()

    def read(command):
        return subprocess.check_output(list(map(str, command)), stderr=subprocess.PIPE, timeout=30)

    read(["codesign", "--verify", "--deep", "--strict", original])
    profile = plistlib.loads(read(["security", "cms", "-D", "-i", original / "embedded.mobileprovision"]))
    rights = plistlib.loads(read(["codesign", "-d", "--entitlements", ":-", original]))
    permitted = profile["Entitlements"]
    if set(rights) != set(permitted) or any(rights[key] != permitted[key] for key in rights if key != "keychain-access-groups") or not rights["application-identifier"].endswith(".local.HaloCubeNode"):
        raise ValueError("Existing internal diagnostic identity required")
    if not rights.get("keychain-access-groups") or any(not any(fnmatch.fnmatchcase(group, pattern)
            for pattern in permitted.get("keychain-access-groups", [])) for group in rights["keychain-access-groups"]):
        raise ValueError("Existing account group outside profile permissions")
    if UDID not in profile.get("ProvisionedDevices", []) or profile["ExpirationDate"].replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc):
        raise ValueError("Unexpired official profile for this phone required")
    certificates = {hashlib.sha1(data).hexdigest().upper() for data in profile["DeveloperCertificates"]}
    identities = read(["security", "find-identity", "-v", "-p", "codesigning"]).decode()
    identity = next((value for value in re.findall(r"\b[A-F0-9]{40}\b", identities) if value in certificates), None)
    if not identity:
        raise ValueError("Matching existing development key required")
    output = args.output.resolve();output.relative_to(ROOT / "Reports/local")
    output.mkdir(parents=True, exist_ok=False)
    app = output / "PreparedGame.app";app.mkdir()
    build = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    original_info = plistlib.loads((original / "Info.plist").read_bytes())
    original_executable = original / original_info["CFBundleExecutable"]
    receipt = {"status": "INCOMPLETE", "buildID": build, "bundleIdentifier": "local.HaloCubeNode", "sourceSHA256": sources,
        "hostProofSHA256": sha(host / "receipt.json"), "preparedSourceSHA256": manifest["generatedSourceSHA256"],
        "preservedDiagnosticSHA256": sha(original_executable), "installed": False, "commands": [],
        "protectedHALLOWIdentifier": "local.PCGameRuntime", "AAAQualified": False, "fpsQualified": False}
    lane = ROOT / "Reports/local/wine-pipeline.log"
    with lane.open("a") as log:
        log.write("\nJSNOW PREPARED GAME IOS " + build + " sole sequential native build; " + output.name + "\n")

    def run(command, name):
        command = list(map(str, command));receipt["commands"].append(command)
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=180)
        (output / (name + ".log")).write_text(result.stdout + result.stderr)
        result.check_returncode();return result.stdout

    try:
        sdk = read(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"]).decode().strip()
        objects = []
        for name, source in [("program",host / "prepared/PreparedProgram.c"),
                ("runtime",ROOT / "jsnow/Windows/PreparedPE.c"), ("win32",ROOT / "jsnow/Windows/PreparedWin32.c"),
                ("gdi",ROOT / "jsnow/Windows/PreparedGDI.c"), ("text",ROOT / "jsnow/Windows/PreparedText.m"),
                ("debugger",ROOT / "jsnow/Tests/DebuggerState.c")]:
            target = output / (name + ".o")
            run(["xcrun","clang","-target","arm64-apple-ios18.0","-isysroot",sdk,"-std=c11",
                "-O0" if name=="program" else "-O2","-Wall","-Wextra","-Werror","-I",ROOT / "jsnow/Windows","-c",source,"-o",target],name)
            objects.append(target)
        bridge = output / "bridge.h"
        bridge.write_text('#include "PreparedPE.h"\n#include "PreparedWin32.h"\nint jn_cpu_debugger_state(void);\n')
        run(["xcrun","--sdk","iphoneos","swiftc","-target","arm64-apple-ios18.0","-sdk",sdk,"-O","-parse-as-library","-swift-version","5",
             "-module-cache-path",output / "module-cache","-I",ROOT / "jsnow/Windows","-import-objc-header",bridge,
             ROOT / "jsnow/Tests/PreparedGameApp.swift",*objects,"-framework","CoreGraphics","-framework","CoreText",
             "-Xlinker","-syslibroot","-Xlinker",sdk,"-o",app / "HaloPlay"],"native-app")
        game = ROOT / "ThirdParty/downloads/boxedwine64-audit/tools/rootfs64/games/tetris.exe"
        shutil.copy2(game,app / "tetris.exe");shutil.copy2(host / "prepared/manifest.json",app / "preparation.json")
        shutil.copy2(ROOT / "ThirdParty/downloads/boxedwine64-audit/tools/rootfs64/games/src/tetris.c",app / "tetris-source.c")
        shutil.copy2(ROOT / "ThirdParty/downloads/boxedwine64-audit/license.txt",app / "COPYING-Boxedwine64.txt")
        info = {"CFBundleIdentifier":"local.HaloCubeNode","CFBundleExecutable":"HaloPlay","CFBundleName":"JSnowGame",
            "CFBundleDisplayName":"HALLOW Test","CFBundlePackageType":"APPL","CFBundleVersion":build,
            "CFBundleShortVersionString":"1.0","MinimumOSVersion":"18.0","UIDeviceFamily":[1],
            "LSRequiresIPhoneOS":True,"UIFileSharingEnabled":True,"UILaunchScreen":{},
            "UISupportedInterfaceOrientations":["UIInterfaceOrientationPortrait","UIInterfaceOrientationLandscapeLeft","UIInterfaceOrientationLandscapeRight"]}
        (app / "Info.plist").write_bytes(plistlib.dumps(info))
        shutil.copy2(original / "embedded.mobileprovision",app / "embedded.mobileprovision")
        entitlements=output / "entitlements.plist";entitlements.write_bytes(plistlib.dumps(rights))
        run(["codesign","--force","--sign",identity,"--entitlements",entitlements,"--generate-entitlement-der","--timestamp=none",app],"sign")
        run(["codesign","--verify","--deep","--strict",app],"verify-signature")
        actual=plistlib.loads(read(["codesign","-d","--entitlements",":-",app]))
        imports=run(["xcrun","nm","-u",app / "HaloPlay"],"imports")
        platform=run(["xcrun","vtool","-show-build",app / "HaloPlay"],"platform")
        if actual!=rights or any(token in imports for token in ("_DecodeInstruction","_uc_emu_start","_pthread_jit_write_protect_np","_ptrace")) or "platform IOS" not in platform:
            raise ValueError("Unexpected execution backend/platform or changed signing rights")
        if sha(game)!=proof["gameSHA256"] or sha(app / "tetris.exe")!=proof["gameSHA256"] or sha(original_executable)!=receipt["preservedDiagnosticSHA256"]:
            raise ValueError("Original executable/product changed")
        if any(sha(ROOT / name)!=digest for name,digest in sources.items()):
            raise ValueError("Sources changed during build")
        receipt.update(status="SIGNED_ORIGINAL_WINDOWS_GAME_NOT_INSTALLED",app=str(app),executableSHA256=sha(app / "HaloPlay"),
            originalGameSHA256=proof["gameSHA256"],profileExpires=profile["ExpirationDate"].isoformat(),accountRightsPreserved=True,
            interpreterLinked=False,runtimeCodeGeneration=False)
    finally:
        (output / "receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
        with lane.open("a") as log:
            log.write("JSNOW PREPARED GAME IOS DONE " + receipt["status"] + " lane released\n")
    print(json.dumps({key:receipt[key] for key in ("status","buildID","app")}))


if __name__=="__main__":
    main()
