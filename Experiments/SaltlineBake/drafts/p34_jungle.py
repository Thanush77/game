# SALTLINE bake part: runs inside bake.py's namespace (bpy, math, os, ASSETS, lib, Vector ...). Functions only; p35 and p36 use them.
# Owner: leaves as real surfaces (23 December, night). Until now a leaf was a flat strip with a cut-out picture: a plastic blade.
# Here every leaf is its own curved sheet: pleated, waved at the rim, torn along its veins into strips that hang apart, with a round
# midrib under it; its picture carries veins, blotches and dry rims, a second one the relief. No cut-outs, so rays pass faster too.
# Everything about shape is plain numpy (JGMesh collects it; jg_object makes the Blender mesh). Only for the path-traced frames.
import numpy as np
JG_LEAF = not AREA_RUN and os.environ.get('JG_LEAF', '0') != '0'          # the modelled plants' leaves
JG_PALM = not AREA_RUN and os.environ.get('JG_PALM', '0') != '0'          # the coconut palms
JG_VERGE = not AREA_RUN and os.environ.get('JG_VERGE', '0') != '0'        # turf and ground cover
JG_MORE = not AREA_RUN and os.environ.get('JG_MORE', '0') != '0'          # ferns, ginger, draped creepers in the forest
print('PLANT jungle switches', JG_LEAF, JG_PALM, JG_VERGE, JG_MORE, flush=True)


def jg_lin(c): c = np.asarray(c, np.float64); return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
def jg_norm(a): return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


class JGMesh:
    """vertices, four-cornered faces, one UV and one colour a vertex, one material a face"""
    def __init__(s): s.v = []; s.f = []; s.u = []; s.c = []; s.m = []; s.n = 0
    def grids(s, P, UV, mat, col, flip=False):
        """P (k, r, c, 3): k sheets of r by c points; UV the same or (r, c, 2); col (k, 4), (4,) or (k, r, c, 4)"""
        P = np.asarray(P, np.float32); k, r, c = P.shape[:3]
        idx = np.arange(k * r * c).reshape(k, r, c) + s.n
        q = np.stack([idx[:, :-1, :-1], idx[:, :-1, 1:], idx[:, 1:, 1:], idx[:, 1:, :-1]], -1).reshape(-1, 4)
        if flip: q = q[:, ::-1]
        UV = np.broadcast_to(np.asarray(UV, np.float32), (k, r, c, 2)); col = np.asarray(col, np.float32)
        if col.ndim == 2: col = col[:, None, None, :]
        s.v.append(P.reshape(-1, 3)); s.f.append(q); s.u.append(UV.reshape(-1, 2)); s.c.append(np.broadcast_to(col, (k, r, c, 4)).reshape(-1, 4)); s.m.append(np.full(len(q), mat, np.int32)); s.n += k * r * c
    def arrays(s): return np.concatenate(s.v), np.concatenate(s.f), np.concatenate(s.u), np.concatenate(s.c), np.concatenate(s.m)


def jg_object(M, name, mats):
    v, f, u, c, m = M.arrays(); me = bpy.data.meshes.new(name)
    me.vertices.add(len(v)); me.vertices.foreach_set('co', v.ravel()); me.loops.add(f.size); me.loops.foreach_set('vertex_index', f.ravel().astype(np.int32))
    me.polygons.add(len(f)); me.polygons.foreach_set('loop_start', np.arange(0, f.size, 4, dtype=np.int32))
    me.polygons.foreach_set('material_index', m); me.polygons.foreach_set('use_smooth', np.ones(len(f), bool))
    ul = me.uv_layers.new(name='UVMap'); ul.data.foreach_set('uv', u[f.ravel()].ravel())
    at = me.attributes.new('lv', 'FLOAT_COLOR', 'POINT'); at.data.foreach_set('color', c.ravel())
    for x in mats: me.materials.append(x)
    me.update(calc_edges=True)
    return bpy.data.objects.new(name, me)


def jg_tube(M, pts, rad, sides, mat, col0, col1=None, flat=1.0, vlen=1.0):
    """a round stalk through pts (n, 3) with radii rad (n,); colours are linear, running from col0 to col1"""
    P = np.asarray(pts, np.float64); n = len(P); rad = np.broadcast_to(np.asarray(rad, np.float64), (n,)); d = jg_norm(np.gradient(P, axis=0))
    ref = np.array([0.0, 1.0, 0.0]) if abs(d[:, 1]).max() < 0.95 else np.array([1.0, 0.0, 0.0]); x = jg_norm(np.cross(d, ref)); y = np.cross(d, x)
    a = np.linspace(0, 2 * np.pi, sides + 1)
    ring = (np.cos(a)[None, :, None] * x[:, None] + np.sin(a)[None, :, None] * flat * y[:, None]) * rad[:, None, None] + P[:, None]
    ln = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]) / vlen
    uv = np.stack(np.broadcast_arrays((a / (2 * np.pi))[None], ln[:, None]), -1); t = np.linspace(0, 1, n)[:, None, None]; c0 = np.append(col0, 0); c1 = np.append(col0 if col1 is None else col1, 0)
    M.grids(ring[None], uv, mat, np.broadcast_to(c0 * (1 - t) + c1 * t, (n, sides + 1, 4))[None])


def jg_straps(M, base, d0, n0, length, width, droop, fold, nseg, prof, mat, col, curl=None, power=1.0):
    """many narrow leaves at once (k of each): from base along d0, face toward n0, each pulled down by its own weight, folded along
    its midrib (fold, radians), prof(t) the half width along it (of 1). curl turns the leaf about itself to its tip."""
    base = np.asarray(base, np.float64); k = len(base); f_ = lambda v: np.broadcast_to(np.asarray(v, np.float64), (k,))
    length, width, droop, fold = map(f_, (length, width, droop, fold)); d = jg_norm(np.asarray(d0, np.float64)); n0 = jg_norm(np.asarray(n0, np.float64)); P = base.copy(); Pn = [P]; D = [d]
    for j in range(nseg):
        d = jg_norm(d + np.array([0, 0, -1.0]) * (droop * ((j + 0.7) / nseg) ** power / nseg)[:, None]); P = P + d * (length / nseg)[:, None]; Pn.append(P); D.append(d)
    P = np.stack(Pn, 1); D = np.stack(D, 1); t = np.linspace(0, 1, nseg + 1); side = np.cross(D, n0[:, None]); side = jg_norm(side); nr = np.cross(side, D)
    if curl is not None:
        a = f_(curl)[:, None] * t[None]; side, nr = side * np.cos(a)[..., None] + nr * np.sin(a)[..., None], nr * np.cos(a)[..., None] - side * np.sin(a)[..., None]
    w = 0.5 * width[:, None] * prof(t)[None]; cf = np.cos(fold)[:, None]; sf = np.sin(fold)[:, None]
    L = P + side * (w * cf)[..., None] + nr * (w * sf)[..., None]; R = P - side * (w * cf)[..., None] + nr * (w * sf)[..., None]
    uv = np.zeros((nseg + 1, 3, 2)); uv[..., 0] = [0.0, 0.5, 1.0]; uv[..., 1] = t[:, None]
    M.grids(np.stack([R, P, L], 2), uv, mat, col, flip=True)


