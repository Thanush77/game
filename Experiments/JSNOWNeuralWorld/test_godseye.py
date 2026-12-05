import unittest
from pathlib import Path

import numpy as np

import godseye as g

CONTENT = Path(__file__).resolve().parents[2]/'ThirdParty/downloads/jsnow-phase0-tyrquake/librequake-full-v0.09-beta/full/id1'


@unittest.skipUnless((CONTENT/'pak0.pak').exists(), 'LibreQuake archives not present')
class GodsEyeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pak = g.Pak(CONTENT/'pak0.pak')
        palette = np.frombuffer(cls.pak.read('gfx/palette.lmp'), np.uint8).reshape(256, 3)
        colormap = np.frombuffer(cls.pak.read('gfx/colormap.lmp'), np.uint8)[:16384].reshape(64, 256)
        cls.level = g.Level(cls.pak.read('maps/start.bsp'), palette, colormap)
        start = next(e for e in cls.level.entities if e.get('classname') == 'info_player_start')
        cls.eye = np.array([float(x) for x in start['origin'].split()]) + [0, 0, g.EYE]

    def test_archive_and_free_space_are_read_without_the_engine(self):
        self.assertIn('maps/start.bsp', self.pak.files)
        self.assertTrue(self.level.empty(self.eye)); self.assertFalse(self.level.empty(np.array([1e5, 1e5, 1e5])))

    def test_entities_the_game_does_not_spawn_are_not_drawn(self):
        walls = [e for e in self.level.entities if e.get('classname') in ('func_wall', 'func_illusionary')]
        hidden = {int(e['model'][1:]) for e in walls if int(e.get('spawnflags', 0)) & 512}
        shown = {int(e['model'][1:]) for e in walls if not int(e.get('spawnflags', 0)) & 512}
        self.assertTrue(hidden); self.assertTrue(shown)
        self.assertFalse(hidden & set(self.level.drawn_models)); self.assertTrue(shown <= set(self.level.drawn_models))

    def test_view_from_the_player_start_is_closed_and_lit(self):
        img, z = g.render(self.level, g.Camera(self.eye, 0., 0., 160, 100, 80, 80, 79.5, 49.5))
        self.assertGreater(np.isfinite(z).mean(), .99); self.assertGreater(img.mean(), 5)

    def test_four_stored_lattice_cells_reproduce_the_direct_view(self):
        # Same pipeline as the measured run: 320x200 view, then the capture's own 2x bilinear reduction. Point splats pick
        # single texels, so full-resolution pixels differ by texture noise; the reduced image is what is compared and gated.
        cam = g.Camera(self.eye, .7, 0., g.SRC_W, g.SRC_H, 160, 160, 159.5, 99.5); direct, _ = g.render(self.level, cam)
        chosen = g.choose_cells(self.level, cam.o); self.assertEqual(len(chosen), 4)     # the measured configuration: 4 lattice cells
        cells = [g.build_cell(self.level, np.array(q), 256) for q in chosen]
        stored, holes = g.splat(cam, np.concatenate([c[0] for c in cells]), np.concatenate([c[1] for c in cells]))
        self.assertLess(holes, .01); self.assertLess(np.abs(g.shrink(stored)-g.shrink(direct)).mean(), 6.)


if __name__ == '__main__': unittest.main()
