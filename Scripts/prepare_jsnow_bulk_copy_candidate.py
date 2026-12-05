#!/usr/bin/env python3
"""Enable the checked bulk-copy CPU handler in HALLOW's native side project.

Requires current semantic, combined-registry and benchmark evidence. Prepares
a separately versioned candidate; does not sign, install, launch or use a phone.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", required=True, type=Path)
    parser.add_argument("--benchmark", required=True, type=Path)
    parser.add_argument("--combined-checks", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    previous = json.loads(args.previous.read_text())
    benchmark = json.loads(args.benchmark.read_text())
    combined = json.loads(args.combined_checks.read_text())
    manifest = json.loads(args.combined_checks.with_name("combined-source-manifest.json").read_text())
    if not benchmark["passed"] or benchmark["combinedCopyWorkloadSpeedup"] < 1.2:
        raise ValueError("Passing paired CPU-component benchmark required")
    if not combined["passed"] or combined["checks"] < 6103:
        raise ValueError("Current combined CPU-registry differential required")
    if sha(args.combined_checks) != manifest["resultSHA256"]:
        raise ValueError("Combined differential receipt changed")
    for inventory in (benchmark["sourcesSHA256"], manifest["sourceSHA256"]):
        for name, digest in inventory.items():
            if sha(ROOT / name) != digest:
                raise ValueError("Evidence is stale; source changed: " + name)
    original = ROOT / "PCGameRuntime.xcodeproj/project.pbxproj"
    project = ROOT / "PCGameRuntime-jsnow.xcodeproj/project.pbxproj"
    if sha(original) != previous["originalProjectSHA256"]:
        raise ValueError("Original HALLOW project changed")
    if sha(project) != previous["generatedProjectSHA256"]:
        raise ValueError("Native side-project changed since the previous receipt")
    for name, digest in previous["filesSHA256"].items():
        if sha(ROOT / name) != digest:
            raise ValueError("Runtime resource changed: " + name)
    out = args.output.resolve()
    out.relative_to(ROOT / "Reports/local")
    if out.exists():
        raise ValueError("Fresh output required")
    data = plistlib.loads(project.read_bytes())
    objects = data["objects"]
    target = next(v for v in objects.values()
                  if v.get("isa") == "PBXNativeTarget" and v.get("name") == "PCGameRuntime")
    phase = next(objects[k] for k in target["buildPhases"]
                 if objects[k]["isa"] == "PBXSourcesBuildPhase")
    adapters = [objects[k] for k in phase["files"]
                if objects[objects[k]["fileRef"]].get("path") == "Tests/BlinkUnicornAdapter.c"]
    if len(adapters) != 1:
        raise ValueError("Expected exactly one checked CPU adapter")
    settings = adapters[0].setdefault("settings", {})
    flags = settings.get("COMPILER_FLAGS", "")
    if "PC_BLINK_BULK_FRAME_COPY" in flags:
        raise ValueError("Candidate already enabled; preserve its receipt")
    settings["COMPILER_FLAGS"] = flags + " -DPC_BLINK_BULK_FRAME_COPY=1"
    configs = objects[target["buildConfigurationList"]]["buildConfigurations"]
    info = plistlib.loads((ROOT / objects[configs[0]]["buildSettings"]["INFOPLIST_FILE"]).read_bytes())
    build_id = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    info["CFBundleVersion"] = info["PCGDiagnosticBuildID"] = build_id
    out.mkdir(parents=True)
    info_path = out / "Info.plist"
    info_path.write_bytes(plistlib.dumps(info))
    for key in configs:
        objects[key]["buildSettings"]["INFOPLIST_FILE"] = str(info_path.relative_to(ROOT))
    (out / "previous-project.pbxproj").write_bytes(project.read_bytes())
    project.write_bytes(plistlib.dumps(data, sort_keys=False))
    previous.update(scope="Prepared native HALLOW bulk-copy candidate; not installed or game-qualified",
                    buildID=build_id, generatedProjectSHA256=sha(project),
                    bulkFrameCopy=True, bulkCopyBenchmarkSHA256=sha(args.benchmark),
                    bulkCopyHostComponentSpeedup=benchmark["combinedCopyWorkloadSpeedup"],
                    bulkCopySemanticChecks=benchmark["semanticChecks"],
                    combinedCPUChecks=combined["checks"], combinedCPUChecksSHA256=sha(args.combined_checks),
                    runtimeCodeGeneration=False, gameFilesModified=False, physicalCandidateTested=False,
                    wholeGameSpeedupQualified=False, gameplayQualified=False, fpsQualified=False)
    (out / "configuration.json").write_text(json.dumps(previous, indent=2) + "\n")
    print(json.dumps({k: previous[k] for k in ("buildID", "bulkFrameCopy", "bulkCopyHostComponentSpeedup")}))


if __name__ == "__main__":
    main()
