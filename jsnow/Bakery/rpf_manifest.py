# SPDX-License-Identifier: GPL-3.0-or-later
"""Narrow bounded PSO YMF high-detail texture bindings, not a game runtime.

Layout: CodeWalker Pso.cs fd6b0743d5208a7abb49d87abfa3d1d871fd5e66;
PsoTypes.cs 3aff9d46e0d5dca4de2a86d34d0fb6d999218c31. PSO's array
pointer is two independently big-endian 32-bit words, NOT a big-endian Q.
Other manifest behavior and schema profiles are not implemented by this reader.
"""
import struct
from rpf_archive import require, MAX_PAYLOAD

PACK, HD = 2477165103, 1501994083
ARRAYINFO, HDARRAY = 256, 0xf78afb23


def hd_texture_bindings(data):
    require(isinstance(data, bytes) and 0 < len(data) <= MAX_PAYLOAD, 'ymf-input-bound')
    sections, at = {}, 0
    while at < len(data):
        require(at + 8 <= len(data), 'ymf-section-header')
        tag, size = struct.unpack_from('>4sI', data, at)
        require(8 <= size <= len(data)-at and tag not in sections, 'ymf-section-bound-or-duplicate')
        sections[tag] = data[at:at+size]; at += size
    require(all(k in sections for k in (b'PSIN',b'PMAP',b'PSCH')), 'ymf-pso-sections')
    psin, pmap, schema = (sections[k] for k in (b'PSIN',b'PMAP',b'PSCH'))
    require(len(pmap) >= 16, 'ymf-map-header')
    root_id, count, version = struct.unpack_from('>IHH', pmap, 8)
    require(version == 0x7070 and 0 < count <= 4096 and len(pmap) == 16+count*16 and 1 <= root_id <= count, 'ymf-map-profile')
    blocks, extents = [], []
    for i in range(count):
        kind, offset, unknown, size = struct.unpack_from('>4I',pmap,16+i*16)
        require(unknown == 0 and 16 <= offset <= len(psin) and size <= len(psin)-offset, 'ymf-map-entry-bound')
        require(all(offset+size <= start or end <= offset for start,end in extents), 'ymf-map-entry-overlap')
        extents.append((offset,offset+size)); blocks.append((kind,psin[offset:offset+size]))
    require(len(schema) >= 12, 'ymf-schema-header')
    n, = struct.unpack_from('>I',schema,8)
    require(0 < n <= 4096 and 12+n*8 <= len(schema), 'ymf-schema-count')
    schemas = {}
    for i in range(n):
        kind, offset = struct.unpack_from('>II',schema,12+i*8)
        require(kind not in schemas and 12+n*8 <= offset <= len(schema)-12, 'ymf-schema-index')
        code, length, unknown = struct.unpack_from('>III',schema,offset)
        type_, entries = code>>24, code&0xffff
        if kind not in (PACK,HD):
            schemas[kind] = None; continue
        require(type_ == 0 and (code>>16)&255 == 0 and unknown == 0 and
            entries <= 64 and entries*12 <= len(schema)-offset-12, 'ymf-schema-structure')
        fields = [struct.unpack_from('>IBBHI',schema,offset+12+j*12) for j in range(entries)]
        schemas[kind] = (length,fields)
    require(PACK in schemas and HD in schemas, 'ymf-required-schema')
    size, fields = schemas[PACK]
    require(size == 96 and len(fields) == 12 and fields[2] == (ARRAYINFO,12,0,0,HD) and
        fields[3] == (HDARRAY,13,0,16,2), 'ymf-pack-schema')
    require(schemas[HD] == (132,[(0x069004b2,14,0,0,3387532954),(0x277dcae0,11,0,4,4194304),
        (0x64dd3030,11,0,68,4194304)]), 'ymf-hd-schema')
    kind, root = blocks[root_id-1]
    require(kind == PACK and len(root) == 96, 'ymf-root-profile')
    pointer, high, count, capacity, variant = struct.unpack_from('>IIHHI',root,16)
    require(high == 0 and variant == 0 and count <= capacity <= 4096, 'ymf-hd-array')
    result, targets = [], set()
    if count:
        block_id, offset = (pointer & 0xfff)-1, pointer>>12
        require(0 <= block_id < len(blocks), 'ymf-hd-pointer')
        kind, block = blocks[block_id]
        require(kind == HD and offset <= len(block) and count*132 <= len(block)-offset, 'ymf-hd-array-bound')
        for i in range(count):
            raw = block[offset+i*132:offset+(i+1)*132]
            def name(at):
                value = raw[at:at+64]; end = value.find(b'\0')
                require(0 < end < 64, 'ymf-hd-name-termination')
                value = value[:end].decode('ascii','strict')
                require(all(c.isalnum() or c in '_+-' for c in value), 'ymf-hd-unsafe-name')
                return value
            target, dictionary = name(4), name(68)
            require(target.casefold() not in targets, 'ymf-hd-duplicate')
            targets.add(target.casefold())
            # Preserve all four original enum/storage bytes. Dictionary lookup
            # uses the two names; this reader does not infer asset behavior
            # from the primary reference's narrower byte-sized struct field.
            result.append(dict(assetTypeStorageHex=raw[:4].hex(),targetAsset=target,
                textureDictionary=dictionary,rawRecordHex=raw.hex()))
    return dict(bindings=result, otherManifestBehaviorSupplied=False)
