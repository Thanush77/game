"""SALTLINE playback: the cloud's picture of the car cut into surfaces, so that it can lean, dive, squat and turn without a tear or a ghost.
  python3 recar.py OUT INDEX.json FOLDER [FOLDER ...]     d*.png (cut out, alpha), d*.z.npz (depth), d*.json of every place (a later folder wins)
      -> OUT/k*-c.astc (the surfaces side by side, 4x4), OUT/k*.m (their meshes), OUT/index.json (INDEX with car.mesh = 1)
Needs ASTC_BIN. WITHOUT=folder with pictures of the car without its wing (branches saltline-km-51508477864-*). SIDES=folder with d0300 and d3300 (branch saltline-ring-51508628643-3). PLACES="553800 ..." for some alone; KEEP=1 keeps the atlas as a PNG. See README.md, 'The car in surfaces'."""
import numpy as np, cv2, json, os, sys, glob, ctypes, subprocess, struct, warnings
warnings.filterwarnings('ignore'); HERE = os.path.dirname(os.path.abspath(__file__)); SO = os.path.join(os.environ.get('RECAR_TMP', '/tmp'), 'recar-%d.so' % os.getuid())
if not os.path.exists(SO) or os.path.getmtime(SO) < os.path.getmtime(os.path.join(HERE, 'recar.c')): subprocess.run(['gcc', '-O3', '-shared', '-fPIC', os.path.join(HERE, 'recar.c'), '-o', SO + '.%d' % os.getpid(), '-lm'], check=True); os.replace(SO + '.%d' % os.getpid(), SO)
C = ctypes.CDLL(SO); P_ = lambda a: a.ctypes.data_as(ctypes.c_void_p); N = 1024
FAR, WHEEL, BODY, WING = 1, 2, 3, 4; BODYKIND, LEFT, RIGHT, SKIRT, ALWAYS = 0, 1, 2, 4, 8; WX, WZ, WR = -1.2533, 0.36, 0.35          # (the rear axle; its tyres' radius)
VT = np.dtype([('at', '<i2', 3), ('kind', '<i2'), ('uv', '<u2', 2), ('off', '<i2', 2)])
def box(r): return np.ones((2 * r + 1, 2 * r + 1), np.uint8)
def grow(m, r): return cv2.dilate(m.astype(np.uint8), box(r)) > 0
def thin(m, r): return cv2.erode(m.astype(np.uint8), box(r), borderValue=0) > 0
def pushpull(v, m):
    """fills where m is 0 from what is round it (a pyramid of weighted means)"""
    v = v.astype(np.float32); m = m.astype(np.float32); one = v.ndim == 2; v = v[..., None] if one else v; lv = [(v * m[..., None], m)]
    while min(lv[-1][1].shape) > 2:
        a, b = lv[-1]; h, w = b.shape; H2, W2 = (h + 1) // 2, (w + 1) // 2; a2 = np.zeros((H2, W2, a.shape[2]), np.float32); b2 = np.zeros((H2, W2), np.float32)
        for dy in (0, 1):
            for dx in (0, 1): p, r = a[dy::2, dx::2], b[dy::2, dx::2]; a2[:p.shape[0], :p.shape[1]] += p; b2[:r.shape[0], :r.shape[1]] += r
        k = np.minimum(1, 1 / np.maximum(b2, 1e-6)); lv.append((a2 * k[..., None], b2 * k))
    out = lv[-1][0] / np.maximum(lv[-1][1], 1e-6)[..., None]
    for a, b in lv[-2::-1]: up = cv2.resize(out, (b.shape[1], b.shape[0]), interpolation=cv2.INTER_LINEAR); up = up[..., None] if up.ndim == 2 else up; out = a + up * (1 - b[..., None])
    return out[..., 0] if one else out
class Place:
    """one picture of the car: N x N pixels round it, premultiplied colour, 1/depth, and every pixel's point in the car's own axes (x ahead, y left, z up)"""
    def __init__(s, base, N=N):
        m = s.m = json.load(open(base + '.json')); a = cv2.imread(base + '.png', -1).astype(np.float32) / 255; z = np.load(base + '.z.npz')['z']; s.W, s.H = m['size']; c = m['crop']; w, h = m['part']
        X = round(c[0] * s.W); Y = s.H - round(c[2] * s.H) - h; ys, xs = np.nonzero(a[..., 3] > 0.02); s.x0, s.y0 = X + max(0, xs.min() - 24), Y + max(0, ys.min() - 24); a, z = a[s.y0 - Y:, s.x0 - X:], z[s.y0 - Y:, s.x0 - X:]
        pad = lambda q: np.pad(q[:N, :N], [(0, max(0, N - q.shape[0])), (0, max(0, N - q.shape[1]))] + [(0, 0)] * (q.ndim - 2)); s.z = pad(z); a = pad(a); s.pic = np.dstack([a[..., :3] * a[..., 3:], a[..., 3]]); s.f = s.W / 2 / m['tanH']
        y = m['yaw']; own = lambda v: np.array([v[0] * np.cos(y) + v[1] * np.sin(y), v[1] * np.cos(y) - v[0] * np.sin(y), v[2]]); s.e = own(np.array(m['pos']) - m['car']); s.r, s.u, s.fw = [own(np.array(m[k])) for k in ('right', 'upv', 'forward')]
        s.has = (s.pic[..., 3] > 0.5) & (s.z > 0); yy, xx = np.mgrid[0:N, 0:N]; s.at = s.point(xx + 0.5, yy + 0.5, 1 / np.maximum(s.z, 0.1)); s.clean = N == globals()['N'] and calm(s)
    def ray(s, x, y): return s.fw + s.r * (((np.asarray(x) + s.x0) / s.W * 2 - 1) * s.m['tanH'])[..., None] - s.u * (((np.asarray(y) + s.y0) / s.H * 2 - 1) * s.m['tanV'])[..., None]
    def point(s, x, y, w): return s.e + s.ray(x, y) / np.asarray(w)[..., None]
    def pixel(s, p): d = p - s.e; z = d @ s.fw; return (0.5 + 0.5 * (d @ s.r) / z / s.m['tanH']) * s.W - s.x0, (0.5 - 0.5 * (d @ s.u) / z / s.m['tanV']) * s.H - s.y0
