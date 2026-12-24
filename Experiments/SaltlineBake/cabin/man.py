"""SALTLINE: the driver dressed (numpy; driver.py poses him): race suit, gloves, boots, full helmet, belts, head restraint. man.PARTS: name -> points, faces, material of each face; man.arms(angle): his body with the steering wheel turned."""
import os, sys, math, ctypes
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import driver as D
MH = os.environ.get('MH', '/tmp/cab/mh'); RT = ctypes.CDLL(os.environ.get('RT_SO', '/tmp/cab/rt.so')); fp = lambda a: a.ctypes.data_as(ctypes.POINTER(ctypes.c_float)); ip = lambda a: a.ctypes.data_as(ctypes.POINTER(ctypes.c_int))
BLUE, WHITE, DARK, RED = (0.012, 0.035, 0.14), (0.62, 0.62, 0.60), (0.018, 0.018, 0.021), (0.36, 0.012, 0.012)
MATS = dict(suit=(*BLUE, .82, 0, 0), white=(*WHITE, .8, 0, 0), glove=(*DARK, .7, 0, 0), gred=(*RED, .7, 0, 0), boot=(*DARK, .55, 0, 0), belt=(*RED, .55, 0, 0), buckle=(.5, .5, .5, .3, 1, 0), shell=(.70, .71, .72, .12, 0, 0), stripe=(*BLUE, .12, 0, 0), visor=(.004, .005, .008, .03, 0, 0), seal=(.01, .01, .01, .6, 0, 0), hans=(.012, .012, .013, .3, 0, 0), skin=(.03, .03, .033, .9, 0, 0))
PARTS = {}
def tris(F, w):
    T, K = [], []
    for f, k in zip(F, w):
        T.append([f[0], f[1], f[2]]); K.append(k)
        if len(f) > 3: T.append([f[0], f[2], f[3]]); K.append(k)
    return np.array(T, np.int32), np.array(K)
def mesh(name, V, F, mats, which):
    n = 1; m = name
    while m in PARTS: n += 1; m = name + str(n)
    T, K = tris(F, which); PARTS[m] = (np.asarray(V, float), T, [mats[k] for k in K]); return m
def cut(T, M, fields):
    """triangles cut where a field (a value at every point) goes through nought. T; M: sparse, every point as a mix of the first ones. Returns both, with the new points"""
    from scipy.sparse import csr_matrix, vstack
    for f in fields:
        v = M @ f; v = np.where(np.abs(v) < 1e-5, 1e-5, v); new = {}; I, J, X = [], [], []; out = []; n0 = M.shape[0]
        def mid(i, j):
            k = (min(i, j), max(i, j))
            if k not in new: new[k] = n0 + len(new); t = v[k[0]] / (v[k[0]] - v[k[1]]); I.append(len(new) - 1); J.append(k); X.append((1 - t, t))
            return new[k]
        pos = v > 0; mixed = pos[T].any(1) & ~pos[T].all(1); out = [T[~mixed]]; more = []
        for t in T[mixed]:
            k = [q for q in range(3) if pos[t[q]] != pos[t[(q + 1) % 3]] and pos[t[q]] != pos[t[(q + 2) % 3]]][0]; a, b, c = int(t[k]), int(t[(k + 1) % 3]), int(t[(k + 2) % 3]); p, q = mid(a, b), mid(a, c); more += [(a, p, q), (p, b, c), (p, c, q)]
        if more: T = np.concatenate([out[0], np.array(more, T.dtype)]); r = np.repeat(np.arange(len(new)), 2); M = vstack([M, csr_matrix((np.array(X).ravel(), (r, np.array(J).ravel())), shape=(len(new), n0)) @ M]).tocsr()
    return T, M
def loaded(parts, extra=None):          # the tree of boxes over these triangles
    P, N, M, names = [], [], [], []
    for V, T, k in parts:
        n = normals(V, T); P.append(V[T]); N.append(n[T]); M += k
    allm = sorted(set(M)); mats = np.array([MATS[m] for m in allm], np.float32); idx = np.array([allm.index(m) for m in M], np.int32); P = np.concatenate(P).astype(np.float32); N = np.concatenate(N).astype(np.float32)
    if extra is not None: P = np.concatenate([P, extra[0]]); N = np.concatenate([N, extra[1]]); idx = np.concatenate([idx, extra[2] + len(allm)]).astype(np.int32); mats = np.concatenate([mats, extra[3]]).astype(np.float32)
    P = np.ascontiguousarray(P, np.float32); N = np.ascontiguousarray(N, np.float32); RT.build(len(P), fp(P), fp(N), ip(idx), fp(mats)); return P, N, idx, mats
