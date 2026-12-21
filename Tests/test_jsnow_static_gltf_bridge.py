"""Independent geometry and rejection cases for the stored-view asset bridge."""
import importlib.util
from pathlib import Path
import struct
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('gta_static_gltf', ROOT/'Scripts/export_jsnow_gta_static_gltf.py')
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)

def fixture():
    vertices = b''.join(struct.pack('<6f4B2f', *p, 0, 0, 1, 10, 20, 30, 255, 0, 0)
        for p in [(1, 2, 3), (2, 2, 3), (1, 3, 3)])
    return SimpleNamespace(vertex_count=3, stride=36, vertices=vertices, indices=struct.pack('<3H', 0, 1, 2),
        attributes=(('POSITION','float3',0,12),('NORMAL','float3',12,12),('COLOR0','colour',24,4),('TEXCOORD0','float2',28,8)),
        drawable_hash=123, drawable_name='owned-triangle', lod=0, model_slot=0, geometry_slot=0, shader_index=2)

class BridgeTests(unittest.TestCase):
    def test_coordinate_winding_and_original_identity(self):
        mesh = fixture(); original = mesh.vertices
        g, data = module.gltf_geometry([mesh], 1.0)
        primitive = g['meshes'][0]['primitives'][0]
        def raw(i):
            v = g['bufferViews'][g['accessors'][i]['bufferView']]
            return data[v['byteOffset']:v['byteOffset']+v['byteLength']]
        self.assertEqual(struct.unpack_from('<3f',raw(primitive['attributes']['POSITION'])), (1,3,-2))
        self.assertEqual(struct.unpack_from('<3f',raw(primitive['attributes']['NORMAL'])), (0,1,0))
        self.assertEqual(struct.unpack('<3H',raw(primitive['indices'])), (0,1,2))
        self.assertEqual(raw(primitive['attributes']['_JSNOW_SOURCE_COLOR0']), bytes([10,20,30,255])*3)
        self.assertEqual(mesh.vertices, original)
        self.assertFalse(g['extras']['gameplayReady'])
        self.assertFalse(g['extras']['originalMaterialsBound'])

    def test_invalid_buffers_and_indices_reject(self):
        mesh = fixture(); mesh.indices = struct.pack('<3H',0,1,3)
        with self.assertRaisesRegex(ValueError,'index-range'): module.gltf_geometry([mesh],1)
        mesh = fixture(); mesh.vertices = mesh.vertices[:-1]
        with self.assertRaisesRegex(ValueError,'vertex-size'): module.gltf_geometry([mesh],1)

    def test_nonfinite_units_and_positions_reject(self):
        with self.assertRaisesRegex(ValueError,'source-units'): module.gltf_geometry([fixture()],float('nan'))
        mesh=fixture(); mesh.vertices=struct.pack('<f',float('inf'))+mesh.vertices[4:]
        with self.assertRaisesRegex(ValueError,'nonfinite-attribute'): module.gltf_geometry([mesh],1)

    def test_original_zero_normals_are_reported_and_not_emitted_as_unit_normals(self):
        mesh=fixture(); mesh.vertices=mesh.vertices[:12]+bytes(12)+mesh.vertices[24:]
        g,_=module.gltf_geometry([mesh],1)
        self.assertNotIn('NORMAL',g['meshes'][0]['primitives'][0]['attributes'])
        self.assertEqual(g['meshes'][0]['extras']['sourceZeroNormals'],1)
        self.assertEqual(g['meshes'][0]['extras']['normalPolicy'],'consumer-face-normals-required')

if __name__=='__main__': unittest.main()
