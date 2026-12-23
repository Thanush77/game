"""SALTLINE: the living things and the traffic, made as meshes ahead of the render (python3 shapes.py writes *.npz beside this file;
parts/p42_alive.py sets them out). Bodies are distance fields joined softly and skinned (marching cubes), so cloth, limbs and
skin run into each other as real ones do; vehicles are bodies lofted along their length, with the glass, seams, lamps and wheel
arches cut into the skin. Every mesh: x forward, z up, feet or wheels on z = 0, metres. Nothing here copies a real make."""
import numpy as np, os, sys, math
from skimage.measure import marching_cubes
HERE = os.path.dirname(os.path.abspath(__file__))
def V(*a): return np.array(a, np.float32)
# ------------------------------------------------------------------ distance fields
def cone(p, a, b, ra, rb, flat=None):
    """a round cone from a to b; flat: how much thinner it is front to back"""
    q = p
    if flat: q = p.copy(); q[..., 0] = (p[..., 0] - a[0]) / flat + a[0]; a = a.copy(); b = b.copy(); b[0] = (b[0] - a[0]) / flat + a[0]
    ab = b - a; t = np.clip(((q - a) @ ab) / (ab @ ab), 0, 1)
    return (np.linalg.norm(q - a - t[..., None] * ab, axis=-1) - (ra + (rb - ra) * t)) * (flat or 1)
def ell(p, c, r): 
    k = np.linalg.norm((p - c) / r, axis=-1); return (k - 1) * min(r)
def box(p, c, h, r=0.02):
    q = np.abs(p - c) - (np.array(h) - r); return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r
def smin(a, b, k): h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1); return b + (a - b) * h - k * h * (1 - h)
def smins(L, k):
    d = L[0]
    for e in L[1:]: d = smin(d, e, k)
    return d
def skin(parts, lo, hi, h):
    """parts: [(material, field(p))]; returns v, f, material of each face: the parts joined, each face told by the nearest part"""
    ax = [np.arange(lo[i], hi[i] + h, h, dtype=np.float32) for i in range(3)]
    P = np.stack(np.meshgrid(*ax, indexing='ij'), -1)
    D = np.stack([f(P) for _, f in parts]).astype(np.float32); d = D.min(0)
    v, f, _, _ = marching_cubes(d, 0.0, spacing=(h, h, h)); v = v + np.array(lo)
    c = v[f].mean(1).astype(np.float32); k = np.argmin(np.stack([fn(c[None])[0] for _, fn in parts]), 0)
    m = np.array([a for a, _ in parts])[k]
    return v.astype(np.float32), f.astype(np.int32), m.astype(np.int32)
