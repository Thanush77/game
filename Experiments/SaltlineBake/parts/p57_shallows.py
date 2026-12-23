# SALTLINE bake part: runs inside bake.py's namespace. Owner: the sea near the shore (path-traced frames only).
#
# What stands here in real life: a tropical shore on a calm day. The land drops off a low bank into the sea; a few steps out the
# water lies over pale sand, knee to chest deep (clear turquoise, the sand's ripples and dark patches of weed and rock showing
# through it); some 25 m out a sand bar lifts the bottom again and the small swell trips on it: a broken line of white water that
# runs in as lace foam and dies in the lagoon; beyond the bar the bottom falls away and the water goes green, then the deep's blue.
# The swell's lines follow the shore, close up and steepen as they come in.
#
# How it is built: the land's own heights (the terrain is a 1 m grid) give, for every metre of sea, the way to the nearest land.
# From that way: the depth of water (the shelf's profile), the swell's phase (so the crests lie along the shore), its height, and
# where foam lies. All of it sits on a fine sheet of sea (1 m squares, really displaced) laid just over the coarse far sea, as
# values on its corners; the sea's material (p15_ocean.py) is extended here to read them. A corner without the values (the coarse
# far sea) is deep water without foam.
if DAY and not AREA_RUN and globals().get('_SEA_SHALLOWS'):
    try:
        import numpy as _np
        _bx = S['box']; _nx, _ny = S['grid']; _stp = (_bx[2] - _bx[0]) / max(1, _nx - 1)
        _co = _np.empty(len(terrain.data.vertices) * 3, _np.float32); terrain.data.vertices.foreach_get('co', _co); _co = _co.reshape(-1, 3)
        _Mw = _np.array(terrain.matrix_world, _np.float32); _co = _co @ _Mw[:3, :3].T + _Mw[:3, 3]
        _ti = _np.rint((_co[:, 0] - _bx[0]) / _stp).astype(_np.int64); _tj = _np.rint((_co[:, 1] - _bx[1]) / _stp).astype(_np.int64)
        _Ht = _np.full((_ny, _nx), -3.0, _np.float32); _ok = (_ti >= 0) & (_ti < _nx) & (_tj >= 0) & (_tj < _ny); _Ht[_tj[_ok], _ti[_ok]] = _co[_ok, 2]
        _k = max(1, int(round(_stp)))
        if _k > 1: _Ht = _np.repeat(_np.repeat(_Ht, _k, 0), _k, 1)
        _P = 110                                                    # the shore runs on past the ends of the stretch: its last row is carried out
        _H = _np.pad(_Ht, _P, mode='edge'); _GY, _GX = _H.shape; _gx0 = _bx[0] - _P; _gy0 = _bx[1] - _P
        _land = _H > 0.03
        # The shore a frame shows is not the terrain's alone: the scanned pieces of coast (slabs of rock and sand some tens of metres
        # long, set along the waterline) reach out over the water and ARE the shore there. Each one's own corners, set where the
        # frame sets it (p38_place.py: one piece of its file, turned and scaled), are dropped onto the map: where one stands above
        # the water, that is land.
        _nsc = 0
        try:
            _Hs = _np.full((_GY, _GX), -9.0, _np.float32); _byc = {}
            for _it in S['items']:
                if any(k_ in _it['m'] for k_ in ('coast', 'rock', 'boulder', 'stone')): _byc.setdefault(_it['m'], []).append(_it)
            for _m, _lst in _byc.items():
                _cols = sorted([c_ for c_ in bpy.data.collections if c_.name.startswith('v_%s_' % _m) and c_.name[len(_m) + 3:].isdigit()], key=lambda c_: int(c_.name.rsplit('_', 1)[1]))
                if not _cols and _m in protos: _cols = [protos[_m]]
                if not _cols: continue
                _vc = []
                for c_ in _cols:
                    _pp = []
                    for o_ in c_.all_objects:
                        if o_.type != 'MESH' or len(o_.data.vertices) == 0: continue
                        _v = _np.empty(len(o_.data.vertices) * 3, _np.float32); o_.data.vertices.foreach_get('co', _v); _v = _v.reshape(-1, 3)
                        _Mo = _np.array(o_.matrix_world, _np.float32); _pp.append(_v @ _Mo[:3, :3].T + _Mo[:3, 3])
                    _vc.append(_np.concatenate(_pp) if _pp else _np.zeros((0, 3), _np.float32))
                for _jn, _it in enumerate(_lst):
                    _v = _vc[(_jn * 7 + int(abs(_it['x']) * 13)) % len(_vc)]
                    if not len(_v): continue
                    _s = float(_it['s']); _cr = math.cos(_it['r']); _sr = math.sin(_it['r'])
                    _zz = _it['z'] + _s * _v[:, 2]
                    _xi = _np.rint(_it['x'] + _s * (_v[:, 0] * _cr - _v[:, 1] * _sr) - _gx0).astype(_np.int64); _yj = _np.rint(_it['y'] + _s * (_v[:, 0] * _sr + _v[:, 1] * _cr) - _gy0).astype(_np.int64)
                    _okv = (_zz > 0.06) & (_xi >= 0) & (_xi < _GX) & (_yj >= 0) & (_yj < _GY)
                    if _okv.any(): _np.maximum.at(_Hs, (_yj[_okv], _xi[_okv]), _zz[_okv]); _nsc += 1
            _sl = _Hs > 0.06
            _g1 = _sl.copy(); _g1[1:, :] |= _sl[:-1, :]; _g1[:-1, :] |= _sl[1:, :]; _g1[:, 1:] |= _sl[:, :-1]; _g1[:, :-1] |= _sl[:, 1:]          # close the gaps between corners
            _e1 = _g1.copy(); _e1[1:, :] &= _g1[:-1, :]; _e1[:-1, :] &= _g1[1:, :]; _e1[:, 1:] &= _g1[:, :-1]; _e1[:, :-1] &= _g1[:, 1:]
            _sl = _sl | _e1
            print('SEA shore pieces:', _nsc, 'scanned pieces stand in or by the water; they add', int((_sl & ~_land).sum()), 'm2 of land to the terrain\'s', int(_land.sum()), flush=True)
            _land = _land | _sl
        except Exception:
            import traceback; traceback.print_exc()
        # ---- the way to the nearest land, exactly (rows first, then the columns within 100 m)
        _idx = _np.broadcast_to(_np.arange(_GX, dtype=_np.int64)[None, :], (_GY, _GX))
        _lf = _np.maximum.accumulate(_np.where(_land, _idx, -10 ** 6), axis=1); _rt = _np.minimum.accumulate(_np.where(_land, _idx, 10 ** 6)[:, ::-1], axis=1)[:, ::-1]
        _g = _np.minimum(_idx - _lf, _rt - _idx).clip(0, 400).astype(_np.float32); _g2 = _g * _g; _d2 = _g2.copy()
        for _dy in range(1, 101):
            _d2[_dy:, :] = _np.minimum(_d2[_dy:, :], _g2[:-_dy, :] + _dy * _dy); _d2[:-_dy, :] = _np.minimum(_d2[:-_dy, :], _g2[_dy:, :] + _dy * _dy)
        _d = _np.sqrt(_d2).clip(0, 120)
        # ... and how far inside the land a corner is (only the first few metres matter: the sheet tucks under the bank)
        _sea = ~_land
        _lf = _np.maximum.accumulate(_np.where(_sea, _idx, -10 ** 6), axis=1); _rt = _np.minimum.accumulate(_np.where(_sea, _idx, 10 ** 6)[:, ::-1], axis=1)[:, ::-1]
        _g = _np.minimum(_idx - _lf, _rt - _idx).clip(0, 50).astype(_np.float32); _g2 = _g * _g; _i2 = _g2.copy()
        for _dy in range(1, 16):
            _i2[_dy:, :] = _np.minimum(_i2[_dy:, :], _g2[:-_dy, :] + _dy * _dy); _i2[:-_dy, :] = _np.minimum(_i2[:-_dy, :], _g2[_dy:, :] + _dy * _dy)
        _din = _np.sqrt(_i2)
        def _blur(a_):
            for _r in range(2):
                a_ = (a_ + _np.roll(a_, 1, 0) + _np.roll(a_, -1, 0) + _np.roll(a_, 2, 0) + _np.roll(a_, -2, 0)) / 5.0
                a_ = (a_ + _np.roll(a_, 1, 1) + _np.roll(a_, -1, 1) + _np.roll(a_, 2, 1) + _np.roll(a_, -2, 1)) / 5.0
            return a_
        _ds = _np.where(_land, 0.0, _blur(_d))                      # smooth: the swell's lines follow it
        _X = (_gx0 + _np.arange(_GX, dtype=_np.float64))[None, :] * _np.ones((_GY, 1)); _Y = (_gy0 + _np.arange(_GY, dtype=_np.float64))[:, None] * _np.ones((1, _GX))
        def _sn(seed, scale):
            # a smooth wandering value in about -1..1 over the map (a handful of long waves in turned directions)
            _rs = _np.random.RandomState(seed); out = _np.zeros_like(_X)
            for _q in range(6):
                th = _rs.uniform(0, 6.2832); f = scale * (0.7 + 0.5 * _q) * _rs.uniform(0.8, 1.25)
                out += _np.sin((_X * math.cos(th) + _Y * math.sin(th)) * f + _rs.uniform(0, 6.2832)) / (1.0 + 0.35 * _q)
            return out / 2.6
        _n1 = _sn(11, 0.045); _n2 = _sn(23, 0.09); _n3 = _sn(37, 0.021); _n4 = _sn(51, 0.33)
        _n5 = _sn(61, 0.2); _n6 = _sn(71, 0.45)
        def _ss(a_, b_, x_):
            t_ = _np.clip((x_ - a_) / (b_ - a_), 0.0, 1.0); return t_ * t_ * (3 - 2 * t_)
        # ---- the shelf: lagoon, bar, drop-off (the bar wanders a few metres in and out along the shore)
        _SHELF = float(os.environ.get('SEA_SHELF', '1.0'))
        _dw = _ds + 4.0 * _n3 * _ss(8, 20, _ds)
        _dep = _np.interp(_dw, [0, 3, 8, 17, 26, 31, 38, 50, 70, 85, 95], [0.0, 0.55, 1.1, 1.5, 0.75, 1.6, 3.0, 6.0, 14.0, 24.0, 30.0]).astype(_np.float32) * _SHELF
        _dep = _np.clip(_dep * (1.0 + 0.18 * _n2), 0.0, 30.0)
        # ---- the swell: crests where _gph is a whole number; they stand at about 2, 12.6, 25.3 (the bar), 40, 58, 79 m out
        _gph0 = _np.log(1.0 + 0.17 * _ds / 9.5) / 0.17 - 0.2 + (0.20 * _n1 + 0.10 * _n5 + 0.035 * _n6) * _ss(1.0, 9.0, _ds)      # (the lines wander: no crest is a ruled stripe)
        _TW = 5.0; _lump = _np.random.RandomState(9).rand(*_ds.shape)
        def _surf(_t):
            # the sea's height and its white water at _t seconds (0: the still picture)
            _gph = _gph0 + _t / _TW                                    # the crests run in: one every _TW seconds, some 2.5 m/s over the bar
            _ph = 6.2832 * _gph
            _lean = 0.75 * _np.exp(-((_ds - 24.0) / 9.0) ** 2) + 0.35 * _np.exp(-(_ds / 5.0) ** 2)       # the face toward the shore steepens where it is about to break
            _th = _ph - _lean * (1.0 - _np.cos(_ph))
            _pk = 1.3 + 3.2 * _np.exp(-_ds / 22.0)
            _c = (0.5 + 0.5 * _np.cos(_th)) ** _pk
            _amp = (0.20 + 0.78 * _np.exp(-((_ds - 26.5) / 6.0) ** 2) + 0.24 * _np.exp(-((_ds - 13.0) / 4.0) ** 2) + 0.10 * _np.exp(-((_ds - 2.0) / 2.5) ** 2)) * (1.0 - _ss(62.0, 93.0, _ds)) * (0.72 + 0.4 * _n3 + 0.12 * _n2).clip(0.3, 1.4)
            _amp *= float(os.environ.get('SEA_SWELL', '1.0'))
            _z = 0.012 + _amp * _c + 0.035 * _n4 * _ss(0.5, 4.0, _ds) * (1.0 - _ss(62.0, 93.0, _ds)) + 0.035
            _z = _np.where(_land, 0.012, _z) + 0.075 * math.sin(6.2832 * _t / _TW) * _np.exp(-_np.where(_land, 0.0, _ds) / 6.0)          # the wash runs up the sand and back
            # ---- foam (0 none .. 1 solid white): on the breaking crest over the bar and behind it, on the bore in the lagoon, where the
            # sea meets the land, drifting in streaks; torn along the shore so no line of it is unbroken
            # A broken wave's white water has a front and a tail: solid white at the crest, thinning to lace over some metres on the side
            # it came from (seaward). `_v` is how far behind a crest a corner lies, in wavelengths. Each line is torn into stretches of
            # ten to thirty metres: a swell never breaks along its whole length at once.
            _torn = _ss(-0.25, 0.35, _n2 + 0.6 * _n1); _tornA = _ss(-0.12, 0.22, _n5 + 0.45 * _n6); _tornB = _ss(-0.15, 0.3, _n2 + 0.7 * _n6); _tornC = _ss(0.18, 0.5, 0.6 * _n5 - 0.5 * _n1 + 0.3 * _n6)
            _v = _gph - _np.floor(_gph)
            _tail = lambda k_: _np.exp(-_v / k_) + _np.exp(-(1.0 - _v) / 0.035)             # (the second term: the crest's own front, a hand's width ahead of it)
            _crest = _ss(0.55, 0.92, _c)
            # (Seen from a road the water lies at a glancing angle: foam that covers half the surface reads as one white sheet. So the
            # white is kept to the crests and a short tail, a good half of every line is unbroken green water, and between the lines
            # the lagoon is clear but for a few trailing streaks. Tried in a flat preview of these same formulas first.)
            _bar = _np.exp(-((_ds - 24.5) / 6.5) ** 2)
            _F = _bar * _ss(-0.02, 0.28, _n5 + 0.45 * _n6 + 0.35 * _n1) * 1.25 * _tail(0.20)                                   # the bar's breaker: a white front, some two metres of lace
            _F += _bar * 0.42 * _tornA * _ss(-0.1, 0.5, _n6 - 0.5 * _n2) * _tail(0.5)                                            # patches of old lace left behind it
            _F += _np.exp(-((_ds - 12.0) / 4.0) ** 2) * _ss(0.0, 0.32, _n2 + 0.7 * _n6) * 0.8 * _tail(0.12)                     # the reformed wave's bore in the lagoon
            _F += 0.20 * _ss(0.72, 0.98, 0.5 + 0.5 * _np.sin(1.1 * _ds + 4.0 * _n1 + 3.0 * _n5 + 2.0 * _n6)) * _np.exp(-((_ds - 15.0) / 7.0) ** 2) * _ss(-0.2, 0.4, _n5 - 0.4 * _n2)   # thin streaks trailing between them
            _F += _np.exp(-((_ds - 40.0) / 5.5) ** 2) * _tornC * 0.7 * _tail(0.08)                                               # the outer swell feathering here and there
            _wd = (1.0 + 0.35 * math.sin(6.2832 * _t / _TW)) * (1.0 + 1.6 * _ss(-0.3, 0.5, _n5 + 0.5 * _n6))                                                                    # the shore break: a hand's width here, two strides there
            _F += (0.58 + 0.42 * _tornB) * _np.exp(-((_ds - 0.5) / _wd) ** 2) + 0.38 * _tornB * _np.exp(-(_ds / 4.0) ** 2) * _ss(-0.2, 0.4, _n6 + 0.4 * _n2)
            _F += 0.13 * _ss(0.75, 0.98, 0.5 + 0.5 * _np.sin(0.55 * _ds + 3.0 * _n1 + 2.0 * _n3 + 1.5 * _n5)) * _np.exp(-((_ds - 38.0) / 12.0) ** 2)   # streaks drifting out past the bar
            # white water stands: a broken crest is a tumbling roll a hand or two higher than the green water beside it, lumpy
            _z = _np.where(_land, _z, _z + 0.30 * _np.clip(_F, 0, 1) ** 2 * (_bar + 0.4 * _np.exp(-((_ds - 12.0) / 4.0) ** 2)) * (0.6 + 0.8 * _lump))
            return _z, _F
        _z, _F = _surf(0.0); _Fc = _np.zeros_like(_F)
        _torn = _ss(-0.25, 0.35, _n2 + 0.6 * _n1)                     # (the rocks' collars below use it)
        # rocks standing in the water wear a collar of foam
        _nr = 0
        for _it in S['items']:
            if not any(k_ in _it['m'] for k_ in ('coast', 'rock', 'boulder')): continue
            _ci = int(round(_it['x'] - _gx0)); _cj = int(round(_it['y'] - _gy0))
            if not (6 <= _ci < _GX - 6 and 6 <= _cj < _GY - 6): continue
            if _land[_cj, _ci] and _din[_cj, _ci] > 1.5: continue                     # well up the land
            if _ds[_cj, _ci] > 45 or _it['z'] < -3.0: continue
            _rr = min(5.0, 1.4 + 1.6 * float(_it.get('s', 1.0)))
            _sl = (slice(_cj - 6, _cj + 7), slice(_ci - 6, _ci + 7))
            _r2 = (_X[_sl] - _it['x']) ** 2 + (_Y[_sl] - _it['y']) ** 2
            _Fc[_sl] += 0.7 * _np.exp(-_r2 / (_rr * _rr)) * (0.5 + 0.5 * _torn[_sl]); _nr += 1
        _F = _np.where(_land, 0.0, _np.clip(_F + _Fc, 0.0, 1.0)) * float(os.environ.get('SEA_FOAM', '1.0'))
        # ---- the fine sheet: every square with a corner within 95 m of the land (and not more than 3 m inside it)
        _keep = (_d <= 95.0) & (_din <= 3.0)
        _keep[0, :] = _keep[-1, :] = False; _keep[:, 0] = _keep[:, -1] = False
        _qk = _keep[:-1, :-1] | _keep[1:, :-1] | _keep[:-1, 1:] | _keep[1:, 1:]
        _jj, _ii = _np.nonzero(_qk); _id = _jj * _GX + _ii
        _quads = _np.stack([_id, _id + 1, _id + _GX + 1, _id + _GX], -1)
        _used, _inv = _np.unique(_quads.ravel(), return_inverse=True); _quads = _inv.reshape(-1, 4)
        _vx = _X.ravel()[_used]; _vy = _Y.ravel()[_used]; _vz = _z.ravel()[_used]
        # (the far edge of the sheet settles onto the coarse sea: no step where one hands over to the other)
        _fm = bpy.data.meshes.new('sea_fine'); _fm.from_pydata(_np.stack([_vx, _vy, _vz], -1).tolist(), [], _quads.tolist()); _fm.update()
        _a1 = _fm.attributes.new('sea_shallow', 'FLOAT', 'POINT'); _a1.data.foreach_set('value', (1.0 - _dep.ravel()[_used] / 30.0).astype(_np.float32))
        _a2 = _fm.attributes.new('sea_foam', 'FLOAT', 'POINT'); _a2.data.foreach_set('value', _F.ravel()[_used].astype(_np.float32))
        _fo = bpy.data.objects.new('sea_fine', _fm); scn.collection.objects.link(_fo); _fm.materials.append(sea.data.materials[0])
        for _p in _fm.polygons: _p.use_smooth = True
        print('SEA sheet:', len(_fm.vertices), 'corners', len(_fm.polygons), 'squares; land corners', int(_land.sum()), 'of', _land.size,
              '; water under 2 m:', int(((_dep < 2.0) & ~_land & _keep).sum()), '; foam over 0.3:', int((_F > 0.3).sum()), '; rocks with a collar:', _nr,
              '; swell to', round(float(_z.max()), 2), 'm ; terrain step', round(_stp, 2), flush=True)

        # ---- the material: what the eye gets back from the water is the bottom's colour, less what the water took on the way down
        # and up (red first, then green: so sand turns aqua, turquoise, green-blue with depth), plus the water's own blue; foam on top
        _mt = sea.data.materials[0]; _nt = _mt.node_tree; _N = _nt.nodes; _L = _nt.links; _pb = _N['Principled BSDF']
        def _M(op, a_=None, b_=None, c_=None):
            n_ = _N.new('ShaderNodeMath'); n_.operation = op
            for k_, v_ in enumerate((a_, b_, c_)):
                if v_ is None: continue
                if isinstance(v_, (int, float)): n_.inputs[k_].default_value = v_
                else: _L.new(v_, n_.inputs[k_])
            return n_.outputs[0]
        def _MR(v_, a_, b_, c_=0.0, d_=1.0, smooth=False):
            n_ = _N.new('ShaderNodeMapRange')
            if smooth: n_.interpolation_type = 'SMOOTHSTEP'
            for k_, w_ in enumerate((v_, a_, b_, c_, d_)):
                if isinstance(w_, (int, float)): n_.inputs[k_].default_value = w_
                else: _L.new(w_, n_.inputs[k_])
            return n_.outputs[0]
        def _VM(op, a_, b_=None):
            n_ = _N.new('ShaderNodeVectorMath'); n_.operation = op
            for k_, v_ in enumerate((a_, b_)):
                if v_ is None: continue
                if isinstance(v_, tuple): n_.inputs[k_].default_value = v_
                else: _L.new(v_, n_.inputs[k_])
            return n_
        def _noise(scale, detail, vec):
            n_ = _N.new('ShaderNodeTexNoise'); n_.inputs['Scale'].default_value = scale; n_.inputs['Detail'].default_value = detail; _L.new(vec, n_.inputs['Vector']); return n_
        _geo = _N.new('ShaderNodeNewGeometry'); _pos = _geo.outputs['Position']
        _as = _N.new('ShaderNodeAttribute'); _as.attribute_name = 'sea_shallow'
        _af = _N.new('ShaderNodeAttribute'); _af.attribute_name = 'sea_foam'
        _depn = _M('MULTIPLY', _M('SUBTRACT', 1.0, _as.outputs['Fac']), 30.0)               # metres of water (30 where a corner carries nothing)
        # the bottom: pale sand, rippled; dark patches of weed and rock, some tens of metres across and smaller ones in them
        _pn = _noise(0.045, 3.0, _pos); _pn2 = _noise(0.33, 4.0, _pos)
        _pat = _M('MAXIMUM', _MR(_pn.outputs['Fac'], 0.50, 0.60, 0.0, 1.0, True), _M('MULTIPLY', _MR(_pn2.outputs['Fac'], 0.56, 0.66, 0.0, 1.0, True), 0.8))
        _rp = _noise(1.4, 4.0, _pos)
        _sand = _N.new('ShaderNodeRGB'); _sand.outputs[0].default_value = (0.60, 0.52, 0.39, 1)
        _weed = _N.new('ShaderNodeRGB'); _weed.outputs[0].default_value = (0.05, 0.065, 0.04, 1)
        _bot = mix(_nt, _pat, _sand.outputs[0], _weed.outputs[0])
        _bots = _VM('SCALE', _bot); _L.new(_MR(_rp.outputs['Fac'], 0.3, 0.7, 0.8, 1.14), _bots.inputs['Scale'])
        _path = 2.3                                                                           # down and back up, a little aslant
        _T = _N.new('ShaderNodeCombineXYZ')
        for k_, a_ in enumerate((0.42, 0.075, 0.034)): _L.new(_M('EXPONENT', _M('MULTIPLY', _depn, -a_ * _path)), _T.inputs[k_])
        _deepc = (0.010, 0.085, 0.118)
        _c1 = _VM('MULTIPLY', _bots.outputs[0], _T.outputs[0])
        _c2 = _VM('MULTIPLY', _VM('SUBTRACT', (1.0, 1.0, 1.0), _T.outputs[0]).outputs[0], _deepc)
        _wc = _VM('ADD', _c1.outputs[0], _c2.outputs[0]).outputs[0]
        # foam: a net of white (the cells' walls) that thickens to a sheet as the amount grows; its pattern drifts, so no two metres match
        _A = _af.outputs['Fac']
        _wn = _noise(0.9, 2.0, _pos); _wo = _VM('SCALE', _VM('SUBTRACT', _wn.outputs['Color'], (0.5, 0.5, 0.5)).outputs[0]); _wo.inputs['Scale'].default_value = 0.9
        _wv = _VM('ADD', _pos, _wo.outputs[0])
        _vo = _N.new('ShaderNodeTexVoronoi'); _vo.feature = 'DISTANCE_TO_EDGE'; _vo.inputs['Scale'].default_value = 1.7; _L.new(_wv.outputs[0], _vo.inputs['Vector'])
        _vo2 = _N.new('ShaderNodeTexVoronoi'); _vo2.feature = 'DISTANCE_TO_EDGE'; _vo2.inputs['Scale'].default_value = 5.5; _L.new(_wv.outputs[0], _vo2.inputs['Vector'])
        _e = _M('MINIMUM', _vo.outputs['Distance'], _M('ADD', _vo2.outputs['Distance'], 0.06))
        _hi = _M('MULTIPLY', _M('POWER', _A, 1.35), 0.42)
        _lace = _M('SUBTRACT', 1.0, _MR(_e, _M('SUBTRACT', _hi, 0.035), _hi, 0.0, 1.0, True))
        _mask = _M('MAXIMUM', _M('MULTIPLY', _lace, _MR(_A, 0.03, 0.14, 0.0, 1.0, True)), _MR(_A, 0.72, 0.98, 0.0, 1.0, True))
        _mask = _M('MULTIPLY', _mask, _MR(_A, 0.08, 0.55, 0.45, 1.0, True))                    # old foam is thin: the water shows through it
        _fwn = _noise(7.0, 3.0, _pos)
        _fw = _N.new('ShaderNodeRGB'); _fw.outputs[0].default_value = (0.80, 0.83, 0.83, 1)
        _fws = _VM('SCALE', _fw.outputs[0]); _fwb = _noise(1.3, 4.0, _pos); _L.new(_M('MULTIPLY', _MR(_fwn.outputs['Fac'], 0.3, 0.7, 0.84, 1.06), _MR(_fwb.outputs['Fac'], 0.32, 0.62, 0.66, 1.0, True)), _fws.inputs['Scale'])      # (froth tumbles: hollows in it are blue-grey, not white)
        _cm = mix(_nt, _mask, _wc, _fws.outputs[0])
        _L.new(_cm, _pb.inputs['Base Color'])
        _L.new(_MR(_mask, 0.0, 1.0, 0.055, 0.62), _pb.inputs['Roughness'])
        try:                                                    # froth has a grain and an edge: it takes part in the surface's own bump
            _bmp = next(n_ for n_ in _N if n_.bl_idname == 'ShaderNodeBump'); _ho = _bmp.inputs['Height'].links[0].from_socket
            _fh = _M('MULTIPLY', _mask, _M('ADD', _MR(_fwn.outputs['Fac'], 0.3, 0.7, 0.05, 0.3), _MR(_fwb.outputs['Fac'], 0.3, 0.7, 0.0, 0.8))); _L.new(_M('ADD', _ho, _fh), _bmp.inputs['Height'])
        except Exception:
            import traceback; traceback.print_exc()
        if os.environ.get('SEA_DEBUG') == '1':            # the sea in its plain colours (no light, no sky in it), and the map as a picture
            _em = _N.new('ShaderNodeEmission'); _L.new(_cm, _em.inputs['Color']); _out = next(n_ for n_ in _N if n_.bl_idname == 'ShaderNodeOutputMaterial'); _L.new(_em.outputs[0], _out.inputs['Surface'])
            _dbg = bpy.data.images.new('sea_depth_dbg', _GX, _GY); _p8 = _np.zeros((_GY, _GX, 4), _np.float32)
            _p8[..., 0] = _np.clip(_dep / 8.0, 0, 1); _p8[..., 1] = _np.where(_land, 0.6, _np.clip(_z * 1.5, 0, 1)); _p8[..., 2] = _F; _p8[..., 3] = 1
            _dbg.pixels.foreach_set(_p8.ravel()); _dbg.filepath_raw = os.path.join(OUT, 'sea_depth.png'); _dbg.file_format = 'PNG'; _dbg.save()
        print('SEA material: bottom through the water, foam net', flush=True)

        # ---- wet sand. Where the last waves ran up, the beach is dark and shines like glass for a few strides above the water's
        # edge, drying upward in a ragged line; the wash leaves a thin line of foam at its highest reach and lace below it. The
        # ground's own picture belongs to another part, so this is a film laid a finger above the sand, on the sand's own corners
        # (so it never cuts through it): dark, mirror-smooth, clear where the sand is dry. Keyed on the way from the waterline.
        try:
            _ny2, _nx2 = _Ht.shape if _k == 1 else (_ny, _nx)
            _Hraw = _Ht if _k == 1 else _Ht[::_k, ::_k]
            _dn = _din[_P:_P + _ny2 * _k:_k, _P:_P + _nx2 * _k:_k]; _lnd = _land[_P:_P + _ny2 * _k:_k, _P:_P + _nx2 * _k:_k]
            _wetn = (_dn <= 13.0) & (_Hraw > -0.6) & (_Hraw < 1.6)
            _wq = _wetn[:-1, :-1] | _wetn[1:, :-1] | _wetn[:-1, 1:] | _wetn[1:, 1:]
            _jw, _iw = _np.nonzero(_wq); _pid = _jw * _nx2 + _iw
            _tris = _np.concatenate([_np.stack([_pid, _pid + 1, _pid + _nx2 + 1], -1), _np.stack([_pid, _pid + _nx2 + 1, _pid + _nx2], -1)])       # the terrain's own two triangles a square
            _uw, _iv = _np.unique(_tris.ravel(), return_inverse=True); _tris = _iv.reshape(-1, 3)
            _wx = (_bx[0] + (_uw % _nx2) * _stp).astype(_np.float64); _wy = (_bx[1] + (_uw // _nx2) * _stp).astype(_np.float64); _wz = _Hraw.ravel()[_uw] + 0.015
            _wm = bpy.data.meshes.new('sea_wetsand'); _wm.from_pydata(_np.stack([_wx, _wy, _wz], -1).tolist(), [], _tris.tolist()); _wm.update()
            _aw = _wm.attributes.new('wet_d', 'FLOAT', 'POINT'); _aw.data.foreach_set('value', _np.where(_lnd, _dn, 0.0).ravel()[_uw].astype(_np.float32))
            for _p in _wm.polygons: _p.use_smooth = True
            _wmat = bpy.data.materials.new('sea_wetsand'); _wmat.use_nodes = True; _nt = _wmat.node_tree; _N = _nt.nodes; _L = _nt.links; _wb = _N['Principled BSDF']
            _geo = _N.new('ShaderNodeNewGeometry'); _pos = _geo.outputs['Position']
            _wa = _N.new('ShaderNodeAttribute'); _wa.attribute_name = 'wet_d'
            _wn1 = _noise(0.35, 4.0, _pos); _wn2 = _noise(2.2, 3.0, _pos)
            _reach = float(os.environ.get('SEA_WET', '7.5'))                         # how far up the sand the last big wash went, metres
            _dd = _M('ADD', _wa.outputs['Fac'], _M('ADD', _M('MULTIPLY', _M('SUBTRACT', _wn1.outputs['Fac'], 0.5), 5.0), _M('MULTIPLY', _M('SUBTRACT', _wn2.outputs['Fac'], 0.5), 0.8)))
            _wash = _N.new('ShaderNodeValue'); _wash.outputs[0].default_value = 0.0; globals()['_SEA_WASH'] = _wash; _dd = _M('SUBTRACT', _dd, _wash.outputs[0])      # (the wash's reach moves with sea_time)
            _wet = _M('SUBTRACT', 1.0, _MR(_dd, _reach * 0.45, _reach, 0.0, 1.0, True))                # 1 at the water, 0 where the sand is dry
            _sheen = _M('SUBTRACT', 1.0, _MR(_dd, 0.0, _reach * 0.55, 0.0, 1.0, True))                 # the part still holding water on top
            # the wash's own foam: a thin line at its reach, lace below it near the water
            _vw = _N.new('ShaderNodeTexVoronoi'); _vw.feature = 'DISTANCE_TO_EDGE'; _vw.inputs['Scale'].default_value = 2.4; _L.new(_pos, _vw.inputs['Vector'])
            _line = _M('MULTIPLY', _M('SUBTRACT', 1.0, _MR(_M('ABSOLUTE', _M('SUBTRACT', _dd, _reach * 0.36)), 0.0, 0.22, 0.0, 1.0, True)), _MR(_wn2.outputs['Fac'], 0.35, 0.6, 0.0, 1.0, True))
            _lace2 = _M('MULTIPLY', _M('SUBTRACT', 1.0, _MR(_vw.outputs['Distance'], 0.02, 0.07, 0.0, 1.0, True)), _M('SUBTRACT', 1.0, _MR(_dd, 0.3, 2.6, 0.0, 1.0, True)))
            _fo2 = _M('MINIMUM', _M('ADD', _line, _M('MULTIPLY', _lace2, 0.85)), 1.0)
            _dk = _N.new('ShaderNodeRGB'); _dk.outputs[0].default_value = (0.13, 0.108, 0.082, 1)
            _wh = _N.new('ShaderNodeRGB'); _wh.outputs[0].default_value = (0.80, 0.82, 0.82, 1)
            _L.new(mix(_nt, _fo2, _dk.outputs[0], _wh.outputs[0]), _wb.inputs['Base Color'])
            _L.new(_M('MAXIMUM', _M('MAXIMUM', _M('MULTIPLY', _wet, float(os.environ.get('SEA_WET_DARK', '0.62'))), _M('MULTIPLY', _sheen, 0.93)), _fo2), _wb.inputs['Alpha'])
            _L.new(_M('MAXIMUM', _MR(_sheen, 0.0, 1.0, 0.34, 0.035), _M('MULTIPLY', _fo2, 0.6)), _wb.inputs['Roughness'])
            _wm.materials.append(_wmat)
            _wo_ = bpy.data.objects.new('sea_wetsand', _wm); scn.collection.objects.link(_wo_)
            try: _wo_.visible_shadow = False
            except Exception: pass
            print('SEA wet sand:', len(_wm.polygons), 'triangles on the sand\'s own corners, a wash of', _reach, 'm', flush=True)
        except Exception:
            import traceback; traceback.print_exc()
    except Exception:
        import traceback; traceback.print_exc()
    # ---------------------------------------------------------------- the sea in time: sea_time(t) moves what stands here to t seconds,
    # in place (corners and values rewritten, no new objects). t = 0 is the still picture. The film loop calls it before each frame.
    try:
        _SEA_CO = _np.stack([_vx, _vy, _vz], -1).astype(_np.float32); _SEA_FOAM_K = float(os.environ.get('SEA_FOAM', '1.0')); _SEA_FLOAT = None
        def sea_time(t):
            global _SEA_FLOAT
            z, F = _surf(float(t)); F = _np.where(_land, 0.0, _np.clip(F + _Fc, 0.0, 1.0)) * _SEA_FOAM_K
            co = _SEA_CO.copy(); co[:, 2] = z.ravel()[_used]
            me = _fo.data; me.vertices.foreach_set('co', co.ravel()); me.attributes['sea_foam'].data.foreach_set('value', F.ravel()[_used].astype(_np.float32)); me.update()
            if globals().get('_SEA_WASH'): _SEA_WASH.outputs[0].default_value = 1.6 * math.sin(6.2832 * t / _TW)
            for f in globals().get('_SEA_DRIFT', []): f(float(t))
            # buoys and trap markers ride the water under them
            if _SEA_FLOAT is None:
                _SEA_FLOAT = []
                for nm in ('sea_buoys', 'sea_buoy_poles', 'sea_buoy_flags'):
                    o = bpy.data.objects.get(nm)
                    if not o or not len(o.data.vertices): continue
                    c = _np.empty(len(o.data.vertices) * 3, _np.float32); o.data.vertices.foreach_get('co', c); c = c.reshape(-1, 3)
                    jj = _np.clip(_np.rint(c[:, 1] - _gy0).astype(int), 0, _GY - 1); ii = _np.clip(_np.rint(c[:, 0] - _gx0).astype(int), 0, _GX - 1); _SEA_FLOAT.append((o, c, jj, ii))
            z0 = _z
            for o, c, jj, ii in _SEA_FLOAT:
                q = c.copy(); q[:, 2] += 0.8 * _bl_t(z - z0)[jj, ii]; o.data.vertices.foreach_set('co', q.ravel()); o.data.update()
        def _bl_t(a):
            for ax in (0, 1): a = (a + _np.roll(a, 1, ax) + _np.roll(a, -1, ax)) / 3.0
            return a
        # (parts that run later use names like _z and _n1 for things of their own: these functions keep the names as they stand here)
        import types as _ty; _SEA_NS = dict(globals())
        for _fn in ('_ss', '_bl_t', '_surf', 'sea_time'): _SEA_NS[_fn] = _ty.FunctionType(globals()[_fn].__code__, _SEA_NS, _fn, globals()[_fn].__defaults__)
        sea_time = _SEA_NS['sea_time']
        import time as _tm; _t0 = _tm.time(); sea_time(1.7); sea_time(0.0); print('SEA time: sea_time(t) ready, %.2f s a call' % ((_tm.time() - _t0) / 2), flush=True)
        if float(os.environ.get('SEA_T', '0') or 0): sea_time(float(os.environ['SEA_T']))              # a still at another moment
    except Exception:
        import traceback; traceback.print_exc()
    mark('shallows')
