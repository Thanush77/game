import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Experiments/ProvingGround/world'))
from route_sampling import road_samples


class RoadSamplingTests(unittest.TestCase):
    def test_short_route_produces_eight_points_and_preserves_endpoints(self):
        path = [{'origin': [float(i), 0.0, 64.0]} for i in range(13)]
        road = road_samples(path, 64)
        self.assertEqual(road.shape, (8, 3))
        np.testing.assert_allclose(road[0], [0, 0, 0])
        np.testing.assert_allclose(road[-1], [12, 0, 0])
        self.assertTrue(np.all(np.diff(road[:, 0]) > 0))

    def test_long_route_preserves_original_stride(self):
        path = [{'origin': [float(i), 1.0, 66.0]} for i in range(321)]
        road = road_samples(path, 64)
        np.testing.assert_allclose(road[:, 0], np.arange(0, 321, 40))
        np.testing.assert_allclose(road[:, 2], 2)

    def test_missing_stationary_or_nonfinite_routes_are_rejected(self):
        for path in ([], [{'origin': [1, 2, 3]}] * 4,
                     [{'origin': [0, 0, 0]}, {'origin': [float('nan'), 1, 0]}]):
            with self.subTest(path=path), self.assertRaises(ValueError):
                road_samples(path, 64)


if __name__ == '__main__':
    unittest.main()
