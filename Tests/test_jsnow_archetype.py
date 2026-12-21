from pathlib import Path
from dataclasses import replace
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from test_jsnow_map_placements import fixture as map_fixture
from rpf_archive import Resource
from rpf_archetype import archetypes, CMAPTYPES, CBASEARCHETYPE


def fixture():
    old = map_fixture(); body = bytearray(old.body)
    for offset, value in [(128, CMAPTYPES), (132, 2608875220), (152, 80),
                          (160, CBASEARCHETYPE), (164, 2411387556), (184, 144),
                          (256, CMAPTYPES), (260, 80), (288, CBASEARCHETYPE), (292, 144)]:
        struct.pack_into('<I', body, offset, value)
    body[512:592] = bytes(80)
    struct.pack_into('<QHHI', body, 536, 2, 1, 1, 0)
    struct.pack_into('<I', body, 552, 444)
    body[1056:1200] = bytes(144)
    struct.pack_into('<fII', body, 1064, 200., 32, 0)
    struct.pack_into('<3f', body, 1088, -1., -2., -3.)
    struct.pack_into('<3f', body, 1104, 1., 2., 3.)
    struct.pack_into('<ff', body, 1136, 4., 100.)
    struct.pack_into('<7I', body, 1144, 111, 222, 0, 333, 444, 2, 555)
    return Resource(replace(old.entry, name='owned.ytyp'), bytes(body))


class ArchetypeTests(unittest.TestCase):
    def test_independent_asset_and_dictionary_fields(self):
        r = archetypes(fixture()); record, = r['records']
        self.assertEqual((record['nameHash'], record['assetNameHash'], record['assetType']), (111, 555, 2))
        self.assertEqual((record['textureDictionaryHash'], record['drawableDictionaryHash'], record['physicsDictionaryHash']), (222, 333, 444))
        self.assertEqual(record['bounds'], [[-1., -2., -3.], [1., 2., 3.]])
        self.assertEqual(len(bytes.fromhex(record['rawRecordHex'])), 144)
        self.assertFalse(r['dictionaryInheritanceResolved'])

    def test_specialized_type_is_reported_without_fake_base_record(self):
        source = fixture(); body = bytearray(source.body)
        struct.pack_into('<I', body, 288, 0xdeadbeef)
        r = archetypes(Resource(source.entry, bytes(body)))
        self.assertEqual(r['records'], [])
        self.assertEqual(r['unsupportedArchetypes'][0]['typeHash'], 0xdeadbeef)

    def test_bad_schema_pointer_and_bounds_reject(self):
        source = fixture()
        for offset, fmt, value in [(164, '<I', 0), (1024, '<Q', 0), (1088, '<f', float('nan')),
                                   (1088, '<f', 2.), (292, '<i', 140)]:
            body = bytearray(source.body); struct.pack_into(fmt, body, offset, value)
            with self.assertRaises(ValueError):archetypes(Resource(source.entry, bytes(body)))

    def test_empty_table_and_wrong_source_name(self):
        source = fixture(); body = bytearray(source.body)
        struct.pack_into('<QHHI', body, 536, 0, 0, 0, 0)
        self.assertEqual(archetypes(Resource(source.entry, bytes(body)))['declaredArchetypes'], 0)
        with self.assertRaisesRegex(ValueError, 'resource-name'):
            archetypes(Resource(replace(source.entry, name='wrong.ymap'), source.body))


if __name__ == '__main__':unittest.main()
