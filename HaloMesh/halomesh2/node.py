"""Render node: receives tile jobs, renders them, and sends the pixels back.

A simulated network sits between this node and the display. Each tile reaches the
renderer one one-way delay (plus jitter) after it was sent. Each result reaches the
display a one-way delay later, plus the time to serialise its bytes on this node's
uplink of `mbps`. Messages are pipelined like on a real network: many can be in
flight, order is kept, and no thread sleeps in the renderer, so the latency doesn't
steal compute time. `stall_every`/`stall_ms` make
the node an occasional straggler, the way a GC pause or a busy host would.
"""
from __future__ import annotations

import argparse
import heapq
import itertools
import os
import random
import socket
import sys
import threading
import time
import zlib

from . import wire
from .scene import render_rows


class Link:
    """One-way network model: base delay, uniform jitter, and a serialisation rate."""

    def __init__(self, delay_ms: float = 0.0, jitter_ms: float = 0.0, mbps: float = 0.0, seed: int = 1):
        self.delay = delay_ms / 1000
        self.jitter = jitter_ms / 1000
        self.rate = mbps * 1e6 / 8 if mbps > 0 else 0.0
        self.random = random.Random(seed)

    def latency(self) -> float:
        return max(0.0, self.delay + self.random.uniform(-self.jitter, self.jitter))

    def serialise(self, size: int) -> float:
        return size / self.rate if self.rate else 0.0


class _DueQueue:
    """Items released at a time; get() blocks until the earliest one is due."""

    def __init__(self):
        self._heap: list = []
        self._order = itertools.count()
        self._cond = threading.Condition()
        self.closed = False

    def put(self, due: float, item) -> None:
        with self._cond:
            heapq.heappush(self._heap, (due, next(self._order), item))
            self._cond.notify()

    def get(self):
        with self._cond:
            while True:
                if self.closed:
                    return None
                if self._heap:
                    wait = self._heap[0][0] - time.perf_counter()
                    if wait <= 0:
                        return heapq.heappop(self._heap)[2]
                    self._cond.wait(wait)
                else:
                    self._cond.wait()

    def close(self) -> None:
        with self._cond:
            self.closed = True
            self._cond.notify_all()


def run_node(host: str, port: int, node_id: str, link: Link | None = None,
             stall_every: int = 0, stall_ms: float = 0.0) -> int:
    """Serve tiles until the display says bye or disconnects; returns tiles rendered."""
    link = link or Link()
    inbox, outbox = _DueQueue(), _DueQueue()
    rendered = 0
    sock = socket.create_connection((host, port), timeout=5.0)
    sock.settimeout(None)
    wire.send(sock, {"type": "hello", "node_id": node_id})
    if wire.recv(sock)[0]["type"] != "welcome":
        raise RuntimeError("display did not welcome this node")

    def receive() -> None:
        try:
            while True:
                header, _ = wire.recv(sock)
                if header["type"] == "prepare":  # build this resolution's tables before the clock starts
                    render_rows(header["width"], header["height"], 0, 1, 0.0, 0.0)
                    outbox.put(0.0, ({"type": "ready"}, b""))
                elif header["type"] == "tile":
                    inbox.put(time.perf_counter() + link.latency(), header)
                else:
                    break
        except (wire.ConnectionClosed, OSError, ValueError):
            pass
        inbox.close()

    def transmit() -> None:
        while (item := outbox.get()) is not None:
            try:
                wire.send(sock, *item)
            except OSError:
                return

    threads = [threading.Thread(target=receive, daemon=True), threading.Thread(target=transmit, daemon=True)]
    for thread in threads:
        thread.start()
    link_free = last_arrival = 0.0
    try:
        while (job := inbox.get()) is not None:
            began = time.perf_counter()
            pixels = render_rows(job["width"], job["height"], job["y0"], job["y1"], job["t"], job["angle"], job["layers"])
            rendered += 1
            if stall_every and rendered % stall_every == 0:
                time.sleep(stall_ms / 1000)
            raw = len(pixels)
            if job["compress"]:
                pixels = zlib.compress(pixels, 1)
            done = time.perf_counter()
            render_ms = (done - began) * 1000
            # Serialise on the uplink one result at a time, then propagate; arrivals stay in order.
            link_free = max(done, link_free) + link.serialise(len(pixels))
            last_arrival = max(link_free + link.latency(), last_arrival)
            outbox.put(last_arrival, ({"type": "result", "frame": job["frame"], "tile": job["tile"], "render_ms": render_ms,
                              "raw": raw, "compressed": bool(job["compress"])}, pixels))
    finally:
        outbox.close()
        threads[1].join(timeout=1.0)
        sock.close()
    return rendered


def main() -> int:
    parser = argparse.ArgumentParser(description="Run one HaloMesh 2.0 render node.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5065)
    parser.add_argument("--id", default=f"node-{os.getpid()}")
    parser.add_argument("--delay-ms", type=float, default=0.0, help="simulated one-way network delay")
    parser.add_argument("--jitter-ms", type=float, default=0.0, help="uniform +/- jitter on each one-way trip")
    parser.add_argument("--mbps", type=float, default=0.0, help="simulated link rate for results (0 = unlimited)")
    parser.add_argument("--stall-every", type=int, default=0, help="stall after every Nth tile")
    parser.add_argument("--stall-ms", type=float, default=0.0)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    try:
        rendered = run_node(args.host, args.port, args.id, Link(args.delay_ms, args.jitter_ms, args.mbps, args.seed),
                            args.stall_every, args.stall_ms)
    except (wire.ConnectionClosed, OSError) as error:
        print(f"{args.id}: lost the display ({error!r})", file=sys.stderr)
        return 1
    print(f"{args.id}: rendered {rendered} tiles")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
