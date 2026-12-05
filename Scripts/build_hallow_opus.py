#!/usr/bin/env python3
"""Build checksum-verified Opus for one Apple target using the exclusive jobs2 lane."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import build_hallow_gamestream as core

ROOT=Path(__file__).resolve().parents[1]
LOCK=ROOT/"CloudGaming/gameStream/opus-source-lock.json"


def fingerprint(archive,source,lock):
    if core.sha(archive)!=lock["archiveSHA256"]: raise RuntimeError("Opus archive checksum mismatch")
    result={}
    with tarfile.open(archive) as tar:
        for member in tar.getmembers():
            path=Path(member.name)
            if path.is_absolute() or ".." in path.parts or path.parts[0]!="opus-"+lock["version"] or not (member.isfile() or member.isdir()):
                raise RuntimeError("Unexpected source archive member")
            if not member.isfile(): continue
            name=str(Path(*path.parts[1:])); digest=hashlib.sha256()
            with tar.extractfile(member) as stream:
                for chunk in iter(lambda:stream.read(1048576),b""):digest.update(chunk)
            expected=digest.hexdigest()
            if core.sha(source/name)!=expected: raise RuntimeError("Modified Opus source: "+name)
            result[name]=expected
    actual={str(p.relative_to(source)) for p in source.rglob("*") if p.is_file()}
    if actual!=set(result): raise RuntimeError("Unexpected files in Opus source tree")
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--platform",choices=["macos","ios"],required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    processes=core.output(["ps","-Ao","comm"]).splitlines()
    if any(Path(v.strip()).name in {"xcodebuild","swift-driver","swift-frontend","clang","cmake","make","ld"} for v in processes):raise SystemExit("Build lane occupied")
    lock=json.loads(LOCK.read_text());archive=ROOT/"ThirdParty/downloads"/("opus-"+lock["version"]+".tar.gz");source=archive.parent/("opus-"+lock["version"])
    inputs=fingerprint(archive,source,lock);own={str(path.relative_to(ROOT)):core.sha(path) for path in [LOCK,Path(__file__).resolve(),ROOT/"Scripts/build_hallow_gamestream.py"]}
    folder=a.output.resolve();folder.mkdir(parents=True,exist_ok=False)
    report={"status":"INCOMPLETE","platform":a.platform,"opus":lock,"sourceSHA256":inputs,"hallowSourceSHA256":own,"jobs":2,"phoneUsed":False,"commands":[]}
    with (ROOT/"Reports/local/wine-pipeline.log").open("a") as log:log.write("\nHALLOW OPUS "+datetime.now(timezone.utc).isoformat()+" Sole jobs2 "+a.platform+" "+folder.name+"\n")
    def run(command,name):
        report["commands"].append(command)
        with (folder/name).open("w") as log:subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
    flags=["-DCMAKE_BUILD_TYPE=Release","-DBUILD_SHARED_LIBS=OFF","-DOPUS_BUILD_SHARED_LIBRARY=OFF","-DOPUS_BUILD_TESTING=OFF","-DOPUS_BUILD_PROGRAMS=OFF","-DOPUS_HARDENING=ON","-DOPUS_DEEP_PLC=OFF","-DOPUS_DRED=OFF","-DOPUS_OSCE=OFF"]
    if a.platform=="ios":flags += ["-DCMAKE_SYSTEM_NAME=iOS","-DCMAKE_OSX_SYSROOT=iphoneos","-DCMAKE_OSX_ARCHITECTURES=arm64","-DCMAKE_SYSTEM_PROCESSOR=arm64","-DCMAKE_OSX_DEPLOYMENT_TARGET=17.0","-DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY"]
    else:flags += ["-DCMAKE_OSX_DEPLOYMENT_TARGET=13.0"]
    try:
        cmake=str(ROOT/".venv/bin/cmake");build=folder/"build"
        run([cmake,"-S",str(source),"-B",str(build),*flags],"configure.log")
        run([cmake,"--build",str(build),"--parallel","2"],"build.log")
        binary=build/"libopus.a";report["archiveSHA256"]=core.sha(binary)
        report["architecture"]=core.output(["xcrun","lipo","-info",str(binary)])
        if a.platform=="ios" and "arm64" not in report["architecture"]:raise RuntimeError("Wrong Opus architecture")
        symbols=core.output(["xcrun","nm","-g",str(binary)])
        if " T _opus_multistream_decode_float" not in symbols:raise RuntimeError("Missing multistream float decoder")
        if fingerprint(archive,source,lock)!=inputs or any(core.sha(ROOT/n)!=d for n,d in own.items()):raise RuntimeError("Opus build inputs changed")
        report["status"]="PASS"
    finally:(folder/"receipt.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({"status":report["status"],"platform":a.platform,"archive":str(binary),"archiveSHA256":report["archiveSHA256"]}))


if __name__=="__main__":main()
