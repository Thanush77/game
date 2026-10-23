"""Worker: connects to the coordinator, asks for jobs, computes range sums, and returns them."""
from __future__ import annotations

import argparse
import os
import socket
import sys
import time

from . import protocol


def range_sum(start: int, end: int) -> int:
    return sum(range(start, end))


def connect(host: str, port: int, retry_seconds: float = 5.0) -> socket.socket:
    """Connect, retrying briefly in case the worker started before the coordinator."""
    deadline = time.monotonic() + retry_seconds
    while True:
        try:
            return socket.create_connection((host, port), timeout=2.0)
        except OSError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.1)


def run_worker(host: str, port: int, worker_id: str, fail_after: int | None = None) -> int:
    """Process jobs until the coordinator says shutdown; returns how many this worker completed.

    `fail_after` simulates a crash: after that many completed jobs, the worker takes
    one more job and drops the connection without answering.
    """
    completed = 0
    with connect(host, port) as sock:
        sock.settimeout(None)
        protocol.send(sock, {"type": "hello", "worker_id": worker_id})
        if protocol.recv(sock)["type"] != "welcome":
            raise RuntimeError("coordinator did not welcome this worker")
        while True:
            protocol.send(sock, {"type": "request"})
            reply = protocol.recv(sock)
            if reply["type"] == "shutdown":
                return completed
            if reply["type"] == "wait":
                time.sleep(reply["seconds"])
                continue
            if reply["type"] != "job":
                raise RuntimeError(f"unexpected reply {reply['type']!r}")
            if fail_after is not None and completed >= fail_after:
                return completed  # crash: leave with the job unanswered
            began = time.perf_counter()
            value = range_sum(reply["start"], reply["end"])
            protocol.send(sock, {"type": "result", "job_id": reply["job_id"], "value": value,
                                 "lease": reply["lease"], "elapsed": time.perf_counter() - began})
            acknowledgement = protocol.recv(sock)
            if acknowledgement["type"] != "ack":
                raise RuntimeError("result was not acknowledged")
            if acknowledgement.get("accepted") is True:
                completed += 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Run one HaloMesh worker.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5055)
    parser.add_argument("--id", default=f"worker-{os.getpid()}")
    parser.add_argument("--fail-after", type=int, default=None, help="simulate a crash after N jobs")
    args = parser.parse_args()
    try:
        completed = run_worker(args.host, args.port, args.id, args.fail_after)
    except (protocol.ConnectionClosed, OSError) as error:
        print(f"{args.id}: lost the coordinator ({error!r})", file=sys.stderr)
        return 1
    print(f"{args.id}: completed {completed} jobs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