def jg_leaf(M, spine, side, nrm, half, rng, mat, col, stem, fold=0.25, arch=0.35, wave=0.0, waves=5.0, tears=0, gape=0.02, hang=0.3, nt=40, na=5, u0=0.0, du=1.0, shear=0.1, rib=0.012, ribcol=(0.2, 0.26, 0.07), curlrim=0.0):
    """one broad leaf on a midrib. spine/side/nrm (n, 3) sampled evenly; half(t) its half width in metres; tears: how many run in from
    each rim along the veins; the strips between them hang by themselves (hang, radians)."""
    n = len(spine); ts = np.linspace(0, 1, n)
    def at(A, t): return np.stack([np.interp(t, ts, A[:, i]) for i in range(3)], -1)
    s = np.linspace(0, 1, na + 1) ** 0.9
    mir = rng.random() < 0.5
    for sg in (1.0, -1.0):
        k = tears if isinstance(tears, int) else tears[0 if sg > 0 else 1]
        cuts = np.sort(rng.uniform(0.04, 0.97, k)) if k else np.zeros(0)
        if k > 1: cuts = cuts[np.concatenate([[True], np.diff(cuts) > 0.012])]
        depth = 1 - rng.uniform(0.25, 1.0, len(cuts)) ** 0.7          # where, from the midrib out, a tear begins
        ed = np.concatenate([[0], cuts, [1]]); dp = np.concatenate([[1], depth, [1]]); ph = rng.uniform(0, 6.283); ph2 = rng.uniform(0, 6.283)
        for q in range(len(ed) - 1):
            a, b = ed[q], ed[q + 1]; r = max(2, int(math.ceil((b - a) * nt))); t0 = np.linspace(a, b, r + 1)[:, None]; S_ = np.broadcast_to(s[None], (r + 1, na + 1))
            ga = gape * rng.uniform(0.2, 1.2) * np.clip((S_ - dp[q]) / max(1 - dp[q], 0.05), 0, 1) if q else 0.0; gb = gape * rng.uniform(0.2, 1.2) * np.clip((S_ - dp[q + 1]) / max(1 - dp[q + 1], 0.05), 0, 1) if q < len(ed) - 2 else 0.0
            f = (t0 - a) / max(b - a, 1e-6); tt = np.clip(t0 + ga * (1 - f) - gb * f, 0, 1) * np.ones_like(S_)
            w = half(tt); te = np.clip(tt + shear * S_ * np.sin(np.pi * tt) , 0, 1)
            both = max(dp[q] if q else 0, dp[q + 1] if q < len(ed) - 2 else 0); free = np.clip(S_ - both, 0, 1) if len(cuts) else 0 * S_
            ang = fold * (1 - 0.5 * tt) - arch * S_ - rng.uniform(0.15, 1.0) * hang * free * 1.6 - curlrim * S_ ** 3
            x = w * S_; hgt = np.sin(ang) * x + wave * w * S_ ** 2 * (np.sin(tt * waves * 6.283 + ph) + 0.5 * np.sin(tt * waves * 14.1 + ph2)); lat = np.cos(ang) * x
            P = at(spine, te) + at(side, te) * (sg * lat)[..., None] + at(nrm, te) * hgt[..., None]
            u = 0.5 + 0.5 * (sg if not mir else -sg) * S_; UV = np.stack([u0 + du * np.clip(u, 0.004, 0.996), tt], -1)
            M.grids(P[None], UV, mat, np.asarray(col)[None], flip=sg > 0)
    if rib > 0:
        k = np.linspace(0, n - 1, min(n, 18)).astype(int); r_ = rib * (1 - 0.88 * ts[k])
        jg_tube(M, spine[k] - nrm[k] * (r_ * 0.55)[:, None], r_, 6, stem, jg_lin(ribcol) if max(ribcol) > 0.3 else np.asarray(ribcol), flat=0.8)


def jg_spine(base, heading, rise, droop, length, twist, n=41, sway=0.0):
    """the midrib as p36's leaves have always run: leaving at `rise`, bending down by `droop`; its sideways and upward directions"""
    t = np.linspace(0, 1, n); th = rise - droop * t ** 1.5; hd = heading + sway * np.sin(t * 3.0) * t
    d = np.stack([np.cos(th) * np.cos(hd), np.cos(th) * np.sin(hd), np.sin(th)], -1); P = np.asarray(base) + np.concatenate([[np.zeros(3)], np.cumsum((d[1:] + d[:-1]) * 0.5, 0)]) * (length / (n - 1))
    sd = np.stack([-np.sin(hd), np.cos(hd), 0 * t], -1); nr = np.cross(d, sd); tw = (twist * t)[:, None]
    return P, sd * np.cos(tw) + nr * np.sin(tw), nr * np.cos(tw) - sd * np.sin(tw), d


