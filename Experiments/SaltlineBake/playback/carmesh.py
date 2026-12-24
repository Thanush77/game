"""SALTLINE: the cloud's own car as one mesh for the phone (Body.swift; README.md, 'The car as one solid body').
  python3 carmesh.py CAR.npz PICTURES OUT      STAGE=2: the second stage (Body.swift, -car-live): body2.*, e*.astc, i*.astc. CAR.npz: carmesh_export.py (branch saltline-carmesh-*); PICTURES: d*.json/.png/.z.npz, the car from every side (branches saltline-ring-51508628643-*,
      saltline-ring-51513622507-*), and in PICTURES/high the same from a metre higher (saltline-carhigh-*) -> OUT/body.bin, body.json, h*.astc (with ASTC_BIN), index.json
  body.bin: corners of 32 bytes (x, y, z in tenths of a millimetre and the part, 16 bit; normal and gloss (0 to 100; -100 a brake disc), 4 x 8 bit; six colours of 3 x 8 bit, 2 bytes empty), then the triangles (16 bit) in four stretches (body.json most, wing, slow, fast: `stretch`).
The model's triangles that no camera round the car can see are left out, the paint is cut open where the tail's openings are (as p40_car.py does with transparency), each tyre is one turned
shape, with a disc as far out as the spokes reach for when it turns fast (the pictures give it its spokes, smeared), and the rest is thinned out to what differs from the full car by under a millimetre."""
import numpy as np, cv2, json, os, sys, glob, math, ctypes, subprocess, time
from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = os.environ.get('CM_TMP', '/tmp'); fp, ip, dp = [ctypes.POINTER(t) for t in (ctypes.c_float, ctypes.c_int32, ctypes.c_double)]; SCALE = 0.946; DS = 0.5; NS = 6; SECOND = os.environ.get('STAGE') == '2'; RIM = float(os.environ.get('KEEP_RIM', '0.25'))
def built(src, cc, *more):
    so = os.path.join(TMP, os.path.splitext(src)[0] + '-%d.so' % os.getuid()); s = os.path.join(HERE, src)
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(s): subprocess.run([cc, '-O3', '-march=native', '-shared', '-fPIC', *more, s, '-o', so + '.new', '-lm'], check=True); os.replace(so + '.new', so)
    return ctypes.CDLL(so)
C = built('carmesh.c', 'gcc', '-ffast-math'); QEM = built('carmesh_qem.cpp', 'g++')
class Src(ctypes.Structure): _fields_ = [('e', ctypes.c_float * 3), ('r', ctypes.c_float * 3), ('d', ctypes.c_float * 3), ('f', ctypes.c_float * 3), ('fpx', ctypes.c_float), ('cx', ctypes.c_float), ('cy', ctypes.c_float), ('w', ctypes.c_int), ('h', ctypes.c_int), ('rgba', ctypes.c_void_p), ('dep', ctypes.c_void_p), ('dw', ctypes.c_int), ('dh', ctypes.c_int), ('ds', ctypes.c_float), ('share', ctypes.c_float), ('depw', ctypes.c_void_p), ('off', (ctypes.c_float * 2) * 12), ('atlas', ctypes.c_int), ('group', ctypes.c_int)]
V_ = lambda a: a.ctypes.data_as(ctypes.c_void_p); F32 = lambda a: np.ascontiguousarray(a, dtype=np.float32); I32 = lambda a: np.ascontiguousarray(a, dtype=np.int32)
def camera(base):
    """a picture's camera in the car's own axes; its stored part"""
    m = json.load(open(base + '.json')); c, s = math.cos(m['yaw']), math.sin(m['yaw']); O = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]); W, H = m['size']; w, h = m['part']
    m['e'] = O @ (np.array(m['pos']) - np.array(m['car'])); m['R'] = np.stack([O @ np.array(m['right']), -(O @ np.array(m['upv'])), O @ np.array(m['forward'])]); m['f'] = W / 2 / m['tanH']; m['X0'], m['Y0'] = int(round(m['crop'][0] * W)), H - int(round(m['crop'][2] * H)) - h; m['cx'], m['cy'] = W / 2 - m['X0'], H / 2 - m['Y0']; return m
def draw(V, F, m, scale=1.0, size=None):
    """the mesh from a camera: 1 / depth, which triangle"""
    w, h = size or m['part']; Q = F32((V - m['e']) @ m['R'].T); iz = np.zeros((h, w), np.float32); t = np.full((h, w), -1, np.int32); F = I32(F)
    C.ras(Q.ctypes.data_as(fp), F.ctypes.data_as(ip), len(F), ctypes.c_float(m['f'] * scale), ctypes.c_float(m['cx'] * scale), ctypes.c_float(m['cy'] * scale), w, h, iz.ctypes.data_as(fp), t.ctypes.data_as(ip), 0); return iz, t
