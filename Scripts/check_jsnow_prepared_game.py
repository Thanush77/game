#!/usr/bin/env python3
"""Check original-game evidence, source seals and rejection of malformed PE metadata."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "jsnow/Compiler"))
from PreparePE import PE


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report",type=Path,required=True)
    args=parser.parse_args()
    directory=ROOT / "Reports/local/jsnow-m5-20261102"
    host=directory / "original-game-startup-v8"
    ios=directory / "original-game-ios-v1"
    host_receipt=json.loads((host / "receipt.json").read_text())
    ios_receipt=json.loads((ios / "receipt.json").read_text())
    automatic=json.loads((directory / "game-device-auto-v1.json").read_text())
    manual=json.loads((directory / "game-device-touch-v1.json").read_text())
    regression=json.loads((directory / "game-runtime-regression-v1/receipt.json").read_text())
    launch=json.loads((directory / "game-device-launch.json").read_text())
    manifest=json.loads((host / "prepared/manifest.json").read_text())
    app=Path(ios_receipt["app"])
    for record in (host_receipt,ios_receipt,manifest,regression):
        for name,digest in record["sourceSHA256"].items():
            if sha(ROOT / name)!=digest:
                raise ValueError("Changed source: " + name)
    if sha(host / "receipt.json")!=ios_receipt["hostProofSHA256"] or sha(host / "prepared/PreparedProgram.c")!=manifest["generatedSourceSHA256"]:
        raise ValueError("Prepared source/receipt changed")
    if sha(app / "HaloPlay")!=ios_receipt["executableSHA256"] or sha(app / "tetris.exe")!=host_receipt["gameSHA256"]:
        raise ValueError("Signed executable/game changed")
    subprocess.run(["codesign","--verify","--deep","--strict",app],check=True,capture_output=True)
    if automatic["build"]!=ios_receipt["buildID"] or manual["build"]!=automatic["build"] or automatic["processID"]!=launch["result"]["process"]["processIdentifier"] or manual["processID"]!=automatic["processID"]:
        raise ValueError("Phone evidence does not match installed/started build")
    for result in (automatic,manual):
        if not result["passed"] or result["runtimeStatus"] or not result["windowsExited"] or result["windowsExitCode"] or result["interpreterInstructions"] or result["debuggerBefore"] or result["debuggerAfter"] or result["inputSHA256"]!=host_receipt["gameSHA256"]:
            raise ValueError("Original game did not complete successfully")
    if not automatic["automatedInputs"] or manual["automatedInputs"] or automatic["boardHashes"]!=host_receipt["result"]["boardHashes"]:
        raise ValueError("Automatic phone board does not match actual host board")
    if automatic["nativeInstructions"]!=host_receipt["result"]["nativeInstructions"] or automatic["apiCalls"]!=host_receipt["result"]["apiCalls"]:
        raise ValueError("Native execution paths differ")
    if regression["status"]!="PASS_HOST_PREPARED_WINDOWS_HELLO_AND_ARM64_BUILD" or not all(case["passed"] for case in regression["cases"]):
        raise ValueError("Runtime regression failed")
    before=json.loads((directory / "game-diagnostic-documents-before.json").read_text())["result"]["files"]
    after=json.loads((directory / "game-diagnostic-documents-after.json").read_text())["result"]["files"]
    original_paths={item["name"] for item in before}
    current_paths={item["name"] for item in after}
    if original_paths-current_paths:
        raise ValueError("Original diagnostic document paths missing")
    raw=(app / "tetris.exe").read_bytes();pe=PE(raw,backend_imports=True)
    header=struct.unpack_from("<I",raw,0x3c)[0];optional=header+24
    optional_size=struct.unpack_from("<H",raw,header+20)[0]
    sections=struct.unpack_from("<H",raw,header+6)[0]

    def disk(rva):
        for index in range(sections):
            position=optional+optional_size+index*40
            virtual,address,size,offset=struct.unpack_from("<IIII",raw,position+8)
            if address<=rva<address+size:
                return offset+rva-address
        raise ValueError("Mutation outside original file data")

    tls=disk(pe.directories[9][0]);callbacks=struct.unpack_from("<Q",raw,tls+24)[0]-pe.base
    lookup=struct.unpack_from("<I",pe.image,pe.directories[1][0])[0]
    mutations=[
        ("section-count-over-limit",header+6,"<H",97),
        ("tls-directory-truncated",optional+112+9*8+4,"<I",39),
        ("tls-template-reversed",tls+8,"<Q",pe.base),
        ("tls-zero-fill-over-limit",tls+32,"<I",65537),
        ("tls-reserved-flags",tls+36,"<I",1),
        ("tls-index-readonly",tls+16,"<Q",pe.base+0x5000),
        ("tls-callback-nonexecutable",disk(callbacks),"<Q",pe.base+0x4000),
        ("tls-callback-array-outside-image",tls+24,"<Q",pe.base+len(pe.image)),
        ("ordinal-import",disk(lookup),"<Q",1<<63),
        ("import-slot-executable",disk(pe.directories[1][0])+16,"<I",pe.entry),
    ]
    unwind_start,unwind_size=pe.directories[3]
    for position in range(unwind_start,unwind_start+unwind_size,12):
        unwind=struct.unpack_from("<III",pe.image,position)[2]
        flags=pe.image[unwind]>>3
        if flags:
            handler=unwind+((4+pe.image[unwind+2]*2+3)&~3)
            mutations.append(("unwind-handler-nonexecutable",disk(handler),"<I",0x5000))
            mutations.append(("unwind-chained-outside-subset",disk(unwind),"<B",33))
            break
    reloc_start,reloc_size=pe.directories[5]
    for position in range(reloc_start,reloc_start+reloc_size):
        if position+12>reloc_start+reloc_size:
            break
        page,extent=struct.unpack_from("<II",pe.image,position)
        if position==reloc_start and extent>=12:
            entry=struct.unpack_from("<H",pe.image,position+8)[0]
            mutations.append(("relocation-overlap",disk(position+10),"<H",entry))
            break
    rejections=[]
    for name,offset,format,value in mutations:
        changed=bytearray(raw);struct.pack_into(format,changed,offset,value)
        try:
            PE(changed,backend_imports=True)
        except ValueError as error:
            rejections.append({"name":name,"rejected":True,"reason":str(error)})
        else:
            raise ValueError("Malformed metadata admitted: " + name)
    artifacts=[host / "receipt.json",host / "prepared/manifest.json",ios / "receipt.json",
        directory / "game-device-auto-v1.json",directory / "game-device-touch-v1.json",
        directory / "game-device-install.json",directory / "game-device-launch.json",
        directory / "game-diagnostic-documents-before.json",directory / "game-diagnostic-documents-after.json",
        directory / "game-runtime-regression-v1/receipt.json",Path(__file__).resolve()]
    artifacts.extend(sorted((host / "frames").glob("*.rgba")))
    artifacts.extend(sorted((host / "frames").glob("*.png")))
    receipt={"status":"ORIGINAL_WINDOWS_TETRIS_PREPARED_NATIVE_IPHONE_PLAY_CONFIRMED",
        "checkedUTC":datetime.now(timezone.utc).isoformat(),"build":automatic["build"],"processID":automatic["processID"],
        "originalGameSHA256":host_receipt["gameSHA256"],"preparedInstructionCount":manifest["reachableInstructions"],
        "automaticInput":{"nativeInstructions":automatic["nativeInstructions"],"apiCalls":automatic["apiCalls"],
            "frames":automatic["frames"],"allBoardHashesMatchHost":True,"elapsedSeconds":automatic["elapsedSeconds"]},
        "manualInput":{"nativeInstructions":manual["nativeInstructions"],"apiCalls":manual["apiCalls"],"frames":manual["frames"],
            "elapsedSeconds":manual["elapsedSeconds"],"creatorConfirmedMovementRotationDropsAndExit":True},
        "runtimeRegressionCases":len(regression["cases"]),"runtimeRegressionChecks":sum(case["checks"] for case in regression["cases"]),
        "malformedMetadataRejections":rejections,"originalDocumentPathsRetained":len(original_paths),"documentPathsAfter":len(current_paths),
        "inputUnmodified":True,"interpreterLinked":False,"runtimeCodeGeneration":False,"debuggerAttached":False,
        "graphicsAPI":"GDI; intermediate Windows game, not DX9/DX11 indie completion",
        "mainHALLOWModified":False,"telegramOperation":False,"gameplayDemonstratedForThisGame":True,
        "AAAQualified":False,"fpsQualified":False,"longSessionThermalsQualified":False,
        "limits":["Six automated frames were computed rapidly; UIKit may coalesce them. This is not a display FPS measurement.",
            "Creator confirms a separate manual session; eleven rendered frames over about4.5seconds.",
            "Bounded Win32/GDI and CPU subset; general exceptions, DLL loading and complete CRT/TLS termination remain unfinished.",
            "Upload preparation, signed-code delivery, main-app Play/save hooks and real DirectX/AAA targets remain unfinished."],
        "artifactSHA256":{str(path.relative_to(ROOT)):sha(path) for path in artifacts}}
    output=args.report.resolve();output.relative_to(directory)
    if output.exists():
        raise ValueError("Fresh final receipt path required")
    output.write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps({key:receipt[key] for key in ("status","build","processID","runtimeRegressionChecks","originalDocumentPathsRetained")}))


if __name__=="__main__":
    main()
