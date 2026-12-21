"""Owned PSO bytes: values, pointers and rejection behavior, no game needed."""
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'jsnow/Bakery'))
from pso_definition import parse_pso_definition


def section(tag, body):
    return struct.pack('>4sI', tag, len(body) + 8) + body


def fixture(schemas, blocks, root=1, extended=False):
    data, mapping = bytearray(b'pppppppp'), []
    for kind, payload in blocks:
        mapping.append((kind, len(data) + 8, 0, len(payload)))
        data.extend(payload)
    psin = section(b'PSIN', data)
    if extended:
        header = struct.pack('>IHH4H', root, 0x8000, 0x7070, len(blocks), 0, 0, 0)
    else:
        header = struct.pack('>IHH', root, len(blocks), 0x7070)
    pmap = section(b'PMAP', header + b''.join(struct.pack('>4I', *m) for m in mapping))
    index, records = [], bytearray()
    for kind, size, fields in schemas:
        index.append((kind, 12 + len(schemas) * 8 + len(records)))
        records.extend(struct.pack('>3I', len(fields), size, 0))
        records.extend(b''.join(struct.pack('>IBBHI', *field) for field in fields))
    psch = section(b'PSCH', struct.pack('>I', len(schemas)) +
                   b''.join(struct.pack('>II', *item) for item in index) + records)
    return psin + pmap + psch