# ---------------------------------------------------------------- pictures (sRGB colour, and the relief)
def jg_noise(h, w, cy, cx, rng, octv=4):
    """soft noise 0..1, cy by cx blobs in the first octave"""
    out = np.zeros((h, w), np.float32); amp = 1.0; tot = 0
    for o in range(octv):
        gy, gx = int(max(2, cy * 2 ** o)) + 1, int(max(2, cx * 2 ** o)) + 1; g = rng.random_sample((gy, gx)).astype(np.float32)
        y = np.linspace(0, gy - 1.001, h); x = np.linspace(0, gx - 1.001, w); yi = y.astype(int); xi = x.astype(int); fy = (y - yi); fx = (x - xi); fy = (fy * fy * (3 - 2 * fy))[:, None]; fx = (fx * fx * (3 - 2 * fx))[None]
        a = g[yi][:, xi]; b = g[yi][:, xi + 1]; c = g[yi + 1][:, xi]; d = g[yi + 1][:, xi + 1]; out += amp * ((a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy).astype(np.float32); tot += amp; amp *= 0.55
    return out / tot


def jg_pictures():
    """name: (colour, relief), rows from the leaf's foot to its tip"""
    out = {}; ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); L3 = lambda a, b, f: a * (1 - f[..., None]) + b * f[..., None]; C = lambda *c: np.array(c, np.float32)
    # banana and its kin: a fresh leaf and an old one side by side
    H, W = 2048, 640; tiles = []; hts = []
    for k in range(2):
        r = np.random.RandomState(31 + k); V, U = np.meshgrid((np.arange(H) + 0.5) / H, (np.arange(W) + 0.5) / W * 2 - 1, indexing='ij'); a = np.abs(U)
        wob = (jg_noise(H, W, 40, 3, r, 3) - 0.5); ph = V + wob * 0.004
        fine = 0.5 + 0.5 * np.sin(ph * 2 * np.pi * 170); pleat = 0.5 + 0.5 * np.sin((ph + 0.0015 * np.sin(V * 40)) * 2 * np.pi * 43 + np.sign(U) * 0.7)
        per = np.interp((ph * 170) % 170, np.arange(171), r.random_sample(171)); big = jg_noise(H, W, 10, 3, r, 5); streak = jg_noise(H, W, 260, 2, r, 3)
        g = (0.36, 0.40)[k] + 0.05 * (fine - 0.5) + 0.045 * (pleat - 0.5) + 0.10 * (big - 0.5) + 0.10 * (streak - 0.5) + 0.035 * (per - 0.5)
        col = np.stack([g * (0.60, 0.80)[k], g * 1.14, g * (0.26, 0.28)[k]], -1); vline = ss(0.86, 1.0, fine) * 0.22
        col = L3(col, C(0.52, 0.62, 0.27), vline * (1 - 0.6 * a)); near = np.exp(-(a / 0.07) ** 2) * 0.45; col = L3(col, C(0.45, 0.56, 0.22), near); col = L3(col, C(0.60, 0.67, 0.36), np.exp(-(a / 0.018) ** 2) * 0.95)
        rim = a + (jg_noise(H, W, 70, 4, r, 4) - 0.5) * (0.10, 0.42)[k]; yel = ss((0.99, 0.78)[k], (1.04, 1.0)[k], rim); col = L3(col, C(0.60, 0.55, 0.14), yel * 0.75); dry = ss((1.0, 0.9)[k], (1.03, 0.97)[k], rim); col = L3(col, C(0.40, 0.27, 0.12) * (0.8 + 0.4 * streak[..., None]), dry)
        sp = jg_noise(H, W, 160, 50, r, 2); col = L3(col, C(0.22, 0.15, 0.06), ss((0.86, 0.80)[k], (0.92, 0.86)[k], sp) * 0.8); lg = jg_noise(H, W, 22, 6, r, 5); col = L3(col, C(0.55, 0.52, 0.14), ss((0.80, 0.64)[k], (0.9, 0.78)[k], lg) * 0.6)
        tiles.append(col); hts.append(0.5 + 0.20 * (fine - 0.5) + 0.5 * (pleat - 0.5) - 0.3 * np.exp(-(a / 0.03) ** 2) + 0.15 * (streak - 0.5))
    out['banana'] = (np.concatenate(tiles, 1), np.concatenate(hts, 1))
    # dead: brown, veined, papery
    H, W = 1024, 256; r = np.random.RandomState(5); V, U = np.meshgrid((np.arange(H) + 0.5) / H, (np.arange(W) + 0.5) / W * 2 - 1, indexing='ij'); a = np.abs(U)
    fine = 0.5 + 0.5 * np.sin(V * 2 * np.pi * 120); n = jg_noise(H, W, 14, 3, r, 5); st = jg_noise(H, W, 200, 2, r, 3); g = 0.36 + 0.2 * (n - 0.5) + 0.14 * (st - 0.5) + 0.05 * (fine - 0.5); col = np.stack([g * 1.18, g * 0.87, g * 0.53], -1)
    out['dead'] = (L3(col, C(0.52, 0.42, 0.26), np.exp(-(a / 0.05) ** 2) * 0.7), 0.5 + 0.4 * (fine - 0.5) + 0.6 * (n - 0.5))
    # taro: painted flat; v 0..1 foot to tip, the stalk joins at v 0.30; the veins run out from there and the finer ones between them
    H, W = 1024, 1024; r = np.random.RandomState(8); V, U = np.meshgrid((np.arange(H) + 0.5) / H, (np.arange(W) + 0.5) / W * 2 - 1, indexing='ij'); a = np.abs(U); x = U * 0.42; y = V - 0.30; R = np.hypot(x, y); n = jg_noise(H, W, 8, 8, r, 5); fn = jg_noise(H, W, 90, 90, r, 3)
    ribs = np.exp(-(a * 0.42 / (0.008 * (1.25 - V))) ** 2) * (y > -0.02); hv = np.zeros_like(R); puff = np.zeros_like(R)
    for sg in (1, -1):       # side veins leave the midrib up its length; two strong ones run down into the lobes
        for v0, an in [(0.30, 2.62), (0.30, 1.95), (0.305, 1.45)] + [(0.33 + 0.075 * j, 1.12 - 0.045 * j) for j in range(9)]:
            dx, dy = math.sin(an) * sg, math.cos(an); xx = x; yy = V - v0; l = xx * dx + yy * dy; dd = np.abs(xx * dy - yy * dx + 0.35 * sg * np.maximum(l, 0) ** 2 * (0.6 if an < 1.3 else -0.35)); on = (l > 0) & (xx * sg > -0.002); wd = 0.0055 * np.clip(1.2 - l * 1.8, 0.3, 1); hv = np.maximum(hv, np.exp(-(dd / wd) ** 2) * on); puff = np.maximum(puff, np.exp(-(dd / 0.03) ** 2) * on)
    net = np.abs(np.sin(R * 210 + 5 * n)) ** 0.5
    g = 0.345 + 0.12 * (n - 0.5) + 0.06 * (fn - 0.5) + 0.02 * net - 0.05 * puff; col = np.stack([g * 0.55, g * 1.08, g * 0.36], -1); col = L3(col, C(0.50, 0.62, 0.32), np.clip(hv * 0.62 + ribs * 0.85, 0, 1)); sp = jg_noise(H, W, 70, 70, r, 2); col = L3(col, C(0.42, 0.34, 0.12), ss(0.84, 0.9, sp) * 0.8)
    out['taro'] = (col, 0.55 - 0.35 * puff + 0.1 * net - 0.35 * ribs + 0.15 * (n - 0.5))
    # a common broad leaf (creepers, ginger, ground cover, bougainvillea): netted side veins, glossy, blotched
    H, W = 512, 256; r = np.random.RandomState(12); V, U = np.meshgrid((np.arange(H) + 0.5) / H, (np.arange(W) + 0.5) / W * 2 - 1, indexing='ij'); a = np.abs(U); ph = V * 11 - a * 2.2 - 0.6 * a * a; sv = np.exp(-(((ph % 1.0) - 0.5) / 0.07) ** 2); n = jg_noise(H, W, 7, 5, r, 5); fn = jg_noise(H, W, 60, 30, r, 3); mid = np.exp(-(a / 0.045) ** 2)
    g = 0.37 + 0.12 * (n - 0.5) + 0.08 * (fn - 0.5); col = np.stack([g * 0.56, g * 1.1, g * 0.24], -1); col = L3(col, C(0.50, 0.60, 0.26), np.clip(sv * 0.35 * (1 - 0.6 * a) + mid * 0.75, 0, 1)); col = L3(col, C(0.45, 0.36, 0.12), ss(0.8, 0.88, jg_noise(H, W, 34, 17, r, 2)) * 0.7)
    out['broad'] = (col, 0.5 + 0.35 * (0.5 + 0.5 * np.cos(ph * 2 * np.pi)) - 0.3 * mid + 0.15 * (n - 0.5))
    # a blade (palm leaflets, pandanus, bamboo, grass): parallel veins, a pale keel, tips a little dry
    H, W = 512, 96; r = np.random.RandomState(14); V, U = np.meshgrid((np.arange(H) + 0.5) / H, (np.arange(W) + 0.5) / W * 2 - 1, indexing='ij'); a = np.abs(U); fine = 0.5 + 0.5 * np.sin(U * np.pi * 14); n = jg_noise(H, W, 12, 2, r, 5); ln = jg_noise(H, W, 5, 24, r, 2)
    g = 0.39 + 0.05 * (fine - 0.5) + 0.14 * (n - 0.5) + 0.10 * (ln - 0.5); col = np.stack([g * 0.64, g * 1.08, g * 0.27], -1); col = L3(col, C(0.55, 0.60, 0.28), np.exp(-(a / 0.09) ** 2) * 0.6); col = L3(col, C(0.50, 0.40, 0.18), ss(0.95, 1.0, V + 0.05 * (n - 0.5)) * 0.8)
    out['blade'] = (col, 0.5 + 0.3 * (fine - 0.5))
    return {k: (np.clip(c, 0, 1).astype(np.float32), np.clip(h, 0, 1).astype(np.float32)) for k, (c, h) in out.items()}


