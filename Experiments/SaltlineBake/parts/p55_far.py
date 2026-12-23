# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: mountains, distant town. Edit only this file for this part.
# ---------------------------------------------------------------- the far coast: forested mountains across the bay and inland, with a town's lights along the shore
import bmesh
# (the kilometre's sections name the one point the backdrop hangs round; a single frame (LOOK) did not, and showed other hills than the
#  kilometre does. The point is the camera of the approved bend, 6060: the same one tiles.py writes.)
S.setdefault('far', dict(pos=[89.4, 4161.9, 11.8], look=[87.35, 4171.83, 10.9]))
cx, cy = S.get('far', S['cam'])['pos'][0], S.get('far', S['cam'])['pos'][1]
# Seen from the road the far coast is a few degrees tall: ranges one behind another, each paler and nearer the sky's own colour
# than the one in front (the air between), never a wall. Foothills rise slowly from an uneven shore; the high ground stands far
# back, so its crests clear the nearer ridges by a degree or two and no more.
bm = bmesh.new(); nA, nR = 2160, int(os.environ.get('FAR_RINGS', '210')); R0, R1 = 2600.0, 30000.0; grid = []
import random as _r; rr_ = _r.Random(11)
from mathutils import noise as _mn
def _sst(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
sun_deg = math.degrees(math.atan2(sun_dir.x, sun_dir.y))
# islets in the bay toward the sun (dark shapes on the bright water give the distance its scale): bearing from the sun, range, height, radius
ISLETS = [(-17.0, 3100.0, 95.0, 260.0), (-11.5, 4300.0, 60.0, 180.0), (12.5, 3600.0, 120.0, 330.0), (9.0, 7400.0, 130.0, 430.0), (-27.0, 6100.0, 150.0, 520.0)]
isl = [(cx + math.sin(math.radians(sun_deg + b_)) * r_, cy + math.cos(math.radians(sun_deg + b_)) * r_, h_, w_) for b_, r_, h_, w_ in ISLETS]
# (the islets stood in this ring until 23 December: at 3 to 6 km its points lie 50 to 100 m apart, and a 250 m islet came out as a few
#  faceted spikes. parts/p56_farlife.py now builds each islet as a mesh of its own, 4 to 6 m a point; FAR_ISLETS=0 brings the old ones back)
NEW_ISLETS = os.environ.get('FAR_ISLETS', '1') != '0'
# ---------------------------------------------------------------- the land itself, plain numpy (no Blender in this block: it is tested on its own)
import numpy as _npf
FW_CELL = 36.0
def fw_hash(ix, iy, s):
    """a number 0..1 for every whole place (ix, iy): the same on every machine"""
    h = (ix.astype(_npf.int64) * 374761393 + iy.astype(_npf.int64) * 668265263 + int(s) * 1442695041) & 0xffffffff
    h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff; return ((h ^ (h >> 16)) & 0xffffff).astype(_npf.float32) / 16777215.0
def fw_noise(x, y, s):
    """smooth noise, -1..1, one bump a unit"""
    ix = _npf.floor(x); iy = _npf.floor(y); u = (x - ix).astype(_npf.float32); v = (y - iy).astype(_npf.float32); u = u * u * u * (u * (u * 6 - 15) + 10); v = v * v * v * (v * (v * 6 - 15) + 10)
    a = fw_hash(ix, iy, s); b = fw_hash(ix + 1, iy, s); c = fw_hash(ix, iy + 1, s); d = fw_hash(ix + 1, iy + 1, s)
    return ((a + (b - a) * u) * (1 - v) + (c + (d - c) * u) * v) * 2 - 1
def fw_fbm(x, y, s, n=4, g=0.5):
    r = 0.0; a = 1.0; t = 0.0
    for k in range(n): r = r + a * fw_noise(x * 2.03 ** k + 17.3 * k, y * 2.03 ** k - 9.1 * k, s + k); t += a; a *= g
    return r / t * 1.6
def fw_step(a, b, x):
    t = _npf.clip((x - a) / (b - a), 0.0, 1.0); return t * t * (3 - 2 * t)
# old volcanoes, each a broad shield before the rain cut it: bearing, range (km), height (m) of the shield, radius (km). From the road:
# headlands at 4 to 6 km, a main range at 8 to 12, high islands at 18 to 25: each paler than the one in front of it.
FW_SHIELDS = [(351.5, 5.2, 300.0, 1.5), (9.0, 5.4, 300.0, 1.8), (358.5, 9.6, 1180.0, 3.0), (18.0, 11.0, 1120.0, 3.2), (36.0, 8.5, 760.0, 3.4), (52.0, 9.5, 900.0, 5.0),
              (9.0, 19.0, 2050.0, 5.6), (27.0, 21.0, 2250.0, 5.6), (347.5, 20.0, 1350.0, 4.0),
              (330.5, 23.5, 1150.0, 3.0), (317.0, 21.5, 1700.0, 4.4), (304.5, 11.5, 760.0, 2.6), (297.0, 15.0, 1250.0, 4.0)]
def fw_rivers(h, sea, dx, rng, K, dt, up, talus):
    """one spell of rain: every cell sends its water to its steepest neighbour, streams cut in proportion to the root of the land they
    drain, slopes steeper than the ground can hold come down. (Lines of flow are followed by doubling the stride, not cell by cell.)"""
    ny, nx = h.shape; N = ny * nx; best = _npf.zeros((ny, nx), _npf.float32); rcv = _npf.arange(N).reshape(ny, nx); own = rcv.copy(); dist = _npf.full((ny, nx), dx, _npf.float32); low = _npf.full((ny, nx), 1e9, _npf.float32)
    P = _npf.pad(h, 1, mode='edge')
    for j, i in ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
        L = dx * math.hypot(i, j); q = P[1 + j:1 + j + ny, 1 + i:1 + i + nx]; low = _npf.minimum(low, q)
        s = (h - q) / L * (1.0 + 0.35 * (rng.random((ny, nx), dtype=_npf.float32) - 0.5))
        m = (s > best) & (q < h); best[m] = s[m]; rcv[m] = (own + j * nx + i)[m]; dist[m] = L
    rcv[sea] = own[sea]; pit = (rcv == own) & ~sea; h = _npf.where(pit, low + 0.3, h)
    r = _npf.append(rcv.ravel(), N); o = _npf.arange(N + 1); r[r == o] = N; root = r[:N] == N                # (N: a sink below every outlet)
    A = _npf.ones(N + 1); A[N] = 0; p = r.copy()
    for k in range(12): A += _npf.bincount(p, A, N + 1); A[N] = 0; p = p[p]
    F = K * dt * (A[:N] * dx * dx) ** 0.5 / dist.ravel(); F[root] = 0
    a = _npf.append(_npf.where(root, h.ravel(), (h.ravel() + _npf.ravel(up) * dt) / (1 + F)), 0.0); b = _npf.append(_npf.where(root, 0.0, F / (1 + F)), 0.0); p = r.copy()
    for k in range(12): a = a + b * a[p]; b = b * b[p]; p = p[p]
    c = _npf.append(_npf.where(root, 0.0, dist.ravel() * talus), 0.0); p = r.copy(); a[N] = 1e9
    for k in range(12): a = _npf.minimum(a, c + a[p]); c = c + c[p]; p = p[p]
    return a[:N].reshape(ny, nx).astype(_npf.float32), A[:N].reshape(ny, nx), rcv
def fw_zoom(a):
    """twice as many cells each way"""
    b = _npf.repeat(_npf.repeat(a, 2, 0), 2, 1); P = _npf.pad(b, 1, mode='edge'); return (P[:-2, 1:-1] + P[2:, 1:-1] + P[1:-1, :-2] + P[1:-1, 2:] + 2 * b) / 6
def fw_land(seed=7):
    """heights (m over the sea; under it: negative) on a grid of FW_CELL, x -21 to 21 km and y -1 to 26 km about the backdrop's own point"""
    rng = _npf.random.default_rng(seed); dx = FW_CELL * 4; nx = int(42000 / dx); ny = int(27000 / dx); h = None
    for lv, its in ((0, 80), (1, 30), (2, 12)):
        X, Y = _npf.meshgrid(-21000 + (_npf.arange(nx) + 0.5) * dx, -1000 + (_npf.arange(ny) + 0.5) * dx)
        wx = X + 1500 * fw_fbm(X / 5200, Y / 5200, 31, 5, 0.55); wy = Y + 1500 * fw_fbm(X / 5200, Y / 5200, 57, 5, 0.55); s = 0.0; s0 = -9.0
        for b, r, H, R in FW_SHIELDS:
            q = _npf.hypot(wx - math.sin(math.radians(b)) * r * 1000, wy - math.cos(math.radians(b)) * r * 1000) / (R * 1000)
            s0 = _npf.maximum(s0, 1.12 - q); s = s + (H * _npf.clip(1.12 - q, 0, 1) ** 1.1) ** 3          # (added by their cubes: two shields meet in a saddle, not in a crease)
        s = _npf.cbrt(s); s = s * (1.0 + 0.42 * fw_fbm(X / 3000, Y / 3000, 5, 5, 0.6)); sea = s0 <= 0
        if h is None: h = _npf.where(sea, 0.0, _npf.maximum(s + 20, 2.0)).astype(_npf.float32)
        else: h = fw_zoom(h)[:ny, :nx]; h = _npf.where(sea, 0.0, _npf.maximum(h + (4.0 + 0.03 * h) * fw_noise(X / (dx * 1.7), Y / (dx * 1.7), 88 + lv), 1.0))
        for k in range(its): h, A, rcv = fw_rivers(h, sea, dx, rng, 1.0, (0.010, 0.0045, 0.0030)[lv], s * (0.010 if lv == 0 else 0.0), (1.0, 1.05, 1.15)[lv])
        if lv < 2: dx /= 2; nx *= 2; ny *= 2
    P = _npf.pad(h, 1, mode='edge'); h = 0.5 * h + 0.125 * (P[:-2, 1:-1] + P[2:, 1:-1] + P[1:-1, :-2] + P[1:-1, 2:])
    # then the islands sank a little, as old volcanoes do: the sea stands in the mouths of the valleys, the spurs between them are its points
    return _npf.where(sea, -40.0, h - 45.0).astype(_npf.float32), A
def fw_at(g, x, y, order=3):
    """a value of the grid at places x, y (metres about the backdrop's point), smoothly between the cells"""
    ny, nx = g.shape; u = (x + 21000) / FW_CELL - 0.5; v = (y + 1000) / FW_CELL - 0.5; i = _npf.floor(u).astype(_npf.int64); j = _npf.floor(v).astype(_npf.int64); fu = (u - i).astype(_npf.float32); fv = (v - j).astype(_npf.float32)
    def W(t): return (((-0.5 * t + 1) * t - 0.5) * t, (1.5 * t - 2.5) * t * t + 1, ((-1.5 * t + 2) * t + 0.5) * t, (0.5 * t - 0.5) * t * t) if order == 3 else (0, 1 - t, t, 0)
    wu = W(fu); wv = W(fv); out = _npf.zeros(_npf.shape(x), _npf.float32); f = g.ravel()
    for b in range(4):
        if order != 3 and b in (0, 3): continue
        row = _npf.clip(j + b - 1, 0, ny - 1) * nx
        for a in range(4):
            if order != 3 and a in (0, 3): continue
            out += f[row + _npf.clip(i + a - 1, 0, nx - 1)] * wu[a] * wv[b]
    return out
def fw_fold(x, y):
    """the land north of the road is laid out; the land behind the forest to the east and south is its mirror image about the bearing 55
    degrees (never both in one picture)"""
    a = math.radians(110.0); m = (x * math.cos(math.radians(55)) - y * math.sin(math.radians(55))) > 0
    return _npf.where(m, y * math.sin(a) + x * math.cos(a), x), _npf.where(m, -y * math.cos(a) + x * math.sin(a), y)
def fw_gully(x, y, gx, gy, lam, s):
    """small gullies running down the slope, `lam` metres apart, -1 (a bed) to 1 (a rib): stripes along the fall line, drawn round
    scattered points and blended, so they fork and join"""
    c = 1.6 * lam; u = x / c; v = y / c; i0 = _npf.floor(u); j0 = _npf.floor(v); g = _npf.hypot(gx, gy) + 1e-4; px = -gy / g; py = gx / g; C = 0.0; S_ = 0.0; w_ = 0.0
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            dx = u - (i0 + i + 0.15 + 0.7 * fw_hash(i0 + i, j0 + j, s)); dy = v - (j0 + j + 0.15 + 0.7 * fw_hash(i0 + i, j0 + j, s + 1)); w = _npf.maximum(0.0, 1 - (dx * dx + dy * dy) / 1.7) ** 3
            t = (dx * px + dy * py) * c * 6.2832 / lam + 6.2832 * fw_hash(i0 + i, j0 + j, s + 2); C = C + w * _npf.cos(t); S_ = S_ + w * _npf.sin(t); w_ = w_ + w
    return C / _npf.maximum(_npf.hypot(C, S_), 0.35 * w_ + 1e-6)
def fw_crowns(x, y, c, s):
    """the roof of a tropical forest: round crowns about c metres apart, each its own height, 0 (a gap) to about 1.4 (one tree standing over the rest)"""
    u = x / c; v = y / c; i0 = _npf.floor(u); j0 = _npf.floor(v); best = _npf.zeros(_npf.shape(x), _npf.float32)
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            k = fw_hash(i0 + i, j0 + j, s + 2); q = (u - (i0 + i + fw_hash(i0 + i, j0 + j, s))) ** 2 + (v - (j0 + j + fw_hash(i0 + i, j0 + j, s + 1))) ** 2
            best = _npf.maximum(best, (0.45 + 0.5 * k + 0.45 * (k > 0.94)) * _npf.sqrt(_npf.maximum(0.0, 1 - q / (0.75 + 0.5 * k))))
    return best
def fw_ground(H, x, y):
    """the bare ground (no trees) at places x, y about the backdrop's point: height, its slope east and north, the gullies"""
    X, Y = fw_fold(x, y); e = 45.0
    k = 20 * fw_fbm(X / 150, Y / 150, 71, 3); h = fw_at(H, X + k, Y + 20 * fw_fbm(X / 150, Y / 150, 77, 3))
    gx = (fw_at(H, X + e, Y, 1) - fw_at(H, X - e, Y, 1)) / (2 * e); gy = (fw_at(H, X, Y + e, 1) - fw_at(H, X, Y - e, 1)) / (2 * e); sl = _npf.hypot(gx, gy)
    g1 = fw_gully(X, Y, gx, gy, 150.0, 301); g2 = fw_gully(X, Y, gx, gy, 62.0, 311)
    st = fw_step(0.12, 0.6, sl) * fw_step(8.0, 90.0, h); h = h + st * (13.0 * g1 + 5.0 * g2)
    # the shore: a cliff where the sea has cut into a spur, a beach at the head of a bay
    cl = fw_step(0.05, 0.75, fw_fbm(X / 620, Y / 620, 91, 3) + 1.1 * _npf.clip(sl - 0.28, -0.3, 0.5)); up = fw_step(-1.0, 5.0, h)
    h = _npf.where(h > -6, _npf.maximum(h * (0.35 + 0.65 * fw_step(0, 22, h)) * (1 - cl) + h * cl, 0) * up + up * cl * 34.0 * (1 - fw_step(10, 150, h)) + _npf.minimum(h, 0), h)
    return h, gx, gy, g1, g2, cl, X, Y
def fw_mesh(H, A, views):
    """the far land as seen from the road: columns by bearing (closer together where the road looks), rings by range, each corner lifted
    to the crowns of its trees; what no place on the road can see is left out. Gives corners, squares, and for each corner four numbers:
    light or dark green, bare rock, pale landslip, grassland."""
    deg = _npf.concatenate([_npf.arange(286.0, 416.0, 0.052), _npf.arange(416.0, 556.0, 0.3)]); a = _npf.radians(deg)
    r = _npf.concatenate([2300 * (6000 / 2300.) ** _npf.linspace(0, 1, 190, endpoint=False), 6000 * (13500 / 6000.) ** _npf.linspace(0, 1, 300, endpoint=False), 13500 * (25800 / 13500.) ** _npf.linspace(0, 1, 220)])
    nR = len(r); nA = len(a); x = (r[:, None] * _npf.sin(a)[None]).astype(_npf.float32); y = (r[:, None] * _npf.cos(a)[None]).astype(_npf.float32)
    h, gx, gy, g1, g2, cl, X, Y = fw_ground(H, x, y); sl = _npf.hypot(gx, gy)
    # what grows and what is bare
    n1 = fw_fbm(X / 420, Y / 420, 121, 4); n2 = fw_fbm(X / 90, Y / 90, 131, 3); rib = 0.6 * g1 + 0.4 * g2
    rock = fw_step(0.95, 1.35, sl + 0.22 * n2 + 0.12 * rib + 0.1 * n1) * fw_step(60, 260, h) + cl * (1 - fw_step(24, 44, h + 8 * n2)) * fw_step(1.0, 3.0, h)
    slip = _npf.zeros_like(h); rg = _npf.random.default_rng(41); gy_, gx_ = _npf.gradient(H, FW_CELL); st = _npf.argwhere((_npf.hypot(gx_, gy_) > 0.75) & (H > 110) & (H < 1100))
    for q in st[rg.integers(0, len(st), 330)]:                                          # landslips: from a steep place down the fall line, widening
        px = -21000 + (q[1] + 0.5) * FW_CELL; py = -1000 + (q[0] + 0.5) * FW_CELL; L = 120 + 330 * rg.random() ** 2; w0 = 9 + 16 * rg.random(); k = 0.0
        if not 2300 < math.hypot(px, py) < 15000: continue
        path = [(px, py)]
        while k < L:
            j = int((path[-1][1] + 1000) / FW_CELL); i = int((path[-1][0] + 21000) / FW_CELL)
            if not (0 < j < H.shape[0] - 1 and 0 < i < H.shape[1] - 1): break
            g = math.hypot(gx_[j, i], gy_[j, i])
            if g < 0.3: break
            path.append((path[-1][0] - gx_[j, i] / g * 25, path[-1][1] - gy_[j, i] / g * 25)); k += 25
        if len(path) < 3: continue
        p = _npf.array(path); b0 = math.degrees(math.atan2(px, py)) % 360; b0 += 360 if b0 < 200 else 0; R_ = math.hypot(px, py); da = math.degrees((L + 60) / R_)
        c0, c1 = _npf.searchsorted(deg[:2500], (b0 - da, b0 + da)); r0, r1 = _npf.searchsorted(r, (R_ - L - 60, R_ + L + 60))
        if c1 <= c0 or r1 <= r0: continue
        xx = x[r0:r1, c0:c1]; yy = y[r0:r1, c0:c1]; d = _npf.full(xx.shape, 9.0, _npf.float32)
        for m, (ax, ay) in enumerate(p): d = _npf.minimum(d, _npf.hypot(xx - ax, yy - ay) / (w0 * (0.8 + 1.1 * m / len(p)) + 9))
        slip[r0:r1, c0:c1] = _npf.maximum(slip[r0:r1, c0:c1], fw_step(1.25, 0.7, d + 0.35 * n2[r0:r1, c0:c1]))
    grass = fw_step(0.30, 0.42, fw_fbm(X / 520, Y / 520, 141, 5, 0.6)) * fw_step(330, 160, h) * fw_step(0.55, 0.3, sl) * fw_step(4, 9, h)
    tone = _npf.clip(0.5 + 0.26 * rib + 0.32 * n1 + 0.22 * n2 + 0.1 * fw_step(300, 900, h), 0, 1)
    bare = _npf.clip(rock + slip + grass, 0, 1); hh = fw_hash(_npf.arange(nA)[None] * 7 + 3, _npf.arange(nR)[:, None] * 5 + 1, 9)
    # (round crowns where one is wider than two corners; farther off a corner is a tree)
    roof = 0.25 + 0.75 * hh ** 1.5 + 0.35 * (hh > 0.97); near = (h > 2) & (r[:, None] < 10500); roof[near] = fw_crowns(X[near], Y[near], 15.0, 151)
    tree = (1 - bare) * fw_step(4, 13, h) * (11.0 * roof + 3.5 * n2)
    z = h + _npf.maximum(tree, 0) + rock * fw_step(6, 40, h) * 7.0 * (hh - 0.5)
    # what the road sees: from each place on it, a corner counts if no nearer ground stands more than a hair higher in the same direction
    V = _npf.stack([x, y, z], -1).reshape(-1, 3); see = _npf.zeros(len(V), bool)
    for vx, vy, vz in views:
        dx = V[:, 0] - vx; dy = V[:, 1] - vy; D = _npf.hypot(dx, dy); b = _npf.floor((_npf.degrees(_npf.arctan2(dx, dy)) % 360) / 0.16).astype(_npf.int64); el = _npf.degrees(_npf.arctan2(V[:, 2] - vz, D))
        o = _npf.lexsort((D, b)); e = el[o] + b[o] * 100.0; m = _npf.maximum.accumulate(e); see[o] |= e > m - 0.22
    see = see.reshape(nR, nA); s2 = see.copy()
    for d in (1, 2): s2[d:] |= see[:-d]; s2[:-d] |= see[d:]
    s2[:, 1:] |= s2[:, :-1].copy(); s2[:, :-1] |= s2[:, 1:].copy()
    f = s2[:-1, :-1] & s2[1:, :-1] & s2[:-1, 1:] & s2[1:, 1:]; zq = z.reshape(nR, nA); f &= _npf.maximum(_npf.maximum(zq[:-1, :-1], zq[1:, :-1]), _npf.maximum(zq[:-1, 1:], zq[1:, 1:])) > -1.5
    j, i = _npf.nonzero(f); n = j * nA + i; Q = _npf.stack([n, n + 1, n + nA + 1, n + nA], -1)[:, ::-1]                # (counter-clockwise from above)
    C = _npf.stack([tone, _npf.clip(rock, 0, 1), slip, grass], -1).reshape(-1, 4).astype(_npf.float32)
    used = _npf.zeros(len(V), bool); used[Q.ravel()] = True; new = _npf.cumsum(used) - 1
    return V[used], new[Q].astype(_npf.int32), C[used], (deg, r, z, C)
def fw_old_ring():
    """the ranges as they were until 23 December (FAR_ERODE=0, or if the new land fails)"""
    raw = []
    for j in range(nR + 1):
        row = []
        for i in range(nA):
            a = i / nA * 2 * math.pi; t = j / nR; deg = math.degrees(a) % 360
            shore = R0 * (1.0 + 0.3 * _mn.noise(Vector((math.sin(a) * 1.7, math.cos(a) * 1.7, 4.2))))          # bays and points
            r = shore + (R1 - shore) * t ** 1.7
            x = cx + math.sin(a) * r; y = cy + math.cos(a) * r
            sd = (deg - sun_deg + 180) % 360 - 180                                  # bearing from the sun, -180..180
            # eroded ridges: a ridged multifractal for the crests and gullies, a broad fractal for the massifs
            ridge = _mn.ridged_multi_fractal(Vector((x * 0.00019, y * 0.00019, 0.37)), 0.9, 2.05, 8, 1.0, 2.2, noise_basis='PERLIN_ORIGINAL')
            mass = _mn.fractal(Vector((x * 0.00006, y * 0.00006, 1.9)), 0.75, 2.0, 4, noise_basis='PERLIN_ORIGINAL')
            fine = _mn.fractal(Vector((x * 0.0013, y * 0.0013, 7.1)), 0.6, 2.1, 4, noise_basis='PERLIN_ORIGINAL')
            h = max(0.0, (0.6 + 0.4 * mass) * ridge + 0.06 * fine)
            # spurs and gullies a kilometre apart, as rain cuts them into every tropical slope: the sun then lights one side of each and
            # shades the other (the slopes of the first frames were smooth cones)
            spur = _mn.ridged_multi_fractal(Vector((x * 0.0011, y * 0.0011, 2.3)), 0.95, 2.1, 5, 1.0, 2.0, noise_basis='PERLIN_ORIGINAL')
            h *= 0.7 + 0.3 * min(spur, 2.0) / 1.2
            # open water to the west and a gap under the sun; lower ground across the bay beside the sun (all eased: no cliffs)
            west = _sst(185, 200, deg) * (1 - _sst(290, 305, deg))
            gap = 1 - _sst(6, 17, abs(sd))
            land = (1 - west) * (1 - gap)
            head = _sst(8, 18, sd) * (1 - _sst(50, 72, sd))
            dist_ = (r - shore) / 1000.0                                             # km inland
            env_ = _sst(0.0, 1.6, dist_) * (0.16 + 0.34 * _sst(1.0, 5.0, dist_) + 0.5 * _sst(5.0, 17.0, dist_)) * (1.0 - 0.5 * _sst(20.0, 27.4, dist_))
            z = h * land * env_ * (1.0 - 0.4 * head)
            zi = 0.0
            for ix, iy, ih, iw in (isl if not NEW_ISLETS else ()):
                q = ((x - ix) ** 2 + (y - iy) ** 2) / (iw * iw)
                if q < 7.0:      # a rocky islet: an uneven outline, a broken crest, steep sides
                    rough = _mn.fractal(Vector((x * 0.006, y * 0.006, ih)), 0.7, 2.1, 5, noise_basis='PERLIN_ORIGINAL')
                    zi = max(zi, ih * max(0.0, 1.0 - math.sqrt(q) / 1.7 + 0.55 * rough) ** 1.25 * (0.55 + 0.9 * ridge))
            row.append((x, y, z, zi))
        raw.append(row)
    vals = sorted(v[2] for row in raw for v in row if v[2] > 0.001)
    top = vals[int(len(vals) * 0.985)] if vals else 1.0
    for row in raw:
        grid.append([bm.verts.new((x, y, max(-25.0, max(z / top * float(os.environ.get('FAR_CREST_M', '1250')), zi) - 22.0))) for x, y, z, zi in row])
    for j in range(nR):
        for i in range(nA):
            bm.faces.new((grid[j][i], grid[j][(i + 1) % nA], grid[j + 1][(i + 1) % nA], grid[j + 1][i]))
FW_H = None; mme = None
try:
    if os.environ.get('FAR_ERODE', '1') == '0': raise RuntimeError('FAR_ERODE=0: the old ring')
    FW_H, FW_A = fw_land()
    # places along the whole kilometre from which the far land is seen (about the backdrop's own point): the same list for every section
    _v, _q, _c, _full = fw_mesh(FW_H, FW_A, [(18.0, -634.0, 10.0), (53.0, -396.0, 11.0), (0.0, 0.0, 12.0), (17.0, 170.0, 15.0), (45.0, 330.0, 20.0)]); del _full
    _v[:, 0] += cx; _v[:, 1] += cy
    mme = bpy.data.meshes.new('far_mountains'); mme.vertices.add(len(_v)); mme.vertices.foreach_set('co', _v.astype(_npf.float32).ravel())
    mme.loops.add(_q.size); mme.loops.foreach_set('vertex_index', _q.ravel()); mme.polygons.add(len(_q)); mme.polygons.foreach_set('loop_start', _npf.arange(0, _q.size, 4, dtype=_npf.int32))
    try: mme.polygons.foreach_set('loop_total', _npf.full(len(_q), 4, _npf.int32))
    except Exception: pass                                                                   # (newer Blenders work it out themselves)
    mme.update(calc_edges=True); mme.validate()
    mme.attributes.new('land', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', _c.ravel()); del _v, _q, _c
    bm.free()
except Exception:
    import traceback; traceback.print_exc()
    mme = None; FW_H = None; fw_old_ring()
if mme is None: mme = bpy.data.meshes.new('far_mountains'); bm.to_mesh(mme); bm.free()
mme.polygons.foreach_set('use_smooth', [True] * len(mme.polygons))
mo = bpy.data.objects.new('far_mountains', mme); scn.collection.objects.link(mo)
print('FAR mountains', len(mme.vertices), 'points,', len(mme.polygons), 'faces, crest', round(float(FW_H.max())) if FW_H is not None else '(old ring)', 'm', flush=True)
# ---------------------------------------------------------------- what far land is made of (the ring here, the islets in p56)
# A forested coast seen across a few kilometres of water is not one green: it is tree crowns, each a little dome with a lit side
# and a shaded side and a dark gap round it, each its own green; grey-brown rock where the ground is too steep for trees; pale
# sand and wet dark rock at the water. All of it from the place itself (world metres), so it needs no unwrapping.
def far_canopy(nt, crest=False, land=False):
    """land: the corners carry the attribute 'land' (light or dark green, bare rock, landslip, grassland), worked out from the ground itself"""
    N_ = nt.nodes; L_ = nt.links; pb_ = N_['Principled BSDF']
    def M_(op, a, b=None):
        n = N_.new('ShaderNodeMath'); n.operation = op
        for k_, v_ in ((0, a), (1, b)):
            if v_ is None: continue
            if isinstance(v_, (int, float)): n.inputs[k_].default_value = v_
            else: L_.new(v_, n.inputs[k_])
        return n.outputs[0]
    def MR_(v, a, b, c=0.0, d=1.0):
        n = N_.new('ShaderNodeMapRange'); n.inputs[1].default_value = a; n.inputs[2].default_value = b; n.inputs[3].default_value = c; n.inputs[4].default_value = d; L_.new(v, n.inputs[0]); return n.outputs[0]
    def MIX_(fac, a, b, kind='MIX'):
        n = N_.new('ShaderNodeMix'); n.data_type = 'RGBA'; n.blend_type = kind
        for k_, v_ in ((0, fac), (6, a), (7, b)):
            if isinstance(v_, (int, float)): n.inputs[k_].default_value = v_
            elif isinstance(v_, tuple): n.inputs[k_].default_value = v_
            else: L_.new(v_, n.inputs[k_])
        return n.outputs[2]
    g = N_.new('ShaderNodeNewGeometry'); pos = g.outputs['Position']
    # crowns: cells about 9 m across, pushed about so they do not stand in rows
    wn = N_.new('ShaderNodeTexNoise'); wn.inputs['Scale'].default_value = 0.03; wn.inputs['Detail'].default_value = 2; L_.new(pos, wn.inputs['Vector'])
    ws = N_.new('ShaderNodeVectorMath'); ws.operation = 'SUBTRACT'; L_.new(wn.outputs['Color'], ws.inputs[0]); ws.inputs[1].default_value = (0.5, 0.5, 0.5)
    wk = N_.new('ShaderNodeVectorMath'); wk.operation = 'SCALE'; L_.new(ws.outputs[0], wk.inputs[0]); wk.inputs['Scale'].default_value = 9.0
    wa = N_.new('ShaderNodeVectorMath'); wa.operation = 'ADD'; L_.new(pos, wa.inputs[0]); L_.new(wk.outputs[0], wa.inputs[1])
    vor = N_.new('ShaderNodeTexVoronoi'); vor.voronoi_dimensions = '2D'; vor.feature = 'F1'; vor.inputs['Scale'].default_value = float(os.environ.get('FAR_CROWN', '0.105')); L_.new(wa.outputs[0], vor.inputs['Vector'])
    dome = M_('POWER', MR_(vor.outputs['Distance'], 0.0, 0.62, 1.0, 0.0), 0.6)
    cr = N_.new('ShaderNodeSeparateXYZ'); L_.new(vor.outputs['Color'], cr.inputs[0])
    ramp = N_.new('ShaderNodeValToRGB'); e_ = ramp.color_ramp.elements
    e_[0].position = 0.0; e_[0].color = (0.020, 0.043, 0.013, 1); e_[1].position = 1.0; e_[1].color = (0.105, 0.125, 0.034, 1)
    e2 = e_.new(0.45); e2.color = (0.036, 0.072, 0.019, 1); e3 = e_.new(0.82); e3.color = (0.058, 0.100, 0.027, 1)
    L_.new(cr.outputs['X'], ramp.inputs['Fac'])
    # whole slopes a little greener or drier than their neighbours
    bn = N_.new('ShaderNodeTexNoise'); bn.inputs['Scale'].default_value = 0.004; bn.inputs['Detail'].default_value = 3; L_.new(pos, bn.inputs['Vector'])
    shade = M_('MULTIPLY', MR_(dome, 0.0, 1.0, 0.38, 1.0), MR_(bn.outputs['Fac'], 0.3, 0.7, 0.72, 1.18))
    cs = N_.new('ShaderNodeVectorMath'); cs.operation = 'SCALE'; L_.new(ramp.outputs['Color'], cs.inputs[0]); L_.new(shade, cs.inputs['Scale']); col = cs.outputs[0]
    # clearings on the lower slopes: grass and old fields, paler and yellower than the forest, with no crowns
    pzc = N_.new('ShaderNodeSeparateXYZ'); L_.new(pos, pzc.inputs[0])
    cn = N_.new('ShaderNodeTexNoise'); cn.inputs['Scale'].default_value = 0.0027; cn.inputs['Detail'].default_value = 5; cn.inputs['Roughness'].default_value = 0.6; L_.new(pos, cn.inputs['Vector'])
    clear = M_('MULTIPLY', MR_(cn.outputs['Fac'], 0.61, 0.645), MR_(pzc.outputs['Z'], 320.0, 140.0))
    gn = N_.new('ShaderNodeTexNoise'); gn.inputs['Scale'].default_value = 0.02; gn.inputs['Detail'].default_value = 3; L_.new(pos, gn.inputs['Vector'])
    gr = N_.new('ShaderNodeValToRGB'); gr.color_ramp.elements[0].color = (0.06, 0.088, 0.027, 1); gr.color_ramp.elements[1].color = (0.115, 0.125, 0.045, 1); L_.new(gn.outputs['Fac'], gr.inputs['Fac'])
    col = MIX_(clear, col, gr.outputs['Color'])
    slip = 0.0
    if land:
        la = N_.new('ShaderNodeAttribute'); la.attribute_name = 'land'; ls_ = N_.new('ShaderNodeSeparateColor'); L_.new(la.outputs['Color'], ls_.inputs[0])
        # the green follows the ground: dark and wet in the gullies, paler and yellower on the ribs and the crests, a little of each
        # crown's own colour, the gaps between the crowns dark
        fg_ = N_.new('ShaderNodeValToRGB'); q_ = fg_.color_ramp.elements; q_[0].position = 0.12; q_[0].color = (0.012, 0.030, 0.012, 1); q_[1].position = 0.92; q_[1].color = (0.120, 0.138, 0.036, 1); q2_ = q_.new(0.5); q2_.color = (0.036, 0.072, 0.020, 1)
        L_.new(M_('ADD', M_('MULTIPLY', ls_.outputs[0], 0.8), M_('MULTIPLY', cr.outputs['X'], 0.2)), fg_.inputs['Fac'])
        c5_ = N_.new('ShaderNodeVectorMath'); c5_.operation = 'SCALE'; L_.new(fg_.outputs['Color'], c5_.inputs[0]); L_.new(MR_(dome, 0.0, 1.0, 0.5, 1.12), c5_.inputs['Scale']); clear = la.outputs['Alpha']
        col = MIX_(clear, c5_.outputs[0], gr.outputs['Color']); slip = ls_.outputs[2]
    # rock: where the ground is steep, and on the highest crests of the ranges
    nz = N_.new('ShaderNodeSeparateXYZ'); L_.new(g.outputs['Normal'], nz.inputs[0])
    pz = N_.new('ShaderNodeSeparateXYZ'); L_.new(pos, pz.inputs[0])
    rock = MR_(nz.outputs['Z'], 0.8, 0.62)
    if crest: rock = M_('MAXIMUM', rock, MR_(pz.outputs['Z'], 1050.0, 1450.0))
    if land: rock = ls_.outputs[1]
    rn = N_.new('ShaderNodeTexNoise'); rn.inputs['Scale'].default_value = 0.05; rn.inputs['Detail'].default_value = 6; L_.new(pos, rn.inputs['Vector'])
    rr = N_.new('ShaderNodeValToRGB'); rr.color_ramp.elements[0].position = 0.3; rr.color_ramp.elements[0].color = (0.13, 0.115, 0.1, 1); rr.color_ramp.elements[1].position = 0.75; rr.color_ramp.elements[1].color = (0.34, 0.31, 0.27, 1)
    L_.new(rn.outputs['Fac'], rr.inputs['Fac'])
    col = MIX_(rock, col, rr.outputs['Color'])
    if land:
        # rock face: streaked down the fall, stained dark by water and green by what clings to it; a landslip is raw earth
        stv = N_.new('ShaderNodeVectorMath'); stv.operation = 'MULTIPLY'; stv.inputs[1].default_value = (0.03, 0.03, 0.005); L_.new(pos, stv.inputs[0])
        stn = N_.new('ShaderNodeTexNoise'); stn.inputs['Scale'].default_value = 1.0; stn.inputs['Detail'].default_value = 5; L_.new(stv.outputs[0], stn.inputs['Vector'])
        strk = N_.new('ShaderNodeValToRGB'); k_ = strk.color_ramp.elements; k_[0].position = 0.34; k_[0].color = (0.055, 0.062, 0.038, 1); k_[1].position = 0.68; k_[1].color = (0.36, 0.33, 0.28, 1); k2_ = k_.new(0.5); k2_.color = (0.19, 0.172, 0.142, 1); L_.new(stn.outputs['Fac'], strk.inputs['Fac'])
        col = MIX_(slip, MIX_(rock, col, strk.outputs['Color']), MIX_(stn.outputs['Fac'], (0.24, 0.155, 0.092, 1), (0.47, 0.37, 0.26, 1)))
    # the shore: pale sand and broken rock in the first metres above the water, dark where the sea wets it, and the white of the surf
    # running up it. (From the road, 3 to 10 km away and 12 m over the sea, white water lying flat is thinner than a hair; what the eye
    # sees there is the breakers and the spray standing at the foot of the land, some metres high, and not everywhere at once.)
    s1_ = N_.new('ShaderNodeTexNoise'); s1_.inputs['Scale'].default_value = 0.006; s1_.inputs['Detail'].default_value = 4; L_.new(pos, s1_.inputs['Vector'])
    s2_ = N_.new('ShaderNodeTexNoise'); s2_.inputs['Scale'].default_value = 0.05; s2_.inputs['Detail'].default_value = 3; L_.new(pos, s2_.inputs['Vector'])
    top_ = M_('MULTIPLY', MR_(s1_.outputs['Fac'], 0.36, 0.62, 0.7, 4.6), MR_(s2_.outputs['Fac'], 0.3, 0.68, 0.35, 1.3))
    sand = MR_(pz.outputs['Z'], 8.0, 4.5) if land else MR_(pz.outputs['Z'], 3.0, 0.9)
    dry_ = M_('MULTIPLY', sand, M_('SUBTRACT', 1.0, rock)) if land else sand
    col = MIX_(dry_, col, (0.50, 0.44, 0.345, 1))
    if land: col = MIX_(M_('MULTIPLY', M_('MULTIPLY', sand, rock), 0.65), col, (0.05, 0.047, 0.042, 1))
    col = MIX_(MR_(pz.outputs['Z'], 0.75, 0.1), col, (0.42, 0.42, 0.44, 1), 'MULTIPLY')
    surf_ = MR_(M_('SUBTRACT', pz.outputs['Z'], top_), 0.4, -0.5)
    if land: col = MIX_(surf_, col, (0.86, 0.88, 0.88, 1))
    L_.new(col, pb_.inputs['Base Color']); pb_.inputs['Roughness'].default_value = 1.0
    # (no mirror-like shine at all: the first round's islands, seen at a glancing angle over the water, mirrored the bright sky off
    #  every crown and came out pale grey with no green in them. A forest's leaves face every way; from afar it is a matt surface.)
    for nm_ in ('Specular IOR Level', 'Specular'):
        try: pb_.inputs[nm_].default_value = 0.0; break
        except Exception: pass
    bp = N_.new('ShaderNodeBump'); bp.inputs['Distance'].default_value = 3.0 if land else 4.5; L_.new(dome, bp.inputs['Height'])
    L_.new(M_('MULTIPLY', M_('MULTIPLY', M_('SUBTRACT', 1.0, rock), M_('SUBTRACT', 1.0, sand)), M_('SUBTRACT', 1.0, clear)), bp.inputs['Strength']); L_.new(bp.outputs['Normal'], pb_.inputs['Normal'])
mmat = bpy.data.materials.new('far_forest'); mmat.use_nodes = True; mnt = mmat.node_tree; mb = mnt.nodes['Principled BSDF']; MN = mnt.nodes; ML = mnt.links
try:
    if os.environ.get('FAR_CANOPY', '1') == '0': raise RuntimeError('FAR_CANOPY=0: the old plain forest')
    far_canopy(mnt, crest=FW_H is None, land=FW_H is not None)
except Exception:
    import traceback; traceback.print_exc()
    mb.inputs['Base Color'].default_value = (0.04, 0.07, 0.022, 1); mb.inputs['Roughness'].default_value = 0.9
# ---------------------------------------------------------------- the air (23 December, second attempt)
# One haze for the whole picture: air that lets 1/e of what is behind it through every FAR_AIR_M metres (10 km: a clear humid noon
# by the sea, visibility near 39 km). Up to AIR_TOP metres above the sea and AIR_R metres out it is a real slab of air in the scene
# (below): every sample of the road, the beach, the palms, the sea and the islands is seen through its own length of it, and the
# lowest degree of sky softens into it. Far land outside or above the slab adds, in its own material, the air along the part of
# the line of sight the slab does not cover. So nothing is hazed twice and the sky photograph (which has its own air) is left alone.
AIR_M = float(os.environ.get('FAR_AIR_M', '16000')); AIR_TOP = 70.0; AIR_R = 12000.0
AIR_K = float(os.environ.get('LOOK_AIR', '1') or 0)
AIR_ON = bool(DAY and not AREA_RUN and AIR_K > 0)
SKY_SOFT = None
try:
    # (a small, soft copy of the sky: the air's colour changes slowly round the horizon; the full picture's rays and cloud edges
    #  would draw themselves on the hills as upright streaks)
    soft = env.image.copy(); soft.name = 'sky_soft'; soft.scale(192, 96)
    soft.filepath_raw = os.path.join(ASSETS, 'sky_soft.hdr'); soft.file_format = 'HDR'; soft.save()      # (the renderer reads files, not a copy changed in memory)
    SKY_SOFT = bpy.data.images.load(os.path.join(ASSETS, 'sky_soft.hdr'))
except Exception:
    import traceback; traceback.print_exc()
def far_air(nt, surf):
    """mix a far surface toward the sky's own colour low on the horizon in its direction, by the air between it and the camera"""
    N_ = nt.nodes; L_ = nt.links
    def M_(op, a, b=None):
        n = N_.new('ShaderNodeMath'); n.operation = op
        for k_, v_ in ((0, a), (1, b)):
            if v_ is None: continue
            if isinstance(v_, (int, float)): n.inputs[k_].default_value = v_
            else: L_.new(v_, n.inputs[k_])
        return n.outputs[0]
    gpos = N_.new('ShaderNodeNewGeometry'); camv = tuple(S.get('far', S['cam'])['pos'])
    vv = N_.new('ShaderNodeVectorMath'); vv.operation = 'SUBTRACT'; L_.new(gpos.outputs['Position'], vv.inputs[0]); vv.inputs[1].default_value = camv
    vs_ = N_.new('ShaderNodeSeparateXYZ'); L_.new(vv.outputs['Vector'], vs_.inputs[0])
    flat = N_.new('ShaderNodeCombineXYZ'); L_.new(vs_.outputs['X'], flat.inputs['X']); L_.new(vs_.outputs['Y'], flat.inputs['Y'])
    fl_ = N_.new('ShaderNodeVectorMath'); fl_.operation = 'LENGTH'; L_.new(flat.outputs[0], fl_.inputs[0])
    up_ = M_('MULTIPLY', fl_.outputs['Value'], 0.05)                                   # 3 degrees up
    hd_ = N_.new('ShaderNodeCombineXYZ'); L_.new(vs_.outputs['X'], hd_.inputs['X']); L_.new(vs_.outputs['Y'], hd_.inputs['Y']); L_.new(up_, hd_.inputs['Z'])
    hmp = N_.new('ShaderNodeMapping'); hmp.inputs['Rotation'].default_value = tuple(mp.inputs['Rotation'].default_value); L_.new(hd_.outputs[0], hmp.inputs['Vector'])
    henv = N_.new('ShaderNodeTexEnvironment'); henv.image = SKY_SOFT; L_.new(hmp.outputs['Vector'], henv.inputs['Vector'])
    hcl = N_.new('ShaderNodeMix'); hcl.data_type = 'RGBA'; hcl.blend_type = 'DARKEN'; hcl.inputs[0].default_value = 1.0; L_.new(henv.outputs['Color'], hcl.inputs[6]); hcl.inputs[7].default_value = (1.6, 1.6, 1.6, 1)
    dd = N_.new('ShaderNodeVectorMath'); dd.operation = 'LENGTH'; L_.new(vv.outputs['Vector'], dd.inputs[0]); dist = dd.outputs['Value']
    if AIR_ON:
        # the length of the line of sight that lies in the slab: all of it for a point under the slab's top, else the part below the top
        t_ = M_('MINIMUM', M_('MAXIMUM', M_('DIVIDE', AIR_TOP - camv[2], M_('MAXIMUM', vs_.outputs['Z'], 0.001)), 0.0), 1.0)
        dist = M_('SUBTRACT', dist, M_('MINIMUM', M_('MULTIPLY', dist, t_), AIR_R))
    pz_ = N_.new('ShaderNodeSeparateXYZ'); L_.new(gpos.outputs['Position'], pz_.inputs[0])
    thin = M_('ADD', M_('MULTIPLY', M_('EXPONENT', M_('MULTIPLY', pz_.outputs['Z'], -1.0 / 500.0)), 0.5), 0.5)        # the haze thins with height: half of it left on the high crests
    fa = M_('SUBTRACT', 1.0, M_('EXPONENT', M_('MULTIPLY', M_('MULTIPLY', dist, thin), -1.0 / AIR_M)))
    # Clear air is blue before it is white: it scatters blue light sooner than red, so a hill at 8 km has gone blue while one at 25 km
    # is nearly the horizon's own colour. The light the air adds is (1 - e^-bx) for each colour, b a third less for red and two
    # fifths more for blue; divided by the green's (the mixing factor) it tints the haze strongly nearby and not at all far off.
    air_c = hcl.outputs[2]; blue_ = float(os.environ.get('FAR_BLUE', '1') or 0)
    if blue_ > 0:
        od_ = M_('MULTIPLY', M_('MULTIPLY', dist, thin), -1.0 / AIR_M); den_ = M_('MAXIMUM', fa, 0.0005); cc_ = N_.new('ShaderNodeCombineXYZ')
        for k_, b_ in enumerate((1.0 - 0.34 * blue_, 1.0, 1.0 + 0.42 * blue_)): L_.new(M_('MINIMUM', M_('DIVIDE', M_('SUBTRACT', 1.0, M_('EXPONENT', M_('MULTIPLY', od_, b_))), den_), b_ if b_ > 1 else 1.0), cc_.inputs[k_])
        ct_ = N_.new('ShaderNodeVectorMath'); ct_.operation = 'MULTIPLY'; L_.new(air_c, ct_.inputs[0]); L_.new(cc_.outputs[0], ct_.inputs[1]); air_c = ct_.outputs[0]
    hem = N_.new('ShaderNodeEmission'); L_.new(air_c, hem.inputs['Color']); hem.inputs['Strength'].default_value = float(bg.inputs['Strength'].default_value) * 0.8 * SKY_SEEN
    msx = N_.new('ShaderNodeMixShader'); L_.new(fa, msx.inputs[0]); L_.new(surf, msx.inputs[1]); L_.new(hem.outputs[0], msx.inputs[2])
    return msx.outputs[0]
try:
    if SKY_SOFT is None: raise RuntimeError('no soft sky')
    ML.new(far_air(mnt, mb.outputs[0]), MN['Material Output'].inputs['Surface'])
except Exception:
    import traceback; traceback.print_exc()
mme.materials.append(mmat)
# town lights strung along the far shore toward the sun
lm = bpy.data.materials.new('town_light'); lm.use_nodes = True; lnt = lm.node_tree; lnt.nodes.clear(); le = lnt.nodes.new('ShaderNodeEmission'); le.inputs['Color'].default_value = (1.0, 0.7, 0.35, 1); le.inputs['Strength'].default_value = 40.0
lo = lnt.nodes.new('ShaderNodeOutputMaterial'); lnt.links.new(le.outputs[0], lo.inputs['Surface'])
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.6); lamp_proto = bpy.context.active_object; lamp_proto.data.materials.append(lm); lamp_proto.visible_shadow = False
lp = []
sun_az = math.atan2(sun_dir.x, sun_dir.y)
for k in range(700):
    a = sun_az + math.radians(-28 + rr_.random() * 40); r = 3700 + rr_.random() * 2200
    x = cx + math.sin(a) * r; y = cy + math.cos(a) * r; lp.append((x, y, 8 + rr_.random() ** 2 * 140, 0.0, 0.6 + rr_.random() * 0.8))
lc = bpy.data.collections.new('town_lights_proto'); lc.objects.link(lamp_proto)
for c_ in list(lamp_proto.users_collection):
    if c_ is not lc: c_.objects.unlink(lamp_proto)
if os.environ.get('FAR_TOWN') == '1': scatter_points('town_lights', lc, lp)      # off: with the sun still up, lamps over the far water read as glitter, not as a town
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = float(os.environ.get('LOOK_SUN', '9.0')) if DAY else 5.0; sun.angle = math.radians(0.6); sun.color = (1.0, 0.96, 0.9) if DAY else (1.0, 0.55, 0.28)
so = bpy.data.objects.new('sun', sun); scn.collection.objects.link(so)
so.rotation_euler = (-sun_dir).to_track_quat('-Z', 'Y').to_euler()
T['sun_px'] = [bu, bv, W, H]
mark('sky')

# ---------------------------------------------------------------- the slab of air (LOOK_AIR: how thick against the usual, 0 leaves it out)
# This morning's box of scattering air cut the ground's light to a third at any density. The cause: it was hidden from shadow rays,
# and Cycles carries "this ray is inside that volume" along a path; a shadow ray that never meets the box's wall never leaves it,
# so the way to the sun ran through air without end. This slab is seen by every kind of ray, so every ray leaves it properly. It is
# 76 m thick: light from the sun and the sky crosses about a hundred metres of it (under 1% lost), while the camera looks along it
# for kilometres. It takes light out (absorption) and gives the horizon sky's light back in (emission) by the same measure: exactly
# the air's veil, with no scattering to trace and no noise.
try:
    if AIR_ON:
        import numpy as _npa
        _beta = AIR_K / AIR_M; _nsec = max(1, int(os.environ.get('AIR_SECTORS', '24'))); _z0 = -6.0; _z1 = AIR_TOP
        _cols = [(0.72, 0.8, 0.9)] * _nsec
        try:
            # the air's own light, by the way one looks: the sky photograph from the horizon to 4 degrees up, in each of 24 directions
            # (toward the sun the haze is bright and warm, away from it grey-blue: the eye sees that at once when it is missing)
            _sp = _npa.empty(192 * 96 * 4, _npa.float32); SKY_SOFT.pixels.foreach_get(_sp); _sp = _npa.minimum(_sp.reshape(96, 192, 4)[48:50, :, :3].mean(0), 1.6)
            _th = float(mp.inputs['Rotation'].default_value[2]); _cc = []
            for _k in range(_nsec):
                _acc = _npa.zeros(3, _npa.float32)
                for _q in range(8):
                    _phi = (_k + (_q + 0.5) / 8.0) * 2 * math.pi / _nsec; _u = (0.5 - (_phi + _th) / (2 * math.pi)) % 1.0; _acc += _sp[int(_u * 192) % 192]
                _cc.append(_acc / 8.0)
            _cc = _npa.array(_cc); _cc = 0.25 * _npa.roll(_cc, 1, 0) + 0.5 * _cc + 0.25 * _npa.roll(_cc, -1, 0)
            _cols = [tuple(float(v) for v in c_) for c_ in _cc]
        except Exception:
            import traceback; traceback.print_exc()
        def _air_piece(verts, faces, col):
            me_ = bpy.data.meshes.new('air'); me_.from_pydata(verts, [], faces); me_.update()
            ob_ = bpy.data.objects.new('air', me_); scn.collection.objects.link(ob_)
            am_ = bpy.data.materials.new('air'); am_.use_nodes = True; an_ = am_.node_tree; an_.nodes.clear()
            ao_ = an_.nodes.new('ShaderNodeOutputMaterial')
            aa_ = an_.nodes.new('ShaderNodeVolumeAbsorption'); aa_.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1); aa_.inputs['Density'].default_value = _beta
            ae_ = an_.nodes.new('ShaderNodeEmission'); ae_.inputs['Color'].default_value = (col[0], col[1], col[2], 1); ae_.inputs['Strength'].default_value = _beta * float(bg.inputs['Strength'].default_value) * 0.9 * SKY_SEEN
            as_ = an_.nodes.new('ShaderNodeAddShader'); an_.links.new(aa_.outputs[0], as_.inputs[0]); an_.links.new(ae_.outputs[0], as_.inputs[1])
            an_.links.new(as_.outputs[0], ao_.inputs['Volume']); me_.materials.append(am_); return ob_
        def _prism(ring):
            """a closed solid over a flat outline (counter-clockwise), from _z0 up to _z1"""
            n_ = len(ring); vs_ = [(x_, y_, _z0) for x_, y_ in ring] + [(x_, y_, _z1) for x_, y_ in ring]
            fs_ = [tuple(range(n_ - 1, -1, -1)), tuple(range(n_, 2 * n_))] + [(k_, (k_ + 1) % n_, (k_ + 1) % n_ + n_, k_ + n_) for k_ in range(n_)]
            return vs_, fs_
        _one = False
        if os.environ.get('AIR_ONE', '1') != '0':
            # (23 December, for the film: the 24 wedges met at the point the camera started from, and ten metres on they showed as grey
            #  curtains.) One slab, its light by the direction of the ray itself, so it holds wherever the camera goes.
            try:
                _row = _sp.copy()
                for _r in range(3): _row = sum(_npa.roll(_row, _d, 0) for _d in range(-8, 9)) / 17.0
                _im = _npa.ones((96, 192, 4), _npa.float32); _im[:, :, :3] = _row[None]
                _ai = bpy.data.images.new('air_light', 192, 96, float_buffer=True); _ai.pixels.foreach_set(_im.ravel())
                _ai.filepath_raw = os.path.join(ASSETS, 'air_light.hdr'); _ai.file_format = 'HDR'; _ai.save(); _ai = bpy.data.images.load(os.path.join(ASSETS, 'air_light.hdr'))
                _v, _f = _prism([(cx + math.cos(k_ * 2 * math.pi / 128) * AIR_R, cy + math.sin(k_ * 2 * math.pi / 128) * AIR_R) for k_ in range(128)])
                _ob = _air_piece(_v, _f, (0.72, 0.8, 0.9)); _am = _ob.data.materials[0]; _an = _am.node_tree
                _em = next(n_ for n_ in _an.nodes if n_.type == 'EMISSION')
                _ge = _an.nodes.new('ShaderNodeNewGeometry'); _ng = _an.nodes.new('ShaderNodeVectorMath'); _ng.operation = 'SCALE'; _ng.inputs['Scale'].default_value = -1.0
                _an.links.new(_ge.outputs['Incoming'], _ng.inputs[0])
                _fl = _an.nodes.new('ShaderNodeVectorMath'); _fl.operation = 'MULTIPLY'; _fl.inputs[1].default_value = (1.0, 1.0, 0.0); _an.links.new(_ng.outputs[0], _fl.inputs[0])
                _mpa = _an.nodes.new('ShaderNodeMapping'); _mpa.inputs['Rotation'].default_value = tuple(mp.inputs['Rotation'].default_value); _an.links.new(_fl.outputs[0], _mpa.inputs['Vector'])
                _et = _an.nodes.new('ShaderNodeTexEnvironment'); _et.image = _ai; _an.links.new(_mpa.outputs[0], _et.inputs['Vector']); _an.links.new(_et.outputs['Color'], _em.inputs['Color'])
                _am.cycles.homogeneous_volume = True          # one value along the whole ray (the colour depends on its direction only): no marching
                _one = True; print('AIR one slab, its light by the way the ray goes', flush=True)
            except Exception:
                import traceback; traceback.print_exc()
        if _one: pass
        elif _nsec == 1:
            _v, _f = _prism([(cx + math.cos(k_ * 2 * math.pi / 128) * AIR_R, cy + math.sin(k_ * 2 * math.pi / 128) * AIR_R) for k_ in range(128)]); _air_piece(_v, _f, _cols[0])
        else:
            # the camera stands in a small round piece of its own (so it is never on the edge between two); round it the sectors, each a
            # finger's width clear of its neighbours (two volumes sharing a wall would have to be left and entered at the same instant)
            _rin = 80.0; _gap = 0.02; _mean = tuple(float(v) for v in _npa.array(_cols).mean(0))
            _v, _f = _prism([(cx + math.cos(k_ * 2 * math.pi / 48) * _rin, cy + math.sin(k_ * 2 * math.pi / 48) * _rin) for k_ in range(48)]); _air_piece(_v, _f, _mean)
            for _k in range(_nsec):
                _a0 = _k * 2 * math.pi / _nsec; _a1 = (_k + 1) * 2 * math.pi / _nsec; _ri = _rin + 0.05; _ring = []
                _ring.append((cx + math.cos(_a0 + _gap / _ri) * _ri, cy + math.sin(_a0 + _gap / _ri) * _ri))
                for _q in range(5): _aa_ = _a0 + _gap / AIR_R + (_a1 - _a0 - 2 * _gap / AIR_R) * _q / 4.0; _ring.append((cx + math.cos(_aa_) * AIR_R, cy + math.sin(_aa_) * AIR_R))
                _ring.append((cx + math.cos(_a1 - _gap / _ri) * _ri, cy + math.sin(_a1 - _gap / _ri) * _ri))
                _v, _f = _prism(_ring); _air_piece(_v, _f, _cols[_k])
        print('AIR slab: 1/e every', round(1.0 / _beta), 'm; top', AIR_TOP, 'm, out to', AIR_R, 'm;', _nsec, 'directions, light from', [round(v, 2) for v in min(_cols, key=sum)], 'to', [round(v, 2) for v in max(_cols, key=sum)], flush=True)
    else:
        print('AIR slab off', flush=True)
except Exception:
    import traceback; traceback.print_exc()
