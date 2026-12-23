# SALTLINE bake part: runs inside bake.py's namespace (bpy, math, os, ASSETS, lib, Vector ...).
# Owner: the big-leaved plants of the jungle verge, as real geometry (every leaf its own curved, folded blade).
# A flat picture of a plant looks flat from a moving car; these do not. A leaf is a strip of 12 short pieces with a fold
# along its midrib, its outline, veins and tears in a picture made here; a plant is 40 to 600 triangles.
def _leaf_pictures():
    import numpy as np
    out = {}
    # ---- banana: three leaves side by side in one picture (a fresh one; an older one, torn and dry at the rim; a dead one, brown and shrivelled)
    H, W = 1024, 768; px = np.zeros((H, W, 4), np.float32); rng = np.random.RandomState(11)
    v = (np.arange(H) + 0.5) / H; u = (np.arange(256) + 0.5) / 256 * 2 - 1; U, V = np.meshgrid(u, v)
    t = np.clip((V - 0.1) / 0.9, 0, 1)
    half = np.where(V < 0.1, 0.06, 0.06 + 0.94 * np.sin(np.pi * t) ** 0.55) * (V < 0.992)                      # stalk, long oval blade rounded at its base, pointed tip
    a = np.abs(U); rim = np.clip((a / np.maximum(half, 1e-3) - 0.78) / 0.22, 0, 1)
    vein = 0.5 + 0.5 * np.sin((V * 150 - a * 22) * 2 * np.pi)                                                    # fine side veins, slanting to the tip
    broad = 0.5 + 0.5 * np.sin(V * 9.0 + 1.3) * np.sin(a * 3.1 + V * 4.0)
    mid = np.exp(-(U / 0.04) ** 2)
    for k in range(3):
        g = 0.33 + 0.07 * vein + 0.05 * broad - 0.05 * k
        col = np.stack([g * 0.5 + 0.02, g * 0.8, g * 0.17 + 0.012], -1)          # a banana leaf's green: deep and a little yellow, not signal green
        col = col * (1 - 0.6 * mid[..., None]) + np.array([0.5, 0.58, 0.28], np.float32) * 0.6 * mid[..., None]
        dry = (0.25 + 0.45 * k) * rim
        col = col * (1 - dry[..., None]) + np.array([0.5, 0.4, 0.14], np.float32) * dry[..., None]
        hk = half
        if k == 2:                                                                                               # dead: brown, its veins darker, curled narrow
            b_ = 0.2 + 0.07 * vein + 0.06 * broad; col = np.stack([b_ * 1.25, b_ * 0.9, b_ * 0.42], -1)
            col = col * (1 - mid[..., None] * 0.6) + np.array([0.3, 0.24, 0.12], np.float32) * mid[..., None] * 0.6
            hk = half * (0.62 + 0.12 * np.sin(V * 23.0))
        alpha = (a < hk).astype(np.float32)
        for _ in range(4 + 9 * k):                                                                               # tears run along the veins from the rim
            v0 = 0.22 + 0.7 * rng.rand(); side = 1.0 if rng.rand() < 0.5 else -1.0; depth = 0.3 + 0.6 * rng.rand(); wd = 0.003 + 0.009 * rng.rand()
            d = np.abs(V - (v0 + a * 0.1467))
            cut = (d < wd * (a / np.maximum(half, 1e-3)) * 1.6 + 0.0012) & (a > half * (1 - depth)) & (np.sign(U) == side)
            alpha[cut] = 0
        px[:, k * 256:(k + 1) * 256, :3] = col; px[:, k * 256:(k + 1) * 256, 3] = alpha
    foot = int(H * 0.05); run = (np.arange(W) / (W - 1.0))[None, :, None]; sv = 0.92 + 0.16 * np.sin(np.arange(W) * 0.37)[None, :, None]
    # the stem's colours (leaves start above this strip, at v 0.07): dry brown sheaths at the left, fresh green at the right
    px[:foot, :, :3] = (np.array([0.2, 0.15, 0.08], np.float32) * (1 - run) + np.array([0.3, 0.36, 0.15], np.float32) * run) * sv; px[:foot, :, 3] = 1
    out['banana'] = px
    # ---- taro (elephant ear): a heart, its veins fanning from where the stalk joins, a third of the way down from the notch
    H, W = 512, 512; px = np.zeros((H, W, 4), np.float32)
    v = (np.arange(H) + 0.5) / H; u = (np.arange(W) + 0.5) / W * 2 - 1; U, V = np.meshgrid(u, v); a = np.abs(U)
    half = 0.97 * np.sin(np.pi * np.clip(V, 0, 1) ** 0.62) ** 0.75 * (1 - 0.25 * V)                                # wide shoulders, long pointed tip
    notch = (V < 0.24) & (a < 0.2 * (1 - V / 0.24))                                                               # the sinus between the two lobes
    ang = np.arctan2(U, V - 0.27); r = np.hypot(U, V - 0.27)
    ray = np.exp(-(np.sin(ang * 4.5) / (0.05 + 0.03 / np.maximum(r, 0.05))) ** 2) * np.clip(r * 3.0, 0, 1)
    midv = np.exp(-(U / 0.03) ** 2) * (V > 0.2)
    vn = np.clip(ray * 0.8 + midv, 0, 1) * 0.45                 # veins a shade paler than the blade, not drawn lines
    g = 0.3 + 0.06 * np.sin(V * 7 + a * 5) - 0.05 * r
    col = np.stack([g * 0.42 + 0.01, g * 0.78, g * 0.2 + 0.015], -1)          # taro: darker and bluer than banana, still a real leaf's green
    col = col * (1 - vn[..., None]) + np.array([0.5, 0.62, 0.36], np.float32) * vn[..., None]
    px[..., :3] = col; px[..., 3] = ((a < half) & ~notch).astype(np.float32)
    foot = int(H * 0.05); px[:foot, :, :3] = np.array([0.24, 0.3, 0.13], np.float32); px[:foot, :, 3] = 1
    out['taro'] = px
    # ---- fern (a tree fern's frond): a midrib with a row of narrow leaflets down each side, each toothed; a green one and a dead brown one
    H, W = 1024, 512; px = np.zeros((H, W, 4), np.float32)
    v = (np.arange(H) + 0.5) / H; u = (np.arange(256) + 0.5) / 256 * 2 - 1; U, V = np.meshgrid(u, v); a = np.abs(U)
    half = 0.97 * np.sin(np.pi * np.clip((V - 0.06) / 0.94, 0, 1) ** 0.75) ** 0.6 * (V > 0.06)
    ph = (V * 42.0 + a * 3.2) % 1.0                                                                                # the leaflets slant toward the tip
    wid = 0.66 * (1 - 0.55 * (a / np.maximum(half, 1e-3)) ** 2)                                                    # each tapers to its own point
    tooth = 0.08 * np.sin(a * 90.0)
    leaflet = (np.abs(ph - 0.5) < (wid + tooth) * 0.5) & (a < half)
    rib = a < 0.022 * (1.15 - V)
    for k in range(2):
        g = 0.27 + 0.07 * np.sin(V * 31 + a * 9) - 0.05 * a
        col = np.stack([g * 0.45 + 0.01, g * 0.82, g * 0.16 + 0.01], -1) if k == 0 else np.stack([g * 1.15, g * 0.8, g * 0.36], -1)
        lr = np.exp(-((ph - 0.5) / 0.07) ** 2)[..., None] * 0.35                                                   # each leaflet's own midrib, paler
        col = col * (1 - lr) + np.array([0.42, 0.5, 0.2] if k == 0 else [0.36, 0.27, 0.13], np.float32) * lr
        col[rib] = (0.2, 0.17, 0.08)
        px[:, k * 256:(k + 1) * 256, :3] = col; px[:, k * 256:(k + 1) * 256, 3] = (leaflet | rib).astype(np.float32)
    foot = int(H * 0.05); run = (np.arange(W) / (W - 1.0))[None, :, None]
    px[:foot, :, :3] = np.array([0.1, 0.065, 0.035], np.float32) * (1 - run) + np.array([0.24, 0.2, 0.1], np.float32) * run; px[:foot, :, 3] = 1
    out['fern'] = px
    # ---- flower (bougainvillea): a small pointed green leaf, and beside it a bract, magenta with a paler heart
    H, W = 256, 512; px = np.zeros((H, W, 4), np.float32)
    v = (np.arange(H) + 0.5) / H; u = (np.arange(256) + 0.5) / 256 * 2 - 1; U, V = np.meshgrid(u, v); a = np.abs(U)
    half = 0.95 * np.sin(np.pi * np.clip((V - 0.05) / 0.95, 0, 1) ** 0.8) ** 0.8 * (V > 0.05)
    g = 0.26 + 0.05 * np.sin(V * 20 + a * 6); mid = np.exp(-(U / 0.05) ** 2)[..., None]
    px[:, :256, :3] = np.stack([g * 0.4, g * 0.75, g * 0.16], -1) * (1 - 0.4 * mid) + np.array([0.35, 0.45, 0.2], np.float32) * 0.4 * mid; px[:, :256, 3] = (a < half).astype(np.float32)
    m_ = 0.55 + 0.12 * np.sin(V * 14 + a * 9) + 0.2 * np.exp(-((V - 0.25) / 0.2) ** 2 - (U / 0.3) ** 2)
    px[:, 256:, :3] = np.stack([m_ * 1.0, m_ * 0.06 + 0.02, m_ * 0.42], -1) * (1 - 0.3 * mid) + np.array([0.75, 0.2, 0.45], np.float32) * 0.3 * mid; px[:, 256:, 3] = (a < half * 0.98).astype(np.float32)
    foot = int(H * 0.06); run = (np.arange(W) / (W - 1.0))[None, :, None]
    px[:foot, :, :3] = np.array([0.14, 0.1, 0.06], np.float32) * (1 - run) + np.array([0.2, 0.26, 0.1], np.float32) * run; px[:foot, :, 3] = 1
    out['flower'] = px
    mats = {}
    for name, p in out.items():
        os.makedirs(os.path.join(ASSETS, 'tex'), exist_ok=True)
        path = os.path.join(ASSETS, 'tex', 'plant_%s_leaf.png' % name)
        im = bpy.data.images.new('plant_%s_leaf_src' % name, p.shape[1], p.shape[0], alpha=True); im.pixels.foreach_set(p.ravel()); im.filepath_raw = path; im.file_format = 'PNG'; im.save()
        m = bpy.data.materials.new('%s_leaf' % name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
        ti = nt.nodes.new('ShaderNodeTexImage'); ti.image = bpy.data.images.load(path)
        nt.links.new(ti.outputs['Color'], b.inputs['Base Color']); nt.links.new(ti.outputs['Alpha'], b.inputs['Alpha']); b.inputs['Roughness'].default_value = 0.42
        if DAY:
            # a big leaf is ribbed, not a sheet of plastic: its veins break the sky's reflection into streaks, and its skin is matt
            b.inputs['Roughness'].default_value = 0.6
            try: b.inputs['Specular IOR Level'].default_value = 0.3
            except Exception: pass
            if not AREA_RUN:
                # Seen close by, the broad leaves were smooth grey-blue sheets: the whole sky mirrored in a flat skin. A leaf is dull, and
                # no two are the same green: each plant its own, blotched, older leaves yellower, spots and tears of brown.
                try:
                    b.inputs['Specular IOR Level'].default_value = 0.13; b.inputs['Roughness'].default_value = 0.72
                    oi = nt.nodes.new('ShaderNodeObjectInfo'); tc_ = nt.nodes.new('ShaderNodeNewGeometry')
                    n1 = nt.nodes.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 2.3; n1.inputs['Detail'].default_value = 5.0; nt.links.new(tc_.outputs['Position'], n1.inputs['Vector'])
                    n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 26.0; n2.inputs['Detail'].default_value = 3.0; nt.links.new(tc_.outputs['Position'], n2.inputs['Vector'])
                    def mr_(src, a_, b_, c_, d_):
                        q = nt.nodes.new('ShaderNodeMapRange'); q.inputs[1].default_value = a_; q.inputs[2].default_value = b_; q.inputs[3].default_value = c_; q.inputs[4].default_value = d_; nt.links.new(src, q.inputs[0]); return q.outputs[0]
                    hv = nt.nodes.new('ShaderNodeHueSaturation'); nt.links.new(ti.outputs['Color'], hv.inputs['Color'])
                    nt.links.new(mr_(n1.outputs['Fac'], 0.3, 0.7, 0.475, 0.515), hv.inputs['Hue']); nt.links.new(mr_(oi.outputs['Random'], 0.0, 1.0, 0.72, 1.2), hv.inputs['Value'])
                    bl = nt.nodes.new('ShaderNodeMix'); bl.data_type = 'RGBA'; nt.links.new(mr_(n2.outputs['Fac'], 0.64, 0.7, 0.0, 0.75), bl.inputs[0]); nt.links.new(hv.outputs['Color'], bl.inputs[6]); bl.inputs[7].default_value = (0.13, 0.085, 0.03, 1)
                    nt.links.new(bl.outputs[2], b.inputs['Base Color'])
                except Exception:
                    import traceback; traceback.print_exc()
            bw = nt.nodes.new('ShaderNodeRGBToBW'); nt.links.new(ti.outputs['Color'], bw.inputs[0])
            bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.55; bp.inputs['Distance'].default_value = 0.012
            nt.links.new(bw.outputs[0], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
        try: m.blend_method = 'CLIP'; m.alpha_threshold = 0.5
        except Exception: pass
        mats[name] = m
    return mats


def _blade(bm, uvl, base, heading, rise, length, width, droop, fold, twist, u0, du, mat, segs=12, v0=0.07):
    """One leaf: a strip from `base`, leaving at `rise` above the horizon toward `heading`, bending down by `droop` along
    its length, folded up by `fold` each side of the midrib, turning by `twist` to its tip. Its picture's u runs across
    (u0 to u0 + du), v along (v0 to 1)."""
    side = Vector((-math.sin(heading), math.cos(heading), 0.0)); p = Vector(base); prev = None
    for i in range(segs + 1):
        t = i / segs; th = rise - droop * (t ** 1.5)
        d = Vector((math.cos(th) * math.cos(heading), math.cos(th) * math.sin(heading), math.sin(th)))
        if i: p = p + d * (length / segs)
        nrm = d.cross(side); tw = twist * t
        s2 = side * math.cos(tw) + nrm * math.sin(tw); n2 = nrm * math.cos(tw) - side * math.sin(tw)
        f = fold * (1.0 - 0.6 * t) - 0.35 * t * t                      # the fold opens toward the tip, where the two halves hang
        hw = width / 2
        row = [bm.verts.new(p + (s2 * math.cos(f) + n2 * math.sin(f)) * hw), bm.verts.new(p), bm.verts.new(p + (-s2 * math.cos(f) + n2 * math.sin(f)) * hw)]
        vv = v0 + (1.0 - v0) * t
        if prev:
            for a_, (ua, ub) in ((0, (u0, u0 + du / 2)), (1, (u0 + du / 2, u0 + du))):
                fc = bm.faces.new((prev[0][a_], prev[0][a_ + 1], row[a_ + 1], row[a_])); fc.material_index = mat; fc.smooth = True
                for lp, uv in zip(fc.loops, ((ua, prev[1]), (ub, prev[1]), (ub, vv), (ua, vv))): lp[uvl].uv = uv
        prev = (row, vv)
    return p


def _tube(bm, uvl, pts, r0, r1, sides, mat, shade=(0.8, 0.8)):
    """A stalk or trunk through `pts`, tapering from r0 to r1; `shade`: where in the strip of stem colours its foot and its top lie."""
    prev = None; tp = 0.0
    for i, c in enumerate(pts):
        t = i / max(1, len(pts) - 1); r = r0 + (r1 - r0) * t
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]); d = d.normalized() if d.length > 1e-6 else Vector((0, 0, 1))
        x = d.cross(Vector((0, 1, 0))); x = x.normalized() if x.length > 1e-3 else Vector((1, 0, 0)); y = d.cross(x)
        ring = [bm.verts.new(c + (x * math.cos(k * 2 * math.pi / sides) + y * math.sin(k * 2 * math.pi / sides)) * r) for k in range(sides)]
        if prev:
            for k in range(sides):
                fc = bm.faces.new((prev[k], prev[(k + 1) % sides], ring[(k + 1) % sides], ring[k])); fc.material_index = mat; fc.smooth = True
                # the strip of stem colours at the picture's foot: across it from old and brown (a trunk's base) to fresh green (its top)
                for lp, tt in zip(fc.loops, (tp, tp, t, t)): lp[uvl].uv = (shade[0] + (shade[1] - shade[0]) * tt, 0.02)
        prev = ring; tp = t


