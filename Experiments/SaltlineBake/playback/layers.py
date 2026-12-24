"""SALTLINE playback, layers: cuts the cloud's views into pieces with a second picture behind them, and draws them as the phone does.
  python3 layers.py pack FOLDER OUT [WORKERS]    v*.jpg/png + v*.z.npz (full depth) -> OUT/NAME.quads, NAME-back.png, index parts
  python3 layers.py test FOLDER OUT              every held-out frame t* against the phone's picture
  python3 layers.py frame FOLDER OUT S SIDE UP FILE
See layers.c for what a piece is; README.md, 'Layers', for the whole."""
import numpy as np, cv2, json, os, sys, glob, math, ctypes, subprocess, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); SO = '/tmp/layers2-%s.so' % hashlib.md5(open(os.path.join(HERE, 'layers.c'), 'rb').read()).hexdigest()[:10]
if not os.path.exists(SO): subprocess.run(['gcc', '-O3', '-march=native', '-ffast-math', '-fopenmp', '-shared', '-fPIC', os.path.join(HERE, 'layers.c'), '-o', SO, '-lm'], check=True)
L = ctypes.CDLL(SO); P = lambda a: a.ctypes.data_as(ctypes.c_void_p); F = ctypes.c_float
QT = np.dtype([('x', '<u2'), ('y', '<u2'), ('s', '<u2'), ('flag', '<u2'), ('w0', '<f4'), ('wx', '<f4'), ('wy', '<f4')])
LN = math.log(40000.0); STEP = 3.0; SIDE = float(os.environ.get('PB_SIDE', '0.35')); TOL = float(os.environ.get('PB_TOL', '1.2')); JUMP = 1.12
CONF = (0.004, 0.0005); KEEP = 0.03; T0, T1 = [float(x) for x in os.environ.get('PB_MIX', '0.0 0.6').split()]
SOFT = os.environ.get('PB_SOFT', '') == '1'          # soft edges (matte in layers.c; Playback.swift draws them with "soft": 1 in index.json)
SMALL = int(os.environ.get('PB_SMALL', '8')); BSMALL = int(os.environ.get('PB_BSMALL', '16'))
def inv_depth(q): return np.where(q == 0, 0.0, 2.0 * np.exp(-(q.astype(np.float32) - 1.0) / 65534.0 * LN)).astype(np.float32)
def quads(w, use, f, big=64, small=8, tol=TOL, side=SIDE, near=None):
    w = np.ascontiguousarray(w, np.float32); H, W = w.shape; cap = 600000; q = np.zeros(cap, QT); u = None if use is None else np.ascontiguousarray(use, np.uint8)
    n = L.quads(P(w), None if u is None else P(u), W, H, F(f), F(STEP), F(side), F(tol), F(JUMP), big, small, P(q), cap, None if near is None else P(near)); assert n <= cap; return q[:n].copy()
class Views:
    def __init__(s, d):
        s.d = d; M = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(d, '[vt]*.json')))]
        # (views of several sections: each section counts its metres from its own start, the name holds the road's own: PB_BASE is the metre that becomes 0)
        if os.environ.get('PB_BASE'):
            for m in M:
                if m.get('kind') == 'view': m['s'] = int(m['name'][1:]) / 100.0 - float(os.environ['PB_BASE'])
        s.v = sorted([m for m in M if m.get('kind') == 'view'], key=lambda m: m['s']); s.t = [m for m in M if m.get('kind') == 'test']; s.c = {}
        s.W, s.H = s.v[0]['size']; s.f = s.W / 2 / s.v[0]['tanH']
    def depth(s, k):
        n = os.path.join(s.d, s.v[k]['name'])
        if k in s.c: return s.c[k]
        if os.path.exists(n + '.z.npz'):
            w = s.raw(k)
            # an outline's pixels hold both colours but one depth: they go with the nearer thing (else a thread of its colour stays behind)
            d = cv2.dilate(w, np.ones((3, 3), np.uint8)); d = np.where(d > w * JUMP + 1e-4, d, w)
            if os.environ.get('PB_CLEAN'):          # specks of a leaf no wider than a pixel or two go with what is round them (fewer loose dots at palm edges, 6 % fewer pieces)
                m = cv2.medianBlur(d, 5); d = np.where(np.abs(d - m) > 0.12 * np.maximum(d, m) + 1e-4, m, d)
            s.c[k] = d; return s.c[k]
        g = s.v[k]['grid']; q = np.fromfile(n + '.d16', np.uint16).reshape(g[1], g[0]); return cv2.resize(inv_depth(q), (s.W, s.H), interpolation=cv2.INTER_NEAREST)
    def raw(s, k):
        '''1/z as rendered; with PB_CLUMP='radius band' the blades of a clump at one depth (layers.c clump)'''
        n = os.path.join(s.d, s.v[k]['name']) + '.z.npz'; z = np.load(n); w = inv_depth(z['q']); c = os.environ.get('PB_CLUMP')
        if c and 'k' in z.files: r, b = c.split(); o = np.zeros_like(w); L.lonely(P(w), P(np.ascontiguousarray(z['k'])), w.shape[1], w.shape[0], P(o)); w = o; o = np.zeros_like(w); L.clump(P(w), P(np.ascontiguousarray(z['k'])), w.shape[1], w.shape[0], int(r), F(float(b)), 3, P(o)); w = o
        return w
    def pure(s, k):
        '''255 where a pixel and all round it show one surface'''
        if (k, 'p') not in s.c: w = s.raw0(k); s.c[k, 'p'] = np.where(cv2.dilate(w, np.ones((3, 3), np.uint8)) > cv2.erode(w, np.ones((3, 3), np.uint8)) * JUMP + 1e-4, 0, 255).astype(np.uint8)
        return s.c[k, 'p']
    def raw0(s, k): return inv_depth(np.load(os.path.join(s.d, s.v[k]['name']) + '.z.npz')['q'])
    def kind(s, k):
        f = os.path.join(s.d, s.v[k]['name'] + '.z.npz')
        if not os.path.exists(f): return None
        z = np.load(f); return z['k'] if 'k' in z.files else None
    def pic(s, k):
        n = os.path.join(s.d, s.v[k]['name']); return cv2.imread(n + '.png' if os.path.exists(n + '.png') else n + '.jpg')