def look(e, at, tanH, W, H, ss=1):
    fw = np.array(at) - e; fw = fw / np.linalg.norm(fw); r = np.array([fw[1], -fw[0], 0]); r /= np.linalg.norm(r); return dict(e=np.array(e, float), R=np.stack([r, -np.cross(r, fw), fw]), f=W / 2 / tanH * ss, cx=W * ss / 2, cy=H * ss / 2, part=[W * ss, H * ss])
# ---- the full model, cut open, its wheels turned shapes
sys.path.insert(0, os.path.join(HERE, '..', 'car'))
CUTS = [(0.605, 0.765, -1.0, 0.60, -1.0, 0.66, 1.5), (0.50, 0.735, 0.80, 0.955, 0.775, 0.985, 1.5), (0.0, 0.232, -1.0, 0.70, -1.0, 0.70, 1.5)]          # (tail.py CUTS)
def parted(q, n, d):
    a = q @ n - d; I, O = [], []
    for i in range(len(q)):
        j = (i + 1) % len(q)
        if a[i] >= 0: I.append(q[i])
        if a[i] <= 0: O.append(q[i])
        if a[i] * a[j] < 0: x = q[i] + (q[j] - q[i]) * (a[i] / (a[i] - a[j])); I.append(x); O.append(x)
    return (np.array(I) if len(I) > 2 else None), (np.array(O) if len(O) > 2 else None)
def without(pieces, planes):
    """what is left of the pieces when all that lies inside every plane is taken away"""
    left = []
    for q in pieces:
        todo = [q]
        for n, d in planes:
            nxt = []
            for r in todo:
                a, b = parted(r, np.array(n, float), d)
                if a is not None: nxt.append(a)
                if b is not None: left.append(b)
            todo = nxt
    return left
def cut_paint(T):
    out = []
    for t in T:
        L = np.stack([t[:, 1], -t[:, 0], t[:, 2]], 1) / SCALE; q = [L]          # (the model's axes: across, back, up)
        if L[:, 1].max() >= 1.5:
            for z0, z1, i0, o0, i1, o1, y in CUTS:
                if L[:, 2].max() < z0 or L[:, 2].min() > z1: continue
                ko, ki = (o1 - o0) / (z1 - z0), (i1 - i0) / (z1 - z0); box = [((0, 0, 1), z0), ((0, 0, -1), -z1), ((0, 1, 0), y)]
                if i0 < 0: q = without(q, box + [((-1, 0, ko), -(o0 - ko * z0)), ((1, 0, ko), -(o0 - ko * z0))])
                else:
                    for s in (1, -1): q = without(q, box + [((-s, 0, ko), -(o0 - ko * z0)), ((s, 0, -ki), i0 - ki * z0)])
        if len(q) == 1 and q[0] is L: out.append(t); continue
        for r in q: W = np.stack([-r[:, 1], r[:, 0], r[:, 2]], 1) * SCALE; out += [np.stack([W[0], W[k], W[k + 1]]) for k in range(1, len(W) - 1)]
    return np.array(out)