# ------------------------------------------------------------------ people. materials: 0 skin 1 upper cloth 2 lower cloth 3 hair 4 shoes 5 hat
def person(leg=((0, 0), (0, 0)), arm=((0.05, 0.15), (0.05, 0.15)), out=(0.12, 0.12), lean=0.03, lower='trousers', head=None, sit=False, build=1.0, seed=0, turn=0.0, nod=0.0, h=0.0125, bag=False):
    """leg: (hip, knee) of left and right in radians, hip forward positive; arm: (shoulder, elbow) the same; out: arms away from the side"""
    rs = np.random.RandomState(seed); ph = rs.uniform(0, 6, 9)
    hipz = 0.93
    def dirx(a): return V(math.sin(a), 0, -math.cos(a))
    pel = V(0, 0, hipz); up = V(math.sin(lean), 0, math.cos(lean)); chest = pel + up * 0.36; neck = pel + up * 0.54; hd = neck + V(math.sin(lean + nod) * 0.115 + 0.018, 0, math.cos(lean + nod) * 0.115)
    J = {}
    for i, s in enumerate((1, -1)):
        hp = pel + V(0, 0.09 * s, -0.02); kn = hp + dirx(leg[i][0]) * 0.43; an = kn + dirx(leg[i][0] - leg[i][1]) * 0.41
        sh = pel + up * 0.485 + V(0, 0.185 * s, 0); o = out[i]
        d1 = V(math.sin(arm[i][0]) * math.cos(o), s * math.sin(o), -math.cos(arm[i][0]) * math.cos(o)); el = sh + d1 * 0.28
        d2 = V(math.sin(arm[i][0] + arm[i][1]) * math.cos(o * 0.5), s * math.sin(o * 0.5), -math.cos(arm[i][0] + arm[i][1]) * math.cos(o * 0.5)); wr = el + d2 * 0.25
        J[i] = (hp, kn, an, sh, el, wr, d2, leg[i][0] - leg[i][1])
    low = min(J[0][2][2], J[1][2][2]) - 0.075 if not sit else 0.0
    b = build
    def folds(p, a): return a * (np.sin(p[..., 2] * 41 + 9 * np.sin(p[..., 1] * 7 + ph[0]) + ph[1]) * 0.5 + np.sin(p[..., 2] * 23 - p[..., 1] * 31 + p[..., 0] * 17 + ph[2]) * 0.5)
    def body(p):
        L = [cone(p, neck - up * 0.03, hd, 0.062, 0.055)]
        for i in (0, 1):
            hp, kn, an, sh, el, wr, d2, la = J[i]
            L += [cone(p, sh, el, 0.046 * b, 0.038 * b), cone(p, el, wr, 0.038 * b, 0.026), cone(p, wr, wr + d2 * 0.09, 0.03, 0.026), cone(p, wr + d2 * 0.06, wr + d2 * 0.16, 0.022, 0.014)]
            L += [cone(p, hp, kn, 0.075 * b, 0.052 * b), cone(p, kn, an, 0.054 * b, 0.035)]
        return smins(L, 0.02)
    def headf(p):
        c, s_ = math.cos(turn), math.sin(turn); q = p - hd; q = np.stack([q[..., 0] * c + q[..., 1] * s_, -q[..., 0] * s_ + q[..., 1] * c, q[..., 2]], -1)
        L = [ell(q, V(-0.005, 0, 0.055), V(0.098, 0.077, 0.1)), ell(q, V(0.03, 0, -0.015), V(0.062, 0.055, 0.07)), ell(q, V(0.095, 0, 0.018), V(0.02, 0.014, 0.024)), ell(q, V(0.0, 0.078, 0.02), V(0.022, 0.01, 0.032)), ell(q, V(0.0, -0.078, 0.02), V(0.022, 0.01, 0.032))]
        return smins(L, 0.018), q
    def hair(p):
        d, q = headf(p); e = ell(q, V(-0.018, 0, 0.066), V(0.103, 0.085, 0.104)); cut = (0.055 - q[..., 2]) * 0.8 + q[..., 0] * 0.62; r = np.maximum(e, cut + 0.0)
        if head == 'bun': r = smin(r, ell(q, V(-0.125, 0, 0.04), V(0.045, 0.045, 0.045)), 0.02)
        if head == 'long': r = smin(r, cone(q, V(-0.07, 0, 0.05), V(-0.095, 0, -0.2), 0.07, 0.035), 0.03)
        return r + 0.002 * np.sin(q[..., 1] * 260)
    def hat(p):
        _, q = headf(p)
        if head == 'cap': return np.minimum(np.maximum(ell(q, V(-0.01, 0, 0.075), V(0.112, 0.092, 0.102)), 0.075 - q[..., 2]), np.maximum(ell(q, V(0.1, 0, 0.082), V(0.085, 0.07, 0.012)), -q[..., 0]))
        if head == 'helmet': return np.maximum(smin(ell(q, V(-0.012, 0, 0.055), V(0.138, 0.12, 0.13)), np.maximum(np.abs(q[..., 2] - 0.0) - 0.012, ell(q, V(-0.012, 0, 0.03), V(0.145, 0.127, 0.14))), 0.012), np.maximum(-0.045 - q[..., 2] + 0.35 * np.maximum(q[..., 0], 0), np.minimum(0.075 - q[..., 2], q[..., 0] - 0.06) * -1 * 0 + np.minimum(q[..., 0] - 0.055, 0.07 - q[..., 2])))
        r = np.linalg.norm(q[..., :2], axis=-1); brim = np.maximum(np.abs(q[..., 2] - 0.095 + 0.12 * np.maximum(r - 0.1, 0) + 0.01 * np.sin(3 * np.arctan2(q[..., 1], q[..., 0]))) - 0.0095, r - 0.2)      # straw hat
        return smin(brim, np.maximum(ell(q, V(0, 0, 0.09), V(0.108, 0.095, 0.105)), 0.09 - q[..., 2]), 0.012)
    def shirt(p):
        L = [cone(p, pel + up * 0.02, chest, 0.125 * b, 0.15 * b, 0.7), cone(p, chest + V(0, 0.06, 0), chest + up * 0.1 + V(0, 0.11, 0), 0.13 * b, 0.085, 0.72), cone(p, chest + V(0, -0.06, 0), chest + up * 0.1 + V(0, -0.11, 0), 0.13 * b, 0.085, 0.72), cone(p, neck - up * 0.08, neck - up * 0.03, 0.085, 0.06)]
        for i in (0, 1): sh, el = J[i][3], J[i][4]; L.append(cone(p, sh - V(0, 0.02 * (1 - 2 * i), 0), sh + (el - sh) * 0.62, 0.057 * b, 0.061 * b))
        d = smins(L, 0.05) - 0.008; dist = (p - pel) @ up
        hem = np.minimum(*[cone(p, pel - up * 0.1 + V(0, 0.055 * q, 0), pel + up * 0.1 + V(0, 0.03 * q, 0), 0.15 * b, 0.13 * b, 0.86) for q in (1, -1)]); d = d if lower == 'skirt' else smin(d, hem, 0.05)
        return np.maximum(d + folds(p, 0.0055), -(dist + 0.1))
    def lowerf(p):
        if lower == 'skirt':
            k0, k1 = (J[0][1] + J[1][1]) / 2, (J[0][2] + J[1][2]) / 2; w0 = abs(J[0][1][0] - J[1][1][0]) / 2; w1 = abs(J[0][2][0] - J[1][2][0]) / 2
            d = smins([cone(p, pel + up * 0.04, k0, 0.17, 0.16 + w0 * 0.7, 0.85), cone(p, k0, k1 + V(0, 0, 0.1), 0.155 + w0 * 0.7, 0.17 + w1 * 0.6, 0.9)], 0.06)
            a_ = np.arctan2(p[..., 1], p[..., 0] - k0[0]); d = d + 0.009 * np.sin(a_ * 11 + 1.5 * np.sin(p[..., 2] * 6)) * np.clip((hipz - p[..., 2]) * 2, 0, 1); return np.maximum(d, low + 0.2 - p[..., 2])
        L = [cone(p, pel + V(0, 0.03, 0), pel + V(0, -0.03, 0), 0.128 * b, 0.128 * b, 0.8)]
        for i in (0, 1):
            hp, kn, an = J[i][:3]
            if lower == 'shorts': L.append(cone(p, hp, hp + (kn - hp) * 0.93, 0.094 * b, 0.09 * b))
            else: L += [cone(p, hp, kn, 0.092 * b, 0.07 * b), cone(p, kn, an + V(0, 0, 0.03), 0.07 * b, 0.068)]
        d = smins(L, 0.035)
        for i in (0, 1):                                           # creases gather at the knee and pile up over the shoe
            kn, an = J[i][1], J[i][2]
            if lower != 'shorts': w = np.exp(-((p - an) ** 2).sum(-1) / 0.02) + 0.7 * np.exp(-((p - kn) ** 2).sum(-1) / 0.012); d = d + 0.007 * w * np.sin(p[..., 2] * 120 + p[..., 0] * 30)
        return d + folds(p, 0.005)
    def shoes(p):
        L = []
        for i in (0, 1):
            an, la = J[i][2], (J[i][7] if not sit else 0); f = V(math.cos(la), 0, math.sin(la)); dn = V(math.sin(la), 0, -math.cos(la)); L += [cone(p, an + dn * 0.035 - f * 0.03, an + dn * 0.045 + f * 0.13, 0.042, 0.032)]
        return np.minimum(L[0], L[1])
    parts = [(0, lambda p: smin(body(p), headf(p)[0], 0.015)), (1, shirt), (2, lowerf), (4, shoes), (3, hair)]
    if head in ('cap', 'straw', 'helmet'): parts.append((5, hat))
    if bag:                                                          # a bag on the back, its strap over one shoulder
        bc = chest - V(0.205 * b, -0.02, 0.05); parts.append((6, lambda p: smin(box(p, bc, (.075, .13, .165), .05), box(p, bc - V(.07, 0, .05), (.03, .1, .08), .03), .02) + .004 * np.sin(p[..., 2] * 70)))
        parts.append((6, lambda p: np.minimum(*[np.maximum(np.abs(shirt(p) - 0.006) - 0.007, np.abs(p[..., 1] - q * 0.105) - 0.022) + np.maximum(chest[2] - 0.12 - p[..., 2], 0) for q in (1, -1)])))
    allp = np.array([x for i in J for x in J[i][:6]] + [hd, pel]); lo = allp.min(0) - 0.24; hi = allp.max(0) + 0.27; lo[0] -= 0.12 if bag else 0
    v, f, m = skin(parts, lo, hi, h); v[:, 2] -= v[:, 2].min()
    return v, f, m
