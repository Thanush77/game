#!/usr/bin/env python3
"""Bind real-game phone output to its signed native product and preserved inputs."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
for name in ("build","raw","launch","graphics","before","after","output"):
    parser.add_argument("--"+name,type=Path,required=True)
args=parser.parse_args()
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require(ok,message):
    if not ok:raise ValueError(message)
folder=args.build.resolve();build=read(folder / "receipt.json");app=Path(build["app"])
require(build["status"]=="SIGNED_REAL_DIRECTX_GAME_NOT_INSTALLED","Unsigned/incomplete native product")
subprocess.run(["codesign","--verify","--deep","--strict",str(app)],check=True,capture_output=True)
require(sha(app / "HaloPlay")==build["executableSHA256"] and sha(folder / "libprepared-directx-game.a")==build["archiveSHA256"],"Native product changed")
require(sha(app / "pong.exe")==build["gameSHA256"] and sha(app / "preparation.json")==build["preparationSHA256"],"Game/preparation changed")
manifest=read(app / "preparation.json");require(manifest["inputSHA256"]==build["gameSHA256"],"Wrong prepared PE")
snapshot=folder / "owned-source-snapshot";snapshot_seals=read(snapshot / "sourceSHA256.json")
for n,d in build["sourceSHA256"].items():
    p=snapshot / n if n in snapshot_seals else ROOT / n
    require(sha(p)==d,"Source/compiler input changed: "+n)
objects=read(folder / "native-objects.json")
require(set(objects["units"])==set(manifest["translationUnits"]),"Missing native units")
for n,unit in objects["units"].items():
    require(unit["sourceSHA256"]==manifest["translationUnits"][n] and sha(Path(unit["path"]))==unit["objectSHA256"],"Native unit changed: "+n)
raw=read(args.raw);graphics=read(args.graphics);launch=read(args.launch)
require(raw["build"]==build["buildID"] and raw["inputSHA256"]==build["gameSHA256"],"Phone ran another product/game")
require(not raw["debuggerBefore"] and not raw["debuggerAfter"] and raw["nativeInstructions"]>0 and not raw["interpreterInstructions"] and not raw["runtimeCodeGeneration"],"Wrong execution path")
require(raw["processID"]==launch["result"]["process"]["processIdentifier"],"Phone output belongs to another process")
require(graphics["draws"]==raw["draws"] and graphics["presents"]==raw["presents"] and len(graphics["frames"])==raw["capturedFrames"],"GPU report mismatch")
hashes=[f["pixelSHA256"] for f in graphics["frames"]]
require(all(len(h)==64 and all(c in "0123456789abcdef" for c in h) for h in hashes) and len(set(hashes))==raw["uniqueGPUFrames"],"Pixel hash evidence mismatch")
before={f["name"] for f in read(args.before)["result"]["files"]};after={f["name"] for f in read(args.after)["result"]["files"]}
require(before<=after,"Diagnostic documents lost")
played=bool(raw["passed"] and not raw["runtimeStatus"] and raw["windowsExited"] and not raw["windowsExitCode"] and raw["presents"]>=16 and raw["uniqueGPUFrames"]>=8 and not raw["liveGraphicsHandles"] and not raw["graphicsError"])
require(not raw["fpsQualified"] and not raw["AAAQualified"] and not raw["longSessionHeatQualified"],"Unsupported qualification")
paths=[folder / "receipt.json",args.raw,args.graphics,args.launch,args.before,args.after,folder / "native-objects.json",snapshot / "sourceSHA256.json"]
report={"status":"REAL_DIRECTX_GAME_RENDER_INPUT_EXIT_ON_IPHONE" if played else "REAL_DIRECTX_GAME_NATIVE_PREFIX_OBSERVED_ON_IPHONE",
    "checkedUTC":datetime.now(timezone.utc).isoformat(),"gameSHA256":build["gameSHA256"],"phone":raw,"gpu":graphics,
    "originalDiagnosticDocumentPathsPreserved":len(before),"diagnosticDocumentPathsAfter":len(after),
    "sourceSnapshot":str(snapshot),"artifactSHA256":{str(p.resolve()):sha(p) for p in paths},"gameRenderInputExitDemonstrated":played,
    "creatorManualPlayConfirmed":False,"mainHALLOWChanged":False,"telegramOperation":False,"fpsQualified":False,"AAAQualified":False,"longSessionHeatQualified":False,"uploadIntegrated":False}
output=args.output.resolve();output.relative_to(ROOT / "Reports/local");require(not output.exists(),"Fresh receipt required")
output.write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps({k:report[k] for k in ("status","gameRenderInputExitDemonstrated","originalDiagnosticDocumentPathsPreserved")}))
