#!/usr/bin/env python3
"""Build the pinned original GPL DirectX Pong sources as an ordinary Windows AMD64 PE."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import shutil
import re

ROOT=Path(__file__).resolve().parents[1]
PIN="4119c92dd971ba63dfb4035e1db34f3c25515c78"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--portable-sources",action="store_true")
    args=parser.parse_args()
    for process in subprocess.check_output(["ps","-Ao","comm="],text=True).splitlines():
        if Path(process.strip()).name in {"xcodebuild","clang","clang++","swiftc","swift-frontend","make","cmake","ld"}:
            raise ValueError("Build lane occupied")
    source=ROOT / "ThirdParty/downloads/jsnow-m5-directx-pong"
    revision=subprocess.check_output(["git","-C",source,"rev-parse","HEAD"],text=True).strip()
    changed=subprocess.check_output(["git","-C",source,"status","--porcelain"],text=True).strip()
    if revision!=PIN or changed:
        raise ValueError("Unchanged pinned game sources required")
    output=args.output.resolve();output.relative_to(ROOT / "Reports/local")
    output.mkdir(parents=True,exist_ok=False)
    files=[p for p in sorted(source.rglob("*")) if p.is_file() and ".git" not in p.relative_to(source).parts]
    compiler=ROOT / "ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang++"
    receipt={"status":"INCOMPLETE","startedUTC":datetime.now(timezone.utc).isoformat(),"repository":"https://github.com/Trainraider/Pong",
        "revision":revision,"sourceSHA256":{str(p.relative_to(source)):sha(p) for p in files},"commands":[],
        "gameSourceModified":False,"executed":False,"phoneUsed":False,"gameplayQualified":False,"fpsQualified":False,
        "builderSHA256":sha(Path(__file__).resolve())}
    build_source=source / "Engine"
    if args.portable_sources:
        build_source=output / "portable-source"
        shutil.copytree(source / "Engine",build_source)
        graphics=build_source / "Graphics.h"
        text=graphics.read_text()
        pattern=r"unsigned char\(\s*([rgb])\s*\)"
        normalized,count=re.subn(pattern,r"static_cast<unsigned char>(\1)",text)
        if count!=6:
            raise ValueError("Unexpected compiler-specific casts")
        graphics.write_text(normalized)
        resource=build_source / "Resource.h"
        resource.write_text(resource.read_bytes().decode("utf-16"),encoding="utf-8")
        resource_script=build_source / "Resource.rc"
        resource_script.write_text(resource_script.read_bytes().decode("utf-16"),encoding="utf-8")
        receipt.update(originalCheckoutModified=False,gameSourceModified=True,gameplayLogicModified=False,
            buildSourceSyntaxNormalized=True,normalizations=["Six MSVC multiword functional casts replaced by identical static_cast expressions in build copy",
                "Resource.h and Resource.rc transcoded from UTF16 to UTF8 without changing tokens"],
            platformDiagnosticLibrary="jsnow/Windows/DXErrorCompatibility.cpp",
            platformDiagnosticSHA256=sha(ROOT / "jsnow/Windows/DXErrorCompatibility.cpp"),
            compiledInputSHA256={str(path.relative_to(build_source)):sha(path) for path in sorted(build_source.iterdir()) if path.is_file()})
    lane=ROOT / "Reports/local/wine-pipeline.log"
    with lane.open("a") as log:log.write("\nJSNOW DIRECTX GAME INPUT " + receipt["startedUTC"] + " sole sequential clang; " + output.name + "\n")

    def run(command,name):
        command=list(map(str,command));receipt["commands"].append(command)
        result=subprocess.run(command,cwd=build_source,capture_output=True,text=True,timeout=180)
        (output / (name+".stdout.log")).write_text(result.stdout)
        (output / (name+".stderr.log")).write_text(result.stderr)
        return result.returncode

    try:
        failures=[];objects=[]
        inputs=sorted(build_source.glob("*.cpp"))
        if args.portable_sources:
            inputs=[path for path in inputs if path.name!="DXErr.cpp"]+[ROOT / "jsnow/Windows/DXErrorCompatibility.cpp"]
        for path in inputs:
            obj=output / (path.stem+".o")
            status=run([compiler,"-std=c++14","-Os","-g0","-fms-extensions","-DNDEBUG","-DUNICODE","-D_UNICODE",
                "-ffunction-sections","-fdata-sections","-c",path,"-o",obj],path.stem)
            if status:failures.append(path.name)
            else:objects.append(obj)
        if failures:
            receipt.update(status="ORIGINAL_GAME_BUILD_REQUIRES_TOOLCHAIN_COMPATIBILITY",failedSources=failures)
        else:
            resources=output / "Resource.o"
            status=run([compiler.with_name("x86_64-w64-mingw32-windres"),"-I",build_source,build_source / "Resource.rc",resources],"resources")
            if status:
                raise ValueError("Original game resources did not compile")
            objects.append(resources)
            executable=output / "pong.exe"
            status=run([compiler,"-static","-municode","-Wl,--subsystem,windows","-Wl,--gc-sections","-Wl,--no-insert-timestamp",
                *objects,"-ld3d11","-ldxgi","-ldxguid","-luser32","-lgdi32","-lole32","-luuid","-lwinmm","-o",executable],"link")
            receipt.update(status="ORIGINAL_GAME_WINDOWS_PE_BUILT" if not status else "ORIGINAL_GAME_LINK_REQUIRES_COMPATIBILITY")
            if not status:receipt.update(executable=str(executable),executableSHA256=sha(executable),executableBytes=executable.stat().st_size)
        if any(sha(source / name)!=digest for name,digest in receipt["sourceSHA256"].items()):
            raise ValueError("Original source changed during build")
    finally:
        receipt["completedUTC"]=datetime.now(timezone.utc).isoformat()
        (output / "receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
        with lane.open("a") as log:log.write("JSNOW DIRECTX GAME INPUT DONE " + receipt["status"] + " lane released\n")
    print(json.dumps({key:receipt[key] for key in ("status","revision","gameSourceModified")}))


if __name__=="__main__":
    main()
