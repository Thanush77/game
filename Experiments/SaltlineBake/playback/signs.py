"""SALTLINE: the bend signs taken out of all pictures (25 December 2026). p90_area.py counts them from where a machine's stretch of road begins, so they stood somewhere else in every group of pictures: while the camera turned a sign was
double, half see-through or gone. A sign's sheet is known by its yellow, 8.2 m left or 4.6 m right of the lane's middle, 1 to 2.2 m up, on the two bends; its pieces get the mark 3, which the phone leaves out (Playback.arrange): what lies
behind them is in the pictures already, or in the others.   ASTC_BIN=... python3 signs.py part I N OUT URL PACK [PACK ...]   (every N-th branch from I on)      python3 signs.py join OUT K DIR [DIR ...]   -> OUT/tags-K.bin, .json"""
import sys, os, json, glob, subprocess, shutil, tempfile, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import tags as T
BENDS = ((165, 420, -4.6), (596, 810, 8.2))          # (metres along, from the first of the all-round places; which side)
J = json.load(open(HERE + '/line.json')); LS, LY = np.array(J['car']), np.unwrap(np.array(J['yaw'])); _s = np.arange(0, len(LS) - 1, .02); _i = _s.astype(int); _t = (_s - _i)[:, None]
LP = LS[_i] * (1 - _t) + LS[_i + 1] * _t; LH = LY[_i] * (1 - _t[:, 0]) + LY[_i + 1] * _t[:, 0]
def on_road(p):          # height over the road, how far left of the lane's middle, metres along
    from scipy.spatial import cKDTree
    if not hasattr(on_road, 'tree'): on_road.tree = cKDTree(LP[:, :2])
    d, k = on_road.tree.query(p[:, :2]); k = np.minimum(k, len(LP) - 1); e = p - LP[k]; return e[:, 2], -np.sin(LH[k]) * e[:, 0] + np.cos(LH[k]) * e[:, 1], k * .12
def gone(q, v, W, H, tx, ty, pic):
    n = v['front']; s = q['s'].astype(float); w = np.maximum(q['w0'], 1e-6); m = np.zeros(len(q), bool); found = []; near = np.nonzero((q['w0'] > .0085) & (np.arange(len(q)) < n))[0]
    if len(near) == 0: return m, found
    X = ((q['x'] + s / 2) / W * 2 - 1) * tx; Y = (1 - (q['y'] + s / 2) / H * 2) * ty; d = np.array(v['forward']) + X[:, None] * np.array(v['right']) + Y[:, None] * np.array(v['up']); P = np.array(v['pos']) + d / w[:, None]
    hgt, lat, al = [np.zeros(len(q)) for _ in range(3)]; hgt[near], lat[near], al[near] = on_road(P[near]); ok = np.zeros(len(q), bool); ok[near] = True; im = None
    for a0, a1, c in BENDS:
        I = np.nonzero(ok & (np.abs(lat - c) < .75) & (hgt > .85) & (hgt < 2.25) & (al > a0) & (al < a1))[0]
        if len(I) < 2: continue
        if im is None: im = pic(); sc = im.shape[1] / W
        y = np.minimum(((q['y'][I] + s[I] / 2) * sc).astype(int), im.shape[0] - 1); x = np.minimum(((q['x'][I] + s[I] / 2) * sc).astype(int), im.shape[1] - 1); col = im[y, x, :3].astype(float)
        I = I[(col[:, 2] > 85) & (col[:, 0] < .50 * col[:, 1]) & (col[:, 2] > 1.14 * col[:, 1])]
        if len(I) < 2: continue
        I = I[np.argsort(al[I])]
        for g in np.split(I, np.nonzero(np.diff(al[I]) > 1.6)[0] + 1):
            if len(g) < 2 or hgt[g].max() - hgt[g].min() < .22: continue
            a, far = float(np.median(al[g])), 1 / float(np.median(q['w0'][g])); e = .012 * far; da, dl = np.abs(al - a), np.abs(lat - c); found.append((round(a, 1), c, len(g), round(far)))
            m |= ok & (da < .55 + e) & (dl < .42 + e) & (hgt > 1.0 - e) & (hgt < 2.15 + e); m |= ok & (da < .45 + e) & (dl < .14 + e * .5) & (hgt > .35) & (hgt <= 1.05)          # (the sheet with its frame; the post)
    m &= (q['flag'] & 7) != 2; return m, found          # (the farther half of a square with an edge in it stays: that is what lies behind)
def part(i, n, out, url, packs):
    os.makedirs(out, exist_ok=True); names = []; all_ = subprocess.run(['git', 'ls-remote', url, 'refs/heads/saltline-ringp-*', 'refs/heads/saltline-kmp-*'], capture_output=True, text=True, check=True).stdout.split()[1::2]
    for p in packs: names += sorted(b.split('refs/heads/')[1] for b in all_ if b.split('refs/heads/')[1].rsplit('-', 1)[0] in ('saltline-ringp-' + p, 'saltline-kmp-' + p))
    at, where = 0, {}; astc = os.environ['ASTC_BIN']
    with open('%s/part-%d.bin' % (out, i), 'wb') as f:
        for b in names[i::n]:
            d = tempfile.mkdtemp(); subprocess.run(['git', 'clone', '-q', '--depth', '1', '-b', b, url, d], check=True); ix = glob.glob(d + '/*/index.json')[0]; r = os.path.dirname(ix); K = json.load(open(ix))
            for v in K['views']:
                W, H = v.get('size', K['size']) if isinstance(v.get('size', K.get('size')), list) else K['size']; tx, ty = v.get('tan', (K.get('tanH'), K.get('tanV'))); q = np.fromfile(r + '/%s.q' % v['name'], T.QT)
                def pic(): subprocess.run([astc, '-dl', r + '/%s.astc' % v['name'], d + '/a.png', '-silent'], check=True); return cv2.imread(d + '/a.png')
                m, found = gone(q, v, W, H, tx, ty, pic)
                if m.any(): _, made = T.one((r + '/%s.q' % v['name'], v, W, H, tx, ty)); made[m] = 3; f.write(made.tobytes()); where[v['name']] = [at, len(made)]; at += len(made); print(v['name'], int(m.sum()), found, flush=True)
            shutil.rmtree(d); print(b, len(K['views']), len(where), flush=True)
    json.dump(where, open('%s/part-%d.json' % (out, i), 'w'))
def join(out, k, dirs):
    os.makedirs(out, exist_ok=True); at, where = 0, {}
    with open('%s/tags-%s.bin' % (out, k), 'wb') as f:
        for j in sorted(g for d in dirs for g in glob.glob(d + '/**/part-*.json', recursive=True)):
            b = open(j[:-5] + '.bin', 'rb').read(); f.write(b); w = json.load(open(j)); where.update({n: [a + at, c] for n, (a, c) in w.items()}); at += len(b)
    json.dump(where, open('%s/tags-%s.json' % (out, k), 'w')); print(len(where), 'pictures', at, 'pieces')
if __name__ == '__main__':
    if sys.argv[1] == 'part': part(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5], sys.argv[6:])
    else: join(sys.argv[2], sys.argv[3], sys.argv[4:])