# ------------------------------------------------------------------ beasts. materials: 0 coat 1 dark 2 pale
def beast(kind, pose=0.0, h=0.012):
    c = []
    if kind == 'dog':
        c = [(0, lambda p: smins([cone(p, V(-.24, 0, .46), V(.2, 0, .47), .098, .125), cone(p, V(.2, 0, .47), V(.36, 0, .62), .1, .068), ell(p, V(.42, 0, .665), V(.085, .062, .068)), cone(p, V(.46, 0, .645), V(.57, 0, .625), .04, .028), cone(p, V(.4, .045, .70), V(.37, .075, .77), .026, .008), cone(p, V(.4, -.045, .70), V(.37, -.075, .77), .026, .008), cone(p, V(-.3, 0, .5), V(-.44, .02, .6), .03, .018), cone(p, V(-.44, .02, .6), V(-.45, .05, .72), .018, .01)] + sum([[cone(p, V(.17, s * .065, .42), V(.16 + d, s * .07, .22), .055, .03), cone(p, V(.16 + d, s * .07, .22), V(.17 + d, s * .07, .03), .028, .021), cone(p, V(-.24, s * .06, .42), V(-.21 - d, s * .07, .25), .075, .035), cone(p, V(-.21 - d, s * .07, .25), V(-.29 - d, s * .07, .17), .032, .024), cone(p, V(-.29 - d, s * .07, .17), V(-.27 - d, s * .07, .03), .022, .02)] for s, d in ((1, .03), (-1, -.03))], []), .03) + .001 * np.sin(p[..., 0] * 90 + p[..., 2] * 40)), (1, lambda p: ell(p, V(.592, 0, .632), V(.016, .017, .013)))]; lo, hi = (-.55, -.2, -.02), (.66, .2, .84)
    if kind == 'doglying':
        c = [(0, lambda p: smins([cone(p, V(-.25, 0, .12), V(.2, 0, .13), .115, .12), cone(p, V(.2, 0, .14), V(.36, .02, .13), .09, .065), ell(p, V(.43, .03, .1), V(.085, .062, .065)), cone(p, V(.46, .03, .085), V(.58, .035, .06), .04, .028), cone(p, V(.4, .08, .13), V(.36, .13, .11), .026, .012), cone(p, V(.4, -.02, .15), V(.36, -.05, .17), .026, .01), cone(p, V(-.3, 0, .08), V(-.52, .12, .025), .03, .012), cone(p, V(.15, .1, .07), V(.33, .22, .03), .045, .02), cone(p, V(.15, -.1, .06), V(.42, -.13, .025), .045, .02), cone(p, V(-.25, .1, .08), V(-.1, .24, .035), .07, .028), cone(p, V(-.1, .24, .035), V(-.3, .3, .02), .026, .018)], .03) + .001 * np.sin(p[..., 0] * 90 + p[..., 1] * 60)), (1, lambda p: ell(p, V(.598, .036, .065), V(.014, .017, .013)))]; lo, hi = (-.62, -.24, -.02), (.68, .36, .32)
    if kind == 'goat':
        g = pose
        nk = V(.42 + .1 * g, 0, .78 - .5 * g); hd = V(.54 + .1 * g, 0, .83 - .68 * g)
        c = [(0, lambda p: smins([cone(p, V(-.25, 0, .55), V(.2, 0, .55), .135, .14), cone(p, V(.22, 0, .6), nk, .1, .06), cone(p, nk, hd, .058, .05), cone(p, hd, hd + V(.12, 0, -.07), .05, .03), cone(p, hd + V(-.02, .04, 0), hd + V(-.05, .13, -.05), .022, .012), cone(p, hd + V(-.02, -.04, 0), hd + V(-.05, -.13, -.05), .022, .012), cone(p, hd + V(.09, 0, -.1), hd + V(.07, 0, -.17), .014, .004), cone(p, V(-.36, 0, .62), V(-.43, 0, .69), .024, .012)] + sum([[cone(p, V(.17, s * .08, .48), V(.18 + d, s * .085, .27), .055, .03), cone(p, V(.18 + d, s * .085, .27), V(.17 + d, s * .085, .05), .025, .019), cone(p, V(-.26, s * .08, .48), V(-.26 - d, s * .09, .28), .075, .03), cone(p, V(-.26 - d, s * .09, .28), V(-.29 - d, s * .09, .05), .024, .019)] for s, d in ((1, .04), (-1, -.03))], []), .03) + .0012 * np.sin(p[..., 2] * 60 + p[..., 0] * 80)),
             (1, lambda p: np.minimum.reduce([cone(p, hd + V(-.03, s * .025, .03), hd + V(-.09, s * .04, .14), .014, .007) for s in (1, -1)] + [cone(p, hd + V(-.09, s * .04, .14), hd + V(-.16, s * .055, .16), .008, .004) for s in (1, -1)] + [cone(p, V(x, s * y, .035), V(x + .01, s * y, .015), .023, .024) for s in (1, -1) for x, y in (((.17 + .04 * (s > 0) - .03 * (s < 0)), .085), ((-.29 - .04 * (s > 0) + .03 * (s < 0)), .09))]))]; lo, hi = (-.5, -.26, -.03), (.86, .26, 1.05)
    if kind == 'hen':
        c = [(0, lambda p: smins([ell(p, V(0, 0, .2), V(.13, .085, .09)), cone(p, V(.08, 0, .24), V(.13, 0, .345), .055, .028), ell(p, V(.14, 0, .36), V(.032, .024, .028)), cone(p, V(-.1, 0, .23), V(-.2, 0, .33), .055, .025)], .03) + .001 * np.sin(p[..., 0] * 130)), (1, lambda p: np.minimum(cone(p, V(.165, 0, .355), V(.192, 0, .348), .01, .003), np.minimum.reduce([cone(p, V(.01, s * .035, .12), V(.02, s * .04, .01), .009, .007) for s in (1, -1)] + [cone(p, V(-.02, s * .04, .008), V(.06, s * .045, .008), .007, .006) for s in (1, -1)]))), (2, lambda p: np.maximum(ell(p, V(.145, 0, .392), V(.032, .007, .02)), -.0) if False else np.minimum(ell(p, V(.145, 0, .392), V(.03, .008, .02)), ell(p, V(.165, 0, .325), V(.012, .008, .02))))]; lo, hi = (-.26, -.12, -.01), (.22, .12, .44); h = .007
    if kind == 'egret':
        c = [(2, lambda p: smins([ell(p, V(0, 0, .48), V(.17, .07, .085)), cone(p, V(.12, 0, .52), V(.2, 0, .64), .045, .024), cone(p, V(.2, 0, .64), V(.13, 0, .74), .023, .018), cone(p, V(.13, 0, .74), V(.17, 0, .84), .018, .018), ell(p, V(.19, 0, .85), V(.04, .02, .021)), cone(p, V(-.13, 0, .46), V(-.25, 0, .41), .045, .01)], .025)), (1, lambda p: np.minimum.reduce([cone(p, V(.0, s * .03, .42), V(-.02 + .03 * s, s * .035, .2), .011, .009) for s in (1, -1)] + [cone(p, V(-.02 + .03 * s, s * .035, .2), V(.01, s * .04, .008), .009, .007) for s in (1, -1)] + [cone(p, V(-.03, s * .04, .008), V(.09, s * .05, .008), .008, .005) for s in (1, -1)])), (0, lambda p: cone(p, V(.22, 0, .85), V(.32, 0, .835), .01, .003))]; lo, hi = (-.3, -.12, -.01), (.36, .12, .92); h = .0075
    if kind == 'crow':
        c = [(1, lambda p: smins([ell(p, V(0, 0, .15), V(.13, .06, .062)), ell(p, V(.12, 0, .215), V(.045, .033, .034)), cone(p, V(.07, 0, .17), V(.11, 0, .21), .045, .03), cone(p, V(-.1, 0, .14), V(-.24, 0, .1), .04, .014), cone(p, V(.15, 0, .21), V(.21, 0, .2), .015, .004)], .025)), (0, lambda p: np.minimum.reduce([cone(p, V(.0, s * .02, .1), V(.01, s * .03, .006), .007, .006) for s in (1, -1)]))]; lo, hi = (-.28, -.09, -.01), (.24, .09, .28); h = .006
    return skin(c, lo, hi, h)
