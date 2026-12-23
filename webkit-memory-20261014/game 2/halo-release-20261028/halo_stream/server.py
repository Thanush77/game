"""Render host: frame source -> encode -> fragment -> datagram. Consumes input.

Runs wherever the real GPU is. The phone never sees game state, only video.
"""
import time
from . import protocol as P
from .codec import LowLatencyEncoder


class StreamServer:
    def __init__(self, endpoint, fps=60, bitrate=15_000_000, codec="libx264",
                 fec_group=P.FEC_GROUP):
        self.ep = endpoint
        self.fps, self.bitrate, self.codec = fps, bitrate, codec
        self.fec_group = fec_group       # 0 disables parity
        self.enc = None
        self.encode_ms, self.frame_bytes = [], []
        self.input_seen = 0
        self.last_input = None
        self.intra_requests = 0
        self.fid = 0

    def start_encoder(self, width, height):
        self.enc = LowLatencyEncoder(width, height, self.fps, self.bitrate, self.codec)

    def pump_input(self):
        """Drain input; echo the timestamp so the client can time the round trip.
        Input is never queued — only the newest state matters to the game."""
        while True:
            buf = self.ep.recv()
            if buf is None:
                return
            t = P.peek_type(buf)
            if t == P.T_INPUT:
                try:
                    seq, ns, btn, lx, ly, rx, ry = P.unpack_input(buf)
                except ValueError:
                    continue
                self.input_seen += 1
                self.last_input = (seq, btn, lx, ly, rx, ry)
                self.ep.send(P.pack_ctrl(P.C_STATS, buf[4:16]))
            elif t == P.T_CTRL and buf[2] == P.C_INTRA_REQ:
                self.intra_requests += 1
                self.enc.force_keyframe()

    def send_frame(self, rgb, capture_ns):
        t0 = time.perf_counter()
        out = self.enc.encode(rgb)
        self.encode_ms.append((time.perf_counter() - t0) * 1e3)
        for data, is_key in out:
            self.frame_bytes.append(len(data))
            pkts = P.fragment(self.fid, data, capture_ns, is_key)
            for pkt in pkts:
                self.ep.send(pkt)
            if self.fec_group:
                payloads = [pk[P.VHDR.size:] for pk in pkts]
                for pkt in P.fec_packets(self.fid, payloads, capture_ns,
                                         len(data), self.fec_group):
                    self.ep.send(pkt)
            self.fid = (self.fid + 1) & 0xFFFFFFFF

    def run(self, frames, n_frames):
        """frames: pre-rendered RGB arrays (a real GPU supplies these live)."""
        period = 1.0 / self.fps
        start = time.monotonic()
        for i in range(n_frames):
            target = start + i * period
            while True:
                dt = target - time.monotonic()
                if dt <= 0:
                    break
                self.pump_input()
                time.sleep(min(dt, 0.0005))
            self.pump_input()
            self.send_frame(frames[i % len(frames)], time.monotonic_ns())
        self.ep.flush()
        for _ in range(8):
            self.ep.send(P.pack_ctrl(P.C_BYE))
            time.sleep(0.005)
