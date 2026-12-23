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
    _HULLC = dict(hull_white=(0.76, 0.76, 0.71), hull_blue=(0.10, 0.33, 0.50), hull_green=(0.09, 0.34, 0.23), hull_turq=(0.09, 0.44, 0.43), hull_red=(0.50, 0.11, 0.08), band_blue=(0.06, 0.20, 0.42), band_white=(0.78, 0.78, 0.73), band_red=(0.50, 0.09, 0.07), band_yellow=(0.70, 0.52, 0.10))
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
        if FINE and globals().get('_HB') is not None:
            try:
                Hb = HBMesh(int(abs(M.translation.x * 11 + M.translation.y * 5))); near = min(math.hypot(M.translation.x - r_[0], M.translation.y - r_[1]) for r_ in S['route']) < 70; hb_boat(Hb, np.array(M), L, B, _HULLC[hull.name[5:]], _HULLC[band.name[5:]], motor, canopy, near); _HB.merge(Hb); return
            except Exception: _ltb.print_exc()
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

    # (23 December, night) the same huts, shed, house, tank, poles and signs as real surfaces: p38_place.py's HBMesh, plain numpy. Each
    # site is gathered on its own and joined only when it is whole; if one fails, the older, plainer thing is built in its place.
    try: _HB = HBMesh(41) if (FINE and HB_ON) else None
    except NameError: _HB = None
    _drops = []; _lawn = []
    def _site_fine(k, fn, s):
        if _HB is None: return False
        try:
            H = HBMesh(sum(map(ord, k)) * 101); dr = []; fn(H, s, dr); _HB.merge(H); _drops.extend(dr); print('LIFE', k, 'as real surfaces,', H.quads, 'faces', flush=True); return True
        except Exception:
            _ltb.print_exc(); return False
    _WALLC = {'life_painted': (0.60, 0.66, 0.60), 'life_blue': (0.20, 0.42, 0.55), 'life_green': (0.27, 0.48, 0.35), 'life_white': (0.80, 0.80, 0.76), 'life_peel': (0.74, 0.70, 0.58)}
    _TRIMC = (0.80, 0.80, 0.75); _GLASSF = (0.05, 0.36, 0.33)
    def _hut_fine(M, w, d, hf, hb, wall, front, board):
        """a boarded hut under one slope of tin, its front at -y"""
        H = HBMesh(int(abs(M.translation.x * 7 + M.translation.y * 13)) + int(w * 10)); M = np.array(M); col = _WALLC.get(wall.name, (0.6, 0.6, 0.55)); T, R = hb_T, hb_R
        dn = 0.6 if M[2, 3] - _gz(M[0, 3], M[1, 3], M[2, 3]) < 1.0 else 0.0; side = lambda sg: (lambda x: hf + (hb - hf) * (0.5 + sg * x / d))
        for sx in (-1, 1):
            for sy, h in ((-1, hf), (1, hb)): H.box('wood', M @ T(sx * (w / 2 - 0.07), sy * (d / 2 - 0.07), (h - dn) / 2), 0.11, 0.11, h + dn, H.jit(HB_GREYWOOD))
        hb_vwall(H, M @ T(0, d / 2, 0) @ R('Z', math.pi), w, lambda x: hb, col, 0.34)
        ww, wh = min(0.8, d * 0.3), 0.62; hole = [(-ww / 2, ww / 2, 1.02, 1.02 + wh)]
        for sx in (-1, 1):
            Ms = M @ T(sx * w / 2, 0, 0) @ R('Z', sx * math.pi / 2); hb_vwall(H, Ms, d, side(sx), col, 0.34, hole); hb_window(H, Ms @ T(0, 0, 1.02 + wh / 2), ww, wh, _TRIMC, (0.10, 0.30, 0.42) if col[2] < 0.5 or col[0] > 0.5 else _TRIMC, 2.4)
            for sy, h in ((-1, hf), (1, hb)): H.box('paint', M @ T(sx * (w / 2 + 0.012), sy * (d / 2 - 0.03), h / 2 - 0.05), 0.022, 0.1, h + 0.05, _TRIMC, 0.45); H.box('paint', M @ T(sx * (w / 2 - 0.03), sy * (d / 2 + 0.024), h / 2 - 0.05), 0.1, 0.022, h + 0.05, _TRIMC, 0.45)
        Mf = M @ T(0, -d / 2, 0)
        if front == 'open':
            hb_vwall(H, Mf, w, lambda x: 0.98, col, 0.4); H.box('wood', Mf @ T(0, -0.13, 1.0), w + 0.14, 0.5, 0.045, H.jit(HB_GREYWOOD)); H.box('paint', Mf @ T(0, 0.03, hf - 0.06), w, 0.05, 0.14, col, 0.4)
            for sx in (-0.42, 0.42): H.bar('wood', hb_P(Mf, (sx * w, -0.02, 0.7)), hb_P(Mf, (sx * w, -0.32, 0.97)), 0.05, 0.04, HB_GREYWOOD)
            pk = ((0.6, 0.08, 0.05), (0.78, 0.55, 0.08), (0.1, 0.38, 0.16), (0.08, 0.2, 0.5), (0.7, 0.68, 0.6), (0.5, 0.33, 0.16))
            for z in (1.25, 1.65):
                H.box('wood', M @ T(0, d / 2 - 0.2, z), w - 0.4, 0.28, 0.03, HB_GREYWOOD); x = -w / 2 + 0.35
                while x < w / 2 - 0.35:
                    a = H.rng.uniform(0.09, 0.2); h = H.rng.uniform(0.12, 0.26); c = pk[H.rng.integers(len(pk))]
                    if H.rng.random() < 0.5: H.box('plain', M @ T(x, d / 2 - 0.22, z + 0.015 + h / 2), a, 0.14, h, H.jit(c, 0.15))
                    else: H.lathe('gloss', M @ T(x, d / 2 - 0.22, z + 0.015), [(a * 0.4, 0), (a * 0.42, h * 0.8), (a * 0.3, h * 0.86), (a * 0.34, h * 0.9), (a * 0.34, h), (1e-4, h)], 12, H.jit(c, 0.15))
                    x += a + H.rng.uniform(0.02, 0.12)
        else:
            hb_vwall(H, Mf, w, lambda x: hf, col, 0.36, [(-0.52, 0.52, -1, 2.0 if hf > 2.05 else hf)]); hb_door(H, Mf, 1.0, min(1.95, hf - 0.1), (0.12, 0.33, 0.45), _TRIMC, 0.5)
        up = 1 if hb > hf else -1; hi, lo = max(hb, hf), min(hb, hf); tan = (hi - lo) / d; ang = math.atan(tan); W = w + 0.7; run = d + 0.95; L = run / math.cos(ang)
        yo = -M[:3, 1] * up; zu = M[:3, 2]; ex = M[:3, 0]; es = hb_u(yo * math.cos(ang) - zu * math.sin(ang)); en = hb_u(yo * math.sin(ang) + zu * math.cos(ang)); top = hb_P(M, (0, up * d / 2, hi)) - es * (0.4 / math.cos(ang))
        n = max(2, int(round(w / 0.75)))
        for k in range(n + 1): p = top + ex * (-w / 2 + 0.03 + k * (w - 0.06) / n) + en * 0.05; H.bar('wood', p + es * 0.03, p + es * (L - 0.04), 0.05, 0.1, H.jit(HB_GREYWOOD, 0.1), 0, en)
        purl = [0.15 + (L - 0.3) * k / 4 for k in range(5)]
        for y in purl: p = top + es * y + en * 0.118; H.bar('wood', p - ex * (W / 2 - 0.02), p + ex * (W / 2 - 0.02), 0.05, 0.035, H.jit(HB_GREYWOOD, 0.1), 0, en)
        hb_sheets(H, top - ex * (W / 2) + en * 0.147, ex, es, en, W, L, HB_ZINC, 0.46, purl=purl)
        for y, wd in ((0.0, 0.14), (L - 0.02, 0.12)): p = top + es * y + en * 0.06; H.bar('paint', p - ex * (W / 2), p + ex * (W / 2), 0.022, wd, _TRIMC, 0.45)
        for sx in (-1, 1): p = top + ex * sx * (W / 2) + en * 0.07; H.bar('paint', p, p + es * L, 0.022, 0.15, _TRIMC, 0.45, en)
        if board: H.box('paint', Mf @ T(0, -0.05, hf - 0.24), min(2.2, w * 0.6), 0.028, 0.36, (0.09, 0.32, 0.45), 0.42); [H.box('paint', Mf @ T(0, -0.066, hf - 0.24 + z), min(2.2, w * 0.6) - 0.08, 0.008, 0.018, _TRIMC, 0.4) for z in (-0.14, 0.14)]
        return H
    def _shed_fine(H, s, drops):
        """the boat shed on the terrace: pale sea-green boards, a two-sided tin roof whose end the driver sees first, nets and boards along its walls"""
        M = np.array(s.M(15.5, 0.0, 0.0)); T, R = hb_T, hb_R; w, d, he, hr = 6.2, 4.2, 2.35, 3.5; col = (0.45, 0.62, 0.60); tr = _TRIMC; z0 = 0.12; M = M @ T(0, 0, z0)
        H.box('stone', M @ T(0, 0, -0.32), w + 0.3, d + 0.3, 0.6, (0.50, 0.48, 0.44)); H.box('stone', M @ T(0.95, -d / 2 - 0.65, -0.33), 2.5, 1.2, 0.46, (0.50, 0.48, 0.44))
        gab = lambda x: he + (hr - he) * (1 - abs(x) / (d / 2)) + 0.05; Mf = M @ T(0, -d / 2, 0)
        hb_vwall(H, Mf, w, lambda x: he, col, 0.32, [(0.0, 1.9, -1, 2.06), (-2.25, -1.25, 1.0, 1.75)]); hb_window(H, Mf @ T(-1.75, 0, 1.375), 1.0, 0.75, tr, (0.17, 0.39, 0.46), 2.9)
        hb_door(H, Mf @ T(0.475, 0, 0), 0.95, 2.05, (0.17, 0.39, 0.46), tr, 0.0); hb_door(H, Mf @ T(1.425, 0, 0) @ R('Z', 0), 0.95, 2.05, (0.17, 0.39, 0.46), tr, 0.0)
        hb_vwall(H, M @ T(0, d / 2, 0) @ R('Z', math.pi), w, lambda x: he, col, 0.4)
        for sx in (-1, 1):
            Ms = M @ T(sx * w / 2, 0, 0) @ R('Z', sx * math.pi / 2); hb_vwall(H, Ms, d, gab, col, 0.34, [(-0.5, 0.5, 1.05, 1.8), (-0.24, 0.24, 2.62, 3.02)]); hb_window(H, Ms @ T(0, 0, 1.425), 1.0, 0.75, tr, (0.17, 0.39, 0.46), 2.8)
            for k in range(6): H.box('paint', Ms @ T(0, -0.015, 2.65 + k * 0.066) @ R('X', 0.75), 0.48, 0.012, 0.07, tr, 0.4)                  # the louvre in the gable
            for x, zz, a, b in ((0, 2.6, 0.62, 0.06), (0, 3.04, 0.62, 0.06)): H.box('paint', Ms @ T(x, -0.03, zz), a, 0.045, b, tr, 0.35)
            for x in (-0.27, 0.27): H.box('paint', Ms @ T(x, -0.03, 2.82), 0.06, 0.045, 0.42, tr, 0.35)
            H.box('paint', Ms @ T(0, -0.026, he - 0.02), d, 0.026, 0.12, tr, 0.42)
            for sy in (-1, 1): H.box('paint', M @ T(sx * (w / 2 + 0.024), sy * (d / 2 - 0.04), he / 2 - 0.05), 0.024, 0.12, he, tr, 0.42); H.box('paint', M @ T(sx * (w / 2 - 0.05), sy * (d / 2 + 0.024), he / 2 - 0.05), 0.12, 0.024, he, tr, 0.42)
        hb_gable(H, M, w, d, he, hr, 0.5, 0.45, HB_ZINC, 0.44, tr)
        # along the end wall the driver comes toward: a net with floats, oars, a lifebuoy; along the front: a surfboard, crates, a bench
        g = -w / 2; hb_net(H, hb_P(M, (g - 0.07, 1.95, 2.12)), hb_P(M, (g - 0.07, 0.72, 2.12)), 1.35, out=-M[:3, 0]); hb_coil(H, None, 0.19, 5, M=M @ T(g - 0.05, -0.95, 1.55) @ R('Y', -math.pi / 2))
        for k in range(3): hb_oar(H, hb_P(M, (g - 0.55 - 0.05 * k, -1.35 - 0.16 * k, 0.0)), hb_P(M, (g - 0.08, -1.3 - 0.14 * k, 2.25 - 0.1 * k)), blade=((0.58, 0.12, 0.07), (0.8, 0.78, 0.7), (0.1, 0.3, 0.42))[k])
        hb_board(H, Mf @ T(-0.62, -0.5, 0.0) @ R('X', -0.19) @ R('Y', 0.03)); hb_board(H, Mf @ T(-2.8, -0.55, 0.0) @ R('X', -0.21) @ R('Y', -0.04), 1.95, 0.5, (0.72, 0.42, 0.10), (0.82, 0.80, 0.72))
        gd = lambda x, y: float(_gz(*hb_P(M, (x, y, 0))[:2], M[2, 3])) - M[2, 3]
        for x, y, z, a, f in ((-3.9, 0.9, 0, 0.1, None), (-3.92, 0.95, 0.31, -0.06, None), (-3.88, 0.9, 0.62, 0.16, (0.85, 0.36, 0.05)), (-3.95, 0.25, 0, 0.35, (0.82, 0.66, 0.1)), (2.65, -2.75, 0, -0.12, None), (2.68, -2.72, 0.31, 0.1, (0.85, 0.36, 0.05))): hb_crate(H, M @ T(x, y, gd(x, y) + z) @ R('Z', a + (math.pi / 2 if x < 0 else 0)), col=H.jit((0.48, 0.39, 0.27), 0.12), full=f)
        for k in range(14): a = H.rng.uniform(0, 6.28); r = H.rng.uniform(0.05, 0.42); x, y = -3.75 + r * math.cos(a), -0.55 + r * math.sin(a); H.ball('plain', hb_P(M, (x, y, gd(x, y) + 0.09 + (0.12 if r < 0.2 else 0))), 0.1, H.jit(((0.85, 0.36, 0.05), (0.82, 0.8, 0.72), (0.75, 0.55, 0.08))[k % 3], 0.1), 0, 12)
        hb_pot(H, hb_P(M, (-0.18, -d / 2 - 0.35, 0 - 0.1)), 0.17, 0.28, (0.52, 0.26, 0.16), 'strap', 3); hb_pot(H, hb_P(M, (2.25, -d / 2 - 0.4, -0.1)), 0.19, 0.3, (0.55, 0.3, 0.2), 'bush', 4, flower=(0.62, 0.05, 0.12))
        q = hb_P(M, (-w / 2 + 0.3, -d / 2 - 0.02, he + 0.3)); drops.append(tuple(q))
    def _house_fine(H, s, drops):
        """the house under the trees: cream weatherboards, a faded red roof, a veranda with a hammock and pots, a small lawn with stepping stones"""
        M0 = s.M(-15.5, 0.0, math.pi); T, R = hb_T, hb_R; M = np.array(M0); w, d, he, hr, vd = 7.2, 4.6, 2.6, 4.0, 2.2; r = H.rng
        gd = lambda x, y: float(_gz(*hb_P(M, (x, y, 0))[:2], M[2, 3])) - M[2, 3]; yv = -d / 2 - vd
        zf = max(gd(x, y) for x in (-w / 2, 0, w / 2) for y in (yv, -d / 2, 0, d / 2)) + 0.22; F = M @ T(0, 0, zf); col = (0.80, 0.76, 0.64); sh = (0.10, 0.36, 0.42); tr = (0.84, 0.83, 0.78); red = (0.47, 0.17, 0.11)
        for x in np.linspace(-w / 2 + 0.1, w / 2 - 0.1, 5):
            for y in (yv + 0.08, -d / 2, 0.0, d / 2 - 0.1): g = gd(x, y); H.box('stone', M @ T(x, y, (zf - 0.12 + g - 0.4) / 2), 0.22, 0.22, zf - 0.12 - g + 0.4, (0.52, 0.5, 0.46))
        for y in (yv + 0.05, -d / 2, d / 2 - 0.05): H.box('wood', F @ T(0, y, -0.13), w, 0.07, 0.16, H.jit(HB_BROWN))
        n = int(w / 0.14)
        for k in range(n): H.box('wood', F @ T(-w / 2 + (k + 0.5) * w / n, (yv - 0.06 - d / 2) / 2, -0.035), w / n - 0.006, vd + 0.06, 0.035, H.jit((0.44, 0.38, 0.31), 0.13))
        Mf = F @ T(0, -d / 2, 0); holes = [(-0.5, 0.5, -1, 2.08), (-2.75, -1.65, 0.85, 1.95), (1.65, 2.75, 0.85, 1.95)]; hb_lapwall(H, Mf, w, 0, he, col, 0.24, holes)
        hb_door(H, Mf, 0.98, 2.05, sh, tr, 0.55)
        for x in (-2.2, 2.2): hb_window(H, Mf @ T(x, 0, 1.4), 1.1, 1.1, tr, sh, 2.95)
        hb_lapwall(H, F @ T(0, d / 2, 0) @ R('Z', math.pi), w, 0, he, col, 0.3)
        for sx in (-1, 1):
            Ms = F @ T(sx * w / 2, 0, 0) @ R('Z', sx * math.pi / 2); hb_lapwall(H, Ms, d, 0, hr, col, 0.26, [(-0.55, 0.55, 0.85, 1.95), (-0.28, 0.28, 2.85, 3.35)], half=lambda z: d / 2 * min(1.0, max(0.0, (hr - z) / (hr - he)))); hb_window(H, Ms @ T(0, 0, 1.4), 1.1, 1.1, tr, sh, 2.9)
            for k in range(7): H.box('paint', Ms @ T(0, -0.015, 2.88 + k * 0.07) @ R('X', 0.75), 0.56, 0.012, 0.075, tr, 0.35)
            for z in (2.82, 3.38): H.box('paint', Ms @ T(0, -0.03, z), 0.7, 0.05, 0.065, tr, 0.35)
            for x in (-0.31, 0.31): H.box('paint', Ms @ T(x, -0.03, 3.1), 0.065, 0.05, 0.52, tr, 0.35)
            for sy in (-1, 1): H.box('paint', F @ T(sx * (w / 2 + 0.03), sy * (d / 2 - 0.03), he / 2 - 0.05), 0.03, 0.13, he + 0.1, tr, 0.35); H.box('paint', F @ T(sx * (w / 2 - 0.03), sy * (d / 2 + 0.03), he / 2 - 0.05), 0.13, 0.03, he + 0.1, tr, 0.35)
        hb_gable(H, F, w, d, he, hr, 0.32, 0.45, red, 0.30, tr)
        # the veranda: its own lower slope of tin on five posts, a rail on the far half, steps in the middle
        ex, zu, yo = M[:3, 0], M[:3, 2], -M[:3, 1]; ang = math.atan(0.36 / (vd + 0.35)); es = hb_u(yo * math.cos(ang) - zu * math.sin(ang)); en = hb_u(yo * math.sin(ang) + zu * math.cos(ang)); L = (vd + 0.35) / math.cos(ang); top = hb_P(F, (0, -d / 2 + 0.0, he - 0.12)); W = w + 0.5
        for k in range(9): p = top + ex * (-w / 2 + 0.05 + k * (w - 0.1) / 8); H.bar('wood', p, p + es * (L - 0.03), 0.045, 0.09, H.jit(HB_GREYWOOD), 0, en)
        for y in (0.12, L * 0.5, L - 0.15): p = top + es * y + en * 0.06; H.bar('wood', p - ex * (W / 2 - 0.02), p + ex * (W / 2 - 0.02), 0.045, 0.035, HB_GREYWOOD, 0, en)
        hb_sheets(H, top - ex * (W / 2) + en * 0.088, ex, es, en, W, L, red, 0.34, purl=(0.12, L * 0.5, L - 0.15))
        p = top + es * (L - 0.02); H.bar('paint', p - ex * (W / 2), p + ex * (W / 2), 0.022, 0.13, tr, 0.35)
        for sx in (-1, 1): p = top + ex * sx * W / 2 + en * 0.02; H.bar('paint', p, p + es * L, 0.022, 0.13, tr, 0.35, en)
        px = (-w / 2 + 0.07, -2.2, -0.75, 0.75, w / 2 - 0.07); zb = he - 0.12 - 0.36 * vd / (vd + 0.35) - 0.05
        for x in px: H.box('paint', F @ T(x, yv + 0.07, zb / 2 - 0.02), 0.1, 0.1, zb, tr, 0.38, 0.2)
        H.box('paint', F @ T(0, yv + 0.07, zb - 0.02), w, 0.07, 0.13, tr, 0.35)
        for a, b in ((px[0], px[1]), (px[1], px[2])):
            for z, t in ((0.82, 0.06), (0.14, 0.045)): H.box('paint', F @ T((a + b) / 2, yv + 0.07, z), b - a - 0.1, 0.06, t, tr, 0.4)
            m = int((b - a - 0.1) / 0.13)
            for k in range(m): H.box('paint', F @ T(a + 0.05 + (k + 0.5) * (b - a - 0.1) / m, yv + 0.07, 0.48), 0.035, 0.035, 0.64, tr, 0.35)
        gs = gd(0, yv - 0.9); ns = max(2, int(math.ceil((zf - gs) / 0.19)))
        for k in range(1, ns): H.box('wood', F @ T(0, yv - 0.02 - 0.3 * k, -0.02 - k * (zf - gs) / ns), 1.35, 0.31, 0.045, H.jit(HB_GREYWOOD))
        for sx in (-0.62, 0.62): H.bar('wood', hb_P(F, (sx, yv, -0.1)), hb_P(F, (sx, yv - 0.3 * ns, -(zf - gs) - 0.02)), 0.045, 0.2, HB_BROWN)
        hb_hammock(H, hb_P(F, (px[3] + 0.05, yv + 0.12, 1.55)), hb_P(F, (px[4] - 0.05, yv + 0.12, 1.6)), 0.46, 0.95)
        hb_net(H, hb_P(F, (px[0] + 0.1, yv - 0.0, 0.88)), hb_P(F, (px[1] - 0.15, yv - 0.0, 0.88)), 0.62, n=16, m=6, out=-M[:3, 1])
        hb_board(H, F @ T(w / 2 + 0.55, 1.35, gd(w / 2 + 0.5, 1.3) - zf + 0.02) @ R('Z', math.pi / 2) @ R('X', -0.17), 2.15, 0.53, (0.84, 0.82, 0.74), (0.62, 0.16, 0.08)); hb_board(H, F @ T(w / 2 + 0.6, 1.95, gd(w / 2 + 0.5, 1.9) - zf + 0.02) @ R('Z', math.pi / 2) @ R('X', -0.2), 1.9, 0.5, (0.16, 0.45, 0.5), (0.84, 0.82, 0.74))
        H.box('wood', F @ T(-2.2, -d / 2 - 0.32, 0.44), 1.5, 0.36, 0.04, HB_GREYWOOD); [H.box('wood', F @ T(-2.2 + x, -d / 2 - 0.32, 0.21), 0.05, 0.3, 0.42, HB_GREYWOOD) for x in (-0.65, 0.65)]
        terra = (0.55, 0.27, 0.16)
        for k, (x, y, z, rad, h, kind, fl) in enumerate(((0.92, yv + 0.25, 0, 0.16, 0.26, 'bush', (0.7, 0.06, 0.2)), (-0.95, yv - 0.22, None, 0.2, 0.34, 'strap', None), (0.95, yv - 0.25, None, 0.22, 0.36, 'strap', None), (1.45, yv - 0.3, None, 0.17, 0.28, 'bush', (0.75, 0.32, 0.05)),
                (3.3, yv - 0.35, None, 0.23, 0.38, 'bush', (0.7, 0.06, 0.2)), (2.75, yv - 0.4, None, 0.15, 0.25, 'strap', None), (-3.2, -d / 2 - 0.35, 0, 0.2, 0.34, 'strap', None), (0.85, -d / 2 - 0.3, 0, 0.17, 0.3, 'strap', None), (-1.6, yv - 0.3, None, 0.16, 0.26, 'bush', (0.8, 0.76, 0.66)), (3.35, -d / 2 - 0.4, 0, 0.18, 0.3, 'bush', None))):
            hb_pot(H, hb_P(F, (x, y, z if z is not None else gd(x, y) - zf)), rad, h, terra if k % 3 else (0.16, 0.34, 0.42), kind, 50 + k, flower=fl)
        for k, x in enumerate((-2.9, -1.45, 1.5)):                              # and three hung from the veranda's beam
            q = hb_P(F, (x, yv + 0.07, zb - 0.62)); hb_pot(H, q, 0.13, 0.17, terra, 'strap' if k != 1 else 'bush', 70 + k, flower=(0.7, 0.06, 0.2))
            for j in range(3): H.tube('plain', np.stack([q + (0.14 * math.cos(j * 2.09), 0.14 * math.sin(j * 2.09), 0.17), q + (0, 0, 0.56)]), 0.004, 4, HB_ROPE, cap=False)
        for x, y, a, z, f in ((-2.5, yv - 0.55, 0.1, 0, None), (-2.48, yv - 0.55, -0.1, 0.31, (0.85, 0.36, 0.05)), (-3.25, yv - 0.6, 0.4, 0, (0.82, 0.8, 0.72))): hb_crate(H, M @ T(x, y, gd(x, y) + z) @ R('Z', a), full=f)
        # stepping stones from the steps out to the bank, a low fence of pales, washing on the line, the lawn itself
        st = []
        yf = 15.5 - 7.9
        for k in range(12):                                                     # three out to the gate, the rest round to the washing line
            x, y = (0.12 * math.sin(k * 2.1), yv - 0.3 * ns - 0.3 - 0.56 * k) if k < 3 else (-0.62 * (k - 2) - 0.1, yv - 0.3 * ns - 0.75 + 0.16 * math.sin(k * 1.3))
            if y < -yf + 0.25: continue
            st.append((x, y)); q = hb_P(M, (x, y, gd(x, y) + 0.035)); hb_slab(H, q, r.uniform(0.2, 0.27), (0.50, 0.48, 0.44), seed=k)
        prev = None
        for k in range(94):
            x = -7.4 + 0.158 * k
            if abs(x) < 0.6 or r.random() < 0.03: prev = None if abs(x) < 0.6 else prev; continue
            z = gd(x, -yf); H.box('paint', M @ T(x, -yf, z + 0.36) @ R('X', r.uniform(-0.03, 0.03)) @ R('Y', r.uniform(-0.03, 0.03)), 0.075, 0.018, 0.86 + r.uniform(-0.03, 0.03), H.jit(tr, 0.06), 0.42 + r.uniform(-0.1, 0.2), 0.3)
            if prev is not None:
                for hz in (0.2, 0.58): H.bar('paint', hb_P(M, (prev[0], -yf + 0.026, prev[1] + hz)), hb_P(M, (x, -yf + 0.026, z + hz)), 0.03, 0.06, tr, 0.45)
            prev = (x, z)
        la, lb = s.P(-10.8, 4.6), s.P(-10.6, 10.0); PA = np.array(la) + (0, 0, 1.95); PB = np.array(lb) + (0, 0, 1.95)
        for p_ in (la, lb): H.tube('wood', np.array([(p_.x, p_.y, p_.z - 0.4), (p_.x, p_.y, p_.z + 2.05)]), 0.045, 9, HB_GREYWOOD)
        hb_laundry(H, PA, PB, [(0.35, 0.72, 1.0, (0.62, 0.14, 0.08)), (1.2, 1.15, 0.95, (0.82, 0.81, 0.76)), (2.5, 0.6, 0.75, (0.12, 0.3, 0.5)), (3.2, 0.5, 0.5, (0.8, 0.72, 0.5)), (3.85, 1.0, 1.05, (0.82, 0.81, 0.76))])
        n = 150000; al = r.uniform(-10.5, 11.0, n); o = r.uniform(7.0, 13.4, n); C_ = np.array(s.c); f_ = np.array(s.f); n_ = np.array(s.n); xy = C_[None] - n_[None] * o[:, None] + f_[None] * al[:, None]
        den = 0.62 + 0.3 * np.sin(al * 1.3 + np.sin(o * 1.7)) * np.sin(o * 1.1 + 1.0) - 0.7 * np.clip((o - 12.6) / 0.8, 0, 1); keep = r.random(n) < den; lx, ly = -al, -(15.5 - o)                                 # (the house frame's x runs against the road's)
        for sx_, sy_ in st: keep &= np.hypot(lx - sx_, ly - sy_) > 0.26
        keep &= ~((np.abs(lx) < 0.75) & (ly > yv - 0.3 * ns)); keep &= ~((np.abs(lx) < w / 2) & (ly > yv + 0.25)); xy = xy[keep]; gx = np.arange(xy[:, 0].min() - 1, xy[:, 0].max() + 1.01, 0.5); gy = np.arange(xy[:, 1].min() - 1, xy[:, 1].max() + 1.01, 0.5); Zg = np.array([[_gz(float(a), float(b), M[2, 3]) for a in gx] for b in gy])
        i = ((xy[:, 0] - gx[0]) / 0.5).astype(int); j = ((xy[:, 1] - gy[0]) / 0.5).astype(int); fx = (xy[:, 0] - gx[0]) / 0.5 - i; fy = (xy[:, 1] - gy[0]) / 0.5 - j; xy[:, 2] = (Zg[j, i] * (1 - fx) + Zg[j, i + 1] * fx) * (1 - fy) + (Zg[j + 1, i] * (1 - fx) + Zg[j + 1, i + 1] * fx) * fy - 0.01
        m = len(xy); a = r.uniform(0, 6.283, m); hgt = r.uniform(0.05, 0.13, m) * (0.8 + 0.5 * np.sin(xy[:, 0] * 0.9) * np.sin(xy[:, 1] * 1.1)); wd = r.uniform(0.005, 0.011, m); dr = np.stack([np.cos(a), np.sin(a), 0 * a], -1); sd = np.stack([-dr[:, 1], dr[:, 0], 0 * a], -1); tip = xy + dr * (hgt * r.uniform(0.2, 0.9, m))[:, None] + np.stack([0 * a, 0 * a, hgt], -1)
        V = np.stack([xy - sd * wd[:, None], xy + sd * wd[:, None], tip + sd * wd[:, None] * 0.25, tip - sd * wd[:, None] * 0.25], 1); dry = (r.random(m) < 0.16)[:, None]; c = np.where(dry, (0.42, 0.35, 0.15), (0.12, 0.21, 0.04)) * r.uniform(0.7, 1.35, m)[:, None]; c = np.concatenate([c, 0 * c[:, :1]], 1)
        H.add('leaf', V, np.arange(m * 4).reshape(m, 4), np.tile(np.array([(0, 0), (0, 0.01), (0.1, 0.01), (0.1, 0)]), (m, 1)), np.repeat(c, 4, 0), False)
        k_ = r.permutation(m)[:900]; _lawn.extend((float(xy[q, 0]), float(xy[q, 1]), float(xy[q, 2]), float(r.uniform(0, 6.28)), float(r.uniform(0.45, 0.95))) for q in k_)
        _clutter(s, -11.6, -5.2, [('Barrel_01', 0.0, 0.0, 0.0, {}), ('wooden_bucket_01', 0.6, 0.5, 0.0, {})]); _coconuts(s.P(-10.4, -3.9), 12, 0.45)
    def _tank_fine(H, s, drops):
        """the water tank: a galvanised, corrugated drum with hoops on a braced timber stand, with its ladder, pipes and valve, and the pump hut beside it"""
        M = np.array(s.M(9.7, 0.0)); T, R = hb_T, hb_R; gd = lambda x, y: float(_gz(*hb_P(M, (x, y, 0))[:2], M[2, 3])) - M[2, 3]; zp = 2.55; tim = (0.34, 0.275, 0.21); ST = (0.45, 0.46, 0.46); b = 1.02; r = H.rng
        for sx in (-1, 1):
            for sy in (-1, 1): g = gd(sx * b, sy * b); H.box('stone', M @ T(sx * b, sy * b, g - 0.05), 0.5, 0.5, 0.5, (0.52, 0.5, 0.46)); H.box('wood', M @ T(sx * b, sy * b, (zp - 0.32 + g) / 2), 0.17, 0.17, zp - 0.32 - g, H.jit(tim)); H.box('steel', M @ T(sx * b, sy * b, g + 0.3), 0.19, 0.19, 0.16, ST, 0.55)
        for q in range(4):                                                      # crossed braces bolted to the legs, on all four sides
            Mq = M @ R('Z', q * math.pi / 2); lo = max(gd(*(hb_P(R('Z', q * math.pi / 2), (x, -b, 0))[:2])) for x in (-b, b)) + 0.45
            for sg in (-1, 1): H.bar('wood', hb_P(Mq, (-sg * b, -b - 0.1 - 0.02 * sg, lo)), hb_P(Mq, (sg * b, -b - 0.1 - 0.02 * sg, zp - 0.5)), 0.12, 0.035, H.jit(tim), 0, -Mq[:3, 1]); [H.lathe('steel', Mq @ T(e * b, -b - 0.135, z) @ R('X', math.pi / 2), [(0.026, 0), (0.022, 0.016), (1e-4, 0.018)], 6, ST, 0.7, False) for e, z in ((-sg, lo + 0.03), (sg, zp - 0.53))]
        for sx in (-1, 1): H.box('wood', M @ T(sx * b, 0, zp - 0.24), 0.12, 2.75, 0.2, H.jit(tim))
        for k in range(7): H.box('wood', M @ T(0, -1.25 + k * 2.5 / 6, zp - 0.085), 2.75, 0.07, 0.13, H.jit(tim))
        for k in range(19): H.box('wood', M @ T(-1.37 + (k + 0.5) * 2.74 / 19, r.uniform(-0.02, 0.02), zp), 2.74 / 19 - 0.008, 2.8, 0.036, H.jit((0.46, 0.41, 0.34), 0.13))
        RT, h = 1.08, 2.15; nw = 14; z = np.linspace(0, h, nw * 6 + 1); prof = [(RT + 0.013 * math.sin(2 * math.pi * q * nw / h), q) for q in z]; Mt = M @ T(0, 0, zp + 0.022)
        C = np.zeros((len(prof), 4)); C[:, :3] = (0.60, 0.62, 0.62); C[:, 3] = 0.34 + 0.16 * np.exp(-z / 0.25) + 0.12 * np.exp(-(h - z) / 0.3); H.lathe('tin', Mt, prof, 72, C)
        for q in (0.16, 0.7, 1.24, 1.78):                                      # the hoops, each drawn tight by a bolt through its lugs
            H.lathe('steel', Mt, [(RT + 0.014, q - 0.032), (RT + 0.024, q - 0.032), (RT + 0.024, q + 0.032), (RT + 0.014, q + 0.032)], 60, (0.40, 0.41, 0.41), 0.5, True); Ml = Mt @ R('Z', -2.2 + 0.1 * q)
            for e in (-0.04, 0.04): H.box('steel', Ml @ T(RT + 0.05, e, q), 0.06, 0.012, 0.07, ST, 0.55)
            H.tube('steel', hb_P(Ml, [(RT + 0.055, -0.08, q), (RT + 0.055, 0.08, q)]), 0.009, 6, ST, 0.6)
        for k in range(8): a = k * math.pi / 4 + 0.2; H.box('steel', Mt @ R('Z', a) @ T(RT + 0.02, 0, h / 2), 0.012, 0.05, h, (0.48, 0.49, 0.49), 0.42)
        H.lathe('tin', Mt, [(RT + 0.09, h - 0.05), (RT + 0.09, h + 0.02), (0.72, h + 0.17), (0.3, h + 0.32), (0.3, h + 0.33)], 48, (0.62, 0.64, 0.64), 0.36, False); H.lathe('steel', Mt, [(0.3, h + 0.3), (0.3, h + 0.4), (0.34, h + 0.4), (0.34, h + 0.44), (0.1, h + 0.48), (1e-4, h + 0.48)], 24, (0.5, 0.51, 0.51), 0.35)
        for k in range(12): a = k * math.pi / 6; H.bar('steel', hb_P(Mt @ R('Z', a), (0.31, 0, h + 0.33)), hb_P(Mt @ R('Z', a), (RT + 0.08, 0, h + 0.035)), 0.025, 0.02, (0.52, 0.53, 0.53), 0.4)
        g = gd(-1.6, -0.2)                                                       # the ladder, on the side the driver comes from
        for sy in (-0.2, 0.2): H.tube('steel', hb_P(M, [(-1.78, sy, g), (-1.5, sy, zp + 0.1), (-1.3, sy, zp + h - 0.2), (-1.27, sy, zp + h + 0.55), (-1.05, sy, zp + h + 0.72), (-0.8, sy, zp + h + 0.55), (-0.78, sy, zp + h + 0.2)]), 0.02, 8, ST, 0.4)
        for k in range(16):
            zz = g + 0.3 + 0.29 * k
            if zz < zp + h + 0.1: x = float(np.interp(zz, (g, zp + 0.1, zp + h - 0.2, zp + h + 0.55), (-1.78, -1.5, -1.3, -1.27))); H.tube('steel', hb_P(M, [(x, -0.2, zz), (x, 0.2, zz)]), 0.014, 7, ST, 0.45)
        pc = (0.50, 0.51, 0.50); gx = gd(0.4, -1.5); P = [(0.4, -0.75, zp - 0.1), (0.4, -0.75, zp - 0.42), (0.4, -1.45, zp - 0.5), (0.4, -1.5, zp - 0.6), (0.4, -1.5, gx + 0.75), (0.45, -1.5, gx + 0.66), (1.9, -1.5, gx + 0.62), (3.6, -1.3, gd(3.6, -1.3) + 0.55)]
        H.tube('steel', hb_P(M, P), 0.036, 12, pc, 0.34); [H.lathe('steel', M @ T(0.4, -1.5, q), [(0.055, -0.03), (0.055, 0.03)], 14, pc, 0.45) for q in (gx + 0.95, gx + 1.45, zp - 0.75)]
        Mv = M @ T(0.4, -1.5, gx + 1.2); H.lathe('steel', Mv, [(0.036, -0.12), (0.075, -0.09), (0.075, -0.05), (0.06, -0.03), (0.06, 0.03), (0.075, 0.05), (0.075, 0.09), (0.036, 0.12)], 16, (0.16, 0.30, 0.36), 0.3); H.tube('steel', hb_P(Mv, [(0, 0, 0), (0, -0.19, 0)]), 0.016, 8, ST, 0.4)
        a = np.linspace(0, 2 * np.pi, 21); H.tube('steel', hb_P(Mv, np.stack([0.095 * np.cos(a), 0 * a - 0.18, 0.095 * np.sin(a)], -1)), 0.011, 7, (0.55, 0.08, 0.05), 0.28, cap=False); [H.tube('steel', hb_P(Mv, [(0.095 * math.cos(q), -0.18, 0.095 * math.sin(q)), (-0.095 * math.cos(q), -0.18, -0.095 * math.sin(q))]), 0.008, 6, (0.55, 0.08, 0.05), 0.28) for q in (0.3, 1.35, 2.4)]
        H.tube('steel', hb_P(Mt, [(0.3, -RT + 0.02, h - 0.12), (0.3, -RT - 0.12, h - 0.12), (0.3, -RT - 0.2, h - 0.25), (0.3, -RT - 0.2, h - 0.6)]), 0.03, 10, pc, 0.4)
        # the pump hut: whitewashed blocks, a boarded door, a tin roof with a proper overhang, the cable in from the pole
        Mh = np.array(s.M(10.0, 4.8)) @ T(0, 0, 0.05); hw, hd = 2.2, 2.0; wh = (0.78, 0.76, 0.70); gh = min(float(_gz(*hb_P(Mh, (x, y, 0))[:2], Mh[2, 3])) - Mh[2, 3] for x in (-1.1, 1.1) for y in (-1, 1)); H.box('stone', Mh @ T(0, 0, (gh - 0.2) / 2), hw + 0.3, hd + 0.3, abs(gh) + 0.2, (0.5, 0.48, 0.44))
        for sx in (-1, 1): H.box('stone', Mh @ T(sx * (hw / 2 - 0.08), 0, 1.05), 0.16, hd, 2.1, wh)
        H.box('stone', Mh @ T(0, hd / 2 - 0.08, 1.05), hw, 0.16, 2.1, wh); H.box('stone', Mh @ T(-0.75, -hd / 2 + 0.08, 1.05), hw - 1.5, 0.16, 2.1, wh); H.box('stone', Mh @ T(0.85, -hd / 2 + 0.08, 1.05), 0.5, 0.16, 2.1, wh); H.box('stone', Mh @ T(0.08, -hd / 2 + 0.08, 2.02), 1.1, 0.16, 0.2, wh)
        hb_door(H, Mh @ T(0.08, -hd / 2, 0), 0.92, 1.88, (0.17, 0.39, 0.46), (0.8, 0.8, 0.75), 0.0)
        for sx in (-1, 1): Ms = Mh @ T(sx * hw / 2, 0, 1.5) @ R('Z', sx * math.pi / 2); H.box('glass', Ms @ T(0, -0.002, 0), 0.6, 0.004, 0.4, (0.02, 0.02, 0.02)); [H.box('paint', Ms @ T(0, -0.02, -0.17 + 0.068 * k) @ R('X', 0.75), 0.6, 0.012, 0.075, (0.8, 0.8, 0.75), 0.4) for k in range(6)]; [H.box('paint', Ms @ T(e * 0.33, -0.02, 0), 0.06, 0.04, 0.5, (0.8, 0.8, 0.75), 0.4) for e in (-1, 1)]
        ang = 0.16; ex, zu, yo = Mh[:3, 0], Mh[:3, 2], -Mh[:3, 1]; es = hb_u(yo * math.cos(ang) - zu * math.sin(ang)); en = hb_u(yo * math.sin(ang) + zu * math.cos(ang)); L = hd + 0.95; W = hw + 0.8; top = hb_P(Mh, (0, hd / 2 + 0.4, 2.1 + 0.24)) + en * 0.05
        for k in range(4): p = top + ex * (-hw / 2 + 0.08 + k * (hw - 0.16) / 3); H.bar('wood', p, p + es * (L - 0.03), 0.055, 0.1, H.jit(HB_GREYWOOD), 0, en)
        for y in (0.15, L / 2, L - 0.15): p = top + es * y + en * 0.067; H.bar('wood', p - ex * (W / 2 - 0.03), p + ex * (W / 2 - 0.03), 0.05, 0.035, HB_GREYWOOD, 0, en)
        hb_sheets(H, top - ex * (W / 2) + en * 0.095, ex, es, en, W, L, HB_ZINC, 0.45, purl=(0.15, L / 2, L - 0.15)); p = top + es * (L - 0.02); H.bar('paint', p - ex * (W / 2), p + ex * (W / 2), 0.022, 0.12, (0.8, 0.8, 0.75), 0.4)
        drops.append(tuple(hb_P(Mh, (0.95, -hd / 2 - 0.05, 2.0))) + (1,)); hb_pot(H, hb_P(Mh, (-0.75, -hd / 2 - 0.35, 0)), 0.17, 0.3, (0.52, 0.26, 0.16), 'strap', 9)
        _clutter(s, 8.9, -3.6, [('Barrel_01', 0.0, 0.0, 0.0, {}), ('metal_jerrycan', 0.5, 0.6, 0.0, {})]); q = hb_P(M, (0.9, -1.75, 0)); _put('wooden_bucket_01', Vector((q[0], q[1], _gz(q[0], q[1], q[2]))), 0.4)

    def _hut(M, w, d, hf, hb, wall, front='open', board=None, trim=None):
        """a hut of posts and boards under a tin roof: w wide (x), d deep (y), its front at -y; hf, hb: the roof's height at front and back"""
        if FINE and _HB is not None:
            try: _HB.merge(_hut_fine(M, w, d, hf, hb, wall, front, board)); return
            except Exception: _ltb.print_exc()                                 # (then the plainer hut below stands there)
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
            if not _site_fine('shed', _shed_fine, s): _hut(s.M(15.5, 0.0, 0.0), 5.4, 3.8, 2.2, 3.0, _PEEL, 'door', None)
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
        if s and _site_fine('house', _house_fine, s): print('LIFE house built', flush=True)
        elif s:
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
        if s and _site_fine('tank', _tank_fine, s): print('LIFE tank built', flush=True)
        elif s:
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
                if _HB is not None: P_ = Vector(tuple(hb_onwire(a_, b_, (0, 1, 2)[int(abs(a_[0])) % 3], t, _gz)))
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
    # ---------------------------------------------------------------- the power line and the chevron plates as real surfaces (p38_place.py)
    if _HB is not None:
        try:
            PL = [tuple(p) for p in S.get('poles', [])]; H = HBMesh(7)
            if PL:
                hb_power(H, PL, _gz, [(d_['x'], d_['y']) for d_ in S['life'] if d_['k'] in ('shed', 'stall', 'tank', 'watch', 'works', 'shelter', 'viewpoint')])
                for q in _drops: hb_drop(H, PL, _gz, np.array(q[:3]), int(q[3]) if len(q) > 3 else 0)
                s_ = _sites.get('stall')
                if s_: hb_drop(H, PL, _gz, hb_P(np.array(s_.M(12.6, 0.0)), (-2.2, 1.2, 3.05)))
                _HB.merge(H); o_ = bpy.data.objects.get('wires')
                if o_: bpy.data.objects.remove(o_, do_unlink=True)                 # (p38's plain wires)
                S['poles'] = []; print('LIFE power line:', len(PL), 'poles,', H.quads, 'faces', flush=True)          # p90_area.py then sets out no smooth poles of its own
        except Exception:
            _ltb.print_exc()
        try:
            # p90_area.py stands flat plates 5 cm before a post; the same places are worked out here and a real sign put over each: folded aluminium with a rim,
            # two channels behind it, clamps round the post, bolts through its face, a cap on the post
            RT_ = S['route']; pts = []; H = HBMesh(8); ST = (0.52, 0.53, 0.53); fv = []; fu = []
            for i in range(2, len(RT_) - 3):
                h0, h1 = RT_[i - 2][3], RT_[i + 2][3]; turn = math.atan2(math.sin(h1 - h0), math.cos(h1 - h0)) / 20.0
                if abs(turn) < 0.0013 or i % 4: continue
                r_ = RT_[i]; fx, fy = math.cos(r_[3]), math.sin(r_[3]); lx, ly = -fy, fx; lat = 1.8 + (-1 if turn > 0 else 1) * 6.4; x = r_[0] + lx * lat; y = r_[1] + ly * lat; z = _gz(x, y, r_[2] - 1.2)
                M = np.eye(4); M[:3, 0] = (-lx, -ly, 0); M[:3, 1] = (fx, fy, 0); M[:3, 3] = (x, y, z); W_, H_ = 0.62, 0.77           # x: the driver's right, -y: toward him
                H.lathe('steel', M, [(0.0435, -0.3), (0.0435, 1.93), (0.05, 1.93), (0.05, 1.955), (0.02, 1.97), (1e-4, 1.972)], 16, ST, 0.26); H.lathe('stone', M, [(1e-4, 0.05), (0.13, 0.03), (0.17, -0.12)], 12, (0.5, 0.48, 0.44))
                Mp = M @ hb_T(0, -0.0575, 1.55); q = [hb_P(Mp, (sx * W_ / 2, -0.0035, sz * H_ / 2)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; fv.append(np.stack(q)); u_ = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]; fu.append(np.array([((1 - a) if turn > 0 else a, b) for a, b in u_]))
                H.box('steel', Mp, W_ - 0.002, 0.004, H_ - 0.002, (0.6, 0.61, 0.61), 0.1)
                for sx in (-1, 1): H.box('steel', Mp @ hb_T(sx * (W_ / 2 - 0.0015), 0.009, 0), 0.003, 0.022, H_, (0.6, 0.61, 0.61), 0.15); H.box('steel', Mp @ hb_T(0, 0.009, sx * (H_ / 2 - 0.0015)), W_, 0.022, 0.003, (0.6, 0.61, 0.61), 0.15)
                for sz in (-0.231, 0.231):
                    H.box('steel', Mp @ hb_T(0, 0.022, sz), W_ - 0.06, 0.03, 0.045, (0.55, 0.56, 0.56), 0.25)
                    for sx in (-1, 1): H.box('steel', M @ hb_T(sx * 0.052, 0.0, 1.55 + sz), 0.012, 0.11, 0.04, ST, 0.35); H.tube('steel', hb_P(M, [(sx * 0.052, -0.02, 1.55 + sz), (sx * 0.052, 0.075, 1.55 + sz)]), 0.006, 6, ST, 0.5)
                    H.box('steel', M @ hb_T(0, 0.05, 1.55 + sz), 0.13, 0.012, 0.04, ST, 0.35)
                    for sx in (-0.186, 0.186): H.lathe('steel', Mp @ hb_T(sx, -0.0035, sz) @ hb_R('X', math.pi / 2), [(0.017, 0), (0.017, 0.002), (0.010, 0.002), (0.010, 0.008), (1e-4, 0.009)], 8, (0.62, 0.62, 0.6), 0.4, False)
            if fv:
                px = hb_chevron_px(); im = bpy.data.images.new('hb_chevron', px.shape[1], px.shape[0], alpha=False); im.pixels[:] = px[::-1].ravel(); cp = os.path.join(OUT, 'hb_chevron.png'); im.filepath_raw = cp; im.file_format = 'PNG'; im.save()
                cm = bpy.data.materials.new('hb_chevron'); cm.use_nodes = True; ti = cm.node_tree.nodes.new('ShaderNodeTexImage'); ti.image = bpy.data.images.load(cp); pb = cm.node_tree.nodes['Principled BSDF']; cm.node_tree.links.new(ti.outputs['Color'], pb.inputs['Base Color']); pb.inputs['Roughness'].default_value = 0.42
                V = np.concatenate(fv); me = bpy.data.meshes.new('hb_chevron_faces'); me.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(range(k, k + 4)) for k in range(0, len(V), 4)]); ul = me.uv_layers.new(name='UVMap'); ul.data.foreach_set('uv', np.concatenate(fu).astype(np.float32).ravel()); me.materials.append(cm)
                scn.collection.objects.link(bpy.data.objects.new('hb_chevron_faces', me)); _HB.merge(H); print('LIFE signs over the flat plates:', len(fv), flush=True)
        except Exception:
            _ltb.print_exc()
        try:
            for o_ in hb_build(_HB, 'built'): pass
            print('LIFE built things as real surfaces:', _HB.quads, 'faces', {k: sum(len(f) for f in e['f']) for k, e in _HB.d.items()}, flush=True)
            if _lawn:                                                               # tufts of the scanned grass, cut short, among the lawn's own blades
                gc = sorted((c for c in bpy.data.collections if c.name.startswith(('v_grass_medium_02_', 'v_grass_bermuda_01_'))), key=lambda c: c.name)
                for k, c in enumerate(gc):
                    sub = _lawn[k::len(gc)]
                    if sub: scatter_points('lawn_%d' % k, c, sub)
                print('LIFE lawn', len(_lawn), 'tufts of', len(gc), 'plants', flush=True)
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
