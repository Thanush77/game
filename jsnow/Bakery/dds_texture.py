# SPDX-License-Identifier: GPL-3.0-or-later
"""Strict bounded 2D DDS color-texture intake for one-time Mac preparation.

Original blocks/mip levels are retained; BC decoding uses pinned bcdec, not an
approximate reimplementation. No archive extraction or game material inference.
"""
import struct
import zlib

RECIPE = "dds-bc1237-mips-astc-two-profiles-4x4-thorough-v1"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


class UnsupportedDDS(ValueError):
    """Well-identified input needs another explicit format/resource recipe."""


def parse(data):
    require(len(data) >= 128 and data[:4] == b"DDS ", "DDS header truncated/signature")
    h = struct.unpack_from("<31I", data, 4)
    require(h[0] == 124 and h[18] == 32, "DDS structure size")
    flags, height, width, pitch, depth, mip = h[1:7]
    require(flags & 0x1007 == 0x1007 and h[26] & 0x1000, "DDS required fields")
    require(1 <= width <= 4096 and 1 <= height <= 4096, "DDS dimensions exceed worker bound")
    if depth not in (0, 1) or flags & 0x800000 or h[27]:
        raise UnsupportedDDS("DDS cube/volume resources require another recipe")
    pf, fourcc = h[19], struct.pack("<I", h[20])
    if pf & 4 != 4 or pf & ~5:
        raise UnsupportedDDS("DDS pixel layout requires another recipe")
    offset = 128
    color, alpha = "unspecified", "unspecified"
    if fourcc == b"DX10":
        require(len(data) >= 148, "DDS DX10 header truncated")
        dxgi, dimension, misc, array, alpha_flags = struct.unpack_from("<5I", data, 128)
        if dimension != 3 or array != 1 or misc:
            raise UnsupportedDDS("DDS arrays/cubes/non-2D resources require another recipe")
        formats = {71: ("BC1", "linear"), 72: ("BC1", "srgb"),
                   74: ("BC2", "linear"), 75: ("BC2", "srgb"),
                   77: ("BC3", "linear"), 78: ("BC3", "srgb"),
                   98: ("BC7", "linear"), 99: ("BC7", "srgb")}
        if dxgi not in formats:
            raise UnsupportedDDS("DDS DXGI format requires another recipe")
        require(alpha_flags in (0, 1, 2, 3, 4), "DDS alpha mode/reserved bits")
        alpha = ("unspecified", "straight", "premultiplied", "opaque", "custom")[alpha_flags]
        fmt, color = formats[dxgi]; offset = 148
    else:
        formats = {b"DXT1": "BC1", b"DXT3": "BC2", b"DXT5": "BC3"}
        if fourcc not in formats:
            raise UnsupportedDDS("DDS FourCC requires another recipe")
        fmt = formats[fourcc]
    count = mip or 1
    require(not (flags & 0x20000) or mip > 0, "DDS mip-count flag without count")
    require(1 <= count <= max(width, height).bit_length(), "DDS mip count")
    stride = 8 if fmt == "BC1" else 16
    top_bytes = ((width + 3) // 4) * ((height + 3) // 4) * stride
    require(not flags & 8 and (not flags & 0x80000 or pitch == top_bytes), "DDS compressed pitch/linear size")
    levels = []
    for level in range(count):
        w, ht = max(1, width >> level), max(1, height >> level)
        size = ((w + 3) // 4) * ((ht + 3) // 4) * stride
        require(offset + size <= len(data), "DDS mip payload truncated")
        levels.append({"level": level, "width": w, "height": ht, "offset": offset,
                       "bytes": size})
        offset += size
    require(offset == len(data), "DDS unexpected trailing payload")
    return {"format": fmt, "width": width, "height": height, "mipCount": count,
            "declaredColorSpace": color, "alphaMode": alpha, "levels": levels}


def rgba_png(rgba, width, height):
    """Lossless staging only: no gamma change, premultiplication or row flip."""
    require(len(rgba) == width * height * 4, "decoded DDS RGBA byte count")
    def chunk(kind, value):
        return struct.pack(">I", len(value)) + kind + value + struct.pack(">I", zlib.crc32(kind + value) & 0xffffffff)
    rows = b"".join(b"\0" + rgba[y * width * 4:(y + 1) * width * 4] for y in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