def jg_leaf_material(name, pic, rough=0.40, spec=0.42, through=0.36, bump=0.004, spots=0.5, gain=1.0):
    """a living leaf: waxy above, paler and matt below, sunlight coming through yellow-green, no two the same (lv: hue, value, age)"""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']; out = N['Material Output']
    def new(t, **kw):
        q = N.new(t)
        for k_, v_ in kw.items(): setattr(q, k_, v_)
        return q
    def rmp(src, a_, b_, c_, d_):
        q = new('ShaderNodeMapRange'); [setattr(q.inputs[i_], 'default_value', v_) for i_, v_ in ((1, a_), (2, b_), (3, c_), (4, d_))]; L.new(src, q.inputs[0]); return q.outputs[0]
    def mul(x, y):
        q = new('ShaderNodeMath', operation='MULTIPLY'); L.new(x, q.inputs[0]); L.new(y, q.inputs[1]); return q.outputs[0]
    def blend(f, x, y, kind='MIX'):
        q = new('ShaderNodeMix', data_type='RGBA', blend_type=kind)
        if isinstance(f, float): q.inputs[0].default_value = f
        else: L.new(f, q.inputs[0])
        L.new(x, q.inputs[6])
        if isinstance(y, tuple): q.inputs[7].default_value = y
        else: L.new(y, q.inputs[7])
        return q.outputs[2]
    tex = new('ShaderNodeTexImage', image=jg_image(pic, 0)); hgt = new('ShaderNodeTexImage', image=jg_image(pic, 1)); at = new('ShaderNodeAttribute', attribute_name='lv'); sp = new('ShaderNodeSeparateColor'); L.new(at.outputs['Color'], sp.inputs[0]); oi = new('ShaderNodeObjectInfo'); geo = new('ShaderNodeNewGeometry')
    hv = new('ShaderNodeHueSaturation'); L.new(tex.outputs['Color'], hv.inputs['Color']); L.new(rmp(sp.outputs[0], 0, 1, 0.480, 0.518), hv.inputs['Hue']); L.new(mul(rmp(sp.outputs[1], 0, 1, 0.72 * gain, 1.28 * gain), rmp(oi.outputs['Random'], 0, 1, 0.86, 1.14)), hv.inputs['Value'])
    age = rmp(sp.outputs[2], 0.0, 1.0, 0.0, 0.85); c = blend(age, hv.outputs['Color'], (0.26, 0.21, 0.03, 1))
    n1 = new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 3.1; n1.inputs['Detail'].default_value = 4.0; L.new(geo.outputs['Position'], n1.inputs['Vector']); sc = new('ShaderNodeVectorMath', operation='SCALE'); L.new(c, sc.inputs[0]); L.new(rmp(n1.outputs['Fac'], 0.3, 0.7, 0.82, 1.16), sc.inputs['Scale']); c = sc.outputs[0]
    back = blend(1.0, c, (1.12, 1.05, 1.5, 1), 'MULTIPLY'); back = blend(0.12, back, (0.2, 0.24, 0.13, 1)); face = blend(geo.outputs['Backfacing'], c, back)
    L.new(face, b.inputs['Base Color']); rg = new('ShaderNodeMix'); L.new(geo.outputs['Backfacing'], rg.inputs[0]); L.new(rmp(n1.outputs['Fac'], 0.3, 0.7, rough - 0.05, rough + 0.09), rg.inputs[2]); rg.inputs[3].default_value = 0.68; L.new(rg.outputs[0], b.inputs['Roughness']); b.inputs['Specular IOR Level'].default_value = spec
    bp = new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.8; bp.inputs['Distance'].default_value = bump; L.new(hgt.outputs['Color'], bp.inputs['Height']); L.new(bp.outputs['Normal'], b.inputs['Normal'])
    tl = new('ShaderNodeBsdfTranslucent'); L.new(blend(1.0, c, (1.25, 1.45, 0.42, 1), 'MULTIPLY'), tl.inputs['Color']); L.new(bp.outputs['Normal'], tl.inputs['Normal'])
    mx = new('ShaderNodeMixShader'); mx.inputs[0].default_value = through; L.new(b.outputs[0], mx.inputs[1]); L.new(tl.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs['Surface'])
    m['leafy'] = 1; return m


