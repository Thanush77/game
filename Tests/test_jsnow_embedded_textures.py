from dataclasses import replace
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'Scripts'), str(ROOT / 'jsnow/Bakery')]
from check_jsnow_rpf_ng import owned_texture
from rpf_archive import Resource
from rpf_texture import textures, embedded_textures, texture_catalog, SYSTEM, GRAPHICS


class EmbeddedTextureTests(unittest.TestCase):
    def fixture(self):
        original, blocks = owned_texture()
        body = bytearray(original.body); body[512:576] = original.body[:64]
        entry = replace(original.entry, name='owned.ydr', system_flags=0xa0020000, graphics_flags=0x50020000)
        return Resource(entry, bytes(body)), blocks, original

    def test_embedded_dictionary_preserves_standalone_blocks(self):
        resource, blocks, original = self.fixture()
        embedded, = embedded_textures(resource, SYSTEM + 512)
        standalone, = textures(original)
        self.assertEqual(embedded, standalone)
        self.assertEqual(embedded.blocks, blocks)
        self.assertEqual(embedded.dds(), standalone.dds())
        item, = texture_catalog(resource, SYSTEM + 512)
        self.assertEqual(item['address'], SYSTEM + 64)
        self.assertEqual(item['name'], 'owned')

    def test_invalid_pointer_and_version_reject(self):
        resource, _, original = self.fixture()
        for address in (0, GRAPHICS, SYSTEM + 8190, True):
            with self.assertRaises(ValueError):
                embedded_textures(resource, address)
        with self.assertRaisesRegex(ValueError, 'resource-version'):
            embedded_textures(original, SYSTEM)
        with self.assertRaisesRegex(ValueError, 'ytd-version'):
            textures(resource)

    def test_bad_counts_reject_without_fabricated_textures(self):
        resource, _, _ = self.fixture()
        body = bytearray(resource.body); struct.pack_into('<H', body, 512 + 40, 2)
        with self.assertRaisesRegex(ValueError, 'dictionary-counts'):
            embedded_textures(Resource(resource.entry, bytes(body)), SYSTEM + 512)

    def test_explicit_selection_does_not_claim_other_format_support(self):
        resource, blocks, _ = self.fixture()
        body = bytearray(resource.body)
        for at in (512 + 40, 512 + 42, 512 + 56, 512 + 58):
            struct.pack_into('<H', body, at, 2)
        struct.pack_into('<I', body, 244, 0x87654321)
        struct.pack_into('<Q', body, 264, SYSTEM + 576)
        body[576:720] = body[64:208]
        struct.pack_into('<Q', body, 576 + 40, SYSTEM + 1100)
        struct.pack_into('<I', body, 576 + 88, 0x15)
        body[1100:1106] = b'other\0'
        changed = Resource(resource.entry, bytes(body))
        with self.assertRaisesRegex(ValueError, 'pixel-format'):
            embedded_textures(changed, SYSTEM + 512)
        chosen, = embedded_textures(changed, SYSTEM + 512, names=['OWNED'])
        self.assertEqual(chosen.blocks, blocks)
        with self.assertRaisesRegex(ValueError, 'pixel-format'):
            embedded_textures(changed, SYSTEM + 512, names=['other'])
        with self.assertRaisesRegex(ValueError, 'selected-texture-missing'):
            embedded_textures(changed, SYSTEM + 512, names=['missing'])


if __name__ == '__main__':
    unittest.main()