def axes(m, up='upv'): return np.stack([np.array(m['right']), -np.array(m.get('upv', m.get('up'))), np.array(m['forward'])])       # rows: right, down, forward
def between(src, dst):
    A, D = axes(src), axes(dst); return np.ascontiguousarray(D @ A.T, np.float32), np.ascontiguousarray(D @ (np.array(src['pos']) - np.array(dst['pos'])), np.float32)
def paint(lists, VW, VH, vf, src, dst, f, W, H, grow=0.75):
    """lists: [(quads, what, scale of its picture coordinates)]; returns 1/z, uv in the view's full picture, what"""
    zb = np.zeros((H, W), np.float32); uv = np.zeros((H, W, 2), np.float32); what = np.zeros((H, W), np.uint8); M, t = between(src, dst)
    for q, k, *m in lists:
        m = m[0] if m else None
        if len(q): L.draw(P(q), len(q), VW, VH, F(vf), P(M), P(t), F(f), W, H, F(grow), k, None if m is None else P(m), P(zb), P(uv), P(what))
    return zb, uv, what
def sample(im, uv, W, H):
    return cv2.remap(im, (uv[..., 0] * (im.shape[1] / W) - 0.5).astype(np.float32), (uv[..., 1] * (im.shape[0] / H) - 0.5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
def pushpull(v, m):
    """fills where m is 0 from what is round it (pyramid of weighted means)"""
    v = v.astype(np.float32); m = m.astype(np.float32); one = v.ndim == 2
    if one: v = v[..., None]
    lv = [(v * m[..., None], m)]
    while min(lv[-1][1].shape) > 2:
        a, b = lv[-1]; h, w = b.shape; H2, W2 = (h + 1) // 2, (w + 1) // 2; a2 = np.zeros((H2, W2, a.shape[2]), np.float32); b2 = np.zeros((H2, W2), np.float32)
        for dy in (0, 1):
            for dx in (0, 1):
                p, r = a[dy::2, dx::2], b[dy::2, dx::2]; a2[:p.shape[0], :p.shape[1]] += p; b2[:r.shape[0], :r.shape[1]] += r
        k = np.minimum(1, 1 / np.maximum(b2, 1e-6)); lv.append((a2 * k[..., None], b2 * k))
    out = lv[-1][0] / np.maximum(lv[-1][1], 1e-6)[..., None]
    for a, b in lv[-2::-1]:
        up = cv2.resize(out, (b.shape[1], b.shape[0]), interpolation=cv2.INTER_LINEAR); up = up[..., None] if up.ndim == 2 else up; out = a + up * (1 - b[..., None])
    return out[..., 0] if one else out
def erode(w, r): return cv2.erode(w, np.ones((2 * r + 1, 2 * r + 1), np.uint8))
def pack(V, k, out):
    m = V.v[k]; W, H, f = V.W, V.H, V.f; w = V.depth(k); pic = V.pic(k); near = np.zeros((H, W), np.uint8); front = quads(w, None, f, small=SMALL, near=near); front = front[np.argsort(front['flag'] > 0, kind='stable')]; rgba = None
    if SOFT:
        q = front[front['flag'] > 0]; d = np.zeros((H + 1, W + 1), np.int32); x0, y0 = q['x'].astype(int), q['y'].astype(int); x1, y1 = np.minimum(x0 + q['s'], W), np.minimum(y0 + q['s'], H)
        for a, b, g in ((y0, x0, 1), (y1, x0, -1), (y0, x1, -1), (y1, x1, 1)): np.add.at(d, (a, b), g)
        near[d.cumsum(0).cumsum(1)[:H, :W] == 0] = 0          # (only a square with an edge in it has a nearer and a farther half)
        rgba = np.zeros((H, W, 4), np.uint8); alone = np.zeros((H, W), np.uint8); under = np.zeros((H, W, 4), np.uint8); L.matte(P(V.raw(k)), P(np.ascontiguousarray(w)), P(near), P(np.ascontiguousarray(pic)), W, H, F(JUMP), P(rgba), P(alone), P(under))
        ii = cv2.integral((rgba[..., 3] < 250).astype(np.uint8)); x0, y0 = front['x'].astype(int), front['y'].astype(int); x1, y1 = np.minimum(x0 + front['s'] + 1, W), np.minimum(y0 + front['s'] + 1, H); x0, y0 = np.maximum(x0 - 1, 0), np.maximum(y0 - 1, 0)          # (and the pixel round it: a piece is drawn a little larger than its square, and one of these kinds keeps to its own pixels)
        front['flag'] |= ((front['flag'] == 0) & (ii[y1, x1] - ii[y0, x1] - ii[y1, x0] + ii[y0, x0] > 0)).astype(np.uint16); front = front[np.argsort(front['flag'] > 0, kind='stable')]          # (a square all of one thing with its outline in it is drawn as a nearer half too)
    # ---- what lies behind, at half size. Behind(p): the picture has something farther within the way p travels before the next view
    hw, hh = W // 2, H // 2; w2 = cv2.erode(w, np.ones((2, 2), np.uint8))[::2, ::2][:hh, :hw]; near2 = cv2.dilate(w, np.ones((2, 2), np.uint8))[::2, ::2][:hh, :hw]
    yy, xx = np.mgrid[0:hh, 0:hw]; K = (np.hypot(xx - hw / 2, yy - hh / 2) * STEP + f / 2 * SIDE).astype(np.float32)
    need = np.zeros((hh, hw), np.uint8); far = near2.copy()
    for r in (3, 6, 12, 24, 40):
        mn = erode(w2, r); mv = K * (near2 - mn); hit = (near2 > mn * JUMP + 1e-4) & (mv > r * 0.5) | ((r == 3) & (near2 > mn * JUMP + 1e-4)); need |= hit.astype(np.uint8); far = np.where(hit, mn, far)
    mn = erode(w2, 6); isfar = near2 <= np.minimum(far, np.where(need > 0, mn, far)) * 1.35 + 1e-4           # these pixels belong to what lies behind
    isfar &= (need > 0) | (near2 <= w2 * JUMP + 1e-4); bw = pushpull(np.where(isfar, w2, 0), isfar); bw = np.where(isfar, w2, np.minimum(bw, near2)); bw = np.where(bw < 2e-4, 0, bw)
    small = cv2.resize(pic, (hw, hh), interpolation=cv2.INTER_AREA)
    if SOFT:          # its colours only from pixels that show nothing else (no thread of the leaf in front stays on the sky behind it), and under an outline what matte found there
        pad = ((alone > 0) & (np.abs(w - np.repeat(np.repeat(bw, 2, 0), 2, 1)[:H, :W]) < 0.2 * w + 1e-4)).astype(np.float32) if (hh * 2, hw * 2) == (H, W) else (alone > 0).astype(np.float32); un = (under[..., 3] == 255).astype(np.float32); half = lambda i: cv2.resize(i, (hw, hh), interpolation=cv2.INTER_AREA)
        m1, m2 = half(pad), half(un); c1, c2 = half(pic.astype(np.float32) * pad[..., None]), half(under[..., :3].astype(np.float32) * un[..., None]); clean = isfar & (m1 > 0.2); edge2 = (m2 > 0.2) & ~clean
        small = np.where(clean[..., None], c1 / np.maximum(m1, 1e-3)[..., None], np.where(edge2[..., None], c2 / np.maximum(m2, 1e-3)[..., None], small)); isfar = clean | edge2
    col = np.where(isfar[..., None], small, 0).astype(np.float32); known = isfar.astype(np.uint8)
    lost = (need > 0) & ~isfar                 # behind something: what do the neighbours see there?
    for j in (k + 1, k + 2, k - 1, k + 3, k - 2):
        if not 0 <= j < len(V.v) or not lost.any(): continue
        fj, nj = V.fronts[j]
        z, uv, what = paint([(fj, 1, nj)], W, H, f, V.v[j], m, f / 2, hw, hh); ok = lost & (what > 0) & (np.abs(z - bw) < 0.18 * bw + 2e-3) & (z < near2 * 0.95)
        # not a pixel off the picture's rim, which is smeared
        ok &= (uv[..., 0] > 4) & (uv[..., 0] < W - 4) & (uv[..., 1] > 4) & (uv[..., 1] < H - 4)
        if SOFT: ok &= sample(V.pure(j), uv, W, H) > 200          # (and not one that shows two things)
        c = sample(V.pic(j), uv, W, H); col[ok] = c[ok]; bw = np.where(ok, z, bw); known[ok] = 1; lost &= ~ok; seen = known
    # (the ring, ring.py: pictures taken from other places round the car. Of all they show behind the near thing, the nearest surface: it is really there)
    if getattr(V, 'others', None):
        away = (need > 0) & ~((isfar) & (known > 0)); zs, cs = [], []
        for (oq, onear, om, opic) in V.others:
            z, uv, what = paint([(oq, 1, onear)], W, H, f, om, m, f / 2, hw, hh); ok = away & (what > 0) & (z < near2 * 0.93) & (uv[..., 0] > 4) & (uv[..., 0] < W - 4) & (uv[..., 1] > 4) & (uv[..., 1] < H - 4)
            zs.append(np.where(ok, np.maximum(z, 1e-6), 9.0)); cs.append(sample(opic, uv, W, H))
        # (several see something there: the farthest but one: a whole background in one piece, not single leaves and walls at depths of their own)
        Z = np.stack(zs); C = np.stack(cs); n = (Z < 8).sum(0); od = np.argsort(Z, 0); pick = np.take_along_axis(od, np.where(n >= 4, n - 2, np.maximum(n - 1, 0))[None], 0); best = np.where(n > 0, np.take_along_axis(Z, pick, 0)[0], 0).astype(np.float32); bc = np.take_along_axis(C, pick[..., None], 0)[0]
        got = best > 0; col[got] = bc[got]; bw = np.where(got, best, bw); known[got] = 1; lost = (need > 0) & (known == 0)
        # what is still not known: as deep as what is known round it
        g = pushpull(np.where(known > 0, bw, 0), known); bw = np.where((need > 0) & (known == 0), np.minimum(g, near2 * 0.95), bw)
        # specks of single leaves among it would stand there as little plates: evened out
        k9 = lambda a: cv2.medianBlur(a.astype(np.float32), 5); m9 = (need > 0) & ~isfar; bw = np.where(m9, k9(k9(bw)), bw); bw = np.where((need > 0) & ~isfar, np.minimum(bw, near2 * 0.96), bw); c9 = pushpull(col, known); c9 = np.dstack([cv2.medianBlur(c9[..., q].clip(0, 255).astype(np.uint8), 5) for q in range(3)]); col = np.where((m9 & (known > 0))[..., None], c9, col)
    fill = pushpull(col, known); col = np.where(known[..., None] > 0, col, fill)
    grown = cv2.dilate(need, np.ones((9, 9) if SOFT else (5, 5), np.uint8)); b8 = col.clip(0, 255).astype(np.uint8)
    if SOFT:          # the outline's own colour once more, so that it and what now lies behind it give the picture back
        b1 = cv2.resize(b8, (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32); al = rgba[..., 3].astype(np.float32) / 255; e = (al > 0) & (al < 1); d = pic[e].astype(np.float32) - b1[e]; K5 = np.ones((int(os.environ.get('PB_K', '5')),) * 2, np.uint8); hi, dn = cv2.dilate(pic, K5)[e].astype(np.float32), cv2.erode(pic, K5)[e].astype(np.float32); lo = np.where(d > 0, d / np.maximum(np.maximum(hi, pic[e]) - b1[e], np.abs(d) + 1e-3), -d / np.maximum(b1[e] - np.minimum(dn, pic[e]), np.abs(d) + 1e-3)).max(-1); ae = np.clip(np.maximum(al[e], lo), 0.06, 1); rgba[e] = np.concatenate([(b1[e] + d / ae[:, None]).clip(0, 255), ae[:, None] * 255], 1) + 0.5
    if SOFT: grown = None          # (everywhere: where two pieces part there is always something under them, never a black pixel)
    back = quads(bw, grown, f / 2, small=BSMALL // 2, big=32, tol=TOL * 1.0, side=SIDE)
    for n in ('x', 'y', 's'): back[n] *= 2
    back['wx'] /= 2; back['wy'] /= 2
    if getattr(V, 'others', None) is not None and SOFT:          # (a soft pack has something behind every place; under that a sheet as far off as the sky)
        gx, gy = np.meshgrid(np.arange(0, W, 128), np.arange(0, H, 128)); sky = np.zeros(gx.size, QT); sky['x'], sky['y'], sky['s'] = gx.ravel(), gy.ravel(), 128; ncur = len(sky); back = np.concatenate([back, sky])
    elif getattr(V, 'others', None) is not None:          # and behind everything a coarse curtain, so that no place is ever empty
        cb = cv2.erode(np.where(bw < 2e-4, 2e-4, bw), np.ones((25, 25), np.uint8)); cb = cv2.GaussianBlur(cb, (0, 0), 12) * 0.9
        # (its colour, seen only where nothing else is drawn: that of the far things alone, no leaf's or trunk's among them)
        farw = cv2.erode(w2, np.ones((41, 41), np.uint8)); own = ((grown == 0) & (near2 <= farw * 1.6 + 1e-3)) | ((grown > 0) & (known > 0)); cc = pushpull(np.where(own[..., None], col, 0), own.astype(np.uint8)); b8 = np.where((grown > 0)[..., None], b8, cc.clip(0, 255).astype(np.uint8))
        cur = quads(cb, None, f / 2, small=16, big=32, tol=TOL * 3, side=SIDE)
        # (only where the picture there is the far thing's own: a wall's colour at the sea's depth would be a dark plate over the water)
        same = ((bw < cb * 1.9 + 3e-3) & (known > 0)).astype(np.float32); ij = cv2.integral(same); cx0, cy0, cs = cur['x'].astype(int), cur['y'].astype(int), cur['s'].astype(int); cx1, cy1 = np.minimum(cx0 + cs, hw), np.minimum(cy0 + cs, hh)
        cur = cur[(ij[cy1, cx1] - ij[cy0, cx1] - ij[cy1, cx0] + ij[cy0, cx0]) > 0.97 * (cx1 - cx0) * (cy1 - cy0)]
        for n in ('x', 'y', 's'): cur[n] *= 2
        cur['wx'] /= 2; cur['wy'] /= 2
        # last of all a sheet as far off as the sky: what is still open shows the colour that lies that way, never nothing
        gx, gy = np.meshgrid(np.arange(0, W, 128), np.arange(0, H, 128)); sky = np.zeros(gx.size, QT); sky['x'], sky['y'], sky['s'] = gx.ravel(), gy.ravel(), 128; cur = np.concatenate([cur, sky])
        ncur = len(cur); back = np.concatenate([back, cur])
    else: ncur = 0
    kn = known.astype(np.float32); ii = cv2.integral(kn)       # each piece: seen by some view (3), or made up (4)
    x0, y0, s0 = back['x'] // 2, back['y'] // 2, back['s'] // 2; x1, y1 = np.minimum(x0 + s0, hw), np.minimum(y0 + s0, hh)
    back['flag'] = np.where((ii[y1, x1] - ii[y0, x1] - ii[y1, x0] + ii[y0, x0]) > 0.5 * (x1 - x0) * (y1 - y0), 3, 4)
    if ncur: back['flag'][-ncur:] = 4
    kd = V.kind(k)
    if kd is not None:          # what the wind (1) and the water (2) move
        x0, y0 = front['x'].astype(int), front['y'].astype(int); x1, y1 = np.minimum(x0 + front['s'], W), np.minimum(y0 + front['s'], H); fl0 = front['flag'].copy()
        def share(part): ii = cv2.integral(part.astype(np.uint8)).astype(np.int64); return ii[y1, x1] - ii[y0, x1] - ii[y1, x0] + ii[y0, x0]
        tag = np.zeros(len(front), np.uint16)
        for fl, part in ((0, np.ones((H, W), bool)), (1, near == 2), (2, near == 1)):
            tot = share(part)
            for v in (1, 2): tag = np.where((fl0 == fl) & (share(part & (kd == v)) * 2 > tot), v, tag)
        front['flag'] = fl0 | (tag << 3).astype(np.uint16); print('  the wind moves %d pieces, the water %d' % ((tag == 1).sum(), (tag == 2).sum()))
    n = os.path.join(out, m['name']); front.tofile(n + '.front'); back.tofile(n + '.back'); cv2.imwrite(n + '-back.png', b8); cv2.imwrite(n + '-near.png', np.where(near == 1, 0, 255).astype(np.uint8))
    if SOFT: cv2.imwrite(n + '-rgba.png', rgba)
    json.dump(dict(m, front=len(front), edge=int(((front['flag'] & 7) > 0).sum()), backn=len(back)), open(n + '.layers.json', 'w'))
    print(m['name'], 'front', len(front), 'of them at edges', int(((front['flag'] & 7) > 0).sum()), 'back', len(back), 'behind %.1f%% of the picture, of it %.1f%% guessed' % (need.mean() * 100, lost.sum() / max(need.sum(), 1) * 100), flush=True)
def cut_box(V, m):
    c = m['crop']; x0, x1 = round(c[0] * V.W), round(c[1] * V.W); w, h = m['part']; return round(c[0] * V.W), V.H - round(c[2] * V.H) - h, w, h         # Blender's border counts from the bottom
def pack_car(V, out):
    """the car's own pictures (d*.png cut out, c*.png standing on the road) against the views without it"""
    made = []
    for f in sorted(glob.glob(os.path.join(V.d, 'd*.json'))):
        m = json.load(open(f)); n = m['name'][1:]; k = next((i for i, v in enumerate(V.v) if v['name'] == 'v' + n), None)
        if k is None or not os.path.exists(os.path.join(V.d, 'd' + n + '.png')): continue
        X, Y, w, h = cut_box(V, m); alone = cv2.imread(os.path.join(V.d, 'd' + n + '.png'), cv2.IMREAD_UNCHANGED); onroad = cv2.imread(os.path.join(V.d, 'c' + n + '.png')); z = np.load(os.path.join(V.d, 'd' + n + '.z.npz'))['z']
        bare = V.pic(k)[Y:Y + h, X:X + w]; a = alone[..., 3].copy()
        # (alone, the car shows its underside through the road: what lies farther than the road at that pixel is not seen)
        rd = V.depth(k)[Y:Y + h, X:X + w]; hid = (z > 0) & (1 / np.maximum(z, 0.1) < rd * 0.997); hid = cv2.morphologyEx(hid.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)); a[cv2.dilate(hid, np.ones((3, 3), np.uint8)) > 0] = 0; ok = (a > 250).astype(np.uint8)
        # the colour just outside its outline carried on (else a dark thread runs round the car)
        rgb = pushpull(np.where(ok[..., None] > 0, alone[..., :3], 0), ok); rgb = np.where(a[..., None] > 60, alone[..., :3], rgb).clip(0, 255).astype(np.uint8)
        has = (z > 0) & (a > 128); iw = np.where(has, 1 / np.maximum(z, 0.1), 0).astype(np.float32); iw = pushpull(iw, has); use = cv2.dilate((a > 3).astype(np.uint8), np.ones((3, 3), np.uint8))
        full = np.zeros((V.H, V.W), np.float32); fu = np.zeros((V.H, V.W), np.uint8); full[Y:Y + h, X:X + w] = iw; fu[Y:Y + h, X:X + w] = use
        front = quads(full, fu, V.f, small=16, tol=2.0); front = front[front['flag'] != 2]          # (at an edge the nearer part alone: drawn twice, the mirrors stood double)
        # what the car leaves of the road's light: its shadow and what its body keeps of the sky (the picture's own values, one over the other)
        clear = cv2.erode((a < 3).astype(np.uint8), np.ones((5, 5), np.uint8)); r = (onroad.astype(np.float32) + 3) / (cv2.GaussianBlur(bare, (0, 0), 0.6).astype(np.float32) + 3)
        r = cv2.medianBlur(r.clip(0, 1.2).astype(np.float32), 5); g = r.mean(-1, keepdims=True); r = g + (r - g) * 0.5; r = pushpull(r * clear[..., None], clear); r = r.clip(0, 1)
        t = np.clip((1 - r) / 0.10, 0, 1); r = 1 - (1 - r) * smooth(0.25, 1, t); r = r.clip(0, 1)
        dv = V.depth(k); su = np.zeros((V.H, V.W), np.uint8); su[Y:Y + h, X:X + w] = cv2.dilate((r.min(-1) < 0.97).astype(np.uint8), np.ones((9, 9), np.uint8))
        back = quads(dv, su, V.f, small=16, tol=2.0)
        o = 'k' + n; cv2.imwrite(os.path.join(out, o + '.png'), np.dstack([rgb, a])); cv2.imwrite(os.path.join(out, o + '-s.png'), (r * 255).astype(np.uint8)); np.concatenate([front, back]).tofile(os.path.join(out, o + '.q'))
        made.append(dict(name=o, s=V.v[k]['s'], pos=m['pos'], right=m['right'], up=m['upv'], forward=m['forward'], front=len(front), back=len(back), car=m['car'], yaw=m['yaw'])); crop = [X / V.W, Y / V.H, w / V.W, h / V.H]
        print(o, 'car pieces', len(front), 'shadow pieces', len(back), flush=True)
    # places without a picture of their own: the nearest one's, carried there (the car looks the same from behind; only its light is that place's)
    if made:
        own = list(made); have = {round(c['s'], 2) for c in own}
        for v in V.v:
            if round(v['s'], 2) in have: continue
            c = min(own, key=lambda c: abs(c['s'] - v['s'])); a = math.atan2(v['forward'][1], v['forward'][0]) - math.atan2(c['forward'][1], c['forward'][0]); R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]]); g = lambda x: [float(q) for q in R @ np.array(x)]
            made.append(dict(c, s=v['s'], pos=v['pos'], right=g(c['right']), up=g(c['up']), forward=g(c['forward']), car=[float(q) for q in np.array(v['pos']) + R @ (np.array(c['car']) - np.array(c['pos']))], yaw=c['yaw'] + a))
        made.sort(key=lambda c: c['s'])
    return dict(crop=crop, views=made) if made else None
