# SALTLINE bake part: runs inside bake.py's namespace. Owner: what people have built and left along a coast road (23 December).
# A road like this is never empty of people's things: a tea stall at a lay-by where the rail stops, a tin-roofed shed, a fishing
# landing below the road (steps down the bank, a hut, boats hauled up the sand, a plank pier, floats), barriers where the rail
# was hit, a bench where the view is, boxes on the power poles, manholes, tyres, crates, drums.
# The places come from export_section.mjs (S['life']: the road's middle at a metre and the way the road runs there); scanned
# props are Poly Haven's (fetch_assets.py PROPS); huts, steps and the pier are built here from boxes with scanned wood, tin and
# concrete on them. Frames only for now (the playable export does not carry them yet).
if DAY and not AREA_RUN and S.get('life'):
    import bmesh as _lb, random as _lr, traceback as _ltb
    from mathutils import Matrix as _LM
    from mathutils.bvhtree import BVHTree as _LBV
    try:
        import numpy as _lnp
        _v = _lnp.empty(len(terrain.data.vertices) * 3, _lnp.float32); terrain.data.vertices.foreach_get('co', _v); _v = _v.reshape(-1, 3)
        _mw = _lnp.array(terrain.matrix_world, _lnp.float32); _v = _v @ _mw[:3, :3].T + _mw[:3, 3]
        terrain.data.calc_loop_triangles(); _t = _lnp.empty(len(terrain.data.loop_triangles) * 3, _lnp.int32); terrain.data.loop_triangles.foreach_get('vertices', _t)
        _ltree = _LBV.FromPolygons(_v.tolist(), _t.reshape(-1, 3).tolist())
    except Exception:
        _ltb.print_exc(); _ltree = None
    def _gz(x, y, z0=0.0):
        if _ltree is None: return z0
        h = _ltree.ray_cast(Vector((x, y, 400.0)), Vector((0, 0, -1)), 800.0)
        return h[0].z if h[0] is not None else z0
    _rnd = _lr.Random(23)

    # ---------------------------------------------------------------- materials (pictures laid by metres: UV 1 = 1 m)
    def _tmat(name, tex, scale=0.5, tint=None, flat=(0.3, 0.26, 0.22), rough=0.8, metal=0.0):
        m = bpy.data.materials.get('life_' + name)
        if m: return m
        m = bpy.data.materials.new('life_' + name); m.use_nodes = True; nt = m.node_tree; pb = nt.nodes['Principled BSDF']
        pb.inputs['Base Color'].default_value = (flat[0], flat[1], flat[2], 1); pb.inputs['Roughness'].default_value = rough; pb.inputs['Metallic'].default_value = metal
        tp = lambda k: os.path.join(ASSETS, 'tex', '%s_%s.jpg' % (tex, k))
        try:
            if tex and os.path.exists(tp('diff')):
                # (the scale goes into the corners' own UVs, not a mapping node: a plain picture on plain UVs is what an export can carry)
                tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); nt.links.new(tc.outputs['UV'], mp.inputs['Vector']); m['uvs'] = scale
                t = nt.nodes.new('ShaderNodeTexImage'); t.image = img(tp('diff'), True); nt.links.new(mp.outputs['Vector'], t.inputs['Vector']); col = t.outputs['Color']
                if tint:
                    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1.0
                    nt.links.new(col, mx.inputs[6]); mx.inputs[7].default_value = (tint[0], tint[1], tint[2], 1); col = mx.outputs[2]
                nt.links.new(col, pb.inputs['Base Color'])
                if os.path.exists(tp('rough')):
                    r = nt.nodes.new('ShaderNodeTexImage'); r.image = img(tp('rough'), False); nt.links.new(mp.outputs['Vector'], r.inputs['Vector']); nt.links.new(r.outputs['Color'], pb.inputs['Roughness'])
                if os.path.exists(tp('nor')):
                    n = nt.nodes.new('ShaderNodeTexImage'); n.image = img(tp('nor'), False); nt.links.new(mp.outputs['Vector'], n.inputs['Vector'])
                    nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(n.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], pb.inputs['Normal'])
            else:
                print('LIFE texture missing', tex, flush=True)
        except Exception:
            _ltb.print_exc()
        return m
    _TIN = _tmat('tin', 'rusty_corrugated_iron', 0.6, rough=0.6, flat=(0.33, 0.2, 0.13))
    _PLANK = _tmat('plank', 'weathered_planks', 0.55, flat=(0.3, 0.27, 0.23))
    _BLUE = _tmat('blue', 'blue_painted_planks', 0.6, flat=(0.16, 0.3, 0.42))
    _CONC = _tmat('concrete', 'concrete_wall_008', 0.4, flat=(0.42, 0.41, 0.39))
    _PILE = _tmat('pile', 'weathered_brown_planks', 0.7, tint=(0.55, 0.5, 0.45), flat=(0.14, 0.11, 0.09))
    _DECK = _tmat('deck', 'weathered_brown_planks', 0.8, tint=(0.95, 0.92, 0.88), flat=(0.3, 0.26, 0.22))
    _GRAV = _tmat('gravel', 'gravel_road', 0.6, tint=(0.62, 0.6, 0.57), flat=(0.3, 0.29, 0.27), rough=0.95)
    _STEEL = _tmat('steel', None, flat=(0.36, 0.38, 0.39), rough=0.45, metal=0.9)

    # ---------------------------------------------------------------- geometry: one mesh a material, boxes and round posts
    _LB = {}
    def _bmof(mat):
        if mat.name not in _LB:
            b = _lb.new(); _LB[mat.name] = (b, b.loops.layers.uv.new('UVMap'), mat)
        return _LB[mat.name][0], _LB[mat.name][1]
    def _box(mat, M, sx, sy, sz):
        bm, uv = _bmof(mat); hx, hy, hz = sx / 2, sy / 2, sz / 2
        k_ = mat.get('uvs', 1.0)
        vs = [bm.verts.new(M @ Vector((x * hx, y * hy, z * hz))) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]
        u0 = _rnd.random() * 3; v0 = _rnd.random() * 3                       # every board its own piece of the picture
        for idx, (a_, b_) in (((4, 5, 7, 6), (sx, sy)), ((0, 2, 3, 1), (sy, sx)), ((0, 1, 5, 4), (sx, sz)), ((3, 2, 6, 7), (sx, sz)), ((2, 0, 4, 6), (sy, sz)), ((1, 3, 7, 5), (sy, sz))):
            f = bm.faces.new([vs[k] for k in idx])
            for lp, (u, v) in zip(f.loops, ((0, 0), (a_, 0), (a_, b_), (0, b_))): lp[uv].uv = ((u0 + u) * k_, (v0 + v) * k_)
    def _cyl(mat, M, r, z0, z1, n=10):
        bm, uv = _bmof(mat); bot = []; top = []
        k_ = mat.get('uvs', 1.0)
        for k in range(n):
            a_ = 2 * math.pi * k / n; bot.append(bm.verts.new(M @ Vector((r * math.cos(a_), r * math.sin(a_), z0)))); top.append(bm.verts.new(M @ Vector((r * math.cos(a_), r * math.sin(a_), z1))))
        u0 = _rnd.random() * 3
        for k in range(n):
            j = (k + 1) % n; f = bm.faces.new((bot[k], bot[j], top[j], top[k])); c = 2 * math.pi * r / n
            for lp, (u, v) in zip(f.loops, ((k * c, z0), ((k + 1) * c, z0), ((k + 1) * c, z1), (k * c, z1))): lp[uv].uv = ((u0 + u) * k_, v * k_)
        f = bm.faces.new(top)
        for lp in f.loops: lp[uv].uv = (lp.vert.co.x % 1.0, lp.vert.co.y % 1.0)
    _T = lambda x, y, z: _LM.Translation((x, y, z))
    _RX = lambda a_: _LM.Rotation(a_, 4, 'X')
    _RZ = lambda a_: _LM.Rotation(a_, 4, 'Z')

    # ---------------------------------------------------------------- scanned props, each file brought in once, set out as instances
    _PC = {}
    def _prop(name):
        if name in _PC: return _PC[name]
        _PC[name] = None; fp = os.path.join(ASSETS, 'models', name, name + '.gltf')
        if not os.path.exists(fp): print('LIFE prop missing', name, flush=True); return None
        try:
            before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=fp)
            new = [o for o in bpy.data.objects if o not in before]; bpy.context.view_layer.update()
            ws = [o.matrix_world @ Vector(c) for o in new if o.type == 'MESH' for c in o.bound_box]
            if not ws: return None
            mn = Vector((min(p.x for p in ws), min(p.y for p in ws), min(p.z for p in ws))); mx = Vector((max(p.x for p in ws), max(p.y for p in ws), max(p.z for p in ws)))
            c = bpy.data.collections.new('prop_' + name)
            for o in new:
                if o.parent is None:
                    mw = o.matrix_world.copy(); mw.translation = mw.translation - Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z)); o.matrix_world = mw
                for uc in list(o.users_collection): uc.objects.unlink(o)
                c.objects.link(o)
            lib.children.link(c); _PC[name] = (c, mx - mn)
            print('LIFE prop', name, 'size %.2f x %.2f x %.2f m' % tuple(mx - mn), flush=True)
        except Exception:
            _ltb.print_exc()
        return _PC[name]
    _n_put = [0]
    def _put(name, pos, rz=0.0, scale=1.0, rx=0.0, ry=0.0, length=None):
        """one scanned thing at pos (its foot's middle), turned rz about the upright; length: scale it so its longer side is this long, that side along rz"""
        pr = _prop(name)
        if not pr: return None
        c, dims = pr
        if length:
            scale = length / max(dims.x, dims.y, 1e-3)
            if dims.y > dims.x: rz -= math.pi / 2
        e = bpy.data.objects.new('life_' + name, None); e.instance_type = 'COLLECTION'; e.instance_collection = c
        e.location = pos; e.rotation_euler = (rx, ry, rz); e.scale = (scale, scale, scale); scn.collection.objects.link(e); _n_put[0] += 1
        return e

    class _Site:
        def __init__(s, d):
            s.c = Vector((d['x'], d['y'], d['z'])); s.f = Vector((d['fx'], d['fy'], 0.0)); s.n = Vector((-d['fy'], d['fx'], 0.0)); s.hd = math.atan2(d['fy'], d['fx'])
        def P(s, o, al=0.0, dz=0.0, z=None):
            """a place o metres toward the sea (minus: toward the hill) and al metres on along the road, on the ground"""
            p = s.c + s.n * o + s.f * al
            return Vector((p.x, p.y, (_gz(p.x, p.y, s.c.z) if z is None else z) + dz))
        def M(s, o, al=0.0, turn=0.0, z=None, dz=0.0):
            """a frame there: x along the road, y toward the sea, turned `turn` about the upright"""
            p = s.P(o, al, dz, z); R = _LM(((s.f.x, s.n.x, 0, 0), (s.f.y, s.n.y, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
            return _LM.Translation(p) @ R @ _RZ(turn)

    def _hut(M, w, d, hf, hb, wall, front='open', board=None):
        """a hut of posts and boards under a tin roof: w wide (x), d deep (y), its front at -y; hf, hb: the roof's height at front and back"""
        for sx in (-1, 1):
            for sy, h in ((-1, hf), (1, hb)): _box(_PLANK, M @ _T(sx * (w / 2 - 0.05), sy * (d / 2 - 0.05), h / 2 - 0.25), 0.1, 0.1, h + 0.5)
        nb = max(8, int(w / 0.19))
        for k in range(nb):                                                    # the back wall, board by board (no two quite alike)
            x = -w / 2 + (k + 0.5) * w / nb; _box(wall, M @ _T(x, d / 2 - 0.012, hb / 2 - 0.15 + _rnd.uniform(-0.02, 0.02)) @ _RZ(_rnd.uniform(-0.01, 0.01)), w / nb - 0.008, 0.022, hb + 0.25)
        ns = max(6, int(d / 0.19))
        for sx in (-1, 1):
            for k in range(ns):
                y = -d / 2 + (k + 0.5) * d / ns; h = hf + (hb - hf) * (k + 0.5) / ns
                _box(wall, M @ _T(sx * (w / 2 - 0.012), y, h / 2 - 0.15), 0.022, d / ns - 0.008, h + 0.25)
        if front == 'open':
            for k in range(nb): x = -w / 2 + (k + 0.5) * w / nb; _box(wall, M @ _T(x, -d / 2 + 0.012, 0.36), w / nb - 0.008, 0.022, 1.25)
            _box(_PLANK, M @ _T(0, -d / 2 - 0.12, 1.0), w + 0.12, 0.46, 0.04)                                    # the counter
            for z in (1.25, 1.65): _box(_PLANK, M @ _T(0, d / 2 - 0.2, z), w - 0.5, 0.28, 0.03)                 # shelves on the back wall
        else:
            for k in range(nb):
                x = -w / 2 + (k + 0.5) * w / nb
                if abs(x) < 0.55: continue                                                                           # the doorway
                _box(wall, M @ _T(x, -d / 2 + 0.012, hf / 2 - 0.15), w / nb - 0.008, 0.022, hf + 0.25)
            _box(_BLUE, M @ _T(0.18, -d / 2 - 0.05, 1.0) @ _RZ(0.35), 1.02, 0.03, 2.0)                               # its door, standing open a little
        th = -math.atan2(hf - hb, d)
        for k in range(int((w + 0.9) / 0.78) + 1):                               # tin sheets, lapped, each a little askew
            x = -(w + 0.9) / 2 + 0.39 + k * 0.78
            if x > (w + 0.9) / 2: break
            _box(_TIN, M @ _T(x, _rnd.uniform(-0.04, 0.04), (hf + hb) / 2 + 0.07 + (k % 2) * 0.012) @ _RX(th + _rnd.uniform(-0.01, 0.01)), 0.84, d + 1.0, 0.006)
        for sy, h in ((-1, hf), (1, hb)): _box(_PLANK, M @ _T(0, sy * (d / 2 - 0.05), h + 0.02), w + 0.5, 0.07, 0.1)
        for x in (-w / 2 + 0.05, 0.0, w / 2 - 0.05): _box(_PLANK, M @ _T(x, 0, (hf + hb) / 2 + 0.03) @ _RX(th), 0.06, d + 0.6, 0.09)
        if board: _box(board, M @ _T(0, -d / 2 - 0.06, hf - 0.28), min(2.2, w * 0.6), 0.025, 0.42)

    def _clutter(s, o, al, things):
        for name, do, da, rz, kw in things:
            _put(name, s.P(o + do, al + da), s.hd + rz, **kw)

    _sites = {d['k']: _Site(d) for d in S['life']}
    # ---------------------------------------------------------------- the tea stall at the lay-by (the rail stops for 26 m)
    try:
        s = _sites.get('stall')
        if s:
            for ia in range(-13, 13):                                           # the lay-by's gravel, worn in by the cars that stop
                for io in range(0, 6):
                    a0, a1, o0, o1 = ia, ia + 1, 5.0 + io, 6.0 + io
                    bm, uv = _bmof(_GRAV); q = [s.P(o0, a0, 0.035), s.P(o0, a1, 0.035), s.P(o1, a1, 0.035), s.P(o1, a0, 0.035)]
                    f = bm.faces.new([bm.verts.new(p) for p in (q[0], q[1], q[2], q[3])])
                    for lp, (u, v) in zip(f.loops, ((a0, o0), (a1, o0), (a1, o1), (a0, o1))): lp[uv].uv = (u * 0.6, v * 0.6)
            _hut(s.M(12.4, 0.0, math.pi * 0.0, dz=0.0), 4.4, 3.0, 2.45, 2.1, _PLANK, 'open', _BLUE)
            _clutter(s, 12.4, 0.0, [('Barrel_01', -0.6, 3.1, 0.3, {}), ('Barrel_01', 0.3, 3.5, 1.9, {}), ('plastic_crate_01', -1.9, -2.9, 0.2, {}), ('plastic_crate_01', -1.85, -2.95, 0.5, {}),
                                    ('wooden_crate_02', -1.2, -3.3, 0.9, {}), ('propane_tank', -1.75, 1.6, 0.0, {}), ('wooden_bucket_01', -2.1, 0.9, 1.0, {}), ('metal_jerrycan', 0.9, -2.7, 2.2, {}),
                                    ('old_tyre', 1.6, 3.4, 0.4, {}), ('old_tyre', 1.9, -3.2, 2.0, {}), ('trashbag', 1.2, 2.8, 0.7, {})])
            _put('plastic_crate_01', s.P(12.4 - 1.9, -2.9, 0.31), s.hd + 0.9)
            _put('wooden_picnic_table', s.P(9.6, 7.6), s.hd + 0.15); _put('painted_wooden_bench', s.P(9.2, -6.4), s.hd + math.pi + 0.1)
            _put('metal_trash_can', s.P(7.4, 4.0), s.hd + 0.6); _put('water_manhole_cover', s.P(-1.8, 26.0, 0.03), s.hd)
            for da in (-0.55, 0.55): _cyl(_STEEL, s.M(6.7, -11.5 + da), 0.03, -0.4, 2.3, 8)
            _box(_BLUE, s.M(6.7, -11.5, dz=1.85), 1.5, 0.03, 0.8)                                                   # a painted board on two posts, its paint gone pale
            print('LIFE stall built at', round(s.c.x), round(s.c.y), flush=True)
    except Exception:
        _ltb.print_exc()
    # ---------------------------------------------------------------- the shed on the terrace below the road
    try:
        s = _sites.get('shed')
        if s:
            _hut(s.M(16.0, 0.0, 0.0), 5.2, 3.8, 2.7, 2.25, _PLANK, 'door', None)
            _clutter(s, 16.0, 0.0, [('wooden_barrels_01', -3.2, 3.6, 0.4, {}), ('old_tyre', -2.6, -3.4, 0.2, {}), ('old_tyre', -2.75, -3.3, 1.2, {}), ('wooden_crate_02', -2.9, 1.4, 0.3, {}),
                                    ('Barrel_01', 2.6, -3.3, 0.0, {}), ('metal_jerrycan', -2.5, -1.2, 1.0, {}), ('trashbag', 2.3, 3.4, 0.0, {})])
            _put('old_tyre', s.P(16.0 - 2.68, -3.35, 0.2), s.hd + 0.7)
            print('LIFE shed built', flush=True)
    except Exception:
        _ltb.print_exc()
    # ---------------------------------------------------------------- the fishing landing: steps down the bank, a hut on the sand, boats, a pier
    try:
        s = _sites.get('landing')
        if s:
            zt = s.P(7.3).z; ob = 7.3
            for o in range(9, 40):                                              # the foot of the bank: where the ground stops falling fast
                if s.P(o).z - s.P(o + 1.5).z < 0.25 and s.P(o).z < zt - 1.5: ob = float(o); break
            zb = s.P(ob).z; n = max(3, int(math.ceil((zt - zb) / 0.17))); run = (ob - 7.3) / n
            for k in range(n):
                _box(_CONC, s.M(7.3 + (k + 0.5) * run, 0.0, z=zt - (k + 1) * (zt - zb) / n - 0.35), 1.3, run + 0.03, 0.7)
            L = math.hypot(ob - 7.3, zt - zb); sl = math.atan2(zt - zb, ob - 7.3)
            for sx in (-0.72, 0.72): _box(_CONC, s.M(7.3 + (ob - 7.3) / 2, sx, z=(zt + zb) / 2 - 0.22) @ _RX(-sl), 0.14, L + 0.3, 0.8)
            for k in range(0, n + 1, 4):                                         # a pipe handrail on one side
                _cyl(_STEEL, s.M(7.3 + k * run, 0.72, z=zt - k * (zt - zb) / n), 0.02, 0.0, 0.95, 6)
            _box(_STEEL, s.M(7.3 + (ob - 7.3) / 2, 0.72, z=(zt + zb) / 2 + 0.95) @ _RX(-sl), 0.04, L + 0.1, 0.04)
            ow = ob + 60.0
            for o in range(int(ob), 120):                                       # the waterline
                if s.P(o).z < 0.25: ow = float(o); break
            oh = min(ob + 5.0, ow - 12.0)
            _hut(s.M(oh, -1.0, math.pi), 3.6, 2.8, 2.35, 2.0, _BLUE, 'open', None)                                  # the fishermen's hut, open to the sea
            _clutter(s, oh, -1.0, [('plastic_crate_01', 2.4, 2.6, 0.2, {}), ('plastic_crate_01', 2.5, 3.2, 1.1, {}), ('plastic_crate_01', 2.9, 2.7, 2.0, {}), ('Barrel_01', -0.4, 2.7, 0.0, {}),
                                    ('old_tyre', 2.6, -2.6, 0.0, {}), ('wooden_bucket_01', 2.2, 0.6, 0.0, {}), ('metal_jerrycan', 1.9, -1.9, 0.5, {}), ('wooden_crate_02', -0.9, -2.8, 0.4, {})])
            _put('ship_pinnace', s.P(ow - 7.5, -8.0, 0.05), s.hd + math.pi / 2 + 0.22, rx=0.12, length=6.2)           # boats hauled up the sand, bows to the land
            _put('ship_pinnace', s.P(ow - 6.0, -13.5, 0.05), s.hd + math.pi / 2 - 0.15, rx=-0.1, length=5.4)
            # the pier: planks on two beams on pairs of piles, out to where a boat floats
            Lp = 30.0; Mp = s.M(ow - 5.0, 7.0, 0.0, z=0.0); zd = 1.35
            for k in range(int(Lp / 0.158)):
                y = k * 0.158; wide = 1.8 if y < Lp - 3.4 else 4.2
                if _rnd.random() < 0.015: continue                                 # a plank gone here and there
                _box(_DECK, Mp @ _T(_rnd.uniform(-0.025, 0.025), y, zd + _rnd.uniform(-0.004, 0.004)) @ _RZ(_rnd.uniform(-0.012, 0.012)), wide + _rnd.uniform(-0.05, 0.05), 0.146, 0.036)
            for sx in (-0.72, 0.72): _box(_PILE, Mp @ _T(sx, Lp / 2, zd - 0.12), 0.1, Lp, 0.2)
            for k in range(int(Lp / 3.2) + 1):
                y = min(k * 3.2 + 0.2, Lp - 0.2)
                for sx in ((-0.86, 0.86) if y < Lp - 3.4 else (-2.0, -0.86, 0.86, 2.0)):
                    _cyl(_PILE, Mp @ _T(sx + _rnd.uniform(-0.03, 0.03), y, 0) @ _RX(_rnd.uniform(-0.03, 0.03)), 0.085, -3.2, zd + (0.95 if (k % 2 == 1 or y > Lp - 3.4) else 0.1), 9)
                _box(_PILE, Mp @ _T(0, y, zd - 0.3), 1.95 if y < Lp - 3.4 else 4.3, 0.1, 0.14)
            for y, sx in ((9.0, -1.02), (15.5, 1.02), (22.0, -1.02), (27.5, 2.22)):                                      # old tyres hung as fenders
                p = Mp @ Vector((sx, y, zd - 0.35)); _put('old_tyre', p, s.hd, rx=math.pi / 2)
            p = Mp @ Vector((3.9, Lp - 4.5, -0.28)); _put('ship_pinnace', p, s.hd + math.pi / 2, rx=0.03, length=6.0)     # a boat lying at the pier's head
            p = Mp @ Vector((-22.0, Lp + 34.0, -0.35)); _put('ocean_buoy', p, 0.7, rx=0.06)
            _put('plastic_crate_01', Mp @ Vector((0.4, Lp - 1.4, zd + 0.02)), s.hd + 0.3); _put('wooden_bucket_01', Mp @ Vector((-0.5, Lp - 2.2, zd + 0.02)), s.hd)
            _put('water_manhole_cover', s.P(-1.8, 31.0, 0.03), s.hd)
            print('LIFE landing built: bank foot at %.0f m (%.1f m down), waterline at %.0f m, %d steps' % (ob, zt - zb, ow, n), flush=True)
    except Exception:
        _ltb.print_exc()
    # ---------------------------------------------------------------- concrete barriers where the rail was hit, a bench where the view is
    try:
        s = _sites.get('barriers')
        if s:
            pr = _prop('concrete_road_barrier'); step = (max(pr[1].x, pr[1].y) + 0.04) if pr else 2.0
            for k in range(-2, 3): _put('concrete_road_barrier', s.P(5.55 + _rnd.uniform(-0.05, 0.05), k * step), s.hd + _rnd.uniform(-0.03, 0.03), length=step - 0.04)
            _put('old_tyre', s.P(6.5, -3.0), s.hd + 0.4); _put('old_tyre', s.P(6.7, -2.2), s.hd + 1.4)
            print('LIFE barriers built', flush=True)
        s = _sites.get('viewpoint')
        if s:
            _put('painted_wooden_bench', s.P(7.3, 0.0), s.hd + math.pi); _put('metal_trash_can', s.P(7.0, 2.1), s.hd); _put('trashbag', s.P(7.15, 2.7), s.hd + 1.0)
            print('LIFE viewpoint built', flush=True)
    except Exception:
        _ltb.print_exc()
    # ---------------------------------------------------------------- a steel cabinet on every third power pole
    try:
        for k, p in enumerate(S.get('poles', [])):
            if k % 3 == 0: _put('utility_box_01', Vector((p[0] - math.sin(p[3]) * 0.42, p[1] + math.cos(p[3]) * 0.42, _gz(p[0], p[1], p[2]))), p[3] + math.pi / 2)
    except Exception:
        _ltb.print_exc()
    try:
        for nm, (b, uvl, mat) in _LB.items():
            _lb.ops.recalc_face_normals(b, faces=b.faces[:])
            me = bpy.data.meshes.new(nm); b.to_mesh(me); b.free(); me.materials.append(mat)
            scn.collection.objects.link(bpy.data.objects.new(nm, me))
        print('LIFE', len(_LB), 'built meshes,', _n_put[0], 'scanned things set out', flush=True)
    except Exception:
        _ltb.print_exc()
mark('life')