def Cast(name):
    keep_ = loaded([PARTS[name]])
    def at(o, d):
        o = np.array(o, np.float32); d = np.array(d, np.float32); t = np.zeros(1, np.float32); i = np.zeros(1, np.int32); RT.cast(1, fp(o), fp(d), fp(t), ip(i)); return o + d * t[0] if i[0] >= 0 else None
    at.keep = keep_; return at
B = D.Body(MH); V, R, H = D.seat(B, 0.0); use = B.use; back = -np.ones(len(V), int); back[use] = np.arange(len(use)); F = [[back[i] for i in f] for f in B.faces]; rest = B.rest[use]
print('DRIVER places', {k: np.round(H[k], 3).tolist() for k in ('head', 'wrist.L', 'wrist.R', 'foot.L', 'lowerarm01.L', 'lowerleg01.L') if k in H}, flush=True)
# what he wears, by the bone that moves each point
W = B.W[use]; names = B.names; grp = lambda f: W[:, [i for i, n in enumerate(names) if f(n)]].sum(1)
hand = grp(lambda n: n.startswith(('wrist', 'finger', 'metacarpal'))); foot = grp(lambda n: n.startswith(('foot', 'toe'))); head = grp(lambda n: n.startswith(('head', 'jaw', 'eye', 'tongue', 'oris', 'orbicular', 'levator', 'special', 'temporalis', 'risorius', 'oculi', 'neck03', 'neck02')))
def normals(V, F):
    n = np.zeros_like(V); T = np.array([[f[0], f[1], f[2]] for f in F] + [[f[0], f[2], f[3]] for f in F if len(f) > 3]); c = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    for k in range(3): np.add.at(n, T[:, k], c)
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)
E = np.unique(np.sort(np.array([[f[i], f[(i + 1) % len(f)]] for f in F for i in range(len(f))]), 1), axis=0); deg = np.bincount(E.ravel(), minlength=len(rest))[:, None]
def calm(V, w, n):          # neighbours drawn together where w says so: toes and bare anatomy become boot and cloth
    for _ in range(n):
        s = np.zeros_like(V); np.add.at(s, E[:, 0], V[E[:, 1]]); np.add.at(s, E[:, 1], V[E[:, 0]]); V = V + w[:, None] * (s / np.maximum(deg, 1) - V) * 0.6
    return V
rng = np.random.default_rng(5); waves = [(rng.normal(size=3) * f, rng.uniform(0, 6.28), a) for f, a in ((22, .0032), (31, .0026), (47, .0018), (63, .0011)) for _ in range(4)]
fold = sum(a * np.sin(rest @ k + p) for k, p, a in waves); limbw = 1 - np.clip(hand + foot + head, 0, 1)
def dressed(Vall):          # the clothes over the body in this pose
    P = calm(Vall[use], np.clip(foot * 1.0 + 0.45 * limbw + 0.10 * hand, 0, 1), 7); N = normals(P, F); return P + N * (0.013 * limbw + 0.0035 * hand + 0.008 * foot + fold * limbw)[:, None]