# ------------------------------------------------------------------ vehicles. materials: 0 paint 1 glass 2 dark 3 lamp front 4 lamp rear 5 second paint 6 tyre 7 rim 8 amber
def lathe(prof, n=40, mats=None):
    """prof: [(radius, y)] turned round the y axis"""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); v = np.array([[r * math.cos(t), y, r * math.sin(t)] for r, y in prof for t in a], np.float32); f = []; m = []
    for i in range(len(prof) - 1):
        for j in range(n): k = (j + 1) % n; f += [[i * n + j, i * n + k, (i + 1) * n + k], [i * n + j, (i + 1) * n + k, (i + 1) * n + j]]; m += [mats[i]] * 2
    return v, np.array(f, np.int32), np.array(m, np.int32)
def wheel(R=0.31, w=0.19, spokes=5):
    h = w / 2; r = R * 0.64
    v, f, m = lathe([(0.0, h * .55), (R * .16, h * .6), (R * .2, h * .35), (r * .8, h * .2), (r * .92, h * .75), (r, h * .9), (r * 1.05, h * .98), (R * .86, h * 1.08), (R * .96, h * .9), (R, h * .6), (R, -h * .6), (R * .96, -h * .9), (R * .86, -h * 1.08), (r, -h * .9), (0.0, -h * .6)], 60, [7, 7, 7, 7, 7, 7, 6, 6, 6, 6, 6, 6, 6, 2])
    c = v[f].mean(1); a = np.arctan2(c[:, 2], c[:, 0]); rr = np.hypot(c[:, 0], c[:, 2]); hole = (rr > R * .24) & (rr < r * .8) & (np.cos(a * spokes) > .15) & (c[:, 1] > 0); m[hole] = 2       # between the spokes: the dark of the brake
    return v, f, m
def loft(L, zt, zb, wd, mat, rt=0.12, rb=0.1, tum=0.1, belt=0.95, nose=0.14, nx=300, ns=170, wedge=None):
    """a body from x = -L/2 to L/2: zt(x), zb(x) its roof and floor line, wd(x) half width at the belt; the sides lean in by tum a metre above the belt"""
    xs = np.linspace(-1, 1, nx); xs = np.sign(xs) * (1 - (1 - np.abs(xs)) ** 1.25) * L / 2; P = []
    for x in xs:
        e = (L / 2 - abs(x)) / nose; k = math.sqrt(max(0.0, 1 - (1 - min(1, e)) ** 2)) if e < 1 else 1.0
        t, b, w = zt(x), zb(x), wd(x); mid = b + 0.42 * (t - b); t = mid + (t - mid) * (0.55 + 0.45 * k); b = mid + (b - mid) * (0.6 + 0.4 * k); w = w * (0.74 + 0.26 * k)
        s = np.linspace(0, 1, ns); hh = max(t - b, 0.02); per = hh + w; q = s * per * 2                    # right side up, over the roof, left side down
        y = np.where(q < hh, w, np.where(q < hh + 2 * w, w - (q - hh), -w)); z = np.where(q < hh, b + q, np.where(q < hh + 2 * w, t, t - (q - hh - 2 * w)))
        # round the corners: push toward a superellipse there
        Rt = min(rt, hh * .5, w * .6); Rb = min(rb, hh * .4)
        ay = np.abs(y); cy, cz = w - Rt, t - Rt; m1 = (ay > cy) & (z > cz); dy, dz = ay - cy, z - cz; n = np.maximum(np.hypot(dy, dz), 1e-6); mx = np.maximum(dy, dz); ay = np.where(m1, cy + dy / n * mx, ay); z = np.where(m1, cz + dz / n * mx, z)
        cy, cz = w - Rb, b + Rb; m2 = (ay > cy) & (z < cz); dy, dz = ay - cy, cz - z; n = np.maximum(np.hypot(dy, dz), 1e-6); mx = np.maximum(dy, dz); ay = np.where(m2, cy + dy / n * mx, ay); z = np.where(m2, cz - dz / n * mx, z)
        ay = ay - tum * np.maximum(z - belt, 0) * ay / w - 0.12 * np.maximum(b + .3 - z, 0) * ay / w * 0.5 + 0.018 * np.exp(-((z - belt + .12) / .1) ** 2) * (ay > w * .7)
        P.append(np.stack([np.full(ns, x), np.sign(y) * ay, z], -1))
    P = np.array(P, np.float32); v = P.reshape(-1, 3); I = np.arange(nx * ns).reshape(nx, ns); a, b_, c, d = I[:-1, :-1], I[1:, :-1], I[1:, 1:], I[:-1, 1:]
    q = np.stack([a, b_, c, d], -1).reshape(-1, 4); ce = v[q].mean(1); n = np.cross(v[q[:, 2]] - v[q[:, 0]], v[q[:, 3]] - v[q[:, 1]]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); fl = np.sign((n[:, 1] * ce[:, 1] + n[:, 2] * (ce[:, 2] - .8)).mean()); n = n * fl
    m = mat(ce, n); cap = []
    for row, sg in ((0, -1), (nx - 1, 1)):                                      # end caps, and the floor
        r = v[I[row]]; c0 = r.mean(0); prev = I[row]                              # rings, so the lamps, grille and plate cut into the end keep their shape
        for q_ in list(np.linspace(1, 0, 26)[1:-1]) + [0.02]:
            k = len(v); v = np.vstack([v, c0 + (r - c0) * q_ + V(sg * .012 * (1 - q_ * q_), 0, 0)]); cur = np.arange(k, k + ns); nx_ = np.roll(np.arange(ns), -1)
            cap += [x[::sg] for x in np.stack([prev, prev[nx_], cur[nx_]], -1)] + [x[::sg] for x in np.stack([prev, cur[nx_], cur], -1)]; prev = cur
    f = np.vstack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); f = f[:, ::-1] if fl < 0 else f; cap = np.array(cap, np.int32); cc = v[cap].mean(1); cm = mat(cc, np.repeat([[1.0, 0, 0]], len(cc), 0) * np.sign(cc[:, :1]))
    fb = np.stack([np.r_[I[:-1, 0]], np.r_[I[1:, 0]], np.r_[I[1:, -1]]], -1); fc = np.stack([I[:-1, 0], I[1:, -1], I[:-1, -1]], -1); fl_ = np.vstack([fb, fc])
    return v, np.vstack([f, cap, fl_]).astype(np.int32), np.r_[m, m, cm, np.full(len(fl_), 2)].astype(np.int32)
