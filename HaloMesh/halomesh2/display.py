"""Display: the thin client (the iPhone's role). It owns the vsync clock, samples input, asks
render nodes for each frame's tiles, assembles them, and presents frames in order.

Per vsync the display presents the newest frame whose tiles have all arrived, dropping any
older frame it skipped (a stale frame would only add input lag); if none is ready it repeats
the last one (a stutter). Then, if fewer than `depth` frames are in flight, it samples the
stick and issues the next frame. Every timestamp lands in a FrameRecord, so the
report is measured, not modelled.
"""
from __future__ import annotations

import hashlib
import math
import socket
import statistics
import threading
import time
import zlib
from dataclasses import dataclass, field

from . import wire
from .scene import render_frame


@dataclass
class Config:
    width: int = 320
    height: int = 180
    fps: float = 30.0
    frames: int = 90
    tiles: int = 4          # horizontal strips per frame
    depth: int = 2          # frames in flight (issued, not yet shown)
    layers: int = 0         # extra shading work per pixel
    compress: bool = False  # zlib level 1 on node -> display pixels
    hedge_ms: float = 0.0   # re-send a tile to an idle node once it is this late and 2x the median (0 = off)
    downlink_mbps: float = 0.0  # the display's own link, shared by all nodes (0 = unlimited)
    verify_every: int = 30  # check every Nth frame (and the last) against a reference render
    stall_timeout: float = 10.0


def stick(t: float) -> float:
    """Simulated player input: the stick sweeps back and forth twice a second."""
    return 1.2 * math.sin(2 * math.pi * 0.5 * t)


@dataclass
class FrameRecord:
    index: int
    issue_vsync: int
    issue_time: float
    t: float
    angle: float
    tiles_left: int
    keep: bool
    pixels: list = field(default_factory=list)
    complete_time: float | None = None
    display_vsync: int | None = None
    display_time: float | None = None
    dropped: bool = False
    wire_bytes: int = 0
    digest: str | None = None


