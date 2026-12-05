"""Train the diffusion world model on a GPU (Colab/Kaggle) or CPU, resumably.

Developer-side, one-time per supported title; end users never run this. Inputs are the verified
LibreQuake dataset directory (manifest.json + segment npz). Outputs (numeric arrays and JSON only):
  world-weights.npz   EMA weights for evaluation/deployment
  train-*.npz, train-step.json   raw weights + Adam moments + step marker, for resuming
  receipt.json        loss history, throughput, device, data/source hashes
  preview-*.png       autonomous rollout from a held-out segment beside the real frames
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time

import numpy as np
import torch

from data import sha, load_episode, write_arrays, read_arrays
from diffusion import DiffusionWorldModel, weights_limit


def batches(train, batch, rng):
    lengths = np.array([len(a) for _, a in train], np.float64)
    choice = rng.choice(len(train), size=batch, p=lengths/lengths.sum())
    ctx, act, tgt = [], [], []
    for i in choice:
        frames, actions = train[i]
        t = int(rng.integers(3, len(actions)))
        ctx.append(frames[t-3:t+1]); act.append(actions[t]); tgt.append(frames[t+1])
    return np.stack(ctx), np.stack(act), np.stack(tgt)


def to_unit(images, device):
    x = torch.from_numpy(images).to(device, non_blocking=True).float()/127.5 - 1
    return x.permute(0, 1, 4, 2, 3) if x.ndim == 5 else x.permute(0, 3, 1, 2)


def save_state(out, model, ema, optimizer, step):
    """Several bounded archives (each under the 256-member reader cap); train-step.json is written
    last and names the step, so a disconnect mid-save resumes from the previous complete state."""
    cpu = lambda t: t.detach().float().cpu().numpy()
    names = {id(p): n for n, p in model.named_parameters()}
    write_arrays(out/'train-model.npz', {k: cpu(v) for k, v in model.state_dict().items()})
    write_arrays(out/'train-adam-m.npz', {names[id(p)]: cpu(st['exp_avg']) for p, st in optimizer.state.items()})
    write_arrays(out/'train-adam-v.npz', {names[id(p)]: cpu(st['exp_avg_sq']) for p, st in optimizer.state.items()})
    write_arrays(out/'world-weights.npz', {k: cpu(v) for k, v in ema.state_dict().items()})
    files = ('train-model.npz', 'train-adam-m.npz', 'train-adam-v.npz', 'world-weights.npz')
    marker = out/'train-step.json.tmp'
    marker.write_text(json.dumps({'step': step, 'sha256': {f: sha(out/f) for f in files}}))
    marker.replace(out/'train-step.json')


def load_state(out, model, ema, optimizer, device):
    marker = json.loads((out/'train-step.json').read_text())
    for f, digest in marker['sha256'].items():
        if sha(out/f) != digest: raise ValueError(f'Resume state {f} does not match its step marker')
    limit = weights_limit(model)
    states = {k: (tuple(v.shape), np.float32) for k, v in model.state_dict().items()}
    params = dict(model.named_parameters())
    model.load_state_dict({k: torch.from_numpy(v) for k, v in read_arrays(out/'train-model.npz', states, limit).items()})
    ema.load_state_dict({k: torch.from_numpy(v) for k, v in read_arrays(out/'world-weights.npz', states, limit).items()})
    step = int(marker['step'])
    if step:
        spec = {n: (tuple(p.shape), np.float32) for n, p in params.items()}
        m = read_arrays(out/'train-adam-m.npz', spec, limit); v = read_arrays(out/'train-adam-v.npz', spec, limit)
        for n, p in params.items():
            optimizer.state[p] = {'step': torch.tensor(float(step)), 'exp_avg': torch.from_numpy(m[n]).to(device),
                                  'exp_avg_sq': torch.from_numpy(v[n]).to(device)}
    return step


@torch.no_grad()
def preview(out, ema, segment, step, device, frames_out=100):
    from PIL import Image
    frames, actions = segment
    n = min(frames_out, len(actions)-3)
    context = to_unit(frames[None, :4], device); generated = []
    ema.eval()
    for i in range(n):
        g = torch.Generator(device=device); g.manual_seed(i)
        nxt = ema.sample(context, torch.from_numpy(actions[3+i][None]).to(device), g)
        generated.append(((nxt[0].permute(1, 2, 0).float().cpu().numpy()+1)*127.5).round().clip(0, 255).astype(np.uint8))
        context = torch.cat([context[:, 1:], nxt[:, None]], 1)
    picks = [k for k in (0, 4, 9, 19, 39, 59, 99) if k < n]
    real = np.concatenate([frames[4+k] for k in picks], 1); model = np.concatenate([generated[k] for k in picks], 1)
    Image.fromarray(np.concatenate([real, model], 0)).save(out/f'preview-{step:07d}.png')
    errors = [float(np.abs(generated[k].astype(np.float32)-frames[4+k]).mean()) for k in range(n)]
    hold = [float(np.abs(frames[3].astype(np.float32)-frames[4+k]).mean()) for k in range(n)]
    return {'step': step, 'frames': n, 'modelMAE': float(np.mean(errors)), 'repeatLastMAE': float(np.mean(hold)),
            'firstSecondModelMAE': float(np.mean(errors[:20])), 'firstSecondRepeatLastMAE': float(np.mean(hold[:20])),
            'scope': 'single held-out preview; the formal evaluation is trial.py --evaluate-weights on the Mac'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, required=True); p.add_argument('--out', type=Path, required=True)
    p.add_argument('--minutes', type=float, default=150); p.add_argument('--max-steps', type=int, default=200000)
    p.add_argument('--batch', type=int, default=32); p.add_argument('--width', type=int, default=64)
    p.add_argument('--lr', type=float, default=2e-4); p.add_argument('--ema', type=float, default=.999)
    p.add_argument('--checkpoint-minutes', type=float, default=10); p.add_argument('--seed', type=int, default=1234)
    p.add_argument('--resume', action='store_true')
    a = p.parse_args()
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    if device == 'cpu': torch.set_num_threads(2)
    a.out.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((a.data/'manifest.json').read_text())
    train, heldout = [], None
    for r in manifest['episodes']:
        frames, actions = load_episode(a.data/r['path'], r['sha256'])  # re-hashes every segment
        if r['split'] == 'train': train.append((frames, actions))
        elif heldout is None and r['branch'] == 'random' and len(actions) >= 103: heldout = (frames, actions)
    rng = np.random.default_rng(a.seed); torch.manual_seed(a.seed)
    model = DiffusionWorldModel(a.width).to(device)
    ema = DiffusionWorldModel(a.width).to(device); ema.load_state_dict(model.state_dict()); ema.requires_grad_(False)
    optimizer = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=1e-2)
    step = load_state(a.out, model, ema, optimizer, device) if a.resume and (a.out/'train-step.json').exists() else 0
    receipt_path = a.out/'receipt.json'
    receipt = json.loads(receipt_path.read_text()) if step and receipt_path.exists() else {
        'kind': 'libre-quake-diffusion-world-model', 'title': 'LibreQuake', 'startedUTC': datetime.now(timezone.utc).isoformat(),
        'dataManifestSHA256': sha(a.data/'manifest.json'), 'trainTransitions': int(sum(len(x) for _, x in train)),
        'parameters': sum(p.numel() for p in model.parameters()), 'width': a.width, 'batch': a.batch, 'lr': a.lr,
        'emaDecay': a.ema, 'lossHistory': [], 'previews': [], 'sessions': [],
        'gtaData': False, 'phoneUsed': False, 'gameplayQualified': False}
    receipt['sourceSHA256'] = {q.name: sha(q) for q in Path(__file__).parent.glob('*.py')}
    session = {'device': torch.cuda.get_device_name(0) if device == 'cuda' else 'cpu', 'resumedAtStep': step,
               'startedUTC': datetime.now(timezone.utc).isoformat()}
    receipt['sessions'].append(session)
    use_amp = device == 'cuda'
    scaler = torch.cuda.amp.GradScaler(enabled=use_amp)
    generator = torch.Generator(device=device); generator.manual_seed(a.seed + step)
    begin = last_save = time.monotonic(); running = []
    while step < a.max_steps and time.monotonic()-begin < a.minutes*60:
        ctx, act, tgt = batches(train, a.batch, rng)
        ctx, tgt = to_unit(ctx, device), to_unit(tgt, device); act = torch.from_numpy(act).to(device)
        warm = min(1., (step+1)/1000)
        for group in optimizer.param_groups: group['lr'] = a.lr*warm
        with torch.autocast(device_type=device, dtype=torch.float16, enabled=use_amp):
            loss = model.loss(ctx, act, tgt, generator)
        optimizer.zero_grad(set_to_none=True)
        scaler.scale(loss).backward(); scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.); scaler.step(optimizer); scaler.update()
        with torch.no_grad():
            for e, m in zip(ema.parameters(), model.parameters()): e.lerp_(m, 1-a.ema)
        step += 1; running.append(float(loss.detach()))
        if step % 200 == 0:
            row = {'step': step, 'loss': float(np.mean(running)),
                   'stepsPerSecond': (step-session['resumedAtStep'])/(time.monotonic()-begin)}
            receipt['lossHistory'].append(row); running = []
            print(json.dumps(row), flush=True)
        if time.monotonic()-last_save > a.checkpoint_minutes*60:
            save_state(a.out, model, ema, optimizer, step)
            if heldout is not None: receipt['previews'].append(preview(a.out, ema, heldout, step, device))
            session['lastStep'] = step; receipt_path.write_text(json.dumps(receipt, indent=2)+'\n')
            last_save = time.monotonic(); print(json.dumps({'checkpoint': step}), flush=True)
    save_state(a.out, model, ema, optimizer, step)
    if heldout is not None: receipt['previews'].append(preview(a.out, ema, heldout, step, device))
    session.update({'lastStep': step, 'wallSeconds': time.monotonic()-begin, 'finishedUTC': datetime.now(timezone.utc).isoformat()})
    receipt['steps'] = step; receipt['weightsSHA256'] = sha(a.out/'world-weights.npz')
    receipt_path.write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps({'done': step, 'weightsSHA256': receipt['weightsSHA256']}), flush=True)


if __name__ == '__main__': main()
