#!/usr/bin/env python3
"""Seal the checked-return update while retaining the creator-confirmed earlier play evidence."""
import hashlib
import json
from pathlib import Path
import subprocess
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1]
REPORTS=ROOT / "Reports/local/jsnow-m5-20261102"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def main():
    parent_path=REPORTS / "prepared-game-device-receipt.json"
    parent=read(parent_path)
    for name,digest in parent["artifactSHA256"].items():
        if sha(ROOT / name)!=digest:
            raise ValueError("Historical evidence changed: " + name)
    archived=REPORTS / "original-game-verified-sources-v1"
    for name,digest in read(archived / "source-sha256.json").items():
        if sha(archived / name)!=digest:
            raise ValueError("Historical source snapshot changed: " + name)
    host=REPORTS / "original-game-startup-v9"
    ios=REPORTS / "original-game-ios-v2"
    host_receipt=read(host / "receipt.json")
    ios_receipt=read(ios / "receipt.json")
    manifest=read(host / "prepared/manifest.json")
    regression=read(REPORTS / "game-runtime-regression-v2/receipt.json")
    device=read(REPORTS / "game-device-auto-v2.json")
    launch=read(REPORTS / "game-device-launch-v2.json")
    for record in (host_receipt,ios_receipt,manifest,regression):
        for name,digest in record["sourceSHA256"].items():
            if sha(ROOT / name)!=digest:
                raise ValueError("Current source changed: " + name)
    if sha(host / "receipt.json")!=ios_receipt["hostProofSHA256"] or sha(host / "prepared/PreparedProgram.c")!=manifest["generatedSourceSHA256"]:
        raise ValueError("Native preparation changed")
    app=Path(ios_receipt["app"])
    if sha(app / "HaloPlay")!=ios_receipt["executableSHA256"] or sha(app / "tetris.exe")!=host_receipt["gameSHA256"] or host_receipt["gameSHA256"]!=parent["originalGameSHA256"]:
        raise ValueError("Executable or original game changed")
    subprocess.run(["codesign","--verify","--deep","--strict",app],capture_output=True,check=True)
    if not device["passed"] or device["build"]!=ios_receipt["buildID"] or device["processID"]!=launch["result"]["process"]["processIdentifier"] or device["runtimeStatus"] or not device["windowsExited"] or device["windowsExitCode"] or device["interpreterInstructions"] or device["debuggerBefore"] or device["debuggerAfter"]:
        raise ValueError("Updated phone game failed")
    if device["boardHashes"]!=host_receipt["result"]["boardHashes"] or any(device[key]!=host_receipt["result"][key] for key in ("nativeInstructions","apiCalls","frames")):
        raise ValueError("Updated phone output differs from host")
    if device["boardHashes"]!=read(REPORTS / "game-device-auto-v1.json")["boardHashes"]:
        raise ValueError("Update changed original game behavior")
    if sha(ROOT / "jsnow/Tests/PreparedGameApp.swift")!=sha(archived / "jsnow/Tests/PreparedGameApp.swift"):
        raise ValueError("Manual-control application changed")
    negative=next(case for case in regression["cases"] if case["name"]=="invalid-tail-return-address")
    if not negative["passed"] or negative["expectedStatus"]!=4 or negative["apiCalls"] or not all(case["passed"] for case in regression["cases"]):
        raise ValueError("Invalid tail-return guard/regression failed")
    before=read(REPORTS / "game-diagnostic-documents-before.json")["result"]["files"]
    after=read(REPORTS / "game-diagnostic-documents-after-v2.json")["result"]["files"]
    original_paths={item["name"] for item in before};current_paths={item["name"] for item in after}
    if original_paths-current_paths:
        raise ValueError("Original diagnostic document paths missing")
    artifacts=[parent_path,archived / "source-sha256.json",host / "receipt.json",host / "prepared/manifest.json",
        ios / "receipt.json",REPORTS / "game-runtime-regression-v2/receipt.json",REPORTS / "game-device-auto-v2.json",
        REPORTS / "game-device-install-v2.json",REPORTS / "game-device-launch-v2.json",
        REPORTS / "game-diagnostic-documents-after-v2.json",Path(__file__).resolve()]
    receipt={"status":"ORIGINAL_WINDOWS_GAME_IPHONE_CONFIRMED_WITH_CHECKED_TAIL_RETURNS",
        "checkedUTC":datetime.now(timezone.utc).isoformat(),"build":device["build"],"processID":device["processID"],
        "originalGameSHA256":parent["originalGameSHA256"],"nativeInstructions":device["nativeInstructions"],
        "interpreterInstructions":device["interpreterInstructions"],"apiCalls":device["apiCalls"],"automaticFrames":device["frames"],
        "boardHashesMatchHostAndPreviousPhone":True,"runtimeRegressionCases":len(regression["cases"]),
        "runtimeRegressionChecks":sum(case["checks"] for case in regression["cases"]),
        "invalidTailReturnRejectedBeforeService":True,"unchangedPEValidatorRejectionsRetained":len(parent["malformedMetadataRejections"]),
        "manualPlayEvidence":{"receipt":"prepared-game-device-receipt.json","build":parent["build"],"processID":parent["processID"],
            "creatorConfirmed":True,"UIAndControlsSourceUnchanged":True,"updatedBuildManualRetestClaimed":False},
        "originalDocumentPathsRetained":len(original_paths),"documentPathsAfter":len(current_paths),
        "mainHALLOWModified":False,"telegramOperation":False,"AAAQualified":False,"fpsQualified":False,"longSessionThermalsQualified":False,
        "artifactSHA256":{str(path.relative_to(ROOT)):sha(path) for path in artifacts}}
    output=REPORTS / "prepared-game-update-device-receipt.json"
    if output.exists():
        raise ValueError("Fresh update receipt required")
    output.write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps({key:receipt[key] for key in ("status","build","processID","runtimeRegressionChecks")}))


if __name__=="__main__":
    main()
