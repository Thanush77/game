# SALTLINE bake part: runs inside bake.py's namespace. Owner: what people have built and left along a coast road (23 December).
# A road like this is never empty of people's things: a tea stall at a lay-by where the rail stops, a tin-roofed shed, a fishing
# landing below the road (steps down the bank, a hut, boats hauled up the sand, a plank pier, floats), barriers where the rail
# was hit, a bench where the view is, boxes on the power poles, manholes, tyres, crates, drums.
# The places come from export_section.mjs (S['life']: the road's middle at a metre and the way the road runs there); scanned
# props are Poly Haven's (fetch_assets.py PROPS); huts, steps and the pier are built here from boxes with scanned wood, tin and
# concrete on them. They go into the playable level too (LIFE_AREA=0 leaves them out of it): there the scanned things are thinned to
# about 1200 triangles each and set out as plain copies, paints are plain colours, and nothing is coloured by a node an export cannot carry.
if DAY and (not AREA_RUN or os.environ.get('LIFE_AREA', '1') == '1') and S.get('life'):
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
    def _tmat(name, tex, scale=0.5, tint=None, flat=(0.3, 0.26, 0.22), rough=0.8, metal=0.0, sat=None):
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
                if sat is not None and not AREA_RUN:
                    hs = nt.nodes.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value = sat; nt.links.new(col, hs.inputs['Color']); col = hs.outputs['Color']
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
    _GRAV = _tmat('gravel', 'gravel_road', 0.6, tint=((0.5, 0.52, 0.56) if AREA_RUN else (0.62, 0.62, 0.62)), flat=(0.3, 0.29, 0.27), rough=0.95, sat=0.35)      # (as scanned it lay there orange)
    _PEEL = _tmat('peel', 'wood_peeling_paint_weathered', 0.6, flat=(0.5, 0.5, 0.46))
    _PAINTED = _tmat('painted', 'distressed_painted_planks', 0.6, flat=(0.45, 0.5, 0.5))
    _GREEN = _tmat('green', 'green_rough_planks', 0.6, flat=(0.2, 0.36, 0.25))
    def _paint(name, rgb, rough=0.5, dirt=0.3):
        m = bpy.data.materials.get('life_' + name)
        if m: return m
        m = bpy.data.materials.new('life_' + name); m.use_nodes = True; nt = m.node_tree; pb = nt.nodes['Principled BSDF']; pb.inputs['Roughness'].default_value = rough
        if AREA_RUN: pb.inputs['Base Color'].default_value = (rgb[0] * (1 - dirt / 2), rgb[1] * (1 - dirt / 2), rgb[2] * (1 - dirt / 2), 1); return m
        try:
            # paint that has been out in the sun and the salt: patches a little darker and duller
            tc = nt.nodes.new('ShaderNodeTexCoord'); nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 5.0; nz.inputs['Detail'].default_value = 6.0
            nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
            mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs[1].default_value = 0.35; mr.inputs[2].default_value = 0.7; mr.inputs[3].default_value = 1.0 - dirt; mr.inputs[4].default_value = 1.0
            nt.links.new(nz.outputs['Fac'], mr.inputs[0])
            rg = nt.nodes.new('ShaderNodeRGB'); rg.outputs[0].default_value = (rgb[0], rgb[1], rgb[2], 1)
            vm = nt.nodes.new('ShaderNodeVectorMath'); vm.operation = 'SCALE'; nt.links.new(rg.outputs[0], vm.inputs[0]); nt.links.new(mr.outputs[0], vm.inputs['Scale'])
            nt.links.new(vm.outputs[0], pb.inputs['Base Color'])
        except Exception:
            _ltb.print_exc(); pb.inputs['Base Color'].default_value = (rgb[0], rgb[1], rgb[2], 1)
        return m
    _HULLS = [(_paint('hull_white', (0.72, 0.72, 0.68)), _paint('band_blue', (0.04, 0.17, 0.42))), (_paint('hull_blue', (0.07, 0.3, 0.5)), _paint('band_white', (0.75, 0.75, 0.7))),
              (_paint('hull_white', (0.72, 0.72, 0.68)), _paint('band_red', (0.5, 0.05, 0.04))), (_paint('hull_green', (0.06, 0.32, 0.2)), _paint('band_yellow', (0.72, 0.52, 0.06))),
              (_paint('hull_turq', (0.05, 0.42, 0.42)), _paint('band_white', (0.75, 0.75, 0.7))), (_paint('hull_red', (0.5, 0.07, 0.05)), _paint('band_white', (0.75, 0.75, 0.7)))]
    _DARK = _paint('motor', (0.03, 0.03, 0.035), 0.4, 0.1)
    _CLOTH_R = _paint('cloth_red', (0.5, 0.07, 0.05), 0.9, 0.35); _CLOTH_B = _paint('cloth_blue', (0.08, 0.22, 0.5), 0.9, 0.35)
    _COCO = _paint('coconut', (0.25, 0.36, 0.08), 0.6, 0.4); _HUSK = _paint('husk', (0.3, 0.2, 0.1), 0.9, 0.4)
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

    def _quad(mat, pts, uvs=None):
        bm, uv = _bmof(mat); f = bm.faces.new([bm.verts.new(p) for p in pts])
        for k, lp in enumerate(f.loops): lp[uv].uv = uvs[k] if uvs else (pts[k].x * 0.5, pts[k].y * 0.5)
    def _boat(M, L=6.4, B=1.65, cols=None, motor=True, canopy=False):
        """an open fishing boat: stern at -x, bow at +x, its keel on z = 0"""
        hull, band = cols or _HULLS[0]; N = 14; secs = []
        for k in range(N + 1):
            t = k / N
            b = (B / 2) * (0.8 + 0.2 * math.sin(math.pi * min(1.0, t / 0.5) / 2)) if t < 0.5 else (B / 2) * max(0.0, math.cos((t - 0.5) / 0.5 * math.pi / 2)) ** 0.7
            zk = 0.5 * max(0.0, (t - 0.7) / 0.3) ** 2; hs = 0.6 + 0.36 * t ** 2.2 + 0.05 * (1 - t) ** 2; x = (t - 0.5) * L
            secs.append([(x, 0.0, zk), (x, 0.55 * b, zk + 0.1 * (hs - zk)), (x, 0.9 * b, zk + 0.5 * (hs - zk)), (x, b, hs - 0.13), (x, b * 1.03, hs)])
        for sg in (1, -1):
            for k in range(N):
                for j in range(4):
                    q = [secs[k][j], secs[k + 1][j], secs[k + 1][j + 1], secs[k][j + 1]]
                    q = [M @ Vector((c[0], c[1] * sg, c[2])) for c in (q if sg == 1 else q[::-1])]
                    _quad(band if j == 3 else hull, q, [(0, 0), (0.4, 0), (0.4, 0.2), (0, 0.2)])
        tr = secs[0]; _quad(hull, [M @ Vector(c) for c in tr] + [M @ Vector((c[0], -c[1], c[2])) for c in tr[:0:-1]], [(0.1 * k, 0.1) for k in range(9)])
        for t, wd in ((0.22, 0.24), (0.45, 0.24), (0.68, 0.22)):                # thwarts, floor boards
            k = int(t * N); _box(_PLANK, M @ _T((t - 0.5) * L, 0, secs[k][4][2] - 0.22), wd, 2 * secs[k][4][1] * 0.93, 0.035)
        _box(_PLANK, M @ _T(-0.08 * L, 0, 0.16), L * 0.55, B * 0.45, 0.025)
        if motor:
            _box(_DARK, M @ _T(-L / 2 - 0.12, 0, 0.92), 0.3, 0.26, 0.42); _box(_DARK, M @ _T(-L / 2 - 0.1, 0, 0.42), 0.09, 0.07, 0.75)
        if canopy:
            for x in (-0.28 * L, 0.05 * L):
                for y in (-B * 0.38, B * 0.38): _cyl(_STEEL, M @ _T(x, y, 0), 0.018, 0.55, 1.95, 6)
            _box(_CLOTH_B, M @ _T(-0.115 * L, 0, 1.97), 0.4 * L, B * 0.9, 0.012)
    # (23 December, afternoon) enlarged, the huts looked like models: flat roofs, razor edges, bare walls. What follows is what a
    # real one shows from a car: wavy tin with lifted corners, shutters, braces, pipes, posters, things on hooks. Frames only.
    FINE = not AREA_RUN
    def _tin(M, w, d, lift=0.02):
        """one sheet of corrugated tin, its waves real (8 cm apart, 1 cm deep), running down the slope (y); a corner may curl up"""
        if not FINE: _box(_TIN, M, w, d, 0.006); return
        k_ = _TIN.get('uvs', 1.0); nx = max(12, int(w / 0.08) * 6); ny = 5; u0 = _rnd.random() * 3; v0 = _rnd.random() * 3; c = _rnd.choice((-1, 1)); G = {}
        for i in range(nx + 1):
            for j in range(ny + 1):
                x = (i / nx - 0.5) * w; y = (j / ny - 0.5) * d; e = max(0.0, abs(y) / (d / 2) - 0.6) / 0.4
                G[i, j] = M @ Vector((x, y, 0.01 * math.sin(2 * math.pi * x / 0.08) + lift * e * e * (0.5 + 0.5 * c * x / (w / 2)) - 0.008 * math.cos(math.pi * y / d)))
        for i in range(nx):
            for j in range(ny):
                q = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)); _quad(_TIN, [G[t] for t in q], [((u0 + (t[0] / nx) * w) * k_, (v0 + (t[1] / ny) * d) * k_) for t in q])
    def _bar(mat, a_, b_, t=0.05):
        """a straight bar from a_ to b_ (world places)"""
        d_ = b_ - a_
        if d_.length < 1e-3: return
        _box(mat, _LM.Translation((a_ + b_) / 2) @ d_.to_track_quat('X', 'Z').to_matrix().to_4x4(), d_.length, t, t)
    def _wire(a_, b_, sag=0.25, r=0.008, n=12):
        """a cable hanging between two places"""
        prev = None
        for k in range(n + 1):
            t = k / n; q = a_.lerp(b_, t) - Vector((0, 0, sag * 4 * t * (1 - t)))
            if prev is not None: _bar(_DARK, prev, q, r * 2)
            prev = q
    def _shutter(M, w, h, mat, open_=0.0):
        """a boarded shutter with two battens, hung at its left edge"""
        Mh = M @ _T(-w / 2, 0, 0) @ _RZ(-open_) @ _T(w / 2, 0, 0); n = max(3, int(w / 0.12))
        for k in range(n): _box(mat, Mh @ _T(-w / 2 + (k + 0.5) * w / n, 0, _rnd.uniform(-0.006, 0.006)), w / n - 0.006, 0.02, h)
        for z in (-h * 0.32, h * 0.32): _box(mat, Mh @ _T(0, -0.02, z), w * 0.94, 0.02, 0.07)
    def _ring(mat, mat2, M, R=0.36, r=0.065):
        """a lifebuoy: a ring in four coloured quarters, its hole along y"""
        N, K = 32, 10
        for i in range(N):
            for j in range(K):
                def pt(i_, j_):
                    a = 2 * math.pi * i_ / N; b = 2 * math.pi * j_ / K; q = R + r * math.cos(b); return M @ Vector((q * math.cos(a), r * math.sin(b), q * math.sin(a)))
                _quad(mat if (i // 4) % 2 else mat2, [pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)], [(0, 0), (0.1, 0), (0.1, 0.1), (0, 0.1)])
    def _hang(M, w, y, z):
        """things a stall hangs from its front beam: strings of packets, bananas, a bulb"""
        cols = [_paint('pk_red', (0.6, 0.06, 0.05), 0.35, 0.1), _paint('pk_yel', (0.8, 0.55, 0.05), 0.35, 0.1), _paint('pk_grn', (0.08, 0.4, 0.12), 0.35, 0.1), _paint('pk_blu', (0.05, 0.18, 0.55), 0.35, 0.1), _paint('pk_org', (0.8, 0.28, 0.04), 0.35, 0.1)]
        x = -w / 2 + 0.25
        while x < w / 2 - 0.2:
            c = _rnd.choice(cols); n = _rnd.randint(4, 8)
            for k in range(n): _box(c, M @ _T(x + _rnd.uniform(-0.008, 0.008), y, z - 0.09 - k * 0.12) @ _RZ(_rnd.uniform(-0.5, 0.5)) @ _RX(_rnd.uniform(-0.1, 0.1)), 0.1, 0.018, 0.105)
            x += _rnd.uniform(0.13, 0.3)
        ban = _paint('banana', (0.72, 0.55, 0.06), 0.5, 0.35)
        for bx in (-w * 0.12, w * 0.3):
            for k in range(26):
                a_ = k * 2.4; zz = z - 0.12 - 0.012 * k; Mb = M @ _T(bx + 0.07 * math.cos(a_), y - 0.12 + 0.07 * math.sin(a_), zz) @ _RZ(a_) @ _LM.Rotation(0.9, 4, 'Y'); _cyl(ban, Mb, 0.017, -0.07, 0.07, 6)
    def _heap(mat, c, r, h):
        """a tipped heap of gravel or sand"""
        rings = 6; seg = 16; P_ = {}
        for i in range(rings + 1):
            for j in range(seg):
                rho = r * i / rings * (1 + 0.12 * math.sin(j * 2.3 + i)); a_ = 2 * math.pi * j / seg
                P_[i, j] = Vector((c.x + rho * math.cos(a_), c.y + rho * math.sin(a_), c.z - 0.05 + h * max(0.0, 1 - (i / rings) ** 1.25) * (1 + 0.06 * math.sin(j * 1.7 + i * 2.1))))
        for i in range(rings):
            for j in range(seg):
                j2 = (j + 1) % seg; _quad(mat, [P_[i, j], P_[i + 1, j], P_[i + 1, j2], P_[i, j2]])
    def _pipe(mat, M, r=0.46, th=0.07, L=2.0, n=18):
        """a length of concrete drain pipe lying on its side, its bore along x"""
        for k in range(n):
            a0 = 2 * math.pi * k / n; a1 = 2 * math.pi * (k + 1) / n
            def pt(x, rad, a_): return M @ Vector((x, rad * math.cos(a_), r + rad * math.sin(a_)))
            _quad(mat, [pt(-L / 2, r, a0), pt(L / 2, r, a0), pt(L / 2, r, a1), pt(-L / 2, r, a1)], [(0, a0 * r), (L, a0 * r), (L, a1 * r), (0, a1 * r)])
            _quad(mat, [pt(-L / 2, r - th, a1), pt(L / 2, r - th, a1), pt(L / 2, r - th, a0), pt(-L / 2, r - th, a0)], [(0, a1 * r), (L, a1 * r), (L, a0 * r), (0, a0 * r)])
            for x, o_ in ((-L / 2, 0), (L / 2, 1)):
                q = [pt(x, r - th, a0), pt(x, r, a0), pt(x, r, a1), pt(x, r - th, a1)]; _quad(mat, q if o_ else q[::-1], [(0, 0), (th, 0), (th, 0.1), (0, 0.1)])
    def _fence(s, o, al0, al1, lean=0.05):
        """a fence of split posts and two rails along the top of the bank"""
        n = max(2, int(abs(al1 - al0) / 2.2)); prev = None
        for k in range(n + 1):
            al = al0 + (al1 - al0) * k / n; p = s.P(o + _rnd.uniform(-0.06, 0.06), al)
            Mq = s.M(o, al) @ _RX(_rnd.uniform(-lean, lean)) @ _LM.Rotation(_rnd.uniform(-lean, lean), 4, 'Y')
            _box(_PLANK, Mq @ _T(0, 0, 0.35), 0.09, 0.1, 1.5)
            if prev is not None and _rnd.random() > 0.08:
                for hz in (0.45, 0.9):
                    a_ = prev + Vector((0, 0, hz)); b_ = p + Vector((0, 0, hz)); d_ = b_ - a_; Lr = d_.length
                    Mr = _LM.Translation((a_ + b_) / 2) @ _RZ(math.atan2(d_.y, d_.x)) @ _LM.Rotation(-math.asin(max(-1, min(1, d_.z / max(Lr, 1e-3)))), 4, 'Y')
                    _box(_PLANK, Mr @ _T(0, 0.06, _rnd.uniform(-0.02, 0.02)), Lr + 0.12, 0.03, 0.1)
            prev = p
    def _awning(mat, M, w, d, z0, z1, sag=0.12, poles=True):
        """a cloth stretched from the roof's edge (z0, at y = 0) out to two poles (z1, at y = -d), hanging a little"""
        nx, ny = 8, 4; G = {}
        for i in range(nx + 1):
            for j in range(ny + 1):
                u = i / nx; v = j / ny; G[i, j] = M @ Vector(((u - 0.5) * w, -v * d, z0 + (z1 - z0) * v - sag * math.sin(math.pi * v) * (0.5 + 0.5 * math.sin(math.pi * u))))
        for i in range(nx):
            for j in range(ny): _quad(mat, [G[i, j], G[i, j + 1], G[i + 1, j + 1], G[i + 1, j]])
        if poles:
            for sx in (-w / 2, w / 2): _cyl(_STEEL, M @ _T(sx, -d, 0), 0.02, -0.3, z1, 6)
    def _coconuts(c, n, r=0.55):
        bm, uv = _bmof(_COCO)
        for k in range(n):
            a_ = _rnd.uniform(0, 6.283); q = r * _rnd.random() ** 0.6; lvl = 0 if k < n * 0.6 else 1
            Mc = _LM.Translation((c.x + q * math.cos(a_) * (1 - 0.5 * lvl), c.y + q * math.sin(a_) * (1 - 0.5 * lvl), c.z + 0.11 + 0.19 * lvl)) @ _LM.Rotation(_rnd.uniform(0, 3), 4, 'X') @ _LM.Scale(1.25, 4, (0, 0, 1))
            _lb.ops.create_icosphere(bm, subdivisions=2, radius=0.115, matrix=Mc)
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
            nt_ = sum(len(o.data.polygons) for o in new if o.type == 'MESH')
            if AREA_RUN:
                for o in new:
                    if o.type == 'MESH' and len(o.data.polygons) > 300 and nt_ > 1200:
                        dm = o.modifiers.new('thin', 'DECIMATE'); dm.ratio = max(0.02, 1200.0 / nt_)
            lib.children.link(c); _PC[name] = (c, mx - mn)
            print('LIFE prop', name, 'size %.2f x %.2f x %.2f m,' % tuple(mx - mn), nt_, 'faces', flush=True)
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
        if AREA_RUN:
            # (the level's export takes plain objects: one copy of each of the thing's meshes, the mesh itself shared)
            from mathutils import Euler as _LE
            Mw = _LM.Translation(pos) @ _LE((rx, ry, rz)).to_matrix().to_4x4() @ _LM.Scale(scale, 4)
            for o in c.all_objects:
                if o.type != 'MESH': continue
                q = o.copy(); q.parent = None; q.name = 'life_' + name; q.matrix_world = Mw @ o.matrix_world; scn.collection.objects.link(q)
            _n_put[0] += 1; return None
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

    def _hut(M, w, d, hf, hb, wall, front='open', board=None, trim=None):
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
            _tin(M @ _T(x, _rnd.uniform(-0.04, 0.04), (hf + hb) / 2 + 0.07 + (k % 2) * 0.014) @ _RX(th + _rnd.uniform(-0.012, 0.012)), 0.84, d + 1.0, _rnd.uniform(0.0, 0.07))
        for sy, h in ((-1, hf), (1, hb)): _box(_PLANK, M @ _T(0, sy * (d / 2 - 0.05), h + 0.02), w + 0.5, 0.07, 0.1)
        for x in (-w / 2 + 0.05, 0.0, w / 2 - 0.05): _box(_PLANK, M @ _T(x, 0, (hf + hb) / 2 + 0.03) @ _RX(th), 0.06, d + 0.6, 0.09)
        if board: _box(board, M @ _T(0, -d / 2 - 0.06, hf - 0.28), min(2.2, w * 0.6), 0.025, 0.42)
        if FINE:
            try:
                for sx in (-1, 1):                                                        # corner boards, a window with its shutter on each side wall, cross battens
                    for sy in (-1, 1): _box(_PLANK, M @ _T(sx * (w / 2 + 0.012), sy * (d / 2 - 0.05), (hf if sy < 0 else hb) / 2 - 0.05), 0.02, 0.12, (hf if sy < 0 else hb))
                    Mw = M @ _T(sx * (w / 2 + 0.03), 0.1, 1.35) @ _RZ(sx * math.pi / 2)
                    _box(_DARK, Mw @ _T(0, 0.012, 0), 0.72, 0.01, 0.62)
                    for z in (-0.35, 0.35): _box(_PLANK, Mw @ _T(0, -0.005, z), 0.86, 0.04, 0.07)
                    for x in (-0.4, 0.4): _box(_PLANK, Mw @ _T(x, -0.005, 0), 0.07, 0.04, 0.7)
                    _shutter(Mw @ _T(0, -0.035, 0), 0.74, 0.64, wall if wall is not _PLANK else _BLUE, _rnd.uniform(0.3, 1.9))
                for z in (0.35, hb - 0.35): _box(_PLANK, M @ _T(0, d / 2 + 0.012, z), w - 0.1, 0.022, 0.1)
                for k in range(3):                                                        # stones and a tyre keep the tin down in the wind
                    y = _rnd.uniform(-0.3, 0.3) * d; x = _rnd.uniform(-0.4, 0.4) * w; bm_, _u = _bmof(_CONC)
                    _lb.ops.create_icosphere(bm_, subdivisions=2, radius=0.13, matrix=M @ _T(x, y, (hf + hb) / 2 + 0.14 + (hb - hf) * y / d) @ _RZ(_rnd.uniform(0, 3)) @ _LM.Scale(1.5, 4, (1, 0, 0)))
                if front == 'open': _hang(M, w - 0.3, -d / 2 + 0.02, hf - 0.02)
                for x in (-w * 0.3, w * 0.25): _box(_paint('jar', (0.55, 0.42, 0.25), 0.15, 0.2), M @ _T(x, d / 2 - 0.2, 1.38), 0.16, 0.14, 0.22)
            except Exception:
                _ltb.print_exc()

    def _clutter(s, o, al, things):
        for name, do, da, rz, kw in things:
            _put(name, s.P(o + do, al + da), s.hd + rz, **kw)

    _sites = {d['k']: _Site(d) for d in S['life']}
    def _tyre_flat(pos, rz=0.0): return _put('old_tyre', pos + Vector((0, 0, 0.08)), rz, rx=math.pi / 2)
    # ---------------------------------------------------------------- the tea stall at the lay-by (the rail stops for 26 m)
    try:
        s = _sites.get('stall'); _rnd.seed('stall')
        if s:
            for ia in range(-13, 13):                                           # the lay-by's gravel, worn in by the cars that stop
                for io in range(0, 6):
                    a0, a1, o0, o1 = ia, ia + 1, 5.0 + io, 6.0 + io
                    _quad(_GRAV, [s.P(o0, a0, 0.035), s.P(o0, a1, 0.035), s.P(o1, a1, 0.035), s.P(o1, a0, 0.035)], [(a0 * 0.6, o0 * 0.6), (a1 * 0.6, o0 * 0.6), (a1 * 0.6, o1 * 0.6), (a0 * 0.6, o1 * 0.6)])
            Mh = s.M(12.6, 0.0)
            _hut(Mh, 4.6, 3.0, 2.15, 2.75, _PAINTED, 'open', _BLUE)                                                # its tin roof falls toward the road
            _awning(_CLOTH_R, Mh @ _T(0, -1.75, 0), 4.2, 2.1, 2.12, 1.95)                                           # a faded red cloth out over the counter
            _clutter(s, 12.6, 0.0, [('Barrel_01', -0.6, 3.2, 0.3, {}), ('Barrel_01', 0.3, 3.6, 1.9, {}), ('plastic_crate_01', -2.6, -2.9, 0.2, {}), ('plastic_crate_01', -2.55, -3.4, 0.5, {}),
                                    ('wooden_crate_02', -2.2, -3.9, 0.9, {}), ('propane_tank', -1.2, 2.6, 0.0, {}), ('wooden_bucket_01', -2.9, 2.6, 1.0, {}), ('metal_jerrycan', 0.9, -2.9, 2.2, {}),
                                    ('trashbag', 1.2, 3.0, 0.7, {})])
            _put('plastic_crate_01', s.P(12.6 - 2.6, -2.9, 0.27), s.hd + 0.9); _tyre_flat(s.P(14.0, 3.6), 0.4); _tyre_flat(s.P(14.0, 3.6, 0.17), 1.3); _tyre_flat(s.P(14.4, -3.4), 2.0)
            Mt = s.M(9.6, -3.2); _box(_PLANK, Mt @ _T(0, 0, 0.74), 1.5, 0.8, 0.04)                                  # green coconuts for sale on a board table, more on the ground
            for sx in (-0.65, 0.65):
                for sy in (-0.32, 0.32): _box(_PLANK, Mt @ _T(sx, sy, 0.36), 0.06, 0.06, 0.74)
            _coconuts(Mt @ Vector((0, 0, 0.76)), 16, 0.45); _coconuts(s.P(9.9, -4.7), 22, 0.7); _coconuts(s.P(11.0, 3.4), 9, 0.4)
            _put('wooden_picnic_table', s.P(9.4, 8.2), s.hd + 0.15); _put('painted_wooden_bench', s.P(8.6, -8.4), s.hd + math.pi + 0.1)
            _put('metal_trash_can', s.P(7.6, 11.4), s.hd + math.pi / 2 + 0.1); _put('water_manhole_cover', s.P(-1.8, 26.0, 0.03), s.hd)
            for da in (-0.55, 0.55): _cyl(_STEEL, s.M(6.7, -11.9 + da), 0.03, -0.4, 2.5, 8)
            _box(_BLUE, s.M(6.7, -11.9, dz=2.0), 1.5, 0.03, 0.85)                                                   # a painted board on two posts, its paint gone pale
            _boat(s.M(17.5, -6.0, 0.5, dz=0.03) @ _RX(0.16), 6.2, 1.6, _HULLS[1], motor=False)                        # boats kept up here by the road, out of the sea's reach
            _boat(s.M(19.0, 2.5, -0.3, dz=0.03) @ _RX(-0.14), 5.6, 1.5, _HULLS[3], motor=False)
            _fence(s, 21.5, -14.0, 14.0)
            print('LIFE stall built at', round(s.c.x), round(s.c.y), flush=True)
    except Exception:
        _ltb.print_exc()
    # ---------------------------------------------------------------- the shed on the terrace below the road
    try:
        s = _sites.get('shed'); _rnd.seed('shed')
        if s:
            _hut(s.M(15.5, 0.0, 0.0), 5.4, 3.8, 2.2, 3.0, _PEEL, 'door', None)
            _clutter(s, 15.5, 0.0, [('wooden_barrels_01', -3.4, 4.4, 0.4, {}), ('wooden_crate_02', -3.0, -1.6, 0.3, {}), ('Barrel_01', 2.7, -3.4, 0.0, {}), ('metal_jerrycan', -2.6, -1.2, 1.0, {}), ('trashbag', 2.3, 3.6, 0.0, {})])
            _tyre_flat(s.P(12.6, -3.6), 0.2); _tyre_flat(s.P(12.6, -3.6, 0.17), 1.2); _tyre_flat(s.P(12.5, -3.5, 0.34), 0.7)
            _boat(s.M(11.5, 6.5, 0.2, dz=0.03) @ _RX(0.15), 6.0, 1.6, _HULLS[2], motor=False)
            _fence(s, 20.3, -15.0, 15.0)
            print('LIFE shed built', flush=True)
    except Exception:
        _ltb.print_exc()
    # ---------------------------------------------------------------- the road gang's store on the verge: heaps of gravel and sand, drain pipes, drums
    try:
        s = _sites.get('works'); _rnd.seed('works')
        if s:
            _heap(_GRAV, s.P(8.6, -3.0), 1.9, 1.15); _heap(_tmat('sandheap', 'damp_beach_sand', 0.5, flat=(0.5, 0.45, 0.36), rough=0.95), s.P(8.9, 1.6), 1.6, 0.95)
            for k, (do, dz) in enumerate(((0.0, 0.0), (1.0, 0.0), (0.5, 0.8))): _pipe(_CONC, s.M(8.2 + do, 7.6, 0.04 * k, dz=dz), 0.46, 0.07, 2.2)
            _clutter(s, 8.4, 11.6, [('Barrel_01', 0.0, 0.0, 0.3, {}), ('Barrel_01', 0.65, 0.2, 1.3, {}), ('Barrel_01', 0.3, 0.75, 2.0, {}), ('concrete_road_barrier', 0.4, 3.4, 0.05, {}), ('metal_jerrycan', -0.6, 0.9, 0.4, {})])
            print('LIFE works built', flush=True)
    except Exception:
        _ltb.print_exc()
    # ---------------------------------------------------------------- the fishing landing: steps down the bank, huts on the sand, boats, a pier, boats at anchor
    try:
        s = _sites.get('landing'); _rnd.seed('landing')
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
            _fence(s, 7.5, -34.0, -1.6); _fence(s, 7.5, 1.6, 30.0)                                                   # a fence along the top of the bank, a gap at the steps
            ow = ob + 60.0
            for o in range(int(ob), 120):                                       # the waterline
                if s.P(o).z < 0.25: ow = float(o); break
            oh = max(ob + 3.0, min(ob + 4.0, ow - 12.0))
            for k, (al, wl, cols) in enumerate(((-7.5, _BLUE, None), (-1.0, _PAINTED, None), (6.0, _GREEN, None))):           # three huts in a row at the bank's foot, open to the sea
                _hut(s.M(oh + 0.4 * (k % 2), al, math.pi), 3.6 + 0.5 * (k == 1), 2.8, 2.0, 2.6, wl, 'open' if k != 2 else 'door', None)
            _clutter(s, oh, -1.0, [('plastic_crate_01', 3.4, 2.6, 0.2, {}), ('plastic_crate_01', 3.5, 3.2, 1.1, {}), ('plastic_crate_01', 3.9, 2.7, 2.0, {}), ('Barrel_01', 3.2, -3.4, 0.0, {}),
                                    ('wooden_bucket_01', 3.0, 0.6, 0.0, {}), ('metal_jerrycan', 3.1, -1.9, 0.5, {}), ('wooden_crate_02', 3.3, -5.8, 0.4, {}), ('Barrel_01', 3.6, 6.2, 1.0, {})])
            for k, al in enumerate((-25.0, -20.5, -16.0, -12.0, 16.0, 20.5)):                                           # boats hauled up the sand in a row, bows to the land
                _boat(s.M(ow - 6.5 + _rnd.uniform(-1, 1), al, -math.pi / 2 + _rnd.uniform(-0.2, 0.2), dz=0.02) @ _RX(_rnd.choice((-1, 1)) * _rnd.uniform(0.1, 0.2)), _rnd.uniform(5.6, 7.0), _rnd.uniform(1.5, 1.8), _HULLS[k % len(_HULLS)], motor=(k % 2 == 0))
            # the pier: planks on two beams on pairs of piles, out to where a boat floats
            Lp = 46.0; Mp = s.M(ow - 5.0, 11.0, 0.0, z=0.0); zd = 1.45
            for k in range(int(Lp / 0.158)):
                y = k * 0.158; wide = 2.0 if y < Lp - 4.4 else 5.0
                if _rnd.random() < 0.015: continue                                 # a plank gone here and there
                _box(_DECK, Mp @ _T(_rnd.uniform(-0.025, 0.025), y, zd + _rnd.uniform(-0.004, 0.004)) @ _RZ(_rnd.uniform(-0.012, 0.012)), wide + _rnd.uniform(-0.05, 0.05), 0.146, 0.036)
            for sx in (-0.8, 0.8): _box(_PILE, Mp @ _T(sx, Lp / 2, zd - 0.12), 0.1, Lp, 0.2)
            for k in range(int(Lp / 3.2) + 1):
                y = min(k * 3.2 + 0.2, Lp - 0.2)
                for sx in ((-0.96, 0.96) if y < Lp - 4.4 else (-2.4, -0.96, 0.96, 2.4)):
                    _cyl(_PILE, Mp @ _T(sx + _rnd.uniform(-0.03, 0.03), y, 0) @ _RX(_rnd.uniform(-0.03, 0.03)), 0.095, -3.2, zd + (1.0 if (k % 2 == 1 or y > Lp - 4.4) else 0.1), 9)
                _box(_PILE, Mp @ _T(0, y, zd - 0.3), 2.15 if y < Lp - 4.4 else 5.1, 0.1, 0.14)
            for y, sx in ((12.0, -1.12), (19.5, 1.12), (27.0, -1.12), (34.5, 1.12), (43.5, 2.62)):                     # old tyres hung as fenders
                _put('old_tyre', Mp @ Vector((sx, y, zd - 0.55)), s.hd + math.pi / 2)
            for k, (sx, y, tn) in enumerate(((3.6, Lp - 6.0, 0.05), (-3.7, Lp - 9.0, math.pi - 0.08), (2.2, 24.0, 0.1))):     # boats lying at the pier
                _boat(Mp @ _T(sx, y, -0.22) @ _RZ(math.pi / 2 + tn) @ _RX(0.02), 6.4 + 0.5 * k, 1.7, _HULLS[(k + 2) % len(_HULLS)], canopy=(k == 0))
            for k in range(9):                                                                                         # and a dozen more at anchor off the landing, all swung the same way by the breeze
                bx = _rnd.uniform(-70, 90); by = _rnd.uniform(Lp + 25, Lp + 190)
                _boat(Mp @ _T(bx, by, -0.22) @ _RZ(0.6 + _rnd.uniform(-0.12, 0.12)) @ _RX(_rnd.uniform(-0.03, 0.03)), _rnd.uniform(5.8, 8.5), _rnd.uniform(1.6, 2.1), _HULLS[k % len(_HULLS)], canopy=(k % 3 == 0))
            _put('ocean_buoy', Mp @ Vector((-30.0, Lp + 60.0, -0.35)), 0.7, rx=0.06)
            _put('plastic_crate_01', Mp @ Vector((0.4, Lp - 1.4, zd + 0.02)), s.hd + 0.3); _put('wooden_bucket_01', Mp @ Vector((-0.5, Lp - 2.2, zd + 0.02)), s.hd)
            _put('water_manhole_cover', s.P(-1.8, 31.0, 0.03), s.hd)
            print('LIFE landing built: bank foot at %.0f m (%.1f m down), waterline at %.0f m, %d steps' % (ob, zt - zb, ow, n), flush=True)
    except Exception:
        _ltb.print_exc()
    # ---------------------------------------------------------------- concrete barriers where the rail was hit, a bench where the view is
    try:
        s = _sites.get('barriers'); _rnd.seed('barriers')
        if s:
            pr = _prop('concrete_road_barrier'); step = (max(pr[1].x, pr[1].y) + 0.04) if pr else 2.0
            for k in range(-3, 4): _put('concrete_road_barrier', s.P(5.55 + _rnd.uniform(-0.05, 0.05), k * step), s.hd + _rnd.uniform(-0.03, 0.03), length=step - 0.04)
            _tyre_flat(s.P(6.6, -3.0), 0.4); _tyre_flat(s.P(6.8, -2.2), 1.4)
            print('LIFE barriers built', flush=True)
        s = _sites.get('viewpoint'); _rnd.seed('viewpoint')
        if s:
            _put('painted_wooden_bench', s.P(7.3, 0.0), s.hd + math.pi); _put('metal_trash_can', s.P(7.2, 3.4), s.hd + math.pi / 2); _put('trashbag', s.P(7.4, 4.6), s.hd + 1.0)
            _fence(s, 10.0, -12.0, 12.0)
            print('LIFE viewpoint built', flush=True)
    except Exception:
        _ltb.print_exc()
    # ---------------------------------------------------------------- a bus shelter, a house in the trees, a coast-watch hut on stilts, a water tank
    _WHITEP = _paint('white', (0.76, 0.76, 0.72), 0.6); _REDP = _paint('redp', (0.52, 0.07, 0.05), 0.6); _TANKB = _paint('tank', (0.035, 0.035, 0.04), 0.45, 0.15); _SIGNB = _paint('signblue', (0.05, 0.2, 0.5), 0.5)
    try:
        s = _sites.get('shelter'); _rnd.seed('shelter')
        if s:
            M = s.M(8.7, 0.0)
            _box(_CONC, M @ _T(0, 0.75, 1.1), 3.8, 0.14, 2.4)
            for sx in (-1.83, 1.83): _box(_CONC, M @ _T(sx, 0.0, 1.1), 0.14, 1.5, 2.4)
            _box(_CONC, M @ _T(0, -0.15, 2.36) @ _RX(0.05), 4.4, 2.3, 0.12)
            _box(_CONC, M @ _T(0, 0.45, 0.45), 3.4, 0.45, 0.08)
            for sx in (-1.2, 0.0, 1.2): _box(_CONC, M @ _T(sx, 0.45, 0.2), 0.12, 0.4, 0.42)
            _box(_SIGNB, M @ _T(0, 0.672, 0.55), 3.52, 0.012, 1.1)                                                  # a painted band along the back wall, inside
            _YELP = _paint('shelter_yellow', (0.74, 0.58, 0.18), 0.7, 0.4)
            for sx in (-1.905, 1.905): _box(_YELP, M @ _T(sx, 0.0, 0.5), 0.012, 1.5, 1.2); _box(_WHITEP, M @ _T(sx, 0.0, 1.7), 0.012, 1.5, 1.2)       # outside: yellow below, white above, as road shelters are painted
            _box(_YELP, M @ _T(0, 0.825, 0.5), 3.8, 0.012, 1.2); _box(_WHITEP, M @ _T(0, 0.825, 1.7), 3.8, 0.012, 1.2)
            for ia in range(-9, 9):
                for io in range(0, 3):
                    a0, a1, o0, o1 = ia, ia + 1, 5.0 + io, 6.0 + io
                    _quad(_GRAV, [s.P(o0, a0, 0.035), s.P(o0, a1, 0.035), s.P(o1, a1, 0.035), s.P(o1, a0, 0.035)], [(a0 * 0.6, o0 * 0.6), (a1 * 0.6, o0 * 0.6), (a1 * 0.6, o1 * 0.6), (a0 * 0.6, o1 * 0.6)])
            _cyl(_STEEL, s.M(6.5, 6.4), 0.03, -0.3, 2.7, 8); _box(_SIGNB, s.M(6.5, 6.4, dz=2.4), 0.5, 0.02, 0.5)
            _put('metal_trash_can', s.P(8.4, -4.2), s.hd + math.pi / 2); _put('trashbag', s.P(8.9, -5.2), s.hd)
            if FINE:
                _box(_CONC, M @ _T(0, -1.27, 2.28) @ _RX(0.05), 4.4, 0.1, 0.26)                                    # the roof's lip, a drain pipe, old notices, a seat edge worn by use
                _cyl(_paint('pvc', (0.55, 0.55, 0.52), 0.5, 0.4), M @ _T(-1.97, 0.62, 0), 0.04, 0.0, 2.3, 10)
                for k, (x, z, w_, h_, c_) in enumerate(((-1.2, 1.55, 0.42, 0.6, (0.62, 0.56, 0.42)), (-0.65, 1.62, 0.3, 0.42, (0.5, 0.12, 0.08)), (0.25, 1.58, 0.6, 0.45, (0.55, 0.6, 0.62)), (0.95, 1.5, 0.35, 0.5, (0.7, 0.55, 0.15)), (1.0, 1.72, 0.3, 0.2, (0.2, 0.35, 0.5)))):
                    _box(_paint('bill%d' % k, c_, 0.8, 0.5), M @ _T(x, 0.672, z) @ _LM.Rotation(_rnd.uniform(-0.05, 0.05), 4, 'Y'), w_, 0.006, h_)
                _box(_WHITEP, M @ _T(0, 0.675, 2.05), 1.6, 0.012, 0.28)
            print('LIFE shelter built', flush=True)
    except Exception:
        _ltb.print_exc()
    try:
        s = _sites.get('house'); _rnd.seed('house')
        if s:
            M = s.M(-15.5, 0.0, math.pi)
            _hut(M, 6.6, 4.6, 2.35, 3.3, _PEEL, 'door', None)
            _tin(M @ _T(0, -3.2, 2.2) @ _RX(0.13), 6.9, 2.0, 0.03)                                           # the veranda's tin, on three posts
            for sx in (-3.1, 0.0, 3.1): _box(_PLANK, M @ _T(sx, -4.05, 0.95), 0.09, 0.09, 2.5)
            _box(_PLANK, M @ _T(-1.9, -2.75, 0.25), 1.6, 0.4, 0.05); _box(_CONC, M @ _T(0, -3.3, -0.12), 6.8, 2.2, 0.3)
            Ml = s.M(-10.6, 7.5)                                                                                    # washing on a line beside it
            for da in (-3.0, 3.0): _box(_PLANK, Ml @ _T(da, 0, 0.8), 0.07, 0.07, 2.4)
            _box(_STEEL, Ml @ _T(0, 0, 1.92), 6.0, 0.008, 0.008)
            for k, (mat, wd, ht) in enumerate(((_CLOTH_R, 0.9, 1.0), (_WHITEP, 1.3, 0.9), (_CLOTH_B, 0.7, 0.8), (_WHITEP, 0.6, 0.5), (_CLOTH_R, 0.5, 0.6), (_CLOTH_B, 1.1, 1.1))):
                _box(mat, Ml @ _T(-2.5 + k * 1.0, 0, 1.92 - ht / 2) @ _RX(_rnd.uniform(-0.12, 0.12)), wd * 0.8, 0.006, ht)
            _clutter(s, -11.5, -5.0, [('Barrel_01', 0.0, 0.0, 0.0, {}), ('wooden_bucket_01', 0.6, 0.5, 0.0, {}), ('plastic_crate_01', -0.5, 0.8, 0.4, {}), ('wooden_crate_02', 0.2, -1.2, 0.2, {})])
            _coconuts(s.P(-9.8, -2.0), 12, 0.6)
            print('LIFE house built', flush=True)
    except Exception:
        _ltb.print_exc()
    try:
        s = _sites.get('watch'); _rnd.seed('watch')
        if s:
            M = s.M(9.8, 0.0, math.pi)                                                                              # open to the sea
            for sx in (-1.15, 1.15):
                for sy in (-1.15, 1.15): _cyl(_PILE, M @ _T(sx, sy, 0) @ _RX(sy * 0.03), 0.075, -0.5, 2.3, 8)
            _box(_DECK, M @ _T(0, 0, 2.3), 3.0, 3.0, 0.07)
            _hut(M @ _T(0, 0.25, 2.34), 2.3, 2.0, 1.75, 2.15, _WHITEP, 'open', None)
            _box(_REDP, M @ _T(0, 1.27, 2.34 + 0.45), 2.34, 0.012, 0.5)                                             # a red band round the back
            for sx in (-1.45, 1.45): _box(_PLANK, M @ _T(sx, 0, 3.25), 0.05, 3.0, 0.06)
            _box(_PLANK, M @ _T(0, -1.45, 3.25), 3.0, 0.05, 0.06)
            for sx, sy in ((-1.45, -1.45), (1.45, -1.45), (-1.45, 1.45), (1.45, 1.45)): _box(_PLANK, M @ _T(sx, sy, 2.8), 0.06, 0.06, 0.95)
            for sx in (-0.25, 0.25): _box(_PLANK, M @ _T(sx, 1.95, 1.15) @ _RX(0.3), 0.05, 0.05, 2.5)                # a ladder on the land side
            for k in range(7): _box(_PLANK, M @ _T(0, 2.3 - k * 0.1, 0.25 + k * 0.32), 0.55, 0.035, 0.035)
            _cyl(_WHITEP, s.M(9.8, 3.2), 0.035, -0.4, 7.0, 8)                                                        # a flag on a pole
            Mf = s.M(9.8, 3.2, dz=6.2); _awning(_CLOTH_R, Mf @ _RX(math.pi / 2) @ _T(0.7, 0, 0), 1.3, 0.8, 0.0, 0.0, 0.07, poles=False)
            if FINE:
                L_ = [(-1.15, -1.15), (1.15, -1.15), (1.15, 1.15), (-1.15, 1.15)]
                for k in range(4):                                                                                  # braces between the legs, joists under the deck
                    (x0_, y0_), (x1_, y1_) = L_[k], L_[(k + 1) % 4]
                    _bar(_PILE, M @ Vector((x0_, y0_, 0.35)), M @ Vector((x1_, y1_, 2.1)), 0.06); _bar(_PILE, M @ Vector((x1_, y1_, 0.35)), M @ Vector((x0_, y0_, 2.1)), 0.06)
                for k in range(7): _box(_PLANK, M @ _T(-1.35 + k * 0.45, 0, 2.2), 0.06, 3.0, 0.14)
                for sx in (-1.45, 1.45): _box(_PLANK, M @ _T(sx, 0, 2.8), 0.04, 3.0, 0.05)
                _ring(_REDP, _WHITEP, M @ _T(0.55, 1.34, 3.55)); _ring(_REDP, _WHITEP, M @ _T(-1.52, -0.6, 2.86) @ _RZ(math.pi / 2))
                _cyl(_STEEL, M @ _T(-1.0, 1.2, 4.3), 0.015, 0.0, 1.6, 6)
                for k in range(4): _box(_STEEL, M @ _T(-1.0, 1.2, 5.0 + k * 0.22), 0.7 - 0.12 * k, 0.012, 0.012)
                PLs = S.get('poles', [])
                if PLs:
                    q = min(PLs, key=lambda t: (t[0] - s.c.x) ** 2 + (t[1] - s.c.y) ** 2); _wire(Vector((q[0], q[1], q[2] + 6.8)), M @ Vector((1.1, 1.2, 4.5)), 0.5)
            print('LIFE watch hut built', flush=True)
    except Exception:
        _ltb.print_exc()
    try:
        s = _sites.get('tank'); _rnd.seed('tank')
        if s:
            M = s.M(9.6, 0.0)
            for sx in (-0.8, 0.8):
                for sy in (-0.8, 0.8): _box(_CONC, M @ _T(sx, sy, 1.0), 0.24, 0.24, 2.4)
            _box(_CONC, M @ _T(0, 0, 2.27), 2.3, 2.3, 0.16); _cyl(_TANKB, M, 0.98, 2.36, 4.1, 22); _cyl(_TANKB, M, 0.3, 4.1, 4.2, 12)
            _cyl(_STEEL, M @ _T(1.02, 0, 0), 0.03, -0.2, 3.9, 6)
            Mh = s.M(10.0, 4.6); _box(_CONC, Mh @ _T(0, 0, 0.95), 2.0, 1.8, 2.1); _tin(Mh @ _T(0, 0, 2.06) @ _RX(-0.14), 2.5, 2.3, 0.04); _box(_BLUE, Mh @ _T(0.3, -0.91, 0.95), 0.8, 0.03, 1.9)
            _clutter(s, 9.2, -3.6, [('Barrel_01', 0.0, 0.0, 0.0, {}), ('metal_jerrycan', 0.5, 0.6, 0.0, {})])
            if FINE:
                for k in range(7): _cyl(_TANKB, M, 1.005, 2.5 + k * 0.23, 2.56 + k * 0.23, 28)                          # the tank's ribs, its shoulder, pipes and a tap
                _cyl(_TANKB, M, 0.75, 4.08, 4.16, 24)
                for z in (0.55, 1.55): _box(_CONC, M @ _T(0, -0.8, z), 1.6, 0.14, 0.16); _box(_CONC, M @ _T(-0.8, 0, z), 0.14, 1.6, 0.16)
                _bar(_STEEL, M @ Vector((1.02, 0, 0.3)), M @ Vector((1.02, 2.8, 0.3)), 0.05); _bar(_STEEL, M @ Vector((1.02, 0, 3.9)), M @ Vector((0.4, 0, 4.15)), 0.05)
                for sx in (-0.18, 0.18): _bar(_STEEL, M @ Vector((-1.25, sx, 0.0)), M @ Vector((-1.05, sx, 4.1)), 0.03)
                for k in range(13): _bar(_STEEL, M @ Vector((-1.24 + 0.015 * k, -0.18, 0.3 + 0.3 * k)), M @ Vector((-1.24 + 0.015 * k, 0.18, 0.3 + 0.3 * k)), 0.022)
            print('LIFE tank built', flush=True)
    except Exception:
        _ltb.print_exc()
    # ---------------------------------------------------------------- the beach is in the driver's view now: what lies and stands on a working beach
    try:
        _THATCH = _tmat('thatch', 'thatch_roof_angled', 0.7, flat=(0.42, 0.34, 0.2), rough=0.95)
        _NET = _paint('net', (0.03, 0.12, 0.13), 0.9, 0.5)
        def _shade(M, r=1.7, h=2.3):
            """a palm-thatch sunshade on a post, a bench under it"""
            _cyl(_PILE, M, 0.06, -0.4, h, 8); seg = 12
            for k in range(seg):
                a0 = 2 * math.pi * k / seg; a1 = 2 * math.pi * (k + 1) / seg
                p0 = M @ Vector((r * math.cos(a0), r * math.sin(a0), h - 0.25 + 0.05 * math.sin(k * 2.1))); p1 = M @ Vector((r * math.cos(a1), r * math.sin(a1), h - 0.25 + 0.05 * math.sin((k + 1) * 2.1)))
                _quad(_THATCH, [M @ Vector((0, 0, h + 0.55)), p0, p1], [(0.5, 1.2), (0, 0), (1.0, 0)])
            _box(_PLANK, M @ _T(0.9, 0, 0.42), 0.3, 1.3, 0.04)
            for sy in (-0.55, 0.55): _box(_PLANK, M @ _T(0.9, sy, 0.2), 0.25, 0.05, 0.42)
        def _net(s, o, al, w, l):
            """a net spread on the sand to dry"""
            nx, ny = 6, 10
            for i in range(nx):
                for j in range(ny):
                    q = [s.P(o + (i + di) * w / nx, al + (j + dj) * l / ny, 0.03 + 0.02 * math.sin(i * 1.7 + j)) for di, dj in ((0, 0), (0, 1), (1, 1), (1, 0))]
                    _quad(_NET, q)
            for k in range(7): _put('plastic_crate_01', s.P(o + _rnd.uniform(0, w), al + _rnd.uniform(0, l), 0.02), _rnd.uniform(0, 3), scale=0.5) if k < 2 else None
        def _log(P_, rz, L_=3.2, r_=0.16):
            Mq = _LM.Translation(P_ + Vector((0, 0, r_ * 0.8))) @ _RZ(rz) @ _LM.Rotation(math.pi / 2, 4, 'Y'); _cyl(_PILE, Mq, r_, -L_ / 2, L_ / 2, 9)
        for d in S['life']:
            if d['k'] != 'beach': continue
            _rnd.seed(str(d['m'])); s = _Site(d); zt = s.P(6.5).z; ob = None; ow = None
            for o in range(9, 110):
                z = s.P(o).z
                if ob is None and z < 1.6: ob = float(o)
                if z < 0.3: ow = float(o); break
            if ob is None or ow is None or ow - ob < 7: continue
            mid = (ob + ow) / 2; kind = d.get('i', 0) % 6
            if kind == 0:                                                         # two or three boats pulled up, an oar, a bucket
                for k in range(2 + (d.get('i', 0) // 6)):
                    _boat(s.M(ow - 5.5 + _rnd.uniform(-1, 1), -4 + k * 4.4, -math.pi / 2 + _rnd.uniform(-0.25, 0.25), dz=0.02) @ _RX(_rnd.choice((-1, 1)) * _rnd.uniform(0.1, 0.2)), _rnd.uniform(5.4, 6.8), 1.6, _HULLS[(d.get('i', 0) + k) % len(_HULLS)], motor=False)
                _put('wooden_bucket_01', s.P(ow - 8, 1.0), 0.0); _log(s.P(ob + 2, 6.0), s.hd + 0.4)
            elif kind == 1:                                                       # nets drying, floats and crates
                _net(s, mid - 3, -6.0, 5.0, 9.0); _net(s, mid - 1, 5.0, 4.0, 7.0); _boat(s.M(ow - 5, 15.0, -math.pi / 2 + 0.2, dz=0.02) @ _RX(0.15), 6.0, 1.6, _HULLS[2], motor=True)
            elif kind == 2:                                                       # a row of thatch sunshades
                for k in range(4): _shade(s.M(mid + _rnd.uniform(-1, 1), -9 + k * 6.0, _rnd.uniform(0, 6)))
                _put('metal_trash_can', s.P(ob + 1.5, -13.0), s.hd)
            elif kind == 3:                                                       # the children's football pitch: two goals of driftwood poles
                for da in (-11.0, 11.0):
                    Mg = s.M(mid, da); _box(_WHITEP, Mg @ _T(0, -1.8, 0.95), 0.08, 0.08, 2.3); _box(_WHITEP, Mg @ _T(0, 1.8, 0.95), 0.08, 0.08, 2.3); _box(_WHITEP, Mg @ _T(0, 0, 2.08), 0.08, 3.7, 0.08)
            elif kind == 4:                                                       # a fire ring, logs to sit on, a boat
                _put('stone_fire_pit', s.P(mid, 0.0), 0.0); _log(s.P(mid + 1.6, 0.4), s.hd + 1.4, 2.6); _log(s.P(mid - 0.3, 1.9), s.hd + 0.2, 2.9); _log(s.P(mid - 1.2, -1.7), s.hd - 0.7, 2.4)
                _boat(s.M(ow - 5, -9.0, -math.pi / 2 - 0.3, dz=0.02) @ _RX(-0.17), 6.4, 1.7, _HULLS[4], motor=True)
            else:                                                                 # one shade, one boat, a net
                _shade(s.M(mid, -5.0)); _boat(s.M(ow - 5.5, 4.0, -math.pi / 2 + 0.1, dz=0.02) @ _RX(0.14), 5.8, 1.6, _HULLS[5], motor=False); _net(s, mid - 2, 9.0, 4.0, 6.0)
        print('LIFE beach built:', sum(1 for d in S['life'] if d['k'] == 'beach'), 'places', flush=True)
    except Exception:
        _ltb.print_exc()
    # ---------------------------------------------------------------- birds sitting on the power line, a few to a span
    try:
        PL = S.get('poles', []); bmw, uvw = _bmof(_DARK); nb = 0
        for k in range(len(PL) - 1):
            a_, b_ = PL[k], PL[k + 1]
            if math.hypot(b_[0] - a_[0], b_[1] - a_[1]) > 70 or (int(a_[0] * 7 + a_[1] * 3) % 3) == 0: continue
            off = (-0.75, 0.0, 0.75)[int(abs(a_[0])) % 3]; t0 = 0.25 + (int(abs(a_[1])) % 5) * 0.08
            for j in range(2 + int(abs(a_[0] * 3)) % 5):
                t = t0 + j * 0.022 + (0.03 if j % 3 == 2 else 0)
                ax = a_[0] - math.sin(a_[3]) * off; ay = a_[1] + math.cos(a_[3]) * off; bx = b_[0] - math.sin(b_[3]) * off; by_ = b_[1] + math.cos(b_[3]) * off
                P_ = Vector((ax + (bx - ax) * t, ay + (by_ - ay) * t, (a_[2] + (b_[2] - a_[2]) * t) + 9.15 - 0.9 * 4 * t * (1 - t)))
                Mb = _LM.Translation(P_ + Vector((0, 0, 0.075))) @ _RZ(a_[3] + math.pi / 2 + (0.3 if j % 2 else -0.2))
                _lb.ops.create_icosphere(bmw, subdivisions=1, radius=0.075, matrix=Mb @ _LM.Rotation(-0.5, 4, 'Y') @ _LM.Scale(1.9, 4, (1, 0, 0)))
                _lb.ops.create_icosphere(bmw, subdivisions=1, radius=0.04, matrix=Mb @ _T(0.1, 0, 0.1)); nb += 1
        print('LIFE birds on the wires:', nb, flush=True)
    except Exception:
        _ltb.print_exc()
    # ---------------------------------------------------------------- where the rail stops its end is turned down into the ground
    try:
        for d in S['life']:
            if d['k'] != 'railend': continue
            _rnd.seed(str(d['m'])); s = _Site(d); dr = d.get('d', 1); Lr = 2.4; z1 = d['z'] - 0.1 + 0.685; p0 = s.c + s.n * 5.47 + Vector((0, 0, z1 - d['z'])); p1 = s.c + s.n * 5.62 + s.f * (dr * Lr); p1.z = _gz(p1.x, p1.y, d['z']) - 0.12
            dd = p1 - p0; Mr = _LM.Translation((p0 + p1) / 2) @ _RZ(math.atan2(dd.y, dd.x)) @ _LM.Rotation(-math.asin(max(-1, min(1, dd.z / dd.length))), 4, 'Y')
            _box(_STEEL, Mr, dd.length, 0.03, 0.3)
    except Exception:
        _ltb.print_exc()
    # ---------------------------------------------------------------- a steel cabinet on every third power pole
    try:
        for k, p in enumerate(S.get('poles', [])):
            if k % 3 == 0: _put('utility_box_01', Vector((p[0] - math.sin(p[3]) * 0.42, p[1] + math.cos(p[3]) * 0.42, _gz(p[0], p[1], p[2]))), p[3] + math.pi / 2)
    except Exception:
        _ltb.print_exc()
    # ---------------------------------------------------------------- years of sun and rain on every built thing: streaks that run
    # down from above, grime in patches, and edges that catch the light because nothing real has a razor edge
    if FINE:
        for nm, (b, uvl, mat) in _LB.items():
            try:
                nt = mat.node_tree; pb = nt.nodes['Principled BSDF']; N = nt.nodes.new; Lk = nt.links.new
                if any(k in nm for k in ('gravel', 'sandheap', 'cloth', 'net', 'pk_', 'coconut', 'husk')): continue
                tc = N('ShaderNodeTexCoord'); mp = N('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (7.0, 7.0, 0.55); Lk(tc.outputs['Object'], mp.inputs['Vector'])
                st = N('ShaderNodeTexNoise'); st.inputs['Scale'].default_value = 1.6; st.inputs['Detail'].default_value = 7.0; st.inputs['Roughness'].default_value = 0.62; Lk(mp.outputs['Vector'], st.inputs['Vector'])
                gr = N('ShaderNodeTexNoise'); gr.inputs['Scale'].default_value = 0.9; gr.inputs['Detail'].default_value = 8.0; Lk(tc.outputs['Object'], gr.inputs['Vector'])
                r1 = N('ShaderNodeMapRange'); r1.inputs[1].default_value = 0.44; r1.inputs[2].default_value = 0.66; r1.inputs[3].default_value = 0.0; r1.inputs[4].default_value = 0.62; Lk(st.outputs['Fac'], r1.inputs[0])
                r2 = N('ShaderNodeMapRange'); r2.inputs[1].default_value = 0.4; r2.inputs[2].default_value = 0.75; r2.inputs[3].default_value = 0.0; r2.inputs[4].default_value = 0.4; Lk(gr.outputs['Fac'], r2.inputs[0])
                mxv = N('ShaderNodeMath'); mxv.operation = 'MAXIMUM'; Lk(r1.outputs[0], mxv.inputs[0]); Lk(r2.outputs[0], mxv.inputs[1])
                mu = N('ShaderNodeMix'); mu.data_type = 'RGBA'; mu.blend_type = 'MULTIPLY'; Lk(mxv.outputs[0], mu.inputs[0]); mu.inputs[7].default_value = (0.36, 0.29, 0.21, 1) if any(k in nm for k in ('tin', 'steel', 'white', 'hull', 'redp')) else (0.42, 0.4, 0.34, 1)
                bc = pb.inputs['Base Color']
                if bc.is_linked: src = bc.links[0].from_socket; Lk(src, mu.inputs[6])
                else: mu.inputs[6].default_value = tuple(bc.default_value)
                Lk(mu.outputs[2], bc)
                bv = N('ShaderNodeBevel'); bv.samples = 4; bv.inputs['Radius'].default_value = 0.006
                nl = pb.inputs['Normal']
                if nl.is_linked:
                    nn = nl.links[0].from_node
                    if nn.type != 'NORMAL_MAP': continue
                    # (the scan's own bumps stay; the soft edge is added to them)
                    ad = N('ShaderNodeVectorMath'); ad.operation = 'ADD'; nz_ = N('ShaderNodeVectorMath'); nz_.operation = 'NORMALIZE'
                    gm = N('ShaderNodeNewGeometry'); sb = N('ShaderNodeVectorMath'); sb.operation = 'SUBTRACT'; Lk(bv.outputs[0], sb.inputs[0]); Lk(gm.outputs['Normal'], sb.inputs[1])
                    Lk(nn.outputs['Normal'], ad.inputs[0]); Lk(sb.outputs[0], ad.inputs[1]); Lk(ad.outputs[0], nz_.inputs[0]); Lk(nz_.outputs[0], nl)
                else: Lk(bv.outputs[0], nl)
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
