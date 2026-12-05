#!/usr/bin/env python3
"""Check address ownership and the CRT services required by the real DirectX game."""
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
args=parser.parse_args()
for process in subprocess.check_output(["ps","-Ao","comm="],text=True).splitlines():
    if Path(process.strip()).name in {"clang","clang++","xcodebuild","make","cmake","swiftc","swift-frontend","ld"}:
        raise ValueError("Build lane occupied")
output=args.output.resolve();output.relative_to(ROOT / "Reports/local");output.mkdir(parents=True,exist_ok=False)
tracked=[ROOT / p for p in ["jsnow/Windows/PreparedWin32.c","jsnow/Windows/PreparedWin32.h","jsnow/Windows/PreparedPE.c","jsnow/Windows/PreparedPE.h",
    "jsnow/Windows/PreparedGDI.c","jsnow/Windows/PreparedGDI.h","jsnow/Windows/PreparedAddressSpace.h","jsnow/Windows/PreparedCallbacks.h","jsnow/Windows/PreparedBackendRouter.c",
    "jsnow/Windows/PreparedBackendRouter.h","jsnow/Windows/PreparedText.m","Tests/PreparedBackendRouterChecks.c","Tests/PreparedWin32ServiceChecks.c",
    "Tests/Fixtures/JsnowWin32Services.c","Scripts/check_jsnow_prepared_backends.py"]]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
receipt={"status":"INCOMPLETE","sourceSHA256":{str(p.relative_to(ROOT)):sha(p) for p in tracked},"cases":[],"commands":[],"phoneUsed":False}
lane=ROOT / "Reports/local/wine-pipeline.log"
with lane.open("a") as file:file.write("\nJSNOW BACKEND CHECKS "+datetime.now(timezone.utc).isoformat()+" sole sequential clang; "+output.name+"\n")
def run(command,name):
    command=list(map(str,command));receipt["commands"].append(command)
    result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=120)
    (output / (name+".stdout.log")).write_text(result.stdout);(output / (name+".stderr.log")).write_text(result.stderr)
    result.check_returncode();return result.stdout
try:
    flags=["xcrun","clang","-std=c11","-O0","-g","-Wall","-Wextra","-Werror","-fsanitize=address,undefined","-I",ROOT / "jsnow/Windows"]
    binary=output / "router-checks"
    run([*flags,ROOT / "jsnow/Windows/PreparedBackendRouter.c",ROOT / "Tests/PreparedBackendRouterChecks.c","-o",binary],"router-build")
    receipt["router"]=json.loads(run([binary],"router-run"))
    cc=ROOT / "ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang"
    for name,defines,expected_status,missing in [("services",[],0,""),("bad-alignment",["-DJN_WIN32_BAD_ALIGNMENT=1"],9,"_aligned_malloc"),
        ("bad-realloc",["-DJN_WIN32_BAD_REALLOC=1"],9,"realloc"),
        ("bad-system-info",["-DJN_WIN32_BAD_SYSTEM_INFO=1"],9,"GetSystemInfo"),
        ("bad-query-output",["-DJN_WIN32_BAD_QUERY_OUTPUT=1"],9,"VirtualQuery"),
        ("readonly-query-output",["-DJN_WIN32_READONLY_QUERY_OUTPUT=1"],9,"VirtualQuery"),
        ("unknown-query",["-DJN_WIN32_UNKNOWN_QUERY=1"],9,"VirtualQuery")]:
        pe=output / (name+".exe")
        run([cc,"-Os","-fno-builtin","-nostdlib","-Wl,--entry,ServiceMain","-Wl,--subsystem,console","-Wl,--no-insert-timestamp",
             *defines,ROOT / "Tests/Fixtures/JsnowWin32Services.c","-lkernel32","-luser32","-lucrt","-o",pe],name+"-pe")
        prepared=output / (name+"-prepared");manifest=prepare(pe,args.decoder.resolve(),prepared,backend_imports=True,partial=True)
        binary=output / (name+"-native")
        run([*flags,prepared / "PreparedProgram.c",ROOT / "jsnow/Windows/PreparedPE.c",ROOT / "jsnow/Windows/PreparedWin32.c",
            ROOT / "jsnow/Windows/PreparedGDI.c",ROOT / "jsnow/Windows/PreparedText.m",ROOT / "Tests/PreparedWin32ServiceChecks.c",
            "-framework","CoreGraphics","-framework","CoreText","-framework","CoreFoundation","-pthread","-o",binary],name+"-build")
        result=json.loads(run([binary],name+"-run"))
        if result["status"]!=expected_status or result["missingFunction"]!=missing or result["interpreterInstructions"] or (not expected_status and (not result["exited"] or result["exitCode"])):
            raise ValueError("Windows backend behavior mismatch: "+name+" "+str(result))
        receipt["cases"].append({"name":name,"inputSHA256":sha(pe),"manifestSHA256":sha(prepared / "manifest.json"),**result})
    if any(sha(p)!=receipt["sourceSHA256"][str(p.relative_to(ROOT))] for p in tracked):raise ValueError("Sources changed during backend check")
    receipt["status"]="PASS_PREPARED_BACKEND_OWNERSHIP_AND_WIN32_SERVICES"
finally:
    (output / "receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    with lane.open("a") as file:file.write("JSNOW BACKEND CHECKS DONE "+receipt["status"]+" lane released\n")
print(json.dumps({"status":receipt["status"],"cases":receipt["cases"],"router":receipt["router"]}))
