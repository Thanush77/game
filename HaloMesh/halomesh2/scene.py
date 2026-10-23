"""Deterministic test scene: a vortex of light in the HALLOW palette, rendered on the CPU.

Any rows of any frame can be rendered by any node and must come out byte-identical, so a
frame assembled from many nodes can be checked against `render_frame`. `layers` adds
extra shading work per pixel to model heavier scenes. Input (a stick angle) turns the vortex.
"""
from __future__ import annotations

import math
import struct
import zlib
from functools import lru_cache

TABLE = 1024
MASK = TABLE - 1
_SIN = [int(127 * (1 + math.sin(2 * math.pi * i / TABLE))) for i in range(TABLE)]  # 0...254


def _palette() -> list[bytes]:
    stops = [(0.0, (0, 0, 0)), (0.35, (8, 20, 64)), (0.62, (46, 107, 255)), (0.82, (64, 153, 255)), (1.0, (209, 235, 255))]
    out = []
    for i in range(256):
        x = i / 255
        for (x0, c0), (x1, c1) in zip(stops, stops[1:]):
            if x <= x1:
                k = (x - x0) / (x1 - x0)
                out.append(bytes(round(a + (b - a) * k) for a, b in zip(c0, c1)))
                break
    return out


_PALETTE = _palette()


@lru_cache(maxsize=4)
def _tables(width: int, height: int) -> tuple[list[int], list[int], list[int]]:
    """Per-pixel spiral phase, ring phase and glow, computed once per resolution."""
    arms, rings, glow = [], [], []
    for y in range(height):
        ny = (y - height * 0.5) / height
        for x in range(width):
            nx = (x - width * 0.5) / height
            r = math.hypot(nx, ny) + 1e-3
            theta = math.atan2(ny, nx)
            arms.append(int((3 * theta / (2 * math.pi) + 1.1 * math.log(r)) * TABLE))
            rings.append(int(r * 6 * TABLE))
            glow.append(int(255 * max(0.0, min(1.0, 1.25 - 1.1 * r)) ** 1.5))
    return arms, rings, glow


def phases(t: float, angle: float) -> tuple[int, int]:
    """Frame-wide phase shifts: the vortex turns with time and with the stick angle."""
    return int((0.35 * t + 3 * angle / (2 * math.pi)) * TABLE), int(-0.9 * t * TABLE)


def render_rows(width: int, height: int, y0: int, y1: int, t: float, angle: float, layers: int = 0) -> bytes:
    """RGB bytes for rows [y0, y1) of the frame at time t with stick angle `angle`."""
    arms, rings, glow = _tables(width, height)
    lo, hi = y0 * width, y1 * width
    a, b, g = arms[lo:hi], rings[lo:hi], glow[lo:hi]
    s1, s2 = phases(t, angle)
    S = _SIN
    v = [S[(p + s1) & MASK] + S[(q + s2) & MASK] for p, q in zip(a, b)]
    for j in range(1, layers + 1):
        shift = s1 * (j + 1) + 331 * j
        v = [x + S[((p << j) + shift) & MASK] for x, p in zip(v, a)]
    div = 254 * (2 + layers)
    P = _PALETTE
    return b"".join([P[x * k // div] for x, k in zip(v, g)])


def render_frame(width: int, height: int, t: float, angle: float, layers: int = 0) -> bytes:
    return render_rows(width, height, 0, height, t, angle, layers)


def png(width: int, height: int, rgb: bytes) -> bytes:
    """Minimal RGB PNG encoder (standard library only)."""
    stride = width * 3
    raw = b"".join(b"\x00" + rgb[y * stride:(y + 1) * stride] for y in range(height))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
