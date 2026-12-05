#!/usr/bin/env python3
"""Compare actual old/new operand admission on authored CPU memory loops.

No game, iPhone simulation, signing or device use. A preserved compiler can
separate the admission change from generated-code optimization. Timings exclude
VM setup. Never extrapolate these kernels to game FPS.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import statistics
import subprocess

ROOT = Path(__file__).resolve().parents[1]
WORKLOADS = (
    ("pointer32", "8b07c1e0058b5704c1ea0731d0034708890783470819314704ffc975e3", False, False),
    ("frame32", "8b4500c1e0058b5504c1ea0731d003450889450083450819314504ffc975e1", False, True),
    ("pointer64", "488b074889c248c1e20d4831d04889c248c1ea074831d04889c248c1e2114831d0488907ffc975d8", True, False),
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--compiler-build", type=Path, required=True)
    p.add_argument("--baseline-admission", type=Path, required=True)
    p.add_argument("--baseline-compiler", type=Path,
                   help="Optional preserved compiler for a third variant isolating compiler changes")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    receipt = json.loads(args.compiler_build.read_text())
    if not receipt.get("buildSucceeded"):
        raise ValueError("Successful current compiler receipt required")
    for name, digest in receipt["sourcesSHA256"].items():
        if sha(ROOT / name) != digest:
            raise ValueError("Compiler input changed: " + name)
    out = args.output.resolve()
    out.relative_to(ROOT / "Reports/local")
    out.mkdir(parents=True, exist_ok=False)
    adapter = ROOT / "Tests/BlinkUnicornAdapter.c"
    current = ROOT / "Tests/BlinkAotDispatch.inc"
    harness = ROOT / "jsnow/Tests/MemoryViewBench.c"
    baseline = args.baseline_admission.resolve()
    if sha(baseline) == sha(current):
        raise ValueError("Expected preserved admission implementation, not identical input")
    sources = [adapter, current, baseline, harness, Path(__file__).resolve(), args.compiler_build.resolve()]
    if args.baseline_compiler:
        sources.append(args.baseline_compiler.resolve())
    inventory = {str(f.relative_to(ROOT)): sha(f) for f in sources}
    inventory.update(receipt["sourcesSHA256"])
    commands = []

    def run(command, name, timeout=180):
        commands.append(list(map(str, command)))
        r = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        (out / (name + ".log")).write_text(r.stdout + r.stderr)
        r.check_returncode()
        return r.stdout

    profile = {"processes": [{"processID": 1, "profile": {"blocks": []}}]}
    header = ['#include "../jsnow/Compiler/SignedBlocks.h"',
              "typedef struct { const char *name;const uint8_t *code;unsigned bytes,wide,frame; } MemoryWorkload;"]
    rows = []
    decoder = args.compiler_build.resolve().parent / "decode-blocks"
    for i, (name, hex_code, wide, frame) in enumerate(WORKLOADS):
        operations = json.loads(run([decoder, hex_code], "decode-" + name))["operations"]
        code = bytes.fromhex(hex_code)
        if operations[-1]["displacement"] != -len(code):
            raise ValueError("Authored loop must branch exactly to its entry")
        profile["processes"][0]["profile"]["blocks"].append({
            "address": 0x140000000 + i * 4096, "sampleEstimate": 1, "sampleError": 0,
            "replayable": False, "operations": operations, "code": hex_code})
        header.append("static const uint8_t code_%d[]={%s};" % (i, ",".join(str(b) for b in code)))
        rows.append('{"%s",code_%d,sizeof(code_%d),%d,%d}' % (name, i, i, wide, frame))
    header.append("static const MemoryWorkload workloads[]={" + ",".join(rows) + "};")
    (out / "MemoryViewWorkloads.h").write_text("\n".join(header) + "\n")
    fixture = out / "fixture.json"
    fixture.write_text(json.dumps(profile, indent=2) + "\n")
    run(["python3", ROOT / "jsnow/Compiler/CompileBlocks.py", "--decoder", decoder,
         "--profile", fixture, "--output", out / "generated"], "fixture-compile")
    generated = out / "generated/SignedBlocks.c"
    if len(json.loads((out / "generated/manifest.json").read_text())["selectedBlocks"]) != len(WORKLOADS):
        raise ValueError("Every authored workload must compile")
    old_generated = generated
    if args.baseline_compiler:
        old_text = args.baseline_compiler.read_text()
        root_line = "ROOT = Path(__file__).resolve().parents[2]"
        if old_text.count(root_line) != 1:
            raise ValueError("Expected preserved compiler root locator")
        # The retained script lives under Reports. Relocate only its repository
        # locator; keep every code-generation function unchanged and hash both.
        old_compiler = out / "baseline-compiler-relocated.py"
        old_compiler.write_text(old_text.replace(root_line, "ROOT = Path(" + repr(str(ROOT)) + ")"))
        run(["python3", old_compiler, "--decoder", decoder, "--profile", fixture,
             "--output", out / "baseline-generated"], "baseline-fixture-compile")
        old_generated = out / "baseline-generated/SignedBlocks.c"
        old_manifest = json.loads((out / "baseline-generated/manifest.json").read_text())
        if len(old_manifest["selectedBlocks"]) != len(WORKLOADS):
            raise ValueError("Baseline must compile every identical authored loop")
    text = adapter.read_text()
    needle = '#include "BlinkAotDispatch.inc"'
    if text.count(needle) != 1:
        raise ValueError("Expected one replaceable admission include")
    old_adapter = out / "baseline-adapter.c"
    old_adapter.write_text(text.replace(needle, '#include "' + str(baseline) + '"'))
    command = ["xcrun", "clang", "-target", "x86_64-apple-macos14.8", "-std=c11", "-O3",
               "-Wall", "-Wextra", "-Werror", "-DPC_BLINK_AOT_BLOCKS=1", "-DPC_JSNOW_SIGNED_BLOCKS=1",
               "-I" + str(ROOT / "Tests"), "-I" + str(out),
               "-I" + str(ROOT / "ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include"),
               "-iquote", str(ROOT / "Tests"), "-iquote", str(ROOT / "ThirdParty/downloads/blink-interpreter")]
    core = ROOT / "ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a"
    original = ROOT / "jsnow/CPU/Precompiled/CompiledBlocks.c"
    variants = {"baseline": (old_adapter, old_generated), "candidate": (adapter, generated)}
    if args.baseline_compiler:
        variants["admission"] = (adapter, old_generated)
    objects = {}

    def object_for(source):
        source = source.resolve()
        if source not in objects:
            name = "object-" + str(len(objects))
            objects[source] = out / (name + ".o")
            run(command + ["-c", source, "-o", objects[source]], name + "-build")
        return objects[source]

    for variant, (source, registry) in variants.items():
        linked = [object_for(s) for s in (source, harness, original, registry)]
        run(["xcrun", "clang", "-target", "x86_64-apple-macos14.8", *linked, core, "-pthread", "-lm", "-o", out / variant],
            variant + "-build")
    samples = []
    for i, (name, _, _, frame) in enumerate(WORKLOADS):
        for sample in range(5):
            results = {}
            order = list(variants) if sample % 2 == 0 else list(reversed(variants))
            for variant in order:
                row = json.loads(run([out / variant, str(i), "1000000"], name + "-" + variant + "-" + str(sample)))
                row.update(variant=variant, sample=sample)
                samples.append(row)
                results[variant] = row
                if (variant != "baseline" or frame) != (row["nativeInstructions"] > 0):
                    raise ValueError("Unexpected native/fallback execution coverage")
            for variant in variants:
                for key in ("result", "memory", "registers", "flags", "ip", "instructions"):
                    if results["baseline"][key] != results[variant][key]:
                        raise ValueError(name + ": state mismatch in " + key)
    measurements = []
    for name, *_ in WORKLOADS:
        times = {v: statistics.median(r["milliseconds"] for r in samples if r["workload"] == name and r["variant"] == v)
                 for v in variants}
        measurements.append({"workload": name, "medianMilliseconds": times,
                             "baselineToCandidateRatio": times["baseline"] / times["candidate"],
                             "admissionToCandidateRatio": times.get("admission", times["baseline"]) / times["candidate"]})
    changed = [name for name, digest in inventory.items() if sha(ROOT / name) != digest]
    result = {"scope": "Intel Mac authored CPU kernels; not an iPhone model, game benchmark or FPS prediction",
              "createdUTC": datetime.now(timezone.utc).isoformat(), "host": platform.machine(),
              "passed": not changed, "stateEquivalencePassed": True, "measurements": measurements, "samples": samples,
              "inputsSHA256": inventory, "changedInputs": changed, "commands": commands,
              "generatedFixtureSHA256": sha(generated), "baselineGeneratedFixtureSHA256": sha(old_generated),
              "baselineCompilerRelocatedSHA256": sha(out / "baseline-compiler-relocated.py") if args.baseline_compiler else None,
              "phoneUsed": False, "gameplayQualified": False,
              "fpsQualified": False, "wholeGameSpeedupQualified": False}
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "measurements": measurements, "phoneUsed": False, "fpsQualified": False}))
    if changed:
        raise ValueError("Inputs changed during measurement")


if __name__ == "__main__":
    main()