_JG_DIMS = {'banana': (3.2, 2.5, 3.9, 1.7), 'heliconia': (1.0, 1.3, 0.8)}
def _plant_object(name, build, mats, leaf):
    import bmesh
    # the same plant, the same places, sizes and bends of its leaves, but every leaf a real curved, veined, torn sheet (p34_jungle.py)
    kind_ = name.rsplit('_', 1)[0]
    if globals().get('JG_LEAF') and kind_ in ('banana', 'heliconia', 'taro', 'treefern', 'climber', 'creeper', 'bamboo', 'pandanus', 'bougain', 'frond'):
        g_ = globals(); keep_ = (g_['_blade'], g_['_tube']); M_ = JGMesh()
        try:
            g_['_blade'] = lambda bm, uvl, base, heading, rise, length, width, droop, fold, twist, u0, du, mat, segs=12, v0=0.07: jg_blade(M_, kind_, base, heading, rise, length, width, droop, fold, twist, u0, segs)
            g_['_tube'] = lambda bm, uvl, pts, r0, r1, sides, mat, shade=(0.8, 0.8): jg_stem(M_, kind_, pts, r0, r1, sides, shade)
            bm_ = bmesh.new(); uv_ = bm_.loops.layers.uv.new('UVMap'); build(bm_, uv_); bm_.free()
            if kind_ in _JG_DIMS: jg_extras(M_, kind_, name, {'height': _JG_DIMS[kind_][int(name.rsplit('_', 1)[1])]})
            ob_ = jg_object(M_, name, jg_mats()); print('PLANT leaf by leaf', name, len(ob_.data.polygons), 'faces', flush=True); return ob_
        except Exception:
            import traceback; traceback.print_exc(); print('PLANT the plain one instead of', name, flush=True)
        finally: g_['_blade'], g_['_tube'] = keep_
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap'); build(bm, uvl)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(mats[leaf])
    return bpy.data.objects.new(name, me)


