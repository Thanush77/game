"""Phone-side client: datagram -> reassemble -> decode -> frame sink.

The reference implementation of the wire protocol. ios/HaloClient.swift speaks
exactly this protocol using VideoToolbox for decode and Metal for display.
"""
import time, select
from . import protocol as P
from .codec import LowLatencyDecoder


class StreamClient:
    def __init__(self, endpoint, codec="h264", loss_recovery=True):
        self.ep = endpoint
        self.re = P.Reassembler()
        self.dec = LowLatencyDecoder(codec)
        self.loss_recovery = loss_recovery
        self.e2e_ms, self.decode_ms, self.frame_sizes = [], [], []
        self.arrival_ms = []   # wall-clock arrival, for frame-pacing jitter
        self.input_rtt_ms = []
        self.seq = 0
        self.decode_errors = 0
        self._last_lost = 0
        self.started = False        # no input before the stream is actually up

    def send_input(self, buttons=0, lx=0, ly=0, rx=0, ry=0):
        self.seq += 1
        self.ep.send(P.pack_input(self.seq, time.monotonic_ns(),
                                  buttons, lx, ly, rx, ry))

    def run(self, timeout=30.0, input_hz=250):
        deadline = time.monotonic() + timeout
        next_input = time.monotonic()
        while time.monotonic() < deadline:
            now = time.monotonic()
            # A real client sends no input until the first frame has arrived;
            # timing input against a host that is still warming up measures the
            # warmup, not the link.
            if self.started and now >= next_input:
                self.send_input(buttons=1, lx=1000, ly=-500)
                next_input = now + 1.0 / input_hz
            # Wake the instant a datagram lands, or when the next input is due.
            wait = max(0.0, min(next_input - time.monotonic(), 0.002))
            if not select.select([self.ep], [], [], wait)[0]:
                continue
            while True:
                buf = self.ep.recv()
                if buf is None:
                    break
                if not self._handle(buf):
                    return

    def _handle(self, buf):
        """Returns False when the stream ends."""
        t = P.peek_type(buf)
        if t == P.T_VIDEO or t == P.T_FEC:
            # Parity must reach the reassembler too, or FEC silently does nothing.
            done = self.re.add(buf)
            # A dropped frame means the decoder's reference chain is broken;
            # ask for a refresh rather than showing corruption until the next GOP.
            if self.loss_recovery and self.re.lost > self._last_lost:
                self._last_lost = self.re.lost
                self.ep.send(P.pack_ctrl(P.C_INTRA_REQ))
            if done:
                fid, data, cap_ns, is_key = done
                t0 = time.perf_counter()
                try:
                    imgs = self.dec.decode(data)
                except Exception:
                    self.decode_errors += 1
                    return True
                dms = (time.perf_counter() - t0) * 1e3
                if imgs:
                    self.started = True
                    self.arrival_ms.append(time.monotonic() * 1e3)
                    self.decode_ms.append(dms)
                    self.frame_sizes.append(len(data))
                    self.e2e_ms.append((time.monotonic_ns() - cap_ns) / 1e6)
        elif t == P.T_CTRL:
            if buf[2] == P.C_BYE:
                return False
            if buf[2] == P.C_STATS and len(buf) >= 16:
                sent_ns = int.from_bytes(buf[8:16], "big")
                self.input_rtt_ms.append((time.monotonic_ns() - sent_ns) / 1e6)
        return True