def mine(V):
    """the views this machine packs: PB_ONLY='from to' (the road's metres); the others were only fetched as neighbours"""
    o = [float(q) for q in os.environ.get('PB_ONLY', '-1e9 1e9').split()]; return [k for k, v in enumerate(V.v) if o[0] <= int(v['name'][1:]) / 100.0 <= o[1]]
def publish(V, out, pub):
    exe = os.environ['ASTC_BIN']; os.makedirs(pub, exist_ok=True); vs = []
    def astc(a, b, block, how='-cl', q='-medium'): subprocess.run([exe, how, a, b, block, q, '-silent'], check=True)
    for v in (V.v[k] for k in mine(V)):
        n = v['name']; m = json.load(open(os.path.join(out, n + '.layers.json'))); src = os.path.join(V.d, n + '.png'); tmp = None
        if not os.path.exists(src): src = os.path.join(V.d, n + '.jpg')
        rgba = os.path.join(out, n + '-rgba.png'); SOFT or cv2.imwrite(rgba, np.dstack([cv2.imread(src), cv2.imread(os.path.join(out, n + '-near.png'), 0)])); astc(rgba, os.path.join(pub, n + '.astc'), os.environ.get('PB_BLOCK', '6x6'))
        astc(os.path.join(out, n + '-back.png'), os.path.join(pub, n + '-b.astc'), '8x8')
        open(os.path.join(pub, n + '.q'), 'wb').write(open(os.path.join(out, n + '.front'), 'rb').read() + open(os.path.join(out, n + '.back'), 'rb').read())
        vs.append(dict(name=n, s=v['s'], pos=v['pos'], right=v['right'], up=v['upv'], forward=v['forward'], front=m['front'], edge=m['edge'], back=m['backn']))
    ix = dict(version=2, unit="metres, z up (the level's own axes)", size=[V.W, V.H], tanH=V.v[0]['tanH'], tanV=V.v[0]['tanV'], grow=0.75, views=vs)
    if SOFT: ix['soft'] = 1
    if os.path.exists(os.path.join(out, 'car.json')):
        ix['car'] = json.load(open(os.path.join(out, 'car.json')))
        for c in {c['name']: c for c in ix['car']['views']}.values():
            astc(os.path.join(out, c['name'] + '.png'), os.path.join(pub, c['name'] + '.astc'), '4x4'); astc(os.path.join(out, c['name'] + '-s.png'), os.path.join(pub, c['name'] + '-s.astc'), '8x8')
            open(os.path.join(pub, c['name'] + '.q'), 'wb').write(open(os.path.join(out, c['name'] + '.q'), 'rb').read())
    json.dump(ix, open(os.path.join(pub, 'index.json'), 'w')); print(len(vs), 'views', round(sum(os.path.getsize(f) for f in glob.glob(os.path.join(pub, '*'))) / 1e6, 1), 'MB')
