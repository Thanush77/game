"""Storage-versus-compute test: how well do STORED real frames (zero neural compute) reproduce held-out play?

For held-out LibreQuake frames it measures, at full 160x96 resolution (mean absolute RGB error, 0-255):
  coverage   : the best stored training frame for the true frame (oracle choice = upper bound of any
               state-indexed lookup; says whether the library already contains the view);
  successor  : a causal one-step predictor - find stored frames that look like the PREVIOUS frame, take the one
               whose action matches best, return the frame stored after it;
  repeatLast : previous frame (one step) and holdFirst: first frame of the segment (the formal 30 s bar).
Coverage is repeated with 1/16, 1/4 and all of the library to give the error-versus-storage curve.
LibreQuake only; not GTA; not a phone measurement; teacher-forced, so it is not a closed-loop gameplay result.
"""
import argparse, json
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F

from data import load_episode, sha


def small(frames):
    x = torch.from_numpy(frames).float().permute(0, 3, 1, 2)
    return F.avg_pool2d(x, 4).flatten(1)  # 24x40x3 = 2880 numbers per frame


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, required=True); p.add_argument('--out', type=Path, required=True)
    p.add_argument('--stride', type=int, default=3); p.add_argument('--neighbours', type=int, default=16)
    a = p.parse_args(); torch.set_num_threads(2)
    manifest = json.loads((a.data/'manifest.json').read_text())
    train = [r for r in manifest['episodes'] if r['split'] == 'train']
    test = [r for r in manifest['episodes'] if r['split'] != 'train' and r['branch'] == 'random']

    @lru_cache(maxsize=24)
    def episode(i, held=False):
        r = (test if held else train)[i]
        return load_episode(a.data/r['path'], r['sha256'])

    index, where, acts = [], [], []
    for i in range(len(train)):
        frames, actions = episode(i)
        index.append(small(frames[:-1])); acts.append(torch.from_numpy(actions))
        where += [(i, t) for t in range(len(frames)-1)]          # every stored frame here has a successor
    index = torch.cat(index); acts = torch.cat(acts); where = np.array(where)
    norms = (index*index).sum(1)
    libraries = {'1/16': where[:, 0] % 16 == 0, '1/4': where[:, 0] % 4 == 0, 'all': np.ones(len(where), bool)}

    rows = {k: [] for k in ('coverage:1/16', 'coverage:1/4', 'coverage:all', 'successor', 'repeatLast', 'holdFirst')}
    full = lambda j, plus=0: episode(int(where[j, 0]))[0][int(where[j, 1])+plus].astype(np.float32)
    for s in range(len(test)):
        frames, actions = episode(s, True)
        for t in range(1, len(frames), a.stride):
            truth = frames[t].astype(np.float32)
            q = small(frames[t-1:t+1])                              # [previous, true]
            d = norms[None] - 2*q@index.T                           # squared distance up to a per-query constant
            for name, mask in libraries.items():
                dm = d[1].clone(); dm[torch.from_numpy(~mask)] = float('inf')
                rows['coverage:'+name].append(float(np.abs(full(int(dm.argmin())) - truth).mean()))
            near = d[0].topk(a.neighbours, largest=False).indices
            best = near[(acts[near] - torch.from_numpy(actions[t-1])).abs().sum(1).argmin()]
            rows['successor'].append(float(np.abs(full(int(best), 1) - truth).mean()))
            rows['repeatLast'].append(float(np.abs(frames[t-1].astype(np.float32) - truth).mean()))
            rows['holdFirst'].append(float(np.abs(frames[0].astype(np.float32) - truth).mean()))
    stored = int(len(where)); raw = stored*96*160*3
    result = {'kind': 'jsnow-storage-versus-compute-lookup', 'createdUTC': datetime.now(timezone.utc).isoformat(),
              'dataManifestSHA256': sha(a.data/'manifest.json'), 'sourceSHA256': sha(Path(__file__)),
              'storedFrames': stored, 'storedMinutesAt20Hz': stored/20/60, 'storedRawBytes': raw,
              'heldOutSegments': len(test), 'heldOutFramesScored': len(rows['successor']),
              'meanAbsoluteRGBError': {k: float(np.mean(v)) for k, v in rows.items()},
              'neuralComputePerFrame': 0,
              'scope': 'teacher-forced lookup on LibreQuake 160x96; not closed-loop gameplay, not GTA, not a phone measurement'}
    a.out.mkdir(parents=True, exist_ok=True); (a.out/'receipt.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=1))


if __name__ == '__main__': main()
