"""One-command local demo: a coordinator in this process, workers as separate OS processes.

    python3 -m halomesh.demo --workers 4 --crash 1
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from .coordinator import Coordinator, report, split_range


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a coordinator and local worker processes.")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--crash", type=int, default=1, help="how many workers crash mid-job")
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--end", type=int, default=20_000_000)
    parser.add_argument("--chunk", type=int, default=500_000)
    parser.add_argument("--lease", type=float, default=2.0)
    parser.add_argument("--timeout", type=float, default=120.0)
    args = parser.parse_args()
    if args.workers < 1 or not 0 <= args.crash < args.workers:
        parser.error("need at least one worker that does not crash")

    coordinator = Coordinator(split_range(args.start, args.end, args.chunk), lease_seconds=args.lease)
    port = coordinator.start()
    package_root = Path(__file__).resolve().parent.parent
    workers = []
    for n in range(args.workers):
        command = [sys.executable, "-m", "halomesh.worker", "--port", str(port), "--id", f"w{n + 1}"]
        if n < args.crash:
            command += ["--fail-after", "2"]
        workers.append(subprocess.Popen(command, cwd=package_root))
    try:
        finished = coordinator.wait(args.timeout)
    finally:
        for process in workers:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
        coordinator.stop()
    if not finished:
        print("timed out")
        return 1
    return report(coordinator, args.start, args.end)


if __name__ == "__main__":
    raise SystemExit(main())