def rrect(u, v, u0, u1, v0, v1, r=0.06): q = np.stack([np.abs(u - (u0 + u1) / 2) - (u1 - u0) / 2 + r, np.abs(v - (v0 + v1) / 2) - (v1 - v0) / 2 + r]); return np.hypot(*np.maximum(q, 0)) + np.minimum(q.max(0), 0) - r
def join(L):
    vs, fs, ms, n = [], [], [], 0
    for v, f, m in L: vs.append(v); fs.append(f + n); ms.append(m); n += len(v)
    return np.vstack(vs).astype(np.float32), np.vstack(fs).astype(np.int32), np.concatenate(ms).astype(np.int32)
def move(o, t=(0, 0, 0), flip=False, rx=0, ry=0, rz=0, s=1.0):
    v, f, m = o; v = v * s
    if flip: v = v * V(1, -1, 1); f = f[:, ::-1]
    for ax, a in ((0, rx), (1, ry), (2, rz)):
        if a: c, sn = math.cos(a), math.sin(a); i, j = [(1, 2), (2, 0), (0, 1)][ax]; w = v.copy(); w[:, i] = v[:, i] * c - v[:, j] * sn; w[:, j] = v[:, i] * sn + v[:, j] * c; v = w
    return v + V(*t), f, m
def bx(c, h, mat, r=0.0):
    c = np.array(c, float); h = np.array(h, float) / 2; v = np.array([[x, y, z] for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]) * h + c
    f = [[0, 2, 3], [0, 3, 1], [4, 5, 7], [4, 7, 6], [0, 1, 5], [0, 5, 4], [2, 6, 7], [2, 7, 3], [0, 4, 6], [0, 6, 2], [1, 3, 7], [1, 7, 5]]
    return v.astype(np.float32), np.array(f, np.int32), np.full(12, mat, np.int32)
def tube(a, b, r, mat, n=10):
    a, b = np.array(a, float), np.array(b, float); d = b - a; L = np.linalg.norm(d); d /= L; u = np.cross(d, [0, 0, 1.0] if abs(d[2]) < .9 else [1.0, 0, 0]); u /= np.linalg.norm(u); w = np.cross(d, u); t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ring = np.cos(t)[:, None] * u + np.sin(t)[:, None] * w; v = np.vstack([a + ring * r, b + ring * r]); f = []
    for j in range(n): k = (j + 1) % n; f += [[j, k, n + k], [j, n + k, n + j]]
    return v.astype(np.float32), np.array(f, np.int32), np.full(len(f), mat, np.int32)
I_ = lambda x, X, Y: float(np.interp(x, X, Y))
def smooth(X, Y, s=0.05):
    g = np.linspace(X[0], X[-1], 600); y = np.interp(g, X, Y); k = np.exp(-(np.linspace(-3, 3, 61) ** 2) / 2); w = max(1e-4, s / (g[1] - g[0]) / 10); t = np.arange(-30, 31) * w; yy = sum(np.interp(g + tt * (g[1] - g[0]), g, y) * kk for tt, kk in zip(t, k)) / k.sum(); return lambda x: float(np.interp(x, g, yy))
def arches(xw, R, base, zc): return lambda x: max([base(x)] + [zc + math.sqrt(max(0, R * R - (x - a) ** 2)) if abs(x - a) < R else -9 for a in xw])
def front(x, z, w):
    """what is fixed on a front: a bumper that stands off the body, a plate, wipers lie elsewhere"""
    o = [skin([(2, lambda p: np.maximum(box(p, V(0, 0, 0), (.085, w, .075), .045), -(ell(p, V(-1.1, 0, 0), V(1.12, w * 1.7, 9.0)))) )], (-.12, -w - .05, -.12), (.12, w + .05, .12), .012)]
    return [move(o[0], (x, 0, z)), bx((x + .09, 0, z + .01), (.012, .46, .105), 5), bx((x + .097, 0, z + .01), (.004, .36, .05), 2)]
def cabin(x, seats=((.34, 1), (-.34, 1)), floor=.45, back=-.28):
    o = [bx((x + .1, 0, floor - .02), (1.1, 1.3, .04), 2)]
    for y, _ in seats: o += [skin([(2, lambda p: smins([box(p, V(back, 0, .62), (.06, .23, .32), .05), box(p, V(0, 0, .27), (.26, .23, .08), .06), box(p, V(back - .01, 0, 1.02), (.045, .12, .08), .04)], .04))], (back - .15, -.3, .1), (.35, .3, 1.2), .025)]; o[-1] = move(o[-1], (x, y, floor))
    o += [bx((x + .72, 0, floor + .5), (.2, 1.3, .2), 2), move(lathe([(.175, .012), (.195, 0), (.175, -.012), (.17, 0), (.175, .012)], 26, [2, 2, 2, 2]), (x + .5, .34, floor + .62), rz=math.pi / 2, ry=0)]
    return o
def luggage(x0, x1, z, w, seed=1):
    rs = np.random.RandomState(seed); o = []; x = x0
    while x < x1 - .3:
        l = rs.uniform(.34, .62); y = -w
        while y < w - .2:
            d = rs.uniform(.3, .55); hh = rs.uniform(.09, .2); mt = int(rs.choice([9, 10, 5, 2])); q = rs.uniform(0, 6)
            f = (lambda l, d, hh, q: lambda p: box(p, V(0, 0, 0), (l / 2 - .02, d / 2 - .015, hh), min(.05, hh * .6)) + .006 * np.sin(p[..., 0] * 19 + q) * np.sin(p[..., 1] * 15 + q))(l, d, hh, q)
            o.append(move(skin([(mt, f)], (-l / 2 - .06, -d / 2 - .06, -hh - .06), (l / 2 + .06, d / 2 + .06, hh + .06), .022), (x + l / 2, y + d / 2, z + hh), rz=rs.uniform(-.1, .1))); y += d
        x += l
    for k in range(3): xx = x0 + .25 + k * (x1 - x0 - .4) / 2; o += [tube((xx, -w - .02, z), (xx + .04, -w * .5, z + .38), .008, 2, 5), tube((xx + .04, -w * .5, z + .38), (xx, w * .5, z + .37), .008, 2, 5), tube((xx, w * .5, z + .37), (xx, w + .02, z), .008, 2, 5)]
    return o
