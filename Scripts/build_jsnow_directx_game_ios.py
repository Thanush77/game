#!/usr/bin/env python3
"""Sign a real source-built Windows DirectX game and its prepared native diagnostic."""
import argparse
from datetime import datetime, timezone
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import signal
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(command):
    return subprocess.check_output(list(map(str, command)), stderr=subprocess.PIPE, timeout=30)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--startup", type=Path, required=True)
    parser.add_argument("--shader-build", type=Path, required=True)
    parser.add_argument("--game-build", type=Path, required=True)
    parser.add_argument("--profile-from", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reuse-native-objects", type=Path)
    args = parser.parse_args()
    for process in read(["ps", "-Ao", "comm="]).decode().splitlines():
        if Path(process.strip()).name in {"xcodebuild", "clang", "clang++", "swiftc", "swift-frontend", "make", "cmake", "ld"}:
            raise ValueError("Build lane occupied")
    startup = args.startup.resolve(); prepared = startup / "prepared"
    manifest = json.loads((prepared / "manifest.json").read_text())
    sources = dict(manifest["sourceSHA256"])
    for name, digest in sources.items():
        if sha(ROOT / name) != digest:
            raise ValueError("Prepared CPU input changed: " + name)
    if sha(prepared / "PreparedProgram.c") != manifest["generatedSourceSHA256"]:
        raise ValueError("Generated native program changed")
    for name, digest in manifest["translationUnits"].items():
        if sha(prepared / name) != digest:
            raise ValueError("Prepared native unit changed: " + name)
    for name,digest in manifest.get("binaryAssets",{}).items():
        if Path(name).name!=name or sha(prepared/name)!=digest:
            raise ValueError("Prepared binary asset changed: " + name)
    game_recipe = json.loads((args.game_build / "receipt.json").read_text()); game = Path(game_recipe["executable"])
    if game_recipe["status"] != "ORIGINAL_GAME_WINDOWS_PE_BUILT" or sha(game) != game_recipe["executableSHA256"] or sha(game) != manifest["inputSHA256"]:
        raise ValueError("Sealed original source-built game required")
    shader = json.loads((args.shader_build / "receipt.json").read_text())
    if shader["status"] != "SIGNED_SHADER_PREPARATION_DIAGNOSTIC_NOT_INSTALLED":
        raise ValueError("Verified shader compiler recipe required")
    # Reuse only the exact sealed third-party compiler inputs. Owned wrapper
    # sources below are current, separately sealed and rebuilt for this product.
    compiler_inputs = next(c for c in shader["commands"] if "libtool" in c)
    compiler_inputs = [Path(p) for p in compiler_inputs[compiler_inputs.index("-o") + 2:] if str(ROOT / "ThirdParty") in p]
    if len(compiler_inputs) != 52:
        raise ValueError("Expected 52 compiler inputs")
    for name, digest in shader["sourceSHA256"].items():
        if name.startswith("ThirdParty/") or name in ("Reports/dxmt-ios-build.json", "Reports/llvm15-ios-build.json"):
            if sha(ROOT / name) != digest:
                raise ValueError("Shader compiler input changed: " + name)
            sources[name] = digest
    if any(str(p.relative_to(ROOT)) not in sources for p in compiler_inputs):
        raise ValueError("Unsealed compiler object")
    original = args.profile_from.resolve(); read(["codesign", "--verify", "--deep", "--strict", original])
    profile = plistlib.loads(read(["security", "cms", "-D", "-i", original / "embedded.mobileprovision"]))
    rights = plistlib.loads(read(["codesign", "-d", "--entitlements", ":-", original])); permitted = profile["Entitlements"]
    if set(rights) != set(permitted) or any(rights[k] != permitted[k] for k in rights if k != "keychain-access-groups") or not rights["application-identifier"].endswith(".local.HaloCubeNode"):
        raise ValueError("Existing diagnostic identity required")
    if not rights.get("keychain-access-groups") or any(not any(fnmatch.fnmatchcase(g, p) for p in permitted.get("keychain-access-groups", [])) for g in rights["keychain-access-groups"]):
        raise ValueError("Existing account group outside profile")
    if "00008150-0011394A0E61401C" not in profile.get("ProvisionedDevices", []) or profile["ExpirationDate"].replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc):
        raise ValueError("Unexpired official phone profile required")
    certificates = {hashlib.sha1(c).hexdigest().upper() for c in profile["DeveloperCertificates"]}
    identity = next((v for v in re.findall(r"\b[A-F0-9]{40}\b", read(["security", "find-identity", "-v", "-p", "codesigning"]).decode()) if v in certificates), None)
    if not identity:
        raise ValueError("Matching development key required")
    owned = ["jsnow/Windows/PreparedWin32.c", "jsnow/Windows/PreparedWin32.h", "jsnow/Windows/PreparedGDI.c", "jsnow/Windows/PreparedGDI.h",
        "jsnow/Windows/PreparedBackendRouter.c", "jsnow/Windows/PreparedBackendRouter.h", "jsnow/Windows/PreparedText.m",
        "jsnow/Graphics/PreparedD3D11.mm", "jsnow/Graphics/PreparedD3D11.h", "jsnow/Graphics/PreparedGraphicsBackend.h",
        "jsnow/Graphics/PreparedShaders.mm", "jsnow/Graphics/PreparedShaders.h", "jsnow/Graphics/PreparedDirectXGame.mm", "jsnow/Graphics/PreparedDirectXGame.h",
        "jsnow/Graphics/PreparedMetalSurface.mm", "jsnow/Graphics/PreparedMetalSurface.h", "jsnow/Graphics/PreparedFrameBudget.h",
        "jsnow/Tests/DebuggerState.c", "jsnow/Tests/PreparedDirectXGameApp.swift", "Scripts/build_jsnow_directx_game_ios.py"]
    sources.update({n: sha(ROOT / n) for n in owned})
    output = args.output.resolve(); output.relative_to(ROOT / "Reports/local"); output.mkdir(parents=True, exist_ok=False)
    app = output / "PreparedDirectXGame.app"; app.mkdir()
    receipt = {"status": "INCOMPLETE", "buildID": datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S"), "commands": [],
        "sourceSHA256": sources, "gameSHA256": sha(game), "preparationSHA256": sha(prepared / "manifest.json"), "compilerID": shader["compilerID"],
        "shaderRecipeSHA256": sha(args.shader_build / "receipt.json"), "installed": False, "phoneUsed": False, "fpsQualified": False,
        "AAAQualified": False, "bundleIdentifier": "local.HaloCubeNode", "protectedHALLOWIdentifier": "local.PCGameRuntime"}
    lane = ROOT / "Reports/local/wine-pipeline.log"
    with lane.open("a") as f: f.write("\nJSNOW REAL DIRECTX GAME IOS " + receipt["buildID"] + " sole sequential lane " + output.name + "\n")

    def run(command, name):
        command = list(map(str, command)); receipt["commands"].append(command)
        process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            stdout, stderr = process.communicate(timeout=600)
        except BaseException:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try: stdout, stderr = process.communicate(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL); stdout, stderr = process.communicate()
            else: stdout, stderr = process.communicate()
            (output / (name + ".log")).write_text(stdout + stderr)
            raise
        (output / (name + ".log")).write_text(stdout + stderr)
        if process.returncode: raise subprocess.CalledProcessError(process.returncode, command, stdout, stderr)
        return stdout

    try:
        sdk = read(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"]).decode().strip()
        flags = ["-target", "arm64-apple-ios18.0", "-isysroot", sdk, "-O0", "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "jsnow/Windows")]
        compiler_version = run(["xcrun", "clang", "--version"], "compiler")
        key = {"flags": flags, "compiler": compiler_version, "headerSHA256": sha(ROOT / "jsnow/Windows/PreparedPE.h"),
            "floatingHeaderSHA256": sha(ROOT / "jsnow/Windows/PreparedFloatingPoint.h")}
        cached = {}
        if args.reuse_native_objects:
            cache = json.loads(args.reuse_native_objects.read_text())
            if cache["key"] != key: raise ValueError("Cached native ABI/compiler/options differ")
            cached = cache["units"]
        objects = []; units = {}; reused = 0
        for name, digest in manifest["translationUnits"].items():
            obj = output / (Path(name).stem + ".o")
            assets=manifest.get("binaryAssets",{}) if Path(name).suffix==".S" else {}
            if name in cached and cached[name]["sourceSHA256"] == digest and cached[name].get("binaryAssetSHA256",{})==assets:
                obj = Path(cached[name]["path"])
                if sha(obj) != cached[name]["objectSHA256"]: raise ValueError("Cached ARM64 object changed")
                reused += 1
            else:
                unit_flags=flags if Path(name).suffix!=".S" else ["-target","arm64-apple-ios18.0","-isysroot",sdk,"-Wall","-Wextra","-Werror","-Wa,-I"+str(prepared)]
                run(["xcrun", "clang", *unit_flags, "-c", prepared / name, "-o", obj], Path(name).stem)
            objects.append(obj); units[name] = {"path": str(obj), "sourceSHA256": digest, "objectSHA256": sha(obj)}
            if assets:units[name]["binaryAssetSHA256"]=assets
            # Completed units remain reusable if a later compiler/link step fails.
            (output / "native-objects.json").write_text(json.dumps({"key": key, "units": units}, indent=2) + "\n")
        (output / "native-objects.json").write_text(json.dumps({"key": key, "units": units}, indent=2) + "\n")
        receipt.update(nativeUnitsReused=reused, nativeUnitsCompiled=len(units)-reused)
        for label, source in [("runtime", "jsnow/Windows/PreparedPE.c"), ("win32", "jsnow/Windows/PreparedWin32.c"), ("gdi", "jsnow/Windows/PreparedGDI.c"),
            ("router", "jsnow/Windows/PreparedBackendRouter.c"), ("text", "jsnow/Windows/PreparedText.m"), ("debugger", "jsnow/Tests/DebuggerState.c")]:
            obj = output / (label + ".o"); objects.append(obj)
            run(["xcrun", "clang", *flags, "-O2", "-c", ROOT / source, "-o", obj], label)
        (output / "PreparedShaderCompilerIdentity.h").write_text('#define JN_PREPARED_SHADER_COMPILER_ID "' + shader["compilerID"] + '"\n')
        for name in ["PreparedShaders", "PreparedD3D11", "PreparedDirectXGame", "PreparedMetalSurface"]:
            obj = output / (name + ".o"); objects.append(obj)
            run(["xcrun", "clang++", "-target", "arm64-apple-ios18.0", "-isysroot", sdk, "-O1", "-std=c++20", "-fobjc-arc", "-fblocks",
                "-Wall", "-Wextra", "-Werror", "-I", output, "-I", ROOT / "ThirdParty/downloads/madeira/research/dxmt/src/airconv",
                "-c", ROOT / ("jsnow/Graphics/" + name + ".mm"), "-o", obj], name)
        archive = output / "libprepared-directx-game.a"
        run(["xcrun", "libtool", "-static", "-o", archive, *objects, *compiler_inputs], "archive")
        bridge = output / "bridge.h"; bridge.write_text('#include "PreparedDirectXGame.h"\n')
        run(["xcrun", "swiftc", "-target", "arm64-apple-ios18.0", "-sdk", sdk, "-O", "-parse-as-library", "-swift-version", "5", "-module-cache-path", output / "module-cache",
            "-I", ROOT / "jsnow/Graphics", "-import-objc-header", bridge, ROOT / "jsnow/Tests/PreparedDirectXGameApp.swift", archive,
            "-lc++", "-lz", "-lcurses", "-framework", "Metal", "-framework", "QuartzCore", "-framework", "UIKit", "-framework", "Foundation", "-framework", "CoreGraphics", "-framework", "CoreText",
            "-Xlinker", "-syslibroot", "-Xlinker", sdk, "-o", app / "HaloPlay"], "app")
        shutil.copy2(game, app / "pong.exe"); shutil.copy2(prepared / "manifest.json", app / "preparation.json")
        shutil.copy2(ROOT / "ThirdParty/downloads/jsnow-m5-directx-pong/License/GNU General Public Licence Version 3.txt", app / "COPYING-Pong.txt")
        for name in ["WINE-COPYING.LIB", "DXMT-COPYING.GPL-3.0"]: shutil.copy2(Path(shader["app"]) / name, app / name)
        shutil.copy2(original / "embedded.mobileprovision", app / "embedded.mobileprovision")
        info = {"CFBundleIdentifier": "local.HaloCubeNode", "CFBundleExecutable": "HaloPlay", "CFBundleName": "JSnowDirectXGame", "CFBundleDisplayName": "HALLOW Test",
            "CFBundlePackageType": "APPL", "CFBundleVersion": receipt["buildID"], "CFBundleShortVersionString": "1.0", "MinimumOSVersion": "18.0", "UIDeviceFamily": [1],
            "LSRequiresIPhoneOS": True, "CADisableMinimumFrameDurationOnPhone": True, "UIFileSharingEnabled": True, "UILaunchScreen": {}, "UISupportedInterfaceOrientations": ["UIInterfaceOrientationPortrait", "UIInterfaceOrientationLandscapeLeft", "UIInterfaceOrientationLandscapeRight"]}
        (app / "Info.plist").write_bytes(plistlib.dumps(info)); (output / "rights.plist").write_bytes(plistlib.dumps(rights))
        run(["codesign", "--force", "--sign", identity, "--entitlements", output / "rights.plist", "--generate-entitlement-der", "--timestamp=none", app], "sign")
        run(["codesign", "--verify", "--deep", "--strict", app], "verify")
        if plistlib.loads(read(["codesign", "-d", "--entitlements", ":-", app])) != rights: raise ValueError("Account rights changed")
        symbols = run(["xcrun", "nm", "-u", app / "HaloPlay"], "imports")
        if any(s in symbols for s in ("_DecodeInstruction", "_uc_emu_start", "_pthread_jit_write_protect_np", "_mprotect", "_ptrace")): raise ValueError("Unexpected interpreter/JIT dependency")
        if "platform IOS" not in run(["xcrun", "vtool", "-show-build", app / "HaloPlay"], "platform"): raise ValueError("Wrong platform")
        if any(sha(ROOT / n) != d for n, d in sources.items()): raise ValueError("Source changed during build")
        if any(sha(prepared/n)!=d for n,d in manifest.get("binaryAssets",{}).items()): raise ValueError("Binary asset changed during build")
        receipt.update(status="SIGNED_REAL_DIRECTX_GAME_NOT_INSTALLED", app=str(app), executableSHA256=sha(app / "HaloPlay"), archiveSHA256=sha(archive), accountRightsPreserved=True,
            runtimeCodeGeneration=False, interpreterLinked=False, profileExpires=profile["ExpirationDate"].isoformat())
    except BaseException as error:
        receipt["failure"] = type(error).__name__ + ": " + str(error)
        raise
    finally:
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        with lane.open("a") as f: f.write("JSNOW REAL DIRECTX GAME IOS DONE " + receipt["status"] + " lane released\n")
    print(json.dumps({k: receipt[k] for k in ("status", "buildID", "app")}))


if __name__ == "__main__":
    main()
