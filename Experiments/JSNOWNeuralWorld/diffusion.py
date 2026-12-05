"""Compact action-conditioned diffusion world model (original implementation).

Follows the published recipe family (GameNGen, DIAMOND): an EDM-preconditioned denoiser
predicts the next frame from four context frames and the current control, with the
history corrupted by noise during training so autoregressive drift can be corrected.
Sampling uses a few deterministic Euler steps. The initial noise is seeded from a hash
of the context, so a restored session continues identically without extra state.

This is a LibreQuake pipeline model. It is not GTA, not RTX-5090 output, and not
phone-qualified.
"""
import hashlib
import math

import torch
from torch import nn
from torch.nn import functional as F

from data import WIDTH, HEIGHT, CONTEXT

SIGMA_DATA = .5
SIGMA_MIN, SIGMA_MAX, RHO = 2e-3, 5., 7.
P_MEAN, P_STD = -.4, 1.2
MAX_CONTEXT_NOISE = .7


def karras_sigmas(steps):
    ramp = torch.linspace(0, 1, steps)
    lo, hi = SIGMA_MIN**(1/RHO), SIGMA_MAX**(1/RHO)
    return torch.cat([(hi + ramp*(lo-hi))**RHO, torch.zeros(1)])


def sinusoidal(x, dim):
    half = dim//2
    freqs = torch.exp(torch.linspace(0, math.log(1000.), half, device=x.device))
    angles = x.float()[:, None]*freqs[None]
    return torch.cat([angles.sin(), angles.cos()], 1)


def corrupt_context(context, generator):
    """GameNGen-style history corruption; returns the corrupted context and its noise level."""
    batch = context.shape[0]
    level = torch.rand(batch, generator=generator, device=context.device)*MAX_CONTEXT_NOISE
    noise = torch.randn(context.shape, generator=generator, device=context.device)
    return (context + level.view(batch, 1, 1, 1, 1)*noise).clamp(-1, 1), level


