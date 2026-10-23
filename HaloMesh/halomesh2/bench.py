"""Benchmark matrix: run the display with real node processes under several network models.

    python3 -m halomesh2.bench                 # full matrix, writes reports/halomesh2-<time>.{json,md}
    python3 -m halomesh2.bench --only local    # scenarios whose name contains "local"

Every number comes from timestamps in a real run. The network is simulated by the nodes
(delay, jitter, link rate), and all processes share this machine's CPU, so these results
are a lower bound on what separate machines would do. They are not a GPU or game measurement.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

from .display import Config, Display
from .scene import png, render_frame

ROOT = Path(__file__).resolve().parent.parent

# (name, nodes, node network/straggler options, config overrides)
SCENARIOS = [
    ("local, 1 node", 1, {}, {}),
    ("local, 2 nodes", 2, {}, {}),
    ("local, 3 nodes (2 physical cores)", 3, {}, {}),
    ("LAN 2 ms RTT, 2 nodes", 2, {"delay_ms": 1, "jitter_ms": 0.3}, {"downlink_mbps": 300}),
    ("metro 20 ms RTT, 2 nodes", 2, {"delay_ms": 10, "jitter_ms": 2}, {"downlink_mbps": 100}),
    ("metro 20 ms RTT, depth 3", 2, {"delay_ms": 10, "jitter_ms": 2}, {"downlink_mbps": 100, "depth": 3}),
    ("90 ms RTT, depth 2", 2, {"delay_ms": 45, "jitter_ms": 5}, {"downlink_mbps": 100}),
    ("90 ms RTT, depth 6", 2, {"delay_ms": 45, "jitter_ms": 5}, {"downlink_mbps": 100, "depth": 6}),
    ("25 Mbps downlink, raw pixels", 2, {"delay_ms": 10, "jitter_ms": 2}, {"downlink_mbps": 25, "depth": 3}),
    ("25 Mbps downlink, zlib pixels", 2, {"delay_ms": 10, "jitter_ms": 2}, {"downlink_mbps": 25, "depth": 3, "compress": True}),
    ("hiccups 150 ms, no hedging", 2, {"stall_every": 40, "stall_ms": 150}, {}),
    ("hiccups 150 ms, hedging", 2, {"stall_every": 40, "stall_ms": 150}, {"hedge_ms": 20}),
]


def run_scenario(name: str, nodes: int, node_options: dict, config: Config) -> dict:
    display = Display(config)
    processes = []
    for n in range(nodes):
        command = [sys.executable, "-m", "halomesh2.node", "--port", str(display.port), "--id", f"n{n + 1}",
                   "--seed", str(n + 1)]
        for key, value in node_options.items():
            command += [f"--{key.replace('_', '-')}", str(value)]
        processes.append(subprocess.Popen(command, cwd=ROOT, stdout=subprocess.DEVNULL))
    try:
        display.accept_nodes(nodes)
        display.run()
    finally:
        display.close()
        for process in processes:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
    report = display.report()
    report["scenario"] = name
    report["nodes"] = nodes
    report["network"] = node_options
    report["config"] = asdict(config)
    return report


def table(reports: list[dict]) -> str:
    lines = ["| scenario | FPS median (range) | stutters | dropped | frame latency p50/p95 ms | input→display p50/p95 ms | interval jitter ms | Mbps | KiB/frame | node busy | hedges won/sent | verified |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in reports:
        busy = " ".join(f"{v:.0%}" for v in r["node_busy"].values())
        lines.append(f"| {r['scenario']} | {r['fps_achieved']} ({r['fps_range']}) | {r['stutters']} | {r['frames_dropped']} | "
                     f"{r['frame_latency_ms'].get('p50')}/{r['frame_latency_ms'].get('p95')} | "
                     f"{r['input_to_display_ms'].get('p50')}/{r['input_to_display_ms'].get('p95')} | "
                     f"{r['frame_interval_ms'].get('stdev')} | {r['mbps']} | {r['kib_per_frame']} | {busy} | "
                     f"{r['hedges_won']}/{r['hedges_sent']} | {r['verified']}{' ABORTED' if r['aborted'] else ''} |")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="HaloMesh 2.0 distributed frame-rendering benchmark.")
    parser.add_argument("--only", default="", help="run scenarios whose name contains this text")
    parser.add_argument("--width", type=int, default=320)
    parser.add_argument("--height", type=int, default=180)
    parser.add_argument("--fps", type=float, default=30.0)
    parser.add_argument("--frames", type=int, default=90)
    parser.add_argument("--tiles", type=int, default=4)
    parser.add_argument("--repeat", type=int, default=3, help="runs per scenario; the median run is reported")
    parser.add_argument("--out", default=str(ROOT / "reports"))
    args = parser.parse_args()

    base = Config(width=args.width, height=args.height, fps=args.fps, frames=args.frames, tiles=args.tiles)
    single = []
    for _ in range(5):
        began = time.perf_counter()
        render_frame(base.width, base.height, 1.0, 0.3, base.layers)
        single.append((time.perf_counter() - began) * 1000)
    print(f"single-process render of one {base.width}x{base.height} frame: {min(single):.1f} ms "
          f"(budget at {base.fps:g} FPS: {1000 / base.fps:.1f} ms)")

    reports = []
    for name, nodes, node_options, overrides in SCENARIOS:
        if args.only and args.only not in name:
            continue
        runs = sorted((run_scenario(name, nodes, node_options, replace(base, **overrides)) for _ in range(args.repeat)),
                      key=lambda r: r["fps_achieved"])
        report = runs[len(runs) // 2]
        report["fps_range"] = f"{runs[0]['fps_achieved']}–{runs[-1]['fps_achieved']}"
        report["runs"] = [{k: r[k] for k in ("fps_achieved", "stutters", "frames_dropped", "verified")} for r in runs]
        reports.append(report)
        print(f"{name}: {report['fps_achieved']} FPS ({report['fps_range']}), {report['stutters']} stutters, "
              f"input→display p50 {report['input_to_display_ms'].get('p50')} ms, verified {report['verified']}")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    machine = {"cpu": platform.processor() or platform.machine(), "logical_cpus": os.cpu_count(),
               "python": platform.python_version(), "single_frame_ms": round(min(single), 1)}
    (out / f"halomesh2-{stamp}.json").write_text(json.dumps({"machine": machine, "reports": reports}, indent=2))
    (out / f"halomesh2-{stamp}.md").write_text(f"# HaloMesh 2.0 benchmark {stamp}\n\n{json.dumps(machine)}\n\n{table(reports)}\n")
    (out / "halomesh2-sample-frame.png").write_bytes(png(base.width, base.height, render_frame(base.width, base.height, 1.0, 0.3)))
    print()
    print(table(reports))
    print(f"\nreports written to {out}/halomesh2-{stamp}.json and .md")
    clean = all(run["verified"].split("/")[0] == run["verified"].split("/")[1] for r in reports for run in r["runs"])
    return 0 if clean and not any(r["aborted"] for r in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
