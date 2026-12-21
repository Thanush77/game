# SPDX-License-Identifier: GPL-3.0-or-later
"""Read plain PSO tuning data, without implementing its engine behavior.

Format reference: VIRUXE/rage-formats src/pso.rs at
f31f11b137ac14884ff5ea5d8209755f6cd03e9b (Unlicense), independently checked
against owned byte fixtures. Unlike that diagnostic walker, every access is
bounded by its structure AND mapped block; unsupported values stay explicit.
No key extraction, decryption, scripts, execution or archive writing.
"""
import hashlib
import math
import struct

from rpf_archive import require

MAX_BYTES = 8 * 1_048_576
MAX_RECORDS = 32_768
MAX_VALUES = 65_536
MAX_DEPTH = 64
ARRAYINFO = 256
SCALARS = {0: ('B', 1), 1: ('b', 1), 2: ('B', 1), 3: ('h', 2),
           4: ('H', 2), 5: ('i', 4), 6: ('I', 4), 7: ('f', 4),
           8: ('2f', 8), 9: ('3f', 12), 10: ('4f', 16), 32: ('Q', 8)}


class UnsupportedPSO(ValueError):
    pass


class Reader:
    def __init__(self, data):
        require(type(data) is bytes and 8 <= len(data) <= MAX_BYTES, 'pso-input-bound')
        require(data[:4] == b'PSIN', 'pso-magic')
        self.sections, at = {}, 0
        while at < len(data):
            require(len(self.sections) < 32 and at + 8 <= len(data), 'pso-section-header')
            tag, length = struct.unpack_from('>4sI', data, at)
            require(8 <= length <= len(data) - at and tag not in self.sections,
                    'pso-section-bound-or-duplicate')
            self.sections[tag] = data[at:at + length]
            at += length
        require(all(tag in self.sections for tag in (b'PSIN', b'PMAP', b'PSCH')), 'pso-required-sections')
        self.data = self.sections[b'PSIN']
        pmap = self.sections[b'PMAP']
        require(len(pmap) >= 16, 'pso-map-header')
        self.root, count, marker = struct.unpack_from('>IHH', pmap, 8)
        require(marker == 0x7070, 'pso-map-marker')
        start = 16
        if count == 0 or count & 0x8000:
            require(len(pmap) >= 24, 'pso-map-extended-header')
            count = struct.unpack_from('>H', pmap, 16)[0]
            start = 24
        require(1 <= count <= 4095 and len(pmap) == start + count * 16
                and 1 <= self.root <= count, 'pso-map-count-or-root')
        self.blocks, extents = [], []
        for index in range(count):
            kind, offset, unknown, length = struct.unpack_from('>4I', pmap, start + index * 16)
            require(unknown == 0 and 16 <= offset <= len(self.data)
                    and length <= len(self.data) - offset, 'pso-map-block-bound')
            require(all(offset + length <= lo or hi <= offset for lo, hi in extents), 'pso-map-block-overlap')
            extents.append((offset, offset + length))
            self.blocks.append((kind, offset, length))
        schema = self.sections[b'PSCH']
        require(len(schema) >= 12, 'pso-schema-header')
        count = struct.unpack_from('>I', schema, 8)[0]
        require(1 <= count <= 4096 and 12 + count * 8 <= len(schema), 'pso-schema-count')
        self.schemas, self.enums, extents, total = {}, {}, [], 0
        for index in range(count):
            kind, offset = struct.unpack_from('>II', schema, 12 + index * 8)
            require(kind not in self.schemas and kind not in self.enums
                    and 12 + count * 8 <= offset <= len(schema) - 4, 'pso-schema-index')
            code = struct.unpack_from('>I', schema, offset)[0]
            category = code >> 24
            require(category in (0, 1), 'pso-schema-category')
            number = code & (0xffff if category == 0 else 0xffffff)
            total += number
            require(total <= MAX_RECORDS, 'pso-schema-record-limit')
            end = offset + (12 + number * 12 if category == 0 else 4 + number * 8)
            require(end <= len(schema) and all(end <= lo or hi <= offset for lo, hi in extents),
                    'pso-schema-record-bound-or-overlap')
            extents.append((offset, end))
            if category == 0:
                size, unknown = struct.unpack_from('>II', schema, offset + 4)
                require(0 < size <= MAX_BYTES, 'pso-schema-structure-size')
                fields = [struct.unpack_from('>IBBHI', schema, offset + 12 + n * 12) for n in range(number)]
                names = [f[0] for f in fields if f[0] != ARRAYINFO]
                require(len(names) == len(set(names)), 'pso-schema-duplicate-field')
                self.schemas[kind] = dict(size=size, flags=(code >> 16) & 255,
                                          unknown=unknown, fields=fields)
            else:
                self.enums[kind] = [struct.unpack_from('>Ii', schema, offset + 4 + n * 8) for n in range(number)]
        self.nodes, self.unsupported, self.active = 0, 0, set()

    def charge(self, depth):
        self.nodes += 1
        require(depth <= MAX_DEPTH and self.nodes <= MAX_VALUES, 'pso-value-complexity-limit')

    def read(self, scope, offset, length):
        block, base, extent = scope
        require(type(offset) is int and type(length) is int and 0 <= offset <= extent
                and 0 <= length <= extent - offset, 'pso-structure-read-bound')
        _, start, size = self.blocks[block]
        require(0 <= base <= size and extent <= size - base, 'pso-block-read-bound')
        return self.data[start + base + offset:start + base + offset + length]

    def pointer(self, raw):
        block, offset = (raw & 0xfff) - 1, raw >> 12
        require(0 <= block < len(self.blocks) and offset <= self.blocks[block][2], 'pso-pointer-bound')
        return block, offset, self.blocks[block][2] - offset

    def header(self, scope, offset):
        pointer, padding, count1, count2, tail = struct.unpack('>IIHHI', self.read(scope, offset, 16))
        if padding or tail:
            raise UnsupportedPSO('pso-array-header-variant')
        # These are Count1/Count2, not universally count/capacity. In particular,
        # CodeWalker's GetString uses min(Count1, Count2) if Count2 is nonzero.
        # Block bounds, not a guessed capacity convention, constrain reads.
        return pointer, count1, count2

    def structure(self, kind, scope, depth):
        self.charge(depth)
        require(kind in self.schemas, 'pso-missing-structure-schema')
        schema = self.schemas[kind]
        require(schema['size'] <= scope[2], 'pso-structure-size-bound')
        scope = scope[0], scope[1], schema['size']
        identity = (kind, scope[0], scope[1])
        require(identity not in self.active, 'pso-cyclic-structure-pointer')
        self.active.add(identity)
        fields = []
        try:
            for entry in schema['fields']:
                name, type_, subtype, offset, key = entry
                if name == ARRAYINFO:
                    continue
                row = dict(nameHash=name, type=type_, subtype=subtype, offset=offset, refKey=key)
                try:
                    row['value'] = self.value(entry, schema, scope, offset, depth + 1)
                    row['status'] = 'DECODED'
                except UnsupportedPSO as error:
                    self.unsupported += 1
                    row.update(status='UNSUPPORTED', reason=str(error))
                fields.append(row)
        finally:
            self.active.remove(identity)
        return dict(typeHash=kind, blockID=scope[0] + 1,
                    dataOffset=self.blocks[scope[0]][1] + scope[1], fields=fields)

    def stride(self, entry):
        _, type_, subtype, _, key = entry
        if type_ in SCALARS and subtype == 0:
            return SCALARS[type_][1]
        if (type_ == 14 and subtype in (0, 2)) or (type_ == 15 and subtype in (0, 1, 2)):
            return (4, 2, 1)[subtype]
        if type_ == 11 and subtype in (7, 8):
            return 4
        if type_ == 11 and subtype == 0:
            return key >> 16
        if type_ == 11 and subtype in (1, 2):
            return 8
        if type_ == 11 and subtype == 3:
            return 16
        if type_ == 12 and subtype in (3, 4):
            return 8
        if type_ == 12 and subtype == 0 and key in self.schemas:
            return self.schemas[key]['size']
        raise UnsupportedPSO('pso-element-stride-unsupported')

    def value(self, entry, schema, scope, offset, depth):
        self.charge(depth)
        _, type_, subtype, _, key = entry
        if type_ in SCALARS and subtype == 0:
            fmt, length = SCALARS[type_]
            raw = self.read(scope, offset, length)
            values = struct.unpack('>' + fmt, raw)
            require(all(not isinstance(v, float) or math.isfinite(v) for v in values), 'pso-nonfinite-value')
            if type_ == 0:
                require(values[0] in (0, 1), 'pso-bool-profile')
            return dict(rawHex=raw.hex(), value=bool(values[0]) if type_ == 0 else
                        values[0] if len(values) == 1 else list(values))
        if (type_ == 14 and subtype in (0, 2)) or (type_ == 15 and subtype in (0, 1, 2)):
            length = (4, 2, 1)[subtype]
            raw = self.read(scope, offset, length)
            return dict(rawHex=raw.hex(), value=int.from_bytes(raw, 'big', signed=type_ == 14 and subtype == 0),
                        enumRefKey=key)
        if type_ == 11:
            if subtype in (7, 8):
                raw = self.read(scope, offset, 4)
                return dict(rawHex=raw.hex(), hash=int.from_bytes(raw, 'big'))
            if subtype == 0:
                raw = self.read(scope, offset, key >> 16)
            elif subtype in (1, 2):
                pointer, padding = struct.unpack('>II', self.read(scope, offset, 8))
                if padding:
                    raise UnsupportedPSO('pso-string-pointer-padding')
                if not pointer:
                    return dict(value='', nullPointer=True)
                target = self.pointer(pointer)
                raw = self.read(target, 0, min(target[2], 4096))
                require(b'\0' in raw, 'pso-string-termination-bound')
                raw = raw[:raw.index(b'\0') + 1]
            elif subtype == 3:
                pointer, count1, count2 = self.header(scope, offset)
                count = min(count1, count2) if count2 else count1
                require(count <= 4096, 'pso-string-size-bound')
                raw = self.read(self.pointer(pointer), 0, count) if count else b''
            else:
                raise UnsupportedPSO('pso-string-subtype-unsupported')
            result = dict(rawHex=raw.hex(), value=raw.split(b'\0', 1)[0].decode('utf-8', errors='strict'))
            if subtype == 3:
                result.update(count1=count1, count2=count2)
            return result
        if type_ == 12:
            if subtype == 0:
                target = scope[0], scope[1] + offset, scope[2] - offset
                return self.structure(key, target, depth)
            if subtype in (3, 4):
                pointer, padding = struct.unpack('>II', self.read(scope, offset, 8))
                if padding:
                    raise UnsupportedPSO('pso-structure-pointer-padding')
                if not pointer:
                    return dict(nullPointer=True)
                target = self.pointer(pointer)
                return self.structure(self.blocks[target[0]][0], target, depth)
            raise UnsupportedPSO('pso-structure-subtype-unsupported')
        if type_ == 13:
            index = key & 0xffff
            if index >= len(schema['fields']):
                index = key & 0xfff
            require(index < len(schema['fields']) and schema['fields'][index][0] == ARRAYINFO,
                    'pso-arrayinfo-index')
            element = schema['fields'][index]
            if subtype == 0 or (subtype == 4 and element[2] == 3):
                pointer, count, count2 = self.header(scope, offset)
                target = self.pointer(pointer) if count else None
            elif subtype in (1, 2, 4):
                count = key >> 16
                self.read(scope, offset, 0)
                target = scope[0], scope[1] + offset, scope[2] - offset
            else:
                raise UnsupportedPSO('pso-array-subtype-unsupported')
            require(count <= MAX_VALUES - self.nodes, 'pso-array-value-limit')
            if not count:
                return dict(items=[])
            stride = self.stride(element)
            require(stride > 0 and count * stride <= target[2], 'pso-array-block-bound')
            items = []
            for n in range(count):
                item_scope = target[0], target[1] + n * stride, stride
                items.append(self.value(element, schema, item_scope, 0, depth + 1))
            result = dict(itemType=element[1], itemSubtype=element[2], items=items)
            if subtype == 0 or (subtype == 4 and element[2] == 3):
                result.update(count1=count, count2=count2)
            return result
        raise UnsupportedPSO('pso-member-type-unsupported')


def parse_pso_definition(data):
    reader = Reader(data)
    block = reader.root - 1
    root = reader.structure(reader.blocks[block][0], (block, 0, reader.blocks[block][2]), 0)
    return dict(format='PSO', sourceSHA256=hashlib.sha256(data).hexdigest(), sourceBytes=len(data),
                root=root, schemas=reader.schemas, enums=reader.enums, blocks=reader.blocks,
                sectionSHA256={k.decode('ascii', errors='strict'): hashlib.sha256(v).hexdigest()
                               for k, v in reader.sections.items()},
                decodedValues=reader.nodes, unsupportedFields=reader.unsupported,
                decodeComplete=reader.unsupported == 0, engineSemanticsImplemented=False)
