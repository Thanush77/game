"""HaloMesh 2.0 checks. Run from HaloMesh/: python3 -m unittest -v

Timing assertions are one-sided bounds that physics guarantees (a link can't beat its
bandwidth, a frame can't arrive before its round trip), so they hold on a busy machine.
"""
from __future__ import annotations

import socket
import struct
import subprocess
import sys
import threading
import unittest
import zlib
from pathlib import Path

from halomesh2 import wire
from halomesh2.display import Config, Display, percentile
from halomesh2.node import Link, run_node
from halomesh2.scene import png, render_frame, render_rows

ROOT = Path(__file__).resolve().parent.parent


def run_display(config: Config, nodes: list[dict], silent_nodes: int = 0) -> Display:
    """Run a display against real node processes (options per node) plus nodes that never answer."""
    display = Display(config)
    processes = []
    for n, options in enumerate(nodes):
        command = [sys.executable, "-m", "halomesh2.node", "--port", str(display.port), "--id", f"n{n}"]
        for key, value in options.items():
            command += [f"--{key.replace('_', '-')}", str(value)]
        processes.append(subprocess.Popen(command, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    silent = []
    for n in range(silent_nodes):
        def black_hole(index=n):
            sock = socket.create_connection(("127.0.0.1", display.port))
            silent.append(sock)
            wire.send(sock, {"type": "hello", "node_id": f"silent{index}"})
            wire.recv(sock)  # welcome
            wire.recv(sock)  # prepare
            wire.send(sock, {"type": "ready"})
            try:
                while wire.recv(sock)[0]["type"] == "tile":
                    pass  # accept work, never answer
            except (wire.ConnectionClosed, OSError):
                pass
        threading.Thread(target=black_hole, daemon=True).start()
    try:
        display.accept_nodes(len(nodes) + silent_nodes)
        display.run()
    finally:
        display.close()
        for sock in silent:
            sock.close()
        for process in processes:
            process.wait(timeout=10)
    return display


class WireTests(unittest.TestCase):
    def test_round_trip_with_payload_larger_than_socket_buffer(self):
        a, b = socket.socketpair()
        body = bytes(range(256)) * 2000  # 512 KB: arrives in many pieces
        with a, b:
            sender = threading.Thread(target=wire.send, args=(a, {"type": "result", "frame": 1}, body))
            sender.start()
            header, payload = wire.recv(b)
            sender.join(timeout=5)
            self.assertEqual(header, {"type": "result", "frame": 1})
            self.assertEqual(payload, body)

    def test_rejects_malformed_and_detects_close(self):
        a, b = socket.socketpair()
        with b:
            a.sendall(struct.pack(">II", 2, 0) + b"[]")
            with self.assertRaises(ValueError):
                wire.recv(b)
            a.close()
            with self.assertRaises(wire.ConnectionClosed):
                wire.recv(b)


class SceneTests(unittest.TestCase):
    def test_any_row_split_reassembles_the_frame(self):
        frame = render_frame(96, 54, 1.25, 0.4, layers=1)
        self.assertEqual(len(frame), 96 * 54 * 3)
        for cuts in ([0, 54], [0, 1, 20, 54], [0, 13, 27, 40, 54]):
            parts = b"".join(render_rows(96, 54, a, b, 1.25, 0.4, 1) for a, b in zip(cuts, cuts[1:]))
            self.assertEqual(parts, frame)

    def test_input_and_time_change_the_picture_deterministically(self):
        a = render_frame(64, 36, 0.5, 0.0)
        self.assertEqual(a, render_frame(64, 36, 0.5, 0.0))
        self.assertNotEqual(a, render_frame(64, 36, 0.5, 0.8))
        self.assertNotEqual(a, render_frame(64, 36, 0.6, 0.0))

    def test_png_is_well_formed(self):
        data = png(8, 4, render_frame(8, 4, 0, 0))
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        width, height = struct.unpack(">II", data[16:24])
        self.assertEqual((width, height), (8, 4))
        length = struct.unpack(">I", data[33:37])[0]
        raw = zlib.decompress(data[41:41 + length])
        self.assertEqual(len(raw), 4 * (1 + 8 * 3))


class ModelTests(unittest.TestCase):
    def test_link_model(self):
        link = Link(delay_ms=10, jitter_ms=4, mbps=8)
        self.assertAlmostEqual(link.serialise(1_000_000), 1.0)
        samples = [link.latency() for _ in range(500)]
        self.assertTrue(all(0.006 - 1e-9 <= s <= 0.014 + 1e-9 for s in samples))
        self.assertEqual(Link().serialise(10**9), 0.0)

    def test_percentile_nearest_rank(self):
        values = list(range(1, 101))
        self.assertEqual(percentile(values, 50), 50)
        self.assertEqual(percentile(values, 95), 95)
        self.assertEqual(percentile(values, 100), 100)


class FramePipelineTests(unittest.TestCase):
    def test_distributed_frames_match_reference_render(self):
        display = run_display(Config(width=96, height=54, fps=30, frames=40, tiles=6, verify_every=5), [{}, {}])
        report = display.report()
        self.assertFalse(report["aborted"])
        self.assertEqual(report["frames_shown"] + report["frames_dropped"], 40)
        checked, matching = map(int, report["verified"].split("/"))
        self.assertGreaterEqual(checked, 5)
        self.assertEqual(checked, matching)

    def test_compressed_frames_match_and_use_fewer_bytes(self):
        display = run_display(Config(width=96, height=54, frames=20, compress=True, verify_every=4), [{}])
        report = display.report()
        checked, matching = map(int, report["verified"].split("/"))
        self.assertEqual(checked, matching)
        self.assertLess(report["kib_per_frame"], 96 * 54 * 3 / 1024)

    def test_downlink_caps_frame_rate(self):
        # 64x36 raw = 6912 bytes = 55.3 kbit per frame; a 1 Mbps downlink carries at most ~18 frames/s.
        display = run_display(Config(width=64, height=36, fps=60, frames=40, depth=3, downlink_mbps=1.0), [{}, {}])
        report = display.report()
        self.assertLessEqual(report["fps_achieved"], 19.5)
        self.assertEqual(report["verified"].split("/")[0], report["verified"].split("/")[1])

    def test_round_trip_sets_a_latency_floor(self):
        # 30 ms each way: no frame can be shown sooner than 60 ms after its input.
        display = run_display(Config(width=64, height=36, fps=60, frames=20, depth=2), [{"delay_ms": 30}])
        report = display.report()
        self.assertGreaterEqual(report["frame_latency_ms"]["p50"], 60)
        self.assertGreaterEqual(min(r.display_time - r.issue_time for r in display.records if r.display_time) * 1000, 60)

    def test_hedging_rescues_tiles_held_by_a_dead_node(self):
        config = Config(width=64, height=36, fps=30, frames=20, tiles=4, hedge_ms=30, stall_timeout=3.0)
        report = run_display(config, [{}], silent_nodes=1).report()
        self.assertFalse(report["aborted"])
        self.assertGreater(report["hedges_won"], 0)
        self.assertEqual(report["verified"].split("/")[0], report["verified"].split("/")[1])

    def test_without_hedging_a_dead_node_stalls_the_stream(self):
        config = Config(width=64, height=36, fps=30, frames=20, tiles=4, stall_timeout=1.0)
        report = run_display(config, [{}], silent_nodes=1).report()
        self.assertTrue(report["aborted"])


class NodeTests(unittest.TestCase):
    def test_node_renders_and_stops_on_bye(self):
        server = socket.create_server(("127.0.0.1", 0))
        port = server.getsockname()[1]
        result: dict = {}
        thread = threading.Thread(target=lambda: result.setdefault("n", run_node("127.0.0.1", port, "t")), daemon=True)
        thread.start()
        conn, _ = server.accept()
        with conn, server:
            self.assertEqual(wire.recv(conn)[0]["type"], "hello")
            wire.send(conn, {"type": "welcome"})
            wire.send(conn, {"type": "prepare", "width": 32, "height": 18})
            self.assertEqual(wire.recv(conn)[0]["type"], "ready")
            wire.send(conn, {"type": "tile", "frame": 0, "tile": 0, "y0": 0, "y1": 9, "width": 32, "height": 18,
                             "t": 0.5, "angle": 0.1, "layers": 0, "compress": False})
            header, pixels = wire.recv(conn)
            self.assertEqual((header["frame"], header["tile"], header["raw"]), (0, 0, 32 * 9 * 3))
            self.assertEqual(pixels, render_rows(32, 18, 0, 9, 0.5, 0.1))
            wire.send(conn, {"type": "bye"})
            thread.join(timeout=5)
        self.assertEqual(result.get("n"), 1)


if __name__ == "__main__":
    unittest.main()