def calm(p):
    """what is true in the cloud's picture and yet reads as a fault: spots of sun through the spokes on the rims' inside, and the sunlit mesh behind the
    blades of the grilles, which glitters as the car moves"""
    x, y, z = p.at[..., 0], np.abs(p.at[..., 1]), p.at[..., 2]; lum = p.pic[..., :3].mean(-1); inner = p.has & (y > 0.3) & (y < 0.97) & (z < 0.6) & (x > -1.50) & (x < -0.8); spot = grow(inner & (lum > 0.10), 2) & inner
    if spot.any(): p.pic[..., :3] = np.where(spot[..., None], pushpull(p.pic[..., :3], inner & ~spot), p.pic[..., :3])
    w = np.where(p.has, 1 / np.maximum(p.z, 0.1), 0).astype(np.float32); deep = p.has & (cv2.morphologyEx(w, cv2.MORPH_CLOSE, box(9)) * p.z - 1 > 0.0045) & (x < -1.5) & (z > 0.46) & (z < 0.80)
    lum = cv2.GaussianBlur(lum, (0, 0), 0.7); k = np.where(lum > 0.07, (0.07 + 0.12 * (lum - 0.07)) / np.maximum(lum, 1e-3), 1); k = np.where(deep, k, 1).astype(np.float32); p.pic[..., :3] *= cv2.GaussianBlur(k, (0, 0), 0.6)[..., None]
def label(p):
    x, y, z = p.at[..., 0], p.at[..., 1], p.at[..., 2]; ay = np.abs(y); L = np.where(p.has, BODY, 0).astype(np.uint8); r = np.hypot(x - WX, z - WZ)
    L[p.has & (x > 0.2) & (ay > 0.66)] = FAR; L[p.has & (ay > 0.62) & (r < 0.362)] = WHEEL; L[p.has & (x > -1.5) & (z < 0.42) & (ay > 0.45)] = WHEEL; L[p.has & (x > -1.4) & (z < 0.42) & (z > 0.13) & (ay > 0.3)] = WHEEL
    wing = p.has & (x < -1.5) & ((z > 1.1) | (z > 1.0) & (ay > 0.7))
    # the two pylons: 13 mm plates at 31 cm from the middle, each on a shoe on the tail, nearer than the body beside them
    near = p.has & (np.abs(ay - 0.3125) < 0.05) & (x < -1.45) & (z > 0.86); w = np.where(p.has, 1 / np.maximum(p.z, 0.1), 0); side = p.has & ~wing & ~grow(near & (np.abs(ay - 0.3125) < 0.012), 4)
    deck = pushpull(w, side & (L == BODY)); wing |= near & (np.abs(ay - 0.3125) < 0.024) & (1 / np.maximum(deck, 1e-3) - p.z > 0.035)
    wing = cv2.morphologyEx(wing.astype(np.uint8), cv2.MORPH_CLOSE, box(1)) > 0; L[wing & p.has] = WING
    for k in (FAR, WHEEL, WING, BODY):          # crumbs go to what is round them
        n, c, st, _ = cv2.connectedComponentsWithStats((L == k).astype(np.uint8), connectivity=8); bad = np.nonzero(st[:, 4] < 40)[0]; bad = bad[bad > 0]
        if len(bad): hole = np.isin(c, bad); L[hole] = 0; ring = cv2.dilate(L, box(3)); L[hole] = np.where(ring[hole] > 0, ring[hole], k)
    return L
def core_(M, r): c = thin(M, r); return c | (thin(M, 1) & ~grow(c, r + 1))
def peel(G, M, other, known):
    """the front surface M taken off the picture G (premultiplied): its colour carried on past its edge and its share of every pixel of the edge.
    Along the open the picture has both itself; along the surfaces behind (other) they are parted: the depth is one ray's, a pixel or two off"""
    A = G[..., 3]; core = core_(M, 2) | (thin(M, 1) & ~grow(other, 2)); out = ~grow(M, 2) & known; col = G[..., :3] / np.maximum(A[..., None], 1e-3); touch = grow(other, 2) & grow(M, 2)
    sure = (core & (A > 0.98)) | (grow(M, 2) & ~touch & (A > 0.3)); sure = sure if sure.any() else M; F = pushpull(col, sure); F4 = np.dstack([F, np.ones(M.shape, np.float32)]); B = pushpull(G, out); d = F4 - B; lam = 0.02
    a0 = cv2.GaussianBlur(M.astype(np.float32), (0, 0), 0.8); a = (((G - B) * d).sum(-1) + lam * a0) / ((d * d).sum(-1) + lam); a = np.where(core & (A > 0.98), 1, np.where(touch, a.clip(0, 1), np.where(grow(M, 2), A, 0))); a = np.where(a < 0.03, 0, np.where(a > 0.97, 1, a)).astype(np.float32)
    a = np.where(M, a, np.minimum(a, cv2.morphologyEx(a, cv2.MORPH_OPEN, box(1))))          # (no crumbs along the edge)
    left = known & (a < 0.35); return np.where(sure[..., None], col, F), a, left, np.where(left[..., None], ((G - a[..., None] * F4) / (1 - a[..., None])).clip(0, 1), G).astype(np.float32)          # (what is left of the picture without it)
