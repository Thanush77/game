"""The car's tail as the chase camera sees it all through the game: tail lamps with depth, grilles that are openings, a diffuser,
exhausts, a two-part wing, tyres with tread, what stands behind the wheels, the rear glass's lines, the plate's frame.
Plain numpy like details.py (the same hit(view, u, v) rays, metres in the model's own axes: forward is -Y, up is +Z), so all of it
can be drawn and checked outside Blender. build(hit, ...) returns [(name, material, vertices, faces)]; tyre() one tyre round X.
CUTS: where the paint is cut open (z0, z1, inner and outer |x| at z0, inner and outer |x| at z1, behind this y): the materials turn
transparent there (p40_car.py), so the body's mesh and its normals stay as they are and real depth shows behind it."""
import os, re
import numpy as np
from math import cos, sin, pi, radians, sqrt

GRILLE = [(-0.60, 0.605), (0.60, 0.605), (0.66, 0.765), (-0.66, 0.765)]
CORNER = [(0.80, 0.50), (0.955, 0.50), (0.985, 0.735), (0.775, 0.735)]
CUTS = [(0.605, 0.765, -1.0, 0.60, -1.0, 0.66, 1.5), (0.50, 0.735, 0.80, 0.955, 0.775, 0.985, 1.5), (0.0, 0.232, -1.0, 0.70, -1.0, 0.70, 1.5)]

class Part:
    def __init__(s): s.out = []; s.without = os.environ.get('CAR_WITHOUT')          # CAR_WITHOUT=^wing: the car without these parts (what stands behind them, for playback/recar.py)
    def add(s, name, mat, V, F):
        if s.without and re.search(s.without, name): return
        s.out.append((name, mat, np.asarray(V, float), [tuple(int(i) for i in f) for f in F]))
    def loft(s, name, mat, rings, closed=True, caps=True):
        """rings of the same number of points, joined one to the next"""
        R = np.asarray(rings, float); n, m, _ = R.shape; F = []
        for k in range(n - 1):
            for j in range(m if closed else m - 1): a = k * m + j; b = k * m + (j + 1) % m; F.append((a, b, b + m, a + m))
        if caps and closed: F += [tuple(range(m))[::-1], tuple(range((n - 1) * m, n * m))]
        s.add(name, mat, R.reshape(-1, 3), F)
    def tube(s, name, mat, path, r, sides=10, caps=True):
        P = np.asarray(path, float); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-12; up = np.array([0, 0, 1.0]); rings = []
        for p, t in zip(P, T):
            a = np.cross(t, up); a = np.cross(t, [1.0, 0, 0]) if np.linalg.norm(a) < 0.2 else a; a /= np.linalg.norm(a); b = np.cross(t, a)
            rings.append([p + (a * cos(q) + b * sin(q)) * r for q in np.linspace(0, 2 * pi, sides, endpoint=False)])
        s.loft(name, mat, rings, True, caps)
    def turned(s, name, mat, prof, centre, sides=48, axis='y'):
        """a profile (radius, along) turned round an axis through `centre`"""
        c = np.asarray(centre, float); rings = []
        for q in np.linspace(0, 2 * pi, sides, endpoint=False):
            rings.append([c + ([r * cos(q), a, r * sin(q)] if axis == 'y' else [a, r * cos(q), r * sin(q)]) for r, a in prof])
        R = np.array(rings); n, m, _ = R.shape; F = [(k * m + j, k * m + j + 1, ((k + 1) % n) * m + j + 1, ((k + 1) % n) * m + j) for k in range(n) for j in range(m - 1)]
        s.add(name, mat, R.reshape(-1, 3), F)
    def slab(s, name, mat, outline, x, thick, ch=0.0012):
        """a plate cut to a side-view outline (y, z), `thick` across the car, every edge chamfered so it catches a line of light"""
        P = np.asarray(outline, float); n = len(P); area = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
        if area < 0: P = P[::-1]
        e = np.roll(P, -1, 0) - P; e /= np.linalg.norm(e, axis=1, keepdims=True) + 1e-12; nin = np.stack([-e[:, 1], e[:, 0]], 1); q = nin + np.roll(nin, 1, 0)
        q /= np.maximum(0.35, (q * nin).sum(1, keepdims=True)); I = P + q * ch; h = thick / 2
        s.loft(name, mat, [[(x + dx, y, z) for y, z in Q] for dx, Q in ((-h, I), (-h + ch, P), (h - ch, P), (h, I))])