def jg_plain_material(name, rough=0.7, spec=0.3, grain=60.0, depth=0.004, through=0.0, moss=0.0, vary=0.35, stretch=(1, 1, 0.2)):
    """stems, bark, petals: the colour is the mesh's own (lv), broken up by grain; moss settles where it faces up"""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']; at = N.new('ShaderNodeAttribute'); at.attribute_name = 'lv'; tc = N.new('ShaderNodeTexCoord')
    mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = stretch; L.new(tc.outputs['Object'], mp.inputs[0]); nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = grain; nz.inputs['Detail'].default_value = 5.0; L.new(mp.outputs[0], nz.inputs['Vector'])
    mr = N.new('ShaderNodeMapRange'); [setattr(mr.inputs[i_], 'default_value', v_) for i_, v_ in ((1, 0.3), (2, 0.7), (3, 1 - vary), (4, 1 + vary))]; L.new(nz.outputs['Fac'], mr.inputs[0]); sc = N.new('ShaderNodeVectorMath'); sc.operation = 'SCALE'; L.new(at.outputs['Color'], sc.inputs[0]); L.new(mr.outputs[0], sc.inputs['Scale']); c = sc.outputs[0]
    if moss > 0: c = jg_moss(nt, c, moss)
    L.new(c, b.inputs['Base Color']); b.inputs['Roughness'].default_value = rough; b.inputs['Specular IOR Level'].default_value = spec
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.8; bp.inputs['Distance'].default_value = depth; L.new(nz.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs[0], b.inputs['Normal'])
    if through > 0:
        tl = N.new('ShaderNodeBsdfTranslucent'); L.new(c, tl.inputs['Color']); mx = N.new('ShaderNodeMixShader'); mx.inputs[0].default_value = through; L.new(b.outputs[0], mx.inputs[1]); L.new(tl.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N['Material Output'].inputs['Surface'])
    m['leafy'] = 1; return m


def jg_moss(nt, colour, amount):
    """moss and grey lichen over a bark's own colour: by patches, more toward the side that stays damp and where it faces up"""
    N = nt.nodes; L = nt.links; g = N.new('ShaderNodeNewGeometry'); n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 1.7; n.inputs['Detail'].default_value = 8.0; n.inputs['Roughness'].default_value = 0.65; L.new(g.outputs['Position'], n.inputs['Vector'])
    dt = N.new('ShaderNodeVectorMath'); dt.operation = 'DOT_PRODUCT'; L.new(g.outputs['Normal'], dt.inputs[0]); dt.inputs[1].default_value = (0.12, -0.18, 0.22); ad = N.new('ShaderNodeMath'); L.new(n.outputs['Fac'], ad.inputs[0]); L.new(dt.outputs['Value'], ad.inputs[1])
    mr = N.new('ShaderNodeMapRange'); mr.inputs[1].default_value = 0.66 - 0.2 * amount; mr.inputs[2].default_value = 0.80 - 0.2 * amount; mr.inputs[4].default_value = 0.85; L.new(ad.outputs[0], mr.inputs[0])
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 45.0; L.new(g.outputs['Position'], n2.inputs['Vector']); cr = N.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].position = 0.3; cr.color_ramp.elements[1].position = 0.7; cr.color_ramp.elements[0].color = (0.02, 0.035, 0.008, 1); cr.color_ramp.elements[1].color = (0.085, 0.13, 0.025, 1); L.new(n2.outputs['Fac'], cr.inputs[0])
    q = N.new('ShaderNodeMix'); q.data_type = 'RGBA'; L.new(mr.outputs[0], q.inputs[0]); L.new(colour, q.inputs[6]); L.new(cr.outputs[0], q.inputs[7]); return q.outputs[2]


JG_IM = {}
def jg_image(pic, which):
    global JG_PICS
    if 'JG_PICS' not in globals(): JG_PICS = jg_pictures()
    if (pic, which) not in JG_IM:
        a = JG_PICS[pic][which]; h, w = a.shape[:2]; px = np.ones((h, w, 4), np.float32); px[..., :3] = a if a.ndim == 3 else a[..., None]
        im = bpy.data.images.new('jg_%s_%d' % (pic, which), w, h, alpha=False); im.colorspace_settings.name = 'Non-Color' if which else 'sRGB'; im.pixels.foreach_set(px.ravel()); im.pack(); JG_IM[(pic, which)] = im
    return JG_IM[(pic, which)]


JG_MATS = {}
def jg_mats():
    """the materials every modelled plant shares; JG_SLOT gives their places"""
    if not JG_MATS:
        for k, a in (('banana', dict(rough=0.40, bump=0.006)), ('dead', dict(rough=0.8, spec=0.15, through=0.22, bump=0.006)), ('taro', dict(rough=0.42, bump=0.008, through=0.34)), ('broad', dict(rough=0.36, bump=0.003)), ('blade', dict(rough=0.42, bump=0.0012, through=0.34))):
            JG_MATS[k] = jg_leaf_material('jg_%s_leaf' % k, k, **a)
        JG_MATS['stem'] = jg_plain_material('jg_plant_stem', 0.5, 0.35, 40.0, 0.002); JG_MATS['petal'] = jg_plain_material('jg_plant_petal', 0.42, 0.4, 25.0, 0.001, through=0.3, vary=0.18, stretch=(1, 1, 1)); JG_MATS['bark'] = jg_plain_material('jg_plant_bark', 0.88, 0.2, 22.0, 0.012, moss=0.75, vary=0.5)
    return [JG_MATS[k] for k in JG_SLOT]