def smoothed(w, m):
    """1/depth of a surface without its small holes (grilles, lamps), carried on past its edge"""
    v = pushpull(w, m).astype(np.float32); q = cv2.morphologyEx(v, cv2.MORPH_CLOSE, box(7)); q = np.where(q > v * 1.06, v, q); return cv2.GaussianBlur(q.astype(np.float32), (0, 0), 1.6)
def tread(p, F, a, body):
    """the tyre goes on under the arch: its own blocks, a whole number of them further round (sixty to a turn)"""
    yy, xx = np.mgrid[0:N, 0:N]; d = p.ray(xx + 0.5, yy + 0.5); A = d[..., 0] ** 2 + d[..., 2] ** 2; e = p.e; B = (e[0] - WX) * d[..., 0] + (e[2] - WZ) * d[..., 2]; D = B * B - A * ((e[0] - WX) ** 2 + (e[2] - WZ) ** 2 - WR ** 2); ok = D > 0
    t = (-B - np.sqrt(np.maximum(D, 0))) / A; q = e + d * t[..., None]; th = np.arctan2(q[..., 2] - WZ, WX - q[..., 0]); w = 1 / np.maximum(t, 0.1); return th, w.astype(np.float32), q, ok & (np.abs(q[..., 1]) > 0.655) & (np.abs(q[..., 1]) < 1.12), ok & (np.abs(q[..., 1]) < 0.66)
class Without:
    """pictures of the car without its wing (CAR_WITHOUT=^wing, run 51508477864): what stands behind it, its edges and its depth are the car's own and the
    same everywhere; its light is each place's, taken from the pixels round the wing by a straight line fitted in every neighbourhood"""
    def __init__(s, folder): s.r = [Place(f[:-5]) for f in sorted(glob.glob(os.path.join(folder, 'd*.json')))]; s.l = [np.where(label(q) == WING, BODY, label(q)).astype(np.uint8) for q in s.r]
    def __call__(s, p, G, known, L, w):
        yy, xx = np.mgrid[0:N, 0:N].astype(np.float32); best = None; k = known.astype(np.float32); R = 25
        near = grow(~known, R); m = lambda v: cv2.boxFilter(v, -1, (2 * R + 1, 2 * R + 1), normalize=False)
        for q, lab in zip(s.r, s.l):
            wq = pushpull(np.where(q.has, 1 / np.maximum(q.z, 0.1), 0).astype(np.float32), q.has); wq = cv2.GaussianBlur(wq, (0, 0), 1.0); u, v = xx, yy
            for _ in range(4):          # (which pixel of the other picture shows the same point of the car: the two cameras stand almost alike)
                W_ = cv2.remap(wq, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); a, b = p.pixel(q.point(u + 0.5, v + 0.5, W_)); u, v = (u + (xx + 0.5 - a)).astype(np.float32), (v + (yy + 0.5 - b)).astype(np.float32)
            C_ = cv2.remap(q.pic, u, v, cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT).clip(0, 1); out = np.zeros_like(C_); out[..., 3] = C_[..., 3]
            c = k * (G[..., 3] > 0.9) * (C_[..., 3] > 0.9); n = np.maximum(m(c), 1e-3); e = 0
            for i in range(3):
                x, y = C_[..., i], G[..., i]; mx, my = m(x * c) / n, m(y * c) / n; A = ((m(x * y * c) / n - mx * my + 2e-4 * 0.8) / (m(x * x * c) / n - mx * mx + 2e-4)).clip(0, 3); B = my - A * mx; A, B = [cv2.GaussianBlur(pushpull(t, m(c) > 60), (0, 0), 6) for t in (A, B)]
                y_ = (A * x + B * C_[..., 3]).clip(0, 1); out[..., i] = np.minimum(y_, C_[..., 3]); e = e + (np.abs(y_ - y) * c * near).sum() / max((c * near).sum(), 1)
            if best is None or e < best[0]: P = q.point(u + 0.5, v + 0.5, W_); best = (e, out, 1 / np.maximum((P - p.e) @ p.fw, 0.1), cv2.remap(lab, u, v, cv2.INTER_NEAREST))
        s.off = best[0] / 3 * 255; soft = cv2.GaussianBlur(k, (0, 0), 1.0) * k; soft = np.where(known, np.maximum(soft, grow(~known, 1) * 0.0), 0)[..., None]; soft = np.where(grow(~known, 3)[..., None], soft, 1)
        return (G * soft + best[1] * (1 - soft)).astype(np.float32), np.where(known & (L != WING), w, best[2]).astype(np.float32), np.where(known & (L != WING), L, best[3]).astype(np.uint8)
    def flanks(s, p, L):
        """the mirrors with their feet, the doors' upper edge and the front wings, from a picture taken from the full height of the chase camera: on the hill the
        pictures were taken lower (the car stood level in them), and the wing hides all that. Drawn first. Second answer: on which side the place's own mirror is not whole"""
        if not hasattr(s, 'high'):
            q = s.high = max(s.r, key=lambda r: r.e[2]); x, y, z = q.at[..., 0], q.at[..., 1], q.at[..., 2]; lab = label(q); s.col = q.pic[..., :3] / np.maximum(q.pic[..., 3:], 1e-3); s.full = np.where(thin(q.has, 1)[..., None], s.col, pushpull(s.col, thin(q.has, 1))); s.deep = 0.999 * smoothed(np.where(q.has, 1 / np.maximum(q.z, 0.1), 0).astype(np.float32), thin(q.has, 1)); s.part = []
            for sg in (1, -1):
                side = q.has & (y * sg > 0); far = side & (lab == FAR); m = far | side & (lab == BODY) & (x > -1.25) & (np.abs(y) > 0.56) & (z < 1.04) & ((x < -0.35) | (np.abs(y) > 0.70)); m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, box(3))
                n, c, st, _ = cv2.connectedComponentsWithStats(m); m = np.isin(c, [i for i in range(1, n) if st[i, 4] > 400]); s.part.append((far & (z > 0.84) & (x < 0.7), side & (lab == BODY) & (np.abs(y) > 0.6) & (z > 0.7), m))
        q = s.high; out = []; poor = []; u, v = p.pixel(q.at); f = lambda a, how=cv2.INTER_LINEAR: cv2.remap(a, (u - 0.5).astype(np.float32), (v - 0.5).astype(np.float32), how, borderValue=0)
        mine = f(p.pic); own_ = f((L == FAR).astype(np.float32)); depth = f(np.where(p.has, p.z, 0).astype(np.float32), cv2.INTER_NEAREST); zq = (q.at - p.e) @ p.fw
        for i, (glass, flank, m) in enumerate(s.part):
            poor.append((own_[glass] > 0.5).mean() < 0.93); near = flank & (np.abs(depth - zq) < 0.02) & (mine[..., 3] > 0.98); g = np.median(mine[near][:, :3].mean(1)) / max(np.median(s.col[near].mean(1)), 0.02) if near.sum() > 200 else 1.0
            out.append((q, 'mirror%d' % i, BODYKIND, (s.full, np.clip(g, 0.6, 1.6)), m, s.deep))
        return out, poor
