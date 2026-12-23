# SALTLINE bake part: runs inside bake.py's namespace. Owner: setting the scanned plants and rocks out for the frames rendered here.
# A scanned model file often holds several plants side by side (shrub_03 four, calathea five, grass_medium_01 seventeen). Instancing
# the whole file at every place put all of them there, metres apart: one landed in the road (seen 22 December). Here each place
# gets ONE plant of the file, turned about its own foot. The playable export (p90_area.py) has always done it this way.
# ==================================================================== built things as real surfaces (23 December, night)
# Boards with thickness and gaps, wavy tin with nails and rust runs, turned porcelain, ropes and nets. Shapes are plain numpy (HBMesh);
# every vertex carries a colour and, in the fourth channel, how worn it is there; the materials below read both. Frames only.
import numpy as np
HB_ON = not AREA_RUN and os.environ.get('HB', '1') != '0'


def hb_I(): return np.eye(4)
def hb_T(x, y, z): m = np.eye(4); m[:3, 3] = (x, y, z); return m
def hb_R(ax, a):
    c, s = math.cos(a), math.sin(a); m = np.eye(4); i, j = {'X': (1, 2), 'Y': (2, 0), 'Z': (0, 1)}[ax]; m[i, i] = m[j, j] = c; m[i, j] = -s; m[j, i] = s; return m
def hb_P(M, p): p = np.asarray(p, np.float64); return p @ M[:3, :3].T + M[:3, 3]
def hb_u(v): v = np.asarray(v, np.float64); return v / max(1e-9, float(np.linalg.norm(v)))
def hb_mix(a, b, t): return tuple(a[k] * (1 - t) + b[k] * t for k in range(3))
HB_CUBE = np.array([(x, y, z) for z in (-.5, .5) for y in (-.5, .5) for x in (-.5, .5)])
HB_FACE = (((4, 5, 7, 6), 0, 1), ((0, 2, 3, 1), 1, 0), ((0, 1, 5, 4), 0, 2), ((3, 2, 6, 7), 0, 2), ((2, 0, 4, 6), 1, 2), ((1, 3, 7, 5), 1, 2))


