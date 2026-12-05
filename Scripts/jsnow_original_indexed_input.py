#!/usr/bin/env python3
"""Bounded original asset input adapter; no GPU objects or runtime draw state.

The caller must verify the binding receipt and provide its independently bound
row digest. Raw immutable buffers are retained byte-for-byte. The descriptor is
an asset input requirement, not a selected draw: index subranges, base vertex,
instances, inactive attributes, shaders, constants and resources need the real
runtime. The supported formats/strides are the already verified original subset.
"""
from dataclasses import dataclass
import hashlib
import json
import re
import struct

MAX_BUFFER_BYTES = 32 * 1024 * 1024
MAX_DECODE_BYTES = 64 * 1024 * 1024
FORMATS = {'float2': ('float2', 2, 8), 'float3': ('float3', 3, 12),
           'colour': ('uchar4Normalized', 4, 4)}
IDENTITY_FIELDS = ('resource', 'geometryAddress', 'shaderHash', 'effect',
                   'technique', 'passIndex', 'vertexProgramSHA256')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def uint(value, maximum):
    return type(value) is int and 0 <= value <= maximum


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       allow_nan=False) + '\n').encode('ascii')


def binding_digest(binding):
    return digest(canonical(binding))


def sha_text(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def relative_name(value):
    return (isinstance(value, str) and value.isascii() and 0 < len(value) < 260
            and all(32 <= ord(c) <= 126 for c in value)
            and '\\' not in value and ':' not in value
            and all(p not in ('', '.', '..') for p in value.split('/')))


@dataclass(frozen=True)
class IndexedInput:
    vertices: bytes
    indices: bytes
    _descriptor_json: bytes

    @property
    def descriptor(self):
        """Return an independent descriptor; callers cannot mutate retained state."""
        return json.loads(self._descriptor_json)


def adapt_indexed_input(binding, vertices, indices, *, expected_binding_sha256):
    """Validate one receipt-bound recipe and return unchanged bytes + descriptor."""
    require(isinstance(binding, dict) and set(binding) == set(IDENTITY_FIELDS) | {'plan'},
            'binding-schema')
    require(sha_text(expected_binding_sha256)
            and binding_digest(binding) == expected_binding_sha256, 'binding-identity-digest')
    require(type(vertices) is bytes and type(indices) is bytes, 'immutable-original-buffers')
    require(relative_name(binding['resource']) and relative_name(binding['effect'])
            and relative_name(binding['technique'])
            and uint(binding['geometryAddress'], (1 << 64) - 1) and binding['geometryAddress'] > 0
            and uint(binding['shaderHash'], (1 << 32) - 1)
            and uint(binding['passIndex'], 65535)
            and sha_text(binding['vertexProgramSHA256']), 'binding-identity-fields')
    plan = binding['plan']
    keys = {'vertexStride', 'vertexCount', 'vertexBytes', 'indexType', 'indexCount',
            'indexBytes', 'maximumIndex', 'vertexSHA256', 'indexSHA256', 'attributes',
            'systemInputs', 'unusedMissingAttributes', 'stepFunction',
            'vertexFetchRecipeReady', 'metalConversionQualified',
            'originalRuntimeDrawParametersQualified', 'completeDrawReady'}
    require(isinstance(plan, dict) and set(plan) == keys, 'input-plan-schema')
    require(plan['vertexFetchRecipeReady'] is True and plan['metalConversionQualified'] is False
            and plan['originalRuntimeDrawParametersQualified'] is False
            and plan['completeDrawReady'] is False, 'input-plan-scope')
    stride, count = plan['vertexStride'], plan['vertexCount']
    require(type(stride) is int and stride in (28, 36, 40)
            and uint(count, 65535) and count > 0 and plan['stepFunction'] == 'perVertex',
            'vertex-stride-count-step')
    require(uint(plan['vertexBytes'], MAX_BUFFER_BYTES)
            and plan['vertexBytes'] == count * stride == len(vertices), 'vertex-buffer-length')
    require(plan['indexType'] == 'uint16' and uint(plan['indexCount'], MAX_BUFFER_BYTES // 2)
            and plan['indexCount'] > 0 and plan['indexCount'] % 3 == 0
            and uint(plan['indexBytes'], MAX_BUFFER_BYTES)
            and plan['indexBytes'] == plan['indexCount'] * 2 == len(indices), 'index-buffer-length-type')
    require(sha_text(plan['vertexSHA256']) and sha_text(plan['indexSHA256'])
            and digest(vertices) == plan['vertexSHA256']
            and digest(indices) == plan['indexSHA256'], 'original-buffer-digest')
    maximum = max(int.from_bytes(indices[p:p + 2], 'little') for p in range(0, len(indices), 2))
    require(uint(plan['maximumIndex'], 65534) and maximum == plan['maximumIndex']
            and maximum < count, 'uint16-index-bounds')
    attributes = plan['attributes']
    require(isinstance(attributes, list) and 0 < len(attributes) <= 16, 'attribute-count')
    registers, semantics, ranges = set(), set(), []
    attribute_keys = {'sourceSemantic', 'sourceFormat', 'offset', 'bytes', 'semantic',
                      'semanticIndex', 'register', 'bufferIndex', 'metalFormat', 'components',
                      'signatureMask', 'consumedMask', 'missingComponentDefaultsRequired'}
    for attr in attributes:
        require(isinstance(attr, dict) and set(attr) == attribute_keys, 'attribute-schema')
        source_format = attr['sourceFormat']
        require(isinstance(source_format, str) and source_format in FORMATS, 'attribute-format')
        metal, components, size = FORMATS[source_format]
        require(attr['metalFormat'] == metal and type(attr['components']) is int
                and attr['components'] == components and type(attr['bytes']) is int
                and attr['bytes'] == size, 'attribute-format-size')
        semantic, index = attr['semantic'], attr['semanticIndex']
        require(semantic in ('POSITION', 'NORMAL', 'COLOR', 'TEXCOORD')
                and uint(index, 15), 'attribute-semantic')
        source = semantic + str(index) if semantic in ('COLOR', 'TEXCOORD') else semantic
        require(attr['sourceSemantic'] == source
                and (semantic in ('COLOR', 'TEXCOORD') or index == 0), 'attribute-source-semantic')
        register, offset = attr['register'], attr['offset']
        require(uint(register, 30) and register not in registers
                and (semantic, index) not in semantics, 'attribute-register-semantic-duplicate')
        require(type(attr['bufferIndex']) is int and attr['bufferIndex'] == 0
                and uint(offset, stride) and size <= stride - offset
                and offset % 4 == 0, 'attribute-offset-buffer')
        mask, consumed = attr['signatureMask'], attr['consumedMask']
        require(uint(mask, 15) and mask in (1, 3, 7, 15)
                and uint(consumed, 15) and consumed & ~mask == 0
                and type(attr['missingComponentDefaultsRequired']) is bool
                and attr['missingComponentDefaultsRequired'] == bool(mask & ~((1 << components) - 1)),
                'attribute-signature-components')
        require(all(offset + size <= first or offset >= last for first, last in ranges),
                'attribute-overlap')
        registers.add(register); semantics.add((semantic, index)); ranges.append((offset, offset + size))
    system, absent = plan['systemInputs'], plan['unusedMissingAttributes']
    require(isinstance(system, list) and len(system) <= 2
            and isinstance(absent, list) and len(absent) <= 16, 'unresolved-input-count')
    for entry in system:
        require(isinstance(entry, dict) and set(entry) == {'semantic', 'systemValue', 'register',
                'consumed', 'runtimeDrawStateRequired'}, 'system-input-schema')
        require((entry['semantic'], entry['systemValue']) in (('SV_VERTEXID', 6), ('SV_INSTANCEID', 8))
                and type(entry['systemValue']) is int and uint(entry['register'], 30)
                and entry['register'] not in registers and type(entry['consumed']) is bool
                and entry['runtimeDrawStateRequired'] is True, 'system-input-requirement')
        registers.add(entry['register'])
    for entry in absent:
        require(isinstance(entry, dict) and set(entry) == {'semantic', 'semanticIndex', 'register',
                'consumedMask', 'metalInactiveAttributeConfirmationRequired'}, 'absent-input-schema')
        require(isinstance(entry['semantic'], str) and entry['semantic'].isupper()
                and uint(entry['semanticIndex'], 15) and uint(entry['register'], 30)
                and entry['register'] not in registers and type(entry['consumedMask']) is int
                and entry['consumedMask'] == 0
                and entry['metalInactiveAttributeConfirmationRequired'] is True,
                'absent-input-requires-inactive-confirmation')
        registers.add(entry['register'])
    require(plan['indexCount'] * len(attributes) * 16 <= MAX_DECODE_BYTES,
            'indexed-decode-output-bound')
    descriptor = dict(schema='jsnow.original-indexed-input/1',
        sourceBindingSHA256=expected_binding_sha256,
        identity={key: binding[key] for key in IDENTITY_FIELDS},
        vertexBuffer=dict(bytes=len(vertices), sha256=plan['vertexSHA256'], stride=stride,
                          vertexCount=count, bufferIndex=0, stepFunction='perVertex'),
        indexBuffer=dict(bytes=len(indices), sha256=plan['indexSHA256'], format='uint16',
                         byteOrder='little', count=plan['indexCount'], maximumIndex=maximum),
        attributes=attributes, unresolvedSystemInputs=system, unresolvedAbsentAttributes=absent,
        originalBytesPreserved=True, assetIndexSequenceOnly=True, drawRangeSelected=False,
        originalRuntimeDrawParametersQualified=False, metalConversionQualified=False,
        gpuObjectsCreated=False, gpuDrawIssued=False, completeDrawReady=False)
    return IndexedInput(vertices, indices, canonical(descriptor))


def decode_indexed_attributes(prepared):
    """CPU diagnostic float4 values in full original asset index order.

    This does not choose a runtime draw range or supply system/instance inputs.
    Float4 expansion describes the existing input format; source bytes stay intact.
    """
    require(isinstance(prepared, IndexedInput), 'indexed-input-object')
    descriptor = prepared.descriptor
    attrs, stride = descriptor['attributes'], descriptor['vertexBuffer']['stride']
    output = bytearray()
    for pos in range(0, len(prepared.indices), 2):
        index = int.from_bytes(prepared.indices[pos:pos + 2], 'little')
        for attr in attrs:
            start = index * stride + attr['offset']
            if attr['sourceFormat'] == 'colour':
                values = [x / 255.0 for x in prepared.vertices[start:start + 4]]
            else:
                values = list(struct.unpack_from('<' + 'f' * attr['components'], prepared.vertices, start))
                values += [0.0] * (3 - len(values)) + [1.0]
            output.extend(struct.pack('<4f', *values))
    return bytes(output)