class Sides:
    """what the picture from behind does not see of the car's sides (doors, windows, wheels, front wings), from two pictures taken 30 degrees round it
    (saltline-ring-51508628643-3: d0300 and d3300). Shown only where a turned car opens it to the eye; its light is matched to the place's by one factor a colour"""
    def __init__(s, folder):
        s.r = []
        for n, sg in (('d3300', 1), ('d0300', -1)):
            q = Place(os.path.join(folder, n), 2048); x, y, z = q.at[..., 0], q.at[..., 1] * sg, q.at[..., 2]; col = q.pic[..., :3] / np.maximum(q.pic[..., 3:], 1e-3)
            ok = q.has & (y > 0.5) & ~((x < -1.25) & (z > 0.80) & (y < 0.84)) & ~((y > 0.93) & (z > 0.835) & (x > -0.05) & (x < 0.7)); glass = q.has & (y > 0.9) & (z > 0.80) & (x > -0.1) & (x < 0.8); wheel = np.zeros_like(ok)
            for cx, rr in ((WX, 0.365), (1.41, 0.405)): wheel |= ok & (y > 0.66) & (np.hypot(x - cx, z - WZ) < rr) & (z < 0.7)
            for cx in (WX, 1.41):          # (the spokes as a turning wheel shows them)
                face = wheel & (np.hypot(x - cx, z - WZ) < 0.272) & (y > 0.7); at = np.stack([x[face] - cx, z[face] - WZ], 1); tot = 0
                for a in np.linspace(0, 2 * np.pi / 5, 25)[:-1]: ca, sa = np.cos(a), np.sin(a); P = np.stack([cx + at[:, 0] * ca - at[:, 1] * sa, q.at[..., 1][face], WZ + at[:, 0] * sa + at[:, 1] * ca], 1); u, v = q.pixel(P); tot = tot + cv2.remap(col, (u - 0.5).astype(np.float32).reshape(-1, 1), (v - 0.5).astype(np.float32).reshape(-1, 1), cv2.INTER_LINEAR)[:, 0]
                col[face] = tot / 24
            tyre = wheel & (np.minimum(np.hypot(x - WX, z - WZ), np.hypot(x - 1.41, z - WZ)) > 0.33) & (y < 0.965) & (x < 0); ok &= ~tyre; wheel &= ~tyre          # (the rear tyres' tread belongs to the picture from behind)
            ok &= wheel | (x > -1.5) & (z < 1.03) & (y > 0.5 + 0.16 * np.clip((1.0 - z) / 0.2, 0, 1));             parts = []          # (each carried on a little under the other; what the mirror hides of the door filled in)
            for part, kind, more in ((ok & ~wheel, BODYKIND, 4), (wheel, LEFT if sg > 0 else RIGHT, 6)):
                m = cv2.morphologyEx(part.astype(np.uint8), cv2.MORPH_CLOSE, box(5)); m = (m > 0) | ((cv2.morphologyEx(m, cv2.MORPH_CLOSE, box(28)) > 0) & glass) if kind == BODYKIND else m > 0
                m |= grow(part, more) & ok; n, c, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8)); m = np.isin(c, [i for i in range(1, n) if st[i, 4] > 500])
                parts.append((kind, m, pushpull(col, thin(part, 1)), smoothed(np.where(q.has, 1 / np.maximum(q.z, 0.1), 0).astype(np.float32), part & thin(q.has, 1)) * 0.997))
            s.r.append((q, sg, ok, col, parts))
    def __call__(s, p):
        out = []
        for q, sg, ok, col, parts in s.r:
            k = np.nonzero((ok & (np.abs(q.at[..., 1]) > 0.55) & (q.at[..., 2] > 0.4)).ravel())[0][::3]; at = q.at.reshape(-1, 3)[k][:, None]; ck = col.reshape(-1, 3)[k][:, None]; u, v = p.pixel(at); z = (at - p.e) @ p.fw; f = lambda a, how: cv2.remap(a, (u - 0.5).astype(np.float32), (v - 0.5).astype(np.float32), how, borderValue=0)
            there = f(thin(p.has, 2).astype(np.uint8), cv2.INTER_NEAREST) > 0; zp = f(np.where(p.has, p.z, 99).astype(np.float32), cv2.INTER_NEAREST)
            both = there & (np.abs(z - zp) < 0.012); mine = f(p.pic[..., :3], cv2.INTER_LINEAR)
            g = np.clip(np.median(mine[both], 0) / np.maximum(np.median(ck[both], 0), 0.02), 0.6, 1.5) if both.sum() > 100 else np.ones(3); g = 0.15 * g + 0.85 * g.mean()
            for kind, m, F, w in parts: out.append((q, 'skin%d%s' % (sg < 0, 'w' if kind else ''), kind, (F, g), m, w))
        return out
