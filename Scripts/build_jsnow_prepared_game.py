#!/usr/bin/env python3
"""Prepare and observe the original licensed Windows game startup without JIT."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "jsnow/Compiler"))
from PreparePE import prepare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    for name in subprocess.check_output(["ps", "-Ao", "comm="], text=True).splitlines():
        if Path(name.strip()).name in {"xcodebuild", "clang", "swiftc", "swift-frontend", "make", "cmake", "ld"}:
            raise ValueError("Build lane occupied")
    output = args.output.resolve()
    output.relative_to(ROOT / "Reports/local")
    output.mkdir(parents=True, exist_ok=False)
    game = ROOT / "ThirdParty/downloads/boxedwine64-audit/tools/rootfs64/games/tetris.exe"
    game_hash = hashlib.sha256(game.read_bytes()).hexdigest()
    if game_hash != "6faac22cda218e967a0131c05d5729cce6bd3cd70a8fd3c97aaefe776a27e696":
        raise ValueError("Original game binding changed")
    tracked = [ROOT / name for name in ["jsnow/Compiler/PreparePE.py", "jsnow/Compiler/PEMetadata.py", "jsnow/Compiler/PartitionPrepared.py", "jsnow/Compiler/PreparedUnits.py", "jsnow/Compiler/PrepareInstructions.py",
        "jsnow/Compiler/CompileBlocks.py", "jsnow/Compiler/DecodeBlocks.c", "jsnow/Compiler/PrepareVectorInstructions.py", "jsnow/Windows/PreparedPE.c",
        "jsnow/Windows/PreparedPE.h", "jsnow/Windows/PreparedTargetMembership.h", "jsnow/Windows/PreparedImageLifecycle.inc", "jsnow/Windows/PreparedImageNamespace.inc", "jsnow/Windows/PreparedSimpleCallbacks.inc", "jsnow/Windows/PreparedBoolEnumeration.inc", "jsnow/Windows/PreparedAddressSpace.h", "jsnow/Windows/PreparedCallbacks.h", "jsnow/Windows/PreparedWin32.c", "jsnow/Windows/PreparedWin32.h", "jsnow/Windows/PreparedGDI.c", "jsnow/Windows/PreparedGDI.h", "jsnow/Windows/PreparedText.m", "Tests/PreparedGameStartup.c", "Scripts/build_jsnow_prepared_game.py"]]
    receipt = {"status": "INCOMPLETE", "startedUTC": datetime.now(timezone.utc).isoformat(),
        "gameSHA256": game_hash, "sourceSHA256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in tracked},
        "commands": [], "phoneUsed": False, "gameplayQualified": False, "fpsQualified": False}
    lane = ROOT / "Reports/local/wine-pipeline.log"
    with lane.open("a") as log:
        log.write("\nJSNOW PREPARED GAME " + receipt["startedUTC"] + " sole sequential clang; " + output.name + "\n")

    def run(command, name):
        command = list(map(str, command));receipt["commands"].append(command)
        process = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=180)
        (output / (name + ".stdout.log")).write_text(process.stdout)
        (output / (name + ".stderr.log")).write_text(process.stderr)
        process.check_returncode()
        return process.stdout

    try:
        core = ROOT / "ThirdParty/downloads/blink-interpreter"
        decoder = output / "decode-pe"
        run(["xcrun", "clang", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-iquote", core,
            ROOT / "jsnow/Compiler/DecodeBlocks.c", core / "o/opt/blink/blink.a", "-pthread", "-lm", "-o", decoder], "decoder")
        manifest = prepare(game, decoder, output / "prepared", backend_imports=True, partial=True)
        binary = output / "game-startup"
        run(["xcrun", "clang", "-target", "x86_64-apple-macos14.8", "-std=c11", "-O0", "-g", "-Wall", "-Wextra", "-Werror",
             "-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-I", ROOT / "jsnow/Windows",
             output / "prepared/PreparedProgram.c", ROOT / "jsnow/Windows/PreparedPE.c", ROOT / "jsnow/Windows/PreparedWin32.c",
             ROOT / "jsnow/Windows/PreparedGDI.c", ROOT / "jsnow/Windows/PreparedText.m", ROOT / "Tests/PreparedGameStartup.c",
             "-framework", "CoreGraphics", "-framework", "CoreText", "-framework", "CoreFoundation", "-pthread", "-o", binary], "native-build")
        result = json.loads(run([binary], "native-run"))
        if result["status"] or not result["exited"] or result["exitCode"] or result["frames"]!=6 or result["interpreterInstructions"]:
            raise ValueError("Original game did not complete the input/render/exit sequence")
        repeats = []
        for quota in (1, 7, 8192):
            repeated = json.loads(run([binary, quota], "native-quota-" + str(quota)))
            if any(repeated[key]!=result[key] for key in result if key!="executionSlices"):
                raise ValueError("Game behavior changed across execution quotas")
            repeats.append(repeated)
        frames=output / "frames";frames.mkdir()
        captured=json.loads(run([binary,127,frames],"native-capture"))
        if captured!=result:
            raise ValueError("Frame capture changed game behavior")
        receipt.update(status="ORIGINAL_GAME_NATIVE_STARTUP_OBSERVED", result=result,
            repeatedQuotas=repeats, unsupportedInstructions=manifest["unsupportedInstructions"], preparedInstructions=manifest["reachableInstructions"],
            originalGameInputRenderingAndExitDemonstrated=True, frameWidth=368,frameHeight=468)
        if game_hash != hashlib.sha256(game.read_bytes()).hexdigest() or any(hashlib.sha256(path.read_bytes()).hexdigest() != receipt["sourceSHA256"][str(path.relative_to(ROOT))] for path in tracked):
            raise ValueError("Inputs changed during run")
    finally:
        receipt["completedUTC"] = datetime.now(timezone.utc).isoformat()
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        with lane.open("a") as log:
            log.write("JSNOW PREPARED GAME DONE " + receipt["status"] + " lane released\n")
    print(json.dumps({key: receipt[key] for key in ("status", "result", "preparedInstructions")}))


if __name__ == "__main__":
    main()