def model(f):
    """-> triangles, the part of each (0 body, 1 wing, 2 3 mirrors, 4 5 what holds the wheels; the wheels, front left, front right, rear left, rear right: 8 to 11 tyres, 12 to 15 their faces as one
    disc, for a wheel that turns fast, 16 to 19 rims and brake discs, 20 to 23 calipers), the wheels' middles"""
    D = np.load(f); P = D['P'].astype(np.float64); names = np.array([str(s) for s in D['matnames']])[D['mat']]; obs = np.array([str(s) for s in D['objnames']])[D['obj']]; is_ = lambda *k: np.isin(names, k); cy = P.mean(1)
    w = is_('tail_tread', 'tail_sidewall', 'Disc', 'Brake', 'Rim2', 'Rim1') | (np.char.find(obs, 'Wheel') == 0); drop = is_('tail_wire', 'skin_name') | w; paint = is_('Paint 1 Carmine', 'Paint 2 Carmine') & ~drop; rest = np.nonzero(~is_('Paint 1 Carmine', 'Paint 2 Carmine') & ~drop)[0]
    on = obs[rest]; K = np.zeros(len(rest), int); mirror = lambda o: np.char.find(o, 'Mirror') >= 0; K[mirror(on)] = 2; K[np.isin(on, ['tail_arm', 'tail_shaft', 'tail_rubber', 'Axles'])] = 4; K[(K > 0) & (cy[rest][:, 1] < 0)] += 1
    # the wing with its pylons and bolts: the pieces of the carbon that stand on the tail
    wi = np.nonzero(np.isin(on, ['tail_carbon', 'tail_bolt']))[0]; q = P[rest][wi]; u, iv = np.unique(np.round(q.reshape(-1, 3) * 1e4).astype(np.int64), axis=0, return_inverse=True); iv = iv.reshape(-1, 3); n = len(u)
    lab = connected_components(coo_matrix((np.ones(len(iv) * 2), (np.r_[iv[:, 0], iv[:, 1]], np.r_[iv[:, 1], iv[:, 2]])), shape=(n, n)), False)[1][iv[:, 0]]
    for l in np.unique(lab):
        b = q[lab == l].reshape(-1, 3)
        if b[:, 2].min() > 0.82 and b[:, 0].max() < -1.2: K[wi[lab == l]] = 1
    mp = P[paint]; op = obs[paint]; A = [cut_paint(mp[~mirror(op)]), mp[mirror(op)], P[rest]]; Kp = np.where(mp[mirror(op)].mean(1)[:, 1] > 0, 2, 3); T = [np.concatenate(A)]; KK = [np.zeros(len(A[0]), int), Kp, K]; W = P[w]; cw = cy[w]; ty = P[is_('tail_tread')]; ct = ty.mean(1); axles = []
    for k in range(4):
        front, left = k < 2, k % 2 == 0; pick = lambda c: ((c[:, 0] > 0) == front) & ((c[:, 1] > 0) == left); sel = W[pick(cw)]; t = ty[pick(ct)].reshape(-1, 3); sg = 1 if left else -1; ax = (t[:, 0].min() + t[:, 0].max()) / 2, (t[:, 2].min() + t[:, 2].max()) / 2
        b = np.random.default_rng(1).dirichlet((1, 1, 1), len(sel) * 4); q = np.concatenate([sel.reshape(-1, 3), (b[:, :, None] * np.tile(sel, (4, 1, 1))).sum(1)]); r = np.hypot(q[:, 0] - ax[0], q[:, 2] - ax[1]); y = q[:, 1] * sg; R = r.max(); lo = (t[:, 1] * sg).min()
        rr = np.r_[0, 0.02, 0.045, 0.07, 0.1, 0.14, 0.18, 0.22, 0.25, np.linspace(0.268, R - 0.010, 12)]; yo = [np.percentile(y[abs(r - a) < 0.012], 99.7) for a in rr]; yy = np.linspace(yo[-1] - 0.002, lo, 7); rt = [r[abs(y - a) < 0.008].max() for a in yy]; pr = list(zip(rr, yo)) + list(zip(rt, yy)) + [(0.24, lo)]
        an = np.linspace(0, 2 * np.pi, 65); g = np.array([[(ax[0] + a * np.cos(v), sg * b_, ax[1] + a * np.sin(v)) for v in an] for a, b_ in pr]); tt = []
        for i in range(len(pr) - 1):
            for j in range(64): tt += ([(g[i, j], g[i, j + 1], g[i + 1, j + 1])] if i else []) + [(g[i, j], g[i + 1, j + 1], g[i + 1, j])]
        tt = np.array(tt); inner = 64 + 128 * (int(np.sum(rr < 0.27)) - 1) if SECOND else 0; T.append(tt); KK.append(np.where(np.arange(len(tt)) < inner, 12 + k, 8 + k))
        for q_, c_ in (('Rim1', 16), ('Rim2', 16), ('Disc', 16), ('Brake', 20)) if SECOND else (): h_ = P[is_(q_)]; h_ = h_[pick(h_.mean(1))]; T.append(h_); KK.append(np.full(len(h_), c_ + k))
        axles.append([ax[0], sg * (lo + yo[-1]) / 2, ax[1]])
    return np.concatenate(T), np.concatenate(KK), np.array(axles)
def welded(T, K):
    u, inv = np.unique(np.round(T.reshape(-1, 3) * 1e4).astype(np.int64), axis=0, return_inverse=True); v, i = np.unique(np.c_[inv.ravel(), np.repeat(K, 3)], axis=0, return_inverse=True); F = i.reshape(-1, 3); F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]; return u[v[:, 0]] * 1e-4, v[:, 1], F.astype(np.int32)
