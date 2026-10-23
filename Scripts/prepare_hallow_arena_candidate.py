#!/usr/bin/env python3
"""Prepare a native HALLOW Arena candidate without changing GTA runtime inputs.

Creates a rollback clone and a source seal. Building/signing/phone use are separate.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import plistlib
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Reports/local/hallow-mission-20261023"
PREVIOUS = ROOT / "Reports/local/jsnow-20261022/hallow-native-build-v15"
APP = ROOT / "Reports/local/jsnow-20261021/hallow-native-build-v1/derived/Build/Products/Release-iphoneos/PCGameRuntime.app"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    OUT.mkdir(exist_ok=True)
    if (OUT / "candidate.json").exists():
        raise SystemExit("Candidate already prepared; preserve its receipt")
    old = json.loads((PREVIOUS / "source-freeze.json").read_text())
    authorized_changes = {"PCGameRuntime/App/LibraryView.swift", "PCGameRuntime/App/PCGameRuntimeApp.swift"}
    changed = [name for name, digest in old.items() if sha(ROOT / name) != digest]
    if set(changed) - authorized_changes:
        raise ValueError("Unexpected prior runtime changes: " + str(changed))
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(APP)], check=True, capture_output=True)
    # APFS clone keeps a complete signed rollback while copying only changed blocks.
    rollback = OUT / "rollback.app"
    if not rollback.exists():
        subprocess.run(["cp", "-cR", str(APP), str(rollback)], check=True)
    signed_info = plistlib.loads((APP / "Info.plist").read_bytes())
    signed_entitlements = plistlib.loads(subprocess.check_output(
        ["codesign", "-d", "--entitlements", ":-", str(APP)], stderr=subprocess.DEVNULL))
    group = signed_info["TelegramDatabaseAccessGroup"]
    if group not in signed_entitlements["keychain-access-groups"]:
        raise ValueError("Preserved Telegram account group mismatch")
    project = ROOT / "PCGameRuntime-jsnow.xcodeproj/project.pbxproj"
    (OUT / "previous-project.pbxproj").write_bytes(project.read_bytes())
    data = plistlib.loads(project.read_bytes()); objects = data["objects"]
    target = next(v for v in objects.values() if v.get("isa") == "PBXNativeTarget" and v.get("name") == "PCGameRuntime")
    sources = next(objects[k] for k in target["buildPhases"] if objects[k]["isa"] == "PBXSourcesBuildPhase")
    source_path = "PCGameRuntime/App/HallowArenaView.swift"
    ref = hashlib.sha256((source_path + "ref").encode()).hexdigest()[:24].upper()
    build = hashlib.sha256((source_path + "build").encode()).hexdigest()[:24].upper()
    if ref in objects or build in objects:
        raise ValueError("Arena source already present")
    objects[ref] = {"isa": "PBXFileReference", "lastKnownFileType": "sourcecode.swift", "path": source_path, "sourceTree": "SOURCE_ROOT"}
    objects[build] = {"isa": "PBXBuildFile", "fileRef": ref}
    sources["files"].append(build)
    build_id = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    info = plistlib.loads((ROOT / "Reports/local/jsnow-20261022/hallow-native-config-v14/Info.plist").read_bytes())
    info["CFBundleVersion"] = info["PCGDiagnosticBuildID"] = build_id
    info["TelegramDatabaseAccessGroup"] = group
    (OUT / "Info.plist").write_bytes(plistlib.dumps(info))
    configs = objects[target["buildConfigurationList"]]["buildConfigurations"]
    for config in configs:
        objects[config]["buildSettings"]["INFOPLIST_FILE"] = str((OUT / "Info.plist").relative_to(ROOT))
    project.write_bytes(plistlib.dumps(data, sort_keys=False))
    paths = set(old)
    paths.update(str(p.relative_to(ROOT)) for folder in ["PCGameRuntime/Core", "PCGameRuntime/App"] for p in (ROOT / folder).rglob("*.swift"))
    paths.update([str(project.relative_to(ROOT)), "Package.swift", "Scripts/prepare_hallow_arena_candidate.py", str((OUT / "Info.plist").relative_to(ROOT))])
    inventory = {name: sha(ROOT / name) for name in sorted(paths)}
    (OUT / "source-freeze.json").write_text(json.dumps(inventory, indent=2) + "\n")
    command = json.loads((PREVIOUS / "command.json").read_text())
    command[command.index("CODE_SIGNING_ALLOWED=NO")] = "CODE_SIGNING_ALLOWED=YES"
    command.insert(-1, "-allowProvisioningUpdates")
    (OUT / "command.json").write_text(json.dumps(command, indent=2) + "\n")
    (OUT / "candidate.json").write_text(json.dumps({"buildID": build_id, "sourceFiles": len(inventory),
        "previousBuildID": signed_info["CFBundleVersion"], "authorizedChangedInputs": changed,
        "originalProjectSHA256": sha(ROOT / "PCGameRuntime.xcodeproj/project.pbxproj"),
        "rollback": str(rollback), "app": str(APP), "bundleID": signed_info["CFBundleIdentifier"],
        "accountGroupPreserved": True, "phoneUsed": False, "gameplayQualified": False}, indent=2) + "\n")
    print(json.dumps({"prepared": True, "buildID": build_id, "sealedFiles": len(inventory)}))


if __name__ == "__main__":
    main()
