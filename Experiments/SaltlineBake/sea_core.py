"""The sea of the SALTLINE frames, as numbers (numpy only, no Blender: p57_shallows.py builds the scene from it, and it can be drawn
and judged on any machine first). Everything is a function of the place in the world and the time, so sections join.

- Offshore: a real sea is a sum of waves of all lengths and directions, not a pattern. Three periodic squares of sea are made from
  a wave spectrum (a low swell, a wind sea, the ripples on it) and laid over each other turned against one another.
- Near the land the waves feel the bottom: they turn to follow the shore, close up, rise, and break. Each crest is a wave of its
  own: its height, where it breaks and how far it has broken change along it, so it peels. Its lip is thrown forward over the face.
- After it broke, white water runs in as a rough bore, leaves lace behind it, and washes up the sand in lobes.
- Rocks standing in the surf throw it up as drops."""
import math
import numpy as np

TW = 5.0                      # seconds between two waves at the shore (the wash, the bursts and the still frames keep this clock)
F4 = np.float32


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0); return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ squares of open sea
class Tile:
    """L metres square, n x n values; waves between lmin and lmax metres; hs: the height of its larger waves; turned by th on the map."""
    def __init__(s, L, n, lmin, lmax, hs, lpeak, wdir, spread, seed, th, depth=20.0):
        s.L, s.n, s.th = L, n, th; rs = np.random.RandomState(seed)
        k1 = 2 * np.pi * np.fft.fftfreq(n, L / n); kx, ky = np.meshgrid(k1, k1); k = np.hypot(kx, ky); k[0, 0] = 1e-9
        kp = 2 * np.pi / lpeak; lam = 2 * np.pi / k
        E = k ** -4.0 * np.exp(-1.25 * (kp / k) ** 2) * (3.0 ** np.exp(-((np.sqrt(k / kp) - 1) ** 2) / (2 * 0.08 ** 2)))          # a wind sea's spectrum (JONSWAP) over wavenumbers
        a = np.arctan2(ky, kx) - (wdir - th); q = np.cos(a / 2) ** 2
        p = spread / (1.0 + 0.55 * np.log2(np.maximum(k / kp, 1.0)) ** 1.3)                                                       # the short waves run every way, the long ones together
        E *= q ** np.maximum(p, 0.6)
        E *= ss(lmin * 0.85, lmin * 1.15, lam) * (1 - ss(lmax * 0.85, lmax * 1.15, lam)); E[0, 0] = 0
        s.h0 = np.sqrt(E) * (rs.normal(size=(n, n)) + 1j * rs.normal(size=(n, n)))
        s.w = np.sqrt(9.81 * k * np.tanh(k * depth)); s.kx, s.ky, s.k = kx, ky, k
        s.h0 *= hs / 4.0 / max(np.fft.ifft2(s.h0).real.std(), 1e-12)
        s.at(0.0)

    def at(s, t):
        H = s.h0 * np.exp(-1j * s.w * t); s.H = H
        s.z = np.fft.ifft2(H).real.astype(F4)
        s.sx = np.fft.ifft2(1j * s.kx * H).real.astype(F4); s.sy = np.fft.ifft2(1j * s.ky * H).real.astype(F4)
        s.dx = np.fft.ifft2(1j * s.kx / s.k * H).real.astype(F4); s.dy = np.fft.ifft2(1j * s.ky / s.k * H).real.astype(F4)         # crests sharpen, troughs flatten
        s.var = float((s.sx ** 2 + s.sy ** 2).mean()); return s

    def uv(s, x, y):
        c, i = math.cos(s.th), math.sin(s.th); return (x * c + y * i), (-x * i + y * c)

    def pick(s, names, x, y):
        u, v = s.uv(x, y); u = np.mod(u / s.L, 1.0) * s.n; v = np.mod(v / s.L, 1.0) * s.n
        i = np.floor(u).astype(np.int32); j = np.floor(v).astype(np.int32); fu = (u - i).astype(F4); fv = (v - j).astype(F4)
        i %= s.n; j %= s.n; i1 = (i + 1) % s.n; j1 = (j + 1) % s.n
        w = ((1 - fu) * (1 - fv), fu * (1 - fv), (1 - fu) * fv, fu * fv)
        return [w[0] * A[j, i] + w[1] * A[j, i1] + w[2] * A[j1, i] + w[3] * A[j1, i1] for A in (getattr(s, m) for m in names)]

    def world(s, a, b):
        c, i = math.cos(s.th), math.sin(s.th); return a * c - b * i, a * i + b * c


