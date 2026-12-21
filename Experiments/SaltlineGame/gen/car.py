"""Our own track coupe (working name: Arvane Vela T). Original design: mid-engine wedge, cab-forward canopy,
full-width light blade, side intakes, pedestal wing, louvred engine cover. Local units: metres, x forward from the
rear bumper, y left, z up. car_parts() returns {material: (V, F, N or None, UV)}.
"""
import math, sys
import numpy as np
from scipy.interpolate import PchipInterpolator as P
sys.path.insert(0, '/Users/syedkhaja/game/Experiments/SaltlineGame/gen')
from concept import orient, vnormals, box, sst

L = 4.55
XR, XF = 0.95, 3.60                                  # axles
ZTOP = P([0, 0.15, 0.6, 1.1, 1.7, 2.55, 3.4, 4.2, 4.55], [0.90, 0.97, 0.99, 0.99, 0.98, 0.90, 0.76, 0.64, 0.56])
ZBOT = P([0, 0.35, 0.8, 4.3, 4.55], [0.32, 0.16, 0.12, 0.11, 0.17])
HW = P([0, 0.25, 0.95, 1.6, 2.4, 3.6, 4.2, 4.55], [0.88, 0.98, 1.03, 0.99, 0.95, 0.98, 0.93, 0.78])
ROOF = P([1.12, 1.45, 1.75, 2.05, 2.35, 2.78], [0.99, 1.13, 1.19, 1.20, 1.12, 0.90])
CW = P([1.12, 1.5, 2.1, 2.5, 2.78], [0.70, 0.78, 0.80, 0.80, 0.82])
ARCH_R, WHEEL_Z = 0.41, 0.345


def bulge(x): return 0.10 * np.exp(-((x - XF) / 0.55) ** 2) + 0.07 * np.exp(-((x - XR) / 0.65) ** 2)


def loft(rings):
    nr = len(rings[0]); V = np.vstack(rings); F = []
    for i in range(len(rings) - 1):
        for k in range(nr):
            a, b = i * nr + k, i * nr + (k + 1) % nr; F += [[a, b, b + nr], [a, b + nr, a + nr]]
    return V, np.array(F)


def cap(V, F, ring_start, nr, centre):
    ci = len(V); V = np.vstack([V, [centre]]); F = np.vstack([F, [[ci, ring_start + k, ring_start + (k + 1) % nr] for k in range(nr)]]); return V, F


def body():
    xs = np.r_[np.linspace(0, 0.06, 4), np.linspace(0.08, L - 0.08, 150), np.linspace(L - 0.06, L, 4)]
    m = 56; th = np.linspace(-math.pi, math.pi, 2 * m, endpoint=False); rings = []
    for x in xs:
        zt, zb, w = float(ZTOP(x)), float(ZBOT(x)), float(HW(x))
        for xw in (XR, XF):
            d = x - xw
            if abs(d) < ARCH_R: zb = max(zb, WHEEL_Z + math.sqrt(ARCH_R ** 2 - d * d))
        zc, hz = (zt + zb) / 2, (zt - zb) / 2
        c, s = np.cos(th), np.sin(th)
        y = w * np.sign(c) * np.abs(c) ** (2 / 5.0); z = zc + hz * np.sign(s) * np.abs(s) ** (2 / 3.2)
        up = sst(zc, zt, z); y = y * (1 - 0.13 * up)                                 # tumblehome: rounded shoulders
        z = z + bulge(x) * sst(0.35 * w, 0.85 * w, np.abs(y)) * up                   # fender humps over the wheels
        rings.append(np.c_[np.full(len(th), x), y, z])
    V, F = loft(rings); nr = len(th)
    V, F = cap(V, F, 0, nr, [0, 0, float((ZTOP(0) + ZBOT(0)) / 2)]); V, F = cap(V, F, (len(xs) - 1) * nr, nr, [L, 0, float((ZTOP(L) + ZBOT(L)) / 2)])
    fc = V[F].mean(1); inside = np.c_[np.clip(fc[:, 0], 0.3, L - 0.3), np.zeros(len(F)), np.full(len(F), 0.55)]
    F = orient(V, F, inside)
    fc = V[F].mean(1); x, y, z = fc.T; ay = np.abs(y); wx = HW(np.clip(x, 0, L)); zt = ZTOP(np.clip(x, 0, L))
    mat = np.zeros(len(F), int)                                                       # 0 paint, 2 trim
    top = z > zt - 0.03
    trim = (z < 0.20) \
        | ((x > 1.22) & (x < 1.78) & (z > 0.42) & (z < 0.80) & (ay > 0.90 * wx)) \
        | ((x > 4.33) & (z < 0.40)) \
        | ((x > 3.55) & (x < 3.95) & (ay < 0.36) & top) \
        | ((x > 0.28) & (x < 1.05) & (ay < 0.55) & top & (np.sin(x * 2 * math.pi / 0.07) > 0.2)) \
        | ((x < 0.05) & (z < 0.55))
    mat[trim] = 2
    return V, F, mat


