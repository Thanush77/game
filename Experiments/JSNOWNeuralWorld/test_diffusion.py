import hashlib
import tempfile
import unittest
from pathlib import Path

import numpy as np
import torch

from model import NeuralSession, WorldModel

torch.set_num_threads(2)


class DiffusionTests(unittest.TestCase):
    def setUp(self):
        import diffusion
        self.d = diffusion
        torch.manual_seed(5)
        g = torch.Generator().manual_seed(9)
        self.context = (torch.rand(2, 4, 3, 96, 160, generator=g)*2-1)
        self.action = torch.tensor([[.3, 0, .25, 0, 0, 0, .05], [0, -.3, 0, 0, 1, 0, .05]])
        self.identity = hashlib.sha256(b'unit-test-diffusion').hexdigest()

    def test_denoiser_shapes_finite_and_preconditioned(self):
        m = self.d.DiffusionWorldModel(width=8)
        x = torch.randn(2, 3, 96, 160)
        sigma = torch.tensor([.002, 5.])
        out = m.denoise(x, sigma, self.context, self.action, torch.zeros(2))
        self.assertEqual(tuple(out.shape), (2, 3, 96, 160))
        self.assertTrue(torch.isfinite(out).all())
        # EDM preconditioning: at tiny sigma the denoiser is almost the identity on its input.
        self.assertLess((out[0]-x[0]).abs().max().item(), .05)

    def test_training_loss_reaches_controls_and_decreases(self):
        m = self.d.DiffusionWorldModel(width=8)
        target = torch.roll(self.context[:, -1], 4, dims=3)
        opt = torch.optim.Adam(m.parameters(), 3e-3)
        g = torch.Generator().manual_seed(1)
        first = None
        for _ in range(25):
            opt.zero_grad()
            loss = m.loss(self.context, self.action, target, g)
            loss.backward(); opt.step()
            first = first if first is not None else loss.item()
        self.assertLess(loss.item(), first)
        a = self.action.clone().requires_grad_(True)
        m.loss(self.context, a, target, torch.Generator().manual_seed(2)).backward()
        self.assertGreater(a.grad[:, 2].abs().sum().item(), 0)

    def test_context_noise_is_bounded_and_off_at_inference(self):
        m = self.d.DiffusionWorldModel(width=8)
        self.assertEqual(m.inference_context_noise, 0.)
        g = torch.Generator().manual_seed(3)
        noisy, level = self.d.corrupt_context(self.context, g)
        self.assertTrue(((level >= 0) & (level <= self.d.MAX_CONTEXT_NOISE)).all())
        self.assertTrue((noisy.abs() <= 1).all())

    def test_sampling_is_deterministic_per_context_and_checkpointable(self):
        m = self.d.DiffusionWorldModel(width=8).eval()
        context = self.context[:1].numpy()
        action = np.array([.3, 0, .25, 0, 0, 0, .05], np.float32)
        a = NeuralSession(m, self.identity, context)
        b = NeuralSession(m, self.identity, context)
        first = [a.step(action) for _ in range(2)]
        np.testing.assert_array_equal(first[0], b.step(action))
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)/'state.npz'; a.save(p)
            c = NeuralSession.load(m, p, self.identity)
            for _ in range(2): np.testing.assert_array_equal(a.step(action), c.step(action))
            # Must not load into a different model family.
            with self.assertRaises(ValueError): NeuralSession.load(WorldModel(width=8), p, self.identity)

    def test_sampler_schedule(self):
        s = self.d.karras_sigmas(3)
        self.assertEqual(len(s), 4); self.assertEqual(float(s[-1]), 0.)
        self.assertAlmostEqual(float(s[0]), self.d.SIGMA_MAX, places=4)
        self.assertTrue(torch.all(s[:-1][1:] < s[:-1][:-1]))

    def test_weights_round_trip_as_numeric_arrays(self):
        from data import write_arrays, read_arrays
        m = self.d.DiffusionWorldModel(width=8)
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)/'w.npz'
            write_arrays(p, {k: v.detach().numpy() for k, v in m.state_dict().items()})
            spec = {k: (tuple(v.shape), np.float32) for k, v in m.state_dict().items()}
            arrays = read_arrays(p, spec, self.d.weights_limit(m))
            fresh = self.d.DiffusionWorldModel(width=8)
            fresh.load_state_dict({k: torch.from_numpy(v) for k, v in arrays.items()}, strict=True)


if __name__ == '__main__': unittest.main()