def seen_only(V, K, F, cams, axles):
    disc = (K[F[:, 0]] >= 12) & (K[F[:, 0]] < 16); D = F[disc]; F = F[~disc]; cnt = np.zeros(len(F), int)          # (the discs are needed always, and hide nothing here)
    for m in cams:
        for dz, k in ((0, 1), (1.1, 1), (0.5, 1), (-0.45, 1), (0.3, 0.8)): e = m['e'] * [k, k, 1] + [0, 0, dz]; t = draw(V, F, look(e, (0, 0, 0.6), 0.857, 2400, 1300))[1]; cnt += np.bincount(t[t >= 0], minlength=len(F))
    for a in range(1, 8):          # (the wheels turn: what of a rim shows in any position)
        W = V.copy(); c, n = math.cos(a * math.pi / 4), math.sin(a * math.pi / 4)
        for k in range(4): i = K == 16 + k; x, z = V[i, 0] - axles[k][0], V[i, 2] - axles[k][2]; W[i, 0] = axles[k][0] + x * c + z * n; W[i, 2] = axles[k][2] + z * c - x * n
        for m in cams[a % 3::3]:
            for dz in (0, 1.0): t = draw(W, F, look(m['e'] + [0, 0, dz], (0, 0, 0.6), 0.857, 2400, 1300))[1]; cnt += np.bincount(t[t >= 0], minlength=len(F))
    near = np.zeros(len(V), bool); near[F[cnt >= 3].ravel()] = True; keep = (cnt > 0) | near[F].all(1); more = 0
    for i, m in enumerate(cams):          # (slivers in a gap that fell between the pixels: looked for once more at twice the size, wherever the car is open without them)
        for dz in (0, 0.5) if i % 2 else (0, 1.0, -0.4):
            c = look(m['e'] + [0, 0, dz], (0, 0, 0.6), 0.857, 4800, 2600); a, t = draw(V, F, c); b = draw(V, F[keep], c)[0]; miss = (a > 0) & ((b == 0) | (1 / np.maximum(b, 1e-3) > 1 / np.maximum(a, 1e-3) + 0.004)); u = np.unique(t[miss]); more += int((~keep[u]).sum()); keep[u] = True
    print('slivers kept', more); return np.concatenate([F[keep], D])
def thinned(V, K, F, body, wing):
    A, B, D, n0 = [], [], [], 0
    for k in np.unique(K[F[:, 0]]):
        u, i = np.unique(F[K[F[:, 0]] == k], return_inverse=True); v = np.ascontiguousarray(V[u].astype(np.float64)); f = np.ascontiguousarray(i.reshape(-1, 3).astype(np.int32)); w = ctypes.c_double()
        if k < 8 or k > 15: n = QEM.qem(v.ctypes.data_as(dp), len(v), f.ctypes.data_as(ip), len(f), int(len(f) * (wing if k == 1 else body if k < 8 else RIM if k < 20 else 0.15)), ctypes.c_double(1e9), ctypes.byref(w)); f = f[:n]
        u, i = np.unique(f, return_inverse=True); A.append(v[u]); B.append(i.reshape(-1, 3) + n0); D.append(np.full(len(u), k)); n0 += len(u)
    return np.concatenate(A), np.concatenate(D), np.concatenate(B).astype(np.int32)
def normals(V, F):
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-15)
def creased(V, K, F, angle=38):
    """corners stand once for every smooth surface that meets there: -> V, K, F, a normal each"""
    n = normals(V, F); area = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1); round_ = [[] for _ in V]; c = math.cos(math.radians(angle)); V2, K2, N2, G = [], [], [], F.copy()
    for t, f in enumerate(F):
        for k in range(3): round_[f[k]].append((t, k))
    for v, l in enumerate(round_):
        groups = []
        for t, k in sorted(l, key=lambda q: -area[q[0]]):
            for g in groups:
                if g[0] @ n[t] > c: g[1].append((t, k)); g[2] = g[2] + n[t] * area[t]; break
            else: groups.append([n[t], [(t, k)], n[t] * area[t]])
        for g in groups:
            for t, k in g[1]: G[t, k] = len(V2)
            V2.append(V[v]); K2.append(K[v]); N2.append(g[2] / (np.linalg.norm(g[2]) + 1e-15))
    return np.array(V2), np.array(K2), G, np.array(N2)
def misses(F, room=24):
    c, n = [], 0
    for v in F.ravel():
        if v not in c: n += 1; c = (c + [v])[-room:]
    return n / len(F)