def canopy():
    xs = np.linspace(1.12, 2.78, 90); m = 30; ph = np.linspace(0, math.pi, m); rings = []
    for x in xs:
        zb = float(ZTOP(x)) + float(bulge(x)) * 0.2 - 0.02; zr = max(float(ROOF(x)), zb + 0.005); wc = float(CW(x)) * float(HW(x)) / 1.0
        c, s = np.cos(ph), np.sin(ph)
        y = wc * np.sign(c) * np.abs(c) ** (2 / 3.0); z = zb + (zr - zb) * np.abs(s) ** (2 / 2.4)
        y = y * (1 - 0.30 * sst(zb, zr, z))
        rings.append(np.c_[np.full(m, x), y, z])
    V, F = loft(rings); nr = m
    # open bottom: drop faces that wrap from one side to the other (k = m-1 -> 0)
    keep = np.ones(len(F), bool); keep[np.arange(len(F)) // 2 % nr == nr - 1] = False; F = F[keep]
    fc = V[F].mean(1); inside = np.c_[fc[:, 0], np.zeros(len(F)), ZTOP(fc[:, 0]) - 0.2]; F = orient(V, F, inside)
    fc = V[F].mean(1); x, y, z = fc.T; zb = ZTOP(x); zr = ROOF(x)
    side = (z > zb + 0.06) & (z < zr - 0.07) & (x > 1.48) & (x < 2.30)
    shield = (x > 2.36) & (z > zb + 0.04)
    rear = (x < 1.42) & (z > zb + 0.05) & (np.abs(y) < 0.45)
    pillar = ((x > 2.28) & (x < 2.38)) | ((x > 1.86) & (x < 1.92) & side)
    mat = np.zeros(len(F), int); mat[(side | shield | rear) & ~pillar] = 1
    return V, F, mat


def revolve(profile, n, xc, yc, zc, side):
    """revolve (r, dy) profile around an axle along y; side = +1 left wheel, -1 right"""
    a = np.linspace(0, 2 * math.pi, n, endpoint=False); rings = []
    for r, dy in profile: rings.append(np.c_[xc + r * np.cos(a), np.full(n, yc + side * dy), zc + r * np.sin(a)])
    V = np.vstack(rings); F = []; m = len(profile)
    for i in range(m - 1):
        for k in range(n):
            p, q = i * n + k, i * n + (k + 1) % n; F += [[p, q, q + n], [p, q + n, p + n]]
    return V, np.array(F)


def wheel(xw, yw, side, r_t, wid):
    parts = {}
    hw = wid / 2
    prof = [(0.255, -hw + 0.01), (0.30, -hw), (r_t - 0.025, -hw + 0.01), (r_t, -hw + 0.04), (r_t, hw - 0.04), (r_t - 0.025, hw - 0.01), (0.30, hw), (0.255, hw - 0.01)]
    V, F = revolve(prof, 72, xw, yw, WHEEL_Z, side); F = orient(V, F, np.tile([xw, yw, WHEEL_Z], (len(F), 1)) + 0)
    # orient tyre faces away from the axle circle (torus-like)
    fc = V[F].mean(1); a = np.arctan2(fc[:, 2] - WHEEL_Z, fc[:, 0] - xw); ctr = np.c_[xw + 0.30 * np.cos(a), np.full(len(F), yw), WHEEL_Z + 0.30 * np.sin(a)]
    F = orient(V, F, ctr); parts['tyre'] = (V, F)
    # rim barrel + lip, spokes, hub, brake disc, caliper
    ro = 0.252; yo = yw + side * (hw - 0.025)
    Vb, Fb = revolve([(ro, -hw + 0.03), (ro, hw - 0.045), (ro + 0.012, hw - 0.03), (ro - 0.02, hw - 0.02)], 72, xw, yw, WHEEL_Z, side)
    Fb = orient(Vb, Fb, np.tile([xw, yw, WHEEL_Z], (len(Fb), 1)))
    rim = [(Vb, Fb)]
    for k in range(10):
        ang = 2 * math.pi * (k // 2) / 5 + (k % 2 - 0.5) * 0.16
        c, s = math.cos(ang), math.sin(ang)
        Vs, Fs, _ = box(0.055, ro - 0.01, -0.016, 0.016, -0.018, 0.018)
        Vs = Vs[:, [0, 2, 1]]; Fs = Fs[:, [0, 2, 1]]                                  # box in (r, depth, tangential)
        depth = Vs[:, 1] + 0.02 * (1 - (Vs[:, 0] - 0.055) / (ro - 0.065))          # concave dish
        Vr = np.c_[xw + Vs[:, 0] * c - Vs[:, 2] * s, yo - side * depth, WHEEL_Z + Vs[:, 0] * s + Vs[:, 2] * c]
        rim.append((Vr, orient(Vr, Fs, np.tile(Vr.mean(0), (len(Fs), 1)))))
    Vh, Fh = revolve([(0.0, hw - 0.005), (0.06, hw - 0.012), (0.065, hw - 0.04)], 24, xw, yw, WHEEL_Z, side); Fh = orient(Vh, Fh, np.tile([xw, yw - side * 0.5, WHEEL_Z], (len(Fh), 1)))
    rim.append((Vh, Fh))
    parts['rim'] = rim
    Vd, Fd = revolve([(0.07, -0.0), (0.19, 0.0), (0.19, 0.03), (0.07, 0.03)], 48, xw, yw + side * (hw - 0.17), WHEEL_Z, side)
    parts['disc'] = (Vd, orient(Vd, Fd, np.tile(Vd.mean(0), (len(Fd), 1))))
    a0, a1 = math.radians(25), math.radians(85); cal = []
    for a in np.linspace(a0, a1, 6):
        cal.append((xw - 0.20 * math.cos(a), WHEEL_Z + 0.20 * math.sin(a)))
    Vc_list, Fc_list = [], []
    for (cx, cz) in cal:
        Vc, Fc, _ = box(cx - 0.035, cx + 0.035, yw + side * (hw - 0.21) - 0.035, yw + side * (hw - 0.21) + 0.045, cz - 0.03, cz + 0.03)
        Fc_list.append(Fc + sum(len(v) for v in Vc_list)); Vc_list.append(Vc)
    parts['caliper'] = (np.vstack(Vc_list), np.vstack(Fc_list))
    return parts


def car_parts():
    out = {}
    def put(name, V, F, N=None, UV=None):
        if name in out:
            V0, F0, N0, U0 = out[name]; F = np.vstack([F0, F + len(V0)]); V = np.vstack([V0, V])
            N = None if (N is None or N0 is None) else np.vstack([N0, N]); UV = np.zeros((len(V), 2))
        out[name] = (V, F, N, UV if UV is not None else np.zeros((len(V), 2)))
    for (V, F, mat), smooth in ((body(), True), (canopy(), True)):
        N = vnormals(V, F)
        for k, nm in ((0, 'paint'), (1, 'glass'), (2, 'trim')):
            Fk = F[mat == k]
            if not len(Fk): continue
            used = np.unique(Fk); rm = -np.ones(len(V), int); rm[used] = np.arange(len(used)); put(nm, V[used], rm[Fk], N[used])
    flat = {}
    def addflat(nm, V, F): flat.setdefault(nm, []).append((V, F))
    for xw, rt, wid in ((XR, 0.352, 0.32), (XF, 0.340, 0.27)):
        for side in (1, -1):
            yw = side * (float(HW(xw)) - wid / 2 + 0.005)
            p = wheel(xw, yw, side, rt, wid)
            addflat('tyre', *p['tyre']); [addflat('rim', *q) for q in p['rim']]; addflat('disc', *p['disc']); addflat('caliper', *p['caliper'])
    # splitter, diffuser fins, wing, mirrors, exhausts
    zt0 = float(ZTOP(0.2))
    pieces = [('trim', box(4.18, 4.62, -0.86, 0.86, 0.085, 0.11)),
              ('trim', box(0.06, 0.40, -0.95, 0.95, 1.205, 1.225)), ('trim', box(0.04, 0.42, -0.97, -0.95, 1.10, 1.29)), ('trim', box(0.04, 0.42, 0.95, 0.97, 1.10, 1.29)),
              ('trim', box(0.24, 0.12 + 0.24, -0.42, -0.40, zt0 - 0.02, 1.21)), ('trim', box(0.24, 0.36, 0.40, 0.42, zt0 - 0.02, 1.21)),
              ('trim', box(0.42, 0.45, -0.95, 0.95, 1.22, 1.245))]
    for yy in (-0.45, -0.15, 0.15, 0.45): pieces.append(('trim', box(0.0, 0.42, yy - 0.008, yy + 0.008, 0.14, 0.31)))
    for sd in (1, -1):
        ym = sd * (float(CW(2.5) * HW(2.5)) + 0.10)
        pieces.append(('paint_flat', box(2.48, 2.62, ym - 0.10, ym + 0.10, 0.98, 1.08))); pieces.append(('trim', box(2.53, 2.57, ym - sd * 0.12 - 0.02, ym - sd * 0.12 + 0.02, 0.94, 1.0)))
    for (nm, (V, F, _)) in pieces: addflat(nm, V, F)
    Ve, Fe = revolve([(0.0, 0.0), (0.045, 0.0), (0.045, 0.25), (0.035, 0.25), (0.035, 0.02)], 24, 0.0, 0.0, 0.0, 1)
    for yy in (-0.12, 0.12):
        Vx = np.c_[0.10 - Ve[:, 1], yy + Ve[:, 0] * np.cos(np.arctan2(Ve[:, 2], Ve[:, 0] + 1e-9)) * 0 + (Ve[:, 0] * 0), 0.27 + Ve[:, 2]]
        # exhaust tube along x
        a = np.arctan2(Ve[:, 2], np.where(np.abs(Ve[:, 0]) < 1e-9, 1e-9, Ve[:, 0]))
        r = np.hypot(Ve[:, 0], Ve[:, 2])
        Vx = np.c_[0.08 - Ve[:, 1], yy + r * np.cos(a), 0.27 + r * np.sin(a)]
        addflat('exhaust', Vx, orient(Vx, Fe, np.tile([0.0, yy, 0.27], (len(Fe), 1))))
    # light blades (glow is added in post by albedo key)
    zf = float(ZTOP(4.47)); addflat('headlight', *box(4.43, 4.50, -0.74, 0.74, zf - 0.035, zf - 0.012)[:2])
    zr = float(ZTOP(0.02)); addflat('taillight', *box(-0.012, 0.03, -0.86, 0.86, zr - 0.085, zr - 0.06)[:2])
    for nm, lst in flat.items():
        n0 = 0; Vs, Fs = [], []
        for V, F in lst: Vs.append(V); Fs.append(F + n0); n0 += len(V)
        V = np.vstack(Vs); F = np.vstack(Fs)
        tgt = 'paint' if nm == 'paint_flat' else nm
        put(tgt + ('_flat' if nm == 'paint_flat' else '') + ('' if nm=='paint_flat' else '_f'), V, F)
    return out


if __name__ == '__main__':
    p = car_parts(); print({k: (len(v[0]), len(v[1])) for k, v in p.items()})