class HBMesh:
    """per material: vertices, four-cornered faces, a UV in metres (first along the grain or the way water runs) and a colour a vertex"""
    def __init__(s, seed=0): s.d = {}; s.rng = np.random.default_rng(seed); s.quads = 0
    def add(s, mat, V, F, UV, C, smooth):
        e = s.d.setdefault(mat, dict(v=[], f=[], u=[], c=[], s=[], n=0)); V = np.asarray(V, np.float32).reshape(-1, 3); F = np.asarray(F, np.int32).reshape(-1, 4)
        C = np.asarray(C, np.float32); C = np.broadcast_to(C, (len(V), 4)) if C.ndim == 1 else C.reshape(-1, 4)
        e['v'].append(V); e['f'].append(F + e['n']); e['u'].append(np.asarray(UV, np.float32).reshape(-1, 2)); e['c'].append(C); e['s'].append(np.full(len(F), smooth, bool)); e['n'] += len(V); s.quads += len(F)
    def merge(s, o):
        for mat, e in o.d.items():
            q = s.d.setdefault(mat, dict(v=[], f=[], u=[], c=[], s=[], n=0))
            q['f'] += [f + q['n'] for f in e['f']]; q['n'] += e['n']
            for k in 'vucs': q[k] += e[k]
        s.quads += o.quads
    def jit(s, col, a=0.08):
        """a colour a little different from its neighbour's: no two boards aged alike"""
        k = 1 + s.rng.uniform(-a, a); return tuple(max(0.0, c * k * (1 + s.rng.uniform(-a, a) * 0.3)) for c in col)
    def box(s, mat, M, sx, sy, sz, col, wear=0.0, end=0.0):
        """a board; its grain along its longest side; end: how much more worn its two ends are"""
        S3 = np.array((sx, sy, sz), np.float64); L = HB_CUBE * S3; ax = int(np.argmax(S3)); u0, v0 = s.rng.uniform(0, 60, 2); V = []; U = []; C = []
        W = hb_P(M, L)
        for idx, a, b in HB_FACE:
            g, h = (a, b) if ax == a else ((b, a) if ax == b else (a, b)); q = L[list(idx)]; V.append(W[list(idx)]); U.append(np.stack([q[:, g] + u0, q[:, h] + v0 + 3.1 * a + 1.7 * b], -1))
        c = np.tile(np.append(np.asarray(col[:3], np.float64), wear), (24, 1))
        if end: q_ = np.concatenate([L[list(i)][:, ax] for i, _, _ in HB_FACE]); c[:, 3] += end * (q_ < 0 if s.rng.random() < 0.5 else q_ > 0)
        s.add(mat, np.concatenate(V), np.arange(24).reshape(6, 4), np.concatenate(U), c, False)
    def bar(s, mat, a, b, w, t, col, wear=0.0, up=(0, 0, 1)):
        """a straight board from a to b, w wide, t thick (t along `up` as near as it can)"""
        a = np.asarray(a, np.float64); b = np.asarray(b, np.float64); d = b - a; L = float(np.linalg.norm(d))
        if L < 1e-4: return
        x = d / L; y = np.cross(np.asarray(up, np.float64), x); y = hb_u(y) if np.linalg.norm(y) > 1e-3 else hb_u(np.cross((0.0, 1.0, 0.0), x)); z = np.cross(x, y)
        M = np.eye(4); M[:3, 0] = x; M[:3, 1] = y; M[:3, 2] = z; M[:3, 3] = (a + b) / 2; s.box(mat, M, L, w, t, col, wear)
    def grid(s, mat, P, UV, C, smooth=True, close=False):
        P = np.asarray(P, np.float64); r, c = P.shape[:2]; i = np.arange(r * c).reshape(r, c); F = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1)
        C = np.asarray(C, np.float64); s.add(mat, P, F, np.broadcast_to(UV, (r, c, 2)), np.broadcast_to(C, (r, c, 4)).reshape(-1, 4), smooth)
    def tube(s, mat, pts, rad, sides, col, wear=0.0, cap=True, smooth=True):
        P = np.asarray(pts, np.float64); n = len(P); rad = np.broadcast_to(np.asarray(rad, np.float64), (n,)); d = np.gradient(P, axis=0) if n > 2 else np.repeat((P[1] - P[0])[None], 2, 0); d = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        ref = np.array([0.0, 0.0, 1.0]) if abs(d[:, 2]).max() < 0.9 else np.array([1.0, 0.0, 0.0]) if abs(d[:, 0]).max() < 0.9 else np.array([0.577, 0.577, 0.577]); x = np.cross(d, ref); x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9); y = np.cross(d, x)
        a = np.linspace(0, 2 * np.pi, sides + 1); R = (np.cos(a)[None, :, None] * x[:, None] + np.sin(a)[None, :, None] * y[:, None]) * rad[:, None, None] + P[:, None]
        ln = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]) + s.rng.uniform(0, 60); uv = np.stack(np.broadcast_arrays(ln[:, None], (a * float(rad.mean()))[None] + s.rng.uniform(0, 60)), -1)
        C = np.asarray(col, np.float64); C = np.broadcast_to(np.append(C[:3], wear), (n, sides + 1, 4)) if C.ndim == 1 else np.broadcast_to(C[:, None], (n, sides + 1, 4)); s.grid(mat, R, uv, C, smooth)
        if cap:
            for e in (0, n - 1): s.grid(mat, np.stack([R[e], np.broadcast_to(P[e], R[e].shape)]), np.stack([uv[e], uv[e]]), np.stack([C[e], C[e]]), False)
    def lathe(s, mat, M, prof, seg, col, wear=0.0, smooth=True):
        """a turned thing: prof [(radius, height)...] round the frame's upright"""
        p = np.asarray(prof, np.float64); a = np.linspace(0, 2 * np.pi, seg + 1); R = np.stack([np.cos(a)[None] * p[:, :1], np.sin(a)[None] * p[:, :1], np.broadcast_to(p[:, 1:2], (len(p), seg + 1))], -1)
        ln = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]) + s.rng.uniform(0, 60); uv = np.stack(np.broadcast_arrays(ln[:, None], (a * max(p[:, 0].max(), 0.01))[None] + s.rng.uniform(0, 60)), -1)
        c = np.asarray(col, np.float64); c = np.broadcast_to(np.append(c[:3], wear), (len(p), seg + 1, 4)) if c.ndim == 1 else np.broadcast_to(c[:, None], (len(p), seg + 1, 4)); s.grid(mat, hb_P(M, R), uv, c, smooth)
    def ball(s, mat, c, r, col, wear=0.0, seg=8, squash=1.0):
        t = np.linspace(0, np.pi, max(4, seg // 2) + 1); s.lathe(mat, hb_T(*c), [(r * math.sin(q) + 1e-5, -r * squash * math.cos(q)) for q in t], seg, col, wear)
    def rope(s, mat, a, b, sag, r, col, n=10, sides=4, wear=0.0):
        a = np.asarray(a, np.float64); b = np.asarray(b, np.float64); t = np.linspace(0, 1, n + 1)[:, None]; P = a * (1 - t) + b * t; P[:, 2] -= (sag * 4 * t * (1 - t))[:, 0]; s.tube(mat, P, r, sides, col, wear, cap=False); return P


# ---------------------------------------------------------------- the materials: colour and wear come from the vertices
def hb_mat(kind):
    m = bpy.data.materials.get('hb_' + kind)
    if m: return m
    m = bpy.data.materials.new('hb_' + kind); m.use_nodes = True; nt = m.node_tree; pb = nt.nodes['Principled BSDF']; N = nt.nodes.new; Lk = nt.links.new
    pb.inputs['Roughness'].default_value = 0.8
    at = N('ShaderNodeAttribute'); at.attribute_name = 'lv'; Lk(at.outputs['Color'], pb.inputs['Base Color'])
    uv = N('ShaderNodeUVMap'); uv.uv_map = 'UVMap'
    def nz(su, sv, detail=5.0, rough=0.6, off=0.0):
        mp = N('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (su, sv, 1.0); mp.inputs['Location'].default_value = (off, off * 0.7, 0.0); Lk(uv.outputs[0], mp.inputs['Vector'])
        n = N('ShaderNodeTexNoise'); n.noise_dimensions = '2D'; n.inputs['Scale'].default_value = 1.0; n.inputs['Detail'].default_value = detail; n.inputs['Roughness'].default_value = rough; Lk(mp.outputs[0], n.inputs['Vector']); return n.outputs['Fac']
    def mr(x, a, b, c, d):
        r = N('ShaderNodeMapRange'); r.inputs[1].default_value = a; r.inputs[2].default_value = b; r.inputs[3].default_value = c; r.inputs[4].default_value = d; Lk(x, r.inputs[0]); return r.outputs[0]
    def ma(op, a, b):
        q = N('ShaderNodeMath'); q.operation = op
        for k, v in enumerate((a, b)):
            if isinstance(v, (int, float)): q.inputs[k].default_value = v
            else: Lk(v, q.inputs[k])
        return q.outputs[0]
    def scl(c, f): v = N('ShaderNodeVectorMath'); v.operation = 'SCALE'; (Lk(c, v.inputs[0]) if not isinstance(c, tuple) else setattr(v.inputs[0], 'default_value', c)); Lk(f, v.inputs['Scale']); return v.outputs[0]
    def mx(f, a, b):
        q = N('ShaderNodeMix'); q.data_type = 'RGBA'; Lk(f, q.inputs[0])
        for k, v in ((6, a), (7, b)):
            if isinstance(v, tuple): q.inputs[k].default_value = v + (1.0,)
            else: Lk(v, q.inputs[k])
        return q.outputs[2]
    def bump(h, dist, st=0.6, soft=0.0):
        b = N('ShaderNodeBump'); b.inputs['Strength'].default_value = st; b.inputs['Distance'].default_value = dist; Lk(h, b.inputs['Height'])
        if soft: v = N('ShaderNodeBevel'); v.samples = 3; v.inputs['Radius'].default_value = soft; Lk(v.outputs[0], b.inputs['Normal'])
        Lk(b.outputs[0], pb.inputs['Normal'])
    col = at.outputs['Color']; wear = at.outputs['Alpha']
    if kind in ('wood', 'paint'):
        g = nz(1.5, 42.0, 6.0, 0.62); tone = nz(0.45, 3.0, 3.0, 0.5, 7.0); crack = mr(nz(0.9, 95.0, 3.0, 0.5, 19.0), 0.62, 0.7, 1.0, 0.42)
        sh = ma('MULTIPLY', ma('MULTIPLY', mr(g, 0.3, 0.72, 0.62, 1.28), mr(tone, 0.3, 0.7, 0.8, 1.16)), crack)
        if kind == 'wood': Lk(scl(col, sh), pb.inputs['Base Color']); bump(ma('ADD', ma('MULTIPLY', g, 0.6), crack), 0.003, 0.6, 0.004)
        else:
            # paint: chips along the grain where it is worn, chalked by the sun, a little brown run here and there
            n = nz(2.6, 13.0, 8.0, 0.66, 3.0); lo = ma('SUBTRACT', 0.74, ma('MULTIPLY', wear, 0.44)); m_ = ma('MULTIPLY', ma('SUBTRACT', n, lo), 28.0); cl = N('ShaderNodeClamp'); Lk(m_, cl.inputs[0]); m_ = cl.outputs[0]
            pc = scl(col, ma('MULTIPLY', mr(nz(0.6, 5.0, 5.0, 0.6, 11.0), 0.3, 0.72, 0.8, 1.08), mr(g, 0.3, 0.7, 0.94, 1.03)))
            Lk(mx(m_, pc, scl((0.36, 0.315, 0.26), sh)), pb.inputs['Base Color']); Lk(mr(m_, 0.0, 1.0, 0.58, 0.86), pb.inputs['Roughness']); bump(ma('SUBTRACT', ma('MULTIPLY', g, 0.35), ma('MULTIPLY', m_, 0.5)), 0.0025, 0.5, 0.004)
    elif kind in ('tin', 'steel'):
        a = nz(0.8, 7.0, 7.0, 0.62) if kind == 'tin' else nz(9.0, 9.0, 7.0, 0.62); b = nz(9.0, 9.0, 5.0, 0.6, 5.0)
        lo = ma('SUBTRACT', 0.76, ma('MULTIPLY', wear, 0.46)); cl = N('ShaderNodeClamp'); Lk(ma('MULTIPLY', ma('SUBTRACT', ma('ADD', ma('MULTIPLY', a, 0.72), ma('MULTIPLY', b, 0.28)), lo), 13.0), cl.inputs[0]); m_ = cl.outputs[0]
        rust = mx(mr(b, 0.35, 0.65, 0.0, 1.0), (0.16, 0.07, 0.032), (0.37, 0.18, 0.075)); base = scl(col, mr(nz(1.2, 3.5, 4.0, 0.55, 13.0), 0.3, 0.7, 0.82, 1.08))
        Lk(mx(m_, base, rust), pb.inputs['Base Color']); Lk(mr(m_, 0.0, 1.0, 0.45 if kind == 'tin' else 0.7, 0.0), pb.inputs['Metallic']); Lk(mr(m_, 0.0, 1.0, 0.46, 0.9), pb.inputs['Roughness'])
    elif kind == 'stone':
        a = nz(3.0, 3.0, 8.0, 0.65); b = nz(26.0, 26.0, 4.0, 0.6, 9.0); Lk(scl(col, ma('MULTIPLY', mr(a, 0.3, 0.7, 0.72, 1.14), mr(b, 0.3, 0.7, 0.86, 1.1))), pb.inputs['Base Color']); pb.inputs['Roughness'].default_value = 0.92; bump(ma('ADD', a, ma('MULTIPLY', b, 0.4)), 0.006, 0.5, 0.008)
    elif kind == 'plain': Lk(scl(col, mr(nz(3.0, 9.0, 5.0), 0.3, 0.7, 0.84, 1.08)), pb.inputs['Base Color']); pb.inputs['Roughness'].default_value = 0.6
    elif kind == 'gloss': pb.inputs['Roughness'].default_value = 0.16
    elif kind == 'glass': pb.inputs['Roughness'].default_value = 0.06
    elif kind in ('cloth', 'leaf'):
        Lk(scl(col, mr(nz(2.0, 6.0, 5.0), 0.3, 0.7, 0.86, 1.08)), pb.inputs['Base Color']); pb.inputs['Roughness'].default_value = 0.95 if kind == 'cloth' else 0.42
        tr = N('ShaderNodeBsdfTranslucent'); Lk(at.outputs['Color'], tr.inputs['Color']); ms = N('ShaderNodeMixShader'); ms.inputs[0].default_value = 0.32; out = nt.nodes['Material Output']; Lk(pb.outputs[0], ms.inputs[1]); Lk(tr.outputs[0], ms.inputs[2]); Lk(ms.outputs[0], out.inputs['Surface'])
    elif kind == 'net':
        # cord 4 mm thick knotted every 6 cm, the holes open: UV in metres
        sx = N('ShaderNodeSeparateXYZ'); Lk(uv.outputs[0], sx.inputs[0]); f = []
        for k in (0, 1): q = ma('FRACT', ma('MULTIPLY', sx.outputs[k], 16.0), 0.0); f.append(ma('GREATER_THAN', q, 0.88))
        Lk(ma('MAXIMUM', f[0], f[1]), pb.inputs['Alpha']); pb.inputs['Roughness'].default_value = 0.9
    return m


def hb_build(H, name):
    """the mesh collector's shapes as Blender objects, one a material"""
    out = []
    for kind, e in H.d.items():
        v = np.concatenate(e['v']); f = np.concatenate(e['f']); u = np.concatenate(e['u']); c = np.concatenate(e['c']); sm = np.concatenate(e['s'])
        me = bpy.data.meshes.new('hb_%s_%s' % (name, kind)); me.vertices.add(len(v)); me.vertices.foreach_set('co', v.ravel()); me.loops.add(f.size); me.loops.foreach_set('vertex_index', f.ravel())
        me.polygons.add(len(f)); me.polygons.foreach_set('loop_start', np.arange(0, f.size, 4, dtype=np.int32)); me.polygons.foreach_set('use_smooth', sm)
        ul = me.uv_layers.new(name='UVMap'); ul.data.foreach_set('uv', u[f.ravel()].ravel()); at = me.attributes.new('lv', 'FLOAT_COLOR', 'POINT'); at.data.foreach_set('color', c.astype(np.float32).ravel())
        me.materials.append(hb_mat(kind)); me.update(calc_edges=True); o = bpy.data.objects.new('hb_%s_%s' % (name, kind), me); scn.collection.objects.link(o); out.append(o)
    return out


# ---------------------------------------------------------------- walls, roofs, windows
HB_GREYWOOD = (0.40, 0.355, 0.30); HB_BROWN = (0.27, 0.20, 0.14); HB_ZINC = (0.60, 0.62, 0.62); HB_NAIL = (0.17, 0.09, 0.05); HB_ROPE = (0.50, 0.43, 0.30)


def hb_cut(lo, hi, holes):
    """the stretch lo..hi with the holes [(a, b)...] taken out of it"""
    parts = [(lo, hi)]
    for a, b in holes: parts = [q for p in parts for q in ((p[0], min(p[1], a)), (max(p[0], b), p[1])) if q[1] - q[0] > 0.02]
    return parts


def hb_vwall(H, M, w, hf, col, wear=0.3, holes=(), z0=-0.12, bw=0.15, mat='paint', nails=True):
    """upright boards along local x, outside toward -y; hf(x) the wall's height; holes [(x0, x1, z0, z1)]"""
    n = max(3, int(round(w / bw))); b = w / n; r = H.rng
    for k in range(n):
        x = -w / 2 + (k + 0.5) * b; top = min(hf(x - b / 2), hf(x + b / 2)) + r.uniform(-0.015, 0.0); c = H.jit(col, 0.09); wr = wear + r.uniform(-0.12, 0.16)
        for a, e in hb_cut(z0 + r.uniform(-0.03, 0.03), top, [(h[2], h[3]) for h in holes if h[0] < x < h[1]]):
            H.box(mat, M @ hb_T(x + r.uniform(-0.002, 0.002), r.uniform(-0.005, 0.003), (a + e) / 2) @ hb_R('Y', r.uniform(-0.004, 0.004)), b - r.uniform(0.004, 0.011), 0.022, e - a, c, wr, 0.22 if a < 0.1 else 0.0)
        if nails:
            for z in (0.22, top - 0.2):
                if not any(h[0] < x < h[1] and h[2] < z < h[3] for h in holes): H.box('steel', M @ hb_T(x, -0.013, z), 0.011, 0.006, 0.011, HB_NAIL, 1.0)


def hb_lapwall(H, M, w, h0, h1, col, wear=0.25, holes=(), bw=0.15, half=None):
    """lapped boards lying level, each leaning out over the one below, so that each throws its line of shadow; half(z): half the wall's width at that height"""
    r = H.rng; n = int(math.ceil((h1 - h0) / bw))
    for k in range(n):
        z = h0 + (k + 0.5) * bw; hw = w / 2 if half is None else min(w / 2, half(z + bw * 0.4))
        if hw < 0.06: continue
        for a, e in hb_cut(-hw, hw, [(h_[0], h_[1]) for h_ in holes if h_[2] < z + 0.02 and h_[3] > z - 0.02]):
            cuts = [a] + ([r.uniform(a + 0.8, e - 0.8)] if e - a > 3.0 else []) + [e]
            for p, q in zip(cuts[:-1], cuts[1:]):
                H.box('paint', M @ hb_T((p + q) / 2, -0.012 + r.uniform(-0.002, 0.002), z) @ hb_R('X', -0.13) @ hb_R('Y', r.uniform(-0.0015, 0.0015)), q - p - 0.004, 0.018, bw + 0.03, H.jit(col, 0.06), wear + r.uniform(-0.1, 0.14) + (0.2 if k == 0 else 0), 0.12)


def hb_window(H, M, w, h, frame, shutter=None, open_=2.6, bars=True):
    """a window with its middle at M: casing, sill, mullion, glass set back, and a pair of boarded shutters swung back on their hinges"""
    for sx in (-1, 1): H.box('paint', M @ hb_T(sx * (w / 2 + 0.035), -0.03, 0), 0.075, 0.05, h + 0.15, frame, 0.3)
    H.box('paint', M @ hb_T(0, -0.035, h / 2 + 0.045), w + 0.2, 0.06, 0.09, frame, 0.3); H.box('paint', M @ hb_T(0, -0.06, -h / 2 - 0.03), w + 0.24, 0.13, 0.045, frame, 0.55)
    H.box('glass', M @ hb_T(0, 0.035, 0), w, 0.006, h, (0.02, 0.026, 0.028))
    if bars:
        H.box('paint', M @ hb_T(0, 0.02, 0), 0.04, 0.035, h, frame, 0.3); H.box('paint', M @ hb_T(0, 0.02, h * 0.12), w, 0.03, 0.035, frame, 0.3)
    if shutter:
        for sx in (-1, 1):
            Mh = M @ hb_T(sx * w / 2, -0.055, 0) @ hb_R('Z', -sx * (open_ + H.rng.uniform(-0.25, 0.2))) @ hb_T(-sx * w / 4, 0, 0); sw = w / 2
            for x in (-sw / 2 + 0.03, sw / 2 - 0.03): H.box('paint', Mh @ hb_T(x, 0, 0), 0.055, 0.032, h, shutter, 0.35)
            for z in (-h / 2 + 0.035, 0, h / 2 - 0.035): H.box('paint', Mh @ hb_T(0, 0, z), sw - 0.11, 0.032, 0.065, shutter, 0.35)
            nl = max(5, int(h / 0.075))
            for k in range(nl): H.box('paint', Mh @ hb_T(0, 0, -h / 2 + (k + 0.5) * h / nl) @ hb_R('X', 0.7), sw - 0.1, 0.01, 0.062, H.jit(shutter, 0.05), 0.3)


def hb_door(H, M, w, h, col, frame, open_=0.0):
    """a door of upright boards with its casing, ledges and brace, hung at its left edge; M: the middle of its foot"""
    for sx in (-1, 1): H.box('paint', M @ hb_T(sx * (w / 2 + 0.04), -0.03, h / 2), 0.085, 0.06, h + 0.05, frame, 0.35)
    H.box('paint', M @ hb_T(0, -0.035, h + 0.05), w + 0.26, 0.07, 0.1, frame, 0.35); H.box('wood', M @ hb_T(0, -0.06, -0.01), w + 0.12, 0.2, 0.04, HB_GREYWOOD)
    Mh = M @ hb_T(-w / 2, -0.01, 0) @ hb_R('Z', -open_) @ hb_T(w / 2, 0, 0); n = max(4, int(w / 0.13))
    for k in range(n): H.box('paint', Mh @ hb_T(-w / 2 + (k + 0.5) * w / n, 0, h / 2), w / n - 0.004, 0.028, h - 0.02, H.jit(col, 0.06), 0.3 + H.rng.uniform(-0.1, 0.12), 0.25)
    for z in (0.28, h * 0.52, h - 0.28): H.box('paint', Mh @ hb_T(0, -0.024, z), w - 0.08, 0.022, 0.1, col, 0.35)
    H.box('steel', Mh @ hb_T(w / 2 - 0.09, -0.045, h * 0.47), 0.035, 0.05, 0.16, (0.2, 0.19, 0.17), 0.5)
    if open_: H.box('glass', M @ hb_T(0, 0.25, h / 2), w, 0.01, h, (0.02, 0.018, 0.016))


def hb_sheets(H, P0, ex, es, en, w, L, col=HB_ZINC, wear=0.42, wave=0.076, amp=0.009, purl=(), nails=True):
    """corrugated sheets, really wavy, lapped side by side and end over end: P0 the upper corner, ex along the ridge, es down the slope, en outward"""
    r = H.rng; P0, ex, es, en = (np.asarray(q, np.float64) for q in (P0, ex, es, en)); sw = wave * 10; ns = max(1, int(math.ceil((w - 0.05) / (sw - wave)))); st = (w - sw) / max(1, ns - 1) if ns > 1 else 0; rows = max(1, int(math.ceil(L / 2.6))); rl = L / rows
    for q in range(rows):
        y0 = q * rl; y1 = min(L, (q + 1) * rl + (0.12 if q < rows - 1 else 0)); t = np.linspace(0, 1, 5)
        for k in range(ns):
            x0 = k * st; x = np.linspace(0, sw, 61); sk = r.uniform(-0.012, 0.012); of = r.uniform(-0.03, 0.03) if q == rows - 1 else 0.0; Lh = (0.006 if k % 2 else 0.0) + 0.012 * (rows - 1 - q); up = r.uniform(0.0, 0.05) if r.random() < 0.3 else 0.008; side = r.choice((-1, 1))
            X, Tt = np.meshgrid(x, t); Y = y0 + (y1 - y0 + of) * Tt; h = amp * np.sin(2 * np.pi * (x0 + X) / wave) + Lh + (up * np.maximum(0, Tt - 0.72) / 0.28 * (0.5 + 0.5 * side * (X / sw * 2 - 1)) ** 2 if q == rows - 1 else 0)
            P = P0 + ex * (x0 + X + sk * Tt)[..., None] + es * Y[..., None] + en * h[..., None]; c = np.zeros((5, 61, 4)); c[..., :3] = H.jit(col, 0.07); old = r.random() ** 3 * 0.25; c[..., 3] = wear + old + 0.2 * np.maximum(0, Tt - 0.7) / 0.3 + 0.1 * (np.abs(X / sw - 0.5) > 0.46)
            H.grid('tin', P, np.stack([Y + r.uniform(0, 60) * 0 + k * 3.7, X + k * 5.1 + q * 9.0], -1), c)
    if nails:
        for y in purl:
            for x in np.arange(wave * 0.25, w, wave * 3):
                M = np.eye(4); M[:3, 0] = ex; M[:3, 1] = es; M[:3, 2] = en; M[:3, 3] = P0 + ex * x + es * (y + r.uniform(-0.01, 0.01)) + en * (amp + 0.012); H.lathe('steel', M, [(0.016, -0.004), (0.011, 0.005), (1e-4, 0.009)], 6, HB_NAIL, 0.9)


def hb_gable(H, M, w, d, he, hr, oe=0.45, og=0.4, col=HB_ZINC, wear=0.42, trim=(0.8, 0.8, 0.76)):
    """a two-sided roof, its ridge along x: rafters whose ends show under the eaves, battens, lapped tin, barge boards, a bent ridge cap"""
    tan = (hr - he) / (d / 2); ang = math.atan(tan); W = w + 2 * og; run = d / 2 + oe; L = run / math.cos(ang); ex = M[:3, 0]; zu = M[:3, 2]
    for sy in (-1, 1):
        yo = M[:3, 1] * sy; es = hb_u(yo * math.cos(ang) - zu * math.sin(ang)); en = hb_u(yo * math.sin(ang) + zu * math.cos(ang)); top = hb_P(M, (0, 0, hr)); P0 = top - ex * (W / 2) + en * 0.115
        nr = max(3, int(round(w / 0.8)))
        for k in range(nr + 1): p = top + ex * (-w / 2 + k * w / nr) + en * 0.02; H.bar('wood', p, p + es * (L - 0.05), 0.05, 0.11, H.jit(HB_GREYWOOD, 0.1), 0, en)
        purl = [0.18 + (L - 0.34) * k / max(2, int(L / 0.75)) for k in range(max(2, int(L / 0.75)) + 1)]
        for y in purl: p = top + es * y + en * 0.092; H.bar('wood', p - ex * (W / 2 - 0.02), p + ex * (W / 2 - 0.02), 0.05, 0.035, H.jit(HB_GREYWOOD, 0.1), 0, en)
        hb_sheets(H, P0 + en * 0.006, ex, es, en, W, L + 0.05, col, wear, purl=purl)
        for sx in (-1, 1): p = top + ex * sx * (W / 2 + 0.012) + en * 0.045; H.bar('paint', p, p + es * (L + 0.02), 0.024, 0.17, trim, 0.42, en)
        p = top + es * (L - 0.04) + en * 0.03; H.bar('paint', p - ex * (W / 2), p + ex * (W / 2), 0.022, 0.13, trim, 0.4)
    top = hb_P(M, (0, 0, hr)); n = max(2, int(W / 1.8))                                       # the ridge cap, in lapped lengths
    for k in range(n):
        a = top + ex * (-W / 2 + k * W / n - 0.03); b = top + ex * (-W / 2 + (k + 1) * W / n + 0.03); Y = M[:3, 1]; off = 0.004 * (k % 2); sec = [(-0.2, -0.2 * tan), (-0.03, -0.012), (0.03, -0.012), (0.2, -0.2 * tan)]
        P = np.stack([np.stack([e + Y * q[0] + zu * (q[1] + 0.155 + off) for e in (a, b)]) for q in sec]); U = np.stack([np.stack([(j * 0.17, i * 1.8 + k * 3.0) for i in range(2)]) for j in range(4)]); H.grid('tin', P, U, np.append(H.jit(col, 0.05), wear + 0.1), False)


# ---------------------------------------------------------------- things people keep
def hb_pot(H, p, r, h, col, kind, seed, green=(0.10, 0.23, 0.045), flower=None):
    """a pot with a plant in it: 'strap' arching blades, 'bush' small leaves on stems"""
    M = hb_T(*p); H.lathe('stone', M, [(1e-4, 0.01), (r * 0.68, 0.0), (r * 0.92, h * 0.72), (r * 0.96, h * 0.8), (r * 1.1, h * 0.8), (r * 1.1, h), (r * 0.96, h), (r * 0.9, h * 0.86), (1e-4, h * 0.88)], 18, H.jit(col, 0.12), 0.0)
    g = np.random.default_rng(seed); n = 26 if kind == 'strap' else 46; c0 = np.array(p, np.float64) + (0, 0, h * 0.86)
    for k in range(n):
        a = g.uniform(0, 6.283); dr = np.array((math.cos(a), math.sin(a), 0.0)); sd = np.array((-dr[1], dr[0], 0.0)); c = np.array(green) * g.uniform(0.7, 1.35)
        if kind == 'strap': L = g.uniform(0.35, 0.75) * (h + r) * 1.5; el = g.uniform(0.5, 1.4); t = np.linspace(0, 1, 7)[:, None]; P = c0 + dr * (t * math.cos(el) + 0.25 * t * t) * L + np.array((0, 0, 1.0)) * (t * math.sin(el) - 0.55 * t * t) * L; w = 0.022 * np.sin(np.pi * (0.12 + 0.88 * (1 - t))) + 0.002
        else: b = c0 + dr * g.uniform(0, r * 1.25) + np.array((0, 0, g.uniform(0.02, 1.0) * (h * 1.1 + 0.12))); L = g.uniform(0.09, 0.17); el = g.uniform(-0.3, 0.9); t = np.linspace(0, 1, 4)[:, None]; P = b + dr * t * L * math.cos(el) + np.array((0, 0, 1.0)) * (t * math.sin(el) - 0.3 * t * t) * L; w = 0.034 * np.sin(np.pi * (0.08 + 0.9 * t)) + 0.002
        if flower is not None and kind == 'bush' and k % 4 == 0: c = np.array(flower) * g.uniform(0.8, 1.2)
        H.grid('leaf', np.stack([P - sd * w, P + sd * w], 1) + np.array((0, 0, 0.0)), np.stack([np.stack([t[:, 0], 0 * t[:, 0]], -1), np.stack([t[:, 0], 0 * t[:, 0] + 0.05], -1)], 1), np.append(c, 0))


def hb_crate(H, M, L=0.62, W=0.42, h=0.3, col=(0.46, 0.37, 0.25), full=None):
    """a slatted fish crate; full: a colour of what is in it (floats, coconuts)"""
    for sx in (-1, 1):
        for k in range(3): H.box('wood', M @ hb_T(sx * (L / 2), 0, (k + 0.5) * h / 3), 0.016, W, h / 3 - 0.022, H.jit(col, 0.14))
        for sy in (-1, 1): H.box('wood', M @ hb_T(sx * (L / 2 - 0.025), sy * (W / 2 - 0.025), h / 2), 0.035, 0.035, h, H.jit(col, 0.1))
    for sy in (-1, 1):
        for k in range(3): H.box('wood', M @ hb_T(0, sy * (W / 2 + 0.008), (k + 0.5) * h / 3), L + 0.03, 0.014, h / 3 - 0.022, H.jit(col, 0.14))
    for k in range(5): H.box('wood', M @ hb_T(-L / 2 + (k + 0.5) * L / 5, 0, 0.02), L / 5 - 0.015, W, 0.014, H.jit(col, 0.12))
    if full is not None:
        for k in range(9): q = hb_P(M, (H.rng.uniform(-0.36, 0.36) * L, H.rng.uniform(-0.34, 0.34) * W, h * 0.78 + H.rng.uniform(-0.04, 0.05))); H.ball('plain', q, 0.075, H.jit(full, 0.15), 0, 10)


def hb_net(H, A, B, drop, col=(0.10, 0.24, 0.22), n=22, m=8, floats=(0.85, 0.36, 0.05), out=(0, -1, 0)):
    """a fishing net hung in swags from A to B, bunched in folds, a line of cork floats along its head rope"""
    A = np.asarray(A, np.float64); B = np.asarray(B, np.float64); o = np.asarray(out, np.float64); r = H.rng; t = np.linspace(0, 1, n + 1); sw = 0.13 * np.abs(np.sin(np.pi * t * 3)); ph = r.uniform(0, 6); W = float(np.linalg.norm(B - A)); P = np.zeros((m + 1, n + 1, 3)); U = np.zeros((m + 1, n + 1, 2))
    for j in range(m + 1): v = j / m; P[j] = A * (1 - t)[:, None] + B * t[:, None] + o * (0.03 + (0.05 + 0.08 * v) * (0.5 + 0.5 * np.sin(t * 23 + ph + v)))[:, None]; P[j, :, 2] -= sw + v * drop * (0.8 + 0.2 * np.sin(t * 9 + ph)); U[j, :, 0] = v * drop * 1.1; U[j, :, 1] = t * W * 1.7
    H.grid('net', P, U, np.append(col, 0)); H.grid('net', P + o * 0.035, U * 1.0 + 0.021, np.append(np.array(col) * 1.3, 0)); H.tube('plain', P[0], 0.009, 5, HB_ROPE, cap=False)
    for k in range(1, n, 2): H.ball('plain', P[0, k] + o * 0.03, 0.045, H.jit(floats, 0.12), 0, 8, 1.35)


def hb_board(H, M, L=2.1, w=0.52, col=(0.83, 0.82, 0.74), band=(0.08, 0.36, 0.46)):
    """a surfboard: its foot at M, standing up along z, its deck toward -y"""
    t = np.linspace(0, 1, 25); hw = w / 2 * np.clip(np.sin(np.pi * np.clip(t, 0, 1) ** 0.82), 0, 1) ** 0.62 * (0.92 + 0.08 * t); hw[0] = 0.05; hw[-1] = 0.004; a = np.linspace(0, 2 * np.pi, 19); th = 0.033 * np.sin(np.pi * np.clip(t * 0.9 + 0.06, 0, 1)) ** 0.6 + 0.003; rock = 0.13 * np.maximum(0, t - 0.6) ** 2 * 3 + 0.03 * np.maximum(0, 0.2 - t)
    P = np.stack([hw[:, None] * np.cos(a)[None], -th[:, None] * np.sign(np.sin(a))[None] * np.abs(np.sin(a))[None] ** 0.8 - rock[:, None], np.broadcast_to((t * L)[:, None], (25, 19))], -1); C = np.zeros((25, 19, 4)); C[..., :3] = col
    C[(t > 0.62) & (t < 0.68), :, :3] = band; C[(t > 0.70) & (t < 0.80), :, :3] = band; C[(t > 0.02) & (t < 0.1), :, :3] = (0.2, 0.2, 0.2); C[:, 9:10, :3] = (0.35, 0.25, 0.15)
    H.grid('gloss', hb_P(M, P), P[..., [2, 0]], C)


def hb_hammock(H, A, B, sag=0.55, w=1.0, stripes=((0.72, 0.66, 0.52), (0.62, 0.16, 0.08), (0.72, 0.66, 0.52), (0.08, 0.28, 0.42))):
    A = np.asarray(A, np.float64); B = np.asarray(B, np.float64); d = B - A; L = float(np.linalg.norm(d)); x = d / L; y = hb_u(np.cross((0, 0, 1.0), x)); u = np.linspace(0.17, 0.83, 25); v = np.linspace(-1, 1, 15); sh = np.sin(np.pi * u) ** 0.5; Z = A[2] + (B[2] - A[2]) * u - sag * 4 * u * (1 - u)
    P = np.zeros((25, 15, 3)); C = np.zeros((25, 15, 4))
    for i in range(25):
        k = (u[i] - 0.17) / 0.66; hw = w / 2 * (0.42 + 0.58 * math.sin(math.pi * k) ** 0.7); P[i] = A + x * (u[i] * L) + y * (v * hw * 0.8)[:, None]; P[i, :, 2] = Z[i] + (0.26 * hw * np.abs(v) ** 2.2) + 0.012 * np.sin(v * 19 + i * 0.4)
    for j in range(15): C[:, j, :3] = stripes[(j // 2) % len(stripes)]
    H.grid('cloth', P, np.stack(np.meshgrid(u * L, v * w / 2, indexing='ij'), -1), C)
    for e, q in ((0, A), (24, B)):
        for j in range(0, 15, 1): H.tube('plain', np.stack([P[e, j], q]), 0.0045, 3, HB_ROPE, cap=False)
        H.ball('plain', q, 0.03, HB_ROPE, 0, 6)


def hb_oar(H, a, b, col=(0.5, 0.4, 0.27), blade=(0.55, 0.1, 0.06)):
    a = np.asarray(a, np.float64); b = np.asarray(b, np.float64); H.tube('wood', np.stack([a, a + (b - a) * 0.76]), 0.021, 8, col); H.bar('paint', a + (b - a) * 0.73, b, 0.14, 0.02, blade, 0.45, (0, -1, 0.2))


def hb_coil(H, c, r=0.22, turns=5, col=HB_ROPE, rad=0.013, M=None):
    a = np.linspace(0, 2 * np.pi * turns, turns * 14 + 1); P = np.stack([(r - 0.02 * np.sin(a * 0.37)) * np.cos(a), (r - 0.02 * np.sin(a * 0.41)) * np.sin(a), 0.012 + a / (2 * np.pi) * rad * 1.3], -1); H.tube('plain', hb_P((hb_T(*c) if M is None else M), P), rad, 5, col, cap=False)


def hb_laundry(H, A, B, things, sag=0.1):
    """washing on a line: each cloth pegged at two corners, hanging in folds and lifted a little by the wind"""
    A = np.asarray(A, np.float64); B = np.asarray(B, np.float64); L = float(np.linalg.norm(B - A)); x = (B - A) / L; o = hb_u(np.cross((0, 0, 1.0), x)); H.rope('plain', A, B, sag, 0.004, (0.6, 0.6, 0.56), 14, 4); r = H.rng
    for at, w, h, col in things:
        s = np.linspace(0, 1, 13); v = np.linspace(0, 1, 9); S_, V_ = np.meshgrid(s, v); ph = r.uniform(0, 6); lift = r.uniform(0.1, 0.3); t = (at + S_ * w) / L; z = A[2] + (B[2] - A[2]) * t - sag * 4 * t * (1 - t) - 0.05 * np.sin(np.pi * S_) * (1 - V_ * 0.5) - V_ * h * (1 - 0.25 * lift)
        P = A + x * (at + S_ * w)[..., None] + o * (lift * h * V_ ** 1.6 + 0.045 * np.sin(S_ * 14 + ph + V_ * 1.3) * (0.25 + V_))[..., None]; P[..., 2] = z; H.grid('cloth', P, np.stack([V_ * h, S_ * w], -1), np.append(H.jit(col, 0.08), 0))
        for e in (0, -1): H.box('wood', hb_T(*(P[0, e] + (0, 0, 0.01))), 0.012, 0.02, 0.07, (0.5, 0.38, 0.22))


def hb_slab(H, c, r, col, th=0.09, seg=11, seed=0):
    """a flat stone let into the ground, its rim uneven and rounded"""
    g = np.random.default_rng(seed); a = np.linspace(0, 2 * np.pi, seg + 1); q = r * (1 + 0.16 * np.sin(2 * a + g.uniform(0, 6)) + 0.09 * np.sin(3 * a + g.uniform(0, 6))); rows = []
    for k, z in ((1.03, -th), (1.0, -0.018), (0.94, 0.0), (0.5, 0.006), (0.0, 0.006)): rows.append(np.stack([c[0] + q * k * np.cos(a), c[1] + q * k * np.sin(a), np.full(seg + 1, c[2] + z)], -1))
    P = np.stack(rows); H.grid('stone', P, P[..., :2], np.append(H.jit(col, 0.1), 0))


def hb_boat(H, M, L=6.4, B=1.65, hull=(0.72, 0.72, 0.68), band=(0.04, 0.17, 0.42), motor=True, canopy=False, near=True):
    """an open clinker-built fishing boat, stern at -x, keel on z = 0: lapped strakes, a skin with thickness, ribs, thwarts, gunwale"""
    r = H.rng; N = 28 if near else 14; t = np.linspace(0, 1, N + 1); b = (B / 2) * np.where(t < 0.5, 0.8 + 0.2 * np.sin(np.pi * np.minimum(1.0, t / 0.5) / 2), np.maximum(0.0, np.cos((t - 0.5) / 0.5 * np.pi / 2)) ** 0.7)
    zk = 0.5 * np.maximum(0.0, (t - 0.7) / 0.3) ** 2; hs = 0.6 + 0.36 * t ** 2.2 + 0.05 * (1 - t) ** 2; x = (t - 0.5) * L
    def sec(v, ins=0.0): return np.stack([x - ins * (t > 0.97), np.maximum(0.004, b * 1.03 * math.sin(math.pi / 2 * v) ** 0.8 - ins), zk + ins * (1 - v) + (hs - zk) * (1 - math.cos(math.pi / 2 * v)) ** 1.05], -1)
    ns = 7 if near else 4; inner = hb_mix(hull, (0.55, 0.5, 0.42), 0.55); fl = lambda P, sg: P * np.array((1.0, sg, 1.0))
    for sg in (-1, 1):
        for k in range(ns):                                                        # each strake's lower edge stands out over the one below
            lo, hi = sec(k / ns), sec((k + 1) / ns + 0.012); lo[:, 1] += 0.013; c = band if k == ns - 1 else hull; w = 0.5 if k < 2 else 0.3
            H.grid('paint', hb_P(M, fl(np.stack([lo, hi]), sg)), np.stack([np.stack([x + k * 7.3, 0 * x + sg], -1), np.stack([x + k * 7.3, 0 * x + sg + 0.14], -1)]), np.append(H.jit(c, 0.04), w))
        rows = [sec(v, 0.03) for v in np.linspace(0, 1, 7 if near else 4)]; H.grid('paint', hb_P(M, fl(np.stack(rows), sg)), np.stack([np.stack([x + 40, 0 * x + 0.14 * j + sg], -1) for j in range(len(rows))]), np.append(inner, 0.42))
        g = sec(1.0); g[:, 2] += 0.006; H.tube('wood', hb_P(M, fl(g, sg)), 0.03, 6, (0.40, 0.29, 0.18))
        if near:
            for i in range(3, N - 2, 3): H.tube('wood', hb_P(M, fl(np.stack([sec(v, 0.045)[i] for v in np.linspace(0.1, 0.98, 6)]), sg)), 0.017, 4, H.jit((0.40, 0.33, 0.25), 0.1), smooth=False)
    st = np.stack([sec(v)[0] for v in np.linspace(0, 1, 7)]); H.grid('paint', hb_P(M, np.stack([fl(st, -1), fl(st, 1)], 1)), np.stack([np.stack([-st[:, 1], st[:, 2]], -1), np.stack([st[:, 1], st[:, 2]], -1)], 1), np.append(hull, 0.4), False); H.bar('wood', hb_P(M, (x[0], -b[0] * 1.03, hs[0])), hb_P(M, (x[0], b[0] * 1.03, hs[0])), 0.06, 0.05, (0.40, 0.29, 0.18))
    H.tube('wood', hb_P(M, np.stack([x[N // 2:], 0 * x[N // 2:], zk[N // 2:] - 0.01], -1)), 0.024, 5, (0.36, 0.27, 0.18)); H.bar('wood', hb_P(M, (x[-1] + 0.01, 0, zk[-1] - 0.02)), hb_P(M, (x[-1] + 0.05, 0, hs[-1] + 0.1)), 0.05, 0.06, (0.36, 0.27, 0.18), 0, M[:3, 0])
    for q, wd in ((0.13, 0.3), (0.36, 0.24), (0.58, 0.24), (0.77, 0.2)): i = int(q * N); H.box('wood', M @ hb_T(x[i], 0, hs[i] - 0.2), wd, 2 * b[i] * 0.96, 0.035, H.jit((0.47, 0.38, 0.27), 0.1))
    for y in (-0.2, 0.0, 0.2): H.box('wood', M @ hb_T(-0.07 * L, y, 0.13), L * 0.6, 0.17, 0.022, H.jit((0.42, 0.35, 0.27), 0.12))
    if near: hb_coil(H, None, 0.15, 4, M=M @ hb_T(x[int(0.86 * N)], 0, hs[int(0.86 * N)] - 0.3)); [H.tube('wood', hb_P(M, [(-0.3 * L, y, hs[4] - 0.14), (0.16 * L, y * 0.7, hs[14] - 0.14)]), 0.02, 7, (0.52, 0.42, 0.29)) for y in (-0.3, -0.22)]
    if motor:
        k_ = (0.05, 0.05, 0.055); Mm = M @ hb_T(-L / 2 - 0.13, 0, 0) @ np.diag((1.35, 0.85, 1.0, 1.0)); H.lathe('gloss', Mm, [(1e-4, 0.72), (0.12, 0.72), (0.145, 0.76), (0.15, 0.98), (0.12, 1.08), (0.05, 1.12), (1e-4, 1.12)], 14, k_); H.lathe('plain', Mm, [(0.151, 0.86), (0.153, 0.87), (0.153, 0.90), (0.151, 0.91)], 14, (0.6, 0.6, 0.58)); H.box('steel', M @ hb_T(-L / 2 - 0.12, 0, 0.36), 0.12, 0.06, 0.75, (0.16, 0.16, 0.17), 0.1); H.tube('plain', hb_P(M, [(-L / 2 - 0.05, 0, 0.88), (-L / 2 + 0.5, 0.05, 0.98)]), 0.017, 7, k_)
    if canopy:
        for px in (-0.28 * L, 0.05 * L):
            for y in (-B * 0.38, B * 0.38): H.tube('steel', hb_P(M, [(px, y, 0.5), (px, y, 1.95)]), 0.018, 7, (0.5, 0.51, 0.51), 0.3)
        u, v = np.meshgrid(np.linspace(-0.33, 0.1, 9), np.linspace(-0.47, 0.47, 9), indexing='ij'); P = np.stack([u * L, v * B, 2.05 - 0.45 * v ** 2 - 0.03 * np.sin((u + 0.33) / 0.43 * np.pi) + 0 * u], -1); H.grid('cloth', hb_P(M, P), P[..., :2], np.append((0.12, 0.28, 0.48), 0))


# ---------------------------------------------------------------- the power line
HB_PH = 9.5
def hb_insul(H, M, k=1.0, col=(0.62, 0.60, 0.55)):
    H.lathe('steel', M, [(0.014, -0.1), (0.014, 0.05 * k)], 7, (0.3, 0.3, 0.3), 0.55)
    H.lathe('gloss', M, [(0.028 * k, 0.02 * k), (0.062 * k, 0.03 * k), (0.066 * k, 0.045 * k), (0.036 * k, 0.075 * k), (0.052 * k, 0.09 * k), (0.054 * k, 0.102 * k), (0.03 * k, 0.13 * k), (0.03 * k, 0.15 * k), (0.038 * k, 0.165 * k), (0.03 * k, 0.185 * k), (1e-4, 0.19 * k)], 14, col)


def hb_polebase(p, gz):
    s = int(round(p[0] * 10)) * 7919 + int(round(p[1] * 10)) * 104729; g = np.random.default_rng(abs(s) % (2 ** 31)); return hb_T(p[0], p[1], gz(p[0], p[1], p[2]) - 0.25) @ hb_R('Z', p[3]) @ hb_R('X', g.uniform(-0.014, 0.014)) @ hb_R('Y', g.uniform(-0.012, 0.012)), g


def hb_hooks(p, gz):
    """where the wires sit on a pole: three on the crossarm and the top, one cable lower down"""
    M, _ = hb_polebase(p, gz); return [hb_P(M, q) for q in ((0.13, -0.95, HB_PH - 0.16), (0.0, 0.0, HB_PH + 0.2), (0.13, 0.95, HB_PH - 0.16), (0.14, 0.13, HB_PH - 2.72))]


def hb_onwire(a, b, j, t, gz):
    """a point t (0 to 1) along wire j between the poles a and b"""
    P, Q = hb_hooks(a, gz)[j], hb_hooks(b, gz)[j]; L = float(np.linalg.norm(Q - P)); sag = (0.62, 0.55, 0.68, 0.85)[j] * (L / 40.0) ** 2; r = P * (1 - t) + Q * t; r[2] -= sag * 4 * t * (1 - t); return r


def hb_power(H, poles, gz, sites=()):
    """weathered round poles with crossarm, braces, porcelain, step irons and a number plate; every fourth with a finned transformer"""
    ST = (0.42, 0.43, 0.43)
    for p in poles:
        M, g = hb_polebase(p, gz); n = 15; t = np.linspace(0, 1, n); base = np.array(hb_mix((0.33, 0.27, 0.205), (0.42, 0.375, 0.32), g.uniform(0, 1))); C = np.zeros((n, 4)); tone = 0.62 + 0.38 * np.clip(t / 0.12, 0, 1); C[:, :3] = base[None] * tone[:, None]; bx, by = g.uniform(-0.03, 0.03, 2)
        H.tube('wood', hb_P(M, np.stack([bx * np.sin(np.pi * t), by * np.sin(np.pi * t), t * HB_PH], -1)), 0.155 - 0.055 * t + 0.003 * np.sin(t * 40 + g.uniform(0, 6)), 18, C)
        Ma = M @ hb_T(0.13, 0, HB_PH - 0.36) @ hb_R('X', g.uniform(-0.012, 0.012)); H.box('wood', Ma, 0.095, 2.12, 0.12, base * 1.02)
        H.tube('steel', hb_P(Ma, [(-0.26, 0, 0), (0.075, 0, 0)]), 0.012, 6, ST, 0.6); H.box('steel', Ma @ hb_T(0.053, 0, 0), 0.008, 0.07, 0.07, ST, 0.5); H.lathe('steel', Ma @ hb_T(0.057, 0, 0) @ hb_R('Y', math.pi / 2), [(0.024, 0), (0.024, 0.018), (1e-4, 0.019)], 6, ST, 0.6, False)
        for sy in (-1, 1):
            a = hb_P(M, (0.19, sy * 0.72, HB_PH - 0.38)); b = hb_P(M, (0.125, 0, HB_PH - 1.05)); H.bar('steel', a, b, 0.04, 0.008, ST, 0.5, M[:3, 0]); hb_insul(H, M @ hb_T(0.13, sy * 0.95, HB_PH - 0.3), 1.0)
            H.box('steel', Ma @ hb_T(0, sy * 1.05, 0), 0.1, 0.02, 0.125, ST, 0.5)
        hb_insul(H, M @ hb_T(0, 0, HB_PH + 0.05), 1.0); H.lathe('steel', M @ hb_T(0, 0, HB_PH), [(0.104, -0.05), (0.106, 0.004), (0.03, 0.03), (1e-4, 0.032)], 14, ST, 0.4)
        for z in (HB_PH - 2.72, HB_PH - 1.02): r = 0.155 - 0.055 * z / HB_PH + 0.006; H.lathe('steel', M @ hb_T(0, 0, z), [(r, -0.025), (r + 0.003, -0.025), (r + 0.003, 0.025), (r, 0.025)], 16, ST, 0.5)
        H.box('steel', M @ hb_T(0.12, 0.08, HB_PH - 2.72), 0.06, 0.12, 0.05, ST, 0.5)
        # a little tin number plate on the side the road sees, a coil of spare cable on some, a conduit down the side of others
        f = -1.0; H.box('plain', M @ hb_T(-0.03, f * 0.148, 1.95), 0.15, 0.004, 0.21, (0.74, 0.72, 0.62)); H.box('plain', M @ hb_T(-0.03, f * 0.151, 2.0), 0.1, 0.003, 0.03, (0.06, 0.06, 0.06)); H.box('plain', M @ hb_T(-0.03, f * 0.151, 1.93), 0.12, 0.003, 0.045, (0.06, 0.06, 0.06))
        if g.random() < 0.45: hb_coil(H, None, 0.24, 5, (0.03, 0.03, 0.032), 0.011, M @ hb_T(-0.16, 0.02, HB_PH - 3.2) @ hb_R('Y', math.pi / 2))
        if g.random() < 0.5:
            H.tube('plain', hb_P(M, [(0.02, 0.158, 0.1), (0.02, 0.15, 3.0), (0.02, 0.125, HB_PH - 2.8)]), 0.024, 8, (0.42, 0.42, 0.40))
            for z in (0.9, 2.2, 3.6, 5.0): H.box('steel', M @ hb_T(0.02, 0.165 - 0.0058 * z, z), 0.09, 0.03, 0.025, ST, 0.5)
        if p[4]:
            for k in range(14): z = 2.6 + 0.32 * k; r = 0.155 - 0.055 * z / HB_PH; s_ = 1 if k % 2 else -1; H.tube('steel', hb_P(M, [(s_ * r * 0.6, 0.0, z), (s_ * (r + 0.13), 0.0, z), (s_ * (r + 0.13), 0.0, z + 0.03)]), 0.009, 5, ST, 0.6)
            Mt = M @ hb_T(0, 0.5, HB_PH - 2.15); cg = (0.46, 0.48, 0.48); R = 0.27                          # the can: rolled seams, a clamped lid, cooling fins, two bushings
            H.lathe('steel', Mt, [(1e-4, -0.45), (R - 0.02, -0.45), (R, -0.43), (R, -0.36), (R + 0.008, -0.35), (R, -0.34), (R, 0.33), (R + 0.022, 0.34), (R + 0.022, 0.385), (R, 0.39), (R * 0.75, 0.43), (1e-4, 0.45)], 28, cg, 0.14)
            for k in range(26):
                a = 2 * math.pi * k / 26
                if abs(math.sin(a) + 1) < 0.25: continue
                H.box('steel', Mt @ hb_R('Z', a) @ hb_T(R + 0.035, 0, -0.03), 0.075, 0.008, 0.56, cg, 0.2)
            for z in (-0.2, 0.2): H.box('steel', M @ hb_T(0, 0.17, HB_PH - 2.15 + z), 0.12, 0.16, 0.07, ST, 0.5)
            for sx in (-0.13, 0.13): hb_insul(H, Mt @ hb_T(sx, 0.02, 0.44), 1.25, (0.30, 0.13, 0.07)); H.rope('plain', hb_P(Mt, (sx, 0.02, 0.69)), hb_P(M, (0.13, 0.95 if sx > 0 else -0.95, HB_PH - 0.16)), 0.12, 0.007, (0.03, 0.03, 0.03), 8, 4)
            for sy in (0.55, -0.5):                                                                          # fuse cut-outs on the arm
                H.lathe('gloss', M @ hb_T(0.24, sy, HB_PH - 0.62) @ hb_R('Y', 0.25), [(0.02, -0.16), (0.036, -0.13), (0.022, -0.09), (0.036, -0.05), (0.022, -0.01), (0.036, 0.03), (0.022, 0.07), (0.036, 0.11), (0.02, 0.15), (1e-4, 0.16)], 12, (0.62, 0.60, 0.55)); H.box('steel', M @ hb_T(0.19, sy, HB_PH - 0.5), 0.05, 0.03, 0.2, ST, 0.4)
        elif g.random() < 0.4 and not any(math.hypot(p[0] - q[0], p[1] - q[1]) < 15 for q in sites):          # a stay to the ground on the sea side, a faded yellow sleeve at its foot
            a = hb_P(M, (0, 0.1, HB_PH - 0.75)); b = hb_P(M, (0.3, 3.4, 0.0)); b[2] = gz(b[0], b[1], b[2]) - 0.1
            if b[2] > M[2, 3] - 2.2: H.tube('steel', np.stack([a, b]), 0.006, 5, ST, 0.4); d = hb_u(a - b); H.tube('plain', np.stack([b + d * 0.2, b + d * 2.2]), 0.022, 8, (0.62, 0.47, 0.08))
    for a, b in zip(poles[:-1], poles[1:]):
        if math.hypot(b[0] - a[0], b[1] - a[1]) > 70: continue
        for j in range(4): H.tube('plain', np.stack([hb_onwire(a, b, j, t, gz) for t in np.linspace(0, 1, 17)]), (0.0085, 0.0085, 0.0085, 0.02)[j], 5, (0.035, 0.035, 0.038), cap=False)


def hb_drop(H, poles, gz, to, nth=0, reach=60.0):
    """a house's own cable from the nearest pole"""
    if len(poles) <= nth: return
    p = sorted(poles, key=lambda q: math.hypot(q[0] - to[0], q[1] - to[1]))[nth]
    if math.hypot(p[0] - to[0], p[1] - to[1]) < reach: M, _ = hb_polebase(p, gz); H.rope('plain', hb_P(M, (0.0, 0.14, HB_PH - 2.55)), to, 0.5, 0.009, (0.035, 0.035, 0.038), 14, 5); hb_insul(H, hb_T(to[0], to[1], to[2] - 0.12), 0.8)


# ---------------------------------------------------------------- road signs: a folded plate on a post, its picture faded by the sun
def hb_chevron_px(W=384, Ht=480, seed=5):
    """the chevron plate's picture: yellow sheeting gone pale and chalky, black arrow, runs under the bolts"""
    g = np.random.default_rng(seed); y, x = np.mgrid[0:Ht, 0:W]; u = x / W; v = y / Ht; px = np.zeros((Ht, W, 4), np.float32); px[..., 3] = 1
    def noise(a, b): n = g.random((a, b)); yy = np.linspace(0, a - 1.001, Ht); xx = np.linspace(0, b - 1.001, W); i = yy.astype(int); j = xx.astype(int); fy = (yy - i)[:, None]; fx = (xx - j)[None]; fy = fy * fy * (3 - 2 * fy); fx = fx * fx * (3 - 2 * fx); return (n[i][:, j] * (1 - fx) + n[i][:, j + 1] * fx) * (1 - fy) + (n[i + 1][:, j] * (1 - fx) + n[i + 1][:, j + 1] * fx) * fy
    fade = 0.55 * noise(5, 4) + 0.3 * noise(14, 11) + 0.15 * noise(60, 48); yel = np.array((0.90, 0.67, 0.10)) * (0.86 + 0.2 * fade)[..., None] + np.array((0.0, 0.03, 0.12)) * fade[..., None]
    hexa = ((x // 5 + (y // 5) % 2 * 0.5) % 2 < 0.12) | (y % 5 == 0); yel = yel * (1 - 0.05 * hexa)[..., None]
    ed = 0.12 - np.abs((u - 0.62) + np.abs(v - 0.5) * 0.9); arrow = np.clip(ed * W * 0.8 + 0.5, 0, 1) * (u > 0.2) * (u < 0.85) * (np.abs(v - 0.5) < 0.42); bd = np.minimum(np.minimum(u, 1 - u) * W, np.minimum(v, 1 - v) * Ht); border = np.clip(bd - 7, 0, 1) * np.clip(18 - bd, 0, 1)
    k = np.maximum(arrow, border)[..., None]; blk = np.array((0.055, 0.055, 0.06)) + 0.1 * (fade[..., None] ** 2); c = yel * (1 - k) + blk * k
    run = np.zeros((Ht, W))
    for bx in (0.2, 0.8):
        for by in (0.2, 0.8): d = (v - by); run += np.exp(-((u - bx - 0.006 * np.sin(v * 30)) / 0.012) ** 2) * (d > 0) * np.exp(-np.maximum(d, 0) / 0.09) * 0.55 + np.exp(-((u - bx) ** 2 * 1.0 + (v - by) ** 2 * 1.56) / 0.0011) * 0.35
    grime = np.clip(noise(40, 7) * 1.4 - 0.75, 0, 1) * 0.22 + np.clip((v - 0.86) / 0.14, 0, 1) * 0.12 * noise(20, 30); run = np.clip(run, 0, 0.8)[..., None]
    c = c * (1 - run) + np.array((0.36, 0.20, 0.10)) * run; c = c * (1 - grime[..., None]) + np.array((0.45, 0.40, 0.31)) * grime[..., None]
    scr = np.zeros((Ht, W), np.float32)
    for q in range(16): a = g.uniform(-0.6, 0.6); x0, y0, L = g.uniform(0, W), g.uniform(0, Ht), g.uniform(10, 60); t = np.linspace(0, 1, 90); i = np.clip(y0 + math.sin(a) * L * t, 0, Ht - 1).astype(int); j = np.clip(x0 + math.cos(a) * L * t, 0, W - 1).astype(int); scr[i, j] = 0.22
    px[..., :3] = np.clip(c * (1 - scr[..., None]) + 0.7 * scr[..., None], 0, 1); return px


# ---------------------------------------------------------------- setting out the plants
if not AREA_RUN:
    def _one_plant_collections(m, coll):
        out = []
        for k, grp in enumerate(plant_variants(list(coll.all_objects))):
            ws = [o.matrix_world @ Vector(b) for o in grp for b in o.bound_box]
            cx = (min(w.x for w in ws) + max(w.x for w in ws)) / 2; cy = (min(w.y for w in ws) + max(w.y for w in ws)) / 2; z0 = min(w.z for w in ws)
            c = bpy.data.collections.new('v_%s_%d' % (m, k))
            for o in grp:
                mw = o.matrix_world.copy(); o.parent = None; mw.translation = mw.translation - Vector((cx, cy, z0)); o.matrix_world = mw
                for uc in list(o.users_collection): uc.objects.unlink(o)
                c.objects.link(o)
            lib.children.link(c); out.append(c)
        return out
    bpy.context.view_layer.update()
    for m, pts in by.items():
        try:
            vs = _one_plant_collections(m, protos[m])
        except Exception:
            import traceback; traceback.print_exc(); vs = []
        if not vs: scatter_points(m, protos[m], pts); continue
        for k, c in enumerate(vs):
            sub = [p for j, p in enumerate(pts) if ((p[5] if len(p) > 5 else j) * 7 + int(abs(p[0]) * 13)) % len(vs) == k]
            if sub: scatter_points('%s_%d' % (m, k), c, sub)
        print('PLACE', m, len(pts), 'places,', len(vs), 'plants in the file', flush=True)
    # the modelled banana plants and taro clumps (p36_plants.py): they were only in the playable export
    try:
        kinds = {}
        for o in _pc3.objects: kinds.setdefault(o.name.rsplit('_', 1)[0], []).append(o)
        for kind, objs in kinds.items():
            for k, o in enumerate(objs):
                c = bpy.data.collections.new('v3d_%s_%d' % (kind, k)); c.objects.link(o); lib.children.link(c)
                sub = [(p['x'], p['y'], p['z'] - 0.03, p['r'], p['s']) for j, p in enumerate(S.get('plants', [])) if p['k'] == kind and p.get('j', j) % len(objs) == k]
                if sub: scatter_points('plant3d_%s_%d' % (kind, k), c, sub)
        for mt in bpy.data.materials:
            if mt.name.startswith(('banana', 'taro', 'leaf', 'fern', 'flower')): leafy(mt)
        print('PLACE plants3d', len(S.get('plants', [])), flush=True)
    except Exception:
        import traceback; traceback.print_exc()
    # the power line's wires (the game draws its own between the poles): three, hanging in a shallow curve from pole to pole
    try:
        P_ = [p for p in S.get('poles', [])]
        if len(P_) > 1:
            cu = bpy.data.curves.new('wires', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.009; cu.bevel_resolution = 1
            for a_, b_ in zip(P_[:-1], P_[1:]):
                if math.hypot(b_[0] - a_[0], b_[1] - a_[1]) > 70: continue
                for off, top in ((-0.75, 9.15), (0.0, 9.15), (0.75, 9.15)):
                    sp = cu.splines.new('POLY'); sp.points.add(12)
                    for k in range(13):
                        t = k / 12.0; ya = a_[3]; yb = b_[3]
                        ax = a_[0] - math.sin(ya) * off; ay = a_[1] + math.cos(ya) * off; bx = b_[0] - math.sin(yb) * off; by_ = b_[1] + math.cos(yb) * off
                        z = (a_[2] + (b_[2] - a_[2]) * t) + top - 0.9 * 4 * t * (1 - t)
                        sp.points[k].co = (ax + (bx - ax) * t, ay + (by_ - ay) * t, z, 1)
            wm = bpy.data.materials.new('wire'); wm.use_nodes = True; wb = wm.node_tree.nodes['Principled BSDF']; wb.inputs['Base Color'].default_value = (0.02, 0.02, 0.02, 1); wb.inputs['Roughness'].default_value = 0.6
            wo = bpy.data.objects.new('wires', cu); wo.data.materials.append(wm); scn.collection.objects.link(wo)
    except Exception:
        import traceback; traceback.print_exc()
mark('place')