JG_SLOT = {'banana': 0, 'dead': 1, 'taro': 2, 'broad': 3, 'blade': 4, 'stem': 5, 'petal': 6, 'bark': 7}
JG_LV = lambda rng, k, age=0.0, spread=0.12: np.stack([rng.uniform(0, 1, k), rng.uniform(0, 1, k), np.clip(rng.normal(age, spread, k), 0, 1) if spread else np.full(k, age), np.zeros(k)], -1)
JG_OVAL = lambda t: np.sin(np.pi * np.clip(t, 0, 1) ** 0.8) ** 0.8 + 0.02
JG_STRAP = lambda t: np.clip(t / 0.06, 0.35, 1) * np.clip((1.0 - t) / 0.55, 0, 1) ** 0.75 + 0.015


# ---------------------------------------------------------------- the leaves of p36's plants, drawn anew from the same places, sizes and bends
def jg_blade(M, kind, base, heading, rise, length, width, droop, fold, twist, u0, segs):
    rng = np.random.default_rng(abs(int(heading * 9973 + length * 7919 + rise * 1301 + base[2] * 5167 + base[0] * 3571)) % (2 ** 31)); Z = JG_SLOT; old = u0 > 0.3 and u0 < 0.45; dead = u0 > 0.6; stem = Z['stem']
    lv = lambda age, sp=0.1: JG_LV(rng, 1, age, sp)[0]
    if kind in ('banana', 'heliconia'):
        heli = kind == 'heliconia'; P, sd, nr, d = jg_spine(base, heading, rise, droop, length, twist, 49, rng.uniform(-0.25, 0.25)); k0 = 5 if not heli else 4          # (the first tenth is the stalk)
        ln = length / 60.0; jg_tube(M, P[:k0 + 1], np.linspace(ln * (0.95 if not heli else 0.7), ln * (0.62 if not heli else 0.5), k0 + 1), 8, stem, *((np.array([0.17, 0.24, 0.05]),) * 2 if not dead else (np.array([0.1, 0.065, 0.03]),) * 2))
        prof = lambda t: 0.5 * width * np.maximum(np.sin(np.pi * np.clip(t, 0, 1) ** 0.93) ** 0.5 * (1.0 - 0.12 * t), 0.004)
        if dead: jg_leaf(M, P[k0:], sd[k0:], nr[k0:], lambda t: prof(t) * (0.8 + 0.2 * np.sin(t * 19.0)), rng, Z['dead'], lv(0.0), stem, fold=fold * 1.5, arch=0.9, wave=0.16, waves=7, tears=int(rng.integers(6, 14)), gape=0.03, hang=0.9, nt=36, na=4, rib=ln * 0.55, ribcol=(0.12, 0.08, 0.04), curlrim=0.8)
        else:
            nte = (int(rng.integers(12, 26)) if old else int(rng.integers(2, 9))) if not heli else (int(rng.integers(3, 8)) if old else int(rng.integers(0, 3)))
            jg_leaf(M, P[k0:], sd[k0:], nr[k0:], prof, rng, Z['banana'], lv(0.16 if old else 0.0, 0.14 if old else 0.04), stem, fold=fold, arch=rng.uniform(0.35, 0.6), wave=rng.uniform(0.025, 0.06), waves=rng.uniform(4, 8), tears=nte, gape=0.013 if old else 0.008, hang=rng.uniform(0.5, 1.1) if old else 0.45, nt=52 if not heli else 34, na=6 if not heli else 4,
                    u0=0.5 if old else 0.0, du=0.5, shear=0.07, rib=ln * 0.62, ribcol=(0.24, 0.30, 0.09))
    elif kind == 'taro':
        # a heart seen from its stalk: rows run round the outline from the tip to the notch, columns from the stalk outward
        P, sd, nr, d = jg_spine(base, heading, rise, droop, length, twist * 0.5, 33); L_ = length; ts = np.linspace(0, 1, 33); at = lambda A, t: np.stack([np.interp(t, ts, A[:, i]) for i in range(3)], -1)
        th = np.linspace(0, math.pi * 0.985, 34); outl = np.interp(th / math.pi, [0, 0.03, 0.09, 0.2, 0.33, 0.5, 0.66, 0.78, 0.88, 0.95, 1.0], [0.70, 0.64, 0.545, 0.45, 0.415, 0.405, 0.40, 0.37, 0.30, 0.17, 0.05]); s = np.linspace(0, 1, 9); ph = rng.uniform(0, 6.283); wv = rng.uniform(0.012, 0.03) * L_; age = lv(0.08, 0.14); cup = rng.uniform(0.1, 0.4); wk = width / (0.8 * L_)
        for sg in (1.0, -1.0):
            Y = outl[:, None] * np.cos(th)[:, None] * s[None]; X = outl[:, None] * np.sin(th)[:, None] * s[None]; rr = np.hypot(X, Y); tm = np.clip(0.30 + Y, 0, 1)
            h = fold * 1.3 * X * L_ - cup * X * X * L_ * 1.6 + wv * s[None] ** 3 * np.sin(th[:, None] * 7 + ph * sg) - 0.10 * L_ * np.clip(-Y, 0, 1) * (1 + X) + 0.006 * L_ * np.sin(th[:, None] * 9) ** 2 * s[None] * (1 - s[None]) * 4
            G = at(P, tm) + at(d, tm) * ((0.30 + Y - tm) * L_)[..., None] + at(sd, tm) * (sg * X * L_ * wk)[..., None] + at(nr, tm) * h[..., None]
            M.grids(G[None], np.stack([0.5 + sg * X / 0.84, 0.30 + Y], -1), Z['taro'], age[None], flip=sg < 0)
        i0 = int(0.30 * 32); jg_tube(M, P[i0:-3] - nr[i0:-3] * 0.004, np.linspace(0.011, 0.002, 30 - i0) * L_, 5, stem, np.array([0.18, 0.25, 0.09]))
    elif kind == 'treefern':
        P, sd, nr, d = jg_spine(base, heading, rise, droop, length, twist, 61, rng.uniform(-0.2, 0.2)); brown = u0 > 0.4; jg_tube(M, P[::4], np.linspace(0.016, 0.002, len(P[::4])), 5, stem, np.array([0.05, 0.032, 0.014]), np.array([0.09, 0.075, 0.02])); npi = 34; t = np.linspace(0.13, 0.985, npi)
        for sg in (1.0, -1.0):
            i = t * 60; i0 = np.clip(i.astype(int), 0, 59); f = (i - i0)[:, None]; B = P[i0] * (1 - f) + P[i0 + 1] * f; pl = 0.5 * width * 1.25 * np.sin(np.pi * np.clip(t, 0, 1) ** 0.8) ** 0.7 * rng.uniform(0.88, 1.08, npi)
            pd = jg_norm(sd[i0] * sg * 0.93 + d[i0] * 0.38 + nr[i0] * rng.uniform(-0.05, 0.12, npi)[:, None]); m = 15; q = (np.arange(m) + 0.6) / m; sag = (0.10 if not brown else 0.7) + rng.uniform(0, 0.16, npi)
            C_ = B[:, None] + pd[:, None] * (pl[:, None] * q[None])[..., None] - np.array([0, 0, 1.0]) * (sag[:, None] * pl[:, None] * q[None] ** 2)[..., None]; ps = jg_norm(np.cross(nr[i0], pd))
            for s2 in (1.0, -1.0):       # the leaflets of each leaflet
                dl = jg_norm(ps[:, None] * s2 + pd[:, None] * 0.35 - np.array([0, 0, 0.12 if not brown else 0.6])); ll = 0.075 * (pl[:, None] / 0.45) ** 0.4 * (1 - 0.85 * q[None] ** 2.2) * rng.uniform(0.85, 1.12, (npi, m)); wd = pl[:, None] / m * 0.92 * np.ones((1, m))
                kk = npi * m; jg_straps(M, C_.reshape(-1, 3), np.broadcast_to(dl, C_.shape).reshape(-1, 3), np.repeat(nr[i0], m, 0), ll.ravel(), wd.ravel(), 0.25, 0.22, 2, lambda x: np.array([0.95, 0.8, 0.06]), Z['dead'] if brown else Z['broad'], np.repeat(JG_LV(rng, npi, 0.02 if not brown else 0, 0.05), m, 0))
    elif kind == 'bamboo':
        q = 2; hd = heading + rng.uniform(-0.6, 0.6, q); rs = rise + rng.uniform(-0.3, 0.3, q); D = np.stack([np.cos(rs) * np.cos(hd), np.cos(rs) * np.sin(hd), np.sin(rs)], -1); jg_straps(M, np.repeat(np.asarray(base)[None], q, 0) + D * 0.02, D, (0, 0, 1) + 0 * D, length * rng.uniform(0.8, 1.15, q), width * 1.0, droop * 0.9, 0.2, 3, JG_OVAL, Z['blade'], JG_LV(rng, q, 0.05, 0.12))
    elif kind == 'frond':
        D = np.array([[math.cos(rise) * math.cos(heading), math.cos(rise) * math.sin(heading), math.sin(rise)]]); jg_straps(M, np.asarray(base)[None], D, [(0, 0, 1)], length, 0.045, droop, 0.4, 4, JG_STRAP, Z['dead'], JG_LV(rng, 1, 0))
    elif kind == 'pandanus':
        q = 2; hd = heading + np.array([0, 0.35]); rs = rise + rng.uniform(-0.12, 0.12, q); D = np.stack([np.cos(rs) * np.cos(hd), np.cos(rs) * np.sin(hd), np.sin(rs)], -1); up = np.stack([-np.sin(rs) * np.cos(hd), -np.sin(rs) * np.sin(hd), np.cos(rs)], -1)
        jg_straps(M, np.repeat(np.asarray(base)[None], q, 0) + D * 0.03, D, up, length * rng.uniform(0.85, 1.1, q), width * 0.95, droop * rng.uniform(1.0, 1.7, q), 0.5, 12, JG_STRAP, Z['dead'] if dead and rng.random() < 0.6 else Z['blade'], JG_LV(rng, q, 0.35 if old else (0.6 if dead else 0.03), 0.12), curl=rng.uniform(-0.5, 0.5, q), power=2.0)
    elif kind == 'bougain':
        q = 4; fl = u0 > 0.4; hd = heading + rng.uniform(0, 6.283, q); rs = rise + rng.uniform(-0.7, 0.7, q); D = np.stack([np.cos(rs) * np.cos(hd), np.cos(rs) * np.sin(hd), np.sin(rs)], -1); B = np.asarray(base) + rng.normal(0, 0.07, (q, 3)) * (1, 1, 0.8); shade = rng.uniform(0.75, 1.2, q)[:, None]
        jg_straps(M, B, D, rng.normal(0, 0.5, (q, 3)) + (0, 0, 1), length * rng.uniform(0.8, 1.2, q), width * 1.1, droop * 0.6, 0.3, 4, lambda t: np.sin(np.pi * np.clip(t, 0, 1) ** 0.75) ** 0.7 + 0.02, Z['petal'] if fl else Z['broad'], np.concatenate([np.array([0.62, 0.035, 0.24]) * shade, 0 * shade], 1) if fl else JG_LV(rng, q, 0.03))
    else:       # creeper, climber: heart-shaped leaves
        big = kind == 'climber'; q = 1 if not big else 2; hd = heading + rng.uniform(-0.5, 0.5, q) * (q > 1); rs = np.full(q, rise) - (0.5 if big else 0); D = np.stack([np.cos(rs) * np.cos(hd), np.cos(rs) * np.sin(hd), np.sin(rs)], -1); up = np.stack([-np.sin(rs) * np.cos(hd), -np.sin(rs) * np.sin(hd), np.cos(rs)], -1)
        ln = length * rng.uniform(0.85, 1.1, q); jg_straps(M, np.asarray(base) + rng.normal(0, 0.05 if big else 0.0, (q, 3)), D, up, ln, ln * (0.62 if big and length < 0.8 else width / length), droop * 0.7, 0.22, 7, JG_HEART, Z['broad'], JG_LV(rng, q, 0.05, 0.13), curl=rng.uniform(-0.4, 0.4, q))