def rounded(P, r, n=5):
    """a polygon's corners rounded"""
    P = [np.array(p, float) for p in P]; out = []
    for i, p in enumerate(P):
        a = P[i - 1] - p; b = P[(i + 1) % len(P)] - p; la, lb = np.linalg.norm(a), np.linalg.norm(b); k = min(r, la * 0.45, lb * 0.45); A = p + a / la * k; B = p + b / lb * k
        for t in np.linspace(0, 1, n): out.append((1 - t) ** 2 * A + 2 * t * (1 - t) * p + t * t * B)
    return out

def build(hit, rear=1.94, wz=1.22, span=1.825, deck=None):
    p = Part(); lerp = lambda t, T, V: float(np.interp(t, T, V))
    def skin(x, z, view='rear'):
        for d in (0, 0.004, -0.004, 0.008, -0.008):
            h = hit(view, x, z + d)
            if h is not None: return h
        return None
    # ================================================================ openings: blades, a mesh behind them, the dark duct
    def opening(name, quad, blades, ribs=()):
        q = [np.array(a, float) for a in quad]; z0, z1 = q[0][1], q[2][1]
        def side(z): t = (z - z0) / (z1 - z0); return q[0][0] + (q[3][0] - q[0][0]) * t, q[1][0] + (q[2][0] - q[1][0]) * t
        # the skin's depth on a coarse net: smooth, and few rays
        xs = np.linspace(min(a[0] for a in q) + 0.004, max(a[0] for a in q) - 0.004, max(6, int((q[1][0] - q[0][0]) / 0.05) + 2)); zs = np.linspace(z0 + 0.003, z1 - 0.003, 7); Y = np.zeros((len(zs), len(xs)))
        for j, z in enumerate(zs):
            a, b = side(z)
            for i, x in enumerate(xs): h = skin(min(max(x, a + 0.004), b - 0.004), z); Y[j, i] = h[0][1] if h is not None else np.nan
        Y = np.where(np.isnan(Y), np.nanmedian(Y), Y)
        def y_(x, z):
            f = np.clip((z - zs[0]) / (zs[-1] - zs[0]) * (len(zs) - 1), 0, len(zs) - 1.001); k = int(f); f -= k
            return float(np.interp(x, xs, Y[k]) * (1 - f) + np.interp(x, xs, Y[k + 1]) * f)
        # the blade's section: a rounded nose just inside the skin, running in and down (out of the skin, up)
        nose = [(-0.040, -0.014), (-0.006, -0.0045), (-0.0025, -0.003), (-0.001, 0.0), (-0.0025, 0.003), (-0.006, 0.0042), (-0.040, -0.0095)]
        for k in range(1, blades + 1):
            z = z0 + (z1 - z0) * k / (blades + 1); a, b = side(z); X = np.linspace(a, b, max(4, int((b - a) / 0.04)))
            p.loft(name + '_blade', 'blade', [[(x, y_(x, z) + o, z + u) for o, u in nose] for x in X])
        for x in ribs:
            p.loft(name + '_rib', 'blade', [[(x - 0.004, y_(x, z) - 0.006, z), (x + 0.004, y_(x, z) - 0.006, z), (x + 0.004, y_(x, z) - 0.045, z), (x - 0.004, y_(x, z) - 0.045, z)] for z in np.linspace(z0, z1, 7)])
        # the mesh: six-sided cells of flat wire, following the skin 45 mm further in
        c = 0.0085; w = 0.0011; V = []; F = []; nx = int((max(a[0] for a in q) - min(a[0] for a in q)) / (c * sqrt(3))) + 2; nz = int((z1 - z0) / (c * 1.5)) + 2; xl = min(a[0] for a in q)
        for j in range(nz):
            for i in range(nx):
                cx = xl + (i + 0.5 * (j % 2)) * c * sqrt(3); cz = z0 + j * c * 1.5
                for a_ in (30, 90, 150):
                    A = (cx + c * cos(radians(a_)), cz + c * sin(radians(a_))); B = (cx + c * cos(radians(a_ + 60)), cz + c * sin(radians(a_ + 60))); mx, mz = (A[0] + B[0]) / 2, (A[1] + B[1]) / 2
                    if not (z0 - 0.004 < mz < z1 + 0.004): continue
                    l, r = side(mz)
                    if not (l - 0.006 < mx < r + 0.006): continue
                    dx, dz = B[0] - A[0], B[1] - A[1]; L = sqrt(dx * dx + dz * dz); ox, oz = -dz / L * w, dx / L * w; b0 = len(V); y0 = y_(mx, mz) - 0.045
                    for (px, pz) in (A, B): V += [(px - ox, y0, pz - oz), (px, y0 + 0.0012, pz), (px + ox, y0, pz + oz), (px + ox, y0 - 0.004, pz + oz), (px - ox, y0 - 0.004, pz - oz)]
                    F += [(b0 + k, b0 + (k + 1) % 5, b0 + 5 + (k + 1) % 5, b0 + 5 + k) for k in (0, 1, 2, 4)]
        p.add(name + '_mesh', 'wire', V, F)
        # the duct: walls going in from the skin's cut edge, and the core of the cooler at its end
        loop = []
        for a, b in zip(q, q[1:] + q[:1]):
            n = max(2, int(np.linalg.norm(b - a) / 0.05)); loop += [a + (b - a) * k / n for k in range(n)]
        mid = sum(q) / 4; fr = [(0.0, -0.0005), (0.0, -0.03), (0.0, -0.13)]
        def at(pt, o, grow): d = pt - mid; g = pt + d / (np.linalg.norm(d) + 1e-9) * grow; return (g[0], y_(pt[0], pt[1]) + o, g[1])
        R = [[at(a, o, 0.0015) for o in (-0.001, -0.03, -0.10)] for a in loop]; R.append(R[0]); p.loft(name + '_duct', 'duct', R, closed=False, caps=False)
        V = [at(a, -0.10, 0.002) for a in loop]; p.add(name + '_core', 'duct', V, [tuple(range(len(V)))])
        # the frame: a rounded lip standing 4 mm out of the paint, turning into the opening
        lip = [(0.012, 0.0), (0.0105, 0.0022), (0.007, 0.0042), (0.002, 0.0042), (-0.0025, 0.002), (-0.004, -0.004), (-0.004, -0.02)]
        fine = []
        for a, b in zip(q, q[1:] + q[:1]): fine += [a + (b - a) * k / max(2, int(np.linalg.norm(b - a) / 0.02)) for k in range(max(2, int(np.linalg.norm(b - a) / 0.02)))]
        e = [b - a for a, b in zip(fine, fine[1:] + fine[:1])]; RR = []
        for i, a in enumerate(fine):
            t = e[i] / np.linalg.norm(e[i]) + e[i - 1] / np.linalg.norm(e[i - 1]); t /= np.linalg.norm(t); n = np.array([t[1], -t[0]]); k = 1 / max(0.5, abs(np.dot(n, np.array([e[i][1], -e[i][0]]) / np.linalg.norm(e[i])))); ring = []
            for off, up in lip:
                g = a + n * off * k; h = skin(g[0], g[1]) if off > 0 else None; ring.append((g[0], (h[0][1] if h is not None and abs(h[0][1] - y_(a[0], a[1])) < 0.03 else y_(a[0], a[1])) + up, g[1]))
            RR.append(ring)
        RR.append(RR[0]); p.loft(name + '_frame', 'frame', RR, closed=False, caps=False)
    opening('grille', GRILLE, 4, ribs=(-0.36, 0.0, 0.36))
    opening('corner', CORNER, 4); opening('corner', [(-a, b) for a, b in (CORNER[1], CORNER[0], CORNER[3], CORNER[2])], 4)

    # ================================================================ tail lamps: one clear glass over the whole slot; behind it a bright
    # light guide bent back on itself, and between its arms a row of small faceted reflectors
    ZT = ([0.30, 0.50, 0.62, 0.70, 0.82, 0.87], [0.982, 0.985, 0.994, 0.997, 0.994, 0.99])
    for sg in (1, -1):
        lip = []
        for x in np.linspace(0.30, 0.865, 40):
            last = None
            for z in np.arange(0.925, 0.985, 0.0015):                    # up the paint until it ends: the slot's lower edge
                h = hit('rear', sg * x, z)
                if h is None or (last is not None and last[1] - h[0][1] > 0.02): break
                last = h[0]
            if last is not None: lip.append((x, last))
        X = np.array([a[0] for a in lip]); LY = np.array([a[1][1] for a in lip]); LZ = np.array([a[1][2] for a in lip]); k5 = np.ones(5) / 5
        if len(X) > 9: LY[2:-2] = np.convolve(LY, k5, 'valid'); LZ[2:-2] = np.convolve(LZ, k5, 'valid')
        rings = []
        for x, ly, lz in zip(X, LY, LZ):
            zt = lerp(x, *ZT); h = hit('rear', sg * x, zt - 0.003); yt = (h[0][1] if h is not None else ly - 0.05) + 0.003; ring = []
            for t in np.linspace(0, 1, 7): bulge = 0.006 * 4 * t * (1 - t); ring.append((sg * x, ly - 0.004 + (yt - ly + 0.004) * t + bulge, lz - 0.001 + (zt - lz + 0.001) * t + bulge))
            rings.append(ring)
        p.loft('lamp_glass', 'lens', rings, closed=False, caps=False)
        back = lambda x: lerp(x, [0.30, 0.353, 0.384, 0.447, 0.511, 0.554, 0.58, 0.64], [1.612, 1.616, 1.611, 1.60, 1.588, 1.573, 1.563, 1.533])
        ztop = lambda x: 0.965 + (x - 0.307) * 0.055; zbot = lambda x: lerp(x, [0.31, 0.353, 0.384, 0.447, 0.511, 0.554, 0.58, 0.632], [0.962, 0.944, 0.944, 0.947, 0.950, 0.954, 0.958, 0.978])
        up_ = [(sg * x, back(x) + 0.011, ztop(x) - 0.0035) for x in np.linspace(0.322, 0.60, 30)]; lo_ = [(sg * x, back(x) + 0.018, zbot(x) + 0.0035) for x in np.linspace(0.572, 0.365, 24)]
        a, b = np.array(up_[-1]), np.array(lo_[0]); mid_ = np.array([sg * 0.615, back(0.615) + 0.015, (a[2] + b[2]) / 2 + 0.002]); bend = [(1 - t) ** 2 * a + 2 * t * (1 - t) * mid_ + t * t * b for t in np.linspace(0.12, 0.88, 7)]
        p.tube('lamp_guide', 'guide', up_ + [tuple(v) for v in bend] + lo_, 0.0036, 10)
        V = []; F = []; E = []; EF = []                                 # the reflectors: hollow four-sided cups, a small light in each
        xs = np.linspace(0.352, 0.585, 15)
        for xa, xb in zip(xs[:-1], xs[1:]):
            xm = (xa + xb) / 2; g = 0.0007; za0, za1, zb0, zb1 = zbot(xa) + 0.0085, ztop(xa) - 0.0085, zbot(xb) + 0.0085, ztop(xb) - 0.0085
            if za1 - za0 < 0.003 or zb1 - zb0 < 0.003: continue
            zm = (za0 + za1 + zb0 + zb1) / 4; b0 = len(V); ym = back(xm); h = (za1 - za0) * 0.16
            V += [(sg * (xa + g), back(xa) + 0.013, za0), (sg * (xb - g), back(xb) + 0.013, zb0), (sg * (xb - g), back(xb) + 0.011, zb1), (sg * (xa + g), back(xa) + 0.011, za1),
                  (sg * (xm - 0.0022), ym + 0.002, zm - h), (sg * (xm + 0.0022), ym + 0.002, zm - h), (sg * (xm + 0.0022), ym + 0.002, zm + h), (sg * (xm - 0.0022), ym + 0.002, zm + h)]
            F += [(b0 + k, b0 + (k + 1) % 4, b0 + 4 + (k + 1) % 4, b0 + 4 + k) for k in range(4)]; e0 = len(E); E += [(x_, y_ + 0.0006, z_) for x_, y_, z_ in V[b0 + 4:b0 + 8]]; EF.append((e0, e0 + 1, e0 + 2, e0 + 3))
        p.add('lamp_cups', 'cup', V, F); p.add('lamp_dots', 'dot', E, EF)

    # ================================================================ moulded red lenses with prisms (the two reflectors, the rain lamp)
    def prisms(name, mat, x0, x1, z0, z1, y, cell, hous=0.004):
        nx = max(2, int(round((x1 - x0) / cell))); nz = max(2, int(round((z1 - z0) / cell))); V = []; F = []
        for j in range(nz):
            for i in range(nx):
                a, b = x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx; c, d = z0 + (z1 - z0) * j / nz, z0 + (z1 - z0) * (j + 1) / nz; k = len(V); o = 0.0
                V += [(a, y((a, c)) + o, c), (b, y((b, c)) + o, c), (b, y((b, d)) + o, d), (a, y((a, d)) + o, d), ((a + b) / 2, y(((a + b) / 2, (c + d) / 2)) + cell * 0.3, (c + d) / 2)]
                F += [(k, k + 1, k + 4), (k + 1, k + 2, k + 4), (k + 2, k + 3, k + 4), (k + 3, k, k + 4)]
        p.add(name, mat, V, F)
        O = rounded([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], 0.004, 4); c = np.array([(x0 + x1) / 2, (z0 + z1) / 2]); R = []
        for q in O + O[:1]:
            d = (q - c) / np.linalg.norm(q - c); n_ = np.sign(d) * 0.7
            R.append([(q[0] + n_[0] * o, y(q) + u, q[1] + n_[1] * o) for o, u in ((0.0075, -hous - 0.004), (0.007, 0.002), (0.0045, 0.0042), (0.001, 0.0035), (-0.001, -0.001))])
        p.loft(name + '_case', 'case', R, closed=False, caps=False)
    def flat(x, z, out): h = skin(x, z); y0 = h[0][1] + out; n = h[1]; return lambda q: y0 - (n[0] * (q[0] - x) + n[2] * (q[1] - z)) / max(0.3, n[1])
    for sg in (1, -1): prisms('reflector', 'prism', sg * 0.39 - 0.052, sg * 0.39 + 0.052, 0.4135, 0.4365, flat(sg * 0.39, 0.425, 0.005), 0.0075)

    # ================================================================ exhausts: a double-walled tip with a rolled edge in a dark collar
    for sg in (1, -1):
        x, z, y = sg * 0.31, 0.30, rear + 0.028; h = skin(x, z); ys = h[0][1] if h is not None else rear - 0.04
        p.turned('exhaust', 'steel', [(0.0525, -0.16), (0.0525, -0.006), (0.0520, -0.002), (0.0505, 0.0), (0.0490, -0.001), (0.0478, -0.005), (0.0470, -0.012), (0.0470, -0.022)], (x, y, z), 64)
        p.turned('exhaust_inner', 'burnt', [(0.0410, -0.022), (0.0405, -0.0195), (0.0392, -0.0195), (0.0386, -0.024), (0.0382, -0.09), (0.036, -0.15)], (x, y, z), 48)
        p.turned('exhaust_gap', 'duct', [(0.0471, -0.022), (0.0409, -0.022)], (x, y, z), 48); p.turned('exhaust_end', 'duct', [(0.0385, -0.13), (0.0001, -0.13)], (x, y, z), 32)
        for q in range(4): c, s_ = cos(q * pi / 2 + 0.6), sin(q * pi / 2 + 0.6); p.tube('exhaust_stay', 'burnt', [(x + c * 0.039, y - 0.03, z + s_ * 0.039), (x + c * 0.048, y - 0.03, z + s_ * 0.048)], 0.002, 6)
        p.turned('exhaust_collar', 'case', [(0.069, -0.012), (0.0685, 0.0025), (0.066, 0.0055), (0.061, 0.0055), (0.0585, 0.002), (0.058, -0.02)], (x, ys, z), 56); p.turned('exhaust_shadow', 'duct', [(0.060, 0.001), (0.0520, 0.001)], (x, ys, z), 48)

    # ================================================================ the diffuser: a floor sweeping up to the bumper's cut, fins with chamfered edges
    T = np.linspace(0, 1, 13); roof = [(1.28 + 0.585 * t, 0.092 + 0.137 * (0.35 * t + 0.65 * t * t)) for t in T]
    for k in range(2): p.loft('diffuser_floor', 'carbon', [[(x, y, z + k * 0.004) for y, z in roof] for x in np.linspace(-0.50, 0.50, 5)], closed=False, caps=False)
    for x in (-0.44, -0.33, -0.22, -0.11, 0.11, 0.22, 0.33, 0.44):
        inner = abs(x) < 0.2; ye = 1.905 if inner else 1.89; O = [(y, z) for y, z in roof[2:]] + [(ye - 0.006, 0.226)]
        O += [(ye, 0.214), (ye - 0.004, 0.128), (ye - 0.03, 0.106), (ye - 0.09, 0.094), (1.42, 0.086)]; p.slab('diffuser_fin', 'carbon', O, x, 0.011, 0.0022)
        # a foot along each fin's lower edge, turned outward (it catches the light from the road)
        sg = 1 if x > 0 else -1; p.loft('diffuser_foot', 'frame', [[(x + sg * a, y, z + b) for a, b in ((-0.007, 0), (-0.006, -0.0035), (w_, -0.0035), (w_ + 0.0015, -0.001), (w_, 0.0015), (-0.006, 0.0015))] for y, z, w_ in ((1.45, 0.087, 0.012), (ye - 0.10, 0.094, 0.030), (ye - 0.045, 0.101, 0.030), (ye - 0.012, 0.118, 0.022))])
    for x in (-0.502, 0.502): p.slab('diffuser_side', 'carbon', rounded([(1.50, 0.092), (1.80, 0.092), (1.872, 0.125), (1.878, 0.236), (1.62, 0.236)], 0.02), x, 0.014, 0.003)
    # its trailing lip under the bumper: a rounded bar across the cut, and the cut's sides
    X = np.linspace(-0.518, 0.518, 21); sec = [(0.010 * cos(a), 0.0065 * sin(a)) for a in np.linspace(0, 2 * pi, 12, endpoint=False)]; Yl = []
    for x in X: h = skin(x, 0.240); Yl.append(h[0][1] if h is not None else 1.88)
    p.loft('diffuser_lip', 'frame', [[(x, y - 0.004 + a, 0.2345 + b) for a, b in sec] for x, y in zip(X, Yl)])
    # the rain lamp in its case, hung in the middle channel
    prisms('rain_lamp', 'prism', -0.048, 0.048, 0.166, 0.206, lambda q: 1.893, 0.0085, hous=0.03)

    # ================================================================ the wing: a main blade and a flap behind it with a slot between, both twisted a
    # little and lowest in the middle, shaped end plates, pylons with feet and bolts
    wy = rear - 0.12
    def foil(name, chord, thick, tilt, yc, zc, mat='carbon', n=16, half=span / 2 - 0.004, camber=0.07):
        rings = []
        for x in np.linspace(-half, half, 33):
            u = abs(x) / half; dip = -0.016 * (1 - u * u * (3 - 2 * u)); c = chord * (1 - 0.10 * u ** 3); a = radians(tilt - 2.5 * u); ring = []
            for side in (1, -1):
                for k in (range(n + 1) if side == 1 else range(n - 1, 0, -1)):
                    t = (k / n) ** 1.7; th = thick * chord * (2.969 * sqrt(t) - 1.26 * t - 3.516 * t * t + 2.843 * t ** 3 - 1.0 * t ** 4) * 0.5 / 0.5 * 0.5 + 0.0009 * min(1.0, t * 6); s_, o = (t - 0.5) * c, -camber * c * 4 * t * (1 - t) + side * th
                    ring.append((x, yc + s_ * cos(a) - o * sin(a), zc + dip + s_ * sin(a) + o * cos(a)))
            rings.append(ring)
        p.loft(name, mat, rings)
    foil('wing_main', 0.265, 0.13, 6, wy - 0.055, wz + 0.002); foil('wing_flap', 0.112, 0.13, 27, wy + 0.122, wz + 0.040, camber=0.09)
    x = span / 2; plate = rounded([(wy - 0.20, wz - 0.03), (wy - 0.05, wz - 0.075), (wy + 0.17, wz - 0.075), (wy + 0.215, wz + 0.086), (wy + 0.05, wz + 0.086), (wy - 0.2, wz + 0.024)], 0.022, 6)
    for sg in (1, -1):
        p.slab('wing_end', 'carbon', plate, sg * x, 0.0085, 0.0018)
        p.loft('wing_foot', 'carbon', [[(sg * (x - 0.032 * a), y, wz - 0.0745 + b) for a, b in ((0, -0.002), (1, -0.0015), (1.05, 0.0005), (1, 0.0025), (0, 0.003))] for y in np.linspace(wy - 0.04, wy + 0.16, 6)])
        for by, bz in ((-0.10, 0.004), (-0.03, 0.002), (0.10, 0.036), (0.15, 0.058)): p.turned('wing_bolt', 'bolt', [(0.0001, 0.0068), (0.0045, 0.0068), (0.0062, 0.0052), (0.0066, 0.004)] if sg > 0 else [(0.0001, -0.0068), (0.0045, -0.0068), (0.0062, -0.0052), (0.0066, -0.004)], (sg * x, wy + by, wz + bz), 10, 'x')
        px = sg * 0.33; h = hit('top', wy - 0.10, px); zb = h[0][2] if h is not None and wz - 0.6 < h[0][2] < wz - 0.08 else wz - 0.3
        L = [(wy - 0.185 + 0.10 * t ** 1.6, zb - 0.012 + (wz - 0.018 - zb) * t) for t in np.linspace(0, 1, 9)]; R_ = [(wy - 0.055 + 0.075 * t ** 1.3 + 0.02 * t ** 6, zb - 0.03 + (wz - 0.004 - zb) * t) for t in np.linspace(0, 1, 9)]
        p.slab('wing_pylon', 'carbon', L + R_[::-1], px, 0.013, 0.0035)
        Yf = np.linspace(wy - 0.20, wy - 0.035, 8); Q = []
        for y in Yf: h = hit('top', y, px); Q.append((y, h[0][2] if h is not None and abs(h[0][2] - zb) < 0.12 else zb))
        Q = np.array(Q); w_ = [0.35, 0.85, 1, 1, 1, 1, 0.85, 0.35]; p.loft('wing_shoe', 'blade', [[(px + a * w * 0.020, y, z + b) for a, b in ((-1.1, -0.004), (-1, 0.0035), (-0.75, 0.0055), (0.75, 0.0055), (1, 0.0035), (1.1, -0.004))] for (y, z), w in zip(Q, w_)])

    # ================================================================ the plate's frame and screws, the tow strap, the glass's lines, what stands behind the wheels
    h = skin(0.0, 0.40); yp = 1.915; O = rounded([(-0.184, 0.256), (0.184, 0.256), (0.184, 0.374), (-0.184, 0.374)], 0.012, 4); R = []
    for q in O + O[:1]: s_ = np.array([np.sign(q[0]), np.sign(q[1] - 0.315)]); R.append([(q[0] + s_[0] * o, yp + u, q[1] + s_[1] * o) for o, u in ((0.007, -0.03), (0.0065, 0.004), (0.004, 0.0065), (0.0, 0.006), (-0.002, 0.002))])
    p.loft('plate_frame', 'case', R, closed=False, caps=False)
    h = skin(-0.55, 0.40)
    if h is not None:
        c = h[0]; path = [(0.0, 0.0), (0.022, 0.004), (0.036, -0.012), (0.040, -0.045), (0.036, -0.082), (0.024, -0.098), (0.012, -0.088), (0.007, -0.05), (0.0, -0.02)]
        P_ = np.array(path); t_ = np.linspace(0, len(path) - 1, 40); P_ = np.stack([np.interp(t_, range(len(path)), P_[:, k]) for k in (0, 1)], 1)
        for _ in range(3): P_[1:-1] = (P_[:-2] + 2 * P_[1:-1] + P_[2:]) / 4
        T_ = np.gradient(P_, axis=0); T_ /= np.linalg.norm(T_, axis=1, keepdims=True)
        p.loft('tow_strap', 'strap', [[(c[0] + a * 0.0125, c[1] + q[0] - t[1] * b * 0.0014, c[2] + q[1] + t[0] * b * 0.0014) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for q, t in zip(P_, T_)])
        p.loft('tow_slot', 'case', [[(c[0] + a, c[1] + o, c[2] + b) for a, b in ((-0.024, -0.007), (0.024, -0.007), (0.024, 0.007), (-0.024, 0.007))] for o in (-0.02, 0.004)])
    for sg in (1, -1):                                                # driveshaft with its boot, two lower links, the upright
        s = lambda x, y, z: (sg * x, y, z)
        p.tube('drive_shaft', 'shaft', [s(0.30, 1.315, 0.36), s(0.86, 1.315, 0.385)], 0.017, 14); p.turned('drive_boot', 'rubber', [(0.022, -0.13), (0.030, -0.115), (0.027, -0.105), (0.038, -0.088), (0.034, -0.078), (0.047, -0.058), (0.043, -0.048), (0.054, -0.028), (0.054, 0.02), (0.02, 0.03)] if sg > 0 else [(0.022, 0.13), (0.030, 0.115), (0.027, 0.105), (0.038, 0.088), (0.034, 0.078), (0.047, 0.058), (0.043, 0.048), (0.054, 0.028), (0.054, -0.02), (0.02, -0.03)], s(0.85, 1.315, 0.384), 24, 'x')
        p.tube('link', 'arm', [s(0.42, 1.52, 0.17), s(0.86, 1.36, 0.215)], 0.0135, 12); p.tube('link', 'arm', [s(0.42, 1.10, 0.17), s(0.86, 1.30, 0.215)], 0.0135, 12); p.tube('link', 'arm', [s(0.45, 1.47, 0.30), s(0.86, 1.44, 0.33)], 0.010, 10)
        p.loft('upright', 'arm', [[s(0.855 + a, 1.33 + b, z) for a, b in ((-0.022, -0.045), (0.022, -0.045), (0.022, 0.05), (-0.022, 0.05))] for z in (0.19, 0.30, 0.48, 0.56)])
    # ================================================================ under the rear glass: the engine's two ribbed covers on a dark tray, runners to the
    # middle, a brushed brace across each opening (there was nothing but the floor, a metre down)
    p.loft('bay_tray', 'case', [[(x, y, 0.80) for x in (-0.66, 0.66)] for y in (0.62, 1.50)], closed=False, caps=False)
    for sg in (1, -1):
        top = lambda y: 0.905 - 0.035 * max(0.0, (y - 1.1) / 0.3); Y_ = []
        for k in range(15): y = 0.80 + 0.04 * k; Y_ += [(y, 0.0), (y + 0.012, 0.0), (y + 0.016, 0.007), (y + 0.036, 0.007)]
        p.loft('bay_cover', 'cover', [[(sg * (0.38 + a), y, z) for a, z in ((-0.13, 0.80), (-0.125, top(y) - 0.02 - d), (-0.105, top(y) - d), (0.105, top(y) - d), (0.125, top(y) - 0.02 - d), (0.13, 0.80))] for y, d in Y_])
        p.loft('bay_rail', 'steel', [[(sg * (0.38 + a), y, top(y) + b) for a, b in ((-0.022, -0.004), (-0.020, 0.008), (-0.015, 0.011), (0.015, 0.011), (0.020, 0.008), (0.022, -0.004))] for y in np.linspace(0.82, 1.37, 8)])
        for k in range(5):
            y = 0.87 + 0.112 * k; p.tube('bay_runner', 'steel', [(sg * (0.16 + 0.15 * t), y, top(y) - 0.03 + 0.055 * sin(pi * min(1.0, 0.25 + 0.75 * t))) for t in np.linspace(0, 1, 9)], 0.019, 14)
            for o in (-0.09, 0.09): p.tube('bay_bolt', 'bolt', [(sg * (0.38 + o), y + 0.01, top(y) - 0.004), (sg * (0.38 + o), y + 0.01, top(y) + 0.006)], 0.007, 6)
        p.tube('bay_brace', 'shaft', [(sg * 0.60, 0.74, 1.005), (sg * 0.14, 1.40, 0.965)], 0.0135, 16)
    return p.out

def tyre(R=0.385, W=0.27, Rin=0.312, pitches=60, res=7):
    """One tyre turned round X, centre 0: a road-race tread (three grooves round it, swept slots cutting the shoulders into blocks,
    fine cuts in the blocks), rounded shoulders, sidewalls with raised rings and a band of fine ribs. No letters.
    Gives vertices, faces, and for each face 0 tread or 1 sidewall."""
    h = W / 2; half = [(0.0, 0.0)]
    # across the tread, half a side: (across, below the crown); a groove is walls and a floor
    g = lambda a, b, d: [(a, 0), (a + 0.0012, d), (b - 0.0012, d), (b, 0)]
    A = [(0.0, 0.0065), (0.0038, 0.0065), (0.005, 0.0), (0.013, 0), (0.021, 0), (0.029, 0)] + g(0.034, 0.0435, 0.0065) + [(0.051, 0), (0.059, 0), (0.067, 0)] + g(0.0725, 0.079, 0.006) + [(0.087, 0), (0.095, 0), (0.103, 0), (0.111, 0), (0.118, 0)]
    crown = lambda x: 0.010 * (x / 0.118) ** 4 + 0.0015 * (x / 0.118) ** 2
    side = [(0.1245, 0.0165), (0.1295, 0.0225), (0.1325, 0.0285), (0.1338, 0.0325), (0.1330, 0.034), (0.1335, 0.036), (0.1352, 0.038), (0.1352, 0.0415), (0.1335, 0.043), (0.1330, 0.047), (0.1322, 0.052), (0.1330, 0.0535), (0.1318, 0.0555), (0.1295, 0.060), (0.127, 0.0645), (0.1268, 0.069), (0.1225, 0.0725)]
    P = [(x, crown(x) + d, d < 0.001 and x > 0.004) for x, d in A] + [(x, d, False) for x, d in side]; k = h / 0.1352; ks = (R - Rin) / 0.0725
    prof = [(-x, d, t) for x, d, t in P[:0:-1]] + P; n = pitches * res; V = np.zeros((n, len(prof), 3)); band = [abs(abs(x) - 0.1330) < 0.0014 and 0.045 < d < 0.053 for x, d, _ in prof]
    for i in range(n):
        for j, (x, d, top) in enumerate(prof):
            ax = abs(x); r = d * (ks if d > 0.02 else 1.0)
            # slots sweep back toward the shoulder; how far along its pitch this place is
            u = (i / res + (0.5 if x < 0 else 0.0) - 9.0 * max(0.0, ax - 0.03) ** 1.25) % 1.0
            if top or 0.12 < ax < 0.131 and d < 0.03:
                if ax > 0.082 and u < 1.6 / res: r += 0.0058 if d < 0.02 else 0.003
                elif 0.046 < ax < 0.070 and u < 1.0 / res: r += 0.0042
                elif 0.0045 < ax < 0.022 and (u + 0.4) % 1.0 < 0.9 / res: r += 0.0022
            xx = x * k
            if band[j] and i % 2: xx *= 1.0055                          # fine ribs round the sidewall
            q = 2 * pi * i / n; V[i, j] = (xx, (R - r) * cos(q), (R - r) * sin(q))
    m = len(prof); F = [(i * m + j, i * m + j + 1, ((i + 1) % n) * m + j + 1, ((i + 1) % n) * m + j) for i in range(n) for j in range(m - 1)]
    wall = [int(min(abs(prof[j][0]), abs(prof[j + 1][0])) > 0.121) for j in range(m - 1)]
    return V.reshape(-1, 3), F, wall * n
