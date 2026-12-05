# SPDX-License-Identifier: GPL-3.0-or-later
"""Original interleaved vertex/index input recipes; no invented draw state.

The caller binds the source resource/geometry/material/shader identities. This
module preserves original buffer bytes and offsets. Metal conversion and full
draw readiness require separate driver/runtime evidence.
"""
import hashlib
import struct
from rpf_archive import require, uint, UnsupportedRPF, MAX_PAYLOAD
from rpf_drawable import COMPONENTS, SEMANTICS

# Format facts checked against the pinned primary VertexTypes.cs reference and
# Apple's MTLVertexFormat documentation by the invoking qualification.
FORMATS = {
    'float': ('float', 1, 3), 'float2': ('float2', 2, 3),
    'float3': ('float3', 3, 3), 'float4': ('float4', 4, 3),
    'half2': ('half2', 2, 3), 'half4': ('half4', 4, 3),
    'ubyte4': ('uchar4', 4, 1), 'colour': ('uchar4Normalized', 4, 3),
    'rgba8snorm': ('char4Normalized', 4, 3)}
SIGNATURE_NAMES = [('POSITION', 0), ('BLENDWEIGHTS', 0), ('BLENDINDICES', 0), ('NORMAL', 0),
                   ('COLOR', 0), ('COLOR', 1), *[('TEXCOORD', n) for n in range(8)],
                   ('TANGENT', 0), ('BINORMAL', 0)]


def vertex_fetch_plan(mesh, layout, vertices, indices):
    require(isinstance(mesh, dict) and isinstance(layout, dict) and layout.get('stage') == 'vertex',
            'vertex-fetch-input-type')
    require(isinstance(vertices, bytes) and isinstance(indices, bytes), 'vertex-fetch-buffer-type')
    count, stride = mesh['vertex_count'], mesh['stride']
    require(uint(count, 65535) and count > 0 and uint(stride, 256) and stride > 0,
            'vertex-fetch-count-stride')
    require(count * stride == len(vertices) <= MAX_PAYLOAD, 'vertex-fetch-vertex-length')
    require(0 < len(indices) <= MAX_PAYLOAD and len(indices) % 6 == 0, 'vertex-fetch-triangle-indices')
    values = [v[0] for v in struct.iter_unpack('<H', indices)]
    require(max(values) < count and len(values) == mesh['indexCount'], 'vertex-fetch-index-range')
    require(hashlib.sha256(vertices).hexdigest() == mesh['vertexSHA256']
            and hashlib.sha256(indices).hexdigest() == mesh['indexSHA256'], 'vertex-fetch-buffer-digest')
    flags, types = mesh['declaration_flags'], mesh['declaration_types']
    require(uint(flags, 65535) and flags and uint(types, 0xffffffffffffffff), 'vertex-fetch-declaration')
    source, declared, offset = {}, [], 0
    for slot, semantic in enumerate(SEMANTICS):
        if not flags & (1 << slot): continue
        component = (types >> (4 * slot)) & 15
        if component not in COMPONENTS: raise UnsupportedRPF('vertex-fetch-component-recipe')
        name, size = COMPONENTS[component]
        key = SIGNATURE_NAMES[slot]
        source[key] = dict(sourceSemantic=semantic, sourceFormat=name, offset=offset, bytes=size)
        declared.append([semantic, name, offset, size])
        offset += size
    require(offset == stride and mesh['attributes'] == declared, 'vertex-fetch-original-layout')
    attributes, system, unused_missing, seen, names = [], [], [], set(), set()
    for row in layout['inputs']:
        semantic, index, register, mask = row['semantic'].upper(), row['index'], row['register'], row['mask']
        require(uint(register, 30) and uint(index, 15) and uint(mask, 15) and mask,
                'vertex-fetch-signature-range')
        require(mask == (1 << mask.bit_count()) - 1, 'vertex-fetch-signature-mask-recipe')
        require(register not in seen and (semantic, index) not in names, 'vertex-fetch-duplicate-signature')
        seen.add(register)
        names.add((semantic, index))
        require(uint(row['readWriteMask'], 15) and row['readWriteMask'] & ~mask == 0,
                'vertex-fetch-signature-read-mask')
        if row['systemValue']:
            require((row['systemValue'], semantic) in ((6, 'SV_VERTEXID'), (8, 'SV_INSTANCEID'))
                    and index == 0 and row['componentType'] == 1 and mask == 1,
                    'vertex-fetch-system-value-recipe')
            system.append(dict(semantic=semantic, systemValue=row['systemValue'], register=register,
                               consumed=bool(row['readWriteMask']), runtimeDrawStateRequired=True))
            continue
        if (semantic, index) not in source:
            if row['readWriteMask'] == 0:
                unused_missing.append(dict(semantic=semantic, semanticIndex=index, register=register,
                                           consumedMask=0, metalInactiveAttributeConfirmationRequired=True))
                continue
            raise UnsupportedRPF('vertex-fetch-missing-semantic')
        value = source[semantic, index]
        metal, components, numeric_type = FORMATS[value['sourceFormat']]
        if row['componentType'] != numeric_type: raise UnsupportedRPF('vertex-fetch-numeric-type-recipe')
        attributes.append(dict(**value, semantic=semantic, semanticIndex=index, register=register,
                               bufferIndex=0, metalFormat=metal, components=components,
                               signatureMask=mask, consumedMask=row['readWriteMask'],
                               missingComponentDefaultsRequired=bool(mask & ~((1 << components) - 1))))
    return dict(vertexStride=stride, vertexCount=count, vertexBytes=len(vertices),
                indexType='uint16', indexCount=len(values), indexBytes=len(indices),
                maximumIndex=max(values), vertexSHA256=mesh['vertexSHA256'], indexSHA256=mesh['indexSHA256'],
                attributes=attributes, systemInputs=system, unusedMissingAttributes=unused_missing,
                stepFunction='perVertex',
                vertexFetchRecipeReady=True, metalConversionQualified=False,
                originalRuntimeDrawParametersQualified=False, completeDrawReady=False)
