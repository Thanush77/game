# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded RAGE rgxe shader-group prefix reader, not a complete FXC loader.

Independent layout implementation using dexyfex's CodeWalker FxcFile.cs as a
format reference. Retains exact DXBC/slot/name associations. The remaining
constant/variable/technique trailer is deliberately opaque, never treated as
validated material bindings or translated shaders. No keys are embedded.
"""
from dataclasses import dataclass
import struct

MAX_BYTES = 8 * 1048576
TYPES = ('vertex', 'pixel', 'compute', 'domain', 'geometry', 'hull')
DXBC_TYPES = (1, 0, 5, 4, 2, 3)


def require(ok, reason):
    if not ok: raise ValueError(reason)


@dataclass(frozen=True)
class Shader:
    stage: str
    slot: int
    name: str
    variables: tuple
    buffers: tuple
    offset: int
    bytecode: bytes
    model: tuple


@dataclass(frozen=True)
class Prefix:
    vertex_type: int
    preset_parameters: tuple
    shaders: tuple
    group_ranges: tuple
    trailer_offset: int
    trailer_bytes: int


class Reader:
    def __init__(self, data):
        require(isinstance(data, bytes) and 9 <= len(data) <= MAX_BYTES, 'fxc-input-bound')
        self.data, self.at = data, 0

    def read(self, count):
        require(type(count) is int and 0 <= count <= len(self.data) - self.at, 'fxc-truncated-field')
        start = self.at; self.at += count
        return self.data[start:self.at]

    def integer(self, size): return int.from_bytes(self.read(size), 'little')

    def text(self):
        count = self.integer(1)
        if not count: return ''
        raw = self.read(count)
        require(raw[-1] == 0 and all(32 <= byte <= 126 for byte in raw[:-1]), 'fxc-string-encoding')
        return raw[:-1].decode('ascii')


def dxbc(data, expected_stage):
    """Check contained chunk ranges and declared shader type/model only.

    This does not implement DXBC checksum, token semantics or reflection.
    A bounded DXBC is not thereby an accepted Metal shader.
    """
    require(32 <= len(data) <= 4 * 1048576 and data[:4] == b'DXBC', 'fxc-dxbc-header')
    require(struct.unpack_from('<I', data, 20)[0] == 1, 'fxc-dxbc-container-version')
    size, count = struct.unpack_from('<II', data, 24)
    require(size == len(data) and 1 <= count <= 64 and 32 + 4 * count <= size, 'fxc-dxbc-size')
    regions, model = [], None
    for i in range(count):
        offset = struct.unpack_from('<I', data, 32 + 4 * i)[0]
        require(32 + 4 * count <= offset <= size - 8, 'fxc-dxbc-chunk-offset')
        length = struct.unpack_from('<I', data, offset + 4)[0]
        require(length <= size - offset - 8, 'fxc-dxbc-chunk-size')
        end = offset + 8 + length
        require(all(not (offset < b and a < end) for a, b in regions), 'fxc-dxbc-chunk-overlap')
        regions.append((offset, end))
        if data[offset:offset + 4] in (b'SHDR', b'SHEX'):
            require(model is None and length >= 8 and length % 4 == 0, 'fxc-dxbc-program-chunk')
            token, words = struct.unpack_from('<II', data, offset + 8)
            require(words == length // 4 and token >> 16 == expected_stage, 'fxc-dxbc-stage-or-word-count')
            major, minor = (token >> 4) & 15, token & 15
            require(token & 0xFF00 == 0 and major in (4, 5) and minor in (0, 1), 'fxc-dxbc-model')
            model = (major, minor)
    require(model is not None, 'fxc-dxbc-program-missing')
    return model


def shader_prefix(data):
    rd = Reader(data)
    require(rd.read(4) == b'rgxe', 'fxc-signature')
    vertex = rd.integer(4)
    presets = []
    for _ in range(rd.integer(1)):
        name, kind, value = rd.text(), rd.integer(1), rd.integer(4)
        require(name and kind == 0, 'fxc-preset-profile')
        presets.append((name, value))
    shaders, ranges = [], []
    for group, stage in enumerate(TYPES):
        start = rd.at; count = rd.integer(1)
        if not count:
            require(group == 5, 'fxc-group-prefix-profile')
            count = rd.integer(1)
        require(count >= 1 and rd.text() == 'NULL' and rd.read(6) == bytes(6), 'fxc-group-header')
        names = set()
        for slot in range(1, count):
            name = rd.text()
            if not name:
                require(group == 4, 'fxc-shader-prefix-profile')
                name = rd.text()
            require(name and name not in names, 'fxc-shader-name')
            names.add(name)
            variables = tuple(rd.text() for _ in range(rd.integer(1)))
            buffers = tuple((rd.text(), rd.integer(2)) for _ in range(rd.integer(1)))
            require(all(variables) and all(n for n, _ in buffers), 'fxc-empty-resource-name')
            if group == 4: require(rd.integer(1) == 0, 'fxc-geometry-prefix-profile')
            length = rd.integer(4)
            require(length <= 4 * 1048576, 'fxc-shader-size-bound')
            offset = rd.at; bytecode = rd.read(length)
            model = dxbc(bytecode, DXBC_TYPES[group]) if length else ()
            if length and group in (0, 1, 4):
                require((rd.integer(1), rd.integer(1)) == model, 'fxc-wrapper-model-mismatch')
            shaders.append(Shader(stage, slot, name, variables, buffers, offset, bytecode, model))
        ranges.append((start, rd.at))
    # At least the two cbuffer/variable counts and technique count must remain.
    # Their contents are not parsed, normalized, accepted or rewritten here.
    require(len(data) - rd.at >= 5, 'fxc-trailer-missing')
    return Prefix(vertex, tuple(presets), tuple(shaders), tuple(ranges), rd.at, len(data) - rd.at)
