"""Bounded first learned world trial. All exported footage is labeled as a prototype."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time


def branch_scores(real_left, real_right, predicted_left, predicted_right):
    import numpy as np
    def error(a, b): return float(np.abs(a.astype(np.float32)-b.astype(np.float32)).mean())
    ll, lr = error(predicted_left, real_left), error(predicted_left, real_right)
    rr, rl = error(predicted_right, real_right), error(predicted_right, real_left)
    return {'leftToLeftMAE': ll, 'leftToRightMAE': lr, 'rightToRightMAE': rr, 'rightToLeftMAE': rl,
            'predictedBranchDifferenceMAE': error(predicted_left, predicted_right),
            'bothDirectionsCorrect': ll < lr and rr < rl,
            'scope': 'matched first-second pixel direction proxy; not semantic/gameplay qualification'}


def child(source_root, output, steps, model_name='direct', unroll=3, reuse_data=None, evaluate_weights=None, device='cpu', width=64):
    import hashlib
    import shutil
    import numpy as np
    from PIL import Image, ImageDraw
    import torch
    from torch import nn
    from capture import collect
    from data import sha, load_episode, write_arrays, read_arrays
    from model import MODELS, NeuralSession
    WorldModel = MODELS[model_name]

    import signal
    def budget_stop(signum, frame): raise SystemExit('Supervisor budget stop (SIGTERM)')
    signal.signal(signal.SIGTERM, budget_stop)  # Lets the finally clause still write receipt.json.
    torch.set_num_threads(2); torch.set_num_interop_threads(1)
    torch.manual_seed(1234); rng = np.random.default_rng(1234)
    start = time.monotonic(); history = []
    receipt = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
               'kind': 'original-compact-recurrent-direct-prediction-baseline', 'title': 'LibreQuake',
               'sourceSize': [320, 200], 'modelSize': [160, 96], 'observationHz': 20,
               'phoneUsed': False, 'liveTelegram': False, 'gtaGameplay': False,
               'gameplayQualified': False, 'rtx5090QualityQualified': False, 'fps120Qualified': False,
               'phone10PercentQualified': False, 'sixHourHeatQualified': False,
               'semanticWorldLedgerImplemented': False, 'audioModelImplemented': False,
               'sourceSHA256': {p.name: sha(p) for p in Path(__file__).parent.glob('*.py')},
               'model': model_name, 'backend': WorldModel.backend, 'unrollSteps': unroll}
    try:
        if reuse_data is None:
            data_root = output/'data'; manifest = collect(source_root, data_root)
        else:
            # Same verified episodes as an earlier trial: every segment is re-hashed by load_episode.
            data_root = reuse_data; manifest = json.loads((data_root/'manifest.json').read_text())
            receipt['reusedDataset'] = str(data_root)
        receipt['dataManifestSHA256'] = sha(data_root/'manifest.json')
        train, test = [], []
        for record in manifest['episodes']:
            if evaluate_weights is not None and record['split'] == 'train': continue  # Not needed; saves memory.
            frames, actions = load_episode(data_root/record['path'], record['sha256'])
            item = (frames, actions, record)
            (train if record['split'] == 'train' else test).append(item)
        receipt['shortTrainingSegmentsSkipped'] = sum(len(x[1]) < unroll+4 for x in train)
        train = [x for x in train if len(x[1]) >= unroll+4]
        receipt['trainingEpisodes'] = len(train); receipt['testEpisodes'] = len(test)
        receipt['capturedTransitions'] = sum(r['steps'] for r in manifest['episodes'])
        receipt['controlledSourceReset'] = manifest['counterfactual']
        receipt['levelChanges'] = [{'seed': c['seed'], 'split': c['split'], **e} for c in manifest['captures']
                                   for e in c['levelChanges']]
        receipt['droppedShortSegments'] = [{'seed': c['seed'], **d} for c in manifest['captures']
                                           for d in c['droppedSegments']]
        heldout = [x for x in test if x[2]['branch'] == 'random']
        full = [x for x in heldout if len(x[1]) >= 603]
        if not full: raise ValueError('No held-out segment covers 30 simulated seconds')
        primary = full[0]
        others = [x for x in heldout if x is not primary and len(x[1]) >= 23]
        left = next(x for x in test if x[2]['branch'] == 'left')
        right = next(x for x in test if x[2]['branch'] == 'right')
        m = WorldModel(width=width)
        receipt['parameters'] = sum(p.numel() for p in m.parameters())
        def tensor(images):
            return torch.from_numpy(images.astype(np.float32)/127.5-1).permute(0, 1, 4, 2, 3)
        if evaluate_weights is None:
            optimizer = torch.optim.Adam(m.parameters(), lr=.0007)
            training_start = time.monotonic()
            for n in range(steps):
                contexts, future, acts = [], [], []
                for _ in range(3):
                    frames, actions, _ = train[int(rng.integers(len(train)))]
                    t = int(rng.integers(3, len(actions)-unroll+1))
                    contexts.append(frames[t-3:t+1]); future.append(frames[t+1:t+1+unroll]); acts.append(actions[t:t+unroll])
                context, targets = tensor(np.stack(contexts)), tensor(np.stack(future))
                actions = torch.from_numpy(np.stack(acts)); hidden = m.initial_hidden(3)
                if model_name == 'warp':
                    # Context corruption (GameNGen-style): learn to correct imperfect history, not only copy it.
                    sigma = torch.from_numpy(rng.uniform(0, .1, (3, 1, 1, 1, 1)).astype(np.float32))
                    context = (context + sigma*torch.randn_like(context)).clamp(-1, 1)
                    teacher = max(0., 1-2*n/steps); criterion = nn.functional.l1_loss
                else:
                    teacher = max(.25, 1-n/steps); criterion = nn.functional.mse_loss
                optimizer.zero_grad(set_to_none=True); loss = 0
                for k in range(unroll):
                    pred, hidden = m(context, actions[:, k], hidden)
                    loss = loss + criterion(pred, targets[:, k])
                    next_image = targets[:, k] if rng.random() < teacher else pred
                    context = torch.cat([context[:, 1:], next_image[:, None]], 1)
                loss = loss/unroll; loss.backward(); nn.utils.clip_grad_norm_(m.parameters(), 1)
                optimizer.step()
                if n % 50 == 0 or n == steps-1:
                    row = {'step': n+1, 'loss': float(loss.detach()), 'wallSeconds': time.monotonic()-training_start}
                    history.append(row); print(json.dumps(row), flush=True)
            receipt['trainingWallSeconds'] = time.monotonic()-training_start
            receipt['trainingSteps'] = steps; receipt['lossHistory'] = history
            receipt['lossSampleIntervalSteps'] = 50
            weights = output/'world-weights.npz'
            write_arrays(weights, {k: v.detach().numpy() for k, v in m.state_dict().items()})
        else:
            # Evaluation-only stage for weights trained by an earlier supervised run of this same source.
            weights = evaluate_weights
            receipt['evaluatedExistingWeights'] = str(weights)
            log = weights.with_name('child.stdout')
            if log.exists():
                receipt['trainingLogSHA256'] = sha(log)
                receipt['lossHistory'] = [json.loads(x) for x in log.read_text().splitlines() if x.startswith('{"step"')]
        model_hash = sha(weights); receipt['weightsSHA256'] = model_hash; receipt['weightsBytes'] = weights.stat().st_size
        # Reload numeric-only weights into a new instance before evaluating.
        restored = WorldModel(width=width)
        limit = max(16*1024*1024, sum(v.numel() for v in restored.state_dict().values())*4 + 4*1024*1024)
        arrays = read_arrays(weights, {k: (tuple(v.shape), np.float32) for k, v in restored.state_dict().items()}, limit)
        restored.load_state_dict({k: torch.from_numpy(v) for k, v in arrays.items()}, strict=True)
        m = restored.to(device).eval(); results = []; timings = []
        receipt['evaluationDevice'] = device if device == 'cpu' else torch.cuda.get_device_name(0)
        def generate(frames, actions, label, checkpoint=False):
            initial = tensor(frames[None, :4]).numpy()
            session = NeuralSession(m, model_hash, initial); predictions = []; same_after_restore = None
            replay = None; horizon = min(600, len(actions)-3)
            if checkpoint and horizon < 600: raise ValueError('Checkpoint continuation needs a full rollout')
            for i, action in enumerate(actions[3:3+horizon]):
                begin = time.perf_counter(); predicted = session.step(action)
                timings.append((time.perf_counter()-begin)*1000); predictions.append(predicted)
                if checkpoint and i == 299:
                    session.save(output/'neural-save.npz')
                    replay = NeuralSession.load(m, output/'neural-save.npz', model_hash)
                    same_after_restore = True
                elif replay is not None:
                    same_after_restore = same_after_restore and np.array_equal(predicted, replay.step(action))
            pred = np.stack(predictions); truth = frames[4:4+horizon]
            mae = lambda a, b: float(np.abs(a.astype(np.float32)-b.astype(np.float32)).mean())
            hold = np.broadcast_to(frames[3], truth.shape)
            per_second = lambda x: [mae(x[k:k+20], truth[k:k+20]) for k in range(0, len(truth), 20)]
            result = {'label': label, 'futureFrames': len(pred), 'simulatedSeconds': len(pred)*.05,
                      'maeBySimulatedSecond': per_second(pred), 'repeatLastMAEBySimulatedSecond': per_second(hold),
                      'teacherRefreshesAfterInitialContext': 0, 'meanAbsoluteRGBError': mae(pred, truth),
                      'repeatLastFrameMAE': mae(hold, truth),
                      'generatedDistinctFrames': len({hashlib.sha256(p.tobytes()).digest() for p in pred}),
                      'identicalRestoredContinuation': same_after_restore}
            results.append(result)
            print(json.dumps({'evaluation': result}), flush=True)
            return pred
        f, a, record = primary
        receipt['primaryHeldout'] = {'seed': record['seed'], 'segment': record['segment'], 'map': record['maps'][0]}
        prediction = generate(f, a, 'heldout-correct-actions', True)
        zeros = a.copy(); zeros[:, :6] = 0
        generate(f, zeros, 'heldout-zero-actions')
        shuffled = a.copy(); shuffled[3:] = rng.permutation(shuffled[3:])
        generate(f, shuffled, 'heldout-shuffled-actions')
        for f2, a2, r2 in others:
            generate(f2, a2, f"heldout-correct-actions-seed{r2['seed']}-segment{r2['segment']}-{r2['maps'][0]}")
        lf, la, _ = left; rf, ra, _ = right
        pl = generate(lf, la, 'paired-left'); pr = generate(rf, ra, 'paired-right')
        receipt['pairedDirectionFirstSecond'] = branch_scores(lf[4:24], rf[4:24], pl[:20], pr[:20])
        receipt['evaluations'] = results
        receipt['wholeStepMilliseconds' + ('MacCPU' if device == 'cpu' else 'GPU')] = {'median': float(np.median(timings)),
            'p95': float(np.percentile(timings, 95)), 'p99': float(np.percentile(timings, 99)), 'count': len(timings),
            'scope': 'CPU neural session action check, inference, history update and RGB conversion; excludes display/audio/network'}
        correct = [r for r in results if r['label'].startswith('heldout-correct-actions')]
        receipt['heldoutBeatsRepeatLast'] = all(r['meanAbsoluteRGBError'] < r['repeatLastFrameMAE'] for r in correct)
        receipt['heldoutCorrectActionEvaluations'] = len(correct)
        receipt['heldoutBeatsActionAblations'] = all(results[0]['meanAbsoluteRGBError'] < r['meanAbsoluteRGBError'] for r in results[1:3])
        receipt['sourceEpisodeMAE'] = 'Whole-reset episode split; not independent title/level generalization.'
        if results[0]['identicalRestoredContinuation'] is not True: raise ValueError('Neural checkpoint did not continue identically')
        ffmpeg = shutil.which('ffmpeg')
        if ffmpeg:
            def video(name, columns, labels):
                target = output/name
                command = [ffmpeg, '-v', 'error', '-filter_threads', '1', '-filter_complex_threads', '1',
                    '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s',
                    f'{160*len(columns)}x116', '-r', '20', '-i', '-', '-an', '-c:v', 'libx264',
                    '-threads', '2', '-preset', 'fast', '-crf', '19', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(target)]
                with subprocess.Popen(command, stdin=subprocess.PIPE) as proc:
                    for row in zip(*columns):
                        canvas = Image.new('RGB', (160*len(columns), 116))
                        draw = ImageDraw.Draw(canvas)
                        for j, (image, label) in enumerate(zip(row, labels)):
                            canvas.paste(Image.fromarray(image), (j*160, 20)); draw.text((j*160+3, 3), label, fill='white')
                        proc.stdin.write(canvas.tobytes())
                    proc.stdin.close()
                    if proc.wait() != 0: raise RuntimeError('Preview encoding failed')
                return {'path': name, 'sha256': sha(target), 'frames': len(columns[0]), 'fps': 20, 'audio': False}
            receipt['videos'] = [video('heldout-comparison.mp4', [f[4:604], prediction], ['Real source', 'Neural prototype']),
                video('control-branches.mp4', [lf[4:204], pl[:200], rf[4:204], pr[:200]],
                      ['Real left input', 'Model left input', 'Real right input', 'Model right input'])]
        for p in Path(__file__).parent.glob('*.py'):
            if sha(p) != receipt['sourceSHA256'][p.name]: raise ValueError('Source changed during trial')
        receipt['qualityGatesPassed'] = bool(receipt['heldoutBeatsRepeatLast'] and receipt['heldoutBeatsActionAblations']
                                             and receipt['pairedDirectionFirstSecond']['bothDirectionsCorrect'])
        receipt['status'] = 'COMPACT_NEURAL_MODEL_TRAINED_AND_AUTONOMOUSLY_EVALUATED_NOT_GTA_OR_PHONE'
    except BaseException as e:
        receipt['failure'] = type(e).__name__+': '+str(e)
        raise
    finally:
        receipt['wallSeconds'] = time.monotonic()-start
        receipt['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (output/'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-root', type=Path, required=True); p.add_argument('--output', type=Path, required=True)
    p.add_argument('--steps', type=int, default=800); p.add_argument('--child', action='store_true')
    p.add_argument('--model', choices=('direct', 'warp', 'diffusion', 'onestep'), default='direct')
    p.add_argument('--unroll', type=int, default=3)
    p.add_argument('--reuse-data', type=Path, help='verified data directory of an earlier trial (read-only)')
    p.add_argument('--evaluate-weights', type=Path, help='evaluate existing world-weights.npz; skips training')
    p.add_argument('--device', choices=('cpu', 'cuda'), default='cpu', help='evaluation device (training here is CPU)')
    p.add_argument('--width', type=int, default=64, help='model width; must match the evaluated weights')
    a = p.parse_args()
    if not 10 <= a.steps <= 5000 or not 1 <= a.unroll <= 16: raise ValueError('Bounded training step/unroll range')
    output = a.output.resolve()
    reuse = a.reuse_data.resolve() if a.reuse_data else None
    weights = a.evaluate_weights.resolve() if a.evaluate_weights else None
    if a.device == 'cuda' and weights is None: raise ValueError('CUDA is supported for --evaluate-weights only')
    if a.model in ('diffusion', 'onestep') and weights is None:
        raise ValueError('Diffusion/onestep models are trained by train_gpu.py/train_onestep.py; use --evaluate-weights here')
    if a.child: child(a.source_root.resolve(), output, a.steps, a.model, a.unroll, reuse, weights, a.device, a.width); return
    output.mkdir(parents=True, exist_ok=False)
    from bounded import supervise
    command = [sys.executable, '-B', str(Path(__file__).resolve()), '--source-root', str(a.source_root.resolve()),
               '--output', str(output), '--steps', str(a.steps), '--model', a.model, '--unroll', str(a.unroll), '--width', str(a.width), '--device', a.device,
               '--child'] + (['--reuse-data', str(reuse)] if reuse else []) + (
               ['--evaluate-weights', str(weights)] if weights else [])
    result = supervise(command, output)
    if result['returnCode'] != 0: raise RuntimeError('Trial child failed; inspect child.stderr and receipt.json')
    print(json.dumps(result))


if __name__ == '__main__': main()
