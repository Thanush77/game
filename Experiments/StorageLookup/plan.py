#!/usr/bin/env python3
"""Local evidence selector. Never connects to Telegram or executes game code."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics
import struct


def number(value, *, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Expected a finite number")
    if not math.isfinite(value) or value < 0 or (positive and value == 0):
        raise ValueError("Invalid numeric domain")
    return value


def validate_table(data, manifest):
    expected = {
        "algorithm": "srgb8-to-linear32-piecewise-v1",
        "representation": "IEEE754 float32 little endian",
        "inputColourSpace": "sRGB",
        "alpha": "unchanged normalized value",
        "bytes": 1024,
    }
    if any(manifest.get(k) != v for k, v in expected.items()) or len(data) != 1024:
        raise ValueError("Unsupported table format or length")
    if hashlib.sha256(data).hexdigest() != manifest.get("sha256"):
        raise ValueError("Table digest mismatch")
    errors = []
    for i, value in enumerate(struct.unpack("<256f", data)):
        number(value)
        c = i / 255
        reference = c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        errors.append(abs(value - reference))
    if max(errors) > 1e-6:
        raise ValueError("Table contents do not implement the declared function")
    return max(errors)


def candidate(name, sample, error):
    values = [number(v, positive=True) for v in sample["samplesMs"]]
    if len(values) < 3:
        raise ValueError("Too few samples")
    return dict(name=name, medianMs=statistics.median(values),
                minimumMs=min(values), maximumMs=max(values),
                maxAbsoluteError=number(error))


def select(candidates, baseline, tolerance, budget, table_bytes):
    """Conservative warm-path policy; not a statistical significance test."""
    number(tolerance)
    number(budget)
    eligible = [c for c in candidates if c["maxAbsoluteError"] <= tolerance
                and (c["name"] != "lookup" or table_bytes <= budget)]
    if not eligible:
        return {"selected": None, "reason": "No candidate meets precision/memory contract"}
    best = min(eligible, key=lambda c: c["medianMs"])
    base = next((c for c in eligible if c["name"] == baseline), None)
    qualifying = [c for c in eligible if base is None or
                  (c["medianMs"] <= base["medianMs"] * .9
                   and c["maximumMs"] < base["minimumMs"])]
    clear_win = bool(qualifying)
    chosen = min(qualifying, key=lambda c: c["medianMs"]) if clear_win else base
    return dict(selected=chosen["name"], lowestMedian=best["name"],
                reason="Measured margin supports switch" if clear_win else
                "Keep baseline: no >=10% gain with separated observed ranges",
                eligible=eligible, timing="Warm wall time; data already resident")


def transfer_ms(byte_count, latency_ms, mbps):
    number(byte_count)
    number(latency_ms)
    number(mbps, positive=True)
    return latency_ms + byte_count * 8 / (mbps * 1000)


def break_even_passes(setup_ms, direct_ms, lookup_ms):
    for value in (setup_ms, direct_ms, lookup_ms):
        number(value)
    saving = direct_ms - lookup_ms
    return max(1, math.floor(setup_ms / saving) + 1) if saving > 0 else None


def required_fraction(kernel_speedup, total_target):
    number(kernel_speedup, positive=True)
    number(total_target, positive=True)
    if total_target <= 1:
        return 0.0
    if kernel_speedup <= 1 or kernel_speedup < total_target:
        return None
    return (1 - 1 / total_target) / (1 - 1 / kernel_speedup)


def analyze(folder):
    report = json.loads((folder / "result.json").read_text())
    manifest_raw = (folder / "manifest.json").read_bytes()
    table = (folder / "srgb8-v1.bin").read_bytes()
    error = validate_table(table, json.loads(manifest_raw))
    if report.get("passed") is not True or report["pixelsPerPass"] != 524288:
        raise ValueError("Not the supported completed benchmark")
    cpu = [candidate("direct", report["cpuDirect"], report["cpuMaxAbsoluteErrorVsDouble"]),
           candidate("lookup", report["cpuLookup"], error)]
    gpu = [candidate(name, sample["wall"], sample["maxAbsoluteErrorVsDouble"])
           for name, sample in report["metal"].items()]
    addition = [candidate("direct", report["additionDirect"], 0),
                candidate("lookup", report["additionLookup"], 0)]
    local = number(report["tablePreparationMs"])
    warm_read = number(report["tableReadAndSHA256WarmFilesystem"]["medianMs"])
    cpu_direct, cpu_lookup = cpu[0]["medianMs"], cpu[1]["medianMs"]
    network = []
    for latency in (20, 80, 200):
        for mbps in (1, 10):
            download = transfer_ms(len(table) + len(manifest_raw), latency, mbps)
            # Warm local read+hash is an explicit proxy, not a measured network validator.
            setup = download + warm_read
            network.append(dict(assumedLatencyMs=latency, assumedMbps=mbps,
                modeledTransferMs=download, validationProxyMs=warm_read,
                cpuBreakEvenPassesVsDirect=break_even_passes(setup, cpu_direct, cpu_lookup),
                cpuTotalsMs={str(n): dict(direct=n * cpu_direct,
                    generatedLookup=local + n * cpu_lookup,
                    downloadedLookup=setup + n * cpu_lookup) for n in (1, 60, 600)}))
    speedup = cpu_direct / cpu_lookup
    return dict(scope=report["scope"], device=report["gpu"],
        cpu=select(cpu, "direct", 1e-6, 1024, 1024),
        gpuStrict=select(gpu, "direct_fast_math", 1e-6, 1024, 1024),
        gpuRelaxed=select(gpu, "direct_fast_math", .005, 1024, 1024),
        addition=select(addition, "direct", 0, 131072, 131072),
        localGenerationMs=local, warmFilesystemReadMs=warm_read,
        networkModel=dict(measured=False, payloadBytes=len(table) + len(manifest_raw),
            assumptions="One assumed round trip; no protocol, retry, rate-limit or authentication overhead",
            scenarios=network),
        setupExcludedFromWarmRanking=dict(allFourPipelinesMs=report["pipelineCreationMs"],
            lookupGPUBufferMs=report["tableGPUBufferCreationMs"],
            textureUploadMs=report["nativeTextureUploadMs"],
            individualPipelinesKnown=False, inputBufferCreationKnown=False,
            note="Warm ranking cannot predict cold startup or CPU/GPU offload cost"),
        tenTimesTarget=dict(measuredCPUKernelSpeedup=speedup,
            fractionOfOriginalWorkThatWouldNeedThisSpeedup=required_fraction(speedup, 10),
            actualGameFractionKnown=False, iphoneComparisonMeasured=False,
            note="Amdahl model assumes no extra overhead; this is not a whole-engine speedup"),
        telegramMeasured=False, iphoneMeasured=False, gameplayMeasured=False,
        remoteComputeUsed=False, executedOn="Mac CPU and GPU")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.evidence), indent=2, allow_nan=False))
