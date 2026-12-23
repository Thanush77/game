#!/usr/bin/env python3
"""Focused malformed raw-table and UTF-16 checks for the independent NLS reader.

This does not test the guest API, execute Windows, or establish game behavior.
The separate inspector --generated comparison covers every encoded input/map.
"""
import importlib.util
from pathlib import Path
import struct
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('raw_casing_oracle', ROOT / 'Scripts/inspect_jsnow_casing_data.py')
ORACLE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ORACLE)


class CasingDataChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = ORACLE.SORT.read_bytes()
        cls.clean = ORACLE.CasingOracle(cls.raw)
        cls.keys, cls.cases, cls.ctypes, cls.ids = struct.unpack_from('<4I', cls.raw)

    def changed(self, at, value, fmt='<H'):
        raw = bytearray(self.raw)
        struct.pack_into(fmt, raw, at, value)
        return bytes(raw)

    def changed_word(self, index, value):
        return self.changed(self.cases + 2 * index, value)

    def test_fixed_scalar_and_utf16_examples(self):
        scalar, units = ORACLE.check_examples(self.clean)
        self.assertEqual(len(scalar), 22)
        self.assertEqual(len(units), 5)

    def test_header_truncated(self):
        with self.assertRaises(ValueError):
            ORACLE.CasingOracle(self.raw[:15])

    def test_section_order(self):
        with self.assertRaises(ValueError):
            ORACLE.CasingOracle(self.changed(8, self.cases, '<I'))

    def test_section_alignment(self):
        with self.assertRaises(ValueError):
            ORACLE.CasingOracle(self.changed(4, self.cases + 2, '<I'))

    def test_version(self):
        with self.assertRaises(ValueError):
            ORACLE.CasingOracle(self.changed_word(0, 2))

    def test_upper_length_below_header(self):
        with self.assertRaises(ValueError):
            ORACLE.CasingOracle(self.changed_word(1, 1))

    def test_upper_length_crosses_section(self):
        with self.assertRaises(ValueError):
            ORACLE.CasingOracle(self.changed_word(1, 0xffff))

    def test_lower_length_crosses_section(self):
        prefix = 1 + self.clean.words[1]
        with self.assertRaises(ValueError):
            ORACLE.CasingOracle(self.changed_word(prefix, 0xffff))

    def test_guid_count_truncated(self):
        with self.assertRaises(ValueError):
            ORACLE.CasingOracle(self.changed(self.ids + 4, 1024, '<I')[:self.ids + 100])

    def test_guid_into_interior_of_case_block(self):
        with self.assertRaises(ValueError):
            ORACLE.CasingOracle(self.changed(self.ids + 8 + 32, 6613, '<I'))

    def test_duplicate_guid(self):
        raw = bytearray(self.raw)
        raw[self.ids + 8 + 36:self.ids + 8 + 52] = raw[self.ids + 8:self.ids + 24]
        with self.assertRaises(ValueError):
            ORACLE.CasingOracle(raw)

    def test_bmp_first_index_bound(self):
        oracle = ORACLE.CasingOracle(self.changed_word(2, 0xffff))
        with self.assertRaises(ValueError):
            oracle.lookup(0, 0)

    def test_bmp_second_index_bound(self):
        table = self.clean.maps[0]['words']
        oracle = ORACLE.CasingOracle(self.changed_word(2 + table[0], 0xffff))
        with self.assertRaises(ValueError):
            oracle.lookup(0, 0)

    def test_bmp_leaf_must_not_read_lower_length_or_data(self):
        table = self.clean.maps[0]['words']
        oracle = ORACLE.CasingOracle(self.changed_word(2 + table[0], len(table) - 1))
        with self.assertRaises(ValueError):
            oracle.lookup(0, 15)

    def test_high_first_index_bound(self):
        oracle = ORACLE.CasingOracle(self.changed_word(2 + 256, 0xffff))
        with self.assertRaises(ValueError):
            oracle.lookup(0, 0x10000)

    def test_high_second_index_bound(self):
        table = self.clean.maps[0]['words']
        oracle = ORACLE.CasingOracle(self.changed_word(2 + table[256], 0xffff))
        with self.assertRaises(ValueError):
            oracle.lookup(0, 0x10000)

    def test_high_uint32_delta_must_not_read_next_table(self):
        table = self.clean.maps[0]['words']
        oracle = ORACLE.CasingOracle(self.changed_word(2 + table[256], len(table) - 1))
        with self.assertRaises(ValueError):
            oracle.lookup(0, 0x10000)

    def test_non_unicode_high_mapping_rejected_by_utf16_writer(self):
        table = self.clean.maps[0]['words']
        delta_at = table[table[256]]
        raw = bytearray(self.raw)
        struct.pack_into('<I', raw, self.cases + 2 * (2 + delta_at), 0x10ffff)
        oracle = ORACLE.CasingOracle(raw)
        with self.assertRaises(ValueError):
            oracle.map_utf16(0, [0xd800, 0xdc00])

    def test_invalid_lookup_inputs(self):
        for index, point in ((-1, 0), (6, 0), (0, -1), (0, 0x110000)):
            with self.subTest(index=index, point=point), self.assertRaises(ValueError):
                self.clean.lookup(index, point)

    def test_invalid_utf16_inputs(self):
        for units in ([-1], [0x10000]):
            with self.subTest(units=units), self.assertRaises(ValueError):
                self.clean.map_utf16(0, units)


if __name__ == '__main__':
    unittest.main()
