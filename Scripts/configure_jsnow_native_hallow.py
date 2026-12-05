#!/usr/bin/env python3
"""Prepare a separate native HALLOW project, preserving the current UI/project.

Uses the physically checked native CPU/Windows/Metal path, not the Box64
trusted-pointer prototype. Bundles runtime libraries only, never game files.
Does not build, install, authenticate, upload or launch automatically.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--presentation-build", required=True, type=Path)
    parser.add_argument("--presentation-device", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    proof = json.loads((args.presentation_device / "qualification.json").read_text())
    build = json.loads((args.presentation_build / "manifest.json").read_text())
    if not proof["passed"] or proof["diagnosticBuildID"] != build["diagnosticBuildID"]:
        raise ValueError("Matching physical native presentation proof required")
    if out.exists():
        raise ValueError("Fresh output required")
    project = ROOT / "PCGameRuntime-jsnow.xcodeproj"
    if project.exists():
        raise ValueError("Existing native side-project must be reviewed before replacing")
    out.mkdir(parents=True)
    resources = out / "resources"; resources.mkdir()
    source_app = args.presentation_build / "RuntimeDeviceProbe.app"
    subprocess.run(["cp", "-cR", str(source_app / "gta-startup-root"), str(resources / "gta-startup-root")], check=True)
    # Delete only the cloned diagnostic's game directory, not user data.
    shutil.rmtree(resources / "gta-startup-root/game")
    subprocess.run(["cp", "-cR", str(source_app / "nls"), str(resources / "nls")], check=True)
    root_manifest = resources / "gta-startup-root/startup-inputs.json"
    manifest = json.loads(root_manifest.read_text())
    build_id = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    manifest.update(mainRelativePath="game/PlayGTAV.exe", diagnosticBuildID=build_id,
                    authoredWindowsFixture=False, authoredFixtureKind=None, bundledGameFiles=False)
    manifest["inputSHA256"] = {n: h for n, h in manifest["inputSHA256"].items() if not n.startswith("game/")}
    root_manifest.write_text(json.dumps(manifest, indent=2) + "\n")
    info = plistlib.loads((ROOT / "PCGameRuntime/Resources/Info.plist").read_bytes())
    info["PCGDiagnosticBuildID"] = build_id
    info["CFBundleVersion"] = build_id
    info["UISupportedInterfaceOrientations"] = ["UIInterfaceOrientationLandscapeLeft", "UIInterfaceOrientationLandscapeRight"]
    info_path = out / "Info.plist"; info_path.write_bytes(plistlib.dumps(info))
    original = ROOT / "PCGameRuntime.xcodeproj/project.pbxproj"
    data = json.loads(subprocess.check_output(["plutil", "-convert", "json", "-o", "-", str(original)]))
    objects = data["objects"]
    target = next(v for v in objects.values() if v.get("isa") == "PBXNativeTarget" and v.get("name") == "PCGameRuntime")
    phases = {objects[k]["isa"]: objects[k] for k in target["buildPhases"]}
    sources_phase = phases["PBXSourcesBuildPhase"]
    group = objects[objects[data["rootObject"]]["mainGroup"]]
    uid = lambda name: hashlib.sha256(("jsnow-native:" + name).encode()).hexdigest()[:24].upper()

    def add_file(path, flags=None, resource=False):
        relative = str(path.relative_to(ROOT))
        ref = next((k for k, v in objects.items() if v.get("isa") == "PBXFileReference" and v.get("path") == relative), None)
        if not ref:
            ref = uid(relative)
            kind = "folder" if resource else "sourcecode.swift" if path.suffix == ".swift" else "sourcecode.c.objc" if path.suffix == ".m" else "sourcecode.c.c"
            objects[ref] = {"isa": "PBXFileReference", "lastKnownFileType": kind, "path": relative, "sourceTree": "SOURCE_ROOT"}
            group["children"].append(ref)
        phase = phases["PBXResourcesBuildPhase"] if resource else sources_phase
        record = next((objects[k] for k in phase["files"] if objects[k].get("fileRef") == ref), None)
        if not record:
            identifier = uid("build:" + relative)
            objects[identifier] = record = {"isa": "PBXBuildFile", "fileRef": ref}
            phase["files"].append(identifier)
        if flags:
            record.setdefault("settings", {})["COMPILER_FLAGS"] = flags

    extra_sources = ["PCGameRuntime/App/HallowNativeGameSession.swift", "jsnow/Runtime/NativeSessionControl.c",
        "Tests/JitFreeNativeMemoryProbe.c", "Tests/JitFreeGtaStartupProbe.c", "Tests/BlinkUnicornAdapter.c",
        "RuntimeDeviceProbe/JitFreeWinsockBridge.c", "RuntimeDeviceProbe/JitFreeWinsockProvider.c",
        "RuntimeDeviceProbe/JitFreeCrypt32Bridge.c", "RuntimeDeviceProbe/JitFreeCrypt32Provider.c",
        "RuntimeDeviceProbe/JitFreeOpenGLLifecycle.c"]
    for name in extra_sources:
        flags = None
        if name.endswith("BlinkUnicornAdapter.c"):
            flags = '-O3 -iquote "$(SRCROOT)/ThirdParty/build/blink-interpreter-ios" -iquote "$(SRCROOT)/ThirdParty/downloads/blink-interpreter"'
        if name.endswith("JitFreeGtaStartupProbe.c"):
            flags = '-Dmain=pc_gta_startup_probe -DPC_JF_GTA_ENGINE_NAME=\\\"Blink-checked-native-Windows-Metal\\\" -DPC_JF_METAL_TEST_PROVIDER=pc_jf_metal_ios_provider -DPC_JF_GTA_NATIVE_MEMORY=1 -DPC_JF_GTA_API_BACKING_UPDATES=1 -DPC_JF_GTA_SESSION=1 -DPC_JF_QUIET_RUNTIME=1 -DPC_JF_GTA_PRIVATE_MEMORY_LIMIT_BYTES=1610612736ULL -DPC_JF_GTA_NATIVE_CALL_LIMIT=4294967295U'
        add_file(ROOT / name, flags)
    for identifier in sources_phase["files"]:
        entry = objects[identifier]
        path = objects[entry["fileRef"]].get("path", "")
        if Path(path).name in ("JitFreeModuleBridge.c", "JitFreeMetalBridge.c", "JitFreeFileSystem.c"):
            settings = entry.setdefault("settings", {})
            settings["COMPILER_FLAGS"] = settings.get("COMPILER_FLAGS", "") + " -O3"
    for name in ("gta-startup-root", "nls"):
        if not any(Path(objects[objects[k]["fileRef"]].get("path", "")).name == name
                   for k in phases["PBXResourcesBuildPhase"]["files"]):
            add_file(resources / name, resource=True)
    configs = objects[target["buildConfigurationList"]]["buildConfigurations"]
    defines = ["PC_JSNOW_NATIVE_MAIN=1", "PC_JF_NATIVE_MEMORY=1", "PC_JF_API_BACKING=1", "PC_JF_BLOCK_DISPATCH=1",
        "PC_BLINK_DIRECT_BACKING=1", "PC_JF_SHADERS=1", "PC_JF_SHADER_OBJECT_LIMIT=8192", "PC_JF_KERNEL_OBJECT_LIMIT=4096",
        "PC_JF_THREAD_LIMIT=128", "PC_JF_GTA_SAMPLERS=1", "PC_JF_GTA_WINDOW_SURFACES=1", "PC_JF_GTA_PRODUCER_BUFFERS=1",
        "PC_JF_GTA_SHARED_EVENTS=1", "PC_JF_CPU_TOPOLOGY_HOST=1", "PC_JF_LONG_SESSION=1", "PC_BLINK_FRAME_COPY=1",
        "PC_BLINK_MEMORY_SEARCH=1", "PC_BLINK_IDLE_PUBLICATION_SKIP=1", "PC_JF_EXTENDED_PRIVATE_BUDGET=1",
        "PC_JF_LARGE_GAME_PRIVATE_BUDGET=1", "PC_BLINK_LARGE_GAME_MAPPING_BUDGET=1", "PC_JF_WINSOCK=1",
        "PC_JF_CRYPT32=1", "PC_JF_OPENGL_LIFECYCLE=1", "PC_BLINK_PAUSE_YIELD=64U", "PC_JF_RESERVATION_LIMIT=1024"]
    for identifier in configs:
        settings = objects[identifier]["buildSettings"]
        settings["DEVELOPMENT_TEAM"] = "5D24ZUVL72"
        settings["HEADER_SEARCH_PATHS"].append("$(SRCROOT)/Tests")
        settings["SWIFT_ACTIVE_COMPILATION_CONDITIONS"] += " PC_JSNOW_NATIVE_MAIN"
        settings["GCC_PREPROCESSOR_DEFINITIONS"] += defines
        settings["OTHER_LDFLAGS"] = [x for x in settings["OTHER_LDFLAGS"] if "unicorn-tci-current-ios/libunicorn.a" not in x]
        settings["OTHER_LDFLAGS"].append("$(SRCROOT)/ThirdParty/build/blink-interpreter-ios/libblink-nojit.a")
        settings["INFOPLIST_FILE"] = str(info_path.relative_to(ROOT))
        settings["COMPILER_INDEX_STORE_ENABLE"] = "NO"
    project.mkdir()
    (project / "project.pbxproj").write_bytes(plistlib.dumps(data, sort_keys=False))
    schemes = ROOT / "PCGameRuntime.xcodeproj/xcshareddata/xcschemes"
    if schemes.exists():
        dest = project / "xcshareddata/xcschemes"; dest.mkdir(parents=True)
        for source in schemes.glob("*.xcscheme"):
            (dest / source.name).write_text(source.read_text().replace("container:PCGameRuntime.xcodeproj", "container:PCGameRuntime-jsnow.xcodeproj"))
    report = {"scope": "Prepared native HALLOW side-project only; not built, installed or GTA-qualified",
        "project": str(project), "buildID": build_id, "resources": str(resources), "bundleIdentifier": "local.PCGameRuntime",
        "originalProjectSHA256": sha(original), "generatedProjectSHA256": sha(project / "project.pbxproj"),
        "presentationQualificationSHA256": sha(args.presentation_device / "qualification.json"),
        "bundledGameFiles": False, "gameplayQualified": False, "fpsQualified": False,
        "filesSHA256": {str(p.relative_to(ROOT)): sha(p) for p in resources.rglob("*") if p.is_file()}}
    (out / "configuration.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("scope", "project", "buildID", "bundledGameFiles")}, indent=2))


if __name__ == "__main__":
    main()