def cut(p, know=None, short=False):
    """the picture as surfaces, farthest first: [(name, kind, colour, alpha, 1/depth, where it is)]"""
    L = label(p); w = np.where(p.has, 1 / np.maximum(p.z, 0.1), 0).astype(np.float32); G = p.pic; full = np.ones(L.shape, bool); S = {}
    Fw, aw, known, Gw = peel(G, L == WING, (L > 0) & (L != WING), full); S['wing'] = (Fw, aw, 1.004 * smoothed(w, thin(L == WING, 1) | ((L == WING) & ~grow(thin(L == WING, 1), 2))))          # (a finger's breadth nearer than it is: its feet stand on the tail)
    x, y, z = p.at[..., 0], np.abs(p.at[..., 1]), p.at[..., 2]; foot = p.has & (L == BODY) & (np.abs(y - 0.3125) < 0.05) & (x < -1.5) & (x > -1.72) & (z > 0.84) & (z < 0.935); known = known | foot; Gw = np.where(foot[..., None], G, Gw)          # (the pylons' shoes lie flat on the tail: they stay with it)
    # what the wing hides of the body: from another picture without it (know), or from the pixels round it
    if know is not None: G1, w1, L1 = know(p, Gw, known, L, w)
    else:
        G1 = np.where(known[..., None], G, pushpull(G, known)); G1[..., 3] = np.where(known, G[..., 3], np.clip((G1[..., 3] - 0.5) * 4 + 0.5, 0, 1)); G1[..., :3] *= np.where(known, 1, G1[..., 3] / np.maximum(pushpull(G[..., 3], known), 1e-3))[..., None]
        _, ix = cv2.distanceTransformWithLabels((~(known & (L != WING))).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL); at = np.zeros(ix.max() + 1, np.uint8); src = known & (L != WING); at[ix[src]] = L[src]; L1 = np.where(src, L, at[ix]); L1[(L1 == 0) & (G1[..., 3] > 0.5)] = BODY; L1[G1[..., 3] <= 0.5] = 0; w1 = w
    L1 = np.where(L1 == WING, BODY, L1); G1 = np.where(foot[..., None], G, G1); b = L1 == BODY; Fb, ab, known2, _ = peel(G1, b, (L1 > 0) & ~b, full); hid = ab > 0.97; wb = smoothed(w1, b & (known | (know is not None)) & thin(p.has | ~known, 1)); S['body'] = (Fb, ab, wb)
    solid = thin(b, 1); up = lambda m, n, k: cv2.dilate(m.astype(np.uint8), np.ones((n, k), np.uint8)) > 0
    # the wheels, their hubs and arms, carried on under the body: upward behind the arches, the arms inward
    th, wt, q, on, inner = tread(p, None, None, b); tyre = (L1 == WHEEL) & on & (np.abs(p.at[..., 0] - q[..., 0]) < 0.05)
    for name, sg, kind in (('left', 1, LEFT), ('right', -1, RIGHT)):
        m = (L1 == WHEEL) & (p.at[..., 1] * sg > 0); m = m & ~((np.abs(p.at[..., 1]) < 0.62) & (p.at[..., 2] < 0.15)); mine = on & (q[..., 1] * sg > 0)
        G2 = np.where((known2 | m)[..., None], G1, 0); F, a, _, _ = peel(G2, m, b, known2 | m); core = core_(m, 2) & (G1[..., 3] > 0.98)
        k = np.ones((45, 1), np.uint8); k2 = np.ones((1, 61), np.uint8); kk = np.zeros((71, 1), np.uint8); kk[35:] = 1          # (dilate up only)
        more = (cv2.dilate(m.astype(np.uint8), kk) > 0) | (cv2.dilate((m & ~grow(tyre, 3)).astype(np.uint8), k2) > 0); 
        # (the tyre's shoulder where it goes under the arch: no wider further up)
        ay = np.abs(q[..., 1]); rim = np.where(m & on, ay, 0).max(1); free = np.nonzero((rim > 0.9) & (np.where(b & (p.at[..., 1] * sg > 0), ay, 0).max(1) < rim))[0]; wide = (np.median(rim[free[:6]]) if len(free) > 6 else 1.0) - np.maximum(0, (free[0] if len(free) > 6 else 0) - np.arange(N))[:, None] * 0.0012
        more &= grow(hid, 2) & b & ~core & (inner | on & (np.abs(q[..., 1]) < wide - 0.002)); touch = grow(b, 2)
        a = np.where(core | more | (grow(m, 1) & touch & (G1[..., 3] > 0.97)), 1, a)
        # (how far up the tread is seen, at each place across the tyre)
        j = np.clip((np.abs(q[..., 1]) - 0.65) / 0.01, 0, 39).astype(int); see = tyre & mine & core_(tyre, 2) & ~grow(b, 2); top = np.full(40, -9.0); np.maximum.at(top, j[see], th[see]); top = np.minimum(np.minimum(top, np.roll(top, 1)), np.roll(top, -1))[j]
        high = mine & (more | (m & touch)) & (th > top - 0.02) & (top > -1); n = np.ceil((th - (top - 0.03)) / (2 * np.pi / 60)); src = q.copy(); t2 = th - n * 2 * np.pi / 60; src[..., 0] = WX - WR * np.cos(t2); src[..., 2] = WZ + WR * np.sin(t2)
        u, v = p.pixel(src); got = cv2.remap(np.where(core[..., None], F, 0).astype(np.float32), (u - 0.5).astype(np.float32), (v - 0.5).astype(np.float32), cv2.INTER_LINEAR); F = np.where((high & (got.sum(-1) > 0.01))[..., None], got * 0.8, F); F = np.where((more & (ay > 0.95) & (got.sum(-1) <= 0.01))[..., None], np.minimum(F, np.median(F[tyre & mine & core], 0) * 1.1), F) if (tyre & mine & core).any() else F
        wq = smoothed(w1, thin(m, 1)); wq = np.where(high & grow(tyre, 60), wt, wq); S[name] = (F, a, wq)
    m = L1 == FAR; G2 = np.where((known2 | m)[..., None], G1, 0); F, a, _, _ = peel(G2, m, b, known2 | m); more = m.copy(); mid = np.median(np.nonzero(b)[1])          # (inward and falling: the bonnet lies lower than the wings)
    for k in range(1, 5 if short else 23): v = np.float32([[1, 0, k], [0, 1, k * 0.4]]); l = m.copy(); l[:, int(mid):] = 0; r = m & ~l; more |= (cv2.warpAffine(l.astype(np.uint8), v, (N, N), flags=0) + cv2.warpAffine(r.astype(np.uint8), v * [[1, 1, -1], [1, 1, 1]], (N, N), flags=0)) > 0
    more = cv2.morphologyEx(more.astype(np.uint8), cv2.MORPH_CLOSE, box(3)); more = cv2.morphologyEx(more, cv2.MORPH_OPEN, box(2)) > 0; more &= grow(hid, 2) & b & (~grow(G1[..., 3] < 0.5, 7) | grow(m, 2)); a = np.where(more | (grow(m, 1) & grow(b, 2) & (G1[..., 3] > 0.97)), 1, a); S['far'] = (F, a, smoothed(w1, thin(m, 1)))
    # stacked as they are, the surfaces must give the picture itself: what is left over goes into the nearer one's colour at the edges
    pre = lambda n: np.dstack([S[n][0] * S[n][1][..., None], S[n][1]]); under = pre('far')
    for n in ('left', 'right', 'body', 'wing'):
        F, a, w_ = S[n]; goal = G if n == 'wing' else np.where(known2[..., None] | b[..., None], G1, 0)
        if n in ('body', 'wing'): fit = (goal[..., :3] - under[..., :3] * (1 - a[..., None])) / np.maximum(a[..., None], 0.05); e = (a > 0.35) & (goal[..., 3] > 0.5); F = np.where(e[..., None], fit.clip(0, 1), F).astype(np.float32); S[n] = (F, a, w_)
        if n in ('wing', 'body'):          # (and what the nearer one's edge cannot take, into what lies under it)
            o = 'body' if n == 'wing' else 'far'; Fo, ao, wo = S[o]; e = (a > 0) & (a < 0.93) & (ao > 0.9) & (goal[..., 3] > 0.9); rest = goal[..., :3] - F * a[..., None] - under[..., :3] * (1 - a[..., None]); S[o] = (np.where(e[..., None], Fo + rest / np.maximum(1 - a[..., None], 0.07), Fo).clip(0, 1).astype(np.float32), ao, wo)
        under = pre(n) + under * (1 - a[..., None])
    return S, L, L1
