"""Open-world level for the AAA-load test: a 1.6 km valley ringed by snowy mountains, a 3 km road loop through a town,
forests, farmland and past a lake, with stone towers on the hills. Everything is generated here (no outside assets).
Engine units: inches, z up. Metres are used inside and converted at the end (M inches per metre).

    python3 ow_world.py OUT        writes OUT/world.npz (meshes + colour map) and OUT/world.json (what the rules need)
"""
import json, math, sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

M = 39.37
SIZE = 1600.0; H = SIZE / 2; STEP = 8.0
ROAD_HALF = 3.0
LAKE_R = 85.0                              # swamp lake (Velen-style): placed beside the loop, see below
BRUTAL = __import__('os').environ.get('BRUTAL') == '1'   # the brutal test: a city, a ruined arena, denser forest
TOWN_FROM, TOWN_LEN = 0.30, (600.0 if BRUTAL else 430.0)         # town: where along the loop it starts (share of the loop) and its length (m)
rng = np.random.default_rng(2026)


def smooth(t): return t * t * (3 - 2 * t)
def smoothstep(a, b, x): return smooth(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
def srgb_lin(c): return np.power(np.asarray(c, float), 2.2)


def vnoise(x, y, scale, seed):
    u = (np.asarray(x, float) + SIZE) / scale; v = (np.asarray(y, float) + SIZE) / scale
    n = int(3 * SIZE / scale) + 3; g = np.random.default_rng(seed).random((n + 1, n + 1))
    i = np.clip(np.floor(u).astype(int), 0, n - 1); j = np.clip(np.floor(v).astype(int), 0, n - 1)
    fu = smooth(u - i); fv = smooth(v - j)
    return (g[i, j] * (1 - fu) + g[i + 1, j] * fu) * (1 - fv) + (g[i, j + 1] * (1 - fu) + g[i + 1, j + 1] * fu) * fv


def fbm(x, y, scale, seed, octaves=5):
    s = 0; amp = 1; tot = 0
    for o in range(octaves):
        s = s + amp * (vnoise(x, y, scale / 2 ** o, seed + 17 * o) * 2 - 1); tot += amp; amp *= 0.5
    return s / tot


def base_height(x, y):
    h = 24 * fbm(x, y, 520, 1) + 8 * fbm(x, y, 150, 40, 4) + 1.2 * fbm(x, y, 30, 80, 3)
    r = np.maximum(np.abs(x), np.abs(y)) / H
    h = h + 150 * smoothstep(0.70, 1.0, r) ** 1.4 * (0.6 + 0.6 * vnoise(x, y, 110, 9))
    for cx, cy, top in ((-210, 160, 34), (230, 120, 28)):                       # the two tower hills
        h = h + top * np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2 * 55.0 ** 2))
    return h


def road_loop():
    t = np.linspace(0, 2 * np.pi, 20000, endpoint=False)
    R = 450 + 45 * np.sin(3 * t + 1.0) + 28 * np.sin(5 * t + 2.2) + 12 * np.sin(9 * t + 0.4)
    p = np.stack([R * np.cos(t), R * np.sin(t)], 1)
    seg = np.linalg.norm(np.roll(p, -1, 0) - p, axis=1); s = np.concatenate([[0], np.cumsum(seg)]); total = s[-1]
    q = np.arange(0, total, 1.0)                                                 # every metre
    pp = np.concatenate([p, p[:1]]); x = np.interp(q, s, pp[:, 0]); y = np.interp(q, s, pp[:, 1])
    return np.stack([x, y], 1), total


def circular_mean(a, w):
    k = np.ones(w) / w; return np.convolve(np.concatenate([a[-w:], a, a[:w]]), k, 'same')[w:-w]


def _lake():
    t = -1.25; R = 450 + 45 * math.sin(3 * t + 1.0) + 28 * math.sin(5 * t + 2.2) + 12 * math.sin(9 * t + 0.4); r = R - 235
    return (r * math.cos(t), r * math.sin(t))
LAKE = _lake()


