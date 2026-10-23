#!/usr/bin/env python3
"""Build/sign a sealed HALLOW mission revision; never install or launch it."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "Reports/local/hallow-mission-20261023"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--previous", type=Path, default=BASE)
    args = parser.parse_args()
    if not args.revision.isalnum():
        raise ValueError("Revision must be alphanumeric")
    processes = subprocess.check_output(["ps", "-Ao", "comm"], text=True).splitlines()
    if any(Path(p.strip()).name in {"xcodebuild", "swift-frontend", "clang", "make", "cmake"} for p in processes):
        raise SystemExit("Build lane is occupied")
    out = BASE / args.revision
    out.mkdir(exist_ok=False)
    previous = json.loads((args.previous / "source-freeze.json").read_text())
    allowed = {"PCGameRuntime/App/PCGameRuntimeApp.swift", "PCGameRuntime/App/LibraryView.swift", "Scripts/build_hallow_mission.py"}
    allowed.add("PCGameRuntime/Core/Streaming/HallowStreamProtocol.swift")
    allowed.add("PCGameRuntime/App/TelegramDownloadsView.swift")
    allowed.update(str(p.relative_to(ROOT)) for p in (ROOT / "PCGameRuntime/App").glob("HallowArena*.swift"))
    changed = [name for name, digest in previous.items() if sha(ROOT / name) != digest]
    if set(changed) - allowed:
        raise ValueError("Unexpected runtime source changes: " + str(changed))
    command = json.loads((args.previous / "command.json").read_text())
    project = ROOT / "PCGameRuntime-jsnow.xcodeproj/project.pbxproj"
    (out / "previous-project.pbxproj").write_bytes(project.read_bytes())
    data = plistlib.loads(project.read_bytes()); objects = data["objects"]
    target = next(v for v in objects.values() if v.get("isa") == "PBXNativeTarget" and v.get("name") == "PCGameRuntime")
    sources = next(objects[k] for k in target["buildPhases"] if objects[k]["isa"] == "PBXSourcesBuildPhase")
    existing = {objects[objects[k]["fileRef"]].get("path") for k in sources["files"]}
    for path in sorted((ROOT / "PCGameRuntime/App").glob("HallowArena*.swift")):
        name = str(path.relative_to(ROOT))
        if name in existing:
            continue
        ref = hashlib.sha256((name + "ref").encode()).hexdigest()[:24].upper()
        build = hashlib.sha256((name + "build").encode()).hexdigest()[:24].upper()
        objects[ref] = {"isa": "PBXFileReference", "lastKnownFileType": "sourcecode.swift", "path": name, "sourceTree": "SOURCE_ROOT"}
        objects[build] = {"isa": "PBXBuildFile", "fileRef": ref}; sources["files"].append(build)
    build_id = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    info = plistlib.loads((BASE / "Info.plist").read_bytes())
    info["CFBundleVersion"] = info["PCGDiagnosticBuildID"] = build_id
    info["NSLocalNetworkUsageDescription"] = "Connect to the HALLOW development streaming service to test video and controls."
    (out / "Info.plist").write_bytes(plistlib.dumps(info))
    for config in objects[target["buildConfigurationList"]]["buildConfigurations"]:
        objects[config]["buildSettings"]["INFOPLIST_FILE"] = str((out / "Info.plist").relative_to(ROOT))
    project.write_bytes(plistlib.dumps(data, sort_keys=False))
    paths = set(previous)
    paths.update(str(p.relative_to(ROOT)) for folder in ["PCGameRuntime/Core", "PCGameRuntime/App"] for p in (ROOT / folder).rglob("*.swift"))
    paths.update([str((out / "Info.plist").relative_to(ROOT)), "Scripts/build_hallow_mission.py"])
    inventory = {name: sha(ROOT / name) for name in sorted(paths)}
    (out / "source-freeze.json").write_text(json.dumps(inventory, indent=2) + "\n")
    (out / "command.json").write_text(json.dumps(command, indent=2) + "\n")
    with (ROOT / "Reports/local/wine-pipeline.log").open("a") as log:
        log.write("\nHALLOW MISSION " + args.revision + " " + datetime.now(timezone.utc).isoformat() + " Sole jobs2 Release/signing " + build_id + "; data/account and GTA runtime preserved.\n")
    with (out / "build.log").open("w") as log:
        built = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=1200)
    result = {"buildID": build_id, "xcodebuildExitCode": built.returncode, "buildSucceeded": False,
              "authorizedChangedInputs": changed,
              "sourceFiles": len(inventory), "changedInputs": [name for name, digest in inventory.items() if sha(ROOT / name) != digest],
              "installed": False, "phoneUsed": False}
    if built.returncode == 0 and not result["changedInputs"]:
        app = Path(json.loads((BASE / "candidate.json").read_text())["app"])
        subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], capture_output=True, check=True)
        signed_info = plistlib.loads((app / "Info.plist").read_bytes())
        entitlements = plistlib.loads(subprocess.check_output(["codesign", "-d", "--entitlements", ":-", str(app)], stderr=subprocess.DEVNULL))
        if signed_info["CFBundleVersion"] != build_id or info["TelegramDatabaseAccessGroup"] not in entitlements["keychain-access-groups"]:
            raise ValueError("Build/account identity mismatch")
        result.update(buildSucceeded=True, signatureVerified=True, accountGroupPreserved=True,
                      executableSHA256=sha(app / "PCGameRuntime"), app=str(app))
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
    if not result["buildSucceeded"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
