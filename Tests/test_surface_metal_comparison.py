"""Frame provenance/shape checks, without running a renderer or LLVM."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Experiments/ProvingGround/world'))
from surface_bake import read_metal_frame, read_metal_result


class MetalComparisonTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.row = {'file': 'view-00.rgba', 'width': 2, 'height': 1,
                    'camera': {'eye': [1, 2, 3], 'yawDegrees': 0, 'width': 2, 'height': 1, 'fov': 60}}
        self.pixels = np.array([[[1, 2, 3, 255], [4, 5, 6, 255]]], dtype=np.uint8)
        (self.folder/'view-00.rgba').write_bytes(self.pixels.tobytes())

    def read(self, row=None):
        return read_metal_frame(self.folder, self.row if row is None else row, 0, np.array([1, 2, 3]), 0, 2, 1, 60)

    def test_exact_pixels_are_preserved(self):
        np.testing.assert_array_equal(self.read(), self.pixels[..., :3])

    def test_wrong_camera_or_filename_rejected(self):
        variants = []
        for field, value in [('eye', [1, 2, 4]), ('yawDegrees', 1), ('yawDegrees', float('nan')),
                             ('width', 3), ('height', 2), ('fov', 59)]:
            row = copy.deepcopy(self.row); row['camera'][field] = value; variants.append(row)
        for field, value in [('width', 3), ('height', 2), ('file', '../view-00.rgba'), ('file', '/tmp/view-00.rgba')]:
            row = copy.deepcopy(self.row); row[field] = value; variants.append(row)
        for row in variants:
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, 'camera mismatch'):
                self.read(row)

    def test_truncated_or_extra_frame_rejected(self):
        for raw in [self.pixels.tobytes()[:-1], self.pixels.tobytes() + b'\0']:
            (self.folder/'view-00.rgba').write_bytes(raw)
            with self.assertRaisesRegex(ValueError, 'byte length'):
                self.read()

    def test_transparent_frame_rejected(self):
        self.pixels[0, 0, 3] = 0
        (self.folder/'view-00.rgba').write_bytes(self.pixels.tobytes())
        with self.assertRaisesRegex(ValueError, 'opaque'):
            self.read()

    def test_same_package_complete_mac_result_required(self):
        valid = {'status': 'MAC_METAL_SURFACE_SMOKE', 'phoneRun': False,
                 'packageBaseSHA256': hashlib.sha256(b'base').hexdigest(), 'views': [self.row]}
        target = self.folder/'result.json'
        target.write_text(json.dumps(valid))
        self.assertEqual(read_metal_result(self.folder, 1, b'base'), valid)
        with self.assertRaises(ValueError):
            read_metal_result(self.folder, 1, b'other base')
        for field, value in [('status', 'FAILED'), ('phoneRun', True), ('views', [])]:
            altered = copy.deepcopy(valid); altered[field] = value; target.write_text(json.dumps(altered))
            with self.subTest(field=field), self.assertRaises(ValueError):
                read_metal_result(self.folder, 1, b'base')


if __name__ == '__main__':
    unittest.main()
