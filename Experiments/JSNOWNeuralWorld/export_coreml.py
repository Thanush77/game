"""Export a world model's whole per-frame step to Core ML and measure its cost.

Developer-side packaging prep. One Core ML call produces one 160x96 frame: for diffusion it runs
all Euler sampling steps internally; for onestep it is the single generator pass. Inputs are the context frames, the control vector, and the initial
noise, which the host draws (the host owns the seeded noise, so restored sessions stay exact).

Receipt fields are about this Mac and the model's arithmetic only. Nothing here measures an
iPhone: per-frame MACs are the device-independent cost; latency on this Intel Mac is not a phone
number, and phone FPS or workload claims need the device run.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import time

import numpy as np
import torch
from torch import nn

from data import sha, read_arrays, WIDTH, HEIGHT, CONTEXT
from diffusion import DiffusionWorldModel, karras_sigmas, weights_limit
from onestep import OneStepWorldModel


class FrameSampler(nn.Module):
    """context [1,4,3,H,W] in [-1,1], action [1,7], noise [1,3,H,W] ~ N(0,1) -> next frame [1,3,H,W]."""
    def __init__(self, model):
        super().__init__()
        self.model = model
        self.register_buffer('sigmas', karras_sigmas(model.sampling_steps))

    def forward(self, context, action, noise):
        x = noise*self.sigmas[0]
        level = torch.zeros(1) + self.model.inference_context_noise
        for i in range(self.model.sampling_steps):
            s = self.sigmas[i].reshape(1)
            denoised = self.model.denoise(x, s, context, action, level)
            x = x + (x - denoised)/self.sigmas[i]*(self.sigmas[i+1] - self.sigmas[i])
        return x.clamp(-1, 1)


def count_macs(model, inputs):
    """Multiply-accumulates of conv and linear layers for one forward of `model`."""
    total = [0]
    def conv(m, i, o): total[0] += o.numel()*(m.in_channels//m.groups)*m.kernel_size[0]*m.kernel_size[1]
    def lin(m, i, o): total[0] += o.numel()*m.in_features
    hooks = [x.register_forward_hook(conv if isinstance(x, nn.Conv2d) else lin)
             for x in model.modules() if isinstance(x, (nn.Conv2d, nn.Linear))]
    with torch.no_grad(): model(*inputs)
    for h in hooks: h.remove()
    return total[0]


class OneStepFrame(nn.Module):
    """context, action, noise [1,1,H,W] ~ N(0,1) -> next frame (one generator pass)."""
    def __init__(self, model):
        super().__init__(); self.model = model

    def forward(self, context, action, noise):
        return self.model.generate(context, action, noise)


FAMILIES = {'diffusion': (DiffusionWorldModel, FrameSampler, 3), 'onestep': (OneStepWorldModel, OneStepFrame, 1)}


def load_model(width, weights, family='diffusion'):
    m = FAMILIES[family][0](width)
    if weights is not None:
        spec = {k: (tuple(v.shape), np.float32) for k, v in m.state_dict().items()}
        m.load_state_dict({k: torch.from_numpy(v) for k, v in read_arrays(weights, spec, weights_limit(m)).items()}, strict=True)
    return m.eval()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--weights', type=Path, help='world-weights.npz; omit for an untrained structure-only export')
    p.add_argument('--model', choices=sorted(FAMILIES), default='diffusion')
    p.add_argument('--width', type=int, default=64); p.add_argument('--repeats', type=int, default=10)
    a = p.parse_args()
    import coremltools as ct
    torch.set_num_threads(2); torch.manual_seed(0)
    a.out.mkdir(parents=True, exist_ok=True)
    _, wrapper, noise_channels = FAMILIES[a.model]
    model = load_model(a.width, a.weights, a.model); sampler = wrapper(model).eval()
    if a.weights is None:  # structure-only: zero-initialized output layers would make parity trivial
        with torch.no_grad():
            for q in model.parameters():
                if not q.any(): q.normal_(0, .02)
    g = torch.Generator().manual_seed(7)
    inputs = (torch.rand(1, CONTEXT, 3, HEIGHT, WIDTH, generator=g)*2-1,
              torch.tensor([[.3, 0, .25, 0, 0, 0, .05]]), torch.randn(1, noise_channels, HEIGHT, WIDTH, generator=g))
    with torch.no_grad():
        reference = sampler(*inputs).numpy()
        traced = torch.jit.trace(sampler, inputs)
    macs = count_macs(sampler, inputs)
    started = time.monotonic()
    ml = ct.convert(traced, convert_to='mlprogram', minimum_deployment_target=ct.target.iOS17,
                    compute_precision=ct.precision.FLOAT16,
                    inputs=[ct.TensorType('context', inputs[0].shape), ct.TensorType('action', inputs[1].shape),
                            ct.TensorType('noise', inputs[2].shape)],
                    outputs=[ct.TensorType('frame')])
    ml.short_description = f'JSNOW LibreQuake {a.model} world model, one frame per call (approximation; not GTA)'
    package = a.out/'JSNOWWorldSampler.mlpackage'
    if package.exists(): shutil.rmtree(package)
    ml.save(str(package))
    convert_seconds = time.monotonic()-started
    feed = {'context': inputs[0].numpy(), 'action': inputs[1].numpy(), 'noise': inputs[2].numpy()}
    results = {}
    for unit in ('CPU_ONLY', 'ALL'):
        loaded = ct.models.MLModel(str(package), compute_units=getattr(ct.ComputeUnit, unit))
        out = loaded.predict(feed)['frame']  # warm-up and parity sample
        times = []
        for _ in range(a.repeats):
            t = time.perf_counter(); loaded.predict(feed); times.append(time.perf_counter()-t)
        err = np.abs(out - reference)*127.5
        results[unit] = {'medianMilliseconds': 1000*float(np.median(times)), 'maxAbsErrorRGB': float(err.max()),
                         'meanAbsErrorRGB': float(err.mean())}
    with torch.no_grad():
        times = []
        for _ in range(a.repeats):
            t = time.perf_counter(); sampler(*inputs); times.append(time.perf_counter()-t)
    size = sum(f.stat().st_size for f in package.rglob('*') if f.is_file())
    receipt = {
        'kind': 'jsnow-coreml-export', 'createdUTC': datetime.now(timezone.utc).isoformat(),
        'title': 'LibreQuake', 'gtaData': False, 'phoneUsed': False, 'gameplayQualified': False,
        'weights': str(a.weights) if a.weights else None,
        'weightsSHA256': sha(a.weights) if a.weights else None,
        'structureOnly': a.weights is None, 'structureOnlyZeroLayersRandomized': a.weights is None, 'model': a.model, 'backend': model.backend, 'width': a.width,
        'networkPassesPerFrame': getattr(model, 'sampling_steps', 1),
        'parameters': sum(p.numel() for p in model.parameters()),
        'frame': [WIDTH, HEIGHT], 'macsPerFrame': macs, 'gigaMACsAt20Hz': macs*20/1e9,
        'packageBytes': size, 'precision': 'float16', 'deploymentTarget': 'iOS17',
        'convertSeconds': convert_seconds, 'coreMLOnThisMac': results,
        'torchFloat32MacCPUMedianMilliseconds': 1000*float(np.median(times)),
        'host': 'Intel Core i5-8210Y Mac (no Neural Engine); these timings are not iPhone measurements',
        'sourceSHA256': {q.name: sha(q) for q in Path(__file__).parent.glob('*.py')}}
    (a.out/'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps({k: receipt[k] for k in ('parameters', 'macsPerFrame', 'gigaMACsAt20Hz', 'packageBytes', 'coreMLOnThisMac',
                                               'torchFloat32MacCPUMedianMilliseconds')}, indent=1))


if __name__ == '__main__': main()