def van():
    L = 4.3; zt = smooth([-2.15, -2.05, -1.6, 0.9, 1.25, 1.95, 2.1, 2.15], [1.72, 1.86, 1.93, 1.93, 1.8, 1.02, .9, .84], .1); zb = arches((-1.3, 1.36), .36, smooth([-2.15, -2, 2, 2.15], [.42, .3, .26, .36], .06), .3)
    def mat(c, n):
        x, y, z = c.T; m = np.zeros(len(c), int); side = (np.abs(n[:, 1]) > .6)
        for a, b, r in ((-1.92, -1.12, .05), (-1.05, -.1, .05), (.0, .82, .05)): m[side & (rrect(x, z, a, b, 1.06, 1.66, r) < 0)] = 1
        m[side & (rrect(x + (z - 1.06) * .55, z, .88, 1.5, 1.06, 1.6, .05) < 0)] = 1
        m[(x > 1.05) & (n[:, 0] > .3) & (rrect(y, z, -.68, .68, 1.08, 1.74, .08) < 0)] = 1
        m[(x < -2.0) & (rrect(y, z, -.66, .66, 1.1, 1.68, .08) < 0)] = 1
        s2 = side & (z > .42) & (z < 1.72)
        for a in (-1.085, -.05, .85): m[s2 & (np.abs(x - a) < .009)] = 2
        m[s2 & (np.abs(z - .46) < .012) & (np.abs(x) < 1.0)] = 2; m[s2 & (np.abs(z - .99) < .009) & (x > -2.0) & (x < -.1)] = 2
        f = x > 1.9; m[f & (rrect(np.abs(y), z, .44, .74, .66, .85, .05) < .016)] = 2; m[f & (rrect(np.abs(y), z, .44, .74, .66, .85, .05) < 0)] = 3; m[f & (rrect(y, z, -.36, .36, .66, .8, .03) < 0) & (np.sin(z * 150) > -.3)] = 2; m[f & (z < .5)] = 2; m[f & (rrect(np.abs(y), z, .5, .7, .55, .6, .02) < 0)] = 8
        r = x < -2.0; m[r & (rrect(np.abs(y), z, .62, .78, .62, 1.02, .03) < 0)] = 4; m[r & (z < .5)] = 2; m[r & (rrect(y, z, -.24, .24, .66, .8, .02) < 0)] = 5
        m[n[:, 2] < -.6] = 2; m[side & (z < .45) & (z > .36)] = 2
        return m
    o = [loft(L, zt, zb, lambda x: .81, mat, rt=.14, tum=.13, belt=1.0, nose=.22)]
    for s in (1, -1): o += [move(bx((0, 0, 0), (.08, .17, .24), 2), (1.42, s * .97, 1.14)), tube((1.36, s * .8, 1.06), (1.42, s * .92, 1.1), .018, 2)]
    for a, b in ((1.6, .28), (1.6, -.3)): o.append(tube((1.62, b, 1.09), (1.42, b + .42, 1.27), .009, 2, 5))
    o += [bx((0, 0, 1.96), (2.4, 1.1, .02), 2)] if False else [tube((-1.7, y, 2.0), (.6, y, 2.0), .014, 2, 6) for y in (-.5, .5)] + [tube((x, -.5, 2.0), (x, .5, 2.0), .012, 2, 6) for x in np.linspace(-1.7, .6, 7)] + [tube((x, y, 1.9), (x, y, 2.0), .012, 2, 6) for x in (-1.7, -.5, .6) for y in (-.5, .5)]
    o += front(2.12, .43, .74) + cabin(.72, back=-.26) + luggage(-1.6, .5, 2.02, .5)
    return join(o), [(-1.3, .7), (1.36, .7)], .3
def hatch():
    L = 3.72; zt = smooth([-1.86, -1.8, -1.45, -1.0, .15, .92, 1.72, 1.86], [.98, 1.12, 1.4, 1.5, 1.5, .99, .86, .66], .1); zb = arches((-1.16, 1.18), .335, smooth([-1.86, -1.7, 1.7, 1.86], [.42, .24, .22, .36], .06), .28)
    def mat(c, n):
        x, y, z = c.T; m = np.zeros(len(c), int); side = np.abs(n[:, 1]) > .5; top = np.array([zt(a) for a in np.linspace(-1.86, 1.86, 500)]); tz = np.interp(x, np.linspace(-1.86, 1.86, 500), top)
        w = side & (z > .97) & (z < np.minimum(1.4, tz - .085)) & (x > -1.38) & (x < .74); m[w] = 1; m[w & ((np.abs(x + .42) < .035) | (np.abs(x + 1.1) < .02))] = 2
        m[(n[:, 0] > .35) & (x > .1) & (x < .86) & (z > 1.0) & (np.abs(y) < .58)] = 1; m[(n[:, 0] < -.35) & (x < -1.0) & (z > 1.04) & (z < 1.42) & (np.abs(y) < .56)] = 1
        s2 = side & (z > .34) & (z < .96)
        for a in (-.44, .66): m[s2 & (np.abs(x - a) < .008)] = 2
        m[s2 & (np.abs(x + 1.05 - (z - .6) * .3) < .008) & (z > .62)] = 2
        for a in (-.3, -.98): m[side & (rrect(x, z, a - .09, a + .09, .845, .875, .012) < 0)] = 2
        f = x > 1.55; m[f & (rrect(np.abs(y) + (1.86 - x) * .3, z, .46, .8, .62, .76, .05) < 0)] = 3; m[f & (rrect(y, z, -.42, .42, .36, .52, .05) < 0)] = 2; m[f & (rrect(y, z, -.3, .3, .63, .7, .03) < 0)] = 2; m[f & (rrect(y, z, -.22, .22, .53, .62, .01) < 0)] = 5
        r = x < -1.72; m[r & (rrect(np.abs(y), z, .52, .76, .72, .94, .04) < 0)] = 4; m[r & (rrect(y, z, -.24, .24, .7, .81, .01) < 0)] = 5; m[r & (z < .44)] = 2
        m[n[:, 2] < -.6] = 2; return m
    o = [loft(L, zt, zb, lambda x: .8 - .05 * max(0, abs(x) - 1.2), mat, rt=.13, tum=.3, belt=.93, nose=.2)]
    for s in (1, -1): o += [move(bx((0, 0, 0), (.1, .17, .11), 0), (.62, s * .92, 1.02)), tube((.62, s * .74, .97), (.62, s * .86, 1.0), .02, 2)]
    o += cabin(.12, floor=.24, back=-.27) + cabin(-.72, floor=.24, back=-.25)[1:3]
    return join(o), [(-1.16, .7), (1.18, .7)], .285
