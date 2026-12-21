# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded YTYP2 static archetype/asset/dictionary metadata.

Independent CMapTypes/CBaseArchetypeDef layout reader. Reference MetaTypes.cs
blob 7bbee5b30e70d023bc8f03929db292bc932b897f, offsets and schema keys.
Specialized archetype types, extension behavior and dictionary inheritance are
reported explicitly; parsing a base record does not implement game behavior.
"""
import math
import struct

from rpf_archive import require, uint
from rpf_map import MetaReader

CMAPTYPES, CBASEARCHETYPE = 3649811809, 2195127427
EXPECTED = {CMAPTYPES: (2608875220, 80), CBASEARCHETYPE: (2411387556, 144)}


def archetypes(resource):
    rd = MetaReader(resource)
    require(resource.entry.name.lower().endswith('.ytyp'), 'ytyp-resource-name')
    require(rd.schemas.get(CMAPTYPES) == EXPECTED[CMAPTYPES], 'ytyp-maptypes-schema')
    kind, root = rd.blocks[rd.root_index - 1]
    require(kind == CMAPTYPES and len(root) >= 80, 'ytyp-root-type-size')
    pointer, count, capacity, variant = struct.unpack_from('<QHHI', root, 24)
    require(count <= capacity <= 32768 and variant == 0, 'ytyp-archetype-array')
    records, unsupported, names = [], [], set()
    if count:
        pointers = rd.data(pointer, count * 8, 7)
        for i in range(count):
            address = struct.unpack_from('<Q', pointers, i * 8)[0]
            require(uint(address, 0xffffffff), 'ytyp-pointer-profile')
            block, offset = (address & 0xfff) - 1, (address >> 12) & 0xfffff
            require(0 <= block < len(rd.blocks) and offset < len(rd.blocks[block][1]), 'ytyp-pointer-block-bounds')
            type_ = rd.blocks[block][0]
            if type_ != CBASEARCHETYPE:
                unsupported.append(dict(index=i, typeHash=type_, pointer=address, schema=rd.schemas.get(type_),
                    reason='specialized archetype needs its own layout/behavior'))
                continue
            require(rd.schemas.get(CBASEARCHETYPE) == EXPECTED[CBASEARCHETYPE], 'ytyp-base-schema')
            raw = rd.data(address, 144, CBASEARCHETYPE)
            lod = struct.unpack_from('<f', raw, 8)[0]
            flags, special = struct.unpack_from('<II', raw, 12)
            minimum, maximum, center = (struct.unpack_from('<3f', raw, o) for o in (32, 48, 64))
            radius, hd_distance = struct.unpack_from('<ff', raw, 80)
            name, texture, clip, drawable, physics, asset_type, asset = struct.unpack_from('<7I', raw, 88)
            ext_pointer, ext_count, ext_capacity, ext_variant = struct.unpack_from('<QHHI', raw, 120)
            require(all(math.isfinite(v) for v in (lod, radius, hd_distance, *minimum, *maximum, *center)), 'ytyp-nonfinite-bounds')
            require(all(a <= b for a, b in zip(minimum, maximum)) and radius >= 0, 'ytyp-bounds-order')
            require(name not in names and ext_count <= ext_capacity <= 32768, 'ytyp-name-or-extension-count')
            names.add(name)
            records.append(dict(index=i, nameHash=name, assetNameHash=asset, assetType=asset_type,
                textureDictionaryHash=texture, drawableDictionaryHash=drawable, physicsDictionaryHash=physics,
                clipDictionaryHash=clip, flags=flags, specialAttribute=special, lodDistance=lod,
                bounds=[list(minimum), list(maximum)], sphereCenter=list(center), sphereRadius=radius,
                hdTextureDistance=hd_distance, extensionPointer=ext_pointer, extensionCount=ext_count,
                extensionVariant=ext_variant, rawRecordHex=raw.hex()))
    return dict(resource=resource.entry.path or resource.entry.name,
        nameHash=struct.unpack_from('<I', root, 40)[0], declaredArchetypes=count,
        records=records, unsupportedArchetypes=unsupported, specializedBehaviorSupplied=False,
        dictionaryInheritanceResolved=False, gameplayQualified=False)
