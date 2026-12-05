#!/usr/bin/env python3
"""Build pinned core Wine PE DLLs in isolation; do not run or deploy them."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import shlex
import struct
import subprocess
import sys

from test_wine_export_iat import mapped_pe

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "ThirdParty/downloads/madeira/wine"
PIN = "723d1bf5132768276cea9bc35ab59c83557bb5fb"
TC = ROOT / "ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin"
HELPER = ROOT / "ThirdParty/Compat/arm64ec_x64_export_iat.c"
PATCH = ROOT / "ThirdParty/patches/wine-arm64ec-build-fixes.patch"
REQUIRED_EXPORTS = {
    "ntdll": {"LdrLoadDll","NtCreateFile","RtlAllocateHeap","RtlUserThreadStart"},
    "kernelbase": {"GetStdHandle","WriteFile","GetLastError"},
    "kernel32": {"GetStdHandle","WriteFile","ExitProcess","GetLastError"},
}


def inspect_binary(binary, required):
    image,dirs,base,machine = mapped_pe(binary)
    exp = dirs[0][0]
    count,names = struct.unpack_from("<I",image,exp+24)[0],struct.unpack_from("<I",image,exp+32)[0]
    exports = set()
    for index in range(count):
        name_rva = struct.unpack_from("<I",image,names+4*index)[0]
        end = image.index(0,name_rva)
        exports.add(image[name_rva:end].decode("ascii"))
    if not required.issubset(exports):
        raise RuntimeError("Required exports missing from " + binary.name)
    load = dirs[10][0]
    metadata = struct.unpack_from("<Q",image,load+200)[0]-base
    version,map_rva,map_count = struct.unpack_from("<III",image,metadata)
    code_ranges = [struct.unpack_from("<II",image,map_rva+8*i) for i in range(map_count)]
    code_types = sorted({start & 3 for start,length in code_ranges})
    if machine not in (0x8664,0xa641,0xa64e) or not map_rva or not map_count or not {1,2}.issubset(code_types):
        raise RuntimeError("Expected ARM64EC hybrid metadata in " + binary.name)
    return {"path":str(binary.relative_to(ROOT)),"bytes":binary.stat().st_size,
        "sha256":hashlib.sha256(binary.read_bytes()).hexdigest(),"machine":hex(machine),
        "imageBytes":len(image),"namedExports":len(exports),"requiredExports":sorted(required),
        "hybridMetadataVersion":version,"codeMapRanges":map_count,"codeRangeTypes":code_types}


def read(args):
    return subprocess.check_output(args,cwd=ROOT,text=True,timeout=30).strip()


def main():
    log = ROOT / "Reports/local/wine-arm64ec-build.log"
    log.parent.mkdir(parents=True,exist_ok=True)
    report = {"checkedAtUTC":datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "sourceCommit":PIN, "scope":"Wine ARM64EC PE core DLL component build on Mac",
              "result":"NOT_STARTED", "linkedIntoApp":False,
              "windowsCodeExecuted":False, "physicalIPhoneTested":False}
    code = 1
    try:
        if read(["git","-C",str(SOURCE),"rev-parse","HEAD"]) != PIN:
            raise RuntimeError("Unexpected Wine source commit")
        diff_command = ["git","-C",str(SOURCE),"diff","--binary","HEAD"]
        observed = subprocess.check_output(diff_command,timeout=30)
        patch = PATCH.read_bytes()
        if not observed:
            subprocess.run(["git","-C",str(SOURCE),"apply","--check",str(PATCH)],check=True,timeout=30)
            subprocess.run(["git","-C",str(SOURCE),"apply",str(PATCH)],check=True,timeout=30)
            observed = subprocess.check_output(diff_command,timeout=30)
        if observed != patch:
            raise RuntimeError("Wine tracked changes differ from the recorded patch")
        report["patchSHA256"] = hashlib.sha256(patch).hexdigest()
        report["helperSHA256"] = hashlib.sha256(HELPER.read_bytes()).hexdigest()
        tests = json.loads((ROOT/"Reports/wine-export-iat.json").read_text())
        if tests["helperSHA256"] != report["helperSHA256"] or tests["result"] != "HOST_TESTS_AND_ARM64EC_COMPILE_PASSED":
            raise RuntimeError("Run the loader-helper tests for this exact source first")
        target = SOURCE / "dlls/ntdll/arm64ec_x64_export_iat.c"
        if target.exists() and target.read_bytes() != HELPER.read_bytes():
            raise RuntimeError("Preserve differing existing loader helper; review required")
        target.write_bytes(HELPER.read_bytes())
        bison = ROOT / "ThirdParty/build/bison/bin/bison"
        report["bison"] = read([str(bison),"--version"]).splitlines()[0]
        report["compiler"] = read([str(TC/"arm64ec-w64-mingw32-clang"),"--version"]).splitlines()[0]
        environment = os.environ.copy()
        environment["PATH"] = os.pathsep.join([str(TC),str(bison.parent),environment["PATH"]])
        environment["BISON"] = str(bison)
        build = SOURCE / "build-arm64ec"
        build.mkdir(exist_ok=True)
        configure = ["../configure","--enable-archs=arm64ec","--without-x","--disable-tests"]
        compile_command = ["make","-j2",*[f"dlls/{name}/arm64ec-windows/{name}.dll" for name in REQUIRED_EXPORTS]]
        report["commands"] = [configure,compile_command]
        with log.open("w") as output:
            # config.status may exist even if generation of Makefile failed.
            if (build/"config.status").exists():
                observed_options = shlex.split(read([str(build/"config.status"),"--config"]))
                if observed_options != configure[1:]:
                    raise RuntimeError("Existing Wine configuration differs from the recorded options")
                stages = [("generate",["./config.status"])]
            else:
                stages = [("configure",configure)]
            stages.append(("compile",compile_command))
            for stage,command in stages:
                report["stage"] = stage
                print(stage+": "+str(log.relative_to(ROOT)),flush=True)
                subprocess.run(command,cwd=build,env=environment,stdout=output,stderr=subprocess.STDOUT,
                               check=True,timeout=1800)
        report["binaries"] = [inspect_binary(build/f"dlls/{name}/arm64ec-windows/{name}.dll",required)
                              for name,required in REQUIRED_EXPORTS.items()]
        report["result"] = "PE_COMPONENT_COMPILED_NOT_EXECUTED"
        code = 0
    except (OSError,RuntimeError,ValueError,KeyError,struct.error,subprocess.SubprocessError) as error:
        report["result"] = "BLOCKED"
        report["error"] = str(error)
        print(str(error),file=sys.stderr)
    finally:
        report["log"] = str(log.relative_to(ROOT))
        (ROOT/"Reports/wine-arm64ec-build.json").write_text(json.dumps(report,indent=2)+"\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
