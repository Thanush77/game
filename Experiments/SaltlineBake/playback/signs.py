"""SALTLINE: the bend signs taken out of all pictures (25 December 2026). p90_area.py counts them from where a machine's stretch of road begins, so they stood somewhere else in every group of pictures: while the camera turned a sign was
double, half see-through or gone. A sign's sheet is known by its yellow, 8.2 m left or 4.6 m right of the lane's middle, 1 to 2.2 m up, on the two bends; its pieces get the mark 3, which the phone leaves out (Playback.arrange): what lies
behind them is in the pictures already, or in the others.   ASTC_BIN=... python3 signs.py part I N OUT URL PACK [PACK ...]   (every N-th branch from I on)      python3 signs.py join OUT K DIR [DIR ...]   -> OUT/tags-K.bin, .json"""
import sys, os, json, glob, subprocess, shutil, tempfile, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import tags as T
STAND = ((177, 337, -4.6), (607, 795, 8.2))          # (where signs stand at all: one every 20 m)
BENDS = ((165, 420, -4.6), (596, 810, 8.2))          # (metres along, from the first of the all-round places; which side)
J = json.load(open(HERE + '/line.json')); LS, LY = np.array(J['car']), np.unwrap(np.array(J['yaw'])); _s = np.arange(0, len(LS) - 1, .02); _i = _s.astype(int); _t = (_s - _i)[:, None]
LP = LS[_i] * (1 - _t) + LS[_i + 1] * _t; LH = LY[_i] * (1 - _t[:, 0]) + LY[_i + 1] * _t[:, 0]
def on_road(p):          # height over the road, how far left of the lane's middle, metres along
    from scipy.spatial import cKDTree
    if not hasattr(on_road, 'tree'): on_road.tree = cKDTree(LP[:, :2])
    d, k = on_road.tree.query(p[:, :2]); k = np.minimum(k, len(LP) - 1); e = p - LP[k]; return e[:, 2], -np.sin(LH[k]) * e[:, 0] + np.cos(LH[k]) * e[:, 1], k * .12
def plate(f): return f[4] > .2 and f[5] > .13 and f[6] < .42 + .002 * f[3] and f[7] > .22          # (yellow, enough of it, deep yellow, not a scrap: leaves come to 0.02)
def gone(q, v, W, H, tx, ty, pic, phase=None):
    n = v['front']; s = q['s'].astype(float); w = np.maximum(q['w0'], 1e-6); m = np.zeros(len(q), bool); found = []; near = np.nonzero((q['w0'] > .0085) & (np.arange(len(q)) < n))[0]
    if len(near) == 0: return m, found
    X = ((q['x'] + s / 2) / W * 2 - 1) * tx; Y = (1 - (q['y'] + s / 2) / H * 2) * ty; d = np.array(v['forward']) + X[:, None] * np.array(v['right']) + Y[:, None] * np.array(v['up']); P = np.array(v['pos']) + d / w[:, None]
    hgt, lat, al = [np.zeros(len(q)) for _ in range(3)]; hgt[near], lat[near], al[near] = on_road(P[near]); ok = np.zeros(len(q), bool); ok[near] = True; im = None
    for a0, a1, c in BENDS:
        I = np.nonzero(ok & (np.abs(lat - c) < .75) & (hgt > .85) & (hgt < 2.25) & (al > a0) & (al < a1))[0]
        if len(I) < 2: continue
        if im is None: im = pic(); sc = im.shape[1] / W
        y = np.minimum(((q['y'][I] + s[I] / 2) * sc).astype(int), im.shape[0] - 1); x = np.minimum(((q['x'][I] + s[I] / 2) * sc).astype(int), im.shape[1] - 1); col = im[y, x, :3].astype(float)
        yel = np.zeros(len(q), bool); yel[I] = (col[:, 2] > 85) & (col[:, 0] < .50 * col[:, 1]) & (col[:, 2] > 1.14 * col[:, 1]); bg = np.zeros(len(q)); bg[I] = col[:, 0] / np.maximum(col[:, 1], 1); I = I[yel[I]]
        if len(I) < 2: continue
        I = I[np.argsort(al[I])]
        for g in np.split(I, np.nonzero(np.diff(al[I]) > 1.6)[0] + 1):
            # where a plate could be: the 0.25 m of road with the most yellow; its squares there, how much of them is yellow, how flat, how blue the yellow
            ar = s[g] ** 2; best = max(range(len(g)), key=lambda k: ar[np.abs(al[g] - al[g[k]]) < .13 + .008 / q['w0'][g[k]]].sum()); far = 1 / float(q['w0'][g[best]]); e = .012 * far; h = g[np.abs(al[g] - al[g[best]]) < .13 + .008 * far]
            if len(h) < 2: continue
            a = float(np.average(al[h], weights=s[h] ** 2)); da, dl = np.abs(al - a), np.abs(lat - c); box = ok & (da < .55 + e) & (dl < .32) & (hgt > 1.15) & (hgt < 1.98)
            size = .45 * (W / 2 / tx / far) ** 2; share = float((s[h] ** 2).sum() / max((s[box] ** 2).sum(), 1)); seen = float((s[h] ** 2).sum() / size); found.append([round(a, 2), c, len(h), round(far, 1), round(share, 2), round(seen, 2), round(float(np.median(bg[h])), 2), round(float(hgt[h].max() - hgt[h].min()), 2)])
            if not plate(found[-1]) or (phase is not None and abs((a - phase + 10) % 20 - 10) > .7 + e): continue
            m |= ok & (da < .30 + e) & (dl < .36 + e) & (hgt > 1.1 - e) & (hgt < 2.02 + e); m |= ok & (da < .30 + e) & (dl < .10 + e * .5) & (hgt > .35) & (hgt <= 1.15)          # (the sheet with its frame; the post)
    m &= (q['flag'] & 7) != 2; return m, found          # (the farther half of a square with an edge in it stays: that is what lies behind)
