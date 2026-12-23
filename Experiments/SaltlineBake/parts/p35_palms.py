# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: palm trees. Edit only this file for this part.
# ---------------------------------------------------------------- palms: no free scanned palm exists, so they are modelled here
def frond_image():
    W, H = 128, 512; im = bpy.data.images.new('frond', W, H, alpha=True); px = [0.0] * (W * H * 4)
    import random; rnd = random.Random(7)
    for y in range(H):
        t = y / H; half = 0.5 * W * (0.10 + 0.9 * math.sin(math.pi * min(1, t * 1.1)))
        for x in range(W):
            dx = abs(x - W / 2)
            # leaflets: thin bands angled back from the midrib
            band = ((y + dx * 0.9) % 6) < 3.4
            inside = dx < half and (band or dx < 2.2)
            if inside:
                g = 0.18 + 0.12 * rnd.random() + 0.1 * (1 - t); r = g * 0.62 + 0.03 * rnd.random(); b = g * 0.22
                if dx < 2.2: r, g, b = 0.35, 0.33, 0.18
                i = (y * W + x) * 4; px[i:i + 4] = [r, g, b, 1.0]
    im.pixels = px; im.pack(); return im
def palm_crown(seed, lean, nfr, ndead, nuts):
    """a coconut palm's crown leaf by leaf (p34_jungle's sheets): spears standing in the middle, full leaves arching out, the oldest
    hanging along the stem; every leaflet a narrow folded strap that leaves the rib obliquely and hangs by its own weight"""
    rng = np.random.default_rng(seed * 101 + 7); M = JGMesh(); crown = np.array([lean, 0.0, 11.95])
    for f in range(nfr):
        age = f / max(1, nfr - 1); dead = f >= nfr - ndead; hd = f * 2.39996 + rng.uniform(-0.25, 0.25)
        rise = math.radians(84 - 112 * age ** 0.85 + rng.uniform(-7, 7)); bend = math.radians(28 + 62 * min(1, age * 1.5) + rng.uniform(-8, 14)); ln = (3.4 + 1.9 * min(1, age * 3)) * rng.uniform(0.9, 1.1)
        if dead: rise = math.radians(-48 + rng.uniform(-12, 10)); bend = math.radians(38)
        base = crown + np.array([math.cos(hd) * 0.13, math.sin(hd) * 0.13, 0.25 - 0.5 * age])
        P, sd, nr, d = jg_spine(base, hd, rise, bend, ln, rng.uniform(-0.9, 0.9) * (0.4 + 0.6 * age), 61, rng.uniform(-0.18, 0.18))
        jg_tube(M, P[::3], np.interp(np.linspace(0, 1, 21), [0, 0.06, 0.2, 1], [0.075, 0.042, 0.026, 0.004]), 6, 1 if not dead else 2, np.array([0.5, 0.5, 0.0]), flat=0.7)
        n = int(92 * (0.75 + 0.25 * min(1, age * 3))); t = np.clip(np.linspace(0.15, 0.995, n) + rng.normal(0, 0.002, n), 0.14, 0.998); i = t * 60; i0 = np.clip(i.astype(int), 0, 59); w = (i - i0)[:, None]; at = lambda A: A[i0] * (1 - w) + A[i0 + 1] * w
        B, S_, N_, D_ = at(P), at(sd), at(nr), at(d); u = (t - 0.15) / 0.85
        for sg in (1.0, -1.0):
            keep = rng.random(n) > (0.02 + 0.10 * age + (0.35 if dead else 0)); k = int(keep.sum()); a = np.radians(np.interp(u, [0, 0.25, 0.75, 1], [72, 60, 42, 14])) + rng.normal(0, 0.05, n)          # the way it leaves the rib
            lift = (0.42 - 0.35 * age) * (1 - 0.5 * u) + rng.normal(0, 0.07, n); q = S_ * (sg * np.sin(a))[:, None] + D_ * np.cos(a)[:, None] + N_ * lift[:, None]; q = q / np.linalg.norm(q, axis=1, keepdims=True)
            L_ = np.interp(u, [0, 0.12, 0.4, 0.8, 1], [0.50, 0.78, 1.0, 0.62, 0.26]) * 1.02 * (0.7 + 0.3 * min(1, age * 3)) * rng.uniform(0.9, 1.08, n); up = np.cross(q, np.cross(N_, q)); up = up / np.maximum(np.linalg.norm(up, axis=1, keepdims=True), 1e-6)
            dr = (0.55 + 0.9 * age + 0.25 * u) * rng.uniform(0.75, 1.3, n) * (1.6 if dead else 1.0); lv = np.stack([rng.uniform(0, 1, n), rng.uniform(0, 1, n) * 0.5 + rng.uniform(0, 0.5), np.clip(rng.normal(0.05 + 0.5 * max(0, age - 0.6), 0.08, n), 0, 1), np.zeros(n)], -1)
            jg_straps(M, (B - N_ * 0.004)[keep], q[keep], up[keep], L_[keep], 0.046 * np.ones(k), dr[keep], 0.42, 6, lambda x: np.interp(x, [0, 0.08, 0.35, 0.75, 1], [0.35, 0.8, 1.0, 0.62, 0.04]), 2 if dead else 0, lv[keep], curl=rng.uniform(-0.5, 0.5, k))
    # the dry sheaths and cut stalks under the crown, and the nuts among them
    m = 16; a = rng.uniform(0, 6.283, m); D = np.stack([np.cos(a), np.sin(a), rng.uniform(0.5, 1.6, m)], -1); D /= np.linalg.norm(D, axis=1, keepdims=True); Bs = crown + np.stack([np.cos(a) * 0.12, np.sin(a) * 0.12, rng.uniform(-0.75, -0.1, m)], -1)
    for j in range(m): x = np.linspace(0, 1, 5)[:, None]; jg_tube(M, Bs[j] + D[j] * x * rng.uniform(0.22, 0.6), np.linspace(0.055, 0.03, 5), 6, 2, np.array([0.5, 0.5, 0.0]), flat=0.6)
    for j in range(nuts):
        a = j * 2.39996 + rng.uniform(0, 0.6); rr = rng.uniform(0.2, 0.36); c = crown + np.array([math.cos(a) * rr, math.sin(a) * rr, -0.18 - rng.uniform(0, 0.32)]); x = np.linspace(0, 1, 9); rad = 0.122 * rng.uniform(0.85, 1.15)
        jg_tube(M, c + np.array([0, 0, -1.0]) * (x[:, None] - 0.5) * rad * 2.5, rad * np.sin(np.pi * np.clip(0.03 + 0.95 * x, 0, 1)) ** 0.62, 10, 3 if rng.random() < 0.7 else 2, np.array([0.5, 0.5, 0.0]))
    return M


