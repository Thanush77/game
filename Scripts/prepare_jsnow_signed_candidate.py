#!/usr/bin/env python3
"""Prepare a compilation-only HALLOW candidate with a sealed native registry.

No signing, installation, guest execution, phone use or qualification occurs.
Original project, runtime resources and previous receipts are preserved.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--previous", type=Path, required=True)
    p.add_argument("--compiler-build", type=Path, required=True)
    p.add_argument("--semantic-checks", type=Path,
                   help="Optional matching host semantic receipt; never implies gameplay/performance")
    p.add_argument("--preserve-account-from", type=Path,
                   help="Verified prior signed HALLOW app whose Telegram Keychain group must be retained")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--metal-handle-limit", type=int, choices=(1024,8192),
                   help="Explicit bounded native graphics registry; does not raise resource byte budgets")
    p.add_argument("--reservation-limit", type=int, choices=(1024,4096),
                   help="Bounded allocation metadata entries; private-memory byte budget is unchanged")
    p.add_argument("--native-memory-profile", action="store_true",
                   help="Native-only 3-GiB reservation / 4-GiB aggregate mapping candidate; not performance qualification")
    args = p.parse_args()
    previous = json.loads(args.previous.read_text())
    compiler = json.loads(args.compiler_build.read_text())
    if args.native_memory_profile and not compiler.get("nativeMemoryProfile"):
        raise ValueError("Native memory profile requires a matching compiled CPU component")
    source = args.compiler_build.resolve().parent / "generated/SignedBlocks.c"
    source_relative = str(source.relative_to(ROOT))
    if not compiler["buildSucceeded"] or sha(source) != compiler["generatedSourceSHA256"]:
        raise ValueError("Matching compiled native registry required")
    for name, digest in compiler["sourcesSHA256"].items():
        if sha(ROOT / name) != digest:
            raise ValueError("Compiler build input changed: " + name)
    semantic = None
    if args.semantic_checks:
        semantic = json.loads(args.semantic_checks.read_text())
        if (not semantic.get("passed") or semantic.get("compilerBuildSHA256") != sha(args.compiler_build)
                or semantic.get("generatedSourceSHA256") != sha(source)
                or semantic.get("blocks") != compiler["compiledBlocks"]):
            raise ValueError("Matching generated-registry semantic proof required")
        for name, digest in semantic["inputsSHA256"].items():
            if sha(ROOT / name) != digest:
                raise ValueError("Semantic proof input changed: " + name)
    original = ROOT / "PCGameRuntime.xcodeproj/project.pbxproj"
    project = ROOT / "PCGameRuntime-jsnow.xcodeproj/project.pbxproj"
    if sha(original) != previous["originalProjectSHA256"]:
        raise ValueError("Original HALLOW project changed")
    if sha(project) != previous["generatedProjectSHA256"]:
        raise ValueError("Native project changed since the previous receipt")
    for name, digest in previous["filesSHA256"].items():
        if sha(ROOT / name) != digest:
            raise ValueError("Existing runtime resource changed: " + name)
    out = args.output.resolve()
    out.relative_to(ROOT / "Reports/local")
    if out.exists():
        raise ValueError("Fresh output required")
    old_project = project.read_bytes()
    data = plistlib.loads(old_project)
    objects = data["objects"]
    target = next(v for v in objects.values()
                  if v.get("isa") == "PBXNativeTarget" and v.get("name") == "PCGameRuntime")
    phase = next(objects[k] for k in target["buildPhases"]
                 if objects[k]["isa"] == "PBXSourcesBuildPhase")
    entries = [objects[k] for k in phase["files"]]
    adapters = [e for e in entries if objects[e["fileRef"]].get("path") == "Tests/BlinkUnicornAdapter.c"]
    registries = [objects[e["fileRef"]] for e in entries
                  if objects[e["fileRef"]].get("path", "").endswith("/generated/SignedBlocks.c")]
    if len(adapters) != 1 or len(registries) != 1:
        raise ValueError("Expected exactly one adapter and one optional registry")
    registries[0]["path"] = source_relative
    settings = adapters[0].setdefault("settings", {})
    flags = settings.get("COMPILER_FLAGS", "")
    for define in ("PC_BLINK_AOT_BLOCKS", "PC_JSNOW_SIGNED_BLOCKS"):
        if "-D" + define + "=1" not in flags:
            raise ValueError("Expected prior optional-registry build flag: " + define)
    configs = objects[target["buildConfigurationList"]]["buildConfigurations"]
    if args.metal_handle_limit:
        for key in configs:
            defines=objects[key]["buildSettings"]["GCC_PREPROCESSOR_DEFINITIONS"]
            if "PC_JSNOW_NATIVE_MAIN=1" not in defines:
                raise ValueError("Graphics registry override requires the native jsnow product configuration")
            defines[:]=[d for d in defines if not d.startswith("PC_JF_METAL_LARGE_HANDLES=")]
            if args.metal_handle_limit==8192:defines.append("PC_JF_METAL_LARGE_HANDLES=1")
    if args.reservation_limit:
        for key in configs:
            defines=objects[key]["buildSettings"]["GCC_PREPROCESSOR_DEFINITIONS"]
            if "PC_JSNOW_NATIVE_MAIN=1" not in defines:raise ValueError("Native configuration required")
            defines[:]=[d for d in defines if not d.startswith("PC_JF_RESERVATION_LIMIT=")]
            defines.append("PC_JF_RESERVATION_LIMIT="+str(args.reservation_limit))
        for entry in entries:
            if objects[entry['fileRef']].get('path')=='RuntimeDeviceProbe/JitFreeGuestMemory.c':
                flags=entry.setdefault('settings',{}).get('COMPILER_FLAGS','')
                import re
                flags=re.sub(r'(?:^|\s)-DPC_JF_RESERVATION_LIMIT=\d+(?=\s|$)',' ',flags).strip()
                entry['settings']['COMPILER_FLAGS']=flags+' -DPC_JF_RESERVATION_LIMIT='+str(args.reservation_limit)
    if args.native_memory_profile:
        for key in configs:
            defines=objects[key]["buildSettings"]["GCC_PREPROCESSOR_DEFINITIONS"]
            if "PC_JSNOW_NATIVE_MAIN=1" not in defines:raise ValueError("Native memory profile requires native HALLOW")
            if "PC_JSNOW_NATIVE_MEMORY_PROFILE=1" not in defines:defines.append("PC_JSNOW_NATIVE_MEMORY_PROFILE=1")
        for entry in entries:
            if objects[entry['fileRef']].get('path')=='Tests/JitFreeGtaStartupProbe.c':
                import re
                flags=entry['settings']['COMPILER_FLAGS']
                flags,n=re.subn(r'-DPC_JF_GTA_PRIVATE_MEMORY_LIMIT_BYTES=\d+ULL',
                    '-DPC_JF_GTA_PRIVATE_MEMORY_LIMIT_BYTES=3221225472ULL',flags)
                if n!=1:raise ValueError("Expected one selected startup memory-budget definition")
                entry['settings']['COMPILER_FLAGS']=flags
    info = plistlib.loads((ROOT / objects[configs[0]]["buildSettings"]["INFOPLIST_FILE"]).read_bytes())
    account_group = None
    if args.preserve_account_from:
        signed_app = args.preserve_account_from.resolve()
        subprocess.run(["codesign", "--verify", "--deep", "--strict", str(signed_app)],
                       check=True, capture_output=True, timeout=30)
        old_info = plistlib.loads((signed_app / "Info.plist").read_bytes())
        entitlements = plistlib.loads(subprocess.check_output(
            ["codesign", "-d", "--entitlements", ":-", str(signed_app)], stderr=subprocess.DEVNULL, timeout=30))
        account_group = old_info.get("TelegramDatabaseAccessGroup")
        if (old_info.get("CFBundleIdentifier") != previous["bundleIdentifier"]
                or not account_group or account_group == "*" or "$(" in account_group
                or account_group not in entitlements.get("keychain-access-groups", [])):
            raise ValueError("Prior signed app has no verified compatible Telegram account access group")
        # CODE_SIGNING_ALLOWED=NO can expand AppIdentifierPrefix to empty.
        # The generated package must retain the actual existing Keychain group.
        info["TelegramDatabaseAccessGroup"] = account_group
    configured_group = info.get("TelegramDatabaseAccessGroup")
    if configured_group and (configured_group == "*" or "$(" in configured_group):
        raise ValueError("Unsigned candidate needs --preserve-account-from to retain Telegram Keychain access")
    build_id = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    info["CFBundleVersion"] = info["PCGDiagnosticBuildID"] = build_id
    info_relative = str((out / "Info.plist").relative_to(ROOT))
    for key in configs:
        objects[key]["buildSettings"]["INFOPLIST_FILE"] = info_relative
    new_project = plistlib.dumps(data, sort_keys=False)
    report = dict(previous)
    if args.metal_handle_limit:report["nativeMetalHandleLimit"]=args.metal_handle_limit
    if args.reservation_limit:report["nativeReservationLimit"]=args.reservation_limit
    if args.native_memory_profile:
        report["nativePrivateMemoryLimitBytes"]=3221225472
        report["nativeAggregateMappingLimitBytes"]=4294967296
    # Prior adapter receipts do not validate changed selection/transfer code.
    historical = {k: report.pop(k) for k in tuple(report)
                  if k.startswith(("cpuDifferential", "combinedCPUChecks", "extendedSignedBlock"))}
    report.update(scope="Prepared compilation-only native-register candidate; uninstalled and unqualified",
                  buildID=build_id, generatedProjectSHA256=hashlib.sha256(new_project).hexdigest(),
                  extendedSignedBlocks=True, extendedSignedBlockCount=compiler["compiledBlocks"],
                  extendedSignedBlockSource=source_relative,
                  extendedSignedBlockSourceSHA256=sha(source),
                  extendedSignedBlockBuildReceiptSHA256=sha(args.compiler_build),
                  previousConfigurationSHA256=sha(args.previous),
                  previousAdapterEvidenceHistorical=historical,
                  selectiveNativeRegisterTransfer=True,
                  semanticValidationRun=semantic is not None, benchmarkRun=False, appInstalled=False, phoneUsed=False,
                  physicalCandidateTested=False, gameplayQualified=False, fpsQualified=False,
                  wholeGameSpeedupQualified=False)
    if account_group:
        report["telegramDatabaseAccessGroup"] = account_group
        report["telegramAccountReferenceInfoSHA256"] = sha(args.preserve_account_from / "Info.plist")
    if semantic:
        report["extendedSignedBlockSemanticProof"] = {
            "scope": "Host authored-state differential; not all game paths, device performance or gameplay",
            "receipt": str(args.semantic_checks.resolve().relative_to(ROOT)),
            "receiptSHA256": sha(args.semantic_checks),
            "cases": semantic["cases"], "blocks": semantic["blocks"],
            "blocksWithFullExecution": semantic["blocksWithFullExecution"],
            "blocksWithPartialExecution": semantic["blocksWithPartialExecution"],
            "liveNativeTrials": semantic["liveNativeTrials"]}
    out.mkdir(parents=True)
    (out / "previous-project.pbxproj").write_bytes(old_project)
    (out / "Info.plist").write_bytes(plistlib.dumps(info))
    (out / "configuration.json").write_text(json.dumps(report, indent=2) + "\n")
    project.write_bytes(new_project)
    print(json.dumps({k: report[k] for k in ("buildID", "extendedSignedBlockCount", "appInstalled", "fpsQualified")}))


if __name__ == "__main__":
    main()