def open_sea():
    """the swell (long), the wind sea (3 to 14 m), the ripples (13 cm to 3 m)"""
    return (Tile(613.0, 512, 13.0, 150.0, 0.62, 46.0, 0.28, 14.0, 11, 0.0), Tile(151.0, 512, 2.6, 13.0, 0.40, 9.0, -0.10, 5.0, 12, 0.52),
            Tile(23.0, 512, 0.12, 2.6, 0.10, 2.4, 0.05, 2.2, 13, 1.87))


# ------------------------------------------------------------------ pictures the material reads
def _cells(n, cells, seed):
    """distance to the walls between scattered cells, periodic; and to the nearest wall in cells"""
    rs = np.random.RandomState(seed); P = rs.rand(cells, cells, 2)
    def at(u, v):
        gu = u * cells; gv = v * cells; iu = np.floor(gu).astype(np.int32); iv = np.floor(gv).astype(np.int32)
        d1 = np.full(u.shape, 9.0, F4); px = np.zeros(u.shape, F4); py = np.zeros(u.shape, F4); all_ = []
        for dj in (-1, 0, 1):
            for di in (-1, 0, 1):
                q = P[(iv + dj) % cells, (iu + di) % cells]; ax = (iu + di + q[..., 0] - gu).astype(F4); ay = (iv + dj + q[..., 1] - gv).astype(F4)
                all_.append((ax, ay)); d = ax * ax + ay * ay; m = d < d1; d1 = np.where(m, d, d1); px = np.where(m, ax, px); py = np.where(m, ay, py)
        e = np.full(u.shape, 9.0, F4)
        for ax, ay in all_:
            bx, by = ax - px, ay - py; l = np.sqrt(bx * bx + by * by); m = l > 1e-5
            e = np.where(m, np.minimum(e, (0.5 * (ax + px) * bx + 0.5 * (ay + py) * by) / np.maximum(l, 1e-6)), e)
        return e
    return at


def _pnoise(n, f, seed, octs=4, p=0.5):
    """periodic smooth noise, n x n, about -1..1, first octave f waves a side"""
    rs = np.random.RandomState(seed); k = np.fft.fftfreq(n, 1.0 / n); kx, ky = np.meshgrid(k, k); r = np.hypot(kx, ky); out = 0; a = 1.0
    for o in range(octs):
        c = f * 2 ** o; w = np.exp(-((r - c) / (0.45 * c)) ** 2) * (r > 0); z = np.fft.ifft2(np.fft.fft2(rs.normal(size=(n, n))) * w).real
        out = out + a * z / z.std(); a *= p
    return (out / np.std(out)).astype(F4) * 0.5


def foam_picture(n=2048):
    """16 m of old foam: a net of walls round clear water, the walls full of smaller holes. The value is the share of the water that is
    white when this point turns white (0 the last to go, 1 the first), so an amount of foam A covers just A of the surface."""
    g = np.arange(n) / n; u, v = np.meshgrid(g, g); u = u.astype(F4); v = v.astype(F4)
    w1, w2 = _pnoise(n, 7, 1), _pnoise(n, 7, 2); w3, w4 = _pnoise(n, 40, 3, 3), _pnoise(n, 40, 4, 3)
    uu = np.mod(u + 0.016 * w1 + 0.0022 * w3, 1.0); vv = np.mod(v + 0.016 * w2 + 0.0022 * w4, 1.0)
    e1 = _cells(n, 13, 5)(uu, vv); e2 = _cells(n, 37, 6)(uu, vv); e3 = _cells(n, 110, 7)(uu, vv)
    big = _pnoise(n, 5, 8, 5, 0.6)
    q = np.minimum(e1 * 1.0, 0.10 + 0.55 * e2 + 0.22 * e1) + 0.10 * e3 + 0.05 * _pnoise(n, 160, 9, 3) - 0.055 * big
    r = np.empty(n * n, F4); r[np.argsort(q, axis=None)] = np.linspace(0, 1, n * n, dtype=F4)
    grain = _pnoise(n, 90, 10, 4, 0.7)
    return r.reshape(n, n), grain


