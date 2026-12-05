#!/usr/bin/env python3
"""Restore the retained, byte-checked signed CPU registry in native HALLOW.

Uses the registry qualified in the earlier native build and rechecked against
the current adapter. No runtime code generation or game-file modification.
Creates a fresh configuration receipt; never edits the original Xcode project.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import shutil

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = Path("Reports/local/standalone-start-screen-20261009/aot-native-batch-inline/compiled-blocks.c")
REGISTRY_SHA = "5f2921e8ce148303f9320419c6fb882fb9c8b51770f82a9c72b70c5d9685ad78"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", required=True, type=Path)
    parser.add_argument("--differential", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    previous = json.loads(args.previous.read_text())
    proof = json.loads(args.differential.read_text())
    proof_manifest = json.loads(args.differential.with_name("source-manifest.json").read_text())
    if sha(args.differential) != proof_manifest["resultSHA256"]:
        raise ValueError("CPU differential result changed")
    for name, digest in proof_manifest["sourceSHA256"].items():
        if sha(ROOT / name) != digest:
            raise ValueError("Recheck the CPU differential after source changes: " + name)
    project = ROOT / "PCGameRuntime-jsnow.xcodeproj/project.pbxproj"
    original = ROOT / "PCGameRuntime.xcodeproj/project.pbxproj"
    if sha(original) != previous["originalProjectSHA256"]:
        raise ValueError("Original project changed")
    if sha(project) != previous["generatedProjectSHA256"]:
        raise ValueError("Previous native project seal changed")
    if sha(ROOT / REGISTRY) != REGISTRY_SHA or not proof["passed"] or proof["nativeTrials"] < 150:
        raise ValueError("Matching registry and current CPU differential required")
    out = args.output.resolve()
    out.relative_to(ROOT / "Reports/local")
    if out.exists():
        raise ValueError("Fresh output required")
    out.mkdir(parents=True)
    retained = ROOT / "jsnow/CPU/Precompiled"
    retained.mkdir(parents=True, exist_ok=True)
    source = retained / "CompiledBlocks.c"
    if source.exists() and sha(source) != REGISTRY_SHA:
        raise ValueError("Do not replace a different compiled registry")
    shutil.copyfile(ROOT / REGISTRY, source)
    shutil.copyfile((ROOT / REGISTRY).with_name("selection.json"), retained / "selection.json")
    build_id = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    data = plistlib.loads(project.read_bytes())
    objects = data["objects"]
    target = next(v for v in objects.values() if v.get("isa") == "PBXNativeTarget" and v.get("name") == "PCGameRuntime")
    phase = next(objects[k] for k in target["buildPhases"] if objects[k]["isa"] == "PBXSourcesBuildPhase")
    uid = lambda text: hashlib.sha256(("jsnow-native:" + text).encode()).hexdigest()[:24].upper()
    relative = str(source.relative_to(ROOT))
    ref, entry = uid(relative), uid("build:" + relative)
    objects[ref] = {"isa": "PBXFileReference", "lastKnownFileType": "sourcecode.c.c", "path": relative, "sourceTree": "SOURCE_ROOT"}
    objects[entry] = {"isa": "PBXBuildFile", "fileRef": ref, "settings": {"COMPILER_FLAGS": "-O3"}}
    group = objects[objects[data["rootObject"]]["mainGroup"]]
    if ref not in group["children"]:
        group["children"].append(ref)
    if entry not in phase["files"]:
        phase["files"].append(entry)
    for identifier in phase["files"]:
        record = objects[identifier]
        name = Path(objects[record["fileRef"]].get("path", "")).name
        flags = record.setdefault("settings", {}).get("COMPILER_FLAGS", "")
        flags = flags.replace("-DPC_BLINK_BLOCK_PROFILE=1", "")
        if name in ("BlinkUnicornAdapter.c", "JitFreeModuleBridge.c"):
            flags += " -DPC_BLINK_AOT_BLOCKS=1"
        if name == "JitFreeModuleBridge.c":
            flags += " -DPC_BLINK_AOT_CHUNKED_BATCH=1"
        record["settings"]["COMPILER_FLAGS"] = flags.strip()
    configs = objects[target["buildConfigurationList"]]["buildConfigurations"]
    old_info = ROOT / objects[configs[0]]["buildSettings"]["INFOPLIST_FILE"]
    info = plistlib.loads(old_info.read_bytes())
    info["CFBundleVersion"] = info["PCGDiagnosticBuildID"] = build_id
    info_path = out / "Info.plist"
    info_path.write_bytes(plistlib.dumps(info))
    for identifier in configs:
        objects[identifier]["buildSettings"]["INFOPLIST_FILE"] = str(info_path.relative_to(ROOT))
    project.write_bytes(plistlib.dumps(data, sort_keys=False))
    previous.update(buildID=build_id, generatedProjectSHA256=sha(project),
                    priorPhysicalRun="hallow-native-device-v5", sampledCPUBlocks=False,
                    signedCPURegistrySHA256=REGISTRY_SHA, signedCPURegistry=relative,
                    runtimeCodeGeneration=False, gameFilesModified=False,
                    chunkedCPUFastpaths=True, cpuDifferentialSHA256=sha(args.differential),
                    cpuDifferentialChecks=proof["checks"])
    (out / "configuration.json").write_text(json.dumps(previous, indent=2) + "\n")
    print(json.dumps({"buildID": build_id, "registrySHA256": REGISTRY_SHA, "checks": proof["checks"]}))


if __name__ == "__main__":
    main()
