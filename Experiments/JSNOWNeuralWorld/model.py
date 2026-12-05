"""Original direct recurrent control baseline, not GameNGen's diffusion model."""
import json
import hashlib
import re

import numpy as np
import torch
from torch import nn

from data import WIDTH, HEIGHT, CONTEXT, DT, _inventory, read_arrays, write_arrays


def weights_identity(model):
    h = hashlib.sha256()
    for name, value in sorted(model.state_dict().items()):
        a = value.detach().cpu().contiguous().numpy()
        h.update(json.dumps([name, a.dtype.str, a.shape], separators=(',', ':')).encode())
        h.update(a.tobytes())
    return h.hexdigest()


class WorldModel(nn.Module):
    backend = 'cpu-float32-direct-v1'

    def __init__(self, width=64):
        super().__init__()
        if width not in (8, 32, 64): raise ValueError('Unsupported bounded model width')
        self.width = width
        self.encoder = nn.Sequential(nn.Conv2d(12, 24, 4, 2, 1), nn.SiLU(),
            nn.Conv2d(24, 32, 4, 2, 1), nn.SiLU(), nn.Conv2d(32, width, 4, 2, 1), nn.SiLU())
        self.action = nn.Linear(7, 16)
        self.gates = nn.Conv2d(2*width+16, 2*width, 3, padding=1)
        self.candidate = nn.Conv2d(2*width+16, width, 3, padding=1)
        self.decoder = nn.Sequential(nn.ConvTranspose2d(width, 32, 4, 2, 1), nn.SiLU(),
            nn.ConvTranspose2d(32, 16, 4, 2, 1), nn.SiLU(), nn.ConvTranspose2d(16, 3, 4, 2, 1), nn.Tanh())

    def initial_hidden(self, batch):
        return torch.zeros(batch, self.width, HEIGHT//8, WIDTH//8)

    def forward(self, context, action, hidden):
        batch = context.shape[0]
        encoded = self.encoder(context.reshape(batch, 12, HEIGHT, WIDTH))
        a = self.action(action).reshape(batch, 16, 1, 1).expand(-1, -1, HEIGHT//8, WIDTH//8)
        z, r = torch.sigmoid(self.gates(torch.cat([encoded, hidden, a], 1))).chunk(2, 1)
        update = torch.tanh(self.candidate(torch.cat([encoded, r*hidden, a], 1)))
        new_hidden = (1-z)*hidden + z*update
        prediction = (context[:, -1] + self.decoder(new_hidden)).clamp(-1, 1)
        return prediction, new_hidden


class WarpWorldModel(WorldModel):
    """Action-conditioned warp of the last frame plus a small colour correction.

    The recurrent core matches WorldModel. Instead of painting every pixel, the head predicts a
    smooth low-resolution displacement field (bilinearly upsampled, so no checkerboard) used to
    resample the last frame, and an upsample+conv colour residual for disocclusions. Final layers
    start at zero, so the untrained model reproduces repeat-last exactly."""
    backend = 'cpu-float32-warp-v1'
    MAX_SHIFT = 0.5   # normalized image coordinates (width spans 2.0), i.e. up to 40 px at 160 px

    def __init__(self, width=64):
        super().__init__(width)
        del self.decoder
        self.flow = nn.Sequential(nn.Conv2d(width, 32, 3, padding=1), nn.SiLU(), nn.Conv2d(32, 2, 3, padding=1))
        up = lambda: nn.Upsample(scale_factor=2, mode='bilinear', align_corners=False)
        self.color = nn.Sequential(up(), nn.Conv2d(width, 32, 3, padding=1), nn.SiLU(),
            up(), nn.Conv2d(32, 16, 3, padding=1), nn.SiLU(), up(), nn.Conv2d(16, 3, 3, padding=1))
        for last in (self.flow[-1], self.color[-1]):
            nn.init.zeros_(last.weight); nn.init.zeros_(last.bias)
        self.register_buffer('base_grid', nn.functional.affine_grid(
            torch.tensor([[[1., 0, 0], [0, 1., 0]]]), (1, 3, HEIGHT, WIDTH), align_corners=False), persistent=False)

    def forward(self, context, action, hidden):
        batch = context.shape[0]
        encoded = self.encoder(context.reshape(batch, 12, HEIGHT, WIDTH))
        a = self.action(action).reshape(batch, 16, 1, 1).expand(-1, -1, HEIGHT//8, WIDTH//8)
        z, r = torch.sigmoid(self.gates(torch.cat([encoded, hidden, a], 1))).chunk(2, 1)
        update = torch.tanh(self.candidate(torch.cat([encoded, r*hidden, a], 1)))
        new_hidden = (1-z)*hidden + z*update
        flow = torch.tanh(self.flow(new_hidden))*self.MAX_SHIFT
        flow = nn.functional.interpolate(flow, size=(HEIGHT, WIDTH), mode='bilinear', align_corners=False)
        grid = self.base_grid.expand(batch, -1, -1, -1) + flow.permute(0, 2, 3, 1)
        warped = nn.functional.grid_sample(context[:, -1], grid, mode='bilinear',
                                           padding_mode='border', align_corners=False)
        return (warped + self.color(new_hidden)).clamp(-1, 1), new_hidden


from diffusion import DiffusionWorldModel  # noqa: E402  (no import cycle: diffusion imports data only)
from onestep import OneStepWorldModel  # noqa: E402  (imports data only)

MODELS = {'direct': WorldModel, 'warp': WarpWorldModel, 'diffusion': DiffusionWorldModel, 'onestep': OneStepWorldModel}


class NeuralSession:
    """No teacher/engine input after the four conditioning images."""
    def __init__(self, model, model_hash, context):
        if not re.fullmatch(r'[a-f0-9]{64}', model_hash): raise ValueError('Model identity')
        a = np.asarray(context)
        if (a.dtype != np.float32 or a.shape != (1, CONTEXT, 3, HEIGHT, WIDTH)
                or not np.isfinite(a).all() or np.any(np.abs(a) > 1)):
            raise ValueError('Neural context shape/type/range')
        self.model = model.eval(); self.model_hash = model_hash; self.tick = 0
        self.weights_hash = weights_identity(model)
        self.device = next(model.parameters()).device  # CPU on the Mac; CUDA when evaluated on a GPU
        self.context = torch.from_numpy(a.copy()).to(self.device); self.hidden = model.initial_hidden(1).to(self.device)

    def step(self, action):
        a = np.asarray(action)
        if (a.dtype != np.float32 or a.shape != (7,) or not np.isfinite(a).all()
                or np.any(np.abs(a[:4]) > 1) or not np.isin(a[4:6], [0, 1]).all()
                or abs(float(a[6])-DT) > 1e-8): raise ValueError('Control vector')
        with torch.inference_mode():
            predicted, hidden = self.model(self.context, torch.from_numpy(a[None]).to(self.device), self.hidden)
            if not torch.isfinite(predicted).all() or not torch.isfinite(hidden).all():
                raise ValueError('Nonfinite neural step')
            self.hidden = hidden
            self.context = torch.cat([self.context[:, 1:], predicted[:, None]], 1)
            self.tick += 1
            return ((predicted[0].permute(1, 2, 0).float().cpu().numpy()+1)*127.5).round().clip(0, 255).astype(np.uint8)

    def save(self, path):
        if (not re.fullmatch(r'[a-f0-9]{64}', self.model_hash) or type(self.tick) is not int
                or not 0 <= self.tick <= 10**9 or self.weights_hash != weights_identity(self.model)):
            raise ValueError('Invalid checkpoint identity/timestep')
        shapes = [(self.context, (1, CONTEXT, 3, HEIGHT, WIDTH)),
                  (self.hidden, (1, self.model.width, HEIGHT//8, WIDTH//8))]
        if any(not isinstance(a, torch.Tensor) or a.dtype != torch.float32 or tuple(a.shape) != shape
               for a, shape in shapes): raise ValueError('Invalid checkpoint tensor shape/type')
        arrays = {'context': self.context.cpu().numpy(), 'hidden': self.hidden.cpu().numpy()}
        if any(not np.isfinite(v).all() for v in arrays.values()): raise ValueError('Nonfinite checkpoint')
        if np.max(np.abs(arrays['context'])) > 1 or np.max(np.abs(arrays['hidden'])) > 1:
            raise ValueError('Checkpoint range')
        metadata = {'version': 1, 'backend': self.model.backend, 'modelSHA256': self.model_hash,
                    'width': self.model.width, 'tick': self.tick,
                    'rng': getattr(self.model, 'rng_scheme', 'deterministic-no-sampling'),
                    'weightsSHA256': self.weights_hash,
                    'worldLedgerImplemented': False}
        arrays['metadata'] = np.frombuffer(json.dumps(metadata, sort_keys=True).encode(), dtype=np.uint8)
        write_arrays(path, arrays)

    @classmethod
    def load(cls, model, path, expected_hash):
        info = _inventory(path, 4*1024*1024)
        meta_shape = info.get('metadata', ((), None))[0]
        if len(meta_shape) != 1 or not 1 <= meta_shape[0] <= 8192: raise ValueError('Checkpoint metadata bound')
        spec = {'context': ((1, CONTEXT, 3, HEIGHT, WIDTH), np.float32),
                'hidden': ((1, model.width, HEIGHT//8, WIDTH//8), np.float32),
                'metadata': (meta_shape, np.uint8)}
        a = read_arrays(path, spec, 4*1024*1024)
        try: meta = json.loads(a['metadata'].tobytes())
        except (ValueError, UnicodeError) as e: raise ValueError('Checkpoint metadata') from e
        if not isinstance(meta, dict): raise ValueError('Checkpoint metadata must be an object')
        if (meta.get('version') != 1 or meta.get('backend') != model.backend
                or meta.get('modelSHA256') != expected_hash or meta.get('width') != model.width
                or meta.get('weightsSHA256') != weights_identity(model)
                or meta.get('rng') != getattr(model, 'rng_scheme', 'deterministic-no-sampling') or meta.get('worldLedgerImplemented') is not False
                or type(meta.get('tick')) is not int or not 0 <= meta['tick'] <= 10**9
                or np.any(np.abs(a['hidden']) > 1)):
            raise ValueError('Incompatible neural checkpoint')
        result = cls(model, expected_hash, a['context'])
        result.hidden = torch.from_numpy(a['hidden']).to(result.device); result.tick = meta['tick']
        return result