class Display:
    def __init__(self, config: Config, host: str = "127.0.0.1", port: int = 0):
        self.config = config
        self._listener = socket.create_server((host, port))
        self.port = self._listener.getsockname()[1]
        self._nodes: list[socket.socket] = []
        self._names: list[str] = []
        self._lock = threading.Condition()
        self._outstanding: list[set] = []          # per node: tile keys sent and not answered
        self._sent: dict[tuple, tuple[float, list[int]]] = {}  # tile key -> (first send, nodes)
        self.records: list[FrameRecord] = []
        self.render_ms: list[float] = []
        self.tile_latency_ms: list[float] = []
        self.hedges_sent = 0
        self.hedges_won = 0
        self.wasted_bytes = 0
        self.decode_ms = 0.0
        self.aborted = False
        self._downlink_free = 0.0

    # Nodes

    def accept_nodes(self, count: int, timeout: float = 15.0) -> None:
        self._listener.settimeout(timeout)
        while len(self._nodes) < count:
            conn, _ = self._listener.accept()
            conn.settimeout(None)
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            hello, _ = wire.recv(conn)
            if hello["type"] != "hello":
                conn.close()
                continue
            wire.send(conn, {"type": "welcome"})
            wire.send(conn, {"type": "prepare", "width": self.config.width, "height": self.config.height})
            if wire.recv(conn)[0]["type"] != "ready":
                conn.close()
                continue
            index = len(self._nodes)
            self._nodes.append(conn)
            self._names.append(str(hello.get("node_id", f"node{index}")))
            self._outstanding.append(set())
            self.render_ms.append(0.0)
            threading.Thread(target=self._reader, args=(index, conn), daemon=True).start()

    def close(self) -> None:
        for conn in self._nodes:
            try:
                wire.send(conn, {"type": "bye"})
            except OSError:
                pass
        time.sleep(0.2)
        for conn in self._nodes:
            conn.close()
        self._listener.close()

    def _reader(self, index: int, conn: socket.socket) -> None:
        try:
            while True:
                header, payload = wire.recv(conn)
                arrived = time.perf_counter()
                size = len(payload)
                if header.get("compressed"):
                    began = time.perf_counter()
                    payload = zlib.decompress(payload)
                    self.decode_ms += (time.perf_counter() - began) * 1000
                self._on_result(index, header, payload, size, arrived)
        except (wire.ConnectionClosed, OSError, ValueError):
            pass

    def _on_result(self, index: int, header: dict, pixels: bytes, size: int, arrived: float) -> None:
        key = (header["frame"], header["tile"])
        with self._lock:
            if self.config.downlink_mbps > 0:
                # Every node's pixels share the display's one downlink: queue behind earlier arrivals.
                self._downlink_free = max(arrived, self._downlink_free) + size * 8 / (self.config.downlink_mbps * 1e6)
                arrived = self._downlink_free
            self._outstanding[index].discard(key)
            self.render_ms[index] += header["render_ms"]
            record = self.records[key[0]]
            sent = self._sent.pop(key, None)
            if sent is None:  # the other copy of a hedged tile already arrived
                self.wasted_bytes += size
                return
            first_sent, holders = sent
            if len(holders) > 1 and holders[0] != index:
                self.hedges_won += 1
            self.tile_latency_ms.append((arrived - first_sent) * 1000)
            record.wire_bytes += size
            if record.keep:
                record.pixels[key[1]] = pixels
            record.tiles_left -= 1
            if record.tiles_left == 0:
                record.complete_time = arrived
                if record.keep:
                    record.digest = hashlib.sha256(b"".join(record.pixels)).hexdigest()
                    record.pixels = []
            self._lock.notify_all()

    # Frames

    def _rows(self, tile: int) -> tuple[int, int]:
        h, n = self.config.height, self.config.tiles
        return tile * h // n, (tile + 1) * h // n

    def _send_tile(self, record: FrameRecord, tile: int, node: int) -> None:
        y0, y1 = self._rows(tile)
        c = self.config
        wire.send(self._nodes[node], {"type": "tile", "frame": record.index, "tile": tile, "y0": y0, "y1": y1,
                                      "width": c.width, "height": c.height, "t": record.t, "angle": record.angle,
                                      "layers": c.layers, "compress": c.compress})
        self._outstanding[node].add((record.index, tile))

    def _issue(self, index: int, vsync: int, now: float) -> None:
        c = self.config
        t = vsync / c.fps
        keep = index % c.verify_every == 0 or index == c.frames - 1
        record = FrameRecord(index, vsync, now, t, stick(t), c.tiles, keep, [None] * c.tiles if keep else [])
        self.records.append(record)
        for tile in range(c.tiles):
            node = min(range(len(self._nodes)), key=lambda n: len(self._outstanding[n]))
            self._sent[(index, tile)] = (now, [node])
            self._send_tile(record, tile, node)

    def _hedge(self, now: float) -> None:
        """Give a late tile a second copy on the least-busy other node; the first answer wins.

        A tile is late once it is older than `hedge_ms` and twice the median tile latency, so
        tiles that are merely queued behind normal work are left alone.
        """
        typical = percentile(self.tile_latency_ms, 50) if len(self.tile_latency_ms) >= 8 else 0.0
        limit = max(self.config.hedge_ms, 2 * typical) / 1000
        for key, (first_sent, holders) in list(self._sent.items()):
            if len(holders) > 1 or now - first_sent <= limit or len(self._nodes) < 2:
                continue
            node = min((n for n in range(len(self._nodes)) if n != holders[0]), key=lambda n: len(self._outstanding[n]))
            holders.append(node)
            self._send_tile(self.records[key[0]], key[1], node)
            self.hedges_sent += 1

    def run(self) -> None:
        c = self.config
        period = 1 / c.fps
        start = time.perf_counter() + 0.05
        issued, settled, vsync = 0, 0, 0   # frames below `settled` were shown or dropped
        last_progress = start
        while settled < c.frames:
            due = start + vsync * period
            while (now := time.perf_counter()) < due:
                if c.hedge_ms > 0:
                    with self._lock:
                        self._hedge(now)
                time.sleep(min(0.001, due - now))
            with self._lock:
                ready = [i for i in range(settled, issued)
                         if self.records[i].complete_time is not None and self.records[i].complete_time <= due]
                if ready:
                    for i in range(settled, ready[-1]):
                        self.records[i].dropped = True
                    record = self.records[ready[-1]]
                    record.display_vsync, record.display_time = vsync, due
                    settled = ready[-1] + 1
                    last_progress = due
                if issued < c.frames and issued - settled < c.depth:
                    self._issue(issued, vsync, due)
                    issued += 1
            if due - last_progress > c.stall_timeout:
                self.aborted = True
                break
            vsync += 1

    # Results

    def verify(self) -> tuple[int, int]:
        """Compare kept frames with a single-process reference render. Returns (checked, matching)."""
        c = self.config
        checked = matching = 0
        for record in self.records:
            if record.digest is None:
                continue
            reference = render_frame(c.width, c.height, record.t, record.angle, c.layers)
            checked += 1
            matching += hashlib.sha256(reference).hexdigest() == record.digest
        return checked, matching

    def report(self) -> dict:
        c = self.config
        shown = [r for r in self.records if r.display_time is not None]
        period_ms = 1000 / c.fps
        intervals = [(b.display_time - a.display_time) * 1000 for a, b in zip(shown, shown[1:])]
        span = shown[-1].display_time - shown[0].display_time if len(shown) > 1 else 0.0
        wall = (shown[-1].display_time - self.records[0].issue_time) if shown else 0.0
        frame_latency = [(r.complete_time - r.issue_time) * 1000 for r in shown]
        input_to_display = [(r.display_time - r.issue_time) * 1000 for r in shown]
        checked, matching = self.verify()
        total_bytes = sum(r.wire_bytes for r in self.records)
        return {
            "frames_shown": len(shown),
            "frames_dropped": sum(r.dropped for r in self.records),
            "aborted": self.aborted,
            "fps_target": c.fps,
            "fps_achieved": round((len(shown) - 1) / span, 2) if span else 0.0,
            "stutters": sum(max(0, round(i / period_ms) - 1) for i in intervals),
            "frame_interval_ms": summary(intervals),
            "frame_latency_ms": summary(frame_latency),
            "input_to_display_ms": summary(input_to_display),
            "tile_latency_ms": summary(self.tile_latency_ms),
            "kib_per_frame": round(total_bytes / max(len(self.records), 1) / 1024, 1),
            "mbps": round(total_bytes * 8 / wall / 1e6, 2) if wall else 0.0,
            "node_busy": {name: round(ms / 1000 / wall, 2) if wall else 0.0 for name, ms in zip(self._names, self.render_ms)},
            "decode_ms_per_frame": round(self.decode_ms / max(len(shown), 1), 2),
            "hedges_sent": self.hedges_sent,
            "hedges_won": self.hedges_won,
            "wasted_kib": round(self.wasted_bytes / 1024, 1),
            "verified": f"{matching}/{checked}",
        }


def percentile(values: list[float], p: float) -> float:
    """Nearest-rank percentile."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p / 100 * len(ordered)) - 1)]


def summary(values: list[float]) -> dict:
    if not values:
        return {}
    return {"p50": round(percentile(values, 50), 1), "p95": round(percentile(values, 95), 1),
            "p99": round(percentile(values, 99), 1), "max": round(max(values), 1),
            "stdev": round(statistics.pstdev(values), 2)}