def build(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    road, total = road_loop(); n = len(road)
    rh = base_height(road[:, 0], road[:, 1])
    town = np.zeros(n, bool); t0 = int(TOWN_FROM * n); town[t0:t0 + int(TOWN_LEN)] = True
    lake_d = np.hypot(road[:, 0] - LAKE[0], road[:, 1] - LAKE[1])
    rh = circular_mean(rh, 160); rh = circular_mean(rh, 80)
    tm = rh[town].mean(); w = circular_mean(town.astype(float), 120); rh = rh * (1 - w) + tm * w    # the town is flat
    tree = cKDTree(road); town_tree = cKDTree(road[town])
    ahead = np.roll(road, -3, 0) - np.roll(road, 3, 0); tang = ahead / np.linalg.norm(ahead, axis=1, keepdims=True)
    nrm = np.stack([-tang[:, 1], tang[:, 0]], 1)                                # left of travel

    ja = int(0.62 * n); ARENA = road[ja] * (1 - 130 / np.linalg.norm(road[ja])); ARENA_H = float(base_height(ARENA[0], ARENA[1]))
    lake_level = float(base_height(LAKE[0] + LAKE_R * np.cos(np.linspace(0, 6.28, 64)), LAKE[1] + LAKE_R * np.sin(np.linspace(0, 6.28, 64))).min()) - 1.0

    def final_height(x, y):
        h = base_height(x, y)
        if BRUTAL: wa = smoothstep(40, 70, np.hypot(x - ARENA[0], y - ARENA[1])); h = ARENA_H * (1 - wa) + h * wa
        d = np.hypot(x - LAKE[0], y - LAKE[1]) / LAKE_R
        basin = lake_level - 4 * (1 - smoothstep(0, 1, d)) + 0.7 * fbm(x, y, 18, 61, 3) * smoothstep(0.9, 1.3, d) + 1.5 * smoothstep(2.0, 2.5, d)
        wl = smoothstep(2.2, 2.9, d); h = basin * (1 - wl) + h * wl                      # swamp: hollows around the lake hold water
        dr, ir = tree.query(np.stack([np.ravel(x), np.ravel(y)], 1), workers=2); dr = dr.reshape(np.shape(x)); ir = ir.reshape(np.shape(x))
        dt, _ = town_tree.query(np.stack([np.ravel(x), np.ravel(y)], 1), workers=2); dt = dt.reshape(np.shape(x))
        wr = np.minimum(smoothstep(16, 55, dr), smoothstep(120, 170, dt) if BRUTAL else smoothstep(70, 120, dt))
        return rh[ir] - 0.12, h, wr, dr, dt

    g = np.arange(-H, H + 0.1, STEP); X, Y = np.meshgrid(g, g, indexing='xy')
    flat, nat, wr, dr, dt = final_height(X, Y); Hgt = flat * (1 - wr) + nat * wr
    ny, nx = Hgt.shape

    def height_at(x, y):                                                         # bilinear on the terrain mesh
        fx = np.clip((np.asarray(x) + H) / STEP, 0, nx - 1.001); fy = np.clip((np.asarray(y) + H) / STEP, 0, ny - 1.001)
        i = np.floor(fx).astype(int); j = np.floor(fy).astype(int); a = fx - i; b = fy - j
        return (Hgt[j, i] * (1 - a) + Hgt[j, i + 1] * a) * (1 - b) + (Hgt[j + 1, i] * (1 - a) + Hgt[j + 1, i + 1] * a) * b

    parts = []
    def add(name, v, f, mat, uv=None, nn=None, emissive=False):
        parts.append({'name': name, 'v': np.asarray(v, np.float32) * M, 'f': np.asarray(f, np.int32), 'uv': None if uv is None else np.asarray(uv, np.float32),
                      'n': None if nn is None else np.asarray(nn, np.float32), 'mat': mat, 'emissive': emissive})

    # terrain: smooth normals, one colour map over the whole valley
    V = np.stack([X.ravel(), Y.ravel(), Hgt.ravel()], 1)
    gy, gx = np.gradient(Hgt, STEP); N = np.stack([-gx.ravel(), -gy.ravel(), np.ones(V.shape[0])], 1); N /= np.linalg.norm(N, axis=1, keepdims=True)
    idx = np.arange(nx * ny).reshape(ny, nx); a = idx[:-1, :-1].ravel(); b = idx[:-1, 1:].ravel(); c = idx[1:, :-1].ravel(); d = idx[1:, 1:].ravel()
    F = np.concatenate([np.stack([a, b, d], 1), np.stack([a, d, c], 1)])
    UV = np.stack([(V[:, 0] + H) / SIZE, (V[:, 1] + H) / SIZE], 1)
    add('terrain', V, F, {'type': 'colourmap'}, UV, N)

    # road strip, every 4 m
    k = np.arange(0, n, 4); kk = np.concatenate([k, k[:1]]); L = road[kk] + nrm[kk] * ROAD_HALF; R = road[kk] - nrm[kk] * ROAD_HALF; z = rh[kk] + 0.05
    s = np.concatenate([k, [n]]).astype(float)
    V = np.concatenate([np.c_[L, z], np.c_[R, z]]); m = len(kk); i = np.arange(m - 1)
    F = np.concatenate([np.stack([i, i + m, i + 1 + m], 1), np.stack([i, i + 1 + m, i + 1], 1)])
    UV = np.concatenate([np.c_[np.zeros(m), s / 8], np.c_[np.ones(m), s / 8]])
    add('road', V, F, {'type': 'road'}, UV)

    obstacles = []                                                               # (x, y, radius m) or oriented boxes for the rules
    boxes = []

    # town: houses both sides, windows and doors as their own pieces (windows glow at night), street lamps
    walls = {i: ([], []) for i in range(5)}; roofs = {i: ([], []) for i in range(2)}; wins = ([], []); doors = ([], []); poles = ([], []); heads = ([], [])
    def quad(store, p0, p1, p2, p3):
        vs, fs = store; o = sum(len(x) for x in vs); vs.append(np.array([p0, p1, p2, p3])); fs.append(np.array([[o, o + 1, o + 2], [o, o + 2, o + 3]]))
    def tri(store, p0, p1, p2):
        vs, fs = store; o = sum(len(x) for x in vs); vs.append(np.array([p0, p1, p2])); fs.append(np.array([[o, o + 1, o + 2]]))
    def cuboid(store, c, ax, ay, hx, hy, z0, z1, top=True):
        P = lambda sx, sy, zz: np.r_[c + ax * hx * sx + ay * hy * sy, zz]
        for (s1, t1), (s2, t2) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            quad(store, P(s1, t1, z0), P(s2, t2, z0), P(s2, t2, z1), P(s1, t1, z1))
        if top: quad(store, P(-1, -1, z1), P(1, -1, z1), P(1, 1, z1), P(-1, 1, z1))
    ti = np.where(town)[0]; beams = ([], []); fires = []; smoke = []; cloth = {i: ([], []) for i in range(3)}; stalls = []
    plaza0, plaza1 = ti[0] + 170, ti[0] + 245                                      # market square on the left of the road
    def house(c, ax, ay, hx, hy, fl, gz):
        base = gz - 2.5; top = gz + fl * 3.0; wi = int(rng.integers(0, 5))
        cuboid(walls[wi], c, ax, ay, hx, hy, base, top, top=False)
        ridge = top + rng.uniform(2.2, 3.8); ri = int(rng.integers(0, 2)); P = lambda sx, sy, zz: np.r_[c + ax * hx * sx * 1.04 + ay * hy * sy * 1.08, zz]
        quad(roofs[ri], P(-1, -1, top), P(1, -1, top), P(1, 0, ridge), P(-1, 0, ridge)); quad(roofs[ri], P(1, 1, top), P(-1, 1, top), P(-1, 0, ridge), P(1, 0, ridge))
        Q = lambda sx, sy, zz: np.r_[c + ax * hx * sx + ay * hy * sy, zz]
        tri(walls[wi], Q(-1, -1, top), Q(-1, 0, ridge), Q(-1, 1, top)); tri(walls[wi], Q(1, 1, top), Q(1, 0, ridge), Q(1, -1, top))
        for face_axis, face_dir, half_len, half_out in ((ax, -ay, hx, hy), (-ax, ay, hx, hy), (ay, ax, hy, hx), (-ay, -ax, hy, hx)):
            bays = max(1, int(half_len * 2 / 3.0)); front = np.allclose(face_dir, -ay)
            for f in range(fl):
                for b in range(bays):
                    u = -half_len + (b + 0.5) * (2 * half_len / bays); z0 = gz + f * 3.0
                    o = c + face_dir * (half_out + 0.06) + face_axis * u
                    if front and f == 0 and b == bays // 2:
                        quad(doors, np.r_[o - face_axis * 0.6, z0], np.r_[o + face_axis * 0.6, z0], np.r_[o + face_axis * 0.6, z0 + 2.3], np.r_[o - face_axis * 0.6, z0 + 2.3]); continue
                    quad(wins, np.r_[o - face_axis * 0.6, z0 + 1.0], np.r_[o + face_axis * 0.6, z0 + 1.0], np.r_[o + face_axis * 0.6, z0 + 2.5], np.r_[o - face_axis * 0.6, z0 + 2.5])
            ob = c + face_dir * (half_out + 0.04)                                  # timber frame: floor beams, corner posts, braces
            for f in range(fl + 1):
                z0 = gz + f * 3.0 - 0.12
                quad(beams, np.r_[ob - face_axis * half_len, z0], np.r_[ob + face_axis * half_len, z0], np.r_[ob + face_axis * half_len, z0 + 0.24], np.r_[ob - face_axis * half_len, z0 + 0.24])
            for e in (-1, 1):
                p0 = ob + face_axis * (e * half_len - e * 0.12)
                quad(beams, np.r_[p0 - face_axis * 0.12, base + 2.4], np.r_[p0 + face_axis * 0.12, base + 2.4], np.r_[p0 + face_axis * 0.12, top], np.r_[p0 - face_axis * 0.12, top])
        ch = c + ax * hx * 0.5 + ay * hy * 0.35; cuboid(walls[4], ch, ax, ay, 0.45, 0.45, top - 0.5, ridge + 0.9)
        smoke.append([float(ch[0] * M), float(ch[1] * M), float((ridge + 1.0) * M)])
        boxes.append({'c': [float(c[0] * M), float(c[1] * M)], 'ax': [float(ax[0]), float(ax[1])], 'hx': float(hx * M), 'hy': float(hy * M)})
    for side in (1, -1):
        j = ti[0] + 6
        while j < ti[-1] - 10:
            wd = rng.uniform(9, 14); dp = rng.uniform(7, 10); fl = int(rng.integers(1, 3)); gap = rng.uniform(3, 9)
            if side == 1 and plaza0 - wd - 4 < j < plaza1: j = plaza1 + 2; continue
            c0 = j + int(wd / 2); ax = tang[c0]; ay = nrm[c0] * side
            house(road[c0] + ay * (ROAD_HALF + 5.0 + dp / 2), ax, ay, wd / 2, dp / 2, fl, rh[c0])
            j += int(wd + gap)
        if side == 1:                                                             # the square: stalls, a well, a fire pit
            for k_, j in enumerate(range(plaza0 + 8, plaza1 - 6, 14)):
                p = road[j] + nrm[j] * (ROAD_HALF + 14 + 4 * (k_ % 2)); cuboid(walls[1], p, tang[j], nrm[j], 1.4, 0.7, rh[j] - 0.3, rh[j] + 0.9)
                for e in (-1, 1):
                    for e2 in (-1, 1): cuboid(poles, p + tang[j] * 1.3 * e + nrm[j] * 0.6 * e2, tang[j], nrm[j], 0.05, 0.05, rh[j], rh[j] + 2.3)
                quad(cloth[k_ % 3], np.r_[p - tang[j] * 1.6 - nrm[j] * 1.0, rh[j] + 2.1], np.r_[p + tang[j] * 1.6 - nrm[j] * 1.0, rh[j] + 2.1], np.r_[p + tang[j] * 1.6 + nrm[j] * 0.9, rh[j] + 2.5], np.r_[p - tang[j] * 1.6 + nrm[j] * 0.9, rh[j] + 2.5])
                obstacles.append([float(p[0] * M), float(p[1] * M), 1.6 * M]); stalls.append([float(p[0] * M), float(p[1] * M), float(rh[j] * M), float(nrm[j][0]), float(nrm[j][1])])
            jm = (plaza0 + plaza1) // 2; wc = road[jm] + nrm[jm] * (ROAD_HALF + 26)
            prism_ = lambda store, x, y, z0, z1, r, n_: [quad(store, np.r_[x + r * np.cos(a0), y + r * np.sin(a0), z0], np.r_[x + r * np.cos(a0 + 2 * np.pi / n_), y + r * np.sin(a0 + 2 * np.pi / n_), z0],
                                                              np.r_[x + r * np.cos(a0 + 2 * np.pi / n_), y + r * np.sin(a0 + 2 * np.pi / n_), z1], np.r_[x + r * np.cos(a0), y + r * np.sin(a0), z1]) for a0 in np.arange(n_) * 2 * np.pi / n_]
            prism_(walls[4], wc[0], wc[1], rh[jm] - 0.3, rh[jm] + 0.9, 1.2, 8); obstacles.append([float(wc[0] * M), float(wc[1] * M), 1.3 * M])
            fc_ = road[jm + 18] + nrm[jm + 18] * (ROAD_HALF + 11); fires.append([float(fc_[0] * M), float(fc_[1] * M), float((rh[jm] + 0.2) * M)])
            prism_(walls[4], fc_[0], fc_[1], rh[jm] - 0.2, rh[jm] + 0.25, 0.9, 7)
        for j in range(ti[0] + 8, ti[-1] - 8, 25):
            p = road[j] + nrm[j] * side * (ROAD_HALF + 1.2)
            cuboid(poles, p, tang[j], nrm[j], 0.08, 0.08, rh[j] - 0.5, rh[j] + 5.0)
            cuboid(heads, p - nrm[j] * side * 0.4, tang[j], nrm[j], 0.25, 0.5, rh[j] + 4.75, rh[j] + 5.05)
            obstacles.append([float(p[0] * M), float(p[1] * M), 0.3 * M])

    stone_a = ([], [])
    if BRUTAL:                                                                    # a city: rows of taller houses behind the street
        for side in (1, -1):
            for row in (1, 2, 3, 4):
                j = ti[0] + 4 + int(rng.integers(0, 8))
                while j < ti[-1] - 12:
                    wd = rng.uniform(9, 15); dp = rng.uniform(8, 12); fl = int(rng.integers(2, 6)); gap = rng.uniform(2, 6)
                    if side == 1 and row <= 2 and plaza0 - wd - 6 < j < plaza1 + 4: j = plaza1 + 6; continue
                    c0 = min(j + int(wd / 2), len(road) - 1); ax = tang[c0]; ay = nrm[c0] * side
                    c = road[c0] + ay * (ROAD_HALF + 14.0 + row * 22.0 + dp / 2)
                    house(c, ax, ay, wd / 2, dp / 2, fl, float(height_at(c[0], c[1]))); j += int(wd + gap)
        # the boss arena: a ring of broken pillars, braziers, a fallen column, an altar
        for k_ in range(18):
            a0 = 2 * np.pi * k_ / 18; p = ARENA + 24 * np.r_[np.cos(a0), np.sin(a0)]; zp = float(height_at(*p)) - 0.3
            sides = 8; aa = np.linspace(0, 2 * np.pi, sides + 1); hh_ = rng.uniform(3, 12)
            for q in range(sides):
                p0 = p + 1.1 * np.r_[np.cos(aa[q]), np.sin(aa[q])]; p1 = p + 1.1 * np.r_[np.cos(aa[q + 1]), np.sin(aa[q + 1])]
                quad(stone_a, np.r_[p0, zp], np.r_[p1, zp], np.r_[p1, zp + hh_], np.r_[p0, zp + hh_])
            quad(stone_a, np.r_[p - 1.1, zp + hh_], np.r_[p + [1.1, -1.1], zp + hh_], np.r_[p + 1.1, zp + hh_], np.r_[p + [-1.1, 1.1], zp + hh_])
            obstacles.append([float(p[0] * M), float(p[1] * M), 1.2 * M])
        for k_ in range(6):
            a0 = 2 * np.pi * (k_ + 0.5) / 6; p = ARENA + 15 * np.r_[np.cos(a0), np.sin(a0)]; zp = float(height_at(*p))
            cuboid(stone_a, p, np.r_[1.0, 0.0], np.r_[0.0, 1.0], 0.5, 0.5, zp - 0.2, zp + 1.1); fires.append([float(p[0] * M), float(p[1] * M), float((zp + 1.2) * M)])
            obstacles.append([float(p[0] * M), float(p[1] * M), 0.7 * M])
        al = ARENA + np.r_[0.0, -19.0]; cuboid(stone_a, al, np.r_[1.0, 0.0], np.r_[0.0, 1.0], 2.5, 1.2, float(height_at(*al)) - 0.3, float(height_at(*al)) + 1.3)
        fc = ARENA + np.r_[9.0, 12.0]; cuboid(stone_a, fc, np.r_[0.8, 0.6], np.r_[-0.6, 0.8], 6.0, 1.0, float(height_at(*fc)) - 0.4, float(height_at(*fc)) + 1.6)

    def flush(store, name, mat, emissive=False):
        vs, fs = store
        if vs: add(name, np.concatenate(vs), np.concatenate(fs), mat, emissive=emissive)
    wall_cols = [(0.86, 0.80, 0.68), (0.78, 0.66, 0.52), (0.70, 0.45, 0.36), (0.88, 0.87, 0.82), (0.62, 0.62, 0.58)]
    for i in range(5): flush(walls[i], f'walls{i}', {'type': 'diffuse', 'rgb': wall_cols[i]})
    flush(roofs[0], 'roof0', {'type': 'diffuse', 'rgb': (0.62, 0.50, 0.28)}); flush(roofs[1], 'roof1', {'type': 'diffuse', 'rgb': (0.30, 0.27, 0.25)})
    flush(wins, 'windows', {'type': 'glass_dark', 'rgb': (0.10, 0.13, 0.17)}, emissive=True); flush(doors, 'doors', {'type': 'diffuse', 'rgb': (0.30, 0.18, 0.10)})
    flush(beams, 'beams', {'type': 'diffuse', 'rgb': (0.20, 0.13, 0.08)})
    for i_, cc in enumerate([(0.62, 0.15, 0.12), (0.18, 0.30, 0.55), (0.80, 0.70, 0.40)]): flush(cloth[i_], f'cloth{i_}', {'type': 'diffuse', 'rgb': cc})
    flush(poles, 'lamp_poles', {'type': 'diffuse', 'rgb': (0.12, 0.12, 0.13)}); flush(heads, 'lamp_heads', {'type': 'diffuse', 'rgb': (0.95, 0.92, 0.80)}, emissive=True)

    # stone towers on the two hills
    stone = ([], [])
    for cx, cy, _ in ((-210, 160, 34), (230, 120, 28)):
        zb = float(height_at(cx, cy)) - 2; rad = 5.0; ht = 26.0; sides = 12
        for s_ in range(sides):
            a0 = 2 * np.pi * s_ / sides; a1 = 2 * np.pi * (s_ + 1) / sides
            p0 = np.r_[cx + rad * np.cos(a0), cy + rad * np.sin(a0)]; p1 = np.r_[cx + rad * np.cos(a1), cy + rad * np.sin(a1)]
            quad(stone, np.r_[p0, zb], np.r_[p1, zb], np.r_[p1, zb + ht], np.r_[p0, zb + ht])
            if s_ % 2 == 0: cuboid(stone, (p0 + p1) / 2, (p1 - p0) / np.linalg.norm(p1 - p0), np.r_[np.cos((a0 + a1) / 2), np.sin((a0 + a1) / 2)], 1.2, 0.5, zb + ht, zb + ht + 1.6)
        quad(stone, np.r_[cx - rad, cy - rad, zb + ht - 0.3], np.r_[cx + rad, cy - rad, zb + ht - 0.3], np.r_[cx + rad, cy + rad, zb + ht - 0.3], np.r_[cx - rad, cy + rad, zb + ht - 0.3])
        obstacles.append([float(cx * M), float(cy * M), rad * M])
    flush(stone, 'towers', {'type': 'diffuse', 'rgb': (0.55, 0.53, 0.49)})
    flush(stone_a, 'arena', {'type': 'diffuse', 'rgb': (0.60, 0.57, 0.52)})

    # lake surface
    ang = np.linspace(0, 2 * np.pi, 49)[:-1]; ring = np.c_[LAKE[0] + 2.45 * LAKE_R * np.cos(ang), LAKE[1] + 2.45 * LAKE_R * np.sin(ang), np.full(48, lake_level)]
    V = np.concatenate([[[LAKE[0], LAKE[1], lake_level]], ring]); F = np.array([[0, 1 + i, 1 + (i + 1) % 48] for i in range(48)])
    add('lake', V, F, {'type': 'water', 'rgb': (0.06, 0.16, 0.20)})

    # trees and rocks
    cand = rng.uniform(-H * 0.82, H * 0.82, (90000, 2)); cx, cy = cand[:, 0], cand[:, 1]
    hh = height_at(cx, cy); dr_, _ = tree.query(cand, workers=2); dt_, _ = town_tree.query(cand, workers=2); dl = np.hypot(cx - LAKE[0], cy - LAKE[1])
    forest = fbm(cx, cy, 260, 500, 4) + 0.25 * (np.hypot(cx, cy) > 500)
    jc = int(0.72 * n); camp = road[jc] - nrm[jc] * 24; dcamp = np.hypot(cx - camp[0], cy - camp[1])
    ok = (dr_ > 9) & (dt_ > (140 if BRUTAL else 60)) & ((np.hypot(cx - ARENA[0], cy - ARENA[1]) > 45) if BRUTAL else True) & (dl > LAKE_R * 2.6) & (dcamp > 16) & (hh < 95) & (np.minimum.reduce([np.hypot(cx - 230, cy - 120), np.hypot(cx + 210, cy - 160)]) > 9)
    keep = ok & ((forest > (0.0 if BRUTAL else 0.12)) | (rng.random(len(cand)) < (0.06 if BRUTAL else 0.035)))
    sel = np.where(keep)[0][:(9000 if BRUTAL else 3200)]
    trunks = ([], []); crowns = {i: ([], [], []) for i in range(4)}
    def prism(store, x, y, z0, z1, r, sides=5):
        a = np.linspace(0, 2 * np.pi, sides + 1)[:-1] + rng.uniform(0, 1)
        for i_ in range(sides):
            p0 = np.r_[x + r * np.cos(a[i_]), y + r * np.sin(a[i_])]; p1 = np.r_[x + r * np.cos(a[(i_ + 1) % sides]), y + r * np.sin(a[(i_ + 1) % sides])]
            quad(store, np.r_[p0, z0], np.r_[p1, z0], np.r_[p1, z1], np.r_[p0, z1])
    ico_v = np.array([[-1, 1.618, 0], [1, 1.618, 0], [-1, -1.618, 0], [1, -1.618, 0], [0, -1, 1.618], [0, 1, 1.618], [0, -1, -1.618], [0, 1, -1.618],
                      [1.618, 0, -1], [1.618, 0, 1], [-1.618, 0, -1], [-1.618, 0, 1]], float); ico_v /= np.linalg.norm(ico_v[0])
    ico_f = np.array([[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
                      [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]])
    def blob(store, centre, radii):
        vs, fs, ns = store; o = sum(len(x) for x in vs); d = ico_v * (1 + rng.uniform(-0.12, 0.12, (12, 1)))
        vs.append(centre + d * radii); fs.append(ico_f + o); ns.append(d / np.linalg.norm(d, axis=1, keepdims=True))
    def cone(store, x, y, z0, z1, r, sides=7):
        vs, fs, ns = store; o = sum(len(x) for x in vs); a = np.linspace(0, 2 * np.pi, sides + 1)[:-1] + rng.uniform(0, 1)
        ring_ = np.c_[x + r * np.cos(a), y + r * np.sin(a), np.full(sides, z0)]; vs.append(np.concatenate([ring_, [[x, y, z1]]]))
        fs.append(np.array([[o + i_, o + (i_ + 1) % sides, o + sides] for i_ in range(sides)]))
        nn_ = np.c_[np.cos(a), np.sin(a), np.full(sides, r / (z1 - z0))]; ns.append(np.concatenate([nn_ / np.linalg.norm(nn_, axis=1, keepdims=True), [[0, 0, 1]]]))
    tents = ([], [])
    zc = float(height_at(*camp)); fires.append([float(camp[0] * M), float(camp[1] * M), float((zc + 0.2) * M)])
    for a0 in (0.4, 2.2, 4.1):
        tp = camp + 6.5 * np.r_[np.cos(a0), np.sin(a0)]; zt = float(height_at(*tp)) - 0.2; cn = [tp + 2.2 * np.r_[np.cos(a0 + q), np.sin(a0 + q)] for q in (0.785, 2.356, 3.927, 5.498)]
        for q in range(4): tri(tents, np.r_[cn[q], zt], np.r_[cn[(q + 1) % 4], zt], np.r_[tp, zt + 2.6])
        obstacles.append([float(tp[0] * M), float(tp[1] * M), 2.0 * M])
    flush(tents, 'tents', {'type': 'diffuse', 'rgb': (0.55, 0.48, 0.36)})
    dsel = np.where((dl > LAKE_R * 1.1) & (dl < LAKE_R * 2.4) & (dr_ > 12) & (rng.random(len(cand)) < 0.25))[0][:140]
    for i_ in dsel:                                                               # dead trees standing in the swamp
        x, y, z = cx[i_], cy[i_], hh[i_] - 0.4; ht = rng.uniform(5, 11); prism(trunks, x, y, z, z + ht, 0.18 + ht * 0.012, 4)
        br = rng.uniform(0, 6.28); quad(trunks, np.r_[x, y, z + ht * 0.6], np.r_[x + 0.12, y, z + ht * 0.6], np.r_[x + 2.5 * np.cos(br), y + 2.5 * np.sin(br), z + ht * 0.85], np.r_[x + 2.5 * np.cos(br) - 0.1, y + 2.5 * np.sin(br), z + ht * 0.85])
        obstacles.append([float(x * M), float(y * M), 0.4 * M])
    for i_ in sel:
        x, y, z = cx[i_], cy[i_], hh[i_] - 0.4; ht = rng.uniform(8, 19); pine = rng.random() < 0.55 or hh[i_] > 50
        if pine:
            prism(trunks, x, y, z, z + ht * 0.35, 0.22 + ht * 0.012)
            r0 = ht * rng.uniform(0.22, 0.3); cone(crowns[0], x, y, z + ht * 0.22, z + ht * 0.72, r0); cone(crowns[0], x, y, z + ht * 0.5, z + ht, r0 * 0.7)
        else:
            prism(trunks, x, y, z, z + ht * 0.55, 0.25 + ht * 0.015)
            ci = 1 + int(rng.random() < 0.2) + int(rng.random() < 0.12); blob(crowns[ci], np.r_[x, y, z + ht * 0.68], np.r_[ht * 0.3, ht * 0.3, ht * 0.32])
        obstacles.append([float(x * M), float(y * M), 0.5 * M])
    flush(trunks, 'trunks', {'type': 'diffuse', 'rgb': (0.28, 0.20, 0.14)})
    crown_cols = [(0.10, 0.24, 0.12), (0.22, 0.40, 0.14), (0.62, 0.40, 0.10), (0.48, 0.18, 0.08)]
    for i_ in range(4):
        vs, fs, ns = crowns[i_]
        if vs: add(f'crowns{i_}', np.concatenate(vs), np.concatenate(fs), {'type': 'diffuse', 'rgb': crown_cols[i_]}, nn=np.concatenate(ns))
    rocks = ([], [], [])
    rsel = np.where(ok & (rng.random(len(cand)) < 0.006))[0][:260]
    for i_ in rsel:
        r = rng.uniform(0.6, 2.8); blob(rocks, np.r_[cx[i_], cy[i_], hh[i_] + r * 0.2], np.r_[r * rng.uniform(1, 1.6), r, r * 0.7]); obstacles.append([float(cx[i_] * M), float(cy[i_] * M), r * M])
    vs, fs, ns = rocks; add('rocks', np.concatenate(vs), np.concatenate(fs), {'type': 'diffuse', 'rgb': (0.42, 0.41, 0.38)}, nn=np.concatenate(ns))

    # colour map, 4096 square over the valley (0.39 m a texel), linear albedo
    T = 4096; xs = -H + (np.arange(T) + 0.5) * SIZE / T; ys = H - (np.arange(T) + 0.5) * SIZE / T       # row 0 = north edge (v = 1)
    cmap = np.zeros((T, T, 3), np.float32); sl = np.hypot(np.gradient(Hgt, STEP, axis=1), np.gradient(Hgt, STEP, axis=0))
    for r0 in range(0, T, 512):
        PX, PY = np.meshgrid(xs, ys[r0:r0 + 512]); hh_ = height_at(PX, PY)
        fx = np.clip((PX + H) / STEP, 0, nx - 1.001); fy = np.clip((PY + H) / STEP, 0, ny - 1.001)
        i0 = np.floor(fx).astype(int); j0 = np.floor(fy).astype(int); slope = sl[j0, i0]
        q = np.stack([PX.ravel(), PY.ravel()], 1); dr2, _ = tree.query(q, workers=2); dr2 = dr2.reshape(PX.shape); dt2, _ = town_tree.query(q, workers=2); dt2 = dt2.reshape(PX.shape)
        fine = vnoise(PX, PY, 2.0, 7) * 0.5 + vnoise(PX, PY, 0.9, 8) * 0.5; mid = fbm(PX, PY, 70, 11, 3)
        grass = srgb_lin(np.array([0.33, 0.43, 0.19]))[None, None] * (1 - smoothstep(-0.4, 0.5, mid))[..., None] + srgb_lin(np.array([0.47, 0.49, 0.26]))[None, None] * smoothstep(-0.4, 0.5, mid)[..., None]
        col = grass * (0.78 + 0.44 * fine)[..., None]
        forest = fbm(PX, PY, 260, 500, 4) + 0.25 * (np.hypot(PX, PY) > 500)
        col = np.where((forest > 0.12)[..., None], col * 0.55 + srgb_lin([0.24, 0.21, 0.12]) * 0.45 * (0.8 + 0.4 * fine)[..., None], col)
        ang = np.arctan2(PY, PX); far = np.hypot(PX, PY)
        farm = (far > 520) & (far < 700) & (np.cos(ang - 2.4) > 0.3)
        fid = (np.floor((PX * 0.8 + PY * 0.6) / 55) * 7 + np.floor((PX * -0.6 + PY * 0.8) / 40) * 13) % 4
        rows_ = 0.5 + 0.5 * np.sin((PX * 0.8 + PY * 0.6) * 2 * np.pi / 1.4)
        crops = np.stack([srgb_lin([0.80, 0.68, 0.30]), srgb_lin([0.55, 0.62, 0.22]), srgb_lin([0.42, 0.30, 0.18]), srgb_lin([0.70, 0.62, 0.36])])
        fc = crops[fid.astype(int)] * (0.82 + 0.18 * rows_ + 0.1 * fine)[..., None]
        col = np.where(farm[..., None], fc, col)
        dl2 = np.hypot(PX - LAKE[0], PY - LAKE[1]); sw = smoothstep(2.9, 2.2, dl2 / LAKE_R)
        col = col * (1 - sw[..., None]) + (srgb_lin([0.26, 0.28, 0.16]) * (1 - smoothstep(-0.3, 0.4, mid)) [..., None] + srgb_lin([0.33, 0.30, 0.20]) * smoothstep(-0.3, 0.4, mid)[..., None]) * (0.7 + 0.6 * fine)[..., None] * sw[..., None]
        camp_d = np.hypot(PX - camp[0], PY - camp[1]); col = np.where((camp_d < 14)[..., None], srgb_lin([0.40, 0.33, 0.22]) * (0.8 + 0.4 * fine)[..., None], col)
        rock = smoothstep(0.45, 0.75, slope + 0.15 * mid); col = col * (1 - rock[..., None]) + srgb_lin([0.45, 0.43, 0.40]) * (0.75 + 0.5 * fine)[..., None] * rock[..., None]
        snow = smoothstep(105, 125, hh_ + 10 * mid); col = col * (1 - snow[..., None]) + srgb_lin([0.92, 0.93, 0.95])[None, None] * snow[..., None]
        shoulder = smoothstep(ROAD_HALF + 3.0, ROAD_HALF + 0.6, dr2); col = col * (1 - shoulder[..., None]) + srgb_lin([0.42, 0.34, 0.24]) * (0.8 + 0.4 * fine)[..., None] * shoulder[..., None]
        pave = ((dt2 < 118) if BRUTAL else ((dt2 < 14) & (dr2 < 16)))
        if BRUTAL:
            da2 = np.hypot(PX - ARENA[0], PY - ARENA[1]); flag = (da2 < 30) & ((np.floor(PX / 1.2) + np.floor(PY / 1.2)) % 2 < 1)
            col = np.where((da2 < 30)[..., None], srgb_lin([0.52, 0.50, 0.46]) * (0.75 + 0.2 * flag + 0.15 * fine)[..., None], col)
        col = np.where(pave[..., None], srgb_lin([0.55, 0.53, 0.50]) * (0.85 + 0.25 * (vnoise(PX, PY, 0.5, 3) > 0.15))[..., None], col)
        cmap[r0:r0 + 512] = np.clip(col, 0, 1)
    # road texture: 256 across x 512 along (8 m), asphalt, edge lines, dashed centre line
    rt = np.zeros((512, 256, 3), np.float32); u_ = (np.arange(256) + 0.5) / 256; v_ = (np.arange(512) + 0.5) / 512
    UU, VV = np.meshgrid(u_, v_); noise = np.random.default_rng(5).random((512, 256)) * 0.5 + vnoise(UU * 300, VV * 600, 9, 2) * 0.5
    rt[:] = srgb_lin([0.47, 0.38, 0.27]) * (0.78 + 0.44 * noise)[..., None]                 # packed earth
    rut = np.exp(-((UU - 0.3) / 0.05) ** 2) + np.exp(-((UU - 0.7) / 0.05) ** 2); rt *= (1 - 0.35 * rut)[..., None]       # wheel ruts
    mid = np.exp(-((UU - 0.5) / 0.07) ** 2) * (vnoise(UU * 200, VV * 400, 3, 4) > 0.45); rt = rt * (1 - mid[..., None]) + srgb_lin([0.36, 0.42, 0.20]) * mid[..., None]
    side = smoothstep(0.12, 0.0, UU) + smoothstep(0.88, 1.0, UU); rt = rt * (1 - side[..., None]) + srgb_lin([0.36, 0.42, 0.20]) * (0.8 + 0.4 * noise)[..., None] * side[..., None]

    np.savez_compressed(out/'world.npz', cmap=(cmap * 65535).astype(np.uint16), roadtex=(rt * 65535).astype(np.uint16), height=Hgt.astype(np.float32),
                        parts=np.array([json.dumps({k: p[k] for k in ('name', 'mat', 'emissive')}) for p in parts]),
                        **{f'v{i}': p['v'] for i, p in enumerate(parts)}, **{f'f{i}': p['f'] for i, p in enumerate(parts)},
                        **{f'uv{i}': p['uv'] for i, p in enumerate(parts) if p['uv'] is not None}, **{f'n{i}': p['n'] for i, p in enumerate(parts) if p['n'] is not None})
    meta = {'units': 'inches, z up', 'height': {'origin': [-H * M, -H * M], 'step': STEP * M, 'nx': int(nx), 'ny': int(ny), 'file': 'height grid in world.npz, metres'},
            'road': {'points': (np.c_[road[::2] * M, (rh[::2] + 0.05) * M]).round(1).tolist(), 'halfWidth': ROAD_HALF * M, 'lengthM': float(total),
                     'town': [int(ti[0] // 2), int(ti[-1] // 2)]},
            'lake': {'centre': [LAKE[0] * M, LAKE[1] * M], 'radius': LAKE_R * 2.45 * M, 'level': lake_level * M},
            'obstacles': obstacles, 'buildings': boxes, 'fires': fires, 'smoke': smoke, 'stalls': stalls, 'camp': [float(camp[0] * M), float(camp[1] * M), float(zc * M)],
            'plaza': {'from': int(plaza0 // 2), 'to': int(plaza1 // 2), 'depth': 32 * M},
            'arena': {'centre': [float(ARENA[0] * M), float(ARENA[1] * M)], 'z': float(height_at(*ARENA) * M), 'radius': 30 * M} if BRUTAL else None,
            'swamp': {'centre': [LAKE[0] * M, LAKE[1] * M], 'radius': 2.45 * LAKE_R * M}, 'triangles': int(sum(len(p['f']) for p in parts)),
            'parts': {p['name']: int(len(p['f'])) for p in parts}}
    (out/'world.json').write_text(json.dumps(meta))
    print('world: road %.0f m, %d parts, %d triangles, %d trees, %d buildings, %d rocks; lake level %.1f m' %
          (total, len(parts), meta['triangles'], len(sel), len(boxes), len(rsel), lake_level), flush=True)


if __name__ == '__main__': build(sys.argv[1])
