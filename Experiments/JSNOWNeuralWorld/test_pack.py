import argparse, tempfile, unittest
from pathlib import Path

import numpy as np

import godseye as g
import pack

CONTENT = Path(__file__).resolve().parents[2]/'ThirdParty/downloads/jsnow-phase0-tyrquake/librequake-full-v0.09-beta/full/id1'


@unittest.skipUnless((CONTENT/'pak0.pak').exists(), 'LibreQuake archives not present')
class PackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory(); out = Path(cls.dir.name)
        pack.build(argparse.Namespace(content=CONTENT, level='start', out=out, face=256, grid=[128, 128, 32], workers=1, limit=6, supersample=1))
        cls.pack = pack.Pack(out/'start.jsnw'); cls.level = pack.open_level(CONTENT, 'start')

    @classmethod
    def tearDownClass(cls): cls.dir.cleanup()

    def test_package_holds_cells_shape_and_free_space(self):
        p = self.pack; self.assertEqual(len(p.cells), 6); self.assertGreater(len(p.tris), 1000)
        pos, col, inv = p.cell(next(iter(p.cells))); self.assertEqual(col.shape, (6, 256, 256)); self.assertEqual(inv.shape, (6, 256, 256))
        self.assertTrue(p.is_open(pos)); self.assertFalse(p.is_open(pos + [0, 0, 1e5])); self.assertGreater((inv > 0).mean(), .99)

    def test_lattice_follows_teleporter_exits_named_in_the_level(self):
        exits = pack.teleport_exits(self.level); self.assertGreaterEqual(len(exits), 1)
        keys = np.array(pack.reachable_lattice(self.level, np.array(self.pack.h['eye']), [128, 128, 32]))*[128, 128, 32]
        for e in exits: self.assertLess(np.linalg.norm(keys - e, axis=1).min(), 200)

    def test_package_view_matches_the_direct_render_near_a_cell(self):
        """The phone shader's numpy model against God's Eye's direct render: same picture, almost no pixel left without a cell."""
        key = next(iter(self.pack.cells)); eye = np.array(key)*self.pack.grid + [9., -7., 3.]
        for yaw in (.4, 2.6):
            cam = g.Camera(eye, yaw, 0., g.SRC_W, g.SRC_H, 160, 160, 159.5, 99.5)
            stored, unseen = self.pack.view(cam); direct, _ = g.render(self.level, cam)
            self.assertLess(unseen, .01); self.assertLess(np.abs(g.shrink(stored)-g.shrink(direct)).mean(), pack.GATE['maxMAE'])

    def test_supersampled_cell_has_the_same_stored_format(self):
        pack.TRUE, pack.SS = self.level, 2; key = next(iter(self.pack.cells))
        try: _, c, d = pack.render_cell((key, np.array(key)*self.pack.grid, 32))
        finally: pack.SS = 1
        self.assertEqual(len(pack.inflate(c)), 6*32*32); self.assertEqual(len(pack.inflate(d)), 6*32*32*2)


if __name__ == '__main__': unittest.main()
