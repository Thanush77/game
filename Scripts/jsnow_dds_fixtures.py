# SPDX-License-Identifier: GPL-3.0-or-later
"""Owned DDS test assets, constructed from documented layouts; no game data."""
import struct


def dds(width, height, blocks, fourcc=b"DXT1", dxgi=None, alpha=0):
    header = [0] * 31
    header[0:7] = [124, 0x81007 | (0x20000 if len(blocks) > 1 else 0), height, width, len(blocks[0]), 0, len(blocks)]
    header[18:21] = [32, 4, int.from_bytes(b"DX10" if dxgi is not None else fourcc, "little")]
    header[26] = 0x1000 | (0x400008 if len(blocks) > 1 else 0)
    extra = struct.pack("<5I", dxgi, 3, 0, 1, alpha) if dxgi is not None else b""
    return b"DDS " + struct.pack("<31I", *header) + extra + b"".join(blocks)


def bc7_solid():
    # Mode6: identical RGBAP endpoints (255,1,1,255); all indices select endpoint0.
    fields = [(0x40, 7)] + [(v, 7) for v in (127, 127, 0, 0, 0, 0, 127, 127)] + [(1, 1), (1, 1), (0, 3)] + [(0, 4)] * 15
    value = shift = 0
    for v, bits in fields:
        value |= v << shift; shift += bits
    if shift != 128: raise ValueError("BC7 fixture layout")
    return value.to_bytes(16, "little")


def upload_texture():
    block = struct.pack("<HHI", 0xf800, 0x001f, 0xe4e4e4e4)
    return dds(8, 8, [block * 4, block, block, block])