ORDER = [('far', BODYKIND), ('left', LEFT), ('right', RIGHT), ('body', BODYKIND), ('wing', BODYKIND)]          # drawn in this order, so what is nearer covers what is farther
def surface(p, w, use, tol=1.0, least=4):
    """1/depth as triangles: corners (pixels), triangles"""
    g = np.pad(w, 1, mode='edge'); g = ((g[:-1, :-1] + g[1:, :-1] + g[:-1, 1:] + g[1:, 1:]) / 4).astype(np.float32); g = np.ascontiguousarray(g); k = np.ascontiguousarray((p.f * 0.2 / np.maximum(g, 0.05)).astype(np.float32))
    vx = np.zeros((200000, 2), np.int32); tr = np.zeros((400000, 3), np.int32); nv = ctypes.c_int(0); u = np.ascontiguousarray(use.astype(np.uint8))
    nt = C.mesh(P_(g), P_(k), P_(u), len(w), ctypes.c_float(tol), least, P_(vx), len(vx), P_(tr), len(tr), ctypes.byref(nv)); assert nt <= len(tr) and nv.value <= len(vx); vx = vx[:nv.value]; return vx, tr[:nt], g[vx[:, 1], vx[:, 0]]
ONCE = {}
def pack(p, S, skins=()):
    """the surfaces' colours in one picture, each moved as a whole; their meshes in the car's own axes"""
    B = 4; parts = []; off = {}; small = lambda m: cv2.dilate(m.astype(np.uint8).reshape(N // B, B, N // B, B).max((1, 3)), box(1))
    for n, kind in [ORDER[3], ORDER[4], ORDER[1], ORDER[2], ORDER[0]]:          # (the body first: the others find room round it)
        use = grow(S[n][1] > 0, 1); halves = [(n, use)]
        if n == 'far' and use.any(): c = int(np.nonzero(use)[1].mean()); l = use.copy(); l[:, c:] = 0; r = use.copy(); r[:, :c] = 0; halves = [('far0', l), ('far1', r)]
        for nm, m in halves:
            if not m.any(): continue
            xy, tri, w = surface(p, S[n][2], m); over = m.astype(np.uint8); [cv2.fillConvexPoly(over, q, 1) for q in xy[tri].astype(np.int32)]; parts.append((nm, n, kind, m, over > 0, xy, tri, w))          # over: all the triangles cover
    for q, nm, kind, F, m, w in skins:          # (at half the size: only slivers of them are ever seen)
        if nm not in ONCE:
            big = nm.startswith('mirror'); half = 1 if big else 2; xy, tri, w = surface(q, w, m, 1.0 if big else 1.5, 4 if big else 8); z = 1 / np.maximum(w, 0.05); tri = tri[(z[tri].max(1) - z[tri].min(1)) < (1.6 if big else 0.4)]; over = np.zeros((N, N), np.uint8); [cv2.fillConvexPoly(over, c, 1) for c in (xy[tri] / half).round().astype(np.int32)]
            a = np.where(grow(m, 1), q.pic[..., 3], 0).astype(np.float32) if big else cv2.resize(np.where(m, np.where(q.has, q.pic[..., 3], 1), 0).astype(np.float32), (N, N), interpolation=cv2.INTER_AREA)
            ONCE[nm] = (F[0] if big else cv2.resize(F[0], (N, N), interpolation=cv2.INTER_AREA), a, (over > 0) & (a > 0), over > 0, xy, tri, w, kind | (ALWAYS if big else SKIRT))
        C_, a, m_, over, xy, tri, w, kind = ONCE[nm]; S[nm] = ((C_ * F[1]).clip(0, 1).astype(np.float32), a, None); parts.append((nm, nm, kind, m_, over, xy, tri, (w, q)))
    s = small(parts[0][4]); ys, xs = np.nonzero(s); tx, ty = xs.min(), ys.min(); W = max(960, (xs.max() + 1 - tx) * B); occ = np.zeros((2 * N // B, W // B), np.uint8); i = s[ty:, tx:tx + W // B]; occ[:len(i)] = i; off['body'] = (-tx * B, -ty * B)
    for nm, n, kind, m, over, *_ in parts[1:]:
        s = small(over); ys, xs = np.nonzero(s); y0, x0 = ys.min(), xs.min(); k = s[y0:ys.max() + 1, x0:xs.max() + 1]; q = cv2.matchTemplate(occ.astype(np.float32), k.astype(np.float32), cv2.TM_CCORR); yy, xx = np.nonzero(q < 0.5); j = np.lexsort((xx, yy))[0]; yy, xx = yy[j], xx[j]; occ[yy:yy + k.shape[0], xx:xx + k.shape[1]] |= k; off[nm] = ((xx - x0) * B, (yy - y0) * B)
    H = max(1040, (np.nonzero(occ.any(1))[0].max() + 1) * B)          # (one size for all places: the phone writes the next picture over the last)
    atlas = np.zeros((H, W, 4), np.float32); V, T, R = [], [], []; nv = 0; G = np.zeros((H, W), bool)
    for nm, n, kind, m, over, *_ in parts:
        F, a, w = S[n]; ox, oy = off[nm]; ys, xs = np.nonzero(m); atlas[ys + oy, xs + ox, :3] = F[ys, xs]; atlas[ys + oy, xs + ox, 3] = a[ys, xs]; G[ys + oy, xs + ox] = a[ys, xs] > 0
    atlas[..., :3] = pushpull(atlas[..., :3], G)
    def add(xy, w, tri, kind, o, name, uv=None, at=None):
        nonlocal nv
        q = np.zeros(len(tri) and (len(xy) if at is None else len(at)), VT); at = p.point(xy[:, 0], xy[:, 1], w) if at is None else at; q['at'] = np.round(at * 1e4).clip(-32767, 32767); q['kind'] = kind; q['uv'] = np.round((xy + np.array(o)) * 32).clip(0, 65535); q['off'] = np.array(o) - [p.x0, p.y0]; R.append((name, sum(len(t) for t in T) * 3, len(tri) * 3)); V.append(q); T.append(tri + nv); nv += len(q)
    # the flanks: from the outline straight ahead, as far as they stay hidden behind the car while it stands as it was taken; a car that turns shows them
    shown = np.zeros((N, N), np.float32)
    for n in ('left', 'right', 'body', 'wing'): shown = np.maximum(shown, S[n][1])          # (not the mirrors: a flank would stand before them)
    solid = cv2.erode((shown > 0.98).astype(np.uint8), box(1))
    for n, kind in (('body', BODYKIND), ('left', LEFT), ('right', RIGHT)) if not len(skins) else ():
        F, a, w = S[n]; m = thin((a > 0.98) & (shown > 0.98), 1); rows = np.nonzero(m.any(1))[0]
        for sg in ((1, -1) if n == 'body' else ((1,) if n == 'left' else (-1,))):
            pts = []
            for y in rows[::3]:
                xs = np.nonzero(m[y])[0]; x = xs[0] if sg > 0 else xs[-1]
                if w[y, x] <= 0: continue
                at = p.point(np.float64(x + 0.5), np.float64(y + 0.5), w[y, x]); far = min(1.7, at[0] + 3) if n == 'body' else WX + np.sqrt(max(0, WR ** 2 - (at[2] - WZ) ** 2)); end = at[0]
                if at[1] * sg < 0.3 or at[2] > 0.74: continue
                for X in np.linspace(at[0], far, 24)[1:]:
                    u, v = p.pixel(np.array([X, at[1], at[2]])); u, v = int(u), int(v)
                    if not (0 <= u < N and 0 <= v < N) or (not solid[v, u] and X > at[0] + 0.12): break
                    end = X
                pts.append((x + 0.5, y + 0.5, at, end))
            if len(pts) < 4: continue
            e = cv2.erode(np.array([q[3] for q in pts], np.float32).reshape(-1, 1), np.ones((5, 1), np.uint8)).ravel(); uv = np.array([[q[0], q[1]] for q in pts]); A = np.array([q[2] for q in pts]); E = A.copy(); E[:, 0] = np.maximum(A[:, 0], e); E[:, 1] *= 1 - 0.09 * np.clip((E[:, 0] - A[:, 0]) / 1.5, 0, 1) * (n == 'body'); k = len(pts)          # (the doors stand in from the rear wings)
            i = np.arange(k - 1); gap = (np.abs(np.diff(uv[:, 1])) < 7) & (np.abs(np.diff(uv[:, 0])) < 12); near = np.abs(np.diff(A, axis=0)).max(1) < 0.25; i = i[gap & near]; tri = np.vstack([np.stack([i, i + 1, i + k], 1), np.stack([i + 1, i + k + 1, i + k], 1)])
            add(np.vstack([uv, uv]), None, tri, kind | SKIRT, off[n], 'flank', at=np.vstack([A, E]))
    for nm, n, kind, m, over, xy, tri, w in parts:
        if kind & (SKIRT | ALWAYS): add(xy / (1.0 if kind & ALWAYS else 2.0), None, tri, kind, off[nm], nm, at=w[1].point(xy[:, 0].astype(float), xy[:, 1].astype(float), w[0]))
    for o_, _ in ORDER:
        for nm, n, kind, m, over, xy, tri, w in parts:
            if n == o_: add(xy.astype(float), w, tri, kind, off[nm], nm)
    return atlas, np.concatenate(V), np.concatenate(T), R
def save(base, atlas, V, T, R, astc=None, keep=False):
    a = np.dstack([atlas[..., :3], atlas[..., 3]]); png = base + '-c.png'; cv2.imwrite(png, np.round(a.clip(0, 1) * 255).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 1]); H, W = a.shape[:2]
    if astc: subprocess.run([astc, '-cl', png, base + '-c.astc', '4x4', '-medium', '-silent'], check=True)
    if not keep: os.remove(png)
    assert len(V) < 65536
    with open(base + '.m', 'wb') as f: f.write(b'CUT1' + struct.pack('<3I', len(V), T.size, len(R))); [f.write(struct.pack('<8sII', n.encode()[:8], a_, c_)) for n, a_, c_ in R]; f.write(V.tobytes()); f.write(T.astype('<u2').tobytes())
def main(out, index, folders):
    os.makedirs(out, exist_ok=True); base = {}
    for d in folders:
        for f in sorted(glob.glob(os.path.join(d, 'd*.json'))): base[os.path.basename(f)[1:-5]] = f[:-5]
    only = os.environ.get('PLACES'); names = [n for n in sorted(base) if not only or n in only.split()]; part, of = [int(q) for q in os.environ.get('PART', '0 1').split()]; know = Without(os.environ['WITHOUT']) if os.environ.get('WITHOUT') else None; sides = Sides(os.environ['SIDES']) if os.environ.get('SIDES') else None
    for n in names[part::of]:
        p = Place(base[n]); S, L, L1 = cut(p, know, sides is not None); skins = sides(p) if sides else []
        if know:
            under, poor = know.flanks(p, L); skins = skins + under; F, a, w = S['far']; a = a.copy(); mid = np.arange(N)[None, :] < np.median(np.nonzero(L == BODY)[1])
            if poor[0]: a[np.broadcast_to(mid, a.shape)] = 0
            if poor[1]: a[np.broadcast_to(~mid, a.shape)] = 0
            S['far'] = (F, a, w)
        atlas, V, T, R = pack(p, S, skins); save(os.path.join(out, 'k' + n), atlas, V, T, R, os.environ.get('ASTC_BIN'), os.environ.get('KEEP') == '1')
        print('k' + n, 'atlas %d x %d' % atlas.shape[1::-1], 'off %.1f' % know.off if know else '', 'corners', len(V), 'triangles', len(T), {n_: c // 3 for n_, _, c in R}, flush=True)
    j = json.load(open(index)); j['car']['mesh'] = 1; miss = {c['name'] for c in j['car']['views']} - {'k' + n for n in base}; print('places without a picture:', miss or 'none'); json.dump(j, open(os.path.join(out, 'index.json'), 'w'))
if __name__ == '__main__': main(sys.argv[1], sys.argv[2], sys.argv[3:])
