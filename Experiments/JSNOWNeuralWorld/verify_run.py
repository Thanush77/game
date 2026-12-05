"""Verify a diffusion training run and its evaluation returned from Colab, on the Mac.

Checks, in order (any failure is recorded and makes the verdict FAILED, never silently skipped):
  1. the resume marker's hashes match the run's archives;
  2. receipt weightsSHA256 == world-weights.npz == the evaluation receipt's weightsSHA256;
  3. the run's data manifest hash == the local verified dataset, and its source hashes == local code;
  4. the weights load strictly into a fresh model as numeric arrays and are finite;
  5. a CPU spot check: the model's own rollout on the primary held-out segment, against repeat-last.
The spot check is CPU sampling (different noise stream from CUDA), so it cross-checks the GPU
numbers' magnitude; it does not replace the formal evaluation.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

import numpy as np
import torch

from data import sha, read_arrays, load_episode
from diffusion import weights_limit
from model import MODELS


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run', type=Path, required=True); p.add_argument('--eval', type=Path)
    p.add_argument('--data', type=Path, required=True); p.add_argument('--frames', type=int, default=20)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    torch.set_num_threads(2)
    checks, failures = {}, []
    def check(name, ok, detail=None):
        checks[name] = {'ok': bool(ok), 'detail': detail}
        if not ok: failures.append(name)

    marker = json.loads((a.run/'train-step.json').read_text())
    check('resumeMarkerHashes', all(sha(a.run/f) == d for f, d in marker['sha256'].items()), {'step': marker['step']})
    receipt = json.loads((a.run/'receipt.json').read_text())
    weights = a.run/'world-weights.npz'; digest = sha(weights)
    check('receiptWeightsHash', receipt.get('weightsSHA256') == digest, digest)
    check('markerWeightsHash', marker['sha256'].get('world-weights.npz') == digest)
    evaluation = None
    if a.eval is not None:
        evaluation = json.loads((a.eval/'receipt.json').read_text())
        check('evaluationWeightsHash', evaluation.get('weightsSHA256') == digest, evaluation.get('weightsSHA256'))
    check('dataManifestHash', receipt.get('dataManifestSHA256') == sha(a.data/'manifest.json'))
    here = Path(__file__).parent
    mismatched = [n for n, d in receipt.get('sourceSHA256', {}).items() if (here/n).exists() and sha(here/n) != d]
    check('trainingSourceMatchesLocal', not mismatched, mismatched)

    family = receipt.get('model', 'diffusion'); model = MODELS[family](receipt['width'])
    spec = {k: (tuple(v.shape), np.float32) for k, v in model.state_dict().items()}
    arrays = read_arrays(weights, spec, weights_limit(model))
    model.load_state_dict({k: torch.from_numpy(v) for k, v in arrays.items()}, strict=True)
    check('weightsFinite', all(np.isfinite(v).all() for v in arrays.values()))
    model.eval()

    manifest = json.loads((a.data/'manifest.json').read_text())
    record = next(r for r in manifest['episodes'] if r['split'] != 'train' and r['branch'] == 'random'
                  and r['steps'] >= 600)
    frames, actions = load_episode(a.data/record['path'], record['sha256'])
    unit = lambda x: torch.from_numpy(x).float().div(127.5).sub(1).permute(0, 1, 4, 2, 3)
    context = unit(frames[None, :4]); errors, hold = [], []
    with torch.no_grad():
        for i in range(a.frames):
            nxt, _ = model(context, torch.from_numpy(actions[3+i][None]), None)
            image = ((nxt[0].permute(1, 2, 0).numpy()+1)*127.5).round().clip(0, 255)
            errors.append(float(np.abs(image - frames[4+i]).mean()))
            hold.append(float(np.abs(frames[3].astype(np.float32) - frames[4+i]).mean()))
            context = torch.cat([context[:, 1:], nxt[:, None]], 1)
    spot = {'segment': record['path'], 'frames': a.frames, 'modelMAE': float(np.mean(errors)),
            'repeatLastMAE': float(np.mean(hold)), 'beatsRepeatLast': float(np.mean(errors)) < float(np.mean(hold))}

    result = {'kind': 'jsnow-colab-run-verification', 'createdUTC': datetime.now(timezone.utc).isoformat(),
              'verdict': 'FAILED' if failures else 'VERIFIED', 'failures': failures, 'checks': checks,
              'model': family, 'steps': receipt.get('steps'), 'weightsSHA256': digest, 'sessions': receipt.get('sessions'),
              'finalLoss': (receipt.get('lossHistory') or [{}])[-1], 'cpuSpotCheck': spot,
              'formalEvaluation': None if evaluation is None else {
                  k: evaluation.get(k) for k in ('status', 'failure', 'qualityGatesPassed', 'heldoutBeatsRepeatLast',
                                                 'heldoutBeatsActionAblations', 'evaluationDevice')},
              'scope': 'integrity + CPU spot check of LibreQuake weights; not GTA, not a phone measurement'}
    a.out.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k: result[k] for k in ('verdict', 'failures', 'steps', 'finalLoss', 'cpuSpotCheck', 'formalEvaluation')}, indent=1))
    raise SystemExit(1 if failures else 0)


if __name__ == '__main__': main()