def stretch(k): return np.where(k == 1, 1, np.where(k >= 16, 2, np.where(k >= 12, 3, 0)))          # (the four stretches of the triangles: the rest, the wing, rims and calipers, the discs)
def ordered(V, K, F, N):
    """neighbouring triangles after one another (so the GPU works few corners out twice), in four stretches; corners in the order they are used"""
    out = []; kind = stretch(K[F[:, 0]])
    for w in range(4):
        T = np.nonzero(kind == w)[0]; left = [[] for _ in V]
        for t in T: [left[v].append(t) for v in F[t]]
        if not len(T): continue
        c = V[F[T]].mean(1); q = np.round((c - c.min(0)) / 0.06).astype(int); start = T[np.lexsort((q[:, 0], q[:, 1], q[:, 2]))]; done = np.zeros(len(F), bool); near = []
        for s0 in start:          # (go on with a triangle round one of the last corners, as long as there is one)
            t = s0
            while t is not None and not done[t]:
                done[t] = True; out.append(t); near = [v for v in near if v not in F[t]][-14:] + list(F[t]); t = next((r for v in near[::-1] for r in left[v] if not done[r]), None)
    F = F[out]; u, i = np.unique(F.ravel(), return_index=True); order = u[np.argsort(i)]; new = np.empty(len(V), int); new[order] = np.arange(len(order)); return V[order], K[order], new[F], N[order]
GLOSS = {'Paint 1 Carmine': 100, 'Paint 2 Carmine': 45, 'Glass': 90, 'tail_carbon': 60, 'carbon': 60, 'Mirror': 60, 'tail_steel': 60, 'Headlight': 90, 'tail_lens': 90, 'skin_edge': 70, 'skin_frame': 25, 'tail_frame': 40, 'Disc': -100}
def dressed(car, V, N):
    """the full model's own smooth normal and how much of a mirror its material is (0 to 100; -100 a brake disc), for every corner"""
    from scipy.spatial import cKDTree
    D = np.load(car); P = D['P'].astype(np.float64); M = np.array([GLOSS.get(str(n), 0) for n in D['matnames']])[D['mat']]; Q = D['N'].astype(np.float64); w = np.array([(1, 0, 0), (0, 1, 0), (0, 0, 1), (.5, .5, 0), (0, .5, .5), (.5, 0, .5), (.34, .33, .33)]); big = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 2e-4
    A, B, G = [P.reshape(-1, 3)], [Q.reshape(-1, 3)], [np.repeat(M, 3)]
    for q in w[3:]: A.append(np.einsum('k,nkj->nj', q, P[big])); B.append(np.einsum('k,nkj->nj', q, Q[big])); G.append(M[big])
    r = np.random.default_rng(2).dirichlet((1, 1, 1), 40); huge = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 2e-3
    for q in r: A.append(np.einsum('k,nkj->nj', q, P[huge])); B.append(np.einsum('k,nkj->nj', q, Q[huge])); G.append(M[huge])
    A, B, G = np.concatenate(A), np.concatenate(B), np.concatenate(G); d, i = cKDTree(A).query(V, 24); c = np.einsum('nkj,nj->nk', B[i], N); s = np.sign(c); cost = d + 0.05 * (1 - np.abs(c)); k = cost.argmin(1); a = np.arange(len(V)); n = B[i[a, k]] * np.where(s[a, k] == 0, 1, s[a, k])[:, None]; bad = np.abs(c[a, k]) < 0.6; n[bad] = N[bad]
    n = np.where(np.isfinite(n).all(1, keepdims=True) & (np.linalg.norm(n, axis=1, keepdims=True) > 0.1), n, N); return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9), G[i[a, k]]