def palm_collection(seed=3, tag='', lean=1.4, nfr=28, ndead=3, nuts=0):
    import bmesh
    col = bpy.data.collections.new('palm' + tag); lib.children.link(col)
    # trunk: 12 m, tapering, curving gently, ring scars from a wave bump
    bm = bmesh.new(); rings = 260 if DAY else 28; sides = 20 if DAY else 12; prev = None
    for i in range(rings + 1):
        t = i / rings; z = 12.0 * t; xo = lean * t * t; r = 0.24 - 0.09 * t + 0.03 * math.exp(-((t - 0.02) / 0.04) ** 2)
        if DAY:          # the scars the fallen leaves left: a ring every hand's breadth, its lower lip standing out, never quite even
            q_ = (z + 0.02 * math.sin(z * 2.3 + seed)) / (0.105 + 0.02 * math.sin(z * 0.9 + seed)); r += 0.011 * (1 - (q_ % 1.0)) ** 2 + 0.004 * math.sin(z * 5.1 + seed); r += 0.05 * math.exp(-z / 0.35)
        ring = [bm.verts.new((xo + r * math.cos(a * 2 * math.pi / sides), r * math.sin(a * 2 * math.pi / sides), z)) for a in range(sides)]
        if prev:
            for a in range(sides):
                bm.faces.new((prev[a], prev[(a + 1) % sides], ring[(a + 1) % sides], ring[a]))
        prev = ring
    me = bpy.data.meshes.new('trunk'); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    tr = bpy.data.objects.new('trunk', me); col.objects.link(tr)
    bark = bpy.data.materials.new('palm_bark'); bark.use_nodes = True; nt = bark.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    oc = N.new('ShaderNodeTexCoord').outputs['Object']
    bp_ = os.path.join(ASSETS, 'tex', 'bark_brown_02_diff.jpg')
    if os.path.exists(bp_):
        bt = N.new('ShaderNodeTexImage'); bt.image = img(bp_, True); bt.projection = 'BOX'; bt.projection_blend = 0.3
        mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (2.2, 2.2, 0.9); L.new(oc, mp.inputs['Vector']); L.new(mp.outputs['Vector'], bt.inputs['Vector'])
        tint = N.new('ShaderNodeMix'); tint.data_type = 'RGBA'; tint.blend_type = 'MULTIPLY'; tint.inputs[0].default_value = 1.0
        if DAY:          # (a palm's stem is grey, not brown)
            gy_ = N.new('ShaderNodeHueSaturation'); gy_.inputs['Saturation'].default_value = 0.42; gy_.inputs['Value'].default_value = 1.35; L.new(bt.outputs['Color'], gy_.inputs['Color']); L.new(gy_.outputs['Color'], tint.inputs[6])
        else: L.new(bt.outputs['Color'], tint.inputs[6])
        tint.inputs[7].default_value = (1.45, 1.4, 1.28, 1) if DAY else (0.95, 0.88, 0.78, 1); L.new(tint.outputs[2], b.inputs['Base Color'])
    else:
        b.inputs['Base Color'].default_value = (0.2, 0.17, 0.13, 1)
    b.inputs['Roughness'].default_value = 0.9
    # leaf-base scars: offset rows of diamond-ish plates spiralling up the trunk
    br = N.new('ShaderNodeTexBrick'); br.offset = 0.5; br.inputs['Scale'].default_value = 1.0
    br.inputs['Brick Width'].default_value = 0.18; br.inputs['Row Height'].default_value = 0.11; br.inputs['Mortar Size'].default_value = 0.012; br.inputs['Mortar Smooth'].default_value = 0.6
    mp2 = N.new('ShaderNodeMapping'); mp2.inputs['Rotation'].default_value = (0, 0, 0.0); L.new(oc, mp2.inputs['Vector']); L.new(mp2.outputs['Vector'], br.inputs['Vector'])
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.45; L.new(br.outputs['Fac'], bump.inputs['Height']); L.new(bump.outputs['Normal'], b.inputs['Normal'])
    me.materials.append(bark)
    # fronds: a curved midrib with hundreds of separate drooping leaflets, the way a real coconut palm leaf is built
    fm = bpy.data.materials.new('palm_leaf'); fm.use_nodes = True; nt = fm.node_tree; N = nt.nodes; L = nt.links
    pb = N['Principled BSDF']; pb.inputs['Roughness'].default_value = 0.5
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3.0
    cr = N.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (0.055, 0.135, 0.025, 1); cr.color_ramp.elements[1].color = (0.17, 0.27, 0.055, 1)          # (a well watered palm: greener than the first one, which read yellow)
    real_ = DAY and bool(globals().get('JG_LEAF')) and not AREA_RUN
    if real_:          # (each leaflet its own shade, the old leaves going yellow; a hard shine on their skins)
        pb.inputs['Roughness'].default_value = 0.36; va_ = N.new('ShaderNodeAttribute'); va_.attribute_name = 'lv'; vs_ = N.new('ShaderNodeSeparateColor'); L.new(va_.outputs['Color'], vs_.inputs[0]); L.new(vs_.outputs[1], cr.inputs['Fac'])
        yl_ = N.new('ShaderNodeRGB'); yl_.outputs[0].default_value = (0.36, 0.30, 0.06, 1); crc_ = mix(nt, vs_.outputs[2], cr.outputs['Color'], yl_.outputs[0])
    else: L.new(nz.outputs['Fac'], cr.inputs['Fac']); crc_ = cr.outputs['Color']
    oi_ = N.new('ShaderNodeObjectInfo'); hv_ = N.new('ShaderNodeHueSaturation'); vr_ = N.new('ShaderNodeMapRange'); vr_.inputs[3].default_value = 0.8; vr_.inputs[4].default_value = 1.2; L.new(oi_.outputs['Random'], vr_.inputs[0])
    L.new(vr_.outputs[0], hv_.inputs['Value']); L.new(crc_, hv_.inputs['Color']); L.new(hv_.outputs['Color'], pb.inputs['Base Color'])          # (no two palms the same green)
    tl = N.new('ShaderNodeBsdfTranslucent'); L.new(hv_.outputs['Color'], tl.inputs['Color'])
    mx = N.new('ShaderNodeMixShader'); mx.inputs[0].default_value = 0.4
    L.new(pb.outputs[0], mx.inputs[1]); L.new(tl.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N['Material Output'].inputs['Surface'])
    rm = bpy.data.materials.new('palm_rib'); rm.use_nodes = True; rb = rm.node_tree.nodes['Principled BSDF']; rb.inputs['Base Color'].default_value = (0.22, 0.2, 0.1, 1); rb.inputs['Roughness'].default_value = 0.6
    bm = bmesh.new(); rnd = __import__('random').Random(seed)
    crown = Vector((lean, 0, 12.0)); up_z = Vector((0, 0, 1))
    def rib_point(d, ln, up, t):
        dist = ln * t; h = dist * up - 0.55 * dist * dist / ln
        return crown + d * dist + Vector((0, 0, h))
    for f in range(nfr):
        a = f * 2.39996 + rnd.random() * 0.25; up = 1.15 if f < 6 else 0.2 + rnd.random() * 0.55; ln = 3.6 + rnd.random() * 1.6; segs = 30
        d = Vector((math.cos(a), math.sin(a), 0)); side = Vector((-math.sin(a), math.cos(a), 0))
        dead = f >= nfr - ndead     # the oldest fronds: brown, hanging low
        pts = [rib_point(d, ln, up - (0.9 if dead else 0), j / segs) for j in range(segs + 1)]
        # midrib: a thin ribbon
        for j in range(segs):
            w0 = 0.035 * (1 - j / segs) + 0.008; w1 = 0.035 * (1 - (j + 1) / segs) + 0.008
            v = [bm.verts.new(pts[j] - side * w0), bm.verts.new(pts[j] + side * w0), bm.verts.new(pts[j + 1] + side * w1), bm.verts.new(pts[j + 1] - side * w1)]
            fc = bm.faces.new(v); fc.material_index = 1
        for j in range(3, segs):
            t = j / segs; tang = (pts[j + 1] - pts[j]).normalized()
            for sd in (1, -1):
                for k in range(2):     # two leaflets per side per segment, slightly fanned
                    ll = (0.95 * math.sin(math.pi * min(1.0, t * 1.05)) + 0.12) * (0.85 + 0.3 * rnd.random())
                    droop = 0.55 + 0.5 * t + 0.25 * rnd.random()
                    dirv = (side * sd * math.cos(droop) - up_z * math.sin(droop) + tang * (0.45 + 0.1 * k)).normalized()
                    base = pts[j] + tang * (k * 0.06); wl = 0.028 + 0.012 * rnd.random()
                    nrm = dirv.cross(tang).normalized()
                    mid = base + dirv * ll * 0.5 - up_z * 0.06 * ll; tip = base + dirv * ll - up_z * 0.16 * ll
                    q = [bm.verts.new(base), bm.verts.new(mid + nrm * wl), bm.verts.new(tip), bm.verts.new(mid - nrm * wl)]
                    fc = bm.faces.new(q); fc.material_index = 2 if dead else 0
    if nuts:
        # coconuts: a cluster hanging under the crown, green ones and a few gone yellow-brown
        try:
            from mathutils import Matrix as _PMx
            for k in range(nuts):
                a_ = k * 2.39996 + rnd.random() * 0.5; rr = 0.2 + 0.14 * rnd.random(); c_ = crown + Vector((math.cos(a_) * rr, math.sin(a_) * rr, -0.22 - 0.3 * rnd.random()))
                ret = bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=0.115 + 0.03 * rnd.random(), matrix=_PMx.Translation(c_) @ _PMx.Diagonal((1.0, 1.0, 1.25, 1.0)))
                for fc in {f_ for v_ in ret['verts'] for f_ in v_.link_faces}: fc.material_index = 3 if rnd.random() < 0.7 else 2; fc.smooth = True
        except Exception:
            import traceback; traceback.print_exc()
    me2 = bpy.data.meshes.new('fronds'); bm.to_mesh(me2); bm.free(); me2.materials.append(fm); me2.materials.append(rm)
    dm = bpy.data.materials.new('palm_dead'); dm.use_nodes = True; db = dm.node_tree.nodes['Principled BSDF']; db.inputs['Base Color'].default_value = (0.28, 0.2, 0.11, 1); db.inputs['Roughness'].default_value = 0.8
    me2.materials.append(dm)
    nm_ = bpy.data.materials.new('palm_nut'); nm_.use_nodes = True; nb_ = nm_.node_tree.nodes['Principled BSDF']; nb_.inputs['Base Color'].default_value = (0.16, 0.2, 0.05, 1); nb_.inputs['Roughness'].default_value = 0.45
    if nuts or real_: me2.materials.append(nm_)
    if real_:
        try:
            M_ = palm_crown(seed, lean, nfr, ndead, nuts); fr = jg_object(M_, 'fronds', [fm, rm, dm, nm_]); col.objects.link(fr); print('PLANT palm leaf by leaf', len(fr.data.polygons), 'faces', flush=True); return col
        except Exception:
            import traceback; traceback.print_exc()
    fr = bpy.data.objects.new('fronds', me2); col.objects.link(fr)
    return col
