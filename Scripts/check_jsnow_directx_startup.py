#!/usr/bin/env python3
"""Seal the real DirectX game's native startup, without qualifying gameplay."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--startup",type=Path,required=True)
parser.add_argument("--regression",type=Path,required=True)
parser.add_argument("--backends",type=Path,required=True)
parser.add_argument("--tetris",type=Path,required=True)
parser.add_argument("--metadata",type=Path,required=True)
parser.add_argument("--output",type=Path,required=True)
args=parser.parse_args()
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_text())
def require(condition,message):
    if not condition:raise ValueError(message)
paths={key:getattr(args,key).resolve() for key in ("startup","regression","backends","tetris")}
receipts={key:read(path / "receipt.json") for key,path in paths.items()}
artifacts={str(path / "receipt.json"):sha(path / "receipt.json") for path in paths.values()}
for receipt in receipts.values():
    for name,digest in receipt["sourceSHA256"].items():require(sha(ROOT / name)==digest,"Source changed: "+name)
startup=receipts["startup"];result=startup["result"]
require(startup["status"]=="REAL_DIRECTX_GAME_NATIVE_STARTUP_OBSERVED","Startup not observed")
require(result["status"]==9 and result["missingLibrary"]=="d3d11.dll" and result["missingFunction"]=="D3D11CreateDeviceAndSwapChain" and
        result["tlsCallbacksCompleted"]==2 and result["nativeInstructions"] and not result["interpreterInstructions"] and not result["exited"],"Wrong real-game startup boundary")
manifest=read(paths["startup"] / "prepared/manifest.json")
require(manifest["inputSHA256"]==startup["gameSHA256"] and not manifest["interpreterFallbackAvailable"] and not manifest["runtimeCodeGeneration"],"Game/preparation binding changed")
require(sha(paths["startup"] / "prepared/PreparedProgram.c")==manifest["generatedSourceSHA256"],"Generated source changed")
objects=read(paths["startup"] / "prepared-program-object.json")
require(objects["key"]["translationUnits"]==manifest["translationUnits"] and objects["key"]["generatedSHA256"]==manifest["generatedSourceSHA256"],"Object/source binding changed")
require(objects["key"]["headerSHA256"]==sha(ROOT / "jsnow/Windows/PreparedPE.h"),"Native ABI changed")
for name,digest in manifest["translationUnits"].items():require(sha(paths["startup"] / "prepared" / name)==digest,"Native unit changed")
for obj in objects["objects"]:require(sha(Path(obj["path"]))==obj["sha256"],"Native object changed")
require(read(paths["startup"] / "native-run.stdout.log")==result,"Raw native startup differs")
regression=receipts["regression"]
require(regression["status"]=="PASS_HOST_PREPARED_WINDOWS_HELLO_AND_ARM64_BUILD" and len(regression["cases"])==17,"CPU regression incomplete")
for case in regression["cases"]:
    require(case["passed"] and sha(paths["regression"] / case["arm64Archive"])==case["arm64ArchiveSHA256"],"Native/ARM64 regression changed")
backend=receipts["backends"]
require(backend["status"]=="PASS_PREPARED_BACKEND_OWNERSHIP_AND_WIN32_SERVICES" and backend["router"]["passed"],"Backend checks incomplete")
require(len(backend["cases"])==3 and backend["cases"][0]["status"]==0 and backend["cases"][0]["exitCode"]==0,"Win32 service checks incomplete")
tetris=receipts["tetris"]
phone=ROOT / "Reports/local/jsnow-m5-20261102/game-device-auto-v2.json"
require(tetris["status"]=="ORIGINAL_GAME_NATIVE_STARTUP_OBSERVED" and tetris["result"]["boardHashes"]==read(phone)["boardHashes"],"Existing game output changed")
metadata=read(args.metadata)
require(metadata["passed"] and metadata["currentManifestSHA256"]==sha(paths["startup"] / "prepared/manifest.json"),"Metadata checks do not bind current game")
checkout=ROOT / "ThirdParty/downloads/jsnow-m5-directx-pong"
require(subprocess.check_output(["git","-C",checkout,"rev-parse","HEAD"],text=True).strip()=="4119c92dd971ba63dfb4035e1db34f3c25515c78","Upstream game revision changed")
require(not subprocess.check_output(["git","-C",checkout,"status","--porcelain"],text=True).strip(),"Original game checkout changed")
for path in (args.metadata,phone,paths["startup"] / "prepared/manifest.json",paths["startup"] / "directx-startup"):
    artifacts[str(path)]=sha(path)
output=args.output.resolve();output.relative_to(ROOT / "Reports/local")
require(not output.exists(),"Fresh evidence output required")
record={"status":"REAL_DIRECTX_GAME_REACHES_GRAPHICS_INITIALIZATION","checkedUTC":datetime.now(timezone.utc).isoformat(),
    "gameSHA256":startup["gameSHA256"],"preparedInstructions":manifest["reachableInstructions"],"nativeStartup":result,
    "runtimeRegressionCases":len(regression["cases"]),"runtimeRegressionChecks":sum(c["checks"] for c in regression["cases"]),
    "metadataChecks":len(metadata["checks"]),"win32Services":backend["cases"][0],"existingTetrisBoardsMatchPreviousPhone":True,
    "nativeDispatchGroups":manifest["nativeDispatchGroups"],"reusedNativeUnits":startup["reusedNativeUnits"],"compiledNativeUnits":startup["compiledNativeUnits"],
    "phoneUsedThisStep":False,"gameplayQualified":False,"fpsQualified":False,"longSessionHeatQualified":False,"uploadIntegrated":False,
    "artifactSHA256":artifacts}
output.write_text(json.dumps(record,indent=2)+"\n")
print(json.dumps({key:record[key] for key in ("status","preparedInstructions","runtimeRegressionCases","runtimeRegressionChecks","metadataChecks")}))