def pickup():
    L = 1.9; zt = smooth([-.95, -.9, .1, .35, .8, .95], [1.7, 1.78, 1.78, 1.68, .98, .8], .08); zb = arches((.42,), .36, lambda x: .36, .3)
    def mat(c, n):
        x, y, z = c.T; m = np.zeros(len(c), int); side = np.abs(n[:, 1]) > .5
        m[side & (rrect(x + (z - 1.03) * .3, z, -.62, .42, 1.03, 1.55, .05) < 0)] = 1; m[(n[:, 0] > .3) & (x > .25) & (z > 1.05) & (z < 1.62) & (np.abs(y) < .64)] = 1; m[(x < -.88) & (rrect(y, z, -.5, .5, 1.08, 1.55, .05) < 0)] = 1
        for a in (-.72, .5): m[side & (np.abs(x - a) < .008) & (z > .5) & (z < 1.6)] = 2
        f = x > .75; m[f & (rrect(np.abs(y), z, .46, .72, .68, .86, .04) < .016)] = 2; m[f & (rrect(np.abs(y), z, .46, .72, .68, .86, .04) < 0)] = 3; m[f & (rrect(np.abs(y), z, .5, .7, .57, .62, .02) < 0)] = 8; m[f & (rrect(y, z, -.38, .38, .68, .82, .02) < 0)] = 2; m[f & (z < .52)] = 2; m[side & (rrect(x, z, -.55, -.38, .92, .95, .01) < 0)] = 2; m[n[:, 2] < -.6] = 2; return m
    o = [move(loft(L, zt, zb, lambda x: .78, mat, rt=.17, tum=.2, belt=1.0, nose=.24, nx=200), (1.25, 0, 0)), bx((-.85, 0, .5), (2.9, .7, .16), 2)]
    o += [bx((-.95, 0, .74), (2.5, 1.62, .06), 5)] + [bx((-.95, s * .8, .95), (2.5, .04, .4), 0) for s in (1, -1)] + [bx((-2.18, 0, .95), (.04, 1.6, .4), 0), bx((.28, 0, 1.15), (.05, 1.6, .85), 0)]
    o += [bx((x, s * .83, .95), (.05, .03, .42), 0) for s in (1, -1) for x in np.linspace(-2.1, .2, 7)] + [bx((-2.2, s * .66, .62), (.05, .2, .1), 4) for s in (1, -1)] + [bx((-2.21, 0, .62), (.02, .44, .11), 5)]
    rs = np.random.RandomState(4)
    for k in range(3):                                                          # the load: sacks in rows, two crates and a drum
        for j in range(2):
            for l in range(2 if k < 2 else 1):
                e = lambda p, s_=rs.uniform(0, 6): box(p, V(0, 0, 0), (.31, .36, .115), .1) + .012 * np.sin(p[..., 0] * 17 + s_) * np.sin(p[..., 1] * 13)
                o.append(move(skin([(9, e)], (-.4, -.45, -.2), (.4, .45, .2), .03), (-1.8 + k * .64, -.4 + j * .8 + rs.uniform(-.03, .03), .9 + l * .21), rz=rs.uniform(-.1, .1)))
    o += [move(bx((0, 0, 0), (.5, .7, .36), 10), (-.15, -.35, .96), rz=.08), move(bx((0, 0, 0), (.5, .7, .36), 10), (-.15, -.33, 1.33), rz=-.05), move(lathe([(0, .44), (.29, .44), (.29, -.44), (0, -.44)], 28, [5, 5, 5]), (-.15, .42, 1.22), rx=math.pi / 2)]
    for s in (1, -1): o += [move(bx((0, 0, 0), (.06, .16, .26), 2), (1.62, s * .95, 1.18)), tube((1.6, s * .76, 1.08), (1.62, s * .9, 1.15), .018, 2)]
    o += front(2.17, .46, .72) + cabin(.9, back=-.27); o += [tube((1.86, b, 1.05), (1.66, b + .4, 1.24), .009, 2, 5) for b in (.22, -.34)]
    return join(o), [(-1.2, .66), (1.67, .68)], .3
def rickshaw():
    zt = smooth([-1.3, -1.22, -.7, .55, .8, 1.12, 1.3], [1.15, 1.45, 1.72, 1.7, 1.55, .95, .62], .1); zb = arches((-.85,), .28, smooth([-1.3, -1.1, .5, 1.0, 1.3], [.45, .3, .28, .38, .5], .06), .24); W = smooth([-1.3, -.9, .3, 1.0, 1.3], [.6, .66, .62, .4, .24], .1)
    def mat(c, n):
        x, y, z = c.T; m = np.zeros(len(c), int); m[z > .92] = 5; side = np.abs(n[:, 1]) > .4
        m[side & (rrect(x, z, -.5, .62, .5, 1.45, .1) < 0) & (x + (z - .5) * .15 < .62)] = 2; m[side & (rrect(x, z, -.5, .1, .28, .62, .02) < 0)] = 0        # the open side: what is inside lies in the dark
        m[(n[:, 0] > .3) & (x > .5) & (z > .98) & (z < 1.52) & (np.abs(y) < .42)] = 1; m[(x < -1.0) & (rrect(y, z, -.3, .3, 1.12, 1.38, .05) < 0)] = 1
        m[(x > 1.05) & (np.hypot(y, z - .72) < .1)] = 3; m[(x < -1.1) & (rrect(np.abs(y), z, .4, .54, .66, .8, .03) < 0)] = 4; m[(x < -1.15) & (rrect(y, z, -.2, .2, .56, .68, .01) < 0)] = 9; m[side & (np.abs(z - .9) < .014)] = 2; m[n[:, 2] < -.7] = 2; return m
    o = [loft(2.6, zt, zb, W, mat, rt=.16, tum=.1, belt=.9, nose=.16, nx=220)]
    for s in (1, -1): o += [tube((.72, s * .5, 1.05), (.74, s * .72, 1.12), .01, 2), move(bx((0, 0, 0), (.03, .12, .1), 2), (.74, s * .75, 1.14)), tube((.05, s * .63, .6), (.05, s * .6, 1.6), .016, 2)]
    return join(o), [(-.85, .52), (1.12, 0.0)], .22
def scooter():
    def paint(p): return smins([cone(p, V(-.5, 0, .62), V(-.05, 0, .6), .13, .14), cone(p, V(-.1, 0, .5), V(-.45, 0, .45), .13, .1), box(p, V(.12, 0, .3), (.24, .15, .035), .03), cone(p, V(.36, 0, .34), V(.46, 0, .88), .12, .085), cone(p, V(.5, 0, .3), V(.62, 0, .5), .07, .05), cone(p, V(.44, 0, .86), V(.4, 0, 1.0), .085, .07)], .06)
    parts = [(0, paint), (2, lambda p: smin(box(p, V(-.28, 0, .78), (.36, .125, .05), .045), box(p, V(-.5, 0, .81), (.13, .11, .05), .04), .03)), (3, lambda p: ell(p, V(.475, 0, .985), V(.05, .085, .055))), (4, lambda p: box(p, V(-.655, 0, .66), (.035, .09, .04), .02))]
    o = [skin(parts, (-.75, -.24, .2), (.75, .24, 1.12), .012), tube((.36, -.33, 1.03), (.36, .33, 1.03), .014, 2)]
    for s in (1, -1): o += [tube((.36, s * .22, 1.03), (.33, s * .35, 1.02), .02, 2), tube((.36, s * .2, 1.03), (.4, s * .3, 1.2), .006, 7, 6), move(lathe([(0, .008), (.055, .008), (.055, -.008), (0, -.008)], 18, [1, 2, 2]), (.4, s * .31, 1.23), rz=math.pi / 2)]
    o += [tube((-.35, -.16, .35), (-.72, -.17, .33), .04, 7), tube((.55, 0, .55), (.62, 0, .24), .03, 7), bx((-.69, 0, .5), (.015, .2, .12), 5)]
    return join(o), [(-.5, 0.0), (.62, 0.0)], .225