if S.get('palms'):
    pc = palm_collection()
    if AREA_RUN or os.environ.get('PALM_KINDS', '0') == '0':
        scatter_points('palms', pc, [(p['x'], p['y'], p['z'] - 0.2, p['r'], p['h'] / 12.0) for p in S['palms']])
    else:
        # (23 December) no two palms are alike: four of them, leaning more or less, fuller or thinner crowns, more or fewer dead
        # fronds hanging, most carrying nuts. Which palm stands where is fixed by its own place, so every frame shows the same.
        try:
            _pv = [palm_collection(3, '_a', 1.4, 34, 1, 9), palm_collection(11, '_b', 2.6, 30, 2, 6), palm_collection(23, '_c', 0.5, 38, 0, 12), palm_collection(37, '_d', 3.4, 27, 2, 0)]
        except Exception:
            import traceback; traceback.print_exc(); _pv = [pc]
        _pp = S['palms']
        for _k, _c in enumerate(_pv):
            _sub = [(p['x'], p['y'], p['z'] - 0.2, p['r'], p['h'] / 12.0) for p in _pp if int(abs(p['x']) * 7 + abs(p['y']) * 13) % len(_pv) == _k]
            if _sub: scatter_points('palms_%d' % _k, _c, _sub)
        print('PLANT palms', len(_pp), 'in', len(_pv), 'kinds', flush=True)
mark('scatter')

