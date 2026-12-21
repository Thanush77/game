"""Exercise the real generic importer with independently known transforms and images."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'Experiments/ProvingGround/world'))
import scene_bake as S


class SceneImportBridgeTests(unittest.TestCase):
    def test_real_import_preserves_world_geometry_uv_and_alpha_without_renderer(self):
        with tempfile.TemporaryDirectory() as tmp:
            area = Path(tmp)/'area'; area.mkdir(); out = Path(tmp)/'imported'
            data = struct.pack('<9f6f3H', 0,0,0, 1,0,0, 0,1,0, 0,0, 1,0, 0,1, 0,1,2)
            (area/'geometry.bin').write_bytes(data)
            Image.fromarray(np.array([[[255,0,0,255],[0,255,0,0]],[[0,0,255,255],[255,255,255,255]]],np.uint8)).save(area/'image.png')
            g = dict(asset=dict(version='2.0'), buffers=[dict(uri='geometry.bin',byteLength=len(data))],
                bufferViews=[dict(buffer=0,byteOffset=0,byteLength=36),dict(buffer=0,byteOffset=36,byteLength=24),dict(buffer=0,byteOffset=60,byteLength=6)],
                accessors=[dict(bufferView=0,componentType=5126,count=3,type='VEC3'),dict(bufferView=1,componentType=5126,count=3,type='VEC2'),
                    dict(bufferView=2,componentType=5123,count=3,type='SCALAR')],
                images=[dict(uri='image.png')],textures=[dict(source=0)],
                materials=[dict(name='owned',alphaMode='MASK',pbrMetallicRoughness=dict(baseColorTexture=dict(index=0)))],
                meshes=[dict(primitives=[dict(attributes=dict(POSITION=0,TEXCOORD_0=1),indices=2,material=0)])],
                nodes=[dict(mesh=0,translation=[10,20,30],rotation=[0,2**-.5,0,2**-.5],scale=[2,3,4])],
                scenes=[dict(nodes=[0])],scene=0)
            (area/'area.gltf').write_text(json.dumps(g))
            (area/'route.json').write_text(json.dumps(dict(points=[dict(pos=[10,20,30]),dict(pos=[11,20,30])])))
            with redirect_stdout(StringIO()): S.import_area(area,out)
            with np.load(out/'world.npz') as z:
                np.testing.assert_allclose(z['v0'],np.array([[10,-30,20],[10,-28,20],[10,-30,23]])*39.37,atol=.0002)
                np.testing.assert_array_equal(z['f0'],[[0,1,2]])
                np.testing.assert_array_equal(z['uv0'],[[0,1],[1,1],[0,0]])
                part = json.loads(str(z['parts'][0]))
                np.testing.assert_array_equal(np.asarray(Image.open(part['mat']['image'])),np.asarray(Image.open(area/'image.png'))[:,:,:3])
                np.testing.assert_array_equal(np.asarray(Image.open(part['mat']['mask'])),[[255,0],[255,255]])
            w = json.loads((out/'world.json').read_text())
            self.assertEqual(w['triangles'],1)
            self.assertEqual(w['route']['path'][0]['origin'],[393.7,-1181.1,787.4])


if __name__ == '__main__': unittest.main()
