# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded legacy YTD/embedded texture dictionaries -> lossless DDS inputs.

Layout references are sealed in the resource-intake receipt. This implements
only version 13 or embedded YDR/YDD165 dictionaries, ordinary 2D BC1/2/3
textures with canonical legacy stride. Explicit selected-name decoding does
not assert support for other formats present in the same dictionary.
It preserves compressed blocks and name hashes; it does not infer materials,
color space, alpha use, cube/array semantics or change original game files.
"""
from dataclasses import dataclass
import struct

from rpf_archive import Resource, MAX_PAYLOAD, UnsupportedRPF, require, uint

RECIPE = "rpf7-ytd13-bc123-dds-v1"
SYSTEM = 0x50000000
GRAPHICS = 0x60000000


@dataclass(frozen=True)
class Texture:
    name: str
    name_hash: int
    width: int
    height: int
    mip_count: int
    format: str
    blocks: bytes

    def dds(self):
        header = [0] * 31
        top = ((self.width + 3) // 4) * ((self.height + 3) // 4) * (8 if self.format == "BC1" else 16)
        header[:7] = [124, 0x1007 | 0x80000 | (0x20000 if self.mip_count > 1 else 0),
                      self.height, self.width, top, 0, self.mip_count]
        header[18:21] = [32, 4, int.from_bytes({"BC1": b"DXT1", "BC2": b"DXT3", "BC3": b"DXT5"}[self.format], "little")]
        header[26] = 0x1000 | (0x400008 if self.mip_count > 1 else 0)
        return b"DDS " + struct.pack("<31I", *header) + self.blocks


class Reader:
    def __init__(self, resource):
        require(isinstance(resource, Resource) and isinstance(resource.body, bytes), "ytd-resource-type")
        require(len(resource.body) == resource.system_bytes + resource.graphics_bytes <= MAX_PAYLOAD,
                "ytd-resource-size")
        self.resource = resource

    def read(self, address, count, base):
        size = self.resource.system_bytes if base == SYSTEM else self.resource.graphics_bytes
        require(uint(address, 0xFFFFFFFFFFFFFFFF) and uint(count, MAX_PAYLOAD)
                and base <= address <= base + size and count <= base + size - address, "ytd-pointer-range")
        offset = address - base + (0 if base == SYSTEM else self.resource.system_bytes)
        return self.resource.body[offset:offset + count]

    def string(self, address):
        require(SYSTEM <= address < SYSTEM + self.resource.system_bytes, "ytd-name-pointer")
        raw = self.read(address, min(256, SYSTEM + self.resource.system_bytes - address), SYSTEM)
        end = raw.find(b"\0")
        require(0 < end < 256, "ytd-name-termination")
        name = raw[:end].decode("utf-8", errors="strict")
        require(not any(c in name for c in "/\\:") and name not in (".", "..")
                and all(32 <= ord(c) != 127 for c in name), "ytd-unsafe-name")
        return name


def textures(resource, *, names=None):
    rd = Reader(resource)
    if resource.version != 13:
        raise UnsupportedRPF("ytd-version-recipe")
    return _dictionary_textures(rd, SYSTEM, names=names)


def embedded_textures(resource, dictionary_address, *, names=None):
    """The same legacy TextureDictionary stored inside a YDR/YDD165 page.

    The caller supplies an actual ShaderGroup texture-dictionary pointer. No
    pointer rebasing, external lookup, material meaning or colour space is
    inferred. Texture blocks are preserved, as for a standalone YTD.
    """
    rd = Reader(resource)
    if resource.version != 165:
        raise UnsupportedRPF("embedded-texture-resource-version")
    return _dictionary_textures(rd, dictionary_address, names=names)


def texture_catalog(resource, dictionary_address=None):
    """Names/dimensions/format IDs only. This does not decode unknown formats."""
    rd = Reader(resource)
    if dictionary_address is None:
        if resource.version != 13:
            raise UnsupportedRPF("ytd-version-recipe")
        dictionary_address = SYSTEM
    elif resource.version != 165:
        raise UnsupportedRPF("embedded-texture-resource-version")
    return tuple(dict(name=name, nameHash=hash_, address=address, width=struct.unpack_from('<H', raw, 80)[0],
        height=struct.unpack_from('<H', raw, 82)[0], formatID=struct.unpack_from('<I', raw, 88)[0],
        mipCount=raw[93]) for name, hash_, raw, address in _dictionary_records(rd, dictionary_address))


def _dictionary_records(rd, dictionary_address):
    header = rd.read(dictionary_address, 64, SYSTEM)
    hashes, hash_count, hash_capacity = struct.unpack_from("<QHH", header, 32)
    pointers, count, capacity = struct.unpack_from("<QHH", header, 48)
    require(hash_count == count and count <= hash_capacity <= 4096 and count <= capacity <= 4096,
            "ytd-dictionary-counts")
    if not count:
        return ()
    names = rd.read(hashes, hash_count * 4, SYSTEM)
    ptrs = rd.read(pointers, count * 8, SYSTEM)
    result, seen = [], set()
    for i in range(count):
        address = struct.unpack_from("<Q", ptrs, i * 8)[0]
        raw = rd.read(address, 144, SYSTEM)
        name = rd.string(struct.unpack_from("<Q", raw, 40)[0])
        require(name.casefold() not in seen, "ytd-duplicate-texture-name")
        seen.add(name.casefold())
        result.append((name, struct.unpack_from('<I', names, i * 4)[0], raw, address))
    return tuple(result)


def _dictionary_textures(rd, dictionary_address, *, names=None):
    wanted = None
    if names is not None:
        require(isinstance(names, (list, tuple, set)) and 0 < len(names) <= 4096
                and all(isinstance(n, str) and 0 < len(n) <= 255 for n in names), "ytd-selection-names")
        wanted = {name.casefold() for name in names}
    records = _dictionary_records(rd, dictionary_address)
    result, total = [], 0
    for name, hash_, raw, _address in records:
        # An explicit caller selection does not assert that other formats are
        # supported. Default whole-dictionary decoding retains strict stops.
        if wanted is not None and name.casefold() not in wanted:
            continue
        width, height, depth, stride, fmt = struct.unpack_from("<HHHHI", raw, 80)
        mip_count = raw[93]
        if depth != 1:
            raise UnsupportedRPF("ytd-non2d-recipe")
        require(4 <= width <= 4096 and 4 <= height <= 4096 and width % 4 == height % 4 == 0,
                "ytd-dimensions-bound")
        require(1 <= mip_count <= max(width, height).bit_length(), "ytd-mip-count")
        formats = {0x31545844: ("BC1", 8), 0x33545844: ("BC2", 16), 0x35545844: ("BC3", 16)}
        if fmt not in formats:
            raise UnsupportedRPF("ytd-pixel-format-recipe")
        format_name, block_bytes = formats[fmt]
        require(stride == (width // 4) * block_bytes // 4, "ytd-legacy-stride")
        length = sum(((max(1, width >> m) + 3) // 4) * ((max(1, height >> m) + 3) // 4) * block_bytes
                     for m in range(mip_count))
        total += length
        require(total <= MAX_PAYLOAD, "ytd-total-texture-bound")
        blocks = rd.read(struct.unpack_from("<Q", raw, 112)[0], length, GRAPHICS)
        result.append(Texture(name, hash_, width, height,
                              mip_count, format_name, blocks))
    require(wanted is None or wanted.issubset({r[0].casefold() for r in records}), "ytd-selected-texture-missing")
    return tuple(result)
