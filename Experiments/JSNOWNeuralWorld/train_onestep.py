"""Train the one-pass adversarial world model on a GPU (Colab/Kaggle) or CPU, resumably.

Developer-side, once per supported title. Loss per unrolled step: L1 to the real next frame plus a
hinge adversarial term from a conditional patch critic (ramped in after an L1-only warm-up). The
generator rolls forward on its own predictions for `--unroll` steps with corrupted history, so it
learns to recover from its own drift. Outputs are numeric arrays and JSON only:
  world-weights.npz          EMA generator weights for evaluation / Core ML export
  train-*.npz, train-step.json  generator, critic and Adam moments + hash marker, for resuming
  receipt.json, preview-*.png   loss history, throughput, hashes, held-out rollout previews
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time

import numpy as np
import torch
from torch.nn import functional as F

from data import sha, load_episode, write_arrays, read_arrays
from onestep import OneStepWorldModel, PatchCritic, weights_limit

MAX_HISTORY_NOISE = .3


def windows(train, batch, unroll, rng):
    lengths = np.array([max(0, len(a) - unroll - 2) for _, a in train], np.float64)
    choice = rng.choice(len(train), size=batch, p=lengths/lengths.sum())
    ctx, act, tgt = [], [], []
    for i in choice:
        frames, actions = train[i]
        t = int(rng.integers(3, len(actions) - unroll + 1))
        ctx.append(frames[t-3:t+1]); act.append(actions[t:t+unroll]); tgt.append(frames[t+1:t+1+unroll])
    return np.stack(ctx), np.stack(act), np.stack(tgt)


def to_unit(images, device):
    x = torch.from_numpy(images).to(device, non_blocking=True).float()/127.5 - 1
    return x.permute(0, 1, 4, 2, 3) if x.ndim == 5 else x.permute(0, 3, 1, 2)


def _parts(g, d, gopt, dopt, ema):
    return {'train-generator.npz': g, 'train-critic.npz': d, 'world-weights.npz': ema}, \
           {'train-generator-adam': (g, gopt), 'train-critic-adam': (d, dopt)}


def save_state(out, g, d, gopt, dopt, ema, step):
    """Bounded archives; train-step.json (hashes) is written last so a mid-save disconnect resumes
    from the previous complete state."""
    cpu = lambda t: t.detach().float().cpu().numpy()
    modules, optims = _parts(g, d, gopt, dopt, ema)
    for name, m in modules.items(): write_arrays(out/name, {k: cpu(v) for k, v in m.state_dict().items()})
    for stem, (m, opt) in optims.items():
        names = {id(p): n for n, p in m.named_parameters()}
        for key, suffix in (('exp_avg', 'm'), ('exp_avg_sq', 'v')):
            write_arrays(out/f'{stem}-{suffix}.npz', {names[id(p)]: cpu(s[key]) for p, s in opt.state.items()})
    files = sorted(list(modules) + [f'{s}-{x}.npz' for s in optims for x in 'mv'])
    tmp = out/'train-step.json.tmp'; tmp.write_text(json.dumps({'step': step, 'sha256': {f: sha(out/f) for f in files}}))
    tmp.replace(out/'train-step.json')


def load_state(out, g, d, gopt, dopt, ema, device):
    marker = json.loads((out/'train-step.json').read_text())
    for f, digest in marker['sha256'].items():
        if sha(out/f) != digest: raise ValueError(f'Resume state {f} does not match its step marker')
    modules, optims = _parts(g, d, gopt, dopt, ema)
    for name, m in modules.items():
        spec = {k: (tuple(v.shape), np.float32) for k, v in m.state_dict().items()}
        arrays = read_arrays(out/name, spec, weights_limit(m))
        m.load_state_dict({k: torch.from_numpy(v) for k, v in arrays.items()})
    step = int(marker['step'])
    for stem, (m, opt) in optims.items():
        params = dict(m.named_parameters()); spec = {n: (tuple(p.shape), np.float32) for n, p in params.items()}
        mm = read_arrays(out/f'{stem}-m.npz', spec, weights_limit(m)); vv = read_arrays(out/f'{stem}-v.npz', spec, weights_limit(m))
        for n, p in params.items():
            opt.state[p] = {'step': torch.tensor(float(step)), 'exp_avg': torch.from_numpy(mm[n]).to(device),
                            'exp_avg_sq': torch.from_numpy(vv[n]).to(device)}
    return step


@torch.no_grad()
def preview(out, ema, segment, step, device, frames_out=100):
    from PIL import Image
    frames, actions = segment
    n = min(frames_out, len(actions)-3)
    context = to_unit(frames[None, :4], device); generated = []
    ema.eval()
    for i in range(n):
        nxt, _ = ema(context, torch.from_numpy(actions[3+i][None]).to(device), None)
        generated.append(((nxt[0].permute(1, 2, 0).float().cpu().numpy()+1)*127.5).round().clip(0, 255).astype(np.uint8))
        context = torch.cat([context[:, 1:], nxt[:, None]], 1)
    picks = [k for k in (0, 4, 9, 19, 39, 59, 99) if k < n]
    Image.fromarray(np.concatenate([np.concatenate([frames[4+k] for k in picks], 1),
                                    np.concatenate([generated[k] for k in picks], 1)], 0)).save(out/f'preview-{step:07d}.png')
    errors = [float(np.abs(generated[k].astype(np.float32)-frames[4+k]).mean()) for k in range(n)]
    hold = [float(np.abs(frames[3].astype(np.float32)-frames[4+k]).mean()) for k in range(n)]
    return {'step': step, 'frames': n, 'modelMAE': float(np.mean(errors)), 'repeatLastMAE': float(np.mean(hold)),
            'firstSecondModelMAE': float(np.mean(errors[:20])), 'firstSecondRepeatLastMAE': float(np.mean(hold[:20])),
            'scope': 'single held-out preview; the formal evaluation is trial.py --model onestep --evaluate-weights'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, required=True); p.add_argument('--out', type=Path, required=True)
    p.add_argument('--minutes', type=float, default=120); p.add_argument('--max-steps', type=int, default=400000)
    p.add_argument('--batch', type=int, default=32); p.add_argument('--width', type=int, default=32)
    p.add_argument('--unroll', type=int, default=4); p.add_argument('--lr', type=float, default=2e-4)
    p.add_argument('--adv-weight', type=float, default=.1); p.add_argument('--adv-start', type=int, default=2000)
    p.add_argument('--ema', type=float, default=.999); p.add_argument('--checkpoint-minutes', type=float, default=10)
    p.add_argument('--seed', type=int, default=1234); p.add_argument('--resume', action='store_true')
    a = p.parse_args()
    if not 1 <= a.unroll <= 16: raise ValueError('Unroll bound')
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    if device == 'cpu': torch.set_num_threads(2)
    a.out.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((a.data/'manifest.json').read_text())
    train, heldout = [], None
    for r in manifest['episodes']:
        frames, actions = load_episode(a.data/r['path'], r['sha256'])  # re-hashes every segment
        if r['split'] == 'train':
            if len(actions) >= a.unroll + 4: train.append((frames, actions))
        elif heldout is None and r['branch'] == 'random' and len(actions) >= 103: heldout = (frames, actions)
    rng = np.random.default_rng(a.seed); torch.manual_seed(a.seed)
    g = OneStepWorldModel(a.width).to(device); d = PatchCritic().to(device)
    ema = OneStepWorldModel(a.width).to(device); ema.load_state_dict(g.state_dict()); ema.requires_grad_(False)
    gopt = torch.optim.AdamW(g.parameters(), lr=a.lr, betas=(.5, .99), weight_decay=1e-4)
    dopt = torch.optim.AdamW(d.parameters(), lr=a.lr, betas=(.5, .99), weight_decay=0)
    step = load_state(a.out, g, d, gopt, dopt, ema, device) if a.resume and (a.out/'train-step.json').exists() else 0
    receipt_path = a.out/'receipt.json'
    receipt = json.loads(receipt_path.read_text()) if step and receipt_path.exists() else {
        'kind': 'libre-quake-onestep-adversarial-world-model', 'model': 'onestep', 'title': 'LibreQuake',
        'startedUTC': datetime.now(timezone.utc).isoformat(), 'dataManifestSHA256': sha(a.data/'manifest.json'),
        'trainTransitions': int(sum(len(x) for _, x in train)), 'parameters': sum(q.numel() for q in g.parameters()),
        'width': a.width, 'batch': a.batch, 'unroll': a.unroll, 'lr': a.lr, 'advWeight': a.adv_weight,
        'advStart': a.adv_start, 'emaDecay': a.ema, 'lossHistory': [], 'previews': [], 'sessions': [],
        'gtaData': False, 'phoneUsed': False, 'gameplayQualified': False}
    receipt['sourceSHA256'] = {q.name: sha(q) for q in Path(__file__).parent.glob('*.py')}
    session = {'device': torch.cuda.get_device_name(0) if device == 'cuda' else 'cpu', 'resumedAtStep': step,
               'startedUTC': datetime.now(timezone.utc).isoformat()}
    receipt['sessions'].append(session)
    use_amp = device == 'cuda'
    gscale, dscale = (torch.cuda.amp.GradScaler(enabled=use_amp) for _ in range(2))
    gen = torch.Generator(device=device); gen.manual_seed(a.seed + step)
    begin = last_save = time.monotonic(); running = {'l1': [], 'adv': [], 'critic': []}
    while step < a.max_steps and time.monotonic()-begin < a.minutes*60:
        ctx, act, tgt = windows(train, a.batch, a.unroll, rng)
        ctx, tgt = to_unit(ctx, device), to_unit(tgt, device); act = torch.from_numpy(act).to(device)
        level = torch.rand(a.batch, generator=gen, device=device)*MAX_HISTORY_NOISE
        history = (ctx + level.view(-1, 1, 1, 1, 1)*torch.randn(ctx.shape, generator=gen, device=device)).clamp(-1, 1)
        warm = min(1., (step+1)/1000)
        for opt in (gopt, dopt):
            for group in opt.param_groups: group['lr'] = a.lr*warm
        adv_weight = a.adv_weight*min(1., max(0., (step - a.adv_start)/a.adv_start)) if a.adv_start else a.adv_weight
        with torch.autocast(device_type=device, dtype=torch.float16, enabled=use_amp):
            l1 = adv = 0; fakes = []; c = history
            for k in range(a.unroll):
                noise = torch.randn((a.batch, 1) + tuple(ctx.shape[-2:]), generator=gen, device=device)
                pred = g.generate(c, act[:, k], noise)
                l1 = l1 + F.l1_loss(pred.float(), tgt[:, k].float())
                if adv_weight > 0: adv = adv - d(c, pred).float().mean()
                fakes.append((c.detach(), pred.detach()))
                c = torch.cat([c[:, 1:], pred[:, None]], 1)
            gloss = (l1 + adv_weight*adv)/a.unroll
        gopt.zero_grad(set_to_none=True); gscale.scale(gloss).backward(); gscale.unscale_(gopt)
        torch.nn.utils.clip_grad_norm_(g.parameters(), 1.); gscale.step(gopt); gscale.update()
        if adv_weight > 0:
            with torch.autocast(device_type=device, dtype=torch.float16, enabled=use_amp):
                real = F.relu(1 - d(ctx, tgt[:, 0]).float()).mean()
                if a.unroll > 1:  # also the second real target, with its real history
                    real = (real + F.relu(1 - d(torch.cat([ctx[:, 1:], tgt[:, :1]], 1), tgt[:, 1]).float()).mean())/2
                fake = sum(F.relu(1 + d(fc, fp).float()).mean() for fc, fp in fakes)/len(fakes)
                dloss = real + fake
            dopt.zero_grad(set_to_none=True); dscale.scale(dloss).backward(); dscale.step(dopt); dscale.update()
            running['critic'].append(float(dloss.detach())); running['adv'].append(float(adv.detach())/a.unroll)
        with torch.no_grad():
            for e, m in zip(ema.parameters(), g.parameters()): e.lerp_(m, 1-a.ema)
        step += 1; running['l1'].append(float(l1.detach())/a.unroll)
        if step % 200 == 0:
            row = {'step': step, 'l1': float(np.mean(running['l1'])), 'advWeight': adv_weight,
                   'stepsPerSecond': (step-session['resumedAtStep'])/(time.monotonic()-begin)}
            if running['critic']: row.update(adv=float(np.mean(running['adv'])), critic=float(np.mean(running['critic'])))
            receipt['lossHistory'].append(row); running = {k: [] for k in running}
            print(json.dumps(row), flush=True)
        if time.monotonic()-last_save > a.checkpoint_minutes*60:
            save_state(a.out, g, d, gopt, dopt, ema, step)
            if heldout is not None: receipt['previews'].append(preview(a.out, ema, heldout, step, device))
            session['lastStep'] = step; receipt_path.write_text(json.dumps(receipt, indent=2)+'\n')
            last_save = time.monotonic(); print(json.dumps({'checkpoint': step}), flush=True)
    save_state(a.out, g, d, gopt, dopt, ema, step)
    if heldout is not None: receipt['previews'].append(preview(a.out, ema, heldout, step, device))
    session.update({'lastStep': step, 'wallSeconds': time.monotonic()-begin, 'finishedUTC': datetime.now(timezone.utc).isoformat()})
    receipt['steps'] = step; receipt['weightsSHA256'] = sha(a.out/'world-weights.npz')
    receipt_path.write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps({'done': step, 'weightsSHA256': receipt['weightsSHA256']}), flush=True)


if __name__ == '__main__': main()