SUN = (123.9999995, 47.9003925)          # (sky.json: its azimuth in the level, its height; degrees)
def glare(m, q, V, F, N, G):
    """where the sun's own image and the camera's glow round it lie in a picture: 0 to 1; and every pixel's point on the car"""
    w, h = m['part']; iz, t = draw(V, F, m); yy, xx = np.nonzero(t >= 0); z = 1 / np.maximum(iz[yy, xx], 1e-6); d = np.stack([(xx + 0.5 - m['cx']) / m['f'], (yy + 0.5 - m['cy']) / m['f'], np.ones(len(xx))], 1) * z[:, None]; P = m['e'] + d @ m['R']; T = F[t[yy, xx]]
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]; n0 = np.cross(b - a, c - a); A = (n0 ** 2).sum(1) + 1e-20; u = ((np.cross(b - P, c - P) * n0).sum(1) / A).clip(0, 1)[:, None]; v = ((np.cross(c - P, a - P) * n0).sum(1) / A).clip(0, 1)[:, None]; n = N[T[:, 0]] * u + N[T[:, 1]] * v + N[T[:, 2]] * (1 - u - v); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    az, el = math.radians(SUN[0]) - m['yaw'], math.radians(SUN[1]); H = m['e'] - P; H /= np.linalg.norm(H, axis=1, keepdims=True); H += [math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)]; H /= np.linalg.norm(H, axis=1, keepdims=True); th = np.arccos(np.clip((H * n).sum(1), -1, 1)); gl = np.abs(G[T]).max(1)
    hot = (th < 0.07) & (gl > 10) & (q[yy, xx, :3].min(1) > 175); s = np.ones((h, w), np.uint8); s[yy[hot], xx[hot]] = 0; s = cv2.morphologyEx(s, cv2.MORPH_CLOSE, np.ones((2, 2), np.uint8)); dist = cv2.distanceTransform(s, cv2.DIST_L2, 5) if (s == 0).sum() > 6 else np.full((h, w), 1e4, np.float32); glow = np.exp(-(np.maximum(dist - 12, 0) / 60) ** 2).astype(np.float32); u = glow[yy, xx] > 0.02; return glow, (yy[u].astype(np.int32), xx[u].astype(np.int32), P[u].astype(np.float32), n[u].astype(np.float32)), cv2.dilate(iz, np.ones((5, 5), np.uint8))
def dimmed(m, q, g, others):
    """a picture without the sun's image in the lacquer and the glow round it (the phone puts it where it belongs for its own camera): there it takes no more than a little over what the pictures beside it saw
    of the same place. g: glare() of it; others: (camera, picture, its glare)"""
    yy, xx, P, n = g[1]; use = np.nonzero(g[0][yy, xx] > 0.02)[0]
    if not len(use): return q, 0.0
    yy, xx, P, n = yy[use], xx[use], P[use], n[use]; sm, wt = np.zeros((len(use), 3)), np.zeros(len(use))
    for mo, qo, go in others:
        k = (P - mo['e']) @ mo['R'].T; x = (mo['cx'] + mo['f'] * k[:, 0] / k[:, 2]).astype(np.float32) - 0.5; y = (mo['cy'] + mo['f'] * k[:, 1] / k[:, 2]).astype(np.float32) - 0.5; at = lambda im, mode: np.concatenate([cv2.remap(im, x[i:i + 32000, None], y[i:i + 32000, None], mode, borderValue=0).reshape(len(x[i:i + 32000]), -1) for i in range(0, len(x), 32000)])
        front = at(go[2], 0)[:, 0]; col = at(qo, 1).astype(float); r = mo['e'] - P; r /= np.linalg.norm(r, axis=1, keepdims=True); c = np.abs((r * n).sum(1)); ok = (front > 0) & (1 / np.maximum(front, 1e-6) > k[:, 2] - 0.02 - 0.012 / np.maximum(c, 0.05)) & (col[:, 3] > 250); w_ = ok * (1 - at(go[0].astype(np.float32), 1)[:, 0]) ** 6 * np.clip(c / 0.15, 0, 1); sm += col[:, :3] * w_[:, None]; wt += w_
    # (what no other picture shows without the sun: its own, no brighter than its surroundings are there)
    h, w = q.shape[:2]; full, know = np.zeros((h, w, 3), np.float32), np.zeros((h, w), np.float32); full[yy, xx] = sm; know[yy, xx] = np.minimum(wt, 1); full[yy, xx] *= (know[yy, xx] / np.maximum(wt, 1e-6))[:, None]; b = lambda s_: cv2.GaussianBlur(full, (0, 0), s_) / np.maximum(cv2.GaussianBlur(know, (0, 0), s_), 1e-4)[..., None]; own = q[..., :3].astype(np.float32); own *= np.minimum(1, (b(14) + 2) / (cv2.GaussianBlur(own, (0, 0), 14) + 2)); e_ = np.where(know[..., None] > 0.3, full / np.maximum(know, 1e-3)[..., None], own)[yy, xx]; c = q[yy, xx, :3].astype(float); a = g[0][yy, xx][:, None]; room = 8 + 60 * (1 - a) ** 2; ex = c - e_; new = np.where(ex > room, e_ + room + (ex - room) * 0.05, c); new = c * (1 - np.minimum(1, a * 4)) + new * np.minimum(1, a * 4); out = q.copy(); out[yy, xx, :3] = new.round().clip(0, 255); return out, float((c - new).max())