def caustic_picture(n=768, L=9.0, depth=1.5, t=0.0):
    """the net of light the waves' curved tops throw on the sand: rays of the sun followed down through the ripples"""
    T = Tile(L, n, 0.35, 3.2, 0.085, 1.5, 0.0, 1.2, 21, 0.0).at(t); r = 0.25 * depth; m = 3
    out = np.zeros(n * n, np.float64); base = np.arange(n) * L / n
    rs = np.random.RandomState(3)
    for k in range(m * m):
        ox, oy = ((k % m) + rs.rand()) / m, ((k // m) + rs.rand()) / m; X, Y = np.meshgrid(base + ox * L / n, base + oy * L / n); sx, sy = T.pick(('sx', 'sy'), X, Y)
        gx = np.mod((X - sx * r * 1.0) / L, 1) * n; gy = np.mod((Y - sy * r * 1.0) / L, 1) * n; i = np.floor(gx).astype(int) % n; j = np.floor(gy).astype(int) % n; fx = gx - np.floor(gx); fy = gy - np.floor(gy)
        for dj, wj in ((0, 1 - fy), (1, fy)):
            for di, wi in ((0, 1 - fx), (1, fx)): out += np.bincount((((j + dj) % n) * n + (i + di) % n).ravel(), (wi * wj).ravel(), n * n)
    return (out / out.mean()).reshape(n, n).astype(F4)


# ------------------------------------------------------------------ the shore
def wander(seed, scale, x, y):
    """a smooth wandering value in about -1..1 over the map (a handful of long waves in turned directions)"""
    rs = np.random.RandomState(seed); out = 0.0
    for q in range(6):
        th = rs.uniform(0, 6.2832); f = scale * (0.7 + 0.5 * q) * rs.uniform(0.8, 1.25)
        out = out + np.sin((x * math.cos(th) + y * math.sin(th)) * f + rs.uniform(0, 6.2832)) / (1.0 + 0.35 * q)
    return out / 2.6


def per_wave(n, y, seed, scale):
    """a value in about -1..1 that belongs to wave number n and changes along it"""
    out = 0.0
    for q in range(4):
        h = np.sin(n * (12.9898 + 7.1 * q) + seed * 3.7 + q * 1.3) * 43758.5453; ph = (h - np.floor(h)) * 6.2832
        out = out + np.sin(y * scale * (0.6 + 0.65 * q) + ph) / (1.0 + 0.45 * q)
    return out / 1.9


class Shore:
    """H: the ground's height on a lattice of 1 m that begins at x0, y0; land: what stands above the water (scans of the coast too)"""
    def __init__(s, H, land, x0, y0, tiles):
        s.H, s.land, s.x0, s.y0 = H.astype(F4), land, x0, y0; s.ny, s.nx = H.shape; s.A, s.B, s.C = tiles
        s.d = s._dist(land, 120); s.din = s._dist(~land, 20)
        sd = s._blur(np.where(land, -s.din, s.d), 3); s.sd = sd
        wide = s._blur(np.clip(sd, 0, 120), 9)                       # the waves do not see every stone: their lines follow the shore's large shape
        s.ds = wide * ss(0, 14, wide) + np.maximum(sd, 0) * (1 - ss(0, 14, wide))
        gy, gx = np.gradient(s._blur(sd, 5)); l = np.maximum(np.hypot(gx, gy), 1e-3); s.gx = (gx / l).astype(F4); s.gy = (gy / l).astype(F4)
        s.rocks = []

    @staticmethod
    def _dist(mask, far):
        ny, nx = mask.shape; idx = np.broadcast_to(np.arange(nx)[None, :], (ny, nx))
        lf = np.maximum.accumulate(np.where(mask, idx, -10 ** 6), axis=1); rt = np.minimum.accumulate(np.where(mask, idx, 10 ** 6)[:, ::-1], axis=1)[:, ::-1]
        g = np.minimum(idx - lf, rt - idx).clip(0, 400).astype(F4); g2 = g * g; d2 = g2.copy()
        for dy in range(1, far + 1):
            if dy >= ny: break
            d2[dy:] = np.minimum(d2[dy:], g2[:-dy] + dy * dy); d2[:-dy] = np.minimum(d2[:-dy], g2[dy:] + dy * dy)
        return np.sqrt(d2).clip(0, far)

    @staticmethod
    def _blur(a, r):
        for ax in (0, 1):
            for _ in range(2):
                p = np.pad(a, [(r, r) if k == ax else (0, 0) for k in (0, 1)], mode='edge'); c = np.cumsum(p, axis=ax, dtype=np.float64)
                c = np.concatenate([np.zeros_like(np.take(c, [0], ax)), c], ax); n = a.shape[ax]; w = 2 * r + 1
                a = ((np.take(c, np.arange(w, w + n), ax) - np.take(c, np.arange(0, n), ax)) / w).astype(F4)
        return a

    def pick(s, A, x, y):
        u = np.clip(x - s.x0, 0, s.nx - 1.001); v = np.clip(y - s.y0, 0, s.ny - 1.001); i = u.astype(np.int32); j = v.astype(np.int32); f = (u - i).astype(F4); g = (v - j).astype(F4)
        return (A[j, i] * (1 - f) + A[j, i + 1] * f) * (1 - g) + (A[j + 1, i] * (1 - f) + A[j + 1, i + 1] * f) * g

    def ground(s, x, y):
        """the ground exactly as its triangles lie (each square is cut from its low corner to its high one)"""
        u = np.clip(x - s.x0, 0, s.nx - 1.001); v = np.clip(y - s.y0, 0, s.ny - 1.001); i = u.astype(np.int32); j = v.astype(np.int32); f = (u - i).astype(F4); g = (v - j).astype(F4)
        a, b, c, d = s.H[j, i], s.H[j, i + 1], s.H[j + 1, i], s.H[j + 1, i + 1]
        return np.where(f >= g, a + (b - a) * f + (d - b) * g, a + (c - a) * g + (d - c) * f)

    # ---- the waves near the land: which one a place belongs to, and how far it is from its crest
    @staticmethod
    def _G(d): return np.log(1.0 + 0.17 * d / 9.5) / 0.17
    @staticmethod
    def _len(d): return 9.5 + 0.17 * d

    def phase(s, d, x, y, t):
        w = 0.24 * wander(11, 0.030, x, y) + 0.09 * wander(61, 0.11, x, y) + 0.022 * wander(71, 0.42, x, y)
        return s._G(d) + w * ss(0.0, 9.0, d) + 0.0052 * (y - 4000.0) + t / TW

    def reach(s, n, y):
        """how high up the sand wave n runs (metres above the still sea) at y along the shore"""
        lobe = np.abs(np.sin(y * 0.155 + 1.7 * per_wave(n, y, 5, 0.05) + n * 1.1)) ** 0.8
        return 0.19 + 0.17 * lobe + 0.09 * per_wave(n, y, 6, 0.09) + 0.018 * np.sin(y * 1.9 + n * 2.0 + 1.5 * np.sin(y * 0.7)) + 0.010 * np.sin(y * 4.7 + n)

    def wash(s, x, y, t):
        """the level the wash has reached at this moment, and how long ago its front passed the still waterline (0..1 of a wave)"""
        ph = s.phase(np.zeros_like(x), x, y, t) - 0.15; n = np.floor(ph); tau = ph - n
        up = np.where(tau < 0.36, np.sin(tau / 0.36 * 1.5708), np.cos((tau - 0.36) / 0.64 * 1.5708) ** 1.3)
        r = s.reach(n, y); return 0.03 + r * up, tau, n, r

    def surf(s, x, y, t, fine=True):
        """the sea at the places x, y (one-dimensional arrays): where each point goes (three coordinates), its foam (0..1), how much
        light comes through it (thin crests), and whether white water stands there"""
        x = x.astype(np.float64); y = y.astype(np.float64); d = s.pick(s.ds, x, y); sd = s.pick(s.sd, x, y); gx = s.pick(s.gx, x, y); gy = s.pick(s.gy, x, y); H = s.ground(x, y)
        ph = s.phase(d, x, y, t); n = np.round(ph); L = s._len(d); u = (ph - n) * L                                       # u metres behind the crest (seaward); minus: in front of it
        n1 = per_wave(n, y, 1, 0.045); n2 = per_wave(n, y, 2, 0.10); n3 = per_wave(n, y, 3, 0.021)
        # where this wave begins to break, metres off the land; large waves break further out; some stretches stay green to the shore
        sb = 24.0 + 6.5 * n1 + 3.0 * n2 + 5.0 * n3; dc = d - u * 0.9; q = sb - dc                                        # q: metres run since it broke
        size = np.clip(0.82 + 0.42 * n3 + 0.26 * n1, 0.28, 1.45)
        grow = 0.24 + 0.76 * np.exp(-(np.minimum(q, 0) / 11.0) ** 2); fall = np.where(q > 0, 0.42 + 0.58 * np.exp(-np.maximum(q - 1.5, 0) / 5.0), 1.0)
        shoal = ss(-0.5, 9.0, dc) * 0.78 + 0.22 * ss(-1.5, 2.0, dc)
        a = 0.98 * size * grow * fall * shoal * (1.0 - ss(58.0, 92.0, d))
        plunge = np.exp(-((q - 1.6) / 2.1) ** 2) * ss(0.45, 0.85, size)                                                  # the few strides over which the lip is thrown
        broke = ss(1.0, 4.2, q) * ss(0.32, 0.62, size)
        steep = np.exp(-(np.minimum(q - 1.0, 0) / 7.0) ** 2) * (1 - 0.45 * broke)
        wb = 0.19 * L * (1.0 - 0.35 * steep); wf = 0.15 * L * (1.0 - 0.70 * steep)
        e = np.where(u >= 0, u / wb, u / wf); c = 1.0 / np.cosh(np.clip(e, -8, 8)) ** 2
        c = np.where(u >= 0, 0.75 * c + 0.25 * np.exp(-u / (0.26 * L)), c)
        z = a * (c - 0.16)
        # the lip: the higher a part of the wave stands the further it is thrown toward the land, and its tip falls in an arc
        hi = ss(0.40, 1.0, c); thr = 1.25 * a * plunge * hi ** 2.0 * (1.0 + 0.10 * np.sin(y * 3.1 + x * 0.6) + 0.07 * np.sin(y * 7.3))
        front = np.where(u < 0, ss(0.62, 1.0, c), np.exp(-(u / (0.10 * L)) ** 2)); drop = 0.80 * a * plunge * ss(0.2, 2.6, q) * front ** 3
        lean = 0.35 * a * steep * c ** 2
        X = x - gx * (thr + lean); Y = y - gy * (thr + lean); z = z - drop
        # ---- the open sea's waves come in under these, smaller the nearer the land
        off = ss(26.0, 78.0, d); cal = 0.30 + 0.70 * off; lag = ss(0.5, 7.0, d)
        az, adx, ady = s.A.pick(('z', 'dx', 'dy'), x, y); bz, bdx, bdy = s.B.pick(('z', 'dx', 'dy'), x, y)
        adx, ady = s.A.world(adx, ady); bdx, bdy = s.B.world(bdx, bdy)
        z = z + az * off + bz * cal * lag; k = 0.9
        X = X + k * (adx * off + bdx * cal * lag); Y = Y + k * (ady * off + bdy * cal * lag)
        # ---- white water (0 none, 1 solid)
        rough = 0.5 * wander(51, 1.1, x, y + 2.0 * t) + 0.5 * wander(52, 2.6, x + 1.5 * t, y); r2 = wander(53, 5.5, x, y - t)
        ub = np.maximum(u, 0); near_front = 1 - ss(0.25, 0.9, -u / np.maximum(1.1 * wf, 0.3))
        roller = broke * np.exp(-(ub / (1.15 + 0.5 * n2)) ** 2) * near_front * ss(-1.0, 1.5, dc)                          # the tumbling front
        trail = broke * np.where(u >= 0, np.exp(-ub / (0.24 * L)), 0) * ss(-2, 2, dc)                                     # the sheet it leaves, tearing to lace
        lipf = plunge * ss(0.90, 1.0, c) * ss(-0.4, 0.9, q)
        torn = 0.5 + 0.5 * np.clip(wander(23, 0.10, x, y) + 0.7 * wander(29, 0.31, x, y), -1, 1)
        band = ss(1.5, 5.0, d) * (1 - ss(17.0, 27.0, d + 4 * n1))                                                        # water the last waves broke over keeps old lace
        F = 1.10 * roller + 0.62 * trail * (0.45 + 0.75 * torn) + 0.95 * lipf + 0.24 * band * ss(0.25, 0.85, torn) + 0.10 * band
        F += 0.16 * ss(0.62, 0.98, 0.5 + 0.5 * np.sin(0.42 * d + 3.0 * wander(11, 0.05, x, y) + 2.2 * wander(61, 0.17, x, y))) * np.exp(-((d - 33.0) / 11.0) ** 2) * ss(0.35, 0.8, torn)      # streaks drawn out past the surf
        z = z + 0.36 * a * roller * (0.55 + 0.75 * rough + 0.35 * r2) + 0.06 * trail * (rough + 0.6 * r2)
        X = X - gx * 0.30 * a * roller * (0.4 + rough); Y = Y - gy * 0.30 * a * roller * (0.4 + rough)
        # ---- the wash on the sand
        lev, tau, nw, rw = s.wash(x, y, t); H0 = np.where(sd < 9, H, -9.0)
        film = np.clip((lev - H0) * 0.30, -0.05, 0.05) + 0.004 * rough * (lev > H0)
        zw = H0 + np.where(lev > H0, np.maximum(film, 0.004), -0.03)
        nearw = 1 - ss(0.0, 5.0, sd); z = z + 0.0 * nearw
        zs = np.where(H0 > -0.25, np.maximum(z * ss(-0.5, 3.0, sd) + 0.03 * (1 - ss(-0.5, 3.0, sd)), zw), z); z = np.where(sd < 7.0, zs, z)
        z = np.where((H0 > 0.0) & (z > H0 + 0.07) & (sd < 1.0), H0 + 0.07, z)
        dl = lev - H0; onsand = (H0 > -0.10) & (dl > -0.02)
        edge = np.exp(-(np.maximum(dl, 0) / 0.030) ** 2) * (dl > -0.02) * np.where(tau < 0.42, 1.0, 0.55); fresh = np.where(tau < 0.36, 1.0, np.exp(-(tau - 0.36) / 0.28))
        FW = np.clip(0.95 * edge + 0.60 * fresh * np.exp(-np.maximum(dl, 0) / 0.16) * (0.35 + 0.8 * torn) + 0.13, 0, 1)
        w = ss(2.2, -0.6, sd) if False else 1 - ss(-0.6, 2.2, sd)
        F = np.where(onsand | (sd < 2.2), np.maximum(F * (1 - w), FW * w * (H0 > -0.45) + F * (1 - w)), F)
        shb = np.exp(-((sd - 0.8) / (1.1 + 0.8 * torn)) ** 2) * (0.35 + 0.5 * torn) * np.where(tau < 0.5, 1.0, 0.65); F = np.maximum(F, shb * (H0 > -0.8))
        # ---- rocks standing in it: a collar of white, thicker where the sea meets them, and a wake to landward
        for rx, ry, rr, k_ in s.rocks:
            m = np.nonzero((np.abs(x - rx) < rr * 5 + 3) & (np.abs(y - ry) < rr * 5 + 3))[0]
            if not len(m): continue
            ax, ay = x[m] - rx, y[m] - ry; r_ = np.hypot(ax, ay); sea = (ax * gx[m] + ay * gy[m]) / np.maximum(r_, 0.1); e_ = np.maximum(r_ - rr, 0)
            br = burst_clock(s, rx, ry, t)[0]; surge = 0.55 + 0.6 * np.exp(-br / 1.3)
            F[m] = np.maximum(F[m], np.clip(surge * np.exp(-e_ / (0.55 + 0.5 * rr * (1 - sea))) * (0.55 + 0.5 * torn[m]), 0, 1))
            z[m] += 0.22 * np.exp(-br / 0.9) * np.exp(-(e_ / 0.7) ** 2) * (0.6 + 0.4 * sea)
        thin = np.clip(ss(0.30, 0.95, c) * steep * (u < 0.35 * wb) * ss(0.35, 0.9, a), 0, 1) * (1 - np.clip(broke, 0, 1) * 0.6)
        return X, Y, z, np.clip(F, 0, 1).astype(F4), thin.astype(F4), np.clip(roller, 0, 1).astype(F4)

    def depth(s, x, y):
        """metres of water: a lagoon over pale sand, a bar, then the bottom falls away"""
        sd = np.maximum(s.pick(s.sd, x, y), 0); d = s.pick(s.ds, x, y); dw = d + 4.0 * wander(37, 0.021, x, y) * ss(8, 20, d)
        p = np.interp(dw, [0, 3, 8, 17, 26, 33, 42, 56, 74, 90, 105], [0.0, 0.30, 0.75, 1.25, 0.95, 1.7, 3.0, 5.6, 10.0, 17.0, 30.0]) * (1.0 + 0.20 * wander(23, 0.09, x, y))
        return np.clip(np.where(sd < 4, np.minimum(p, 0.02 + 0.11 * sd), p), 0.0, 30.0).astype(F4)

    def lips(s, x, y, t):
        """where the sheet needs its finest squares: 2 round a lip being thrown or a tumbling front, 1 elsewhere in the surf"""
        d = s.pick(s.ds, x, y); ph = s.phase(d, x, y, t); n = np.round(ph); u = (ph - n) * s._len(d)
        n1 = per_wave(n, y, 1, 0.045); n2 = per_wave(n, y, 2, 0.10); n3 = per_wave(n, y, 3, 0.021); q = 24.0 + 6.5 * n1 + 3.0 * n2 + 5.0 * n3 - (d - u * 0.9)
        return (u > -2.6) & (u < 1.9) & (q > -2.5) & (q < 9.0) & (np.clip(0.82 + 0.42 * n3 + 0.26 * n1, 0.28, 1.45) > 0.42)


# ------------------------------------------------------------------ rocks in the surf and what the waves do on them
def burst_clock(sh, rx, ry, t):
    """seconds since a wave last struck the rock, and that wave's strength there (0..1.4)"""
    x = np.array([rx]); y = np.array([ry]); d = sh.pick(sh.ds, x, y); ph = float(sh.phase(d, x, y, t)[0]); n = math.floor(ph)
    k = float(per_wave(np.array([float(n)]), y, 1, 0.045)[0] * 0.26 + per_wave(np.array([float(n)]), y, 3, 0.021)[0] * 0.42 + 0.82)
    return (ph - n) * TW, max(0.35, min(1.4, k)), n


def burst(sh, rx, ry, rr, rz, t, count, seed):
    """the drops in the air over one rock: thrown up in streamers, slowed by the air, falling; the finest hang and drift as mist.
    count drops always, those not in the air have no size."""
    age, k, n = burst_clock(sh, rx, ry, t); rs = np.random.RandomState((seed * 7919 + int(n) * 104729) % (2 ** 31))
    gx = float(sh.pick(sh.gx, np.array([rx]), np.array([ry]))[0]); gy = float(sh.pick(sh.gy, np.array([rx]), np.array([ry]))[0])
    ns = 70; j = rs.randint(0, ns, count); fan = rs.uniform(-1.25, 1.25, ns); up = rs.uniform(0.55, 1.0, ns) * (1 - 0.35 * np.abs(fan)); v0 = (3.2 + 3.6 * k) * (0.55 + 0.45 * min(rr, 2.0))
    tj = rs.uniform(0, 0.35, ns); f = rs.beta(1.6, 1.3, count); mist = rs.rand(count) < 0.45; f = np.where(mist, f * 0.8, f)
    a = np.maximum(age - tj[j] - 0.10 * rs.rand(count), 0); ca, sa = np.cos(fan[j]), np.sin(fan[j])
    ox = -gx * ca + gy * sa; oy = -gy * ca - gx * sa                                                                  # away from the open sea, fanned out
    vh = v0 * (0.10 + 0.38 * rs.rand(ns)[j]) * f; vz = v0 * up[j] * f; dr = np.where(mist, 2.2, 0.35); e = (1 - np.exp(-dr * a)) / dr
    sp = 0.05 + (0.22 + 0.25 * mist) * a; X = rx + gx * rr * 0.75 * ca - gy * sa * rr * 0.9 + ox * vh * e + rs.normal(size=count) * sp + 0.9 * a * mist * (-gx)
    Y = ry + gy * rr * 0.75 * ca + gx * sa * rr * 0.9 + oy * vh * e + rs.normal(size=count) * sp + 0.9 * a * mist * (-gy)
    g = np.where(mist, 1.1, 9.81); Z = 0.15 + rz * 0.35 + vz * e - np.where(mist, g * a * a / (2 + 2.2 * a), 0.5 * g * a * a) + rs.normal(size=count) * sp * 0.8
    r = np.where(mist, rs.lognormal(math.log(0.0045), 0.35, count), rs.lognormal(math.log(0.0095), 0.55, count)) * (0.8 + 0.4 * k)
    r = np.clip(r, 0.002, 0.034) * (Z > 0.05) * (a > 0) * np.where(mist, np.exp(-a / 1.5), 1.0)
    return X, Y, Z, r


def spatter(x, y, z, amount, gx, gy, count, seed):
    """drops thrown off a breaking lip and a tumbling front: they stand a hand to a metre over it"""
    rs = np.random.RandomState(seed); p = np.cumsum(amount); 
    if not len(p) or p[-1] <= 0: return (np.zeros(0),) * 4
    i = np.searchsorted(p, rs.rand(count) * p[-1]).clip(0, len(p) - 1); h = rs.exponential(0.13, count) * (0.4 + amount[i]) * 1.2; f = rs.normal(size=count) * 0.12
    r = np.clip(rs.lognormal(math.log(0.0075), 0.5, count), 0.0025, 0.028) * np.exp(-h * 0.8)
    return x[i] - gx[i] * (0.25 * h + f) + rs.normal(size=count) * 0.09, y[i] - gy[i] * (0.25 * h + f) + rs.normal(size=count) * 0.09, z[i] + h, r


def reefs(sh, y0, y1):
    """groups of rocks out in the surf, at places of their own along this coast (worked out from the place itself)"""
    out = []
    for k in range(int(math.floor(y0 / 37.0)), int(math.ceil(y1 / 37.0)) + 1):
        rs = np.random.RandomState((k * 7349 + 101) % (2 ** 31))
        if rs.rand() > 0.62: continue
        yc = (k + rs.uniform(0.2, 0.8)) * 37.0; off = rs.uniform(3.5, 15.0)
        if not (y0 <= yc <= y1): continue
        j = int(round(yc - sh.y0))
        if not (2 <= j < sh.ny - 2): continue
        row = np.nonzero(sh.land[j])[0]
        if not len(row): continue
        xs = sh.x0 + row[0]; m = rs.randint(4, 10); big = rs.uniform(0.8, 1.9)
        for i in range(m):
            r = big * (1.0 if i == 0 else rs.uniform(0.25, 0.75)); a = rs.uniform(0, 6.283); dd = 0 if i == 0 else rs.uniform(0.8, 3.4) * big
            x, y = xs - off + math.cos(a) * dd, yc + math.sin(a) * dd * 1.5
            out.append((x, y, r, float(rs.uniform(0.35, 0.75)), float(rs.uniform(0, 6.283)), i == 0 or (r > 0.75 and rs.rand() < 0.5), k * 100 + i))
    return out                                                              # x, y, radius, how much of it stands out of the water, turn, does a wave burst on it, number
