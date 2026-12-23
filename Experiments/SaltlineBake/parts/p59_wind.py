# SALTLINE bake part: runs inside bake.py's namespace. Owner: the wind in everything that grows (path-traced frames and film).
# wind_time(t) (t in seconds) puts all plants where one breeze off the sea has them at that moment. Gusts travel over the land from the
# shore inland, so the grass bends in waves and neighbours do not move in step. Two things move: every plant leans downwind as a whole
# (its own lean, on the points it is set out by), and the shared meshes of palm crowns and big leaves flex, more toward the tips.
# Everything is measured from where it stands at t = 0, so a still frame is exactly as it was.
if not AREA_RUN:
    try:
        import numpy as _wn
        _wr = _wn.array([p[:2] for p in S['route']], _wn.float32); _wc = _wn.array(S.get('far', S['cam'])['pos'][:2], _wn.float32)
        _wi = int(_wn.argmin(((_wr - _wc) ** 2).sum(1))); _wi = min(max(_wi, 1), len(_wr) - 2); _wt = _wr[_wi + 1] - _wr[_wi - 1]; _wt = _wt / max(float(_wn.hypot(*_wt)), 1e-6)
        _wd = _wn.array([_wt[1], -_wt[0]]) + 0.35 * _wt; _wd = _wd / float(_wn.hypot(*_wd))              # off the sea (it lies to the left), a little along the road
        def _wind_kind(n_):
            """how far a kind leans in a gust (radians), how fast it trembles (Hz)"""
            if any(k_ in n_ for k_ in ('rock', 'boulder', 'coast', 'stone', 'stump', 'trunk', 'root', 'debris', 'dry_', 'coconuts', 'frond', 'climber', 'creeper')): return None
            if 'grass' in n_ or 'weed' in n_: return (0.13, 1.7)
            if 'palms' in n_: return (0.016, 0.33)
            if 'bamboo' in n_: return (0.04, 0.45)
            if 'tree_' in n_ or 'jacaranda' in n_ or 'pachira' in n_: return (0.011, 0.4)
            if any(k_ in n_ for k_ in ('banana', 'heliconia', 'treefern', 'pandanus')): return (0.03, 0.6)
            return (0.05, 1.1)
        _wp = []; _wm = []
        for _o in scn.objects:
            if not _o.name.startswith('pts_') or _o.type != 'MESH' or 'rot' not in _o.data.attributes: continue
            _k = _wind_kind(_o.name.lower())
            if not _k: continue
            _n = len(_o.data.vertices); _co = _wn.empty(_n * 3, _wn.float32); _o.data.vertices.foreach_get('co', _co); _co = _co.reshape(-1, 3)
            _r = _wn.empty(_n, _wn.float32); _o.data.attributes['rot'].data.foreach_get('value', _r)
            for _a in ('windX', 'windY'): _o.data.attributes.new(_a, 'FLOAT', 'POINT')
            _wp.append((_o, _k, _co[:, 0] * _wd[0] + _co[:, 1] * _wd[1], _co[:, 1] * _wd[0] - _co[:, 0] * _wd[1], _wn.modf(_wn.abs(_wn.sin(_co[:, 0] * 12.99 + _co[:, 1] * 78.23) * 43.7))[0] * 6.283, _r))
        def _wind_mesh(ob, amp, hz):
            me = ob.data; n = len(me.vertices); b = _wn.empty(n * 3, _wn.float32); me.vertices.foreach_get('co', b); b = b.reshape(-1, 3).copy()
            c = _wn.median(b[:, :2], axis=0); d = b[:, :2] - c; r = _wn.hypot(d[:, 0], d[:, 1]); R = max(float(_wn.percentile(r, 98)), 0.05); az = _wn.arctan2(d[:, 1], d[:, 0])
            _wm.append((me, b, (r / R) ** 1.8, az, d / _wn.maximum(r, 1e-4)[:, None], amp * R, hz, b[:, 2]))
        for _c in bpy.data.collections:
            for _o in _c.objects:
                if _o.type != 'MESH' or any(m_[0] == _o.data for m_ in _wm): continue
                if _o.name.startswith('fronds'): _wind_mesh(_o, 0.055, 0.55)
                elif _c.name.startswith('v3d_') and any(k_ in _c.name for k_ in ('banana', 'taro', 'heliconia', 'treefern', 'pandanus', 'bougain')): _wind_mesh(_o, 0.07, 0.8)
        def _gust(a_, c_, t):
            """the breeze at a place: 0.25 to about 1; it travels at 7 m/s"""
            s_ = a_ - 7.0 * t
            return 0.6 + 0.24 * _wn.sin(s_ * 0.105 + 0.6 * _wn.sin(c_ * 0.05)) + 0.16 * _wn.sin(s_ * 0.31 + c_ * 0.11 + 1.3)
        def _lean(k, a_, c_, ph, t):
            g = _gust(a_, c_, t); w = 6.2832 * k[1]
            return k[0] * g * (0.62 + 0.38 * _wn.sin(w * t + ph)), k[0] * 0.3 * g * _wn.sin(w * 0.77 * t + ph * 1.7)
        def _flex(m, t):
            me, b, q, az, u, A, hz, z = m; w = 6.2832 * hz
            up = A * q * (_wn.sin(w * t + az * 2.0 + 0.8 * _wn.sin(az * 5.0)) * 0.7 + 0.3 * _wn.sin(w * 2.3 * t + az * 7.0))
            sd = A * 0.6 * q * _wn.sin(w * 0.8 * t + az * 3.0 + 1.0) + A * 0.1 * q * _wn.sin(w * 5.1 * t + az * 23.0 + z * 9.0)
            return _wn.stack([-u[:, 1] * sd, u[:, 0] * sd, up], -1)
        _w0 = [_lean(k, a_, c_, ph, 0.0) for _, k, a_, c_, ph, _r in _wp]; _f0_ = [_flex(m, 0.0) for m in _wm]
        def wind_time(t):
            t = float(t)
            for (ob, k, a_, c_, ph, r), (d0, s0) in zip(_wp, _w0):
                d1, s1 = _lean(k, a_, c_, ph, t); d1 = d1 - d0; s1 = s1 - s0
                # leaning toward w is a turn about (-wy, wx); seen from the plant, which is itself turned by r
                ax = -_wd[1] * d1 - _wd[0] * s1; ay = _wd[0] * d1 - _wd[1] * s1; co, si = _wn.cos(r), _wn.sin(r)
                me = ob.data; me.attributes['windX'].data.foreach_set('value', (ax * co + ay * si).astype(_wn.float32)); me.attributes['windY'].data.foreach_set('value', (-ax * si + ay * co).astype(_wn.float32)); me.update(); ob.update_tag()
            for m, f0 in zip(_wm, _f0_):
                m[0].vertices.foreach_set('co', (m[1] + _flex(m, t) - f0).astype(_wn.float32).ravel()); m[0].update()
        _tw = time.time(); wind_time(1.0); _tw1 = time.time(); wind_time(float(os.environ.get('WIND_T', '0') or 0))          # (WIND_T: a still frame at that second of the breeze)
        print('PLANT wind: %d sorts of plant, %d places, %d flexing meshes with %d corners; a call takes %.2f s' % (len(_wp), sum(len(w_[2]) for w_ in _wp), len(_wm), sum(len(m_[1]) for m_ in _wm), _tw1 - _tw), flush=True)
    except Exception:
        import traceback; traceback.print_exc()
    mark('wind')
