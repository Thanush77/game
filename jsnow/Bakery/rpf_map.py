# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded legacy YMAP2 CMapData/CEntityDef placement reader.

Independent layout implementation. Reference CodeWalker Meta.cs blob
e8cb52872a1e2a12d17711c7c85880fc33a5c25d and MetaTypes.cs blob
7bbee5b30e70d023bc8f03929db292bc932b897f. These are placement data, not
GTA simulation, missions, collision behavior or a ready playable scene.
"""
import math
import struct

from rpf_archive import Resource, MAX_PAYLOAD, UnsupportedRPF, require, uint

SYSTEM = 0x50000000
CMAPDATA = 3545841574
CENTITYDEF = 3461354627
SCHEMAS = {CMAPDATA: (3448101671, 512), CENTITYDEF: (1825799514, 128)}


class MetaReader:
    def __init__(self, resource):
        require(isinstance(resource, Resource) and isinstance(resource.body, bytes), 'ymap-resource-type')
        require(len(resource.body) == resource.system_bytes + resource.graphics_bytes <= MAX_PAYLOAD,
                'ymap-resource-size')
        if resource.version != 2:
            raise UnsupportedRPF('ymap-resource-version')
        self.resource = resource
        header = self.read(SYSTEM, 112)
        if struct.unpack_from('<I', header, 16)[0] != 0x50524430 or struct.unpack_from('<H', header, 20)[0] != 0x79:
            raise UnsupportedRPF('ymap-meta-header-version')
        if header[22] not in (0, 1):
            raise UnsupportedRPF('ymap-strings-flag-profile')
        # The optional strings block is separate from numeric placement data.
        # We do not follow or interpret it; its flag does not make entity
        # positions or structure definitions encrypted.
        self.encrypted_strings_present = bool(header[22])
        self.root_index = struct.unpack_from('<i', header, 28)[0]
        structures_pointer = struct.unpack_from('<Q', header, 32)[0]
        blocks_pointer = struct.unpack_from('<Q', header, 48)[0]
        structures_count, enums_count, blocks_count = struct.unpack_from('<hhh', header, 72)
        require(0 <= structures_count <= 4095 and 0 <= enums_count <= 4095 and 1 <= blocks_count <= 4095,
                'ymap-meta-counts')
        self.schemas = {}
        for i in range(structures_count):
            definition = self.read(structures_pointer + i * 32, 32)
            name, key = struct.unpack_from('<II', definition)
            size = struct.unpack_from('<i', definition, 24)[0]
            require(name not in self.schemas and 0 <= size <= MAX_PAYLOAD, 'ymap-structure-definition')
            self.schemas[name] = (key, size)
        self.blocks = []
        total = 0
        for i in range(blocks_count):
            name, length, pointer = struct.unpack('<IiQ', self.read(blocks_pointer + i * 16, 16))
            require(0 <= length <= MAX_PAYLOAD, 'ymap-block-length')
            total += length; require(total <= MAX_PAYLOAD, 'ymap-total-block-bound')
            self.blocks.append((name, self.read(pointer, length)))
        require(1 <= self.root_index <= len(self.blocks), 'ymap-root-block-index')

    def read(self, address, length):
        require(uint(address, 0xffffffffffffffff) and uint(length, MAX_PAYLOAD)
                and SYSTEM <= address <= SYSTEM + self.resource.system_bytes
                and length <= SYSTEM + self.resource.system_bytes - address, 'ymap-system-pointer-range')
        return self.resource.body[address - SYSTEM:address - SYSTEM + length]

    def require_schema(self, name):
        if self.schemas.get(name) != SCHEMAS[name]:
            raise UnsupportedRPF('ymap-structure-schema')

    def data(self, pointer, length, expected_type):
        require(uint(pointer, 0xffffffff) and uint(length, MAX_PAYLOAD), 'ymap-meta-pointer-profile')
        block = (pointer & 0xfff) - 1
        offset = (pointer >> 12) & 0xfffff
        require(0 <= block < len(self.blocks), 'ymap-meta-pointer-block')
        name, raw = self.blocks[block]
        require(name == expected_type, 'ymap-meta-pointer-type')
        require(offset <= len(raw) and length <= len(raw) - offset, 'ymap-meta-pointer-bounds')
        return raw[offset:offset + length]


def placements(resource):
    reader = MetaReader(resource)
    reader.require_schema(CMAPDATA)
    kind, root = reader.blocks[reader.root_index - 1]
    require(kind == CMAPDATA and len(root) >= 512, 'ymap-root-type-size')
    name, parent, flags, content_flags = struct.unpack_from('<4I', root, 8)
    bounds = [struct.unpack_from('<3f', root, offset) for offset in (32, 48, 64, 80)]
    require(all(math.isfinite(x) for b in bounds for x in b), 'ymap-nonfinite-bounds')
    pointer, count, capacity, unknown = struct.unpack_from('<QHHI', root, 96)
    require(count <= capacity <= 32768, 'ymap-entity-count')
    if unknown:
        raise UnsupportedRPF('ymap-array-variant')
    entities = []
    if count:
        reader.require_schema(CENTITYDEF)
        pointers = reader.data(pointer, count * 8, 7)
        for i in range(count):
            address = struct.unpack_from('<Q', pointers, i * 8)[0]
            raw = reader.data(address, 128, CENTITYDEF)
            archetype, entity_flags, guid = struct.unpack_from('<III', raw, 8)
            position = struct.unpack_from('<3f', raw, 32)
            rotation = struct.unpack_from('<4f', raw, 48)
            scale_xy, scale_z, parent_index, lod_dist, child_lod_dist = struct.unpack_from('<ffiff', raw, 64)
            lod, children, priority = struct.unpack_from('<III', raw, 84)
            extension_pointer, extension_count, extension_capacity, extension_unknown = struct.unpack_from('<QHHI', raw, 96)
            require(all(math.isfinite(x) for x in (*position, *rotation, scale_xy, scale_z, lod_dist, child_lod_dist)),
                    'ymap-nonfinite-entity')
            # Parent indices can refer to a parent YMAP, not just this array.
            # Preserve them without guessing a local link (YmapFile.cs parent
            # linkage, blob 9dd0f4ddc886d9bc710b4828c70d7e7e7062c7b1).
            require(extension_count <= extension_capacity <= 32768, 'ymap-extension-count')
            entities.append(dict(index=i, archetypeHash=archetype, flags=entity_flags, guid=guid,
                position=list(position), storedRotation=list(rotation), scaleXY=scale_xy, scaleZ=scale_z,
                parentIndex=parent_index, parentLinkResolved=False, lodDistance=lod_dist, childLodDistance=child_lod_dist,
                lodLevel=lod, numChildren=children, priorityLevel=priority,
                extensionCount=extension_count, extensionPointer=extension_pointer,
                extensionVariant=extension_unknown,
                ambientOcclusionMultiplier=struct.unpack_from('<i', raw, 112)[0],
                artificialAmbientOcclusion=struct.unpack_from('<i', raw, 116)[0],
                tintValue=struct.unpack_from('<I', raw, 120)[0]))
    return dict(resource=resource.entry.path or resource.entry.name, version=resource.version, nameHash=name,
        parentMapHash=parent, flags=flags, contentFlags=content_flags,
        streamingBounds=bounds[:2], entityBounds=bounds[2:], entities=entities,
        placementCount=len(entities), originalEntityBytesPreserved=True,
        rotationConventionApplied=False, extensionsInterpreted=False,
        encryptedStringsPresent=reader.encrypted_strings_present, encryptedStringsInterpreted=False,
        otherMapSystemsInterpreted=False, gameplayQualified=False)