JG_HEART = lambda t: np.interp(t, [0, 0.04, 0.14, 0.28, 0.45, 0.62, 0.78, 0.9, 1.0], [0.25, 0.62, 0.93, 1.0, 0.9, 0.68, 0.42, 0.18, 0.02])


def jg_stem(M, kind, pts, r0, r1, sides, shade):
    """a stalk or a trunk of p36's plants, rounder, along a smooth line, in its own colours"""
    P = np.array([tuple(p) for p in pts], np.float64); n = len(P); m = max(2, (n - 1) * (4 if r0 > 0.03 else 2) + 1); t = np.linspace(0, n - 1, m); i = np.clip(t.astype(int), 0, n - 2); f = (t - i)[:, None]
    g = np.gradient(P, axis=0); a, b = P[i], P[i + 1]; ta, tb = g[i], g[i + 1]; h = (2 * f ** 3 - 3 * f ** 2 + 1) * a + (f ** 3 - 2 * f ** 2 + f) * ta + (-2 * f ** 3 + 3 * f ** 2) * b + (f ** 3 - f ** 2) * tb
    r = r0 + (r1 - r0) * np.linspace(0, 1, m); lo, hi = (((0.030, 0.019, 0.010), (0.075, 0.12, 0.022)) if kind != 'treefern' else ((0.012, 0.008, 0.004), (0.05, 0.033, 0.013))); lo, hi = np.array(lo), np.array(hi)
    if kind == 'taro': c0 = np.array([0.07, 0.1, 0.03]); c1 = np.array([0.1, 0.15, 0.04])
    else: c0, c1 = lo + (hi - lo) * shade[0], lo + (hi - lo) * shade[1]
    wood = kind in ('climber', 'treefern', 'pandanus') and r0 > 0.03
    if kind == 'climber' and r0 > 0.3: c0 = c1 = np.array([0.085, 0.07, 0.05]); r = r * (1 + 0.06 * np.sin(np.linspace(0, 40, m))) + 0.12 * np.exp(-np.linspace(0, 1, m) / 0.05)
    if kind == 'pandanus' and wood: c0 = c1 = np.array([0.13, 0.11, 0.085]); r = r * (1 + 0.05 * np.sin(np.linspace(0, 90, m)))
    if kind == 'banana': r = r * (1 + 0.02 * np.sin(np.linspace(0, 30, m)))
    jg_tube(M, h, r, max(sides, 16 if r0 > 0.05 else (8 if r0 > 0.02 else 5)), JG_SLOT['bark' if wood else 'stem'], c0, c1)


