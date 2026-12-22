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


def _plant_object(name, build, mats, leaf):
    import bmesh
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
