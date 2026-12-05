import hashlib
import tempfile
import unittest
from pathlib import Path

import numpy as np

try:
    from data import validate_episode, load_episode, read_arrays, write_arrays
except ImportError:
    validate_episode = load_episode = read_arrays = write_arrays = None


class EpisodeTests(unittest.TestCase):
    def setUp(self):
        self.frames = np.zeros((9, 96, 160, 3), dtype=np.uint8)
        self.actions = np.zeros((8, 7), dtype=np.float32)
        self.actions[:, 6] = 0.05

    def test_valid_transitions(self):
        self.assertIsNotNone(validate_episode, 'trajectory contract is not implemented')
        validate_episode(self.frames, self.actions)

    def test_bad_shapes_types_and_values_reject(self):
        self.assertIsNotNone(validate_episode, 'trajectory contract is not implemented')
        bad = [(self.frames[:-1], self.actions), (self.frames.astype(float), self.actions),
               (self.frames, self.actions[:, :6]), (self.frames[:, :80], self.actions),
               (self.frames, self.actions.astype(np.float64))]
        for value in [float('nan'), float('inf'), 1.01]:
            a = self.actions.copy(); a[0, 0] = value; bad.append((self.frames, a))
        for dt in [0.0, -0.05, 0.1]:
            a = self.actions.copy(); a[0, 6] = dt; bad.append((self.frames, a))
        a = self.actions.copy(); a[0, 4] = 0.5; bad.append((self.frames, a))
        for frames, actions in bad:
            with self.subTest(shape=frames.shape, action=actions[0].tolist()):
                with self.assertRaises(ValueError): validate_episode(frames, actions)

    def test_integrity_binding_and_object_array_rejection(self):
        self.assertIsNotNone(load_episode, 'trajectory loader is not implemented')
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'episode.npz'
            write_arrays(p, {'frames': self.frames, 'actions': self.actions})
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
            f, a = load_episode(p, digest)
            np.testing.assert_array_equal(f, self.frames)
            np.testing.assert_array_equal(a, self.actions)
            with self.assertRaises(ValueError): load_episode(p, '0'*64)
            np.savez(p, frames=np.array([{'bad': 'pickle'}], dtype=object), actions=self.actions)
            with self.assertRaises(ValueError): read_arrays(p, {'frames': ((1,), np.dtype(object))}, 1024)

    def test_array_size_bounds_and_names(self):
        self.assertIsNotNone(read_arrays, 'bounded array loader is not implemented')
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'a.npz'
            np.savez(p, value=np.zeros((32,), np.float32))
            with self.assertRaises(ValueError): read_arrays(p, {'value': ((32,), np.dtype('float32'))}, 64)
            with self.assertRaises(ValueError): read_arrays(p, {'other': ((32,), np.dtype('float32'))}, 1024)
            with self.assertRaises(ValueError): read_arrays(p, {'value': ((16,), np.dtype('float32'))}, 1024)


if __name__ == '__main__': unittest.main()