def jg_extras(M, kind, name, dims):
    """what the plain plant lacked: the banana's old sheaths and fruit, the heliconia's hanging flowers"""
    k = int(name.rsplit('_', 1)[1]); rng = np.random.default_rng(900 + k); Z = JG_SLOT
    if kind == 'banana':
        h = dims['height']; r0 = 0.105 + 0.025 * h; m = 26; z = h * rng.uniform(0.02, 0.75, m) ** 1.2; a = rng.uniform(0, 6.283, m); D = np.stack([0 * a, 0 * a, 0 * a + 1.0], -1) + 0.1 * np.stack([np.cos(a), np.sin(a), 0 * a], -1); Bp = np.stack([np.cos(a), np.sin(a), 0 * a], -1)
        jg_straps(M, Bp * (r0 * (1 - 0.35 * z / h))[:, None] + np.stack([0 * a, 0 * a, z], -1), D, Bp, h * rng.uniform(0.14, 0.4, m), 0.17, 0.5, -0.5, 6, lambda t: 1 - 0.8 * t ** 2, Z['dead'], JG_LV(rng, m, 0), curl=rng.uniform(-0.4, 0.4, m))          # dry sheaths peeling off the stem
        if k in (0, 2):
            a = 2.4 + k; d = np.array([math.cos(a), math.sin(a), 0]); t = np.linspace(0, 1, 14)[:, None]; top = np.array([0, 0, h * 0.99]); L_ = 0.36 * h; st = top + d * L_ * 0.75 * np.sin(t * 1.75) + np.array([0, 0, 1]) * (0.22 * L_ * np.sin(t * 3.14) - 1.15 * L_ * np.clip(t - 0.3, 0, 1) ** 1.3)
            jg_tube(M, st, np.linspace(0.028, 0.014, 14), 8, Z['stem'], np.array([0.09, 0.14, 0.03]))
            for j in range(5):
                c = st[6 + j]
                for q in range(13):
                    b = q * 2 * math.pi / 13 + j; o = np.array([math.cos(b), math.sin(b), 0]); s_ = np.linspace(0, 1, 7)[:, None]; fr = c + o * (0.02 + 0.085 * np.sin(s_ * 1.6)) + np.array([0, 0, 1]) * (0.13 * s_ ** 1.6 - 0.01); jg_tube(M, fr, 0.0185 * np.array([0.3, 0.75, 1, 1.02, 0.95, 0.65, 0.18]), 6, Z['stem'], np.array([0.11, 0.2, 0.03]) * rng.uniform(0.85, 1.2))
            s_ = np.linspace(0, 1, 9); jg_tube(M, st[-1] - np.array([0, 0, 0.26]) * s_[:, None], 0.062 * np.sin(np.pi * np.clip(0.12 + 0.88 * s_, 0, 1) ** 0.8) + 0.002, 10, Z['petal'], np.array([0.11, 0.018, 0.04]))
    if kind == 'heliconia':
        for q in range(3 + k % 2):
            a = q * 2.1 + k; d = np.array([math.cos(a), math.sin(a), 0]); sz = dims['height']; hh = sz * rng.uniform(1.25, 1.75); t = np.linspace(0, 1, 16)[:, None]; st = d * (0.15 + 0.7 * sz * t ** 1.5) + np.array([0, 0, 1]) * (hh * np.sin(np.clip(t * 1.35, 0, 1) * 1.571) - 0.95 * sz * np.clip(t - 0.62, 0, 1) ** 1.1 * 2.2)
            jg_tube(M, st, np.linspace(0.014, 0.006, 16), 6, Z['stem'], np.array([0.1, 0.14, 0.03]), np.array([0.4, 0.02, 0.015])); nb = 11; i = np.linspace(8.5, 14.8, nb); i0 = i.astype(int); B = st[i0] + (st[i0 + 1] - st[i0]) * (i - i0)[:, None]; sd = np.cross(d, (0, 0, 1.0)); sg = np.where(np.arange(nb) % 2, 1, -1)[:, None]; D = sd * sg * 0.9 + np.array([0, 0, 0.25]); ln = np.linspace(0.19, 0.08, nb) * sz
            for part, (c0, off) in enumerate((((0.55, 0.018, 0.012), 0.0), ((0.62, 0.36, 0.02), 0.55))): jg_straps(M, B + jg_norm(D) * (ln * off)[:, None], D, np.tile((0, 0, 1.0), (nb, 1)), ln * (1 - off), ln * (0.42 if not part else 0.26), -0.2, 0.9, 5, (lambda t: 1.0 - 0.9 * t ** 1.5) if not part else (lambda t: 1 - 0.97 * t), Z['petal'], np.tile(np.array([*c0, 0]), (nb, 1)))
