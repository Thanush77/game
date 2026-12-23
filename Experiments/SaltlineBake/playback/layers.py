"""SALTLINE playback, layers: cuts the cloud's views into pieces with a second picture behind them, and draws them as the phone does.
  python3 layers.py pack FOLDER OUT [WORKERS]    v*.jpg/png + v*.z.npz (full depth) -> OUT/NAME.quads, NAME-back.png, index parts
  python3 layers.py test FOLDER OUT              every held-out frame t* against the phone's picture
  python3 layers.py frame FOLDER OUT S SIDE UP FILE
See layers.c for what a piece is; README.md, 'Layers', for the whole."""
import numpy as np, cv2, json, os, sys, glob, math, ctypes, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); SO = '/tmp/layers.so'
if not os.path.exists(SO): subprocess.run(['gcc', '-O3', '-march=native', '-ffast-math', '-fopenmp', '-shared', '-fPIC', os.path.join(HERE, 'layers.c'), '-o', SO], check=True)
L = ctypes.CDLL(SO); P = lambda a: a.ctypes.data_as(ctypes.c_void_p); F = ctypes.c_float
QT = np.dtype([('x', '<u2'), ('y', '<u2'), ('s', '<u2'), ('flag', '<u2'), ('w0', '<f4'), ('wx', '<f4'), ('wy', '<f4')])
LN = math.log(40000.0); STEP = 3.0; SIDE = float(os.environ.get('PB_SIDE', '0.35')); TOL = float(os.environ.get('PB_TOL', '1.2')); JUMP = 1.12
SMALL = int(os.environ.get('PB_SMALL', '8')); BSMALL = 8
def inv_depth(q): return np.where(q == 0, 0.0, 2.0 * np.exp(-(q.astype(np.float32) - 1.0) / 65534.0 * LN)).astype(np.float32)
def quads(w, use, f, big=64, small=8, tol=TOL, side=SIDE):
    w = np.ascontiguousarray(w, np.float32); H, W = w.shape; cap = 600000; q = np.zeros(cap, QT); u = None if use is None else np.ascontiguousarray(use, np.uint8)
    n = L.quads(P(w), None if u is None else P(u), W, H, F(f), F(STEP), F(side), F(tol), F(JUMP), big, small, P(q), cap); assert n <= cap; return q[:n].copy()
class Views:
    def __init__(s, d):
        s.d = d; M = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(d, '[vt]*.json')))]
        s.v = sorted([m for m in M if m.get('kind') == 'view'], key=lambda m: m['s']); s.t = [m for m in M if m.get('kind') == 'test']; s.c = {}
        s.W, s.H = s.v[0]['size']; s.f = s.W / 2 / s.v[0]['tanH']
    def depth(s, k):
        n = os.path.join(s.d, s.v[k]['name'])
        if os.path.exists(n + '.z.npz'): return inv_depth(np.load(n + '.z.npz')['q'])
        g = s.v[k]['grid']; q = np.fromfile(n + '.d16', np.uint16).reshape(g[1], g[0]); return cv2.resize(inv_depth(q), (s.W, s.H), interpolation=cv2.INTER_NEAREST)
    def pic(s, k):
        n = os.path.join(s.d, s.v[k]['name']); return cv2.imread(n + '.png' if os.path.exists(n + '.png') else n + '.jpg')
def axes(m, up='upv'): return np.stack([np.array(m['right']), -np.array(m.get('upv', m.get('up'))), np.array(m['forward'])])       # rows: right, down, forward
def between(src, dst):
    A, D = axes(src), axes(dst); return np.ascontiguousarray(D @ A.T, np.float32), np.ascontiguousarray(D @ (np.array(src['pos']) - np.array(dst['pos'])), np.float32)