def plants3d_collection():
    import random
    mats = _leaf_pictures()
    col = bpy.data.collections.new('plants3d'); lib.children.link(col)

    def banana(height, n, seed):
        def build(bm, uvl):
            rnd = random.Random(seed); lean = Vector((rnd.uniform(-0.07, 0.07), rnd.uniform(-0.07, 0.07), 0))
            pts = [Vector((0, 0, -0.15)) + (lean * (k / 5) ** 2 + Vector((0, 0, k / 5))) * height for k in range(6)]
            _tube(bm, uvl, pts, 0.105 + 0.025 * height, 0.06, 8, 0, shade=(0.08, 0.95))
            top = pts[-1]
            for k in range(n):
                age = k / max(1, n - 1)                                 # 0: the newest leaf, upright in the middle; 1: the oldest, hanging
                heading = k * 2.39996 + rnd.uniform(-0.35, 0.35)
                rise = math.radians(80 - 52 * age + rnd.uniform(-7, 7)); droop = math.radians(30 + 105 * age + rnd.uniform(-12, 12))
                length = height * rnd.uniform(0.72, 0.98) * (1.0 - 0.15 * (age > 0.85)); width = length * rnd.uniform(0.21, 0.27)
                _blade(bm, uvl, top - Vector((0, 0, 0.3 * age * height * 0.3)), heading, rise, length, width, droop, math.radians(rnd.uniform(12, 24)), rnd.uniform(-0.6, 0.6),
                       1.0 / 3 if age > 0.5 else 0.0, 1.0 / 3, 0)
            # last season's leaves: dead, brown, hanging down the trunk
            for k in range(2 + int(rnd.random() * 3)):
                heading = rnd.uniform(0, 6.283); length = height * rnd.uniform(0.42, 0.7)
                _blade(bm, uvl, top - Vector((0, 0, height * rnd.uniform(0.06, 0.16))), heading, math.radians(rnd.uniform(-80, -62)), length, length * rnd.uniform(0.13, 0.18),
                       math.radians(rnd.uniform(8, 22)), math.radians(rnd.uniform(28, 50)), rnd.uniform(-0.9, 0.9), 2.0 / 3, 1.0 / 3, 0, segs=7)
        return build

    def taro(size, n, seed):
        def build(bm, uvl):
            rnd = random.Random(seed)
            for k in range(n):
                heading = k * 2.39996 + rnd.uniform(-0.4, 0.4); out = rnd.uniform(0.25, 0.75); h = size * rnd.uniform(0.75, 1.35)
                # the stalk: up and outward in a curve
                pts = [Vector((math.cos(heading), math.sin(heading), 0)) * (0.05 + out * h * (j / 5) ** 1.7) + Vector((0, 0, h * (1 - (1 - j / 5) ** 1.6))) for j in range(6)]
                _tube(bm, uvl, pts, 0.022 * size + 0.006, 0.01, 3, 0)
                ln = size * rnd.uniform(0.7, 1.05); tip = pts[-1]; d = Vector((math.cos(heading), math.sin(heading), 0))
                # the blade hangs from the stalk's end, joined a quarter of the way along
                rise = math.radians(rnd.uniform(-30, 10))                 # an elephant ear hangs from its stalk, its face turned outward
                start = tip - Vector((math.cos(rise) * d.x, math.cos(rise) * d.y, math.sin(rise))) * (ln * 0.27)
                _blade(bm, uvl, start, heading, rise, ln, ln * rnd.uniform(0.74, 0.86), math.radians(rnd.uniform(15, 45)), math.radians(rnd.uniform(5, 12)), rnd.uniform(-0.25, 0.25), 0.0, 1.0, 0, segs=6)
        return build

    # ---- what else stands and lies in a coastal forest and on the shore beside it (23 December; the path-traced frames only)
    def heliconia(size, n, seed):
        def build(bm, uvl):
            rnd = random.Random(seed)
            for k in range(n):
                ang = k * 2.39996 + rnd.uniform(-0.4, 0.4); out = rnd.uniform(0.08, 0.5) * size; h = size * rnd.uniform(1.3, 2.3)
                d = Vector((math.cos(ang), math.sin(ang), 0)); foot = d * out + Vector((0, 0, -0.1))
                pts = [foot + d * (0.32 * h * (j / 4) ** 2) + Vector((0, 0, h * j / 4)) for j in range(5)]
                _tube(bm, uvl, pts, 0.028 * size + 0.008, 0.012, 5, 0, shade=(0.55, 0.98))
                m = rnd.randint(4, 6)
                for j in range(m):
                    t = 0.45 + 0.55 * j / (m - 1); p = pts[0].lerp(pts[-1], t) + d * (0.32 * h * (t * t - t))
                    hd = ang + (math.pi if j % 2 else 0.0) * 0.55 + rnd.uniform(-0.5, 0.5); ln = size * rnd.uniform(0.85, 1.35)
                    _blade(bm, uvl, p, hd, math.radians(rnd.uniform(48, 72)), ln, ln * rnd.uniform(0.26, 0.33), math.radians(rnd.uniform(25, 60)), math.radians(rnd.uniform(10, 20)),
                           rnd.uniform(-0.5, 0.5), 1.0 / 3 if rnd.random() < 0.25 else 0.0, 1.0 / 3, 0, segs=8)
        return build

    def treefern(height, n, seed):
        def build(bm, uvl):
            rnd = random.Random(seed); lean = Vector((rnd.uniform(-0.12, 0.12), rnd.uniform(-0.12, 0.12), 0))
            pts = [Vector((0, 0, -0.2)) + (lean * (k / 6) ** 2 + Vector((0, 0, k / 6))) * height for k in range(7)]
            _tube(bm, uvl, pts, 0.17, 0.11, 8, 0, shade=(0.02, 0.3))
            top = pts[-1]
            for k in range(n):
                age = k / max(1, n - 1); hd = k * 2.39996 + rnd.uniform(-0.3, 0.3); ln = rnd.uniform(1.9, 2.7)
                _blade(bm, uvl, top, hd, math.radians(72 - 60 * age + rnd.uniform(-6, 6)), ln, ln * rnd.uniform(0.3, 0.36), math.radians(55 + 60 * age + rnd.uniform(-10, 10)),
                       math.radians(rnd.uniform(4, 10)), rnd.uniform(-0.3, 0.3), 0.0, 0.5, 0, segs=12)
            for k in range(4 + int(rnd.random() * 4)):                    # last year's fronds: brown, hanging against the trunk
                hd = rnd.uniform(0, 6.283); ln = rnd.uniform(1.2, 1.9)
                _blade(bm, uvl, top - Vector((0, 0, rnd.uniform(0.05, 0.3))), hd, math.radians(rnd.uniform(-82, -60)), ln, ln * 0.22, math.radians(rnd.uniform(5, 18)),
                       math.radians(rnd.uniform(20, 40)), rnd.uniform(-0.6, 0.6), 0.5, 0.5, 0, segs=6)
        return build

    def climber(height, seed):
        def build(bm, uvl):
            rnd = random.Random(seed); wob = [Vector((rnd.uniform(-0.25, 0.25), rnd.uniform(-0.25, 0.25), 0)) for _ in range(9)]
            pts = [Vector((0, 0, -0.3))] + [wob[k] * (k / 8) + Vector((0, 0, height * k / 8)) for k in range(1, 9)]
            _tube(bm, uvl, pts, 0.36, 0.2, 10, 0, shade=(0.0, 0.16))
            for k in range(5):                                             # buttress roots running out from the foot
                a_ = k * 1.2566 + rnd.uniform(-0.3, 0.3); d = Vector((math.cos(a_), math.sin(a_), 0)); rl = rnd.uniform(1.0, 1.9)
                _tube(bm, uvl, [Vector((0, 0, rnd.uniform(0.8, 1.3))) + d * 0.2, d * (0.45 * rl) + Vector((0, 0, 0.32)), d * rl + Vector((0, 0, -0.15))], 0.15, 0.05, 5, 0, shade=(0.0, 0.1))
            z = 0.5
            while z < height:                                              # a climbing plant's leaves all the way up, each hanging out from the bark
                t = z / height; c = pts[min(8, int(t * 8))].lerp(pts[min(8, int(t * 8) + 1)], t * 8 - int(t * 8)); a_ = rnd.uniform(0, 6.283); r_ = 0.36 - 0.16 * t
                ln = rnd.uniform(0.32, 0.62) * (1 + 0.5 * t)
                _blade(bm, uvl, c + Vector((math.cos(a_), math.sin(a_), 0)) * r_, a_, math.radians(rnd.uniform(-5, 40)), ln, ln * rnd.uniform(0.36, 0.48), math.radians(rnd.uniform(60, 110)),
                       math.radians(rnd.uniform(10, 22)), rnd.uniform(-0.6, 0.6), 1.0 / 3 if rnd.random() < 0.2 else 0.0, 1.0 / 3, 0, segs=5)
                z += rnd.uniform(0.05, 0.14)
            top = pts[-1]
            for k in range(14):                                            # a ragged crown of long leaves where the climber spills over the top
                hd = k * 2.39996; ln = rnd.uniform(0.9, 1.5)
                _blade(bm, uvl, top + Vector((0, 0, rnd.uniform(-0.6, 0.1))), hd, math.radians(rnd.uniform(5, 60)), ln, ln * 0.3, math.radians(rnd.uniform(60, 120)), math.radians(15), rnd.uniform(-0.5, 0.5), 0.0, 1.0 / 3, 0, segs=7)
            for k in range(4 + int(rnd.random() * 3)):                     # lianas: ropes hanging from high on the trunk in a slack curve to the ground or back to the trunk
                a_ = rnd.uniform(0, 6.283); d = Vector((math.cos(a_), math.sin(a_), 0)); z0 = height * rnd.uniform(0.6, 0.98); reach = rnd.uniform(0.8, 2.6); z1 = rnd.uniform(-0.2, height * 0.3); sag = rnd.uniform(0.2, 0.5)
                lp = []
                for j in range(11):
                    u_ = j / 10; lp.append(pts[-1] * 0 + d * (0.25 + reach * math.sin(u_ * math.pi * 0.5)) + Vector((0, 0, z0 + (z1 - z0) * u_ - sag * height * 0.25 * math.sin(u_ * math.pi))) + Vector((rnd.uniform(-0.04, 0.04), rnd.uniform(-0.04, 0.04), 0)))
                _tube(bm, uvl, lp, rnd.uniform(0.014, 0.03), 0.012, 4, 0, shade=(0.0, 0.2))
                for j in range(2, 10):
                    if rnd.random() < 0.6:
                        ln = rnd.uniform(0.16, 0.3); _blade(bm, uvl, lp[j], rnd.uniform(0, 6.283), math.radians(rnd.uniform(-30, 20)), ln, ln * 0.5, math.radians(rnd.uniform(40, 90)), math.radians(15), 0.0, 0.0, 1.0 / 3, 0, segs=3)
        return build

    def creeper(reach, n, seed):
        def build(bm, uvl):
            rnd = random.Random(seed)
            for k in range(n):                                             # runners over the ground from one root, a round leaf on a short stalk every hand's width
                a_ = k * 6.283 / n + rnd.uniform(-0.35, 0.35); ln = reach * rnd.uniform(0.5, 1.0); bend = rnd.uniform(-0.6, 0.6); lp = []
                for j in range(9):
                    u_ = j / 8; a2 = a_ + bend * u_; lp.append(Vector((math.cos(a2), math.sin(a2), 0)) * (ln * u_) + Vector((0, 0, 0.03 + 0.012 * math.sin(j * 2.1 + k))))
                _tube(bm, uvl, lp, 0.006, 0.004, 3, 0, shade=(0.6, 0.95))
                d_ = 0.1
                while d_ < ln:
                    u_ = d_ / ln; j = min(7, int(u_ * 8)); c = lp[j].lerp(lp[j + 1], u_ * 8 - j); ll = rnd.uniform(0.07, 0.13)
                    _blade(bm, uvl, c, a_ + bend * u_ + rnd.choice((-1, 1)) * rnd.uniform(0.8, 1.6), math.radians(rnd.uniform(25, 60)), ll, ll * rnd.uniform(0.75, 0.95), math.radians(rnd.uniform(30, 70)),
                           math.radians(rnd.uniform(8, 20)), 0.0, 0.0, 1.0 / 3, 0, segs=3)
                    d_ += rnd.uniform(0.07, 0.16)
        return build

    def _nut(bm, uvl, c, r, ln, yaw, shade):
        rings = []
        for i in range(7):
            th = math.pi * i / 6; rr = r * math.sin(th); zz = math.cos(th) * r * ln
            rings.append([bm.verts.new(c + Vector((zz * math.cos(yaw) - rr * math.cos(k * 0.7854) * math.sin(yaw), zz * math.sin(yaw) + rr * math.cos(k * 0.7854) * math.cos(yaw), r + rr * math.sin(k * 0.7854))) ) for k in range(8)])
        for i in range(6):
            for k in range(8):
                try:
                    fc = bm.faces.new((rings[i][k], rings[i][(k + 1) % 8], rings[i + 1][(k + 1) % 8], rings[i + 1][k])); fc.smooth = True
                    for lp in fc.loops: lp[uvl].uv = (shade, 0.02)
                except Exception: pass

    def coconuts(n, seed):
        def build(bm, uvl):
            rnd = random.Random(seed)
            for k in range(n):
                a_ = rnd.uniform(0, 6.283); d_ = rnd.uniform(0.3, 1.6)
                _nut(bm, uvl, Vector((math.cos(a_) * d_, math.sin(a_) * d_, -0.02)), rnd.uniform(0.1, 0.135), rnd.uniform(1.15, 1.4), rnd.uniform(0, 6.283), rnd.choice((0.03, 0.1, 0.18, 0.3, 0.75)))
        return build

    def frond(length, seed):
        def build(bm, uvl):
            rnd = random.Random(seed); bend = rnd.uniform(-0.25, 0.25)
            lp = [Vector((length * (j / 10 - 0.5), bend * length * (j / 10 - 0.5) ** 2, 0.05 + 0.1 * math.sin(j / 10 * math.pi))) for j in range(11)]
            _tube(bm, uvl, lp, 0.035, 0.008, 4, 0, shade=(0.05, 0.25))
            x = 0.6
            while x < length - 0.05:
                u_ = x / length; j = min(9, int(u_ * 10)); c = lp[j].lerp(lp[j + 1], u_ * 10 - j); ll = (0.75 * math.sin(math.pi * min(1.0, u_ * 1.05)) + 0.15) * rnd.uniform(0.8, 1.1)
                for sd in (1, -1):
                    _blade(bm, uvl, c, sd * math.radians(rnd.uniform(55, 80)), math.radians(rnd.uniform(4, 16)), ll, 0.045, math.radians(rnd.uniform(6, 20)), math.radians(25), rnd.uniform(-0.4, 0.4), 2.0 / 3, 1.0 / 3, 0, segs=3)
                x += 0.065
        return build

    def bamboo(height, n, seed):
        def build(bm, uvl):
            rnd = random.Random(seed)
            for k in range(n):                                             # a clump: culms close together at the foot, arching apart at the top
                a_ = rnd.uniform(0, 6.283); d = Vector((math.cos(a_), math.sin(a_), 0)); out = rnd.uniform(0.05, 0.55); h = height * rnd.uniform(0.6, 1.0); arch = rnd.uniform(0.12, 0.42) * h
                pts = [d * (out + arch * (j / 9) ** 2.4) + Vector((0, 0, -0.1 + h * (j / 9) - 0.22 * arch * (j / 9) ** 3)) for j in range(10)]
                _tube(bm, uvl, pts, rnd.uniform(0.028, 0.045), 0.008, 5, 0, shade=(0.7, 0.99))
                for j in range(3, 10):                                     # leaf sprays from the upper joints
                    for q in range(rnd.randint(2, 4)):
                        hd = rnd.uniform(0, 6.283); tw = pts[j] + Vector((math.cos(hd), math.sin(hd), 0.1)) * rnd.uniform(0.15, 0.5)
                        _tube(bm, uvl, [pts[j], tw], 0.006, 0.003, 3, 0, shade=(0.8, 0.95))
                        for e in range(rnd.randint(3, 5)):
                            ln = rnd.uniform(0.16, 0.28); _blade(bm, uvl, pts[j].lerp(tw, rnd.uniform(0.4, 1.0)), hd + rnd.uniform(-1.0, 1.0), math.radians(rnd.uniform(-25, 35)), ln, ln * 0.14, math.radians(rnd.uniform(20, 70)), math.radians(12), rnd.uniform(-0.5, 0.5), 0.0, 1.0 / 3, 0, segs=2)
        return build

    def pandanus(height, heads, seed):
        def build(bm, uvl):
            rnd = random.Random(seed); top = Vector((rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3), height))
            _tube(bm, uvl, [Vector((0, 0, 0.5)), top * 0.5 + Vector((0, 0, 0.3)), top], 0.11, 0.08, 7, 0, shade=(0.02, 0.2))
            for k in range(7):                                             # stilt roots: straight props from the trunk down into the sand
                a_ = k * 0.8976 + rnd.uniform(-0.2, 0.2); d = Vector((math.cos(a_), math.sin(a_), 0))
                _tube(bm, uvl, [Vector((0, 0, rnd.uniform(0.7, 1.3))) + d * 0.08, d * rnd.uniform(0.5, 0.95) + Vector((0, 0, -0.2))], 0.04, 0.03, 5, 0, shade=(0.05, 0.2))
            for hk in range(heads):
                a_ = hk * 2.1 + rnd.uniform(-0.4, 0.4); d = Vector((math.cos(a_), math.sin(a_), 0)); hp = top + d * rnd.uniform(0.3, 0.9) * (hk > 0) + Vector((0, 0, rnd.uniform(-0.1, 0.5) * (hk > 0)))
                if hk: _tube(bm, uvl, [top - Vector((0, 0, 0.5)), hp], 0.07, 0.06, 6, 0, shade=(0.02, 0.2))
                for q in range(34):                                        # a head of long sword leaves in a spiral, the old ones bent down and brown
                    age = q / 33.0; hd = q * 2.39996; ln = rnd.uniform(0.9, 1.5)
                    _blade(bm, uvl, hp, hd, math.radians(78 - 95 * age + rnd.uniform(-8, 8)), ln, ln * 0.075, math.radians(20 + 70 * age), math.radians(28), rnd.uniform(-0.2, 0.2), 2.0 / 3 if age > 0.86 else (1.0 / 3 if age > 0.6 else 0.0), 1.0 / 3, 0, segs=6)
        return build

    def bougain(size, seed):
        def build(bm, uvl):
            rnd = random.Random(seed)
            for k in range(16):                                            # long canes arching out of a mound, green leaves along them, papery flowers thick toward their ends
                a_ = k * 2.39996 + rnd.uniform(-0.3, 0.3); d = Vector((math.cos(a_), math.sin(a_), 0)); ln = size * rnd.uniform(0.9, 1.9); up = rnd.uniform(0.6, 1.3)
                pts = [d * (ln * (j / 8)) + Vector((0, 0, ln * up * (j / 8) - 0.9 * ln * up * (j / 8) ** 2 + 0.05)) for j in range(9)]
                _tube(bm, uvl, pts, 0.014, 0.004, 3, 0, shade=(0.05, 0.4))
                for j in range(1, 9):
                    for q in range(5):
                        fl = rnd.random() < (j / 8.0) ** 1.2 * 0.85; ll = rnd.uniform(0.05, 0.09) if fl else rnd.uniform(0.06, 0.11)
                        _blade(bm, uvl, pts[j - 1].lerp(pts[j], rnd.random()) + Vector((rnd.uniform(-0.05, 0.05), rnd.uniform(-0.05, 0.05), rnd.uniform(-0.03, 0.06))), rnd.uniform(0, 6.283), math.radians(rnd.uniform(-20, 70)), ll, ll * (0.9 if fl else 0.6),
                               math.radians(rnd.uniform(10, 60)), math.radians(rnd.uniform(15, 35)), rnd.uniform(-0.6, 0.6), 0.5 if fl else 0.0, 0.5, 0, segs=2)
        return build

    if not AREA_RUN and os.environ.get('NEW_PLANTS', '0') != '0':
        def _reg(prefix, builds, leaf):
            try:
                for i_, b_ in enumerate(builds): col.objects.link(_plant_object('%s_%d' % (prefix, i_), b_, mats, leaf))
            except Exception:
                import traceback; traceback.print_exc(); print('PLANT kind failed:', prefix, flush=True)
        _reg('heliconia', [heliconia(sz, n, 110 + i) for i, (sz, n) in enumerate(((1.0, 7), (1.3, 9), (0.8, 6)))], 'banana')
        _reg('treefern', [treefern(hh, n, 130 + i) for i, (hh, n) in enumerate(((2.6, 12), (3.8, 14), (1.8, 10)))], 'fern')
        _reg('climber', [climber(hh, 150 + i) for i, hh in enumerate((8.5, 11.0, 7.0))], 'banana')
        _reg('creeper', [creeper(rc, n, 170 + i) for i, (rc, n) in enumerate(((1.6, 8), (2.3, 10), (1.1, 6)))], 'banana')
        _reg('coconuts', [coconuts(n, 190 + i) for i, n in enumerate((2, 4, 3))], 'banana')
        _reg('frond', [frond(ln, 210 + i) for i, ln in enumerate((3.4, 4.2))], 'banana')
        _reg('bamboo', [bamboo(hh, n, 230 + i) for i, (hh, n) in enumerate(((8.0, 22), (10.5, 28), (6.5, 16)))], 'banana')
        _reg('pandanus', [pandanus(hh, hd, 250 + i) for i, (hh, hd) in enumerate(((2.4, 3), (3.2, 4), (1.8, 2)))], 'banana')
        _reg('bougain', [bougain(sz, 270 + i) for i, sz in enumerate((1.3, 1.8, 1.0))], 'flower')
    for i, (hh, n) in enumerate(((3.2, 12), (2.5, 11), (3.9, 13), (1.7, 8))):
        col.objects.link(_plant_object('banana_%d' % i, banana(hh, n, 40 + i), mats, 'banana'))
    for i, (sz, n) in enumerate(((1.25, 11), (1.6, 13), (0.95, 9))):
        col.objects.link(_plant_object('taro_%d' % i, taro(sz, n, 70 + i), mats, 'taro'))
    return col


try:
    _pc3 = plants3d_collection()
    print('PART plants3d', [(o.name, len(o.data.polygons)) for o in _pc3.objects], flush=True)
except Exception:
    import traceback; traceback.print_exc()
