"""One kilometre in sections that join: what grows and stands at a metre of the road is the same whichever section shows it.
export_section.mjs throws its dice in the order it walks the road, so a section starting elsewhere grew other plants at the same
place. Here fixed tiles of 300 m are exported (the tile 6060 to 6360, the approved jungle bend, is one of them), each thing belongs to the tile
whose metres it stands in, and a section takes from all tiles what lies within its own reach. The backdrop (hills, clouds, sun)
hangs round one fixed point for the whole kilometre.   python3 tiles.py S0 S1 OUT"""
import json, os, subprocess, sys, bisect, math
S0, S1, OUT = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]; HERE = os.path.dirname(os.path.abspath(__file__)); MARGIN = 80
run = lambda a, b, d: subprocess.run(['node', os.path.join(HERE, 'export_section.mjs'), str(a), str(b), d], check=True, stdout=subprocess.DEVNULL, env=dict(os.environ, KM='1'))
run(S0, S1, OUT); sec = json.load(open(os.path.join(OUT, 'section.json'))); lo, hi = S0 - MARGIN, S1 + MARGIN; got = {k: [] for k in ('items', 'plants', 'palms', 'posts', 'studs', 'boats', 'poles')}
for t in range(5160, 6960, 300):
    if t + 300 <= lo or t >= hi: continue
    d = f'/tmp/tile{t}'; run(t, t + 300, d); T = json.load(open(d + '/section.json')); R = T['route']; a = t - MARGIN
    if t == 6060: hero = T
    # each thing's own number in its tile's list: the parts choose by it which plant of a file stands there (the approved bend keeps its plants)
    n = {}
    for it in T['items']: it['j'] = n.get(it['m'], 0); n[it['m']] = it['j'] + 1
    for j, it in enumerate(T['plants']): it['j'] = j
    def metre(x, y):
        k = min(range(len(R)), key=lambda i: (R[i][0] - x) ** 2 + (R[i][1] - y) ** 2); return a + 5 * k + (x - R[k][0]) * math.cos(R[k][3]) + (y - R[k][1]) * math.sin(R[k][3])
    for key in got:
        for it in T[key]:
            x, y = (it['x'], it['y']) if isinstance(it, dict) else it[:2]; m = metre(x, y)
            if t <= m < t + 300 and lo <= m < hi: got[key].append(it)
if 'hero' not in dir(): run(6060, 6360, '/tmp/tile6060'); hero = json.load(open('/tmp/tile6060/section.json'))
for k, v in got.items(): print(k, len(sec[k]), '->', len(v)); sec[k] = v
sec['far'] = hero['cam']; json.dump(sec, open(os.path.join(OUT, 'section.json'), 'w'))