# ---- what the pictures saw
def source(m, rgba, dep, share=1.0):
    s = Src(); s.e[:] = m['e']; s.r[:] = m['R'][0]; s.d[:] = m['R'][1]; s.f[:] = m['R'][2]; s.fpx = m['f']; s.cx = m['cx']; s.cy = m['cy']; s.w, s.h = m['part']; s.rgba = rgba.ctypes.data; s.dep = dep.ctypes.data; s.dw, s.dh = dep.shape[1], dep.shape[0]; s.ds = DS; s.share = share; return s
def tints(V, K, F, pics):
    """a colour for every corner from six directions; pics: (camera, picture BGRA, degrees)"""
    tn, VV, KK, FF = F32(normals(V, F)), F32(V), I32(K), I32(F); A = np.zeros((NS, len(V), 4), np.float32)
    for m, q, deg in pics:
        w, h = m['part']; k_ = K[F[:, 0]]; d = np.ascontiguousarray(draw(V, F[(k_ < 12) | (k_ > 15)], m, DS, (int(w * DS), int(h * DS)))[0]); q = np.ascontiguousarray(q); s = source(m, q, d)
        for k in range(NS):
            a = abs((deg - k * 360 / NS + 180) % 360 - 180); share = math.exp(-(a / 28) ** 2) + 1e-3 * math.exp(-a / 25)
            if share > 1e-7: C.base(V_(VV), V_(FF), len(FF), V_(tn), V_(KK), ctypes.byref(s), ctypes.c_float(share), V_(A[k]))
    # corners that stand twice (at a crease) know what the other knows; what no picture saw takes its neighbours' colour
    same = np.unique(np.round(V * 1e4).astype(np.int64), axis=0, return_inverse=True)[1].ravel(); E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); order = np.argsort(same); tw = np.nonzero(same[order][1:] == same[order][:-1])[0]; E = np.unique(np.sort(np.concatenate([E, np.c_[order[tw], order[tw + 1]]]), 1), axis=0); out = np.zeros((len(V), NS, 3), np.float32); none = 0
    for k in range(NS):
        w = A[k][:, 3]; c = A[k][:, :3] / np.maximum(w, 1e-12)[:, None]; h = (w > 1e-9).astype(np.float32); none += int((h == 0).sum()); c[h == 0] = 0
        for _ in range(300):
            s_ = np.zeros_like(c); n_ = np.zeros(len(V), np.float32)
            for i, j in ((0, 1), (1, 0)): np.add.at(s_, E[:, i], c[E[:, j]] * h[E[:, j]][:, None]); np.add.at(n_, E[:, i], h[E[:, j]])
            new = (h == 0) & (n_ > 0)
            if not new.any(): break
            c[new] = s_[new] / n_[new][:, None]; h[new] = 1
        c[h == 0] = 8; out[:, k] = c
    print('corners without a picture of their own: %.3f' % (none / NS / len(V))); return out
def picture(base):
    """a cut-out picture whose colour goes on past its edge (as the phone's)"""
    a = cv2.imread(base + '.png', -1); known = a[..., 3] > 60; c = a[..., :3].astype(np.float32); m = known.astype(np.float32); s = [(c * m[..., None], m)]
    while min(s[-1][1].shape) > 2: p, q = s[-1]; s.append((cv2.resize(p, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA), cv2.resize(q, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)))
    g = s[-1][0] / np.maximum(s[-1][1], 1e-6)[..., None]
    for p, q in s[-2::-1]: g = cv2.resize(g, (q.shape[1], q.shape[0]), interpolation=cv2.INTER_LINEAR); k = np.minimum(q, 1)[..., None]; g = np.where(k > 0.99, p / np.maximum(q, 1e-6)[..., None], p + g * (1 - k))
    return np.dstack([np.where(known[..., None], a[..., :3], g.clip(0, 255)).astype(np.uint8), a[..., 3]])
def said(m, name): W, H = m['size']; return dict(name=name, deg=m['deg'], eye=m['e'].tolist(), right=m['R'][0].tolist(), up=(-m['R'][1]).tolist(), forward=m['R'][2].tolist(), rect=[m['X0'], m['Y0'], *m['part']], size=[W, H], tan=[m['tanH'], m['tanV']])
def cleaned(P, V, F, N, G):
    """the pictures of one round (camera, picture, degrees), each without the sun's image"""
    n = len(P); g = [glare(m, q, V, F, N, G) for m, q, _ in P]; out = []; most = 0
    for i, (m, q, d) in enumerate(P): r, x = dimmed(m, q, g[i], [(*P[(i + a) % n][:2], g[(i + a) % n]) for a in (range(-4, 5) if n > 40 else range(-2, 3)) if a]); out.append((m, r, d)); most = max(most, x)
    return out