def paint(lists, VW, VH, vf, src, dst, f, W, H, grow=0.75):
    """lists: [(quads, what, scale of its picture coordinates)]; returns 1/z, uv in the view's full picture, what"""
    zb = np.zeros((H, W), np.float32); uv = np.zeros((H, W, 2), np.float32); what = np.zeros((H, W), np.uint8); M, t = between(src, dst)
    for q, k in lists:
        if len(q): L.draw(P(q), len(q), VW, VH, F(vf), P(M), P(t), F(f), W, H, F(grow), k, P(zb), P(uv), P(what))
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
    m = V.v[k]; W, H, f = V.W, V.H, V.f; w = V.depth(k); pic = V.pic(k); front = quads(w, None, f, small=SMALL)
    # ---- what lies behind, at half size. Behind(p): the picture has something farther within the way p travels before the next view
    hw, hh = W // 2, H // 2; w2 = cv2.erode(w, np.ones((2, 2), np.uint8))[::2, ::2][:hh, :hw]; near2 = cv2.dilate(w, np.ones((2, 2), np.uint8))[::2, ::2][:hh, :hw]
    yy, xx = np.mgrid[0:hh, 0:hw]; K = (np.hypot(xx - hw / 2, yy - hh / 2) * STEP + f / 2 * SIDE).astype(np.float32)
    need = np.zeros((hh, hw), np.uint8); far = near2.copy()
    for r in (3, 6, 12, 24, 40):
        mn = erode(w2, r); mv = K * (near2 - mn); hit = (near2 > mn * JUMP + 1e-4) & (mv > r * 0.5) | ((r == 3) & (near2 > mn * JUMP + 1e-4)); need |= hit.astype(np.uint8); far = np.where(hit, mn, far)
    fe = np.zeros((hh, hw), np.uint8)          # the small squares with an edge in them: the nearer surface took all of them
    for q in front[front['flag'] == 1]: x, y, s = int(q['x']) // 2, int(q['y']) // 2, int(q['s']) // 2; fe[y:y + s, x:x + s] = 1
    need |= fe
    mn = erode(w2, 6); isfar = near2 <= np.minimum(far, np.where(need > 0, mn, far)) * 1.35 + 1e-4           # these pixels belong to what lies behind
    bw = pushpull(np.where(isfar, w2, 0), isfar); bw = np.where(isfar, w2, np.minimum(bw, near2)); bw = np.where(bw < 2e-4, 0, bw)
    small = cv2.resize(pic, (hw, hh), interpolation=cv2.INTER_AREA); col = np.where(isfar[..., None], small, 0).astype(np.float32); known = isfar.astype(np.uint8)
    lost = (need > 0) & ~isfar                 # behind something: what do the neighbours see there?
    for j in (k + 1, k + 2, k - 1, k + 3, k - 2):
        if not 0 <= j < len(V.v) or not lost.any(): continue
        fj = V.fronts[j] if hasattr(V, 'fronts') else quads(V.depth(j), None, f, small=SMALL)
        z, uv, what = paint([(fj, 1)], W, H, f, V.v[j], m, f / 2, hw, hh); ok = lost & (what > 0) & (np.abs(z - bw) < 0.18 * bw + 2e-3) & (z < near2 * 0.95)
        # not a pixel off the picture's rim, which is smeared
        ok &= (uv[..., 0] > 4) & (uv[..., 0] < W - 4) & (uv[..., 1] > 4) & (uv[..., 1] < H - 4)
        c = sample(V.pic(j), uv, W, H); col[ok] = c[ok]; bw = np.where(ok, z, bw); known[ok] = 1; lost &= ~ok
    fill = pushpull(col, known); col = np.where(known[..., None] > 0, col, fill)
    grown = cv2.dilate(need, np.ones((5, 5), np.uint8)); b8 = col.clip(0, 255).astype(np.uint8)
    back = quads(bw, grown, f / 2, small=BSMALL // 2, big=32, tol=TOL * 1.0, side=SIDE)
    for n in ('x', 'y', 's'): back[n] *= 2
    back['wx'] /= 2; back['wy'] /= 2
    n = os.path.join(out, m['name']); front.tofile(n + '.front'); back.tofile(n + '.back'); cv2.imwrite(n + '-back.png', b8); cv2.imwrite(n + '-known.png', known * 255)
    json.dump(dict(m, front=len(front), backn=len(back)), open(n + '.layers.json', 'w'))
    print(m['name'], 'front', len(front), 'back', len(back), 'behind %.1f%% of the picture, of it %.1f%% guessed' % (need.mean() * 100, lost.sum() / max(need.sum(), 1) * 100), flush=True)
def smooth(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
class Phone:
    def __init__(s, V, out): s.V, s.out, s.c = V, out, {}
    def get(s, k):
        if k not in s.c:
            n = os.path.join(s.out, s.V.v[k]['name']); s.c = {a: b for a, b in s.c.items() if abs(a - k) < 2}
            s.c[k] = (np.fromfile(n + '.front', QT), np.fromfile(n + '.back', QT), s.V.pic(k), cv2.imread(n + '-back.png'))
        return s.c[k]
    def one(s, k, cam, f, W, H):
        fr, bk, pic, bp = s.get(k); z, uv, what = paint([(fr, 1), (bk, 2)], s.V.W, s.V.H, s.V.f, s.V.v[k], cam, f, W, H)
        c = np.where((what == 2)[..., None], sample(bp, uv, s.V.W, s.V.H), sample(pic, uv, s.V.W, s.V.H)); X, Y = uv[..., 0] / s.V.W, uv[..., 1] / s.V.H
        edge = smooth(0, 0.04, X) * smooth(0, 0.04, 1 - X) * smooth(0, 0.05, Y) * smooth(0, 0.05, 1 - Y)
        return c, z, what, np.where(what == 1, 1.0, np.where(what == 2, 0.12, 0.0)) * np.maximum(edge, 0.002)
    def draw(s, cam, f, W, H, one=False):
        V = s.V.v; p = np.array(cam['pos']); k = 0
        for n, v in enumerate(V):
            if np.dot(p - np.array(v['pos']), np.array(v['forward'])) >= 0: k = n
        k = min(k, len(V) - 2); a, b = np.array(V[k]['pos']), np.array(V[k + 1]['pos']); t = float(np.clip(np.dot(p - a, b - a) / np.dot(b - a, b - a), 0, 1)); w = float(smooth(0.1, 0.9, t))
        ca, za, ha, qa = s.one(k, cam, f, W, H); cb, zb, hb, qb = s.one(k + 1, cam, f, W, H)
        wa = (1 - w + 0.004) * qa; wb = (w + 0.004) * qb; tot = np.maximum(wa + wb, 1e-9)
        return ((ca * wa[..., None] + cb * wb[..., None]) / tot[..., None]).clip(0, 255).astype(np.uint8), dict(k=k, t=t, holes=float(((ha == 0) & (hb == 0)).mean()), guess=float(((ha != 1) & (hb != 1)).mean()))
if __name__ == '__main__':
    cmd, d, out = sys.argv[1:4]; V = Views(d); os.makedirs(out, exist_ok=True)
    if cmd == 'pack':
        V.fronts = [quads(V.depth(k), None, V.f, small=SMALL) for k in range(len(V.v))]
        for k in range(len(V.v)): pack(V, k, out)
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
        W, H = 2868, 1320; got, st = Phone(V, out).draw(cam, W / 2 / 0.75, W, H); cv2.imwrite(sys.argv[7], got, [1, 93]); print(st)
