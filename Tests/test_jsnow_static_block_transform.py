from pathlib import Path
import math
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'Scripts'))
from prepare_hallow_gta_static_block import entity_transform


class StaticBlockTransformTests(unittest.TestCase):
    def entity(self):
        return dict(storedRotation=[0., 0., 0., 1.], position=[10., 20., 30.], scaleXY=2., scaleZ=3.)

    def test_world_position_and_nonuniform_scale_axes(self):
        result = entity_transform(self.entity())
        self.assertEqual(result['translation'], [10., 30., -20.])
        self.assertEqual(result['scale'], [2., 3., 2.])
        self.assertEqual(result['rotation'], [0., 0., 0., 1.])

    def test_stored_z_rotation_becomes_inverse_gltf_y_rotation(self):
        e = self.entity(); e['storedRotation'] = [0., 0., math.sqrt(.5), math.sqrt(.5)]
        result = entity_transform(e)
        for actual, expected in zip(result['rotation'], [0., -math.sqrt(.5), 0., math.sqrt(.5)]):
            self.assertAlmostEqual(actual, expected)
        # This quaternion rotates local +X toward glTF +Z, i.e. source -Y.
        x, y, z, w = result['rotation']
        self.assertAlmostEqual(1 - 2*y*y - 2*z*z, 0.)
        self.assertAlmostEqual(2*x*z - 2*y*w, 1.)

    def test_invalid_pose_rejected_and_mirror_preserved(self):
        e = self.entity(); e['storedRotation'] = [0., 0., 0., 0.]
        with self.assertRaises(ValueError): entity_transform(e)
        e = self.entity(); e['position'][0] = float('inf')
        with self.assertRaises(ValueError): entity_transform(e)
        e = self.entity(); e['scaleZ'] = 0.
        with self.assertRaises(ValueError): entity_transform(e)
        e = self.entity(); e['scaleZ'] = -3.
        self.assertEqual(entity_transform(e)['scale'], [2., -3., 2.])


if __name__ == '__main__':
    unittest.main()
