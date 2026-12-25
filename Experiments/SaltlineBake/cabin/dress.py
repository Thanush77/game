"""SALTLINE: the live car gone over once more (26 December 2026).   python3 dress.py CAR3DIR OUT      CAR3DIR: export.py's car3.bin and car3.json -> OUT/car3.bin, car3.json (then lod.py for less.bin)
1. light: the corners whose normal looked into their own surface (all tyres, the wing's underside, the grilles) had been given none and were ink black: worked out for both sides of every corner, the brighter counts.
2. joints: the dark ribbons in the panels' gaps lay partly under the paint: broken lines. Lifted onto it, unbroken.
3. edges: where two faces meet at more than 28 degrees, a strip of 1.5 to 3 mm whose normal runs from the one to the other, so every edge catches the light as a real, never quite sharp one does.
4. parts: see parts()."""
import sys, os, json, math, ctypes, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); RT = ctypes.CDLL(os.environ.get('RT_SO', '/tmp/cab/rt.so')); fp = lambda a: a.ctypes.data_as(ctypes.POINTER(ctypes.c_float)); ip = lambda a: a.ctypes.data_as(ctypes.POINTER(ctypes.c_int))
KIND = np.dtype([('at', '<i2', 4), ('n', '<i2', 4), ('l', 'u1', 4), ('s', '<u4')]); unit = lambda a: a / (np.linalg.norm(a, axis=-1, keepdims=True) + 1e-15)
class Car:
    def __init__(s, d):
        j = s.j = json.load(open(d + '/car3.json')); b = open(d + '/car3.bin', 'rb').read(); n = j['corners']; C = np.frombuffer(b, KIND, n); k = j['solid'] + j['turns'] + j['glass']; s.T = np.frombuffer(b, '<u4', k, n * 24).reshape(-1, 3).astype(np.int64); s.tail = b[n * 24 + k * 4:]
        s.P = C['at'][:, :3] * 1e-4; s.N = unit(C['n'][:, :3] / 32767.); s.part = (C['at'][:, 3] & 31).astype(int); s.mat = (C['at'][:, 3] >> 5).astype(int); s.more = np.where(s.part == 10, C['n'][:, 3], 0).astype(int); s.L = C['l'].astype(int); s.names = list(j['names']); s.M = [list(m) for m in j['materials']]; s.new = np.zeros(n, bool)
    def num(s, name, m=None):
        if name not in s.names: s.names.append(name); s.M.append(list(m))
        elif m is not None: s.M[s.names.index(name)] = list(m)
        return s.names.index(name)
    def add(s, P, N, T, mat, part=0):          # corners, their normals, triangles into them
        n = len(s.P); k = len(P); s.P = np.r_[s.P, P]; s.N = np.r_[s.N, unit(np.asarray(N, float))]; s.part = np.r_[s.part, np.broadcast_to(part, k)]; s.mat = np.r_[s.mat, np.broadcast_to(mat, k)]; s.more = np.r_[s.more, np.zeros(k, int)]; s.L = np.r_[s.L, np.zeros((k, 4), int)]; s.new = np.r_[s.new, np.ones(k, bool)]; s.T = np.r_[s.T, np.asarray(T) + n]
    def veils(s, end=.247, far=.90):
        """For wheels that turn fast (Real.swift, veiled): the spokes get a mark (extra 1) and are then left out; in their place stands one shape turned about the axle, as far out as they reach and so dense (extra: minus that) as they cover each circle."""
        rim = [s.names.index(n) for n in ('Rim1', 'Rim2')]; v = s.num('veil', (.42, .425, .44, .33, .9, 0, 0, 12)); k0 = np.isin(s.mat[s.T[:, 0]], rim)
        for w in range(4):
            sel = k0 & (s.part[s.T[:, 0]] == 16 + w); ax = np.array(s.j['axles'][w]); side = np.sign(ax[1]); P = s.P[s.T]; q = np.hypot(P[..., 0] - ax[0], P[..., 2] - ax[2]).min(1); spoke = (s.part[s.T[:, 0]] == 16 + w) & ~np.isin(s.mat[s.T[:, 0]], [s.names.index('Disc'), v]) & (q < end) & (abs(P[..., 1]).min(1) > far); X = P[sel & (abs(P[..., 1]).min(1) > far)].astype(np.float32).copy(order='C'); Y = s.N[s.T[sel & (abs(P[..., 1]).min(1) > far)]].astype(np.float32).copy(order='C'); RT.build(len(X), fp(X), fp(Y), ip(np.zeros(len(X), np.int32)), fp(np.array([[.5, .5, .5, .5, 0, 0]], np.float32)))
            R = np.r_[.0005, np.arange(.014, .281, .0125)]; n = 720; a = np.linspace(0, 2 * math.pi, n, False); out, cover = [], []
            for x in R:
                o = np.ascontiguousarray(np.stack([ax[0] + x * np.cos(a), 0 * a + side * 1.4, ax[2] + x * np.sin(a)], 1), np.float32); d = np.zeros_like(o); d[:, 1] = -side; t = np.zeros(n, np.float32); i = np.zeros(n, np.int32); uv = np.zeros((n, 2), np.float32); RT.many(n, fp(o), fp(d), fp(t), ip(i), fp(uv)); hit = i >= 0; cover.append(hit.mean()); out.append(np.percentile(1.4 - t[hit], 97 if x > .235 else 75) if hit.mean() > .02 else out[-1])
            out = np.convolve(np.pad(out, 1, mode='edge'), [.25, .5, .25], 'valid') + .0012; c = np.linspace(0, 2 * math.pi, 48, False); V = np.stack([ax[0] + R[:, None] * np.cos(c), np.repeat(out[:, None], 48, 1) * side, ax[2] + R[:, None] * np.sin(c)], 2).reshape(-1, 3); sl = np.gradient(out, R) * .45; N = np.stack([-sl[:, None] * np.cos(c), np.full((len(R), 48), side), -sl[:, None] * np.sin(c)], 2).reshape(-1, 3)
            T = [[i * 48 + j, (i + 1) * 48 + j, (i + 1) * 48 + (j + 1) % 48] for i in range(len(R) - 1) for j in range(48)] + [[i * 48 + j, (i + 1) * 48 + (j + 1) % 48, i * 48 + (j + 1) % 48] for i in range(len(R) - 1) for j in range(48)]; m = len(s.P); s.rings = getattr(s, 'rings', []) + [(m, len(R))]; s.add(V, N, T, v, 16 + w); s.more[m:] = -np.round(np.clip(np.repeat(cover, 48), .01, 1) * 32767).astype(int)
            f = np.where(spoke)[0]; u, inv = np.unique(s.T[f], return_inverse=True); m = len(s.P); s.add(s.P[u], s.N[u], np.zeros((0, 3), int), s.mat[u], s.part[u]); s.more[m:] = 32767; s.T[f] = inv.reshape(-1, 3) + m
            print('wheel', w, 'spokes', len(f), 'triangles, cover', np.round(cover[::3], 2), flush=True)
            k0 = np.isin(s.mat[s.T[:, 0]], rim)
    def light(s, spp=128):
        t0 = time.time(); X = s.P[s.T].astype(np.float32).copy(order='C'); Y = s.N[s.T].astype(np.float32).copy(order='C'); tm = np.ascontiguousarray(s.mat[s.T[:, 0]], np.int32); M = np.array(s.M, np.float32); mats = np.ascontiguousarray(np.c_[M[:, :3], M[:, 3], M[:, 4] > .5, np.isin(M[:, 7], (1, 12))], np.float32); s.held = (X, Y, tm, mats); RT.build(len(X), fp(X), fp(Y), ip(tm), fp(mats))
        out = np.zeros((len(s.P), 4), np.float32); used = np.zeros(len(s.P), bool); used[s.T] = True
        for w in range(-1, 4):
            i = np.where(used & ((s.part < 8) | (s.part >= 20) if w < 0 else np.isin(s.part, (12 + w, 16 + w))) | (used & s.new & (s.part >= 8) & (s.part < 12) if w < 0 else False))[0]; turns = [0] if w < 0 else np.arange(8) * math.pi / 4; n = max(spp // len(turns), 16); z = np.zeros(len(i), np.int32); best = None
            for side in (1, -1):
                tot = np.zeros((len(i), 4), np.float32)
                for a in turns:
                    p, q = s.P[i], s.N[i] * side
                    if w >= 0: c, d = math.cos(a), math.sin(a); R = np.array([[c, 0, d], [0, 1, 0], [-d, 0, c]]); o = np.array([s.j['axles'][w][0], 0, s.j['axles'][w][2]]); p = (p - o) @ R.T + o; q = q @ R.T
                    o_ = np.zeros((len(i), 4), np.float32); p, q = np.ascontiguousarray(p, np.float32), np.ascontiguousarray(q, np.float32); RT.reach(len(i), fp(p), fp(q), ip(z), n, fp(o_)); tot += o_ / len(turns)
                best = tot if best is None else np.where((tot[:, 1] > best[:, 1])[:, None], tot, best)
            out[i] = best; s.L[i, :3] = np.round(np.sqrt(np.clip(best[:, :3] / 2, 0, 1)) * 255); s.L[i, 3] = np.round(np.clip(best[:, 3], 0, 1) * 255)
        for a, k in getattr(s, 'rings', []): g = s.L[a:a + k * 48].reshape(k, 48, 4); s.L[a:a + k * 48] = np.repeat(np.percentile(g, 80, axis=1).round().astype(int)[:, None], 48, 1).reshape(-1, 4)          # (the veils: even all round)
        print('light', len(s.P), 'corners', round(time.time() - t0), 's', flush=True)
    def outward(s):          # which side of a corner lies open: its normal looks there
        L, n = s.L.copy(), s.N.copy(); X = s.N; used = np.zeros(len(s.P), bool); used[s.T] = True; i = np.where(used & ((s.part < 8) | (s.part >= 12)))[0]; Y = s.P[s.T].astype(np.float32).copy(order='C'); Z = s.N[s.T].astype(np.float32).copy(order='C'); tm = np.ascontiguousarray(s.mat[s.T[:, 0]], np.int32); M = np.array(s.M, np.float32); mats = np.ascontiguousarray(np.c_[M[:, :3], M[:, 3], M[:, 4] > .5, np.isin(M[:, 7], (1, 12))], np.float32); RT.build(len(Y), fp(Y), fp(Z), ip(tm), fp(mats)); o = []
        for side in (1, -1): q = np.zeros((len(i), 4), np.float32); a, b = np.ascontiguousarray(s.P[i], np.float32), np.ascontiguousarray(s.N[i] * side, np.float32); z = np.zeros(len(i), np.int32); RT.reach(len(i), fp(a), fp(b), ip(z), 24, fp(q)); o.append(q[:, 3] + q[:, 1])
        from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components          # (all corners of one smooth face together: one of them turned alone would tear its light)
        n0 = len(s.P); T = s.T; _, face = connected_components(coo_matrix((np.ones(len(T) * 2, bool), (np.r_[T[:, 0], T[:, 1]], np.r_[T[:, 1], T[:, 2]])), shape=(n0, n0)), False); vote = np.bincount(face[i], np.clip(o[1] - o[0], -.6, .6), n0) / np.maximum(np.bincount(face[i], minlength=n0), 1); f = i[vote[face[i]] > .01]; s.N[f] *= -1; print('turned round', len(f), 'normals', np.unique(np.array(s.names)[s.mat[f]], return_counts=True)[0][:12], flush=True)
    def joints(s, lift=1.1e-3, longest=.018):          # the ribbons over the panels' gaps onto the paint
        K = [s.names.index('skin_gap'), s.names.index('skin_edge')]; paint = [s.names.index('Paint 1 Carmine'), s.names.index('Paint 2 Carmine')]; sel = np.isin(s.mat[s.T[:, 0]], K) & (s.part[s.T[:, 0]] < 8); T = s.T[sel]; s.T = s.T[~sel]; P, N, m, q = s.P[T], s.N[T], s.mat[T[:, 0]], s.part[T[:, 0]]
        l = np.stack([np.linalg.norm(P[:, (k + 1) % 3] - P[:, k], axis=1) for k in range(3)], 1); thin = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / np.maximum(l.max(1), 1e-9) < .0055          # (not the dark plates behind the openings)
        from scipy.spatial import cKDTree
        fr = s.T[np.isin(s.mat[s.T[:, 0]], [s.names.index('skin_frame'), s.names.index('tail_frame'), s.names.index('tail_blade')])]; pts = np.concatenate([s.P[fr[:, k]] + (s.P[fr[:, (k + 1) % 3]] - s.P[fr[:, k]]) * f for k in range(3) for f in np.linspace(0, .95, 12)]); s.grille = tr = cKDTree(pts); thin &= np.min([tr.query(P[:, k])[0] for k in range(3)], 0) > .012          # (nor what belongs to the grilles)
        s.T = np.r_[s.T, T[~thin]]; T, P, N, m, q = T[thin], P[thin], N[thin], m[thin], q[thin]
        for _ in range(9):          # (cut to short pieces: they lie on a curved sheet)
            l = np.stack([np.linalg.norm(P[:, (k + 1) % 3] - P[:, k], axis=1) for k in range(3)], 1); k = l.argmax(1); b = l.max(1) > longest
            if not b.any(): break
            r = np.arange(len(P))[b]; A, B, C = (P[r, (k[b] + d) % 3] for d in range(3)); a, c, e = (N[r, (k[b] + d) % 3] for d in range(3)); M, n = (A + B) / 2, unit(a + c); P = np.r_[P[~b], np.stack([A, M, C], 1), np.stack([M, B, C], 1)]; N = np.r_[N[~b], np.stack([a, n, e], 1), np.stack([n, c, e], 1)]; m = np.r_[m[~b], m[b], m[b]]; q = np.r_[q[~b], q[b], q[b]]
        only = np.isin(s.mat[s.T[:, 0]], paint) & (s.part[s.T[:, 0]] < 8); X = s.P[s.T[only]].astype(np.float32).copy(order='C'); Y = s.N[s.T[only]].astype(np.float32).copy(order='C'); tm = np.zeros(len(X), np.int32); mats = np.array([[.5, .5, .5, .5, 0, 0]], np.float32); RT.build(len(X), fp(X), fp(Y), ip(tm), fp(mats))
        p, n = P.reshape(-1, 3), N.reshape(-1, 3); best = np.full(len(p), 9.); up = n.copy(); k = len(p)
        for side in (1, -1): o = np.ascontiguousarray(p + n * side * .012, np.float32); d = np.ascontiguousarray(-n * side, np.float32); t = np.zeros(k, np.float32); i = np.zeros(k, np.int32); uv = np.zeros((k, 2), np.float32); RT.many(k, fp(o), fp(d), fp(t), ip(i), fp(uv)); h = np.where(i >= 0, .012 - t, 9.) * side; c = abs(h) < abs(best); best[c] = h[c]
        tri = best.reshape(-1, 3); ok = (abs(tri) < .007).all(1); high = np.repeat(ok, 3); g = np.repeat(np.where(m == K[0], lift, lift * .6), 3); p = np.where(high[:, None], p + n * (best + g)[:, None], p); print('joints', len(T), '->', len(P), 'pieces, moved', ok.sum(), 'at', np.round(np.percentile(best[high], (5, 50, 95)) * 1e3, 1), 'mm over the paint until now', flush=True)
        key = np.c_[np.round(p * 1e4), np.round(n * 60), np.repeat(m, 3), np.repeat(q, 3)].astype(np.int64); u, i, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); s.add(p[i], n[i], inv.reshape(-1, 3), np.repeat(m, 3)[i], np.repeat(q, 3)[i])
    def finer(s, sel, longest):          # the chosen triangles cut until no side is longer
        T = s.T[sel]; s.T = s.T[~sel]
        for _ in range(12):
            l = np.stack([np.linalg.norm(s.P[T[:, (k + 1) % 3]] - s.P[T[:, k]], axis=1) for k in range(3)], 1); k = l.argmax(1); b = l.max(1) > (longest(s.P[T].mean(1)) if callable(longest) else longest)
            if not b.any(): break
            r = np.arange(len(T))[b]; A, B, C = (T[r, (k[b] + d) % 3] for d in range(3)); e, i, inv = np.unique(np.c_[np.minimum(A, B), np.maximum(A, B)], axis=0, return_index=True, return_inverse=True); inv = inv.reshape(-1); n = len(s.P); a, c = e[:, 0], e[:, 1]
            s.P = np.r_[s.P, (s.P[a] + s.P[c]) / 2]; s.N = np.r_[s.N, unit(s.N[a] + s.N[c])]; s.part = np.r_[s.part, s.part[a]]; s.mat = np.r_[s.mat, s.mat[a]]; s.more = np.r_[s.more, (s.more[a] + s.more[c]) // 2]; s.L = np.r_[s.L, (s.L[a] + s.L[c]) // 2]; s.new = np.r_[s.new, s.new[a]]; M = n + inv
            # (only where the neighbour across is cut as well do the two share the new corner; a T there lies on the straight edge between flat faces)
            T = np.r_[T[~b], np.c_[A, M, C], np.c_[M, B, C]]
        s.T = np.r_[s.T, T]
    def marks(s):          # what the shader is told corner by corner: how high in the lamp it is; materials of their own for what it draws finer (rz_made)
        l = s.names.index('Headlight'); s.finer(s.mat[s.T[:, 0]] == l, .02); u = np.unique(s.T[s.mat[s.T[:, 0]] == l])
        for side in (1, -1):
            v = u[s.P[u, 1] * side > 0]; a = np.array([-.451, .891 * side, .05]); a /= np.linalg.norm(a); n = unit(s.N[v].mean(0)); up = np.cross(n, a); up *= np.sign(up[2]); x, y = s.P[v] @ a, s.P[v] @ up; lo, hi = [], []
            for q in x: k = abs(x - q) < .02; lo.append(y[k].min()); hi.append(y[k].max())
            lo, hi = np.array(lo), np.array(hi); s.more[v] = np.round(np.clip((y - lo) / np.maximum(hi - lo, 1e-3), 0, 1) * 32767)
        def own(old, name, m, cond=None): i = np.unique(s.T[s.mat[s.T[:, 0]] == s.names.index(old)]); i = i if cond is None else i[cond(s.P[i], i)]; s.mat[i] = s.num(name, m)
        own('tail_duct', 'mesh', (.085, .087, .092, .5, 0, 0, 0, 9)); own('tail_steel', 'tips', (.66, .63, .58, .16, 1, 0, 0, 11), lambda p, i: (p[:, 0] < -1.7) & (p[:, 2] < .4))
    def materials(s):
        def set_(n, **k): m = s.M[s.names.index(n)]; [m.__setitem__(dict(r=0, g=1, b=2, rough=3, metal=4, coat=5, film=6, kind=7)[q], v) for q, v in k.items()]
        grey = lambda n, v, **k: set_(n, r=v, g=v, b=v * 1.04, **k)
        grey('Material_2', .026, rough=.52); grey('Mechanical', .045); grey('skin_gap', .007); grey('tail_tread', .050); grey('tail_sidewall', .036, kind=10, rough=.62); grey('tail_case', .028); grey('tail_arm', .04); grey('tail_shaft', .05); grey('Disc', .34, rough=.34, metal=.55, kind=8); grey('Rim1', .21, rough=.30); set_('tail_strap', r=.50, g=.016, b=.012)
    def on(s, o, d, names=('Paint 1 Carmine', 'Paint 2 Carmine')):          # where rays (each its place and way) meet the car's skin first; its normal there, toward where they came from
        if not hasattr(s, 'skin'): s.skin = s.T[np.isin(s.mat[s.T[:, 0]], [s.names.index(n) for n in names]) & (s.part[s.T[:, 0]] < 2)]
        X = s.P[s.skin].astype(np.float32).copy(order='C'); Y = s.N[s.skin].astype(np.float32).copy(order='C'); tm = np.zeros(len(X), np.int32); m = np.array([[.5, .5, .5, .5, 0, 0]], np.float32); RT.build(len(X), fp(X), fp(Y), ip(tm), fp(m)); o = np.ascontiguousarray(o, np.float32); d = np.ascontiguousarray(np.broadcast_to(d, o.shape), np.float32); k = len(o); t = np.zeros(k, np.float32); i = np.zeros(k, np.int32); uv = np.zeros((k, 2), np.float32); RT.many(k, fp(o), fp(d), fp(t), ip(i), fp(uv))
        assert (i >= 0).all(), 'a part hangs in the air'; T = s.skin[i]; u, v = uv[:, :1], uv[:, 1:]; n = unit(s.N[T[:, 0]] * (1 - u - v) + s.N[T[:, 1]] * u + s.N[T[:, 2]] * v); n *= np.where((n * d).sum(1) > 0, -1, 1)[:, None]; return o + d * t[:, None], n
    def patch(s, c, ax, ay, line, high, mat, way, skirt=.004, part=0, rings=4):          # a plate of this outline (metres along ax, ay round c) lying on the skin, so high over it
        k = len(line); f = np.linspace(0, 1, rings + 1)[1:]; q = np.r_[[[0, 0]], np.concatenate([line * r for r in f])]; o = np.asarray(c) + q[:, :1] * ax + q[:, 1:] * ay; p, n = s.on(o - np.asarray(way) * .3, way); T = [[0, 1 + j, 1 + (j + 1) % k] for j in range(k)]
        for r in range(rings - 1): a, b = 1 + r * k, 1 + (r + 1) * k; T += [[a + j, b + j, b + (j + 1) % k] for j in range(k)] + [[a + j, b + (j + 1) % k, a + (j + 1) % k] for j in range(k)]
        top = p + n * high; s.add(top, n, T, s.names.index(mat), part)
        if skirt: e = 1 + (rings - 1) * k; g, m = top[e:], n[e:]; w = unit(np.roll(g, -1, 0) - np.roll(g, 1, 0)); w = np.cross(w, m); w *= np.sign(((g - top[0]) * w).sum(1))[:, None]; s.add(np.r_[g, g - m * (high + skirt)], np.r_[w, w], [[j, k + j, k + (j + 1) % k] for j in range(k)] + [[j, k + (j + 1) % k, (j + 1) % k] for j in range(k)], s.names.index(mat), part)
    def parts(s):
        def rounded(w, h, r, n=5): a = np.linspace(0, math.pi / 2, n); return np.concatenate([np.c_[x + r * np.cos(a + q * math.pi / 2), y + r * np.sin(a + q * math.pi / 2)] for q, (x, y) in enumerate(((w / 2 - r, h / 2 - r), (r - w / 2, h / 2 - r), (r - w / 2, r - h / 2), (w / 2 - r, r - h / 2)))])
        X, Y, Z = np.eye(3); n0 = len(s.T)
        for side in (1, -1):          # the doors' handles: a flap in its joint, the hollow for the fingers behind it; pins that hold the front lid
            c = np.array([-.25, side * 1.0, .752]); way = np.array([0, -side, 0.]); s.patch(c, X, Z, rounded(.166, .034, .016), .0009, 'skin_gap', way, 0); s.patch(c + X * .014, X, Z, rounded(.128, .026, .012), .0032, 'Paint 1 Carmine', way); s.patch(c - X * .064, X, Z, rounded(.024, .026, .011), .0014, 'Material_2', way, 0)
            c = np.array([1.80, side * .385, 1.0]); s.patch(c, X, Y, rounded(.044, .044, .0219, 6), .0022, 'tail_bolt', -Z, .002); s.patch(c, X, Y, rounded(.014, .014, .0069, 5), .0110, 'tail_steel', -Z, .003); s.patch(c, X, Y, rounded(.050, .006, .0029, 3), .0072, 'tail_steel', -Z, .003)
        # the aerial: a fin on the roof
        x = np.linspace(0, 1, 9); foot, _ = s.on(np.c_[-.30 + .165 * x, 0 * x, 0 * x + 1.5], -Z); L = []
        for h, a, b, w in ((-.006, 0, 1, .012), (.004, .0, .985, .0115), (.018, .02, .80, .009), (.034, .05, .56, .0055), (.045, .09, .38, .002)):
            t = a + (b - a) * x; base = np.stack([np.interp(t, x, foot[:, k]) for k in range(3)], 1) + Z * h; y = w * np.sqrt(np.clip(1 - (2 * x - 1) ** 4, 0, 1)); L.append(np.r_[base + Y * y[:, None], (base - Y * y[:, None])[::-1]])
        m = 18; V = np.concatenate(L); T = [[r * m + j, (r + 1) * m + j, (r + 1) * m + (j + 1) % m] for r in range(4) for j in range(m)] + [[r * m + j, (r + 1) * m + (j + 1) % m, r * m + (j + 1) % m] for r in range(4) for j in range(m)] + [[4 * m + j, 4 * m + j + 1, 4 * m + 17 - j] for j in range(8)] + [[4 * m + j + 1, 4 * m + 16 - j, 4 * m + 17 - j] for j in range(8)]; T = np.array(T)
        N = np.zeros_like(V); g = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); c = V.mean(0); g *= np.sign((g * (V[T].mean(1) - c)).sum(1))[:, None]; [np.add.at(N, T[:, k], g) for k in range(3)]; s.add(V, N, T, s.names.index('tail_frame'))
        # a towing strap in front as there is one behind
        st = s.T[s.mat[s.T[:, 0]] == s.names.index('tail_strap')]; u, inv = np.unique(st, return_inverse=True); q = s.P[u] * [-1, -1, 1]; z = np.arange(.26, .5, .01); p, n = s.on(np.c_[0 * z + 3., 0 * z + .33, z], -X); hang = np.argmax(p[:, 0] > 1.8); p = p[hang:hang + 1]; q[:, 0] += p[0, 0] - q[:, 0].min() - .004; q[:, 1] += .33 - q[:, 1].mean(); q[:, 2] += p[0, 2] + .02 - q[:, 2].max(); s.add(q, s.N[u] * [-1, -1, 1], inv.reshape(-1, 3), s.names.index('tail_strap')); print('parts', len(s.T) - n0, 'triangles, strap in front at', np.round(p[0], 3), flush=True)
    def edges(s, wide, least=28):          # wide: {material: metres}
        W = np.zeros(len(s.M)); W[[s.names.index(k) for k in wide]] = list(wide.values()); sel = np.where((W[s.mat[s.T[:, 0]]] > 0) & ((s.part[s.T[:, 0]] < 8) | (s.part[s.T[:, 0]] >= 16)))[0]; T = s.T[sel]; _, pid = np.unique(np.c_[np.round(s.P * 1e4).astype(np.int64), s.part], axis=0, return_inverse=True); pid = pid.reshape(-1)
        A, B, C = s.P[T[:, 0]], s.P[T[:, 1]], s.P[T[:, 2]]; fn = np.cross(B - A, C - A); area = np.linalg.norm(fn, axis=1); fn = unit(fn); fn *= np.where((fn * (s.N[T[:, 0]] + s.N[T[:, 1]] + s.N[T[:, 2]])).sum(1) < 0, -1, 1)[:, None]
        t = np.repeat(np.arange(len(T)), 3); k = np.tile(np.arange(3), len(T)); a, b, c = T[t, k], T[t, (k + 1) % 3], T[t, (k + 2) % 3]; sw = pid[a] > pid[b]; a, b = np.where(sw, b, a), np.where(sw, a, b); key = pid[a] * (pid.max() + 1) + pid[b]; o = np.argsort(key, kind='stable'); kk = key[o]; f = np.r_[True, kk[1:] != kk[:-1]]; st = np.where(f)[0]; ct = np.diff(np.r_[st, len(kk)]); st = st[(ct == 2)]; i, j = o[st], o[st + 1]
        bend = (fn[t[i]] * fn[t[j]]).sum(1); convex = ((s.P[c[j]] - s.P[a[i]]) * fn[t[i]]).sum(1) < -1e-6; calm = np.ones(len(i), bool)
        if hasattr(s, 'grille'): x = np.isin(s.mat[a[i]], [s.names.index('Paint 1 Carmine'), s.names.index('Paint 2 Carmine')]); calm[x] = s.grille.query((s.P[a[i][x]] + s.P[b[i][x]]) / 2)[0] > .03          # (the paint's cut round an opening lies under its frame)
        hard = (bend < math.cos(math.radians(least))) & (bend > -.94) & convex & calm & ((a[i] != a[j]) | (b[i] != b[j])); H = np.r_[i[hard], j[hard]]
        e = unit(s.P[b[H]] - s.P[a[H]]); v = s.P[c[H]] - s.P[a[H]]; d = v - (v * e).sum(1, keepdims=True) * e; tall = np.linalg.norm(d, axis=1); d = unit(d); w = np.minimum(W[s.mat[a[H]]], .34 * tall); el = np.linalg.norm(s.P[b[H]] - s.P[a[H]], axis=1); n = len(s.P); Q = np.zeros((n, 3, 3)); R = np.zeros((n, 3)); wm = np.full(n, 1.)
        for x in (a[H], b[H]): np.minimum.at(wm, x, w)
        for x in (a[H], b[H]): np.add.at(Q, x, d[:, :, None] * d[:, None, :]); np.add.at(R, x, d)
        m = np.where(wm < 1)[0]; off = np.linalg.solve(Q[m] + np.eye(3) * (.02 * np.trace(Q[m], axis1=1, axis2=2))[:, None, None], R[m][..., None])[..., 0] * wm[m][:, None]; l = np.linalg.norm(off, axis=1); off *= np.minimum(1, 2. * wm[m] / np.maximum(l, 1e-9))[:, None]; s.P = s.P.copy(); s.P[m] += off
        # strips where two faces have come apart, and what is left open at the corners
        moved = np.zeros(n, bool); moved[m] = True; x = (moved[a[i]] | moved[a[j]] | moved[b[i]] | moved[b[j]]); a1, b1, a2, b2 = a[i][x], b[i][x], a[j][x], b[j][x]; gap = lambda p, q: np.linalg.norm(s.P[p] - s.P[q], axis=1) > 5e-5; u, v = gap(a1, a2), gap(b1, b2); S = np.r_[np.c_[a1, b1, b2][v], np.c_[a1, b2, a2][u]]; holes = []
        same = {}; [same.setdefault(pid[q], []).append(q) for q in np.unique(np.r_[a1, b1, a2, b2])]
        for q in same.values():
            z = []; [z.append(y) for y in q if all(np.linalg.norm(s.P[y] - s.P[r]) > 5e-5 for r in z)]
            if len(z) < 3 or len(z) > 9: continue
            c0 = s.P[z].mean(0); nn = unit(s.N[z].mean(0)); X = unit(np.cross(nn, [.31, .52, .79])); Y = np.cross(nn, X); an = np.arctan2((s.P[z] - c0) @ Y, (s.P[z] - c0) @ X); z = [z[r] for r in np.argsort(an)]; holes += [[z[0], z[r], z[r + 1]] for r in range(1, len(z) - 1)]
        s.T = np.r_[s.T, S, np.array(holes, np.int64).reshape(-1, 3)]; print('edges', hard.sum(), 'hard,', len(S), 'triangles in strips,', len(holes), 'at corners', np.unique(np.array(s.names)[s.mat[S[:, 0]]], return_counts=True), flush=True)
    def write(s, out):
        os.makedirs(out, exist_ok=True); used = np.zeros(len(s.P), bool); used[s.T] = True; to = np.cumsum(used) - 1; n = int(used.sum()); B = np.zeros(n, KIND); B['at'][:, :3] = np.round(s.P[used] * 1e4); B['at'][:, 3] = s.part[used] + 32 * s.mat[used]; B['n'][:, :3] = np.round(s.N[used] * 32767); B['n'][:, 3] = s.more[used]; B['l'] = s.L[used]
        T = to[s.T]; k, g = s.part[s.T[:, 0]], np.array([m[7] in (1, 12) for m in s.M])[s.mat[s.T[:, 0]]]; spin = (k >= 12) & (k < 20) & ~g; c = s.P[s.T].mean(1); q = np.round((c - c.min(0)) / .05).astype(int); L = []
        for sel in (~g & ~spin, spin, g): i = np.where(sel)[0]; L.append(T[i[np.lexsort((T[i].min(1), q[i, 0], q[i, 1], q[i, 2], k[i]))]].astype('<u4'))
        open(out + '/car3.bin', 'wb').write(B.tobytes() + b''.join(t.tobytes() for t in L) + s.tail); j = dict(s.j); j.update(corners=n, solid=int(L[0].size), turns=int(L[1].size), glass=int(L[2].size), names=s.names, materials=[[round(float(v), 4) for v in m] for m in s.M]); json.dump(j, open(out + '/car3.json', 'w')); print('car3:', n, 'corners,', [len(t) for t in L], 'triangles', flush=True)
EDGES = {'Paint 1 Carmine': .002, 'Paint 2 Carmine': .002, 'skin_frame': .002, 'skin_name': .0012, 'carbon': .003, 'Mirror': .001, 'Mechanical': .002, 'tail_blade': .002, 'tail_carbon': .003, 'tail_frame': .002, 'tail_steel': .0012, 'tail_burnt': .0012, 'tail_case': .0015, 'tail_cover': .002, 'Rim1': .0018, 'Rim2': .0015, 'Brake': .002, 'License': .001}
def main(src, out):
    c = Car(src); c.materials(); c.outward(); c.joints(); c.marks(); c.parts(); c.edges(EDGES); c.veils(); c.light(int(os.environ.get('SPP', '96'))); c.write(out)
if __name__ == '__main__': main(*sys.argv[1:3])