def out_at(q, v, W, H, tx, ty, at, pic=None, near=()):          # (near: plates of the neighbouring machines, whose pieces a picture may have borrowed: of those only what is yellow)          # the pieces of the plates and posts that stand at `at` [[metres along, side], ...]
    n = v['front']; s = q['s'].astype(float); w = np.maximum(q['w0'], 1e-6); m = np.zeros(len(q), bool); I = np.nonzero(q['w0'] > .0055)[0]          # (both layers, and the farther halves of edge squares: a sign behind leaves is in those; their depth says what they are)
    if len(I) == 0: return m
    X = ((q['x'][I] + s[I] / 2) / W * 2 - 1) * tx; Y = (1 - (q['y'][I] + s[I] / 2) / H * 2) * ty; d = np.array(v['forward']) + X[:, None] * np.array(v['right']) + Y[:, None] * np.array(v['up']); hgt, lat, al = on_road(np.array(v['pos']) + d / w[I][:, None]); e = .012 / w[I]
    yel = np.zeros(len(I), bool)
    if pic is not None and any((np.abs(al - a) < 3).any() for a, c in list(at) + list(near)):          # (pieces of pure sign yellow close by whose depth is a mixture with a leaf's)
        for F, im in ((I < n, pic()), (I >= n, pic('-b'))):          # (what is seen, and what lies behind it, on its own picture)
            if im is None or not F.any(): continue
            sc = im.shape[1] / W; k = I[F]; y = np.minimum(((q['y'][k] + s[k] / 2) * sc).astype(int), im.shape[0] - 1); x = np.minimum(((q['x'][k] + s[k] / 2) * sc).astype(int), im.shape[1] - 1); col = im[y, x, :3].astype(float)
            yel[F] = (col[:, 2] > 85) & (col[:, 0] < .36 * col[:, 1]) & (col[:, 2] > 1.16 * col[:, 1]) & (col[:, 2] < 1.7 * col[:, 1])
    for a, c in near: m[I[yel & (np.abs(al - a) < .3 + e) & (np.abs(lat - c) < .4 + e) & (hgt > 1.1 - e) & (hgt < 2.02 + e)]] = True
    for a, c in at: m[I[yel & (np.abs(al - a) < .9 + 2.5 * e) & (np.abs(lat - c) < .7 + 2 * e) & (hgt > .95 - e) & (hgt < 2.2 + 2 * e)]] = True
    for a, c in at: da, dl = np.abs(al - a), np.abs(lat - c); m[I[(da < .26 + e) & (((dl < .36 + e) & (hgt > 1.1 - e) & (hgt < 2.02 + e)) | ((dl < .10 + e * .5) & (hgt > .35) & (hgt <= 1.15)))]] = True
    return m