def main(car, pics, out):
    os.makedirs(out, exist_ok=True); t0 = time.time(); say = lambda *a: print('%5.0f s' % (time.time() - t0), *a, flush=True); low = [camera(f[:-5]) for f in sorted(glob.glob(pics + '/d*.json'))]; hb = sorted(glob.glob(pics + '/high/d*.json')); high = [camera(f[:-5]) for f in hb]
    T, K, axles = model(car); V, K, F = welded(T, K); say(len(F), 'triangles, the wheels turned shapes'); F = seen_only(V, K, F, low, axles); say(len(F), 'of them ever seen'); full = V, F, K; V, K, F = thinned(V, K, F, float(os.environ.get('KEEP_BODY', '0.33')), float(os.environ.get('KEEP_WING', '0.6'))); V, K, F, N = creased(V, K, F); V, K, F, N = ordered(V, K, F, N); say('corners worked out a triangle: %.2f' % misses(F)); say(len(V), 'corners', len(F), 'triangles')
    assert len(V) < 65536
    shown = K[F[:, 0]]; shown = (shown < 12) | (shown > 15); fk = full[2][full[1][:, 0]]; full = full[0], full[1][(fk < 12) | (fk > 15)]
    for m in low[::9]:
        z = np.load(pics + '/' + m['name'] + '.z.npz')['z']; a, b = draw(*full, m)[0], draw(V, F[shown], m)[0]; ok = (a > 0) & (b > 0); e = np.abs(1 / a[ok] - 1 / b[ok]) * 1000; say(m['name'], 'outline differs from the picture by %.4f of its area, from the full model by %.5f; depth from the full model by %.2f mm (95 of 100), %.2f mm (99)' % (((z > 0) != (b > 0)).sum() / (z > 0).sum(), ((a > 0) != (b > 0)).sum() / (a > 0).sum(), *np.percentile(e, (95, 99))))
    N, G = dressed(car, V, N); Fs = F[shown]; G = G if SECOND else G * 0; free = (lambda q: cleaned(q, V, Fs, N, G)) if SECOND else (lambda q: q); P = free([(m, picture(pics + '/' + m['name']), m['deg']) for m in low]); P += free([(m, picture(f[:-5]), m['deg']) for m, f in zip(high, hb)]) if high else []; say('pictures'); tint = tints(V, K, F, P); say('colours')
    Q = np.zeros(len(V), np.dtype([('at', '<i2', 3), ('part', '<i2'), ('n', 'i1', 4), ('tint', 'u1', (NS, 3)), ('_', 'u1', 2)])); assert Q.dtype.itemsize == 32; Q['at'] = np.round(V * 1e4); Q['part'] = K; Q['n'][:, :3] = np.round(N * 127); Q['n'][:, 3] = G; Q['tint'] = tint[..., ::-1].clip(0, 255).round(); n_ = np.bincount(stretch(K[F[:, 0]]), minlength=4) * 3
    A_, B_, body = ('e', 'i', 'body2') if SECOND else ('d', 'h', 'body'); open(out + '/' + body + '.bin', 'wb').write(Q.tobytes() + F.astype('<u2').tobytes()); json.dump(dict(clean=int(SECOND), corners=len(V), most=int(n_[0]), wing=int(n_[1]), slow=int(n_[2]), fast=int(n_[3]), axles=axles.tolist(), low=[said(m, A_ + m['name'][1:]) for m in low], high=[said(m, B_ + m['name'][1:]) for m in high]), open(out + '/' + body + '.json', 'w')); json.dump(dict(version=1, views=[], turn=[]), open(out + '/index.json', 'w'))
    # the pictures: the first stage reads the ring's own d*.astc (pack 2412243), and h* from above; the second e* and i*
    for (m, q, _), n in zip(P, [A_ + m['name'][1:] for m in low] + [B_ + m['name'][1:] for m in high]):
        if n[0] == 'd': continue
        cv2.imwrite(out + '/' + n + '.png', q, [cv2.IMWRITE_PNG_COMPRESSION, 1])
        if 'ASTC_BIN' in os.environ: subprocess.run([os.environ['ASTC_BIN'], '-cl', out + '/' + n + '.png', out + '/' + n + '.astc', os.environ.get('BLOCK', '5x5'), '-medium', '-silent'], check=True); 'KEEP' in os.environ or os.remove(out + '/' + n + '.png')
    say('done', round(sum(os.path.getsize(f) for f in glob.glob(out + '/*')) / 1e6, 1), 'MB')
if __name__ == '__main__': main(*sys.argv[1:4])
