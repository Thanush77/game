#!/usr/bin/env python3
"""Prepare/sign an owned Windows D3D11 sample for the internal iPhone diagnostic."""
import argparse
from datetime import datetime, timezone
import fnmatch
import hashlib
import json
import math
from pathlib import Path
import plistlib
import re
import shutil
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "jsnow/Compiler"))
from PreparePE import prepare


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def capture(command):
    return subprocess.check_output(list(map(str, command)), stderr=subprocess.PIPE, timeout=30)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shader-build", type=Path, required=True)
    parser.add_argument("--host-proof", type=Path, required=True)
    parser.add_argument("--profile-from", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    for process in capture(["ps", "-Ao", "comm="]).decode().splitlines():
        if Path(process.strip()).name in {"xcodebuild", "clang", "clang++", "swiftc", "swift-frontend", "make", "cmake", "ld"}:
            raise ValueError("Build lane occupied")
    shader_folder = args.shader_build.resolve()
    shader_recipe = json.loads((shader_folder / "receipt.json").read_text())
    host_folder = args.host_proof.resolve()
    host = json.loads((host_folder / "receipt.json").read_text())
    if shader_recipe["status"] != "SIGNED_SHADER_PREPARATION_DIAGNOSTIC_NOT_INSTALLED" or host["status"] != "PASS_HOST_PREPARED_WINDOWS_HELLO_AND_ARM64_BUILD":
        raise ValueError("Verified shader build and current host CPU proof required")
    inputs = dict(shader_recipe["sourceSHA256"])
    inputs.update(host["sourceSHA256"])
    for name, digest in inputs.items():
        if sha(ROOT / name) != digest:
            raise ValueError("Required source/compiler input changed: " + name)
    shader_app = Path(shader_recipe["app"])
    capture(["codesign", "--verify", "--deep", "--strict", shader_app])
    if sha(shader_app / "HaloPlay") != shader_recipe["executableSHA256"]:
        raise ValueError("Preserved shader product changed")
    original = args.profile_from.resolve()
    capture(["codesign", "--verify", "--deep", "--strict", original])
    profile = plistlib.loads(capture(["security", "cms", "-D", "-i", original / "embedded.mobileprovision"]))
    rights = plistlib.loads(capture(["codesign", "-d", "--entitlements", ":-", original]))
    permitted = profile["Entitlements"]
    if set(rights) != set(permitted) or any(rights[key] != permitted[key] for key in rights if key != "keychain-access-groups") or not rights["application-identifier"].endswith(".local.HaloCubeNode"):
        raise ValueError("Existing diagnostic identity required")
    if not rights.get("keychain-access-groups") or any(not any(fnmatch.fnmatchcase(group, pattern) for pattern in permitted.get("keychain-access-groups", [])) for group in rights["keychain-access-groups"]):
        raise ValueError("Account group outside profile")
    if "00008150-0011394A0E61401C" not in profile.get("ProvisionedDevices", []) or profile["ExpirationDate"].replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc):
        raise ValueError("Unexpired official phone profile required")
    certificates = {hashlib.sha1(value).hexdigest().upper() for value in profile["DeveloperCertificates"]}
    identity = next((value for value in re.findall(r"\b[A-F0-9]{40}\b", capture(["security", "find-identity", "-v", "-p", "codesigning"]).decode()) if value in certificates), None)
    if not identity:
        raise ValueError("Existing matching development key required")
    output = args.output.resolve();output.relative_to(ROOT / "Reports/local")
    output.mkdir(parents=True, exist_ok=False)
    app = output / "PreparedD3D11.app";app.mkdir()
    tracked = ["jsnow/Graphics/PreparedD3D11.mm", "jsnow/Graphics/PreparedD3D11.h", "jsnow/Tests/PreparedD3D11App.swift",
        "Tests/Fixtures/JsnowPreparedD3D11.c", "Scripts/build_jsnow_prepared_d3d11_ios.py"]
    inputs.update({name: sha(ROOT / name) for name in tracked})
    decoder = host_folder / "decode-pe"
    host_manifest = json.loads((host_folder / "hello-prepared/manifest.json").read_text())
    if sha(decoder) != host_manifest["decoderSHA256"]:
        raise ValueError("Prepared decoder changed")
    build = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    receipt = {"status": "INCOMPLETE", "buildID": build, "sourceSHA256": inputs,
        "hostProofReceiptSHA256": sha(host_folder / "receipt.json"), "shaderBuildReceiptSHA256": sha(shader_folder / "receipt.json"),
        "bundleIdentifier": "local.HaloCubeNode", "commands": [], "installed": False, "phoneUsed": False,
        "scope": "Prepared owned Windows D3D11 sample, bounded native COM/Metal bridge; no game",
        "mainHALLOWChanged": False, "gameplayQualified": False, "fpsQualified": False,
        "runtimeCodeGeneration": False, "interpreterLinked": False}
    lane = ROOT / "Reports/local/wine-pipeline.log"
    with lane.open("a") as log:
        log.write("\nJSNOW PREPARED D3D11 " + build + " sole sequential build " + output.name + "\n")

    def run(command, name, timeout=180):
        command = list(map(str, command));receipt["commands"].append(command)
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        (output / (name + ".log")).write_text(result.stdout + result.stderr)
        result.check_returncode()
        return result.stdout

    try:
        header = []
        for name, variable in [("vertex.dxbc", "vertex_bytecode"), ("pixel.dxbc", "pixel_bytecode")]:
            data = (shader_app / name).read_bytes()
            if hashlib.sha256(data).hexdigest() != shader_recipe["shaderFixtureSHA256"][name]:
                raise ValueError("Unchanged DXBC fixture required")
            (app / name).write_bytes(data)
            words = struct.unpack("<" + "I" * (len(data) // 4), data)
            header.append("static const unsigned " + variable + "[]={" + ",".join(hex(value) for value in words) + "};")
        rotations = []
        for index in range(16):
            angle = index * math.tau / 16
            values = []
            for horizontal, vertical in [(-0.6, -0.4), (0.0, 0.7), (0.6, -0.4)]:
                for value in [horizontal * math.cos(angle) - vertical * math.sin(angle), horizontal * math.sin(angle) + vertical * math.cos(angle), 0.0, 1.0]:
                    values.append(struct.unpack("<I", struct.pack("<f", value))[0])
            rotations.append("{" + ",".join(hex(value) for value in values) + "}")
        header.append("static const unsigned triangle_positions[16][12]={" + ",".join(rotations) + "};")
        (output / "PreparedTriangleData.h").write_text("\n".join(header) + "\n")
        compiler = ROOT / "ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang"
        executable = app / "triangle.exe"
        run([compiler, "-O1", "-mgeneral-regs-only", "-fno-vectorize", "-fno-slp-vectorize", "-fno-builtin", "-fno-stack-protector", "-nostdlib",
            "-I", output, ROOT / "Tests/Fixtures/JsnowPreparedD3D11.c", "-Wl,--entry,TriangleMain", "-Wl,--subsystem,console", "-Wl,--image-base,0x140000000",
            "-Wl,--no-insert-timestamp", "-ld3d11", "-lkernel32", "-o", executable], "windows-sample")
        manifest = prepare(executable, decoder, output / "prepared")
        shutil.copy2(output / "prepared/manifest.json", app / "preparation.json")
        receipt.update(originalPESHA256=sha(executable), preparationManifestSHA256=sha(app / "preparation.json"),
            reachableInstructions=manifest["reachableInstructions"], generatedSourceSHA256=manifest["generatedSourceSHA256"])
        sdk = capture(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"]).decode().strip()
        (output / "PreparedShaderCompilerIdentity.h").write_text('#define JN_PREPARED_SHADER_COMPILER_ID "' + shader_recipe["compilerID"] + '"\n')
        objects = []
        for label, source in [("program", output / "prepared/PreparedProgram.c"), ("runtime", ROOT / "jsnow/Windows/PreparedPE.c"),
                              ("debugger", ROOT / "jsnow/Tests/DebuggerState.c")]:
            obj = output / (label + ".o");objects.append(obj)
            run(["xcrun", "--sdk", "iphoneos", "clang", "-target", "arm64-apple-ios18.0", "-isysroot", sdk, "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror",
                "-I", ROOT / "jsnow/Windows", "-c", source, "-o", obj], label)
        for name in ["PreparedShaders", "PreparedD3D11"]:
            obj = output / (name + ".o");objects.append(obj)
            run(["xcrun", "--sdk", "iphoneos", "clang++", "-target", "arm64-apple-ios18.0", "-isysroot", sdk, "-O2", "-std=c++20", "-fobjc-arc", "-fblocks",
                "-Wall", "-Wextra", "-Werror", "-I", output, "-I", ROOT / "ThirdParty/downloads/madeira/research/dxmt/src/airconv",
                "-c", ROOT / ("jsnow/Graphics/" + name + ".mm"), "-o", obj], name)
        archive_command = next(command for command in shader_recipe["commands"] if "libtool" in command)
        compiler_inputs = [Path(value) for value in archive_command[archive_command.index("-o") + 2:] if str(ROOT / "ThirdParty") in value]
        if len(compiler_inputs) != 52 or any(str(path.relative_to(ROOT)) not in inputs for path in compiler_inputs):
            raise ValueError("Expected verified compiler inputs")
        archive = output / "libprepared-d3d11.a"
        run(["xcrun", "libtool", "-static", "-o", archive, *objects, *compiler_inputs], "archive")
        bridge = output / "bridge.h";bridge.write_text('#include "PreparedD3D11.h"\n')
        run(["xcrun", "--sdk", "iphoneos", "swiftc", "-target", "arm64-apple-ios18.0", "-sdk", sdk, "-O", "-parse-as-library", "-swift-version", "5",
            "-module-cache-path", output / "module-cache", "-I", ROOT / "jsnow/Graphics", "-import-objc-header", bridge,
            ROOT / "jsnow/Tests/PreparedD3D11App.swift", archive, "-lc++", "-lz", "-lcurses", "-framework", "Metal", "-framework", "UIKit", "-framework", "Foundation",
            "-Xlinker", "-syslibroot", "-Xlinker", sdk, "-o", app / "HaloPlay"], "app", 300)
        info = {"CFBundleIdentifier": "local.HaloCubeNode", "CFBundleExecutable": "HaloPlay", "CFBundleName": "PreparedD3D11", "CFBundleDisplayName": "HALLOW Test",
            "CFBundlePackageType": "APPL", "CFBundleVersion": build, "CFBundleShortVersionString": "1.0", "MinimumOSVersion": "18.0", "UIDeviceFamily": [1],
            "LSRequiresIPhoneOS": True, "UIFileSharingEnabled": True, "UILaunchScreen": {}, "UISupportedInterfaceOrientations": ["UIInterfaceOrientationPortrait"]}
        (app / "Info.plist").write_bytes(plistlib.dumps(info))
        shutil.copy2(original / "embedded.mobileprovision", app / "embedded.mobileprovision")
        for name in ["WINE-COPYING.LIB", "DXMT-COPYING.GPL-3.0"]:
            shutil.copy2(shader_app / name, app / name)
        rights_path = output / "rights.plist";rights_path.write_bytes(plistlib.dumps(rights))
        run(["codesign", "--force", "--sign", identity, "--entitlements", rights_path, "--generate-entitlement-der", "--timestamp=none", app], "sign")
        run(["codesign", "--verify", "--deep", "--strict", app], "verify")
        if plistlib.loads(capture(["codesign", "-d", "--entitlements", ":-", app])) != rights:
            raise ValueError("Existing account rights changed")
        platform_info = run(["xcrun", "vtool", "-show-build", app / "HaloPlay"], "platform")
        if "platform IOS" not in platform_info or "sdk 18.1" not in platform_info:
            raise ValueError("Expected real iPhoneOS platform")
        imported = run(["xcrun", "nm", "-u", app / "HaloPlay"], "imports")
        if any(token in imported for token in ["_DecodeInstruction", "_uc_emu_start", "_pthread_jit_write_protect_np", "_mprotect"]):
            raise ValueError("Unexpected interpreter/runtime executable-memory dependency")
        if any(sha(ROOT / name) != digest for name, digest in inputs.items()):
            raise ValueError("Build input changed")
        receipt.update(status="SIGNED_PREPARED_WINDOWS_D3D11_NOT_INSTALLED", app=str(app), executableSHA256=sha(app / "HaloPlay"),
            profileExpires=profile["ExpirationDate"].isoformat(), accountRightsPreserved=True,
            archiveSHA256=sha(archive), geometryHeaderSHA256=sha(output / "PreparedTriangleData.h"))
    finally:
        receipt["completedUTC"] = datetime.now(timezone.utc).isoformat()
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        with lane.open("a") as log:
            log.write("JSNOW PREPARED D3D11 DONE " + receipt["status"] + " lane released\n")
    print(json.dumps({key: receipt[key] for key in ("status", "buildID", "app")}))


if __name__ == "__main__":
    main()
