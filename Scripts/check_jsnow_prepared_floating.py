#!/usr/bin/env python3
"""Compare native SSE helpers to physical x86, then validate prepared PE emission."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "jsnow/Compiler"))
from PreparePE import prepare
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output",type=Path,required=True)
parser.add_argument("--decoder",type=Path,required=True)
parser.add_argument("--prepare-game-output",type=Path)
args=parser.parse_args()
for process in subprocess.check_output(["ps","-Ao","comm="],text=True).splitlines():
    if Path(process.strip()).name in {"clang","clang++","xcodebuild","make","cmake","swiftc","swift-frontend","ld"}:raise ValueError("Build lane occupied")
output=args.output.resolve();output.relative_to(ROOT / "Reports/local");output.mkdir(parents=True,exist_ok=False)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
tracked=["jsnow/Windows/PreparedFloatingPoint.h","jsnow/Compiler/PrepareFloatingInstructions.py","jsnow/Compiler/PrepareInstructions.py","jsnow/Compiler/PreparePE.py",
    "Tests/PreparedFloatingPointChecks.c","Tests/Fixtures/JsnowPreparedFloating.S","Tests/PreparedPEChecks.c","Scripts/check_jsnow_prepared_floating.py"]
receipt={"status":"INCOMPLETE","commands":[],"sourceSHA256":{n:sha(ROOT / n) for n in tracked},"phoneUsed":False}
lane=ROOT / "Reports/local/wine-pipeline.log"
with lane.open("a") as f:f.write("\nJSNOW PREPARED SSE "+datetime.now(timezone.utc).isoformat()+" sole sequential lane "+output.name+"\n")
def run(command,name):
    command=list(map(str,command));receipt["commands"].append(command)
    result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=180)
    (output / (name+".log")).write_text(result.stdout+result.stderr);result.check_returncode();return result.stdout
try:
    flags=["xcrun","clang","-std=c11","-O1","-Wall","-Wextra","-Werror","-fsanitize=address,undefined","-I",ROOT / "jsnow/Windows"]
    run([*flags,ROOT / "Tests/PreparedFloatingPointChecks.c","-o",output / "reference"],"reference-build")
    receipt["physicalX86"]=json.loads(run([output / "reference"],"reference-run"))
    pe=output / "float.exe";cc=ROOT / "ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang"
    run([cc,"-nostdlib","-Wl,--entry,HelloMain","-Wl,--subsystem,console",ROOT / "Tests/Fixtures/JsnowPreparedFloating.S","-lkernel32","-o",pe],"windows")
    manifest=prepare(pe,args.decoder.resolve(),output / "prepared")
    run([*flags,output / "prepared/PreparedProgram.c",ROOT / "jsnow/Windows/PreparedPE.c",ROOT / "Tests/PreparedPEChecks.c","-o",output / "native"],"host-build")
    receipt["preparedPE"]=json.loads(run([output / "native",pe,"0",""],"host-run"))
    sdk=subprocess.check_output(["xcrun","--sdk","iphoneos","--show-sdk-path"],text=True).strip()
    run(["xcrun","clang","-target","arm64-apple-ios18.0","-isysroot",sdk,"-std=c11","-O1","-Wall","-Wextra","-Werror","-I",ROOT / "jsnow/Windows",
        "-c",output / "prepared/PreparedProgram.c","-o",output / "arm64.o"],"arm64")
    receipt.update(instructions=manifest["reachableInstructions"],arm64ObjectSHA256=sha(output / "arm64.o"))
    if args.prepare_game_output:
        destination=args.prepare_game_output.resolve();destination.relative_to(ROOT / "Reports/local")
        game=ROOT / "Reports/local/jsnow-m5-20261102/directx-pong-input-v3/pong.exe"
        game_manifest=prepare(game,args.decoder.resolve(),destination / "prepared",backend_imports=True,partial=True,maximum_instructions=65536)
        receipt.update(realGameManifestSHA256=sha(destination / "prepared/manifest.json"),realGameInstructions=game_manifest["reachableInstructions"],realGameUnsupportedInstructions=len(game_manifest["unsupportedInstructions"]))
    if any(sha(ROOT / n)!=d for n,d in receipt["sourceSHA256"].items()):raise ValueError("Source changed during check")
    receipt["status"]="PREPARED_SSE_FLOAT_REFERENCE_AND_EMISSION_PASS"
except BaseException as error:
    receipt["failure"]=str(error);raise
finally:
    (output / "receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    with lane.open("a") as f:f.write("JSNOW PREPARED SSE DONE "+receipt["status"]+" lane released\n")
print(json.dumps({k:v for k,v in receipt.items() if k not in ("commands","sourceSHA256")}))