def _groups(channels):
    return 1 if channels < 16 else min(8, channels//16)


class Block(nn.Module):
    def __init__(self, cin, cout, cond):
        super().__init__()
        self.n1 = nn.GroupNorm(_groups(cin), cin); self.c1 = nn.Conv2d(cin, cout, 3, padding=1)
        self.n2 = nn.GroupNorm(_groups(cout), cout, affine=False); self.film = nn.Linear(cond, 2*cout)
        self.c2 = nn.Conv2d(cout, cout, 3, padding=1)
        self.skip = nn.Conv2d(cin, cout, 1) if cin != cout else nn.Identity()

    def forward(self, x, e):
        h = self.c1(F.silu(self.n1(x)))
        scale, shift = self.film(e)[:, :, None, None].chunk(2, 1)
        return self.skip(x) + self.c2(F.silu(self.n2(h)*(1+scale) + shift))


class DiffusionWorldModel(nn.Module):
    """width = base UNet channels. `self.width` is the (unused) recurrent-state channel count the
    shared NeuralSession checkpoint format expects; diffusion keeps its memory in the context frames."""
    backend = 'float32-edm-euler-v1'
    rng_scheme = 'context-sha256-seeded-euler'

    def __init__(self, width=64, sampling_steps=3):
        super().__init__()
        if width not in (8, 32, 64, 96): raise ValueError('Unsupported bounded model width')
        if not 1 <= sampling_steps <= 16: raise ValueError('Sampling steps')
        self.base, self.width, self.sampling_steps = width, 1, sampling_steps
        self.inference_context_noise = 0.
        c, e = width, 4*width
        self.embed = nn.Sequential(nn.Linear(2*c + 2*c + 32, e), nn.SiLU(), nn.Linear(e, e))
        self.action = nn.Sequential(nn.Linear(7, 32), nn.SiLU(), nn.Linear(32, 32))
        self.inp = nn.Conv2d(3 + 3*CONTEXT, c, 3, padding=1)
        self.d0 = nn.ModuleList([Block(c, c, e), Block(c, c, e)])
        self.down0 = nn.Conv2d(c, c, 3, 2, 1)
        self.d1 = nn.ModuleList([Block(c, 2*c, e), Block(2*c, 2*c, e)])
        self.down1 = nn.Conv2d(2*c, 2*c, 3, 2, 1)
        self.mid = nn.ModuleList([Block(2*c, 2*c, e), Block(2*c, 2*c, e)])
        self.up1 = nn.Conv2d(2*c, 2*c, 3, padding=1)
        self.u1 = nn.ModuleList([Block(4*c, 2*c, e), Block(2*c, 2*c, e)])
        self.up0 = nn.Conv2d(2*c, c, 3, padding=1)
        self.u0 = nn.ModuleList([Block(2*c, c, e), Block(c, c, e)])
        self.out = nn.Sequential(nn.GroupNorm(_groups(c), c), nn.SiLU(), nn.Conv2d(c, 3, 3, padding=1))
        nn.init.zeros_(self.out[-1].weight); nn.init.zeros_(self.out[-1].bias)

    def initial_hidden(self, batch):
        return torch.zeros(batch, self.width, HEIGHT//8, WIDTH//8)

    def network(self, x, c_noise, context, action, level):
        batch = x.shape[0]
        e = self.embed(torch.cat([sinusoidal(c_noise, 2*self.base), sinusoidal(level*10, 2*self.base),
                                  self.action(action)], 1))
        h = self.inp(torch.cat([x, context.reshape(batch, 3*CONTEXT, HEIGHT, WIDTH)], 1))
        for b in self.d0: h = b(h, e)
        s0 = h; h = self.down0(h)
        for b in self.d1: h = b(h, e)
        s1 = h; h = self.down1(h)
        for b in self.mid: h = b(h, e)
        h = self.up1(F.interpolate(h, scale_factor=2, mode='nearest'))
        h = torch.cat([h, s1], 1)
        for b in self.u1: h = b(h, e)
        h = self.up0(F.interpolate(h, scale_factor=2, mode='nearest'))
        h = torch.cat([h, s0], 1)
        for b in self.u0: h = b(h, e)
        return self.out(h)

    @staticmethod
    def _scalings(sigma):
        s = sigma.view(-1, 1, 1, 1)
        total = s**2 + SIGMA_DATA**2
        return SIGMA_DATA**2/total, s*SIGMA_DATA/total.sqrt(), 1/total.sqrt()

    def denoise(self, x, sigma, context, action, level):
        c_skip, c_out, c_in = self._scalings(sigma)
        return c_skip*x + c_out*self.network(c_in*x, sigma.log()/4, context, action, level)

    def loss(self, context, action, target, generator):
        batch = target.shape[0]
        sigma = (P_MEAN + P_STD*torch.randn(batch, generator=generator, device=target.device)).exp()
        noisy = target + sigma.view(-1, 1, 1, 1)*torch.randn(target.shape, generator=generator, device=target.device)
        context, level = corrupt_context(context, generator)
        c_skip, c_out, c_in = self._scalings(sigma)
        predicted = self.network(c_in*noisy, sigma.log()/4, context, action, level)
        return F.mse_loss(predicted.float(), ((target - c_skip*noisy)/c_out).float())

    @torch.no_grad()
    def sample(self, context, action, generator):
        batch = context.shape[0]
        sigmas = karras_sigmas(self.sampling_steps).to(context.device)
        x = torch.randn((batch, 3, HEIGHT, WIDTH), generator=generator, device=context.device)*sigmas[0]
        level = torch.full((batch,), self.inference_context_noise, device=context.device)
        for i in range(self.sampling_steps):
            denoised = self.denoise(x, sigmas[i].expand(batch), context, action, level)
            x = x + (x - denoised)/sigmas[i]*(sigmas[i+1] - sigmas[i])
        return x.clamp(-1, 1)

    def forward(self, context, action, hidden):
        """NeuralSession interface: one generated frame; noise seeded by the context's bytes."""
        digest = hashlib.sha256(context.detach().float().cpu().contiguous().numpy().tobytes()).digest()
        generator = torch.Generator(device=context.device)
        generator.manual_seed(int.from_bytes(digest[:8], 'little') & (2**63-1))
        return self.sample(context, action, generator), hidden


def weights_limit(model):
    return sum(p.numel() for p in model.state_dict().values())*4 + 4*1024*1024