class PSODefinitionTests(unittest.TestCase):
    def test_big_endian_scalars_hash_and_raw_float_bits(self):
        fields = [(11, 5, 0, 0, 0), (12, 7, 0, 4, 0), (13, 0, 0, 8, 0),
                  (14, 11, 7, 12, 0), (15, 9, 0, 16, 0)]
        body = struct.pack('>ifB3xI3f', -37, 1.25, 1, 0xfedcba98, 1., -2., 0.5)
        result = parse_pso_definition(fixture([(123, len(body), fields)], [(123, body)]))
        values = [f['value'] for f in result['root']['fields']]
        self.assertEqual(values[0]['value'], -37)
        self.assertEqual(values[1], dict(value=1.25, rawHex='3fa00000'))
        self.assertIs(values[2]['value'], True)
        self.assertEqual(values[3]['hash'], 0xfedcba98)
        self.assertEqual(values[4]['value'], [1., -2., 0.5])
        self.assertTrue(result['decodeComplete'])
        self.assertFalse(result['engineSemanticsImplemented'])

    def test_inline_and_pointer_structures_and_typed_array(self):
        scalar = [(77, 6, 0, 0, 0)]
        # Root contains an inline child, a child pointer, and a pointer array
        # of two scalar structures. The first ARRAYINFO is a pseudo-member.
        fields = [(10, 12, 0, 0, 2), (11, 12, 3, 8, 2),
                  (256, 12, 0, 0, 2), (12, 13, 0, 16, 2)]
        root = struct.pack('>I4xIIIIHHI', 17, 2, 0, 3, 0, 2, 2, 0)
        raw = fixture([(1, 32, fields), (2, 4, scalar)],
                      [(1, root), (2, struct.pack('>I', 23)), (2, struct.pack('>2I', 41, 43))],
                      extended=True)
        result = parse_pso_definition(raw)
        values = [f['value'] for f in result['root']['fields']]
        self.assertEqual(values[0]['fields'][0]['value']['value'], 17)
        self.assertEqual(values[1]['fields'][0]['value']['value'], 23)
        self.assertEqual([v['fields'][0]['value']['value'] for v in values[2]['items']], [41, 43])
        self.assertTrue(result['decodeComplete'])

    def test_pointer_array_uses_two_u32_words_and_each_dynamic_type(self):
        fields = [(256, 12, 3, 0, 0), (90, 13, 0, 0, 0)]
        root = struct.pack('>IIHHI', 2, 0, 2, 2, 0)
        slots = struct.pack('>4I', 3, 0, 0, 0)
        raw = fixture([(1, 16, fields), (3, 4, [(5, 6, 0, 0, 0)])],
                      [(1, root), (900, slots), (3, struct.pack('>I', 99))])
        values = parse_pso_definition(raw)['root']['fields'][0]['value']['items']
        self.assertEqual(values[0]['typeHash'], 3)
        self.assertEqual(values[0]['fields'][0]['value']['value'], 99)
        self.assertEqual(values[1], {'nullPointer': True})

    def test_inline_array_and_utf8_pointer_string(self):
        fields = [(256, 6, 0, 0, 0), (8, 13, 1, 0, 2 << 16), (9, 11, 2, 8, 0)]
        raw = fixture([(1, 16, fields)], [(1, struct.pack('>4I', 5, 6, 2, 0)),
                                            (44, 'caf\u00e9\0'.encode())])
        values = [r['value'] for r in parse_pso_definition(raw)['root']['fields']]
        self.assertEqual([v['value'] for v in values[0]['items']], [5, 6])
        self.assertEqual(values[1]['value'], 'caf\u00e9')

    def test_unknown_type_is_explicit_and_not_a_complete_decode(self):
        raw = fixture([(1, 4, [(9, 255, 0, 0, 0)])], [(1, bytes(4))])
        result = parse_pso_definition(raw)
        self.assertFalse(result['decodeComplete'])
        self.assertEqual(result['unsupportedFields'], 1)
        self.assertEqual(result['root']['fields'][0]['status'], 'UNSUPPORTED')

    def test_rejects_cross_structure_read_even_inside_same_block(self):
        raw = fixture([(1, 4, [(9, 6, 0, 4, 0)])], [(1, bytes(8))])
        with self.assertRaisesRegex(ValueError, 'pso-structure-read-bound'):
            parse_pso_definition(raw)

    def test_rejects_cycles_invalid_pointer_and_array_extent(self):
        cyclic = fixture([(1, 8, [(9, 12, 3, 0, 1)])], [(1, struct.pack('>II', 1, 0))])
        with self.assertRaisesRegex(ValueError, 'pso-cyclic'):
            parse_pso_definition(cyclic)
        invalid = fixture([(1, 8, [(9, 12, 3, 0, 1)])], [(1, struct.pack('>II', 4095, 0))])
        with self.assertRaisesRegex(ValueError, 'pso-pointer-bound'):
            parse_pso_definition(invalid)
        fields = [(256, 6, 0, 0, 0), (9, 13, 0, 0, 0)]
        for count, capacity in [(2, 1), (2, 2)]:
            raw = fixture([(1, 16, fields)], [(1, struct.pack('>IIHHI', 2, 0, count, capacity, 0)),
                                               (2, bytes(4))])
            with self.subTest(count=count, capacity=capacity), self.assertRaisesRegex(ValueError, 'block-bound'):
                parse_pso_definition(raw)

    def test_count_words_are_preserved_and_char_pointer_uses_documented_minimum(self):
        fields = [(256, 6, 0, 0, 0), (8, 13, 0, 0, 0), (9, 11, 3, 16, 0)]
        root = struct.pack('>IIHHI', 2, 0, 2, 1, 0) + struct.pack('>IIHHI', 3, 0, 5, 4, 0)
        raw = fixture([(1, 32, fields)], [(1, root), (2, struct.pack('>2I', 10, 20)), (3, b'text\0')])
        fields = parse_pso_definition(raw)['root']['fields']
        array, string = [f['value'] for f in fields]
        self.assertEqual([v['value'] for v in array['items']], [10, 20])
        self.assertEqual((array['count1'], array['count2']), (2, 1))
        self.assertEqual((string['value'], string['count1'], string['count2']), ('text', 5, 4))

    def test_unsigned_byte_enum_signed_word_enum_and_unsupported_enum_subtype(self):
        fields = [(1, 14, 2, 0, 44), (2, 14, 0, 4, 44), (3, 14, 1, 8, 44)]
        raw = fixture([(1, 12, fields)], [(1, struct.pack('>B3xiI', 255, -1, 0))])
        result = parse_pso_definition(raw)
        fields = result['root']['fields']
        self.assertEqual(fields[0]['value']['value'], 255)
        self.assertEqual(fields[1]['value']['value'], -1)
        self.assertEqual(fields[2]['status'], 'UNSUPPORTED')
        self.assertFalse(result['decodeComplete'])

    def test_rejects_sections_schema_aliases_nonfinite_and_trailing_bytes(self):
        good = fixture([(1, 4, [(9, 7, 0, 0, 0)])], [(1, struct.pack('>f', 1.))])
        for raw in [good[:-1], good + b'bad', good + good[:20], b'not a PSO',
                    fixture([(1, 4, [(9, 7, 0, 0, 0)])], [(1, struct.pack('>f', float('nan')))]),
                    fixture([(1, 4, []), (1, 4, [])], [(1, bytes(4))])]:
            with self.subTest(length=len(raw)), self.assertRaises(ValueError):
                parse_pso_definition(raw)

    def test_schema_record_alias_depth_and_value_budgets_reject(self):
        raw = bytearray(fixture([(1, 4, []), (2, 4, [])], [(1, bytes(4))]))
        at = raw.index(b'PSCH')
        first = struct.unpack_from('>I', raw, at + 16)[0]
        struct.pack_into('>I', raw, at + 24, first)
        with self.assertRaisesRegex(ValueError, 'schema-record-bound-or-overlap'):
            parse_pso_definition(bytes(raw))
        raw = fixture([(1, 8, [(7, 12, 3, 0, 1)])],
                      [(1, struct.pack('>II', 2, 0)), (1, struct.pack('>II', 3, 0)),
                       (1, bytes(8))])
        with patch('pso_definition.MAX_DEPTH', 1), self.assertRaisesRegex(ValueError, 'complexity-limit'):
            parse_pso_definition(raw)
        fields = [(256, 6, 0, 0, 0), (9, 13, 0, 0, 0)]
        raw = fixture([(1, 16, fields)], [(1, struct.pack('>IIHHI', 2, 0, 2, 2, 0)),
                                           (2, bytes(8))])
        with patch('pso_definition.MAX_VALUES', 3), self.assertRaisesRegex(ValueError, 'array-value-limit'):
            parse_pso_definition(raw)


if __name__ == '__main__':
    unittest.main()
