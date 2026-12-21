"""Owned binary fixtures for independently specified YMAP placement layouts."""
from dataclasses import replace
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from rpf_archive import Entry, Resource
from rpf_map import placements, SYSTEM, CMAPDATA, CENTITYDEF


def fixture():
    body = bytearray(4096)
    struct.pack_into('<IHB', body, 16, 0x50524430, 0x79, 1)
    struct.pack_into('<iQ', body, 28, 1, SYSTEM + 128)
    struct.pack_into('<Q', body, 48, SYSTEM + 256)
    struct.pack_into('<hhh', body, 72, 2, 0, 3)
    struct.pack_into('<II', body, 128, CMAPDATA, 3448101671)
    struct.pack_into('<i', body, 152, 512)
    struct.pack_into('<II', body, 160, CENTITYDEF, 1825799514)
    struct.pack_into('<i', body, 184, 128)
    for i, (name, size, offset) in enumerate([(CMAPDATA, 512, 512), (7, 8, 1024), (CENTITYDEF, 128, 1056)]):
        struct.pack_into('<IiQ', body, 256 + i * 16, name, size, SYSTEM + offset)
    struct.pack_into('<4I', body, 520, 111, 222, 3, 4)
    for offset, vector in [(32, (-100., -200., -30.)), (48, (100., 200., 30.)), (64, (-10., -20., -3.)), (80, (10., 20., 3.))]:
        struct.pack_into('<3f', body, 512 + offset, *vector)
    struct.pack_into('<QHHI', body, 608, 2, 1, 1, 0)
    struct.pack_into('<Q', body, 1024, 3)
    struct.pack_into('<III', body, 1064, 0x12345678, 1572864, 42)
    struct.pack_into('<3f', body, 1088, 100., -200., 30.)
    struct.pack_into('<4f', body, 1104, 0., 0., .6, .8)
    struct.pack_into('<ffiff', body, 1120, 2., 3., 99, 350., 100.)
    struct.pack_into('<III', body, 1140, 2, 0, 1)
    entry = Entry(1, 'owned.ymap', 'resource', system_flags=0x01000000, graphics_flags=0x20000000)
    return Resource(entry, bytes(body))


class MapPlacementTests(unittest.TestCase):
    def test_exact_numeric_placement_and_cross_map_parent_preserved(self):
        source = fixture(); data = placements(source); entity, = data['entities']
        self.assertEqual((data['nameHash'], data['parentMapHash']), (111, 222))
        self.assertEqual(entity['position'], [100., -200., 30.])
        self.assertEqual(entity['archetypeHash'], 0x12345678)
        self.assertEqual((entity['scaleXY'], entity['scaleZ'], entity['parentIndex']), (2., 3., 99))
        self.assertFalse(entity['parentLinkResolved'])
        self.assertTrue(data['encryptedStringsPresent'])
        self.assertFalse(data['encryptedStringsInterpreted'])
        self.assertFalse(data['rotationConventionApplied'])
        self.assertEqual(source.body, fixture().body)

    def test_bad_schema_pointer_type_and_truncation_reject(self):
        source = fixture()
        for offset, fmt, value in [(132, '<I', 0), (28, '<i', 0), (304-16, '<I', 7),
                                   (1024, '<Q', 0), (1024, '<Q', (100 << 12) | 3),
                                   (264, '<Q', 0x60000000), (1088, '<f', float('nan')),
                                   (48, '<Q', SYSTEM + 4090)]:
            body = bytearray(source.body); struct.pack_into(fmt, body, offset, value)
            with self.assertRaises(ValueError):
                placements(Resource(source.entry, bytes(body)))
        with self.assertRaises(ValueError):
            placements(Resource(source.entry, source.body[:-1]))

    def test_unsupported_header_and_version_reject(self):
        source = fixture()
        body = bytearray(source.body); struct.pack_into('<H', body, 20, 0x80)
        with self.assertRaisesRegex(ValueError, 'meta-header-version'):
            placements(Resource(source.entry, bytes(body)))
        with self.assertRaisesRegex(ValueError, 'resource-version'):
            placements(Resource(replace(source.entry, graphics_flags=0x30000000), source.body))

    def test_empty_map_does_not_invent_an_entity(self):
        source = fixture(); body = bytearray(source.body)
        struct.pack_into('<QHHI', body, 608, 0, 0, 0, 0)
        result = placements(Resource(source.entry, bytes(body)))
        self.assertEqual(result['entities'], [])
        self.assertEqual(result['placementCount'], 0)


if __name__ == '__main__':
    unittest.main()
