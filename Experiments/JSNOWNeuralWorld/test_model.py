import hashlib
import tempfile
import unittest
from pathlib import Path
import numpy as np
import torch

try:
    from model import WorldModel, NeuralSession
except ImportError:
    WorldModel = NeuralSession = None

torch.set_num_threads(2)


class ModelTests(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(42)
        self.action = np.array([0, 0, .2, 0, 0, 0, .05], np.float32)
        self.context = np.zeros((1, 4, 3, 96, 160), np.float32)
        self.identity = hashlib.sha256(b'unit-test-model').hexdigest()

    def test_finite_prediction_and_nonzero_control_gradient(self):
        self.assertIsNotNone(WorldModel, 'world predictor is not implemented')
        m = WorldModel(width=8)
        x = torch.from_numpy(self.context); a = torch.tensor(self.action[None], requires_grad=True)
        y, h = m(x, a, m.initial_hidden(1))
        self.assertEqual(tuple(y.shape), (1, 3, 96, 160))
        self.assertTrue(torch.isfinite(y).all())
        y.square().mean().backward()
        self.assertGreater(a.grad[0, 2].abs().item(), 0)
        self.assertEqual(tuple(h.shape), (1, 8, 12, 20))

    def test_saved_autonomous_continuation_matches(self):
        self.assertIsNotNone(NeuralSession, 'neural session is not implemented')
        m = WorldModel(width=8).eval()
        a = NeuralSession(m, self.identity, self.context)
        for _ in range(3): a.step(self.action)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'state.npz'; a.save(p)
            b = NeuralSession.load(m, p, self.identity)
            for _ in range(5): np.testing.assert_array_equal(a.step(self.action), b.step(self.action))
            self.assertEqual(a.tick, b.tick)
            with self.assertRaises(ValueError): NeuralSession.load(m, p, '0'*64)
            before = p.read_bytes(); a.context = a.context.clone()
            a.context[0, 0, 0, 0, 0] = float('nan')
            with self.assertRaises(ValueError): a.save(p)
            self.assertEqual(p.read_bytes(), before)
            p.write_bytes(b'corrupt')
            with self.assertRaises(ValueError): NeuralSession.load(m, p, self.identity)

    def test_reject_invalid_controls_and_context(self):
        self.assertIsNotNone(NeuralSession, 'neural session is not implemented')
        m = WorldModel(width=8)
        a = NeuralSession(m, self.identity, self.context)
        for value in [float('nan'), 1.01]:
            control = self.action.copy(); control[0] = value
            with self.assertRaises(ValueError): a.step(control)
        with self.assertRaises(ValueError): a.step(self.action[:-1])
        with self.assertRaises(ValueError): NeuralSession(m, self.identity, self.context[:, :3])
        self.assertEqual(a.tick, 0)

    def test_different_live_weights_cannot_load_same_identity(self):
        self.assertIsNotNone(NeuralSession, 'neural session is not implemented')
        m = WorldModel(width=8)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'state.npz'; NeuralSession(m, self.identity, self.context).save(p)
            other = WorldModel(width=8)
            with self.assertRaises(ValueError): NeuralSession.load(other, p, self.identity)

    def test_invalid_state_never_replaces_valid_save(self):
        self.assertIsNotNone(NeuralSession, 'neural session is not implemented')
        m = WorldModel(width=8)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'state.npz'; NeuralSession(m, self.identity, self.context).save(p)
            original = p.read_bytes()
            for field, value in [('context', torch.zeros(1, 3, 3, 96, 160)),
                                 ('hidden', torch.zeros(1, 8, 12, 20, dtype=torch.float64)),
                                 ('tick', -1), ('model_hash', 'bad')]:
                a = NeuralSession(m, self.identity, self.context); setattr(a, field, value)
                with self.subTest(field=field):
                    with self.assertRaises(ValueError): a.save(p)
                    self.assertEqual(p.read_bytes(), original)



class WarpModelTests(unittest.TestCase):
    def setUp(self):
        import model
        self.Warp = getattr(model, 'WarpWorldModel', None)
        self.assertIsNotNone(self.Warp, 'warp predictor is not implemented')
        torch.manual_seed(7)
        g = torch.Generator().manual_seed(3)
        self.context = (torch.rand(1, 4, 3, 96, 160, generator=g)*2-1).numpy()
        self.action = np.array([.3, -.3, .25, 0, 0, 0, .05], np.float32)
        self.identity = hashlib.sha256(b'unit-test-warp').hexdigest()

    def test_initial_model_reproduces_repeat_last_exactly(self):
        m = self.Warp(width=8).eval()
        y, h = m(torch.from_numpy(self.context), torch.from_numpy(self.action[None]), m.initial_hidden(1))
        self.assertEqual(tuple(y.shape), (1, 3, 96, 160)); self.assertEqual(tuple(h.shape), (1, 8, 12, 20))
        # Float grid rounding only (measured max 2e-5; one 8-bit level is 7.8e-3).
        np.testing.assert_allclose(y.detach().numpy(), self.context[:, -1], atol=1e-4)

    def test_controls_reach_the_prediction_after_training_signal(self):
        m = self.Warp(width=8)
        x = torch.from_numpy(self.context); target = torch.roll(x[:, -1], 3, dims=3)
        opt = torch.optim.SGD(m.parameters(), lr=.5)
        for _ in range(2):
            opt.zero_grad(); y, _ = m(x, torch.from_numpy(self.action[None]), m.initial_hidden(1))
            (y-target).abs().mean().backward(); opt.step()
        a = torch.tensor(self.action[None], requires_grad=True)
        y, _ = m(x, a, m.initial_hidden(1))
        self.assertTrue(torch.isfinite(y).all())
        y.square().mean().backward()
        self.assertGreater(a.grad[0, 2].abs().item(), 0)

    def test_checkpoint_round_trip_and_backend_identity(self):
        m = self.Warp(width=8).eval()
        for p_ in m.parameters(): p_.data.add_(torch.randn_like(p_)*1e-3)
        a = NeuralSession(m, self.identity, self.context)
        for _ in range(3): a.step(self.action)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'state.npz'; a.save(p)
            b = NeuralSession.load(m, p, self.identity)
            for _ in range(4): np.testing.assert_array_equal(a.step(self.action), b.step(self.action))
            # A warp checkpoint must not load into the direct baseline, even with matching shapes.
            with self.assertRaises(ValueError): NeuralSession.load(WorldModel(width=8), p, self.identity)


if __name__ == '__main__': unittest.main()
