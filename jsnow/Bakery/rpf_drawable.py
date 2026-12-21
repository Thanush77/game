# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded legacy YDD/YDR165 static meshes for the original-scene bakery.

Independent layout reader; primary CodeWalker reference blobs are sealed by
the invoking proof. Preserve original vertex/index bytes and shader IDs.
No inferred materials, skeleton execution, Gen9, game draw or Play readiness.
"""
from dataclasses import dataclass
import math
import struct

from rpf_archive import Resource, MAX_PAYLOAD, UnsupportedRPF, require, uint

RECIPE = 'rpf7-ydd165-static-original-buffers-v1'
SYSTEM, GRAPHICS = 0x50000000, 0x60000000
MAX_MESHES = 4096
SEMANTICS = ('POSITION', 'BLENDWEIGHT', 'BLENDINDICES', 'NORMAL', 'COLOR0', 'COLOR1',
             'TEXCOORD0', 'TEXCOORD1', 'TEXCOORD2', 'TEXCOORD3', 'TEXCOORD4',
             'TEXCOORD5', 'TEXCOORD6', 'TEXCOORD7', 'TANGENT', 'BINORMAL')
# Enabled unknown/zero-sized component types are explicit stops.
COMPONENTS = {1: ('half2', 4), 2: ('float', 4), 3: ('half4', 8),
              5: ('float2', 8), 6: ('float3', 12), 7: ('float4', 16),
              8: ('ubyte4', 4), 9: ('colour', 4), 10: ('rgba8snorm', 4)}


@dataclass(frozen=True)
class Mesh:
    drawable_hash: int
    drawable_name: str
    drawable_address: int
    lod: int
    model_slot: int
    model_address: int
    geometry_slot: int
    geometry_address: int
    shader_group_address: int
    shader_index: int
    render_mask: int
    vertex_count: int
    stride: int
    declaration_flags: int
    declaration_types: int
    vertex_buffer_flags: int
    attributes: tuple
    vertex_address: int
    index_address: int
    vertices: bytes
    indices: bytes
    position_bounds: tuple


class Reader:
    def __init__(self, resource):
        require(isinstance(resource, Resource) and isinstance(resource.body, bytes), 'ydd-resource-type')
        require(len(resource.body) == resource.system_bytes + resource.graphics_bytes <= MAX_PAYLOAD,
                'ydd-resource-size')
        self.resource = resource
        self.total_mesh_bytes = 0

    def read(self, address, count, *, system=False):
        require(uint(address, 0xffffffffffffffff) and uint(count, MAX_PAYLOAD), 'ydd-pointer-integer')
        choices = [(SYSTEM, self.resource.system_bytes, 0)]
        if not system:
            choices.append((GRAPHICS, self.resource.graphics_bytes, self.resource.system_bytes))
        for base, size, offset in choices:
            if base <= address <= base + size and count <= base + size - address:
                start = offset + address - base
                return self.resource.body[start:start + count]
        raise ValueError('ydd-pointer-range')

    def string(self, address):
        require(SYSTEM <= address < SYSTEM + self.resource.system_bytes, 'ydd-name-pointer')
        raw = self.read(address, min(256, SYSTEM + self.resource.system_bytes - address), system=True)
        end = raw.find(b'\0')
        require(0 < end < 256, 'ydd-name-termination')
        name = raw[:end].decode('utf-8', errors='strict')
        require(not any(c in name for c in '/\\:') and name not in ('.', '..')
                and all(32 <= ord(c) != 127 for c in name), 'ydd-unsafe-name')
        return name

    def declaration(self, address, stride):
        raw = self.read(address, 16, system=True)
        flags, declared_stride, unknown, count, types = struct.unpack('<IHBBQ', raw)
        require(0 < flags < 0x10000 and 1 <= count <= 16 and flags.bit_count() == count,
                'ydd-declaration-count')
        if unknown:
            raise UnsupportedRPF('ydd-declaration-variant')
        result, offset = [], 0
        for semantic in range(16):
            if not flags & (1 << semantic):
                continue
            component = (types >> (4 * semantic)) & 15
            if component not in COMPONENTS:
                raise UnsupportedRPF('ydd-vertex-component-recipe')
            name, size = COMPONENTS[component]
            result.append((SEMANTICS[semantic], name, offset, size))
            offset += size
        require(offset == declared_stride == stride, 'ydd-declaration-stride')
        if result[0][:2] != ('POSITION', 'float3'):
            raise UnsupportedRPF('ydd-position-component-recipe')
        return flags, types, tuple(result)

    def geometry(self, address, context):
        raw = self.read(address, 152, system=True)
        vb_address, = struct.unpack_from('<Q', raw, 24)
        ib_address, = struct.unpack_from('<Q', raw, 56)
        index_count, triangles, vertex_count, primitive_size = struct.unpack_from('<IIHH', raw, 88)
        bone_pointer, stride, bone_count = struct.unpack_from('<QHH', raw, 104)
        direct_data, = struct.unpack_from('<Q', raw, 120)
        if bone_count or bone_pointer:
            raise UnsupportedRPF('ydd-skinned-geometry-recipe')
        require(primitive_size == 3 and 0 < index_count <= MAX_PAYLOAD // 2
                and index_count % 3 == 0 and triangles == index_count // 3, 'ydd-triangle-count')
        vb = self.read(vb_address, 128, system=True)
        vb_stride, vb_flags = struct.unpack_from('<HH', vb, 8)
        data1, buffer_count, unknown = struct.unpack_from('<QII', vb, 16)
        data2, = struct.unpack_from('<Q', vb, 32)
        declaration, = struct.unpack_from('<Q', vb, 48)
        if vb_flags not in (0, 1024):
            raise UnsupportedRPF('ydd-vertex-buffer-flags')
        require(0 < buffer_count <= 65535 and vertex_count in (0, buffer_count)
                and 0 < stride == vb_stride <= 256, 'ydd-vertex-count-stride')
        if data1 and data2 and data1 != data2:
            raise UnsupportedRPF('ydd-distinct-vertex-copies')
        data_address = data1 or data2
        require(data_address and direct_data in (0, data_address), 'ydd-vertex-data-alias')
        flags, types, attributes = self.declaration(declaration, stride)
        ib = self.read(ib_address, 96, system=True)
        buffer_indices, = struct.unpack_from('<I', ib, 8)
        index_address, = struct.unpack_from('<Q', ib, 16)
        require(buffer_indices == index_count, 'ydd-index-buffer-count')
        vertex_bytes, index_bytes = buffer_count * stride, index_count * 2
        self.total_mesh_bytes += vertex_bytes + index_bytes
        require(self.total_mesh_bytes <= MAX_PAYLOAD, 'ydd-total-mesh-bound')
        vertices = self.read(data_address, vertex_bytes)
        indices = self.read(index_address, index_bytes)
        require(all(index[0] < buffer_count for index in struct.iter_unpack('<H', indices)), 'ydd-index-range')
        positions = [struct.unpack_from('<3f', vertices, index * stride) for index in range(buffer_count)]
        require(all(math.isfinite(x) for point in positions for x in point), 'ydd-nonfinite-position')
        bounds = tuple(tuple(fn(point[axis] for point in positions) for axis in range(3)) for fn in (min, max))
        return Mesh(**context, geometry_address=address, vertex_count=buffer_count, stride=stride,
                    declaration_flags=flags, declaration_types=types, vertex_buffer_flags=vb_flags,
                    attributes=attributes, vertex_address=data_address, index_address=index_address,
                    vertices=vertices, indices=indices, position_bounds=bounds)


def meshes(resource):
    """Return static meshes from all four original LOD lists, or stop explicitly."""
    rd = Reader(resource)
    if resource.version != 165:
        raise UnsupportedRPF('ydd-version-recipe')
    raw = rd.read(SYSTEM, 64, system=True)
    hashes, hash_count, hash_capacity = struct.unpack_from('<QHH', raw, 32)
    pointers, count, capacity = struct.unpack_from('<QHH', raw, 48)
    require(hash_count == count <= capacity <= 4096 and count <= hash_capacity <= 4096,
            'ydd-dictionary-counts')
    if not count:
        return ()
    hash_bytes = rd.read(hashes, count * 4, system=True)
    pointer_bytes = rd.read(pointers, count * 8, system=True)
    drawables, seen = [], set()
    for index in range(count):
        name_hash, = struct.unpack_from('<I', hash_bytes, index * 4)
        require(name_hash not in seen, 'ydd-duplicate-drawable-hash')
        seen.add(name_hash)
        address, = struct.unpack_from('<Q', pointer_bytes, index * 8)
        drawables.append((name_hash, address))
    return _drawable_meshes(rd, drawables)


def single_drawable_meshes(resource):
    """YDR165 has one Drawable at the resource root, not a YDD dictionary.

    The drawable hash is derived from the manifest-bound resource basename;
    unlike YDD it is not a hash read from a source dictionary. This supplies
    local static geometry, never world placement or collision interpretation.
    Drawable/DrawableBase layouts: CodeWalker Drawable.cs blob
    7014ddecbc6ae3db146862a1347135b5643c6908, 168/208-byte headers.
    """
    from rage_fxc_effect import name_hash
    require(isinstance(resource, Resource) and resource.entry.name.lower().endswith('.ydr'), 'ydr-resource-name')
    if resource.version != 165:
        raise UnsupportedRPF('ydr-version-recipe')
    rd = Reader(resource)
    return _drawable_meshes(rd, [(name_hash(resource.entry.name[:-4]), SYSTEM)])


def _drawable_meshes(rd, drawables):
    result = []
    for name_hash, address in drawables:
        drawable = rd.read(address, 208, system=True)
        shader_group, skeleton = struct.unpack_from('<QQ', drawable, 16)
        joints, = struct.unpack_from('<Q', drawable, 144)
        if skeleton or joints:
            raise UnsupportedRPF('ydd-skeleton-joints-recipe')
        values = struct.unpack_from('<10f', drawable, 32)
        # The words at60/76 are opaque, not floating-point bounds.
        bounds_values = values[:7] + struct.unpack_from('<3f', drawable, 64)
        require(all(math.isfinite(value) for value in bounds_values) and values[3] >= 0,
                'ydd-nonfinite-bounds')
        minimum, maximum = struct.unpack_from('<3f', drawable, 48), struct.unpack_from('<3f', drawable, 64)
        require(all(a <= b for a, b in zip(minimum, maximum)), 'ydd-inverted-bounds')
        name = rd.string(struct.unpack_from('<Q', drawable, 168)[0])
        lods = struct.unpack_from('<4Q', drawable, 80)
        extra, = struct.unpack_from('<Q', drawable, 160)
        if extra not in (0, lods[0]):
            raise UnsupportedRPF('ydd-extra-model-list-recipe')
        for lod, header in enumerate(lods):
            if not header:
                continue
            data, model_count, model_capacity = struct.unpack_from('<QHH', rd.read(header, 16, system=True))
            require(model_count <= model_capacity <= 4096, 'ydd-model-count')
            if model_count != model_capacity:
                raise UnsupportedRPF('ydd-spare-model-slots-recipe')
            slots = rd.read(data, model_capacity * 8, system=True) if model_capacity else b''
            for model_slot, (model_address,) in enumerate(struct.iter_unpack('<Q', slots)):
                require(model_address != 0, 'ydd-null-model')
                model = rd.read(model_address, 48, system=True)
                geometries, count1, count2 = struct.unpack_from('<QHH', model, 8)
                bounds_pointer, mapping, skeleton_binding, render_mask, count3 = struct.unpack_from('<QQIHH', model, 24)
                if skeleton_binding:
                    raise UnsupportedRPF('ydd-skeleton-binding-recipe')
                require(0 < count1 == count2 == count3 <= 4096, 'ydd-geometry-counts')
                rd.read(bounds_pointer, (count1 + (count1 > 1)) * 32, system=True)
                geometry_bytes = rd.read(geometries, count1 * 8, system=True)
                shader_bytes = rd.read(mapping, count1 * 2, system=True)
                for geometry_slot in range(count1):
                    require(len(result) < MAX_MESHES, 'ydd-mesh-count-bound')
                    geometry_address, = struct.unpack_from('<Q', geometry_bytes, geometry_slot * 8)
                    shader_index, = struct.unpack_from('<H', shader_bytes, geometry_slot * 2)
                    context = dict(drawable_hash=name_hash, drawable_name=name, drawable_address=address,
                        lod=lod, model_slot=model_slot, model_address=model_address,
                        geometry_slot=geometry_slot, shader_group_address=shader_group,
                        shader_index=shader_index, render_mask=render_mask)
                    result.append(rd.geometry(geometry_address, context))
    return tuple(result)
