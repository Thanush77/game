import hashlib
import tempfile
import unittest
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F

from model import NeuralSession, WorldModel
from diffusion import DiffusionWorldModel

torch.set_num_threads(2)


class OneStepTests(unittest.TestCase):
    def setUp(self):
        import onestep
        self.o = onestep
        torch.manual_seed(5)
        g = torch.Generator().manual_seed(9)
        self.context = torch.rand(2, 4, 3, 96, 160, generator=g)*2-1
        self.action = torch.tensor([[.3, 0, .25, 0, 0, 0, .05], [0, -.3, 0, 0, 1, 0, .05]])
        self.noise = torch.randn(2, 1, 96, 160, generator=g)
        self.identity = hashlib.sha256(b'unit-test-onestep').hexdigest()

    def test_untrained_model_is_exactly_repeat_last(self):
        m = self.o.OneStepWorldModel(16).eval()
        with torch.no_grad(): out = m.generate(self.context, self.action, self.noise)
        self.assertTrue(torch.equal(out, self.context[:, -1]))

    def test_cost_is_within_the_phone_budget_design(self):
        """The reason this family exists: one pass, under 1 GMAC per 160x96 frame at every width."""
        from export_coreml import count_macs, OneStepFrame
        for width in self.o.WIDTHS:
            macs = count_macs(OneStepFrame(self.o.OneStepWorldModel(width)), (self.context[:1], self.action[:1], self.noise[:1]))
            self.assertLess(macs, 1e9, width)

    def test_training_reduces_l1_and_uses_controls_and_noise(self):
        m = self.o.OneStepWorldModel(16)
        target = torch.roll(self.context[:, -1], 6, dims=3)
        opt = torch.optim.Adam(m.parameters(), 2e-3)
        first = None
        for _ in range(30):
            opt.zero_grad()
            loss = F.l1_loss(m.generate(self.context, self.action, self.noise), target)
            loss.backward(); opt.step(); first = first if first is not None else loss.item()
        self.assertLess(loss.item(), first)
        a = self.action.clone().requires_grad_(True); n = self.noise.clone().requires_grad_(True)
        m.generate(self.context, a, n).sum().backward()
        self.assertGreater(a.grad[:, 2].abs().sum().item(), 0)
        self.assertGreater(n.grad.abs().sum().item(), 0)

    def test_critic_scores_patches(self):
        d = self.o.PatchCritic()
        self.assertEqual(tuple(d(self.context, self.context[:, -1]).shape), (2, 1, 12, 20))

    def test_session_is_deterministic_and_checkpointable(self):
        m = self.o.OneStepWorldModel(16).eval()
        with torch.no_grad():
            for p in m.parameters(): p.add_(torch.randn_like(p)*.01)  # leave the repeat-last init
        context = self.context[:1].numpy()
        action = np.array([.3, 0, .25, 0, 0, 0, .05], np.float32)
        a = NeuralSession(m, self.identity, context); b = NeuralSession(m, self.identity, context)
        first = a.step(action)
        np.testing.assert_array_equal(first, b.step(action))
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)/'state.npz'; a.save(p)
            c = NeuralSession.load(m, p, self.identity)
            for _ in range(2): np.testing.assert_array_equal(a.step(action), c.step(action))
            with self.assertRaises(ValueError): NeuralSession.load(WorldModel(width=8), p, self.identity)
            with self.assertRaises(ValueError): NeuralSession.load(DiffusionWorldModel(width=8), p, self.identity)


if __name__ == '__main__': unittest.main()
