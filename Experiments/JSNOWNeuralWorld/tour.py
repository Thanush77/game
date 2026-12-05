#!/usr/bin/env python3
"""A walking tour through the stored views of a level package, for the phone's streaming test.
  tour.py PACKAGE.jsnw OUT-poses.json [most cell-to-cell moves, default 1500]
Moves only between neighbouring stored views whose connecting line is open; steps are 32 units or less."""
import json, sys, itertools
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent)); import pack as P

pk = P.Pack(sys.argv[1]); limit = int(sys.argv[3]) if len(sys.argv) > 3 else 1500; keys = set(pk.cells); pos = lambda k: np.array(k, float)*pk.grid
steps = sorted((d for d in itertools.product((-1, 0, 1), repeat=3) if any(d)), key=lambda d: sum(abs(x) for x in d))
linked = lambda a, b: all(pk.is_open(pos(a) + (pos(b)-pos(a))*t) for t in np.linspace(0, 1, 17))
def tour(start):
    seen = {start}; walk = [start]; stack = [start]
    while stack and len(walk) < limit:
        k = stack[-1]; nxt = None
        for d in steps:
            n = (k[0]+d[0], k[1]+d[1], k[2]+d[2])
            if n in keys and n not in seen and linked(k, n): nxt = n; break
        if nxt is None:
            stack.pop()
            if stack: walk.append(stack[-1])
        else: seen.add(nxt); stack.append(nxt); walk.append(nxt)
    return seen, walk
# Start at the stored view nearest the level's start whose tour reaches a good part of the level (some views sit in small closed-off pockets).
seen, walk = set(), []
for start in sorted(keys, key=lambda k: np.linalg.norm(pos(k)-np.array(pk.h['eye'])))[:40]:
    s2, w2 = tour(start)
    if len(s2) > len(seen): seen, walk = s2, w2
    if len(seen) > len(keys)//3: break
path = []
for a, b in zip(walk, walk[1:]):
    pa, pb = pos(a), pos(b); yaw = float(np.degrees(np.arctan2(pb[1]-pa[1], pb[0]-pa[0]))) if (pa[:2] != pb[:2]).any() else (path[-1]['angles'][1] if path else 0.)
    parts = max(1, int(np.ceil(np.linalg.norm(pb-pa)/32)))
    path += [{'origin': (pa + (pb-pa)*j/parts).tolist(), 'angles': [0., yaw, 0.]} for j in range(parts)]
Path(sys.argv[2]).write_text(json.dumps({'viewRows': 152, 'pixelAspect': 5/6, 'eyeHeight': 0, 'poses': path[::max(1, len(path)//12)][:12], 'path': path,
                                         'note': 'synthetic tour through %d of %d stored views; %d moves' % (len(seen), len(keys), len(walk)-1)}))
print('stored views visited', len(seen), 'of', len(keys), '; path poses', len(path))
