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
        L.new(bt.outputs['Color'], tint.inputs[6]); tint.inputs[7].default_value = (1.45, 1.4, 1.28, 1) if DAY else (0.95, 0.88, 0.78, 1); L.new(tint.outputs[2], b.inputs['Base Color'])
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
    L.new(nz.outputs['Fac'], cr.inputs['Fac']); oi_ = N.new('ShaderNodeObjectInfo'); hv_ = N.new('ShaderNodeHueSaturation'); vr_ = N.new('ShaderNodeMapRange'); vr_.inputs[3].default_value = 0.8; vr_.inputs[4].default_value = 1.2; L.new(oi_.outputs['Random'], vr_.inputs[0])
    L.new(vr_.outputs[0], hv_.inputs['Value']); L.new(cr.outputs['Color'], hv_.inputs['Color']); L.new(hv_.outputs['Color'], pb.inputs['Base Color'])          # (no two palms the same green)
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
    if nuts: me2.materials.append(nm_)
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

