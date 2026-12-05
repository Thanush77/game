#!/usr/bin/env python3
"""Observe the real Windows DirectX game's prepared native startup; unsupported calls remain stops."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import os
import signal

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "jsnow/Compiler"))
from PreparePE import prepare


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-build",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--reuse-program-object",type=Path)
    args=parser.parse_args()
    for name in subprocess.check_output(["ps","-Ao","comm="],text=True).splitlines():
        if Path(name.strip()).name in {"xcodebuild","clang","clang++","swiftc","swift-frontend","make","cmake","ld"}:
            raise ValueError("Build lane occupied")
    game_build=args.game_build.resolve();game_receipt=json.loads((game_build / "receipt.json").read_text())
    game=Path(game_receipt["executable"])
    if game_receipt["status"]!="ORIGINAL_GAME_WINDOWS_PE_BUILT" or sha(game)!=game_receipt["executableSHA256"]:
        raise ValueError("Sealed real Windows game required")
    output=args.output.resolve();output.relative_to(ROOT / "Reports/local");output.mkdir(parents=True,exist_ok=False)
    sources=[ROOT / name for name in ["jsnow/Compiler/PreparePE.py","jsnow/Compiler/PEMetadata.py","jsnow/Compiler/PartitionPrepared.py","jsnow/Compiler/PreparedUnits.py","jsnow/Compiler/PrepareInstructions.py",
        "jsnow/Compiler/PrepareVectorInstructions.py","jsnow/Compiler/PrepareFloatingInstructions.py","jsnow/Windows/PreparedFloatingPoint.h","jsnow/Compiler/CompileBlocks.py","jsnow/Compiler/DecodeBlocks.c",
        "jsnow/Windows/PreparedPE.c","jsnow/Windows/PreparedPE.h", "jsnow/Windows/PreparedTargetMembership.h", "jsnow/Windows/PreparedImageLifecycle.inc", "jsnow/Windows/PreparedImageNamespace.inc", "jsnow/Windows/PreparedSimpleCallbacks.inc", "jsnow/Windows/PreparedBoolEnumeration.inc","jsnow/Windows/PreparedAddressSpace.h","jsnow/Windows/PreparedCallbacks.h",
        "jsnow/Windows/PreparedWin32.c","jsnow/Windows/PreparedWin32.h","jsnow/Windows/PreparedGDI.c","jsnow/Windows/PreparedGDI.h",
        "jsnow/Windows/PreparedText.m","jsnow/Windows/PreparedBackendRouter.c","jsnow/Windows/PreparedBackendRouter.h",
        "Tests/PreparedDirectXStartup.c","Scripts/build_jsnow_directx_startup.py"]]
    receipt={"status":"INCOMPLETE","startedUTC":datetime.now(timezone.utc).isoformat(),"gameSHA256":sha(game),
        "sourceSHA256":{str(path.relative_to(ROOT)):sha(path) for path in sources},"commands":[],
        "gameplayQualified":False,"fpsQualified":False,"phoneUsed":False}
    lane=ROOT / "Reports/local/wine-pipeline.log"
    with lane.open("a") as log:log.write("\nJSNOW DIRECTX STARTUP " + receipt["startedUTC"] + " sole sequential native build; " + output.name + "\n")

    def run(command,name):
        command=list(map(str,command));receipt["commands"].append(command)
        process=subprocess.Popen(command,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
        try:
            stdout,stderr=process.communicate(timeout=600)
        except BaseException:
            if process.poll() is None:
                os.killpg(process.pid,signal.SIGTERM)
                try:stdout,stderr=process.communicate(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid,signal.SIGKILL);stdout,stderr=process.communicate()
            else:stdout,stderr=process.communicate()
            (output / (name+".stdout.log")).write_text(stdout);(output / (name+".stderr.log")).write_text(stderr)
            raise
        (output / (name+".stdout.log")).write_text(stdout);(output / (name+".stderr.log")).write_text(stderr)
        if process.returncode:raise subprocess.CalledProcessError(process.returncode,command,stdout,stderr)
        return stdout

    try:
        blink=ROOT / "ThirdParty/downloads/blink-interpreter";decoder=output / "decode-pe"
        run(["xcrun","clang","-std=c11","-O2","-Wall","-Wextra","-Werror","-iquote",blink,
            ROOT / "jsnow/Compiler/DecodeBlocks.c",blink / "o/opt/blink/blink.a","-pthread","-lm","-o",decoder],"decoder")
        manifest=prepare(game,decoder,output / "prepared",backend_imports=True,partial=True,maximum_instructions=65536)
        binary=output / "directx-startup"
        flags=["-target","x86_64-apple-macos14.8","-std=c11","-O0","-gline-tables-only","-Wall","-Wextra","-Werror",
               "-fsanitize=address,undefined","-fno-omit-frame-pointer","-I",str(ROOT / "jsnow/Windows")]
        compiler=run(["xcrun","clang","--version"],"compiler-version")
        key={"generatedSHA256":sha(output / "prepared/PreparedProgram.c"),"headerSHA256":sha(ROOT / "jsnow/Windows/PreparedPE.h"),"floatingHeaderSHA256":sha(ROOT / "jsnow/Windows/PreparedFloatingPoint.h"),
             "compiler":compiler,"flags":flags,"translationUnits":manifest["translationUnits"]}
        cached={};cached_sources={}
        if args.reuse_program_object:
            descriptor=json.loads(args.reuse_program_object.read_text())
            if any(descriptor["key"].get(field)!=key[field] for field in ("headerSHA256","floatingHeaderSHA256","compiler","flags")):
                raise ValueError("Cached native objects have a different compiler/header/flags")
            cached_sources=descriptor["key"]["translationUnits"] or {"PreparedProgram.c":descriptor["key"]["generatedSHA256"]}
            for item in descriptor["objects"]:
                name=Path(item["path"]).stem+".c"
                if name in cached:raise ValueError("Aliased cached native unit")
                cached[name]=item
        current_sources=manifest["translationUnits"] or {"PreparedProgram.c":key["generatedSHA256"]}
        program_objects=[];reused=0
        for name,digest in current_sources.items():
            unit=output / "prepared" / name;program_object=output / (unit.stem+".o")
            if name in cached and cached_sources.get(name)==digest:
                item=cached[name];program_object=Path(item["path"])
                if sha(program_object)!=item["sha256"]:raise ValueError("Cached native object bytes changed")
                reused+=1
            else:
                run(["xcrun","clang",*flags,"-c",unit,"-o",program_object],unit.stem+"-build")
            program_objects.append(program_object)
        receipt.update(reusedNativeUnits=reused,compiledNativeUnits=len(program_objects)-reused)
        descriptor={"key":key,"objects":[{"path":str(path),"sha256":sha(path)} for path in program_objects]}
        (output / "prepared-program-object.json").write_text(json.dumps(descriptor,indent=2)+"\n")
        run(["xcrun","clang",*flags,*program_objects,
             ROOT / "jsnow/Windows/PreparedPE.c",ROOT / "jsnow/Windows/PreparedWin32.c",ROOT / "jsnow/Windows/PreparedGDI.c",
             ROOT / "jsnow/Windows/PreparedBackendRouter.c",ROOT / "jsnow/Windows/PreparedText.m",ROOT / "Tests/PreparedDirectXStartup.c",
             "-framework","CoreGraphics","-framework","CoreText","-framework","CoreFoundation","-pthread","-o",binary],"native-build")
        result=json.loads(run([binary],"native-run"))
        receipt.update(status="REAL_DIRECTX_GAME_NATIVE_STARTUP_OBSERVED",result=result,
            preparedInstructions=manifest["reachableInstructions"],unsupportedInstructions=manifest["unsupportedInstructions"])
        if any(sha(path)!=receipt["sourceSHA256"][str(path.relative_to(ROOT))] for path in sources) or sha(game)!=receipt["gameSHA256"]:
            raise ValueError("Inputs changed during startup observation")
    except BaseException as error:
        receipt["failure"]=type(error).__name__+": "+str(error)
        raise
    finally:
        receipt["completedUTC"]=datetime.now(timezone.utc).isoformat()
        (output / "receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
        with lane.open("a") as log:log.write("JSNOW DIRECTX STARTUP DONE " + receipt["status"] + " lane released\n")
    print(json.dumps({key:receipt[key] for key in ("status","result","preparedInstructions")}))


if __name__=="__main__":
    main()
