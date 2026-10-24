#!/usr/bin/env python3
"""Derive an exact GTA worker target from existing Telegram metadata and the user's ZIP."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

ROOT=Path(__file__).resolve().parents[1]
PREFIX="GTA V LITE V13.2 OptiJuegos/gta_data/"


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,required=True);p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--live-library-receipt",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();output=a.output.resolve();output.mkdir(parents=True,exist_ok=False)
    manifest=json.loads(a.manifest.read_text());live=json.loads(a.live_library_receipt.read_text())
    if manifest["game"]!="GTA5" or live["status"]!="PASS" or live["files"]!=len(manifest["files"]): raise RuntimeError("Live GTA library mismatch")
    requested={x["path"]:x["size"] for x in manifest["files"]}
    if len(requested)!=len(manifest["files"]) or len({n.casefold() for n in requested})!=len(requested): raise RuntimeError("Duplicate game paths")
    with zipfile.ZipFile(a.archive) as archive:
        entries={i.filename[len(PREFIX):]:i for i in archive.infolist() if i.filename.startswith(PREFIX) and not i.is_dir()}
        for name,size in requested.items():
            if name not in entries or entries[name].file_size!=size: raise RuntimeError("Game file layout mismatch: "+name)
        excluded=[n for n in entries if n not in requested]
        if any(not n.startswith("bonus/") for n in excluded): raise RuntimeError("Non-bonus game entries absent from Telegram manifest")
        executables={}
        for name in ["GTA5.exe","PlayGTAV.exe"]:
            entry=entries[name]
            if not 0<entry.file_size<=64*1024*1024: raise RuntimeError("Executable inspection bound")
            data=archive.read(entry) # Whole selected entry, including actual ZIP CRC check.
            sample=next(s for s in live["headerSamples"] if s["file"]==name)
            if hashlib.sha256(data[:4096]).hexdigest()!=sample["sampleSHA256"]: raise RuntimeError("Current Telegram header differs: "+name)
            executables[name]={"size":len(data),"sha256":hashlib.sha256(data).hexdigest(),"zipCRCVerified":True}
    inspector=ROOT/".build/debug/runtime-tool";cached=ROOT/"Reports/local/gta-readiness/GTA5.exe"
    if hashlib.sha256(cached.read_bytes()).hexdigest()!=executables["GTA5.exe"]["sha256"]: raise RuntimeError("Cached GTA exe changed")
    pe=json.loads(subprocess.check_output([str(inspector),"inspect",str(cached)],text=True,timeout=20))
    libraries=sorted({x["library"].lower() for x in pe["imports"]})
    target={"schema":"hallow.gta-worker-target/1","game":"GTA5","edition":"Legacy","observedBuild":"1.0.2845.0",
            "launchExecutable":"PlayGTAV.exe","gameExecutable":"GTA5.exe","architecture":pe["architecture"],
            "executableIntegrity":executables,"files":[{"path":n,"size":requested[n]} for n in sorted(requested)],
            "gameWorkingBytes":sum(requested.values()),"importedLibraries":libraries,"importedSymbols":len(pe["imports"]),
            "integrityScope":"Whole SHA256/ZIP CRC for two EXEs; game assets have layout/size checks only. No full-game integrity/authenticity claim.",
            "storagePlacement":"Telegram source packages; prepared working installation and saves on authorized worker only",
            "phoneRole":"Video/audio receive and controls; no game execution or installation",
            "acceptance":{"minimumGamePresentationFPSExclusive":60,"minimumCaptureSeconds":30,
                          "requiresActualGameplayAndInput":True,"processOrWindowAloneIsNotGameplay":True}}
    encoded=(json.dumps(target,indent=2)+"\n").encode();(output/"GTA-LEGACY-2845.target.json").write_bytes(encoded)
    receipt={"status":"EXACT_GTA_TARGET_PREPARED_LAUNCH_NOT_EXECUTED","atUTC":datetime.now(timezone.utc).isoformat(),
             "targetSHA256":hashlib.sha256(encoded).hexdigest(),"telegramFiles":len(requested),"telegramBytes":sum(requested.values()),
             "currentTelegramHeadersMatchZip":True,"excludedArchiveEntries":len(excluded),
             "excludedArchiveScope":"All639excluded entries are under bonus; none are game-root runtime files",
             "executables":executables,"runtimeImports":libraries,"actualGameLaunchAttempted":False,"gtaGameplay":False,
             "sourceSHA256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
             "host":{"platform":"Intel development Mac","windowsRuntimeOnPATH":bool(shutil.which("wine64") or shutil.which("wine")),
                     "freeWorkingBytes":shutil.disk_usage(ROOT).free},
             "limits":["Fresh physical phone check resolves202Telegram parts; bounded4KiB executable header reads only",
                       "No full game extraction/download or execution on iPhone", "No approved Cocoon GPU/CPU allocation available"]}
    (output/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps({"status":receipt["status"],"targetSHA256":receipt["targetSHA256"],"files":len(requested),"workingBytes":target["gameWorkingBytes"]}))


if __name__=="__main__": main()
