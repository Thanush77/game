#!/usr/bin/env python3
"""Build the optional jsnow native-block CPU component for iOS.

Only compiler tools run. No guest program, semantic suite, benchmark, app build,
phone install or launch is performed. This output is not FPS qualification.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile", type=Path, action="append", required=True)
    p.add_argument("--maximum-blocks", type=int, default=128)
    p.add_argument("--native-memory-profile", action="store_true")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if not 1 <= args.maximum_blocks <= 256:
        raise ValueError("A bounded registry of at most256 blocks is required")
    out = args.output.resolve()
    out.relative_to(ROOT / "Reports/local")
    out.mkdir(parents=True, exist_ok=False)
    host_core = ROOT / "ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a"
    ios_core = ROOT / "ThirdParty/build/blink-interpreter-ios/libblink-nojit.a"
    sources = [ROOT / name for name in (
        "jsnow/Compiler/CompileBlocks.py", "jsnow/Compiler/DecodeBlocks.c", "jsnow/Compiler/SignedBlocks.h",
        "Tests/BlinkUnicornAdapter.c", "Tests/BlinkUnicornAdapter.h", "Tests/AotBlockReplay.h",
        "jsnow/CPU/Precompiled/CompiledBlocks.c", "RuntimeDeviceProbe/JitFreeFastClock.h",
        "ThirdParty/build/blink-interpreter-ios/config.h", "Scripts/generate_aot_block_replay.py")]
    sources += [Path(__file__).resolve(), host_core, ios_core]
    sources += sorted((ROOT / "Tests").glob("Blink*.inc"))
    sources += sorted((ROOT / "Tests").glob("Blink*.h"))
    sources += sorted((ROOT / "ThirdParty/downloads/blink-interpreter/blink").glob("*.h"))
    profiles = [p.resolve() for p in args.profile]
    inventory = {str(p.relative_to(ROOT)): sha(p) for p in sources + profiles}
    commands = []

    def run(command, name):
        commands.append([str(x) for x in command])
        r = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=180)
        (out / (name + ".stdout.log")).write_text(r.stdout)
        (out / (name + ".stderr.log")).write_text(r.stderr)
        r.check_returncode()
        return r.stdout

    decoder = out / "decode-blocks"
    run(["xcrun", "clang", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
         "-iquote", str(ROOT / "ThirdParty/downloads/blink-interpreter"),
         str(ROOT / "jsnow/Compiler/DecodeBlocks.c"), str(host_core), "-pthread", "-lm", "-o", str(decoder)], "decoder-build")
    run(["python3", str(ROOT / "jsnow/Compiler/CompileBlocks.py"), "--decoder", str(decoder),
         *[part for profile in profiles for part in ("--profile", str(profile))],
         "--maximum-blocks", str(args.maximum_blocks),
         "--output", str(out / "generated")], "compile-blocks")
    manifest = json.loads((out / "generated/manifest.json").read_text())
    sdk = subprocess.check_output(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"], text=True).strip()
    base = ["xcrun", "clang", "-target", "arm64-apple-ios18.0", "-isysroot", sdk, "-std=c11",
            "-O3", "-Wall", "-Wextra", "-Werror", "-I" + str(ROOT / "Tests"),
            "-I" + str(ROOT / "ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include"),
            "-iquote", str(ROOT / "ThirdParty/build/blink-interpreter-ios"),
            "-iquote", str(ROOT / "ThirdParty/downloads/blink-interpreter")]
    objects = []
    for name, source, defines in (
        ("signed-blocks", out / "generated/SignedBlocks.c", []),
        ("original-blocks", ROOT / "jsnow/CPU/Precompiled/CompiledBlocks.c", []),
        ("cpu-adapter", ROOT / "Tests/BlinkUnicornAdapter.c", [
            "-DPC_BLINK_AOT_BLOCKS=1", "-DPC_BLINK_AOT_CHUNKED_BATCH=1", "-DPC_JSNOW_SIGNED_BLOCKS=1",
            "-DPC_JSNOW_NATIVE_MAIN=1", "-DPC_BLINK_BULK_FRAME_COPY=1", "-DPC_BLINK_LARGE_GAME_MAPPING_BUDGET=1",
            "-DPC_BLINK_PAUSE_YIELD=64U"])):
        obj = out / (name + ".o")
        if name=="cpu-adapter" and args.native_memory_profile:defines.append("-DPC_JSNOW_NATIVE_MEMORY_PROFILE=1")
        run(base + defines + ["-c", str(source), "-o", str(obj)], name + "-build")
        objects.append(obj)
    # Compile the unchanged default dispatch too; the extension must not add
    # link dependencies to configurations that do not opt in.
    run(base + ["-DPC_BLINK_AOT_BLOCKS=1", "-c", str(ROOT / "Tests/BlinkUnicornAdapter.c"),
                "-o", str(out / "default-adapter.o")], "default-adapter-build")
    imports = run(["xcrun", "nm", "-u", str(objects[0])], "native-block-imports")
    symbols = {line.split()[-1] for line in imports.splitlines() if line.split()}
    forbidden = symbols & {"_mmap", "_mprotect", "_vm_protect", "_mach_vm_protect", "_ptrace",
                           "_pthread_jit_write_protect_np", "_task_for_pid", "_dlopen"}
    if forbidden:
        raise ValueError("Unexpected executable-memory/debugging imports in compiled blocks")
    default_imports = run(["xcrun", "nm", "-u", str(out / "default-adapter.o")], "default-imports")
    if "_pc_jsnow_signed_" in default_imports:
        raise ValueError("Default adapter unexpectedly depends on optional native blocks")
    archive = out / "libjsnow-cpu-signed-blocks.a"
    run(["xcrun", "libtool", "-static", "-o", str(archive), *map(str, objects), str(ios_core)], "cpu-archive-build")
    changed = [s for s, h in inventory.items() if sha(ROOT / s) != h]
    if changed:
        raise ValueError("Compiler inputs changed during build: " + ", ".join(changed))
    blocks = manifest["selectedBlocks"]
    wide = sum(o["width"] == 8 and o["kind"] not in (0, 1) for b in blocks for o in b["operations"])
    effects = [b["emittedEffects"] for b in blocks]
    accessed = [bin(e["accessedRegisters"]).count("1") for e in effects]
    written = [bin(e["writtenRegisters"]).count("1") for e in effects]
    result = {"scope": "Compiled optional iOS CPU component; no semantic, runtime or performance qualification",
              "builtUTC": datetime.now(timezone.utc).isoformat(), "buildSucceeded": True,
              "target": "arm64-apple-ios18.0", "compiledBlocks": len(blocks), "maximumBlocks": args.maximum_blocks,
              "nativeMemoryProfile": args.native_memory_profile,
              "wideArithmeticOperations": wide,
              "rejectedBlocks": len(manifest["rejectedBlocks"]), "archiveSHA256": sha(archive),
              "admittedFromPreviouslyIneligibleProfiles": manifest["admittedFromPreviouslyIneligibleProfiles"],
              "registerTransferPlan": {"scope": "Static compiler metadata; not measured runtime savings",
                  "previousGPRReadsPerBlock": 16, "previousGPRWritesPerBlock": 16,
                  "plannedGPRReadsAcrossRegistry": sum(accessed),
                  "plannedGPRWritesAcrossRegistry": sum(written),
                  "minimumGPRReads": min(accessed), "maximumGPRReads": max(accessed),
                  "minimumGPRWrites": min(written), "maximumGPRWrites": max(written)},
              "generatedSourceSHA256": manifest["generatedSourceSHA256"], "sourcesSHA256": inventory,
              "compiledBlockExecutableMemoryImports": sorted(forbidden), "commands": commands,
              "runtimeCodeGeneration": False, "semanticValidationRun": False, "benchmarkRun": False,
              "phoneUsed": False, "appInstalled": False, "gameFilesModified": False,
              "gameplayQualified": False, "fpsQualified": False, "wholeGameSpeedupQualified": False}
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ("buildSucceeded", "compiledBlocks", "wideArithmeticOperations",
                                            "semanticValidationRun", "phoneUsed", "fpsQualified")}))


if __name__ == "__main__":
    main()
