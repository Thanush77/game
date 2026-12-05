import unittest

import numpy as np

import viewcells as v


class ViewCellTests(unittest.TestCase):
    def setUp(self):
        self.g = v.make_world(8, 7); free = np.argwhere(~self.g)[0]
        self.o = np.array([free[0]+.5, free[1]+.5, .5]); self.dirs = v.pano_dirs()
        rgb, t = v.trace(self.g, self.o, self.dirs)
        self.cell = (self.o, rgb.round().astype(np.uint8), t.astype(np.float32))

    def test_distances_are_finite_and_inside_the_map(self):
        self.assertTrue(np.isfinite(self.cell[2]).all()); self.assertLess(float(self.cell[2].max()), 8*2)

    def test_same_position_reprojection_matches_truth_for_any_rotation(self):
        for yaw, pitch in ((.3, 0.), (2.5, .2), (-1.7, -.2)):
            truth = v.trace(self.g, self.o, v.view_dirs(yaw, pitch))[0]
            img, hole = v.reproject((self.o, yaw, pitch), [self.cell], self.dirs)
            self.assertLess(hole.mean(), .01)
            error = np.abs(v.fill(img, hole).reshape(-1, 3)-truth)
            # Most pixels are near-exact; the mean is carried by one-pixel shifts on texture edges (point splat).
            self.assertLess(np.median(error), 1.); self.assertLess(error.mean(), v.GATE['maxMAE'])
            self.assertLess(np.abs(v.no_depth_lookup(self.cell, v.view_dirs(yaw, pitch))-truth).mean(), 4.)

    def test_moved_camera_needs_depth(self):
        o = self.o + np.array([.3, .3, .05]); truth = v.trace(self.g, o, v.view_dirs(.3, 0.))[0]
        img, hole = v.reproject((o, .3, 0.), [self.cell], self.dirs)
        with_depth = np.abs(v.fill(img, hole).reshape(-1, 3)-truth).mean()
        without = np.abs(v.no_depth_lookup(self.cell, v.view_dirs(.3, 0.))-truth).mean()
        self.assertLess(with_depth, without)


if __name__ == '__main__': unittest.main()
