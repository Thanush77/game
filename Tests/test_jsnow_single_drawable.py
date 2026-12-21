"""YDR root admission and retained YDD buffer semantics, using an owned fixture."""
from dataclasses import replace
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'Scripts'), str(ROOT / 'jsnow/Bakery')]
from check_jsnow_original_meshes import fixture
from rpf_archive import Resource
from rpf_drawable import meshes, single_drawable_meshes, SYSTEM, GRAPHICS


def direct_fixture(graphics=False):
    dictionary, vertices, indices = fixture(graphics)
    body = bytearray(dictionary.body)
    # A standalone drawable is stored at root. Referenced vertex/index/model
    # addresses stay original; no decoder output is used to build this fixture.
    body[:208] = dictionary.body[128:336]
    return Resource(replace(dictionary.entry, name='owned.ydr'), bytes(body)), vertices, indices


class SingleDrawableTests(unittest.TestCase):
    def test_system_and_graphics_original_buffers(self):
        for graphics in (False, True):
            resource, vertices, indices = direct_fixture(graphics)
            mesh, = single_drawable_meshes(resource)
            self.assertEqual(mesh.drawable_address, SYSTEM)
            self.assertEqual((mesh.vertices, mesh.indices), (vertices, indices))
            self.assertEqual(mesh.position_bounds, ((-1., 0., 0.), (1., 1., 0.)))
            self.assertEqual((mesh.vertex_count, mesh.shader_index), (3, 2))

    def test_ydd_still_reads_the_same_dictionary(self):
        resource, vertices, indices = fixture()
        mesh, = meshes(resource)
        self.assertEqual(mesh.drawable_hash, 0x12345678)
        self.assertEqual((mesh.vertices, mesh.indices), (vertices, indices))
        with self.assertRaisesRegex(ValueError, 'ydr-resource-name'):
            single_drawable_meshes(resource)

    def test_invalid_root_graph_rejects(self):
        resource, _, _ = direct_fixture()
        for offset, fmt, value in [(24, '<Q', SYSTEM + 1600), (80, '<Q', GRAPHICS + 352),
                                   (168, '<Q', SYSTEM + 4096), (32, '<f', float('nan'))]:
            body = bytearray(resource.body); struct.pack_into(fmt, body, offset, value)
            with self.assertRaises(ValueError):
                single_drawable_meshes(Resource(resource.entry, bytes(body)))

    def test_version_and_truncation_reject(self):
        resource, _, _ = direct_fixture()
        with self.assertRaisesRegex(ValueError, 'ydr-version-recipe'):
            single_drawable_meshes(Resource(replace(resource.entry, graphics_flags=0x61000000), resource.body))
        with self.assertRaisesRegex(ValueError, 'ydd-resource-size'):
            single_drawable_meshes(Resource(resource.entry, resource.body[:-1]))


if __name__ == '__main__':
    unittest.main()
