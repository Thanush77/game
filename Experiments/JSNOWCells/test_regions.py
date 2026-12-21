"""Tests for regions.py on a small made-up package (no game files needed).  python3 -m unittest test_regions"""
import json, os, struct, tempfile, unittest, zlib
from pathlib import Path

import regions


def deflate(b): c = zlib.compressobj(9, zlib.DEFLATED, -15); return c.compress(b) + c.flush()


def make_package(path, keys, grid=(128, 128, 32)):
    shared = os.urandom(300); blobs = [shared]; offset = len(shared); cells = []
    for i, k in enumerate(keys):
        c = deflate(bytes([i % 251]) * (500 + 37 * i)); d = deflate(os.urandom(64) * 8)
        cells.append({'k': list(k), 'c': [offset, len(c)], 'd': [offset + len(c), len(d)]}); blobs += [c, d]; offset += len(c) + len(d)
    header = {'format': 'jsnow-cells-1', 'level': 'test', 'face': 8, 'grid': list(grid), 'eye': [0, 0, 22.5], 'palette': [0, 300], 'cells': cells}
    hj = json.dumps(header, indent=None).encode()           # default separators: different from the splitter's own
    Path(path).write_bytes(b'JSNW' + struct.pack('<II', 1, len(hj)) + hj + b''.join(blobs))


class Regions(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp()); self.keys = [(x, y, z) for x in range(-6, 7) for y in range(-2, 3) for z in range(0, 2)]
        make_package(self.dir/'level.jsnw', self.keys)

    def test_split_and_join_give_back_the_exact_bytes(self):
        m = regions.split(self.dir/'level.jsnw', self.dir/'split', (4, 4, 2))
        self.assertEqual(sum(r['cells'] for r in m['regions'].values()), len(self.keys))
        ok, n = regions.join(self.dir/'split', self.dir/'back.jsnw')
        self.assertTrue(ok); self.assertEqual((self.dir/'back.jsnw').read_bytes(), (self.dir/'level.jsnw').read_bytes())

    def test_every_cell_lands_in_the_region_of_its_lattice_box(self):
        regions.split(self.dir/'level.jsnw', self.dir/'split', (4, 4, 2))
        _, header, _, _ = regions.load_split(self.dir/'split')
        for c in header['cells']:
            self.assertEqual(c['r'], '_'.join(str(k // s) for k, s in zip(c['k'], (4, 4, 2))))

    def test_damaged_region_is_refused(self):
        regions.split(self.dir/'level.jsnw', self.dir/'split', (4, 4, 2))
        f = next((self.dir/'split'/'regions').glob('*.jsnr')); b = bytearray(f.read_bytes()); b[-1] ^= 1; f.write_bytes(bytes(b))
        with self.assertRaises(SystemExit): regions.join(self.dir/'split', self.dir/'back.jsnw')

    def write_path(self, speed_steps):
        path = [{'origin': [x * 16.0, 0.0, 22.0], 'angles': [0, 0, 0]} for x in range(-80, 81, speed_steps)]
        (self.dir/'path.json').write_text(json.dumps({'viewRows': 152, 'pixelAspect': 1, 'eyeHeight': 22, 'poses': path[:1], 'path': path}))
        return self.dir/'path.json'

    def test_fast_link_and_big_cache_never_stall(self):
        regions.split(self.dir/'level.jsnw', self.dir/'split', (4, 4, 2))
        s = regions.simulate(self.dir/'split', self.write_path(2), budget_mb=1024, mbps=50, ahead_s=2, speed=320)
        self.assertEqual(s['stalledSteps'], 0); self.assertEqual(s['evicted'], 0)

    def test_slow_link_stalls_and_is_reported(self):
        regions.split(self.dir/'level.jsnw', self.dir/'split', (4, 4, 2))
        s = regions.simulate(self.dir/'split', self.write_path(2), budget_mb=1024, mbps=0.0005, ahead_s=2, speed=320)
        self.assertGreater(s['stalledSteps'], 0)

    def test_a_cache_smaller_than_the_view_keeps_working(self):
        # Regions in the current view are never evicted, so a too-small cache costs refetches, not a broken picture:
        # at most a step now and then waits for a region that was evicted just before the player reached it.
        regions.split(self.dir/'level.jsnw', self.dir/'split', (2, 2, 2))
        s = regions.simulate(self.dir/'split', self.write_path(1), budget_mb=0.001, mbps=50, ahead_s=0, speed=320)
        self.assertGreater(s['evicted'], 0); self.assertLess(s['stalledStepShare'], 0.05)


if __name__ == '__main__': unittest.main()
