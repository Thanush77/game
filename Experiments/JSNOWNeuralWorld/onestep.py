"""One-pass adversarial world model: the phone-budget candidate (original implementation).

Motivation (measured on our own diffusion export): the 3-step EDM UNet costs 38.7 GMAC per
160x96 frame, about 10x too heavy for the <=10% phone-workload target. Published single-pass
recipes put a playable world model near 1 GFLOP per frame (Ollin Boer Bohan, "World emulation via
DNN", 2025: ~5M params, ~1 GFLOP per 192x256 frame, L1 + adversarial loss, multi-scale noise).
This module follows that recipe family, not its code:

  * one network evaluation per frame, no denoising loop;
  * asymmetric UNet: cheap strided encoder, capacity at low resolution, a reduced full-resolution
    decoder block, so most arithmetic happens where pixels are few;
  * per-scale noise inputs (StyleGAN-like) so the generator can invent detail instead of averaging
    it into blur (the v4 failure mode);
  * L1 for content and an adversarial hinge loss for sharpness (see train_onestep.py).

The single noise input is full resolution and pooled to each scale. The host owns it, seeded from
the context bytes exactly like the diffusion model, so restored sessions continue identically.
LibreQuake pipeline model: not GTA, not phone-qualified.
"""
import hashlib

import torch
from torch import nn
from torch.nn import functional as F

from data import WIDTH, HEIGHT, CONTEXT

WIDTHS = {16: (16, 32, 64, 96), 24: (24, 48, 96, 128), 32: (32, 64, 128, 192)}


def _gn(c):
    return nn.GroupNorm(min(8, c//8) or 1, c)


class Res(nn.Module):
    def __init__(self, c, cond):
        super().__init__()
        self.c1 = nn.Conv2d(c, c, 3, padding=1); self.n = _gn(c); self.c2 = nn.Conv2d(c, c, 3, padding=1)
        self.film = nn.Linear(cond, 2*c)

    def forward(self, x, e):
        scale, shift = self.film(e)[:, :, None, None].chunk(2, 1)
        return x + self.c2(F.silu(self.n(self.c1(F.silu(x)))*(1+scale) + shift))


class Up(nn.Module):
    """Upsample, join the encoder skip and one noise channel, then two convolutions."""
    def __init__(self, cin, skip, cout):
        super().__init__()
        self.c1 = nn.Conv2d(cin + skip + 1, cout, 3, padding=1); self.n = _gn(cout)
        self.c2 = nn.Conv2d(cout, cout, 3, padding=1)
        self.noise_gain = nn.Parameter(torch.full((1, 1, 1, 1), .1))

    def forward(self, x, skip, noise):
        x = F.interpolate(x, size=skip.shape[-2:], mode='nearest')
        h = F.silu(self.n(self.c1(torch.cat([x, skip, noise*self.noise_gain], 1))))
        return F.silu(self.c2(h))


class OneStepWorldModel(nn.Module):
    """`width` picks a channel set; `self.width` is the unused recurrent-state channel count the shared
    NeuralSession checkpoint format expects (memory lives in the context frames)."""
    backend = 'float32-onestep-adversarial-v1'
    rng_scheme = 'context-sha256-seeded-noise'

    def __init__(self, width=24):
        super().__init__()
        if width not in WIDTHS: raise ValueError('Unsupported bounded model width')
        self.base, self.width = width, 1
        c0, c1, c2, c3 = WIDTHS[width]; e = 4*c3
        self.action = nn.Sequential(nn.Linear(7, 64), nn.SiLU(), nn.Linear(64, e), nn.SiLU())
        self.e0 = nn.Conv2d(3*CONTEXT, c0, 4, 2, 1)          # 48x80
        self.e1 = nn.Conv2d(c0, c1, 4, 2, 1)                  # 24x40
        self.e2 = nn.Conv2d(c1, c2, 4, 2, 1)                  # 12x20
        self.e3 = nn.Conv2d(c2, c3, 4, 2, 1)                  # 6x10
        self.mid = nn.ModuleList([Res(c3, e) for _ in range(3)])
        self.skip2 = Res(c2, e)
        self.u2 = Up(c3, c2, c2); self.u1 = Up(c2, c1, c1); self.u0 = Up(c1, c0, c0)
        full = max(8, c0//2)                                  # reduced full-resolution block
        self.f1 = nn.Conv2d(c0 + 3 + 1, full, 3, padding=1); self.f2 = nn.Conv2d(full, 3, 3, padding=1)
        self.full_noise_gain = nn.Parameter(torch.full((1, 1, 1, 1), .1))
        nn.init.zeros_(self.f2.weight); nn.init.zeros_(self.f2.bias)  # untrained model = repeat-last

    def initial_hidden(self, batch):
        return torch.zeros(batch, self.width, HEIGHT//8, WIDTH//8)

    def generate(self, context, action, noise):
        """context [B,4,3,H,W] in [-1,1]; action [B,7]; noise [B,1,H,W] ~ N(0,1) -> frame [B,3,H,W]."""
        b = context.shape[0]; last = context[:, -1]
        e = self.action(action)
        s0 = F.silu(self.e0(context.reshape(b, 3*CONTEXT, HEIGHT, WIDTH)))
        s1 = F.silu(self.e1(s0)); s2 = F.silu(self.e2(s1)); h = F.silu(self.e3(s2))
        for block in self.mid: h = block(h, e)
        s2 = self.skip2(s2, e)
        n = lambda k: F.avg_pool2d(noise, k)*k               # pooled noise, unit variance per scale
        h = self.u2(h, s2, n(8)); h = self.u1(h, s1, n(4)); h = self.u0(h, s0, n(2))
        h = F.interpolate(h, size=(HEIGHT, WIDTH), mode='nearest')
        h = F.silu(self.f1(torch.cat([h, last, noise*self.full_noise_gain], 1)))
        return (last + self.f2(h)).clamp(-1, 1)

    def forward(self, context, action, hidden):
        """NeuralSession interface: one frame, noise seeded by the context's bytes."""
        digest = hashlib.sha256(context.detach().float().cpu().contiguous().numpy().tobytes()).digest()
        g = torch.Generator(device=context.device)
        g.manual_seed(int.from_bytes(digest[:8], 'little') & (2**63-1))
        noise = torch.randn((context.shape[0], 1, HEIGHT, WIDTH), generator=g, device=context.device)
        return self.generate(context, action, noise), hidden


class PatchCritic(nn.Module):
    """Conditional patch discriminator: judges (two previous frames, candidate next frame)."""
    def __init__(self, c=32):
        super().__init__()
        sn = nn.utils.spectral_norm
        self.net = nn.Sequential(
            sn(nn.Conv2d(9, c, 4, 2, 1)), nn.LeakyReLU(.2),
            sn(nn.Conv2d(c, 2*c, 4, 2, 1)), nn.LeakyReLU(.2),
            sn(nn.Conv2d(2*c, 4*c, 4, 2, 1)), nn.LeakyReLU(.2),
            sn(nn.Conv2d(4*c, 1, 3, padding=1)))

    def forward(self, context, frame):
        return self.net(torch.cat([context[:, -2], context[:, -1], frame], 1))


def weights_limit(model):
    return sum(p.numel() for p in model.state_dict().values())*4 + 4*1024*1024