def smooth(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
class Phone:
    def __init__(s, V, out): s.V, s.out, s.c = V, out, {}
    def get(s, k):
        if k not in s.c:
            n = os.path.join(s.out, s.V.v[k]['name']); s.c = {a: b for a, b in s.c.items() if abs(a - k) < 2}
            s.c[k] = (np.fromfile(n + '.front', QT), np.fromfile(n + '.back', QT), s.V.pic(k), cv2.imread(n + '-back.png'), (cv2.imread(n + '-near.png', 0) >= 128).astype(np.uint8) + 1)
        return s.c[k]
    def one(s, k, cam, f, W, H):
        fr, bk, pic, bp, nr = s.get(k); z, uv, what = paint([(fr, 1, nr), (bk, 2)], s.V.W, s.V.H, s.V.f, s.V.v[k], cam, f, W, H)
        c = np.where((what >= 2)[..., None], sample(bp, uv, s.V.W, s.V.H), sample(pic, uv, s.V.W, s.V.H)); X, Y = uv[..., 0] / s.V.W, uv[..., 1] / s.V.H
        edge = smooth(0, 0.04, X) * smooth(0, 0.04, 1 - X) * smooth(0, 0.05, Y) * smooth(0, 0.05, 1 - Y)
        return c, z, what, np.where(what == 1, 1.0, np.where(what == 2, CONF[0], np.where(what == 3, CONF[1], 0.0))) * np.maximum(edge, 0.002)
    def car(s, img, cam, f, W, H, place=None):
        """the car over img, as the phone lays it: place = (position, heading), nothing for where the camera's own place puts it"""
        if not os.path.exists(os.path.join(s.out, 'car.json')): return img
        C = json.load(open(os.path.join(s.out, 'car.json'))); cv = C['views']; p = np.array(cam['pos']); k = 0; cx, cy, cw, ch = C['crop']
        for n, v in enumerate(cv):
            if np.dot(p - np.array(v['pos']), np.array(v['forward'])) >= 0: k = n
        k = min(k, len(cv) - 2); a, b = np.array(cv[k]['pos']), np.array(cv[k + 1]['pos']); t = float(np.clip(np.dot(p - a, b - a) / np.dot(b - a, b - a), 0, 1))
        if place is None: place = (np.array(cv[k]['car']) * (1 - t) + np.array(cv[k + 1]['car']) * t, cv[k]['yaw'] * (1 - t) + cv[k + 1]['yaw'] * t)
        out = img.astype(np.float32); lay = []
        for v, q in ((cv[k], 0), (cv[k + 1], 1)):
            d = place[1] - v['yaw']; R = np.array([[math.cos(d), -math.sin(d), 0], [math.sin(d), math.cos(d), 0], [0, 0, 1]]); mv = lambda x: place[0] + R @ (np.array(x) - np.array(v['car']))
            src = dict(pos=mv(v['pos']), right=R @ np.array(v['right']), upv=R @ np.array(v['up']), forward=R @ np.array(v['forward'])); Q = np.fromfile(os.path.join(s.out, v['name'] + '.q'), QT); fr, bk = Q[:v['front']], Q[v['front']:]
            pic = cv2.imread(os.path.join(s.out, v['name'] + '.png'), cv2.IMREAD_UNCHANGED).astype(np.float32); sh = cv2.imread(os.path.join(s.out, v['name'] + '-s.png')).astype(np.float32) / 255
            def look(im, uv, border): u = (uv[..., 0] / s.V.W - cx) / cw * im.shape[1] - 0.5; w = (uv[..., 1] / s.V.H - cy) / ch * im.shape[0] - 0.5; return cv2.remap(im, u.astype(np.float32), w.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=border)
            z, uv, wh = paint([(bk, 1)], s.V.W, s.V.H, s.V.f, src, cam, f, W, H); r = np.where((wh > 0)[..., None], look(sh, uv, (1, 1, 1)), 1.0); out *= np.maximum(r, 0.004) ** (t if q else 1 - t)          # (the two shadows' parts multiply to one whole shadow)
            z, uv, wh = paint([(fr, 1)], s.V.W, s.V.H, s.V.f, src, cam, f, W, H); c = look(pic, uv, (0, 0, 0, 0)); lay.append((c[..., :3], c[..., 3:] / 255 * (wh > 0)[..., None] * (t if q else 1)))
        for c, a in lay: out = out * (1 - a) + c * a
        return out.clip(0, 255).astype(np.uint8)
    def draw(s, cam, f, W, H, one=False):
        V = s.V.v; p = np.array(cam['pos']); k = 0
        for n, v in enumerate(V):
            if np.dot(p - np.array(v['pos']), np.array(v['forward'])) >= 0: k = n
        k = min(k, len(V) - 2); a, b = np.array(V[k]['pos']), np.array(V[k + 1]['pos']); t = float(np.clip(np.dot(p - a, b - a) / np.dot(b - a, b - a), 0, 1)); w = float(smooth(T0, T1, t))
        ca, za, ha, qa = s.one(k, cam, f, W, H); cb, zb, hb, qb = s.one(k + 1, cam, f, W, H)
        qb = np.where((ha == 1) & (zb * 1.12 < za), 0, qb)          # the nearer surface is there for certain: what the other view shows beyond it does not count
        wa = (1 - w + KEEP) * qa; wb = (w + KEEP) * qb; tot = np.maximum(wa + wb, 1e-9)
        return ((ca * wa[..., None] + cb * wb[..., None]) / tot[..., None]).clip(0, 255).astype(np.uint8), dict(k=k, t=t, holes=float(((ha == 0) & (hb == 0)).mean()), guess=float(((ha != 1) & (hb != 1)).mean()))
if __name__ == '__main__':
    cmd, d, out = sys.argv[1:4]; V = Views(d); os.makedirs(out, exist_ok=True)
    if cmd == 'pack':
        V.fronts = []
        for k in range(len(V.v)): nr = np.zeros((V.H, V.W), np.uint8); q = quads(V.depth(k), None, V.f, small=SMALL, near=nr); V.fronts.append((q, nr))
        for k in mine(V): pack(V, k, out)
        c = pack_car(V, out)
        if c: json.dump(c, open(os.path.join(out, 'car.json'), 'w'))
    elif cmd == 'publish': publish(V, out, sys.argv[4])
    elif cmd == 'test':
        ph = Phone(V, out)
        for m in V.t:
            truth = cv2.imread(os.path.join(d, m['name'] + '.jpg')); W, H = m['size']; f = W / 2 / m['tanH']; got, st = ph.draw(m, f, W, H); e = np.abs(got.astype(np.float32) - truth).mean(-1)
            g = [cv2.Laplacian(cv2.cvtColor(i, cv2.COLOR_BGR2GRAY).astype(np.float32), cv2.CV_32F).var() for i in (got, truth)]
            print(m['name'], 's', m['s'], 'side', m['side'], {a: round(b, 4) for a, b in st.items()}, 'error %.2f median %.1f p95 %.1f detail %.2f' % (e.mean(), np.median(e), np.percentile(e, 95), g[0] / g[1]), flush=True)
            cv2.imwrite(os.path.join(out, m['name'] + '-phone.jpg'), got, [1, 93])
    else:
        s, side, up = map(float, sys.argv[4:7]); ss = [v['s'] for v in V.v]; k = max(0, min(len(ss) - 2, int(np.searchsorted(ss, s)) - 1)); t = (s - ss[k]) / (ss[k + 1] - ss[k]); mix = lambda n: np.array(V.v[k][n]) * (1 - t) + np.array(V.v[k + 1][n]) * t
        fw = mix('forward'); fw /= np.linalg.norm(fw); r = np.array([fw[1], -fw[0], 0]); r /= np.linalg.norm(r); cam = dict(pos=mix('pos') - r * side + [0, 0, up], right=r, upv=np.cross(r, fw), forward=fw)
        W, H = 2868, 1320; got, st = Phone(V, out).draw(cam, W / 2 / 0.75, W, H); cam_ph = Phone(V, out); got = cam_ph.car(got, cam, W / 2 / 0.75, W, H); cv2.imwrite(sys.argv[7], got, [1, 93]); print(st)