def part(i, n, out, url, packs):
    os.makedirs(out, exist_ok=True); names = []; all_ = subprocess.run(['git', 'ls-remote', url, 'refs/heads/saltline-ringp-*', 'refs/heads/saltline-kmp-*'], capture_output=True, text=True, check=True).stdout.split()[1::2]
    for p in packs: names += sorted(b.split('refs/heads/')[1] for b in all_ if b.split('refs/heads/')[1].rsplit('-', 1)[0] in ('saltline-ringp-' + p, 'saltline-kmp-' + p))
    at, where, seen = 0, {}, {}; AT = json.load(open(HERE + '/signs.json')) if os.path.exists(HERE + '/signs.json') else None; astc = os.environ['ASTC_BIN']
    with open('%s/part-%d.bin' % (out, i), 'wb') as f:
        for b in names[i::n]:
            d = tempfile.mkdtemp(); subprocess.run(['git', 'clone', '-q', '--depth', '1', '-b', b, url, d], check=True); ix = glob.glob(d + '/*/index.json')[0]; r = os.path.dirname(ix); K = json.load(open(ix))
            for v in K['views']:
                W, H = v.get('size', K['size']) if isinstance(v.get('size', K.get('size')), list) else K['size']; tx, ty = v.get('tan', (K.get('tanH'), K.get('tanV'))); q = np.fromfile(r + '/%s.q' % v['name'], T.QT)
                def pic(layer=''):
                    if not os.path.exists(r + '/%s%s.astc' % (v['name'], layer)): return None
                    subprocess.run([astc, '-dl', r + '/%s%s.astc' % (v['name'], layer), d + '/a.png', '-silent'], check=True); return cv2.imread(d + '/a.png')
                ph = None if AT is None else AT.get('road') if v['name'][0] == 'v' else AT.get(v['name'])          # (from which metre its machine counted: signs.json; nothing: the first round)
                _, found = gone(q, v, W, H, tx, ty, pic); m = np.zeros(len(q), bool)
                stand = lambda ph: [[p - .07 + 20 * k, c] for p in ph for a0, a1, c in STAND for k in range(-1, 50) if a0 < p + 20 * k < a1]
                if ph: m = out_at(q, v, W, H, tx, ty, stand(ph), pic, stand(AT['near'].get(str(int(v['name'][2:]) // 100 - 5436), []) if v['name'][0] == 'r' else []))
                found = [f + [bool(ph) and min(abs((f[0] - p + 10) % 20 - 10) for p in ph) < .3 + .012 * f[3]] for f in found if plate(f)]
                if found: seen[v['name']] = [b, v['pos'], found]
                if m.any(): _, made = T.one((r + '/%s.q' % v['name'], v, W, H, tx, ty)); made[m] = 3; f.write(made.tobytes()); where[v['name']] = [at, len(made)]; at += len(made); print(v['name'], int(m.sum()), found, flush=True)
            shutil.rmtree(d); print(b, len(K['views']), len(where), flush=True)
    json.dump(where, open('%s/part-%d.json' % (out, i), 'w')); json.dump(seen, open('%s/seen-%d.json' % (out, i), 'w'))
def join(out, k, dirs):
    os.makedirs(out, exist_ok=True); at, where = 0, {}
    with open('%s/tags-%s.bin' % (out, k), 'wb') as f:
        for j in sorted(g for d in dirs for g in glob.glob(d + '/**/part-*.json', recursive=True)):
            b = open(j[:-5] + '.bin', 'rb').read(); f.write(b); w = json.load(open(j)); where.update({n: [a + at, c] for n, (a, c) in w.items()}); at += len(b)
    json.dump(where, open('%s/tags-%s.json' % (out, k), 'w')); seen = {}; [seen.update(json.load(open(g))) for d in dirs for g in glob.glob(d + '/**/seen-*.json', recursive=True)]; json.dump(seen, open('%s/seen.json' % out, 'w')); print(len(where), 'pictures', at, 'pieces')
if __name__ == '__main__':
    if sys.argv[1] == 'part': part(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5], sys.argv[6:])
    else: join(sys.argv[2], sys.argv[3], sys.argv[4:])
