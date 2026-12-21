import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Scripts'))
from plan_hallow_surface_walk import candidate_walk, segment_hits


def fixture(wall=False):
    # Coordinates are inches. A flat floor and optional wall at x=100.
    faces = [([0,-100,0], [250,-100,0], [250,100,0]),
             ([0,-100,0], [250,100,0], [0,100,0])]
    if wall:
        faces += [([100,-100,0], [100,100,0], [100,100,100]),
                  ([100,-100,0], [100,100,100], [100,-100,100])]
    return np.asarray(faces, dtype=float)


class SurfaceWalkTests(unittest.TestCase):
    def test_walk_stays_on_floor(self):
        result = candidate_walk(fixture(), [1,0,64], [1,0], metres=4)
        self.assertEqual(result['metres'], 4)
        self.assertTrue(all(abs(p[2]-64) < 1e-6 for p in result['positions']))

    def test_wall_stops_the_walk(self):
        result = candidate_walk(fixture(wall=True), [1,0,64], [1,0], metres=4)
        self.assertEqual(result['reason'], 'mesh obstruction')
        self.assertEqual(result['metres'], 2)

    def test_finite_segment_and_no_floor(self):
        tris = fixture(wall=True)
        self.assertFalse(segment_hits(tris, [1,0,50], [50,0,50]))
        self.assertTrue(segment_hits(tris, [1,0,50], [150,0,50]))
        result = candidate_walk(tris, [1,0,64], [-1,0], metres=4)
        self.assertEqual(result['metres'], 0)
        self.assertEqual(result['reason'], 'no floor within step limit')

    def test_rejects_zero_direction(self):
        with self.assertRaises(ValueError):
            candidate_walk(fixture(), [1,0,64], [0,0])


if __name__ == '__main__': unittest.main()
