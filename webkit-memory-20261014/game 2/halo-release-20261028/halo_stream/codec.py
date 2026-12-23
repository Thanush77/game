"""Low-latency H.264/HEVC encode and decode.

Every option here exists to remove a frame of latency:

  tune=zerolatency   disables lookahead and the frame-reorder buffer
  bf=0               no B-frames; a B-frame needs a *future* frame, so even one
                     costs a full frame interval of delay
  intra-refresh=1    replaces periodic IDR keyframes with a refresh wave spread
                     over g frames. A 720p IDR is ~100 kB and blows the bitrate
                     budget for that frame, which shows up as a visible hitch
                     every two seconds; a refresh wave costs a few kB per frame.
  thread_type=SLICE  slice threading emits output for frame N as soon as frame N
                     is done. Frame threading would hold several frames in
                     flight and add latency proportional to thread count.
"""
import time
from fractions import Fraction
import av
from av.video.frame import PictureType
import numpy as np


class LowLatencyEncoder:
    def __init__(self, width, height, fps=60, bitrate=15_000_000,
                 codec="libx264", intra_refresh=False, gop_seconds=0.5):
        self.w, self.h, self.fps = width, height, fps
        self.codec_name = codec
        self.ctx = av.CodecContext.create(codec, "w")
        self.ctx.width, self.ctx.height = width, height
        self.ctx.pix_fmt = "yuv420p"
        self.ctx.framerate = Fraction(fps, 1)
        self.ctx.time_base = Fraction(1, fps)
        self.ctx.bit_rate = bitrate
        g = max(1, int(fps * gop_seconds))
        if codec.startswith("lib"):            # software x264 / x265
            opts = {"tune": "zerolatency", "preset": "ultrafast",
                    "bf": "0", "g": str(g),
                    "rc-lookahead": "0", "sliced-threads": "1"}
            if intra_refresh:
                opts["intra-refresh"] = "1"
        elif "nvenc" in codec:                  # NVIDIA hardware encoder
            # The 120 fps path. p1 is NVENC's fastest preset, "ull" is
            # ultra-low-latency tuning: no lookahead, no B-frames, and the
            # encoder returns each frame before the next is submitted.
            # zerolatency=1 disables the internal reorder/delay buffer.
            opts = {"preset": "p1", "tune": "ull", "zerolatency": "1",
                    "delay": "0", "rc": "cbr", "g": str(g), "bf": "0"}
        else:                                   # VideoToolbox hardware encoder
            opts = {"realtime": "1", "allow_sw": "0", "g": str(g),
                    "prio_speed": "1"}
        self.ctx.options = opts
        self.ctx.open()
        self.hardware = not codec.startswith("lib")
        self.intra_refresh = intra_refresh and codec.startswith("lib")
        self._pts = 0
        self._force_key = False
        self.refresh_requests = 0

    def force_keyframe(self):
        """Recover the reference chain after unrecoverable loss.

        With intra-refresh enabled x264 emits no IDRs at all — recovery is the
        rolling refresh wave, which arrives within `g` frames. Forcing a picture
        type here would be ignored at best, so the request is only counted. With
        intra-refresh off, the next frame is encoded as a real IDR.
        """
        self.refresh_requests += 1
        if not self.intra_refresh:
            self._force_key = True

    def encode(self, rgb):
        """rgb: (H,W,3) uint8 -> list of (bytes, is_key). Never buffers frames."""
        frame = av.VideoFrame.from_ndarray(np.ascontiguousarray(rgb), format="rgb24")
        frame = frame.reformat(format="yuv420p")
        frame.pts = self._pts
        frame.time_base = Fraction(1, self.fps)
        if self._force_key:
            frame.pict_type = PictureType.I
            self._force_key = False
        self._pts += 1
        return [(bytes(p), bool(p.is_keyframe)) for p in self.ctx.encode(frame)]

    def close(self):
        try:
            self.ctx.encode(None)
        except Exception:
            pass


class LowLatencyDecoder:
    def __init__(self, codec="h264"):
        self.ctx = av.CodecContext.create(codec, "r")
        self.ctx.thread_type = "SLICE"
        self.ctx.open()

    def decode(self, data):
        """Returns list of (H,W,3) uint8 arrays — normally exactly one."""
        pkt = av.Packet(data)
        return [f.to_ndarray(format="rgb24") for f in self.ctx.decode(pkt)]