P0 = dressed(V); fc = np.array([rest[f].mean(0) for f in F]); fh, ff, fd = (np.array([w[f].mean() for f in F]) for w in (hand, foot, head)); mats = ['suit', 'white', 'glove', 'gred', 'boot', 'skin']
from scipy.sparse import identity
tall = rest[:, 2].max(); side = np.abs(rest[:, 1]); line = np.interp(side, [0.0, 0.2, 0.75], [tall * .81, tall * .80, tall * .62]); z = rest[:, 2]
f_arm = np.minimum(0.020 - np.abs(z - line), side - 0.19); f_chest = np.minimum(0.022 - np.abs(z - tall * 0.745), 0.215 - side); f_leg = np.minimum(tall * 0.47 - z, side - 0.165)
FIELDS = [f_arm, f_chest, f_leg, hand - .5, foot - .5, head - .4]; T0, _ = tris(F, [0] * len(F)); T0 = T0[(fd_ := head[T0].mean(1)) < 0.93]; T1, MIXED = cut(T0, identity(len(rest), format='csr'), FIELDS)
val = [(MIXED @ f)[T1].mean(1) > 0 for f in FIELDS]; which = np.where(val[0] | val[1] | val[2], 1, 0); which[val[3]] = 2; which[val[4]] = 4; which[val[5]] = 5; body = mesh('dr_body', MIXED @ P0, T1, mats, which)
# the helmet round the head's middle; the collar of the head restraint; belts
hc = H['head'] + R['head'] @ np.array([0.022, 0.0, 0.088]); hp, hf, hk = D.helmet(); hw = R['head'] @ D.rot([0, 1, 0], math.radians(2)); el = hp / np.linalg.norm(hp, axis=1, keepdims=True); hfc = np.array([el[f].mean(0) for f in hf])
az = np.arctan2(el[:, 1], el[:, 0]); ev = np.arcsin(np.clip(hp[:, 2] / np.linalg.norm(hp, axis=1), -1, 1)); w_ = np.abs(az) / 1.32; top_, low_ = 0.50 - .16 * w_ ** 2, -.20 + .12 * w_ ** 2
f_vis = np.minimum(np.minimum(ev - low_ - .035, top_ - .035 - ev), (.955 - w_) * .5); f_seal = np.minimum(np.minimum(ev - low_, top_ - ev), (1 - w_) * .5); f_mid = np.minimum(.17 - np.abs(el[:, 1]), el[:, 2] - .15); f_chin = .05 - np.abs(el[:, 2] + 0.50 - 0.2 * el[:, 0]); f_neck = el[:, 2].min() + .03 - el[:, 2]
HF = [f_seal, f_vis, f_mid, f_chin, f_neck]; ht, _ = tris(hf, [0] * len(hf)); ht, hm = cut(ht, identity(len(hp), format='csr'), HF); hv = [(hm @ f)[ht].mean(1) > 0 for f in HF]; hk = np.where(hv[2] | hv[3], 4, 0); hk[hv[0]] = 2; hk[hv[1]] = 1; hk[hv[4]] = 3
helmet = mesh('dr_helmet', (hm @ hp) @ hw.T + hc, ht, ['shell', 'visor', 'seal', 'seal', 'stripe'], hk)
print('DRIVER helmet top z %.3f front x %.3f' % ((hp @ hw.T + hc)[:, 2].max(), (hp @ hw.T + hc)[:, 0].max()), flush=True)
def tube(name, pts, r, m, n=12, flat=None):
    pts = np.array(pts, float); V, F = [], []
    for i, p in enumerate(pts):
        t = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]; t /= np.linalg.norm(t); u = np.cross(t, [0, 0, 1.0]); u = u / np.linalg.norm(u) if np.linalg.norm(u) > .1 else np.array([0, 1.0, 0]); w = np.cross(t, u)
        for k in range(n): a_ = 2 * math.pi * k / n; V.append(p + u * math.cos(a_) * r + w * math.sin(a_) * (flat or r))
    for i in range(len(pts) - 1):
        for k in range(n): F.append([i * n + k, (i + 1) * n + k, (i + 1) * n + (k + 1) % n, i * n + (k + 1) % n])
    return mesh(name, V, F, [m], [0] * len(F))
caster = Cast(body); up = R[[n for n in B.order if n.startswith('spine01')][0]] @ np.array([0, 0, 1.0]); fwd = R['spine01'] @ np.array([1.0, 0, 0])
def on(p, off=0.004):          # the clothes' surface before this point
    h = caster(p + fwd * 0.5, -fwd); return h + fwd * off if h is not None else p
sh = H['spine01'] if 'spine01' in H else H['neck01']; nk = H['neck01']; lap = np.array([0.70, 0.0, 0.36]); objs = [body, helmet]
def strap(name, path, wide, m='belt'):
    V, F = [], []; path = np.array(path)
    for i, p in enumerate(path):
        t = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]; t /= np.linalg.norm(t); s = np.cross(t, fwd); s /= np.linalg.norm(s); V += [p - s * wide / 2, p + s * wide / 2]
    F = [[2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2] for i in range(len(path) - 1)]; return mesh(name, V, F, [m], [0] * len(F))
buck = on(np.array([0.585, 0, 0.37]))
for sg in (1, -1):
    top = nk + np.array([-0.03, sg * 0.085, -0.02]); pts = [top - up * 0.02 - fwd * 0.12 + np.array([0, 0, .05])] + [on(top + (buck + np.array([0, sg * .03, 0]) - top) * k) for k in np.linspace(0.04, 1, 22)]; objs.append(strap('dr_belt', pts, 0.055))
    hipp = np.array([0.50, sg * 0.21, 0.24]); objs.append(strap('dr_lap', [hipp] + [on(hipp + (buck - hipp) * k) for k in np.linspace(.15, 1, 12)], 0.05))
o = tube('dr_buckle', [buck - fwd * .004, buck + fwd * .016], 0.034, 'buckle', 20); objs.append(o)
col = [nk + R['spine01'] @ np.array([-0.055 * math.cos(q) + 0.005, 0.105 * math.sin(q), 0.035 + 0.02 * math.cos(q)]) for q in np.linspace(-2.2, 2.2, 22)]; objs.append(tube('dr_hans', col, 0.02, 'hans', 12, 0.013))
def arms(angle):
    """his body with the steering wheel turned by this much (radians, to the left)"""
    return MIXED @ dressed(D.seat(B, angle)[0])
