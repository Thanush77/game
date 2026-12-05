#!/usr/bin/env python3
"""Validate generated native blocks and selective state transfer on the host.

Uses authored CPU state and the scalar interpreter reference. No Windows
process, game, signing, installation, or phone launch is performed.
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler-build", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    compiler_path = args.compiler_build.resolve()
    receipt = json.loads(compiler_path.read_text())
    generated = compiler_path.parent / "generated/SignedBlocks.c"
    if not receipt["buildSucceeded"] or sha(generated) != receipt["generatedSourceSHA256"]:
        raise ValueError("Matching successful compiler build required")
    for name, digest in receipt["sourcesSHA256"].items():
        if sha(ROOT / name) != digest:
            raise ValueError("Compiler input changed; rebuild component first: " + name)
    out = args.output.resolve()
    out.relative_to(ROOT / "Reports/local")
    out.mkdir(parents=True, exist_ok=False)
    sources = [ROOT / n for n in ("jsnow/Tests/SignedBlockChecks.c",
        "Tests/BlinkUnicornAdapter.c", "jsnow/CPU/Precompiled/CompiledBlocks.c")]
    sources += [generated, compiler_path, Path(__file__).resolve()]
    inputs = {str(p.relative_to(ROOT)): sha(p) for p in sources}
    inputs.update(receipt["sourcesSHA256"])
    (out / "inputs.json").write_text(json.dumps(inputs, indent=2) + "\n")
    binary = out / "signed-block-checks"
    command = ["xcrun", "clang", "-target", "x86_64-apple-macos14.8", "-std=c11",
        "-O1", "-g", "-Wall", "-Wextra", "-Werror", "-fsanitize=address,undefined",
        "-fno-omit-frame-pointer", "-DPC_BLINK_AOT_BLOCKS=1", "-DPC_JSNOW_SIGNED_BLOCKS=1",
        "-I" + str(ROOT / "Tests"),
        "-I" + str(ROOT / "ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include"),
        "-iquote", str(ROOT / "ThirdParty/downloads/blink-interpreter"),
        *map(str, sources[:3]), str(generated),
        str(ROOT / "ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a"),
        "-pthread", "-lm", "-o", str(binary)]
    if receipt.get("nativeMemoryProfile"):command.insert(2,"-DPC_JSNOW_NATIVE_MEMORY_PROFILE=1")
    (out / "commands.json").write_text(json.dumps([command], indent=2) + "\n")
    built = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=180)
    (out / "build.log").write_text(built.stdout + built.stderr)
    built.check_returncode()
    import os
    environment = dict(os.environ, ASAN_OPTIONS="halt_on_error=1", UBSAN_OPTIONS="halt_on_error=1")
    result = subprocess.run([str(binary), str(out / "checks.json")], cwd=ROOT,
        capture_output=True, text=True, timeout=180, env=environment)
    (out / "execution.log").write_text(result.stdout + result.stderr)
    status = {"scope": "Host CPU semantic validation; not gameplay or performance",
        "createdUTC": datetime.now(timezone.utc).isoformat(), "passed": result.returncode == 0,
        "returncode": result.returncode, "compilerBuildSHA256": sha(compiler_path),
        "generatedSourceSHA256": sha(generated), "inputsSHA256": inputs,
        "gameplayQualified": False, "fpsQualified": False, "phoneUsed": False}
    if result.returncode == 0:
        status.update(json.loads((out / "checks.json").read_text()))
    status["changedInputs"] = [n for n, digest in inputs.items() if sha(ROOT / n) != digest]
    status["passed"] = status["passed"] and not status["changedInputs"]
    (out / "result.json").write_text(json.dumps(status, indent=2) + "\n")
    print(json.dumps({k: status[k] for k in ("passed", "returncode", "phoneUsed", "fpsQualified")}))
    result.check_returncode()
    if not status["passed"]:
        raise ValueError("Inputs changed during validation")


if __name__ == "__main__":
    main()