def bicycle():
    o = []
    for x in (-.5, .54):
        o.append(move(lathe([(.325, .008), (.336, .016), (.348, 0), (.336, -.016), (.325, -.008), (.325, .008)], 56, [7, 6, 6, 7, 7]), (x, 0, .348)))
        o += [tube((x, .02 * (-1) ** k, .348), (x + .325 * math.cos(k * .3927), 0, .348 + .325 * math.sin(k * .3927)), .0016, 7, 4) for k in range(16)] + [tube((x, -.04, .348), (x, .04, .348), .018, 7)]
    P = dict(bb=(-.06, 0, .3), seat=(-.2, 0, .82), head=(.36, 0, .84), hl=(.39, 0, .72), rear=(-.5, 0, .348), front=(.54, 0, .348))
    for a, b in (('bb', 'seat'), ('bb', 'hl'), ('seat', 'head'), ('bb', 'rear'), ('seat', 'rear'), ('head', 'hl'), ('hl', 'front')): o.append(tube(P[a], P[b], .015, 0))
    o += [tube((.34, 0, .84), (.33, 0, 1.0), .013, 7), tube((.33, -.27, 1.0), (.33, .27, 1.0), .012, 7), tube((.33, .27, 1.0), (.2, .29, .98), .016, 2), tube((.33, -.27, 1.0), (.2, -.29, .98), .016, 2), tube((-.2, 0, .82), (-.215, 0, .9), .012, 7), move(lathe([(.0, .006), (.095, .006), (.095, -.006), (0, -.006)], 30, [7, 7, 7]), (-.06, .05, .3)), tube((-.06, .07, .3), (.05, .07, .18), .009, 7), tube((-.06, -.05, .3), (-.17, -.05, .42), .009, 7), bx((.05, .1, .18), (.09, .08, .02), 2), bx((-.17, -.09, .42), (.09, .08, .02), 2)]
    o += [skin([(2, lambda p: smin(cone(p, V(-.33, 0, .925), V(-.1, 0, .92), .075, .022), ell(p, V(-.32, 0, .92), V(.09, .09, .03)), .03))], (-.45, -.13, .84), (-.03, .13, 1.02), .01)]
    o += [bx((-.56, 0, .72), (.36, .13, .012), 7), tube((-.42, .06, .72), (-.5, .05, .36), .006, 7), tube((-.42, -.06, .72), (-.5, -.05, .36), .006, 7)]
    return join(o)
def save(name, o, extra=None):
    v, f, m = o; k = np.argsort(m, kind='stable'); np.savez_compressed(os.path.join(HERE, name + '.npz'), v=np.round(v * 2000).astype(np.int16) if np.abs(v).max() < 16 else v, f=f[k].astype(np.uint32), m=m[k].astype(np.uint8), **(extra or {})); print(name, len(v), 'corners', len(f), 'faces', flush=True)
if __name__ == '__main__':
    only = sys.argv[1:]; W = lambda n: not only or any(n.startswith(o) for o in only)
    st = dict(leg=((.05, .04), (-.06, .03)))
    if W('walk'):
        for who, kw in (('walka', dict(lower='trousers', head='cap', seed=1)), ('walkb', dict(lower='skirt', head='bun', seed=2, build=.93))):
            for k in range(8):
                a = 2 * math.pi * k / 8; hipL, hipR = .42 * math.sin(a), -.42 * math.sin(a); kn = lambda b: .12 + .75 * max(0, math.cos(b)) ** 2
                save('%s%d' % (who, k), person(leg=((hipL, kn(a)), (hipR, kn(a + math.pi))), arm=((-.4 * math.sin(a), .25), (.4 * math.sin(a), .25)), lean=.05, h=.0135, **kw))
    if W('run'):
        for k in range(8):
            a = 2 * math.pi * k / 8; kn = lambda b: .25 + 1.3 * max(0, math.cos(b)) ** 2
            save('run%d' % k, person(leg=((.7 * math.sin(a) + .15, kn(a)), (-.7 * math.sin(a) + .15, kn(a + math.pi))), arm=((-.8 * math.sin(a), 1.3), (.8 * math.sin(a), 1.3)), lean=.16, lower='shorts', seed=5, build=.95, h=.0135))
    if W('stand'):
        save('standa', person(arm=((.15, .2), (.65, 1.35)), lower='trousers', head='straw', seed=3, turn=.4, nod=.1, **st)); save('standb', person(leg=((.12, .2), (-.1, 0)), arm=((-.35, 1.0), (.1, .15)), out=(.5, .12), lower='shorts', head='cap', seed=6, turn=-.3))
        save('standc', person(arm=((.75, .8), (.7, .85)), lower='trousers', seed=7, nod=.35, lean=.12, build=1.06, **st)); save('standd', person(leg=((.1, .1), (-.03, .02)), arm=((.1, .2), (.2, 1.7)), lower='skirt', head='long', seed=8, turn=.5, build=.92)); save('bend', person(leg=((.2, .35), (.1, .3)), arm=((1.0, .15), (1.15, .2)), lower='shorts', head='straw', seed=9, lean=1.0, nod=-.4))
        save('stande', person(leg=((.03, .02), (-.03, .02)), arm=((.0, .1), (.1, .12)), lower='shorts', seed=10, turn=-.6, build=.95))
    if W('sit'): save('sit', person(leg=((1.45, 1.4), (1.4, 1.25)), arm=((.55, .8), (.6, .7)), out=(.2, .2), lower='trousers', head='cap', seed=11, lean=.12, sit=True, nod=.1)); save('drive', person(leg=((1.4, 1.1), (1.4, 1.2)), arm=((.75, .75), (.75, .75)), out=(.15, .15), lower='trousers', seed=13, lean=-.08, sit=True, build=1.02, h=.016)); save('ride', person(leg=((1.3, 1.45), (1.3, 1.45)), arm=((.8, .55), (.8, .55)), out=(.28, .28), lower='trousers', head='helmet', seed=12, lean=.13, sit=True, bag=True, h=.0105))
    for b in ('dog', 'doglying', 'hen', 'egret', 'crow'):
        if W(b): save(b, beast(b))
    if W('goat'): save('goata', beast('goat', 1.0)); save('goatb', beast('goat', 0.1))
    for n, fn in (('van', van), ('hatch', hatch), ('pickup', pickup), ('rickshaw', rickshaw), ('scooter', scooter)):
        if W(n): o, ax, z = fn(); save(n, o, dict(axles=np.array(ax), wz=z))
    if W('bicycle'): save('bicycle', bicycle())
    if W('wheel'): save('wheelvan', wheel(.3, .18, 6)); save('wheelcar', wheel(.285, .175, 7)); save('wheelsmall', wheel(.22, .11, 5))
