#!/usr/bin/env python3
"""Collect independent outcomes from one actual HALLOW session.

No installation or execution. Failed checks do not hide the remaining checks.
Intro presentations are never promoted to gameplay FPS; USB observation is
never promoted to an unplugged cold launch. Missing evidence stays unmeasured.
"""
import argparse
import json
import math
from pathlib import Path


def read(path, optional=False):
    if optional and not path.exists():
        return {}
    return json.loads(path.read_text())


def summarize(directory):
    candidate = read(directory / "candidate.json")
    launch = read(directory / "hallow-native-launch.json")
    runtime = read(directory / "hallow-native-game-runtime.json")
    processes = runtime.get("processes", [])
    game = next((p for p in processes if p.get("imageName", "").lower() == "gta5.exe"), {})
    checks = []

    def add(name, status, evidence):
        checks.append({"requirement": name, "status": status, "evidence": evidence})

    matched = str(candidate.get("buildID")) == str(launch.get("build"))
    add("freshBuild", "pass" if matched else "fail", {"candidate": candidate.get("buildID"), "observed": launch.get("build")})
    add("debuggerAbsent", "pass" if launch.get("debuggerAttached") == 0 else "fail", launch.get("debuggerAttached"))
    add("nativeExecutionPath", "pass" if launch.get("engine") == "jsnow-native-checked-cpu" else "fail", launch.get("engine"))
    first = launch.get("firstNativePresentSeconds")
    add("firstCompositorWithin60Seconds", "unmeasured" if first is None else "pass" if first < 60 else "fail", first)
    add("recognizableLoadingScreenWithin60Seconds", "unmeasured", "A compositor callback does not identify displayed content; needs timed image evidence.")
    add("windowsGameEntry", "pass" if game.get("entryReached") else "fail", game.get("entryFirstObservedMilliseconds"))
    cpuid_calls = game.get("cpuidLeaf1Calls", 0)
    cache_line = game.get("cpuidCacheLineBytes", 0)
    add("observedVirtualCacheLine", "unmeasured" if not cpuid_calls else "pass" if cache_line == 64 else "fail",
        {"leaf1Calls": cpuid_calls, "lineBytes": cache_line,
         "scope": "Observed CPUID leaf1 queries; the virtual leaf4 topology specifies64-byte lines."})
    exit_value = game.get("returnValue", 0) & 0xffffffff
    # A first-chance exception can be handled successfully. Its retained
    # diagnostic address alone is not evidence of a fatal startup failure.
    budget_stop = game.get("adapterStatus") == 4  # PC_JF_BUDGET is a harness stop, not a guest exception.
    fault = bool(game.get("engineError") or game.get("adapterStatus", 0) not in (0, 4) or game.get("unhandledExceptions") or
                 (game.get("returned") and exit_value >= 0xc0000000 and exit_value == game.get("lastExceptionCode")))
    add("startupWithoutFatalFault", "fail" if fault else "unmeasured" if not game else "pass",
        {k: game.get(k) for k in ("adapterStatus", "faultPC", "faultAddress", "faultInstructionBytesPC", "faultInstructionBytes", "lastExceptionCode", "exceptionsContinued", "unhandledExceptions", "returnValue")})
    add("diagnosticCallBudgetNotExhausted", "unmeasured" if not game else "fail" if game.get("nativeCallBudgetKind") else "pass",
        {k: game.get(k) for k in ("nativeCallBudgetKind", "nativeCallLimit", "ntSyscallCalls", "unixLibraryCalls")})
    add("observedAllocationFailures", "unmeasured" if not game else "fail" if game.get("memoryAllocationFailures", 0) else "pass",
        {k: game.get(k) for k in ("memoryAllocationFailures", "lastFailedAllocationBytes", "privateMemoryLimitBytes", "peakGuestReservedBytes")})
    add("nativeGraphics", "pass" if game.get("metalNativeCalls", 0) and game.get("metalPresentCalls", 0) else "fail",
        {k: game.get(k) for k in ("metalNativeCalls", "metalPresentCalls", "metalRenderCommandBatches", "metalProviderFailures", "metalUnsupportedCalls")})
    if game.get("metalProviderFailures", 0):
        checks[-1]["status"] = "fail"
    add("guestFileReads", "pass" if game.get("fileBytesRead", 0) else "fail", game.get("fileBytesRead"))
    samples = launch.get("presentationSamples", [])
    thermal = [s["thermalState"] for s in samples if isinstance(s.get("thermalState"), int)]
    if isinstance(launch.get("thermalState"), int):
        thermal.append(launch["thermalState"])
    add("seriousThermalPressureAbsentInObservedWindow", "unmeasured" if not thermal else "fail" if max(thermal) >= 2 else "pass", sorted(set(thermal)))
    add("sustainedGameplayThermals", "unmeasured", "No identified, sustained gameplay interval has been established.")
    foreground = launch.get("applicationState")
    add("foregroundAtLatestSnapshot", "unmeasured" if foreground is None else "pass" if foreground == 0 else "fail", foreground)
    scope = "not_reached" if fault or budget_stop else "unmeasured"
    for requirement in ("controllableGameplay", "touchAndPhysicalInputResponse", "gameplay60FPS"):
        add(requirement, scope, "Requires actual game-world progress and input response, not intro frames or animated touch buttons.")
    add("offlineUnpluggedColdLaunch", "unmeasured", "A connected observation does not qualify this requirement.")
    add("wholeGame10xAcceleration", "unmeasured", "Requires matched baseline and candidate gameplay workloads.")
    timing = launch.get("compositorTiming", {})
    bins = timing.get("intervalUpperBoundMillisecondsBins", [])
    cadence = {"scope": "Compositor callback cadence across this session, not gameplay FPS", **timing}
    if len(bins) == 256 and all(isinstance(n, int) and n >= 0 for n in bins):
        intervals = timing.get("intervals", 0)
        duration = timing.get("intervalSumSeconds", 0)
        if sum(bins) == intervals and intervals > 0 and duration > 0 and math.isfinite(duration):
            cadence["intervalAverageFPS"] = intervals / duration
            for percentile in (50, 95, 99):
                threshold = math.ceil(intervals * percentile / 100)
                count = 0
                for index, value in enumerate(bins):
                    count += value
                    if count >= threshold:
                        cadence[f"p{percentile}IntervalUpperBoundMs"] = index if index < 255 else None
                        cadence[f"p{percentile}IntervalAbove254Ms"] = index == 255
                        break
            add("compositorTimingInventory", "pass", {"intervals": intervals, "outOfOrderCallbacks": timing.get("outOfOrderCallbacks")})
        else:
            add("compositorTimingInventory", "fail", "Histogram/count or duration mismatch")
    else:
        add("compositorTimingInventory", "unmeasured", "Timestamp histogram unavailable in this build")
    failures = [c for c in checks if c["status"] == "fail"]
    return {"scope": "Combined actual HALLOW observation; missing/reachable requirements remain explicit",
            "buildID": candidate.get("buildID"), "sessionID": launch.get("sessionID"), "checks": checks,
            "failedRequirements": [c["requirement"] for c in failures],
            "unmeasuredRequirements": [c["requirement"] for c in checks if c["status"] == "unmeasured"],
            "notReachedRequirements": [c["requirement"] for c in checks if c["status"] == "not_reached"],
            "compositorCadence": cadence,
            "nativeComparisonServices": {k: game.get(k, 0) for k in ("nativeRtlCompareMemoryCalls", "nativeRtlCompareMemoryUlongCalls")},
            "passed": bool(checks) and all(c["status"] == "pass" for c in checks),
            "gameplayQualified": False, "fpsQualified": False, "wholeGame10xQualified": False,
            "disconnectedColdStartupQualified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-directory", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Fresh report required")
    report = summarize(args.run_directory)
    trace = args.run_directory / "runtime.nttrace"
    if trace.exists():
        with trace.open() as f:
            # Retain only bounded diagnostic lines, not the entire log.
            report["faultTrace"] = [line.strip() for line in f if line.startswith("[native-clflush-")][:24]
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("buildID", "passed", "failedRequirements", "notReachedRequirements", "unmeasuredRequirements")}))


if __name__ == "__main__":
    main()
