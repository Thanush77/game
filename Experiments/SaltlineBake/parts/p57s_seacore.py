# ---- the sea, second making (SEA_CORE, on unless 0). The sheet p57_shallows.py laid is replaced by one three times as fine whose
# water comes from sea_core.py: a swell and a wind sea from a real spectrum outside, waves that rise, throw a lip, tumble and run on
# as bores inside, the wash on the sand at its own moment, foam that is as much of the surface as the waves made. The material is
# p57's own; its net of foam becomes sea_core's picture, thin crests let light through, spray stands over breaking water.
if DAY and not AREA_RUN and globals().get('_SEA_SHALLOWS') and os.environ.get('SEA_CORE', '1') != '0':
    try:
        import sys as _sys, time as _tm; _sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() and __file__ else os.getcwd())
        for _pp in (os.environ.get('BAKE_DIR', ''), os.path.join(os.getcwd(), 'Experiments/SaltlineBake'), os.getcwd()): _sys.path.append(_pp)
        import sea_core as _sc
        _t0 = _tm.time(); _sq = int(os.environ.get('SEA_SQUARES', '3'))                 # squares to a metre
        _shr = _sc.Shore(_H, _land, float(_gx0), float(_gy0), _sc.open_sea()); _rk = []
        for _it in S['items']:
            if not any(k_ in _it['m'] for k_ in ('coast', 'rock', 'boulder')): continue
            _ci = int(round(_it['x'] - _gx0)); _cj = int(round(_it['y'] - _gy0))
            if not (6 <= _ci < _GX - 6 and 6 <= _cj < _GY - 6) or (_land[_cj, _ci] and _din[_cj, _ci] > 1.5) or _ds[_cj, _ci] > 45 or _it['z'] < -3.0: continue
            _rk.append((float(_it['x']), float(_it['y']), min(3.0, 0.5 + 0.7 * float(_it.get('s', 1.0))), len(_rk)))
        # where the scanned rocks of the shore meet the sea (land the terrain itself does not have), waves strike them: a point every nine metres or more
        _bare = _np.zeros_like(_land); _bare[:] = _H <= 0.03; _edge = _land & _bare; _wet4 = ~_land; _edge &= _np.roll(_wet4, 1, 1) | _np.roll(_wet4, -1, 1) | _np.roll(_wet4, 1, 0) | _np.roll(_wet4, -1, 0); _edge[:3] = _edge[-3:] = False; _edge[:, :3] = _edge[:, -3:] = False
        _ej, _ei = _np.nonzero(_edge); _ord = _np.random.RandomState(4).permutation(len(_ej)); _got = []
        for _o in _ord:
            _x0, _y0 = float(_gx0 + _ei[_o]), float(_gy0 + _ej[_o])
            if all((_x0 - q_[0]) ** 2 + (_y0 - q_[1]) ** 2 > 81.0 for q_ in _got): _got.append((_x0, _y0))
        _rk += [(x_, y_, 0.7 + 0.9 * ((k_ * 0.618) % 1.0), 1000 + k_) for k_, (x_, y_) in enumerate(_got)]
        _shr.rocks = _rk[:220]
        # corners: every square metre p57 kept, cut _sq by _sq
        _W = (_GX - 1) * _sq + 1; _a = _np.arange(_sq); _q0 = ((_jj[:, None, None] * _sq + _a[None, :, None]) * _W + _ii[:, None, None] * _sq + _a[None, None, :]).ravel().astype(_np.int64)
        _qf = _np.stack([_q0, _q0 + 1, _q0 + _W + 1, _q0 + _W], -1); _uf, _if = _np.unique(_qf.ravel(), return_inverse=True); _qf = _if.reshape(-1, 4).astype(_np.int32)
        _px = _gx0 + (_uf % _W) / _sq; _py = _gy0 + (_uf // _W) / _sq; _pd = _shr.pick(_shr.d, _px, _py); _fade = 1.0 - _sc.ss(68.0, 91.0, _pd)
        _lat = _np.nonzero((_uf % _W % _sq == 0) & (_uf // _W % _sq == 0))[0]; _lj = _uf[_lat] // _W // _sq; _li = _uf[_lat] % _W // _sq
        def _sea_at(t):
            X, Y, Z, F, thin, roll = _shr.surf(_px, _py, float(t)); X = _px + (X - _px) * _fade; Y = _py + (Y - _py) * _fade; Z = _np.minimum(Z * _fade + 0.015, 2.4)          # (no water up the land)
            return _np.stack([X, Y, Z], -1).astype(_np.float32), _np.nan_to_num(F * _fade).astype(_np.float32), _np.nan_to_num(thin).astype(_np.float32), roll
        _co, _Ff, _th, _ro = _sea_at(float(os.environ.get('SEA_T', '0') or 0)); assert _np.isfinite(_co).all()
        _me = bpy.data.meshes.new('sea_core'); _me.vertices.add(len(_co)); _me.vertices.foreach_set('co', _co.ravel()); _me.loops.add(_qf.size); _me.loops.foreach_set('vertex_index', _qf.ravel())
        _me.polygons.add(len(_qf)); _me.polygons.foreach_set('loop_start', _np.arange(0, _qf.size, 4, dtype=_np.int32)); _me.polygons.foreach_set('use_smooth', _np.ones(len(_qf), bool))
        _dpt = _shr.depth(_px, _py); _dpt = _dpt + (30.0 - _dpt) * _sc.ss(66.0, 91.0, _pd)
        for _nm, _va in (('sea_shallow', 1.0 - _dpt / 30.0), ('sea_foam', _Ff * _SEA_FOAM_K), ('sea_thin', _th)): _me.attributes.new(_nm, 'FLOAT', 'POINT').data.foreach_set('value', _np.asarray(_va, _np.float32))
        _me.update(calc_edges=True); _me.materials.append(sea.data.materials[0])
        # the coarse far sea: open where the fine sheet lies (its troughs go below the still level)
        _x1, _y1 = _gx0 + _GX - 1, _gy0 + _GY - 1; _R = 45000.0; _cv = []; _cf = []
        _open = ~_qk; _oj, _oi = _np.nonzero(_open); _runs = []
        for _j in range(_GY - 1):                                    # rows of squares joined into long strips
            _r = _np.diff(_np.concatenate([[0], _open[_j].astype(_np.int8), [0]])); _runs += [(_j, a_, b_) for a_, b_ in zip(_np.nonzero(_r == 1)[0], _np.nonzero(_r == -1)[0])]
        def _rect(xa, ya, xb, yb): n_ = len(_cv); _cv.extend([(xa, ya, 0.0), (xb, ya, 0.0), (xb, yb, 0.0), (xa, yb, 0.0)]); _cf.append((n_, n_ + 1, n_ + 2, n_ + 3))
        for _j, _a0, _b0 in _runs: _rect(_gx0 + _a0, _gy0 + _j, _gx0 + _b0, _gy0 + _j + 1)
        for _d0, _d1 in ((0.0, 400.0), (400.0, 3000.0), (3000.0, 12000.0), (12000.0, _R)):          # frames round it, larger and larger
            for _k0 in range(8):
                _u0, _u1 = _k0 / 8, (_k0 + 1) / 8; _lx = lambda d_, u_: _gx0 - d_ + (_x1 - _gx0 + 2 * d_) * u_; _ly = lambda d_, u_: _gy0 - d_ + (_y1 - _gy0 + 2 * d_) * u_
                for _p4 in (((_lx(_d1, _u0), _gy0 - _d1), (_lx(_d1, _u1), _gy0 - _d1), (_lx(_d0, _u1), _gy0 - _d0), (_lx(_d0, _u0), _gy0 - _d0)), ((_lx(_d0, _u0), _y1 + _d0), (_lx(_d0, _u1), _y1 + _d0), (_lx(_d1, _u1), _y1 + _d1), (_lx(_d1, _u0), _y1 + _d1)),
                            ((_gx0 - _d1, _ly(_d1, _u0)), (_gx0 - _d0, _ly(_d0, _u0)), (_gx0 - _d0, _ly(_d0, _u1)), (_gx0 - _d1, _ly(_d1, _u1))), ((_x1 + _d0, _ly(_d0, _u0)), (_x1 + _d1, _ly(_d1, _u0)), (_x1 + _d1, _ly(_d1, _u1)), (_x1 + _d0, _ly(_d0, _u1)))):
                    _n0 = len(_cv); _cv.extend([(float(a_), float(b_), 0.0) for a_, b_ in _p4]); _cf.append((_n0, _n0 + 1, _n0 + 2, _n0 + 3))
        _fm2 = bpy.data.meshes.new('Plane_open'); _fm2.from_pydata([tuple(float(c_) for c_ in v_) for v_ in _cv], [], _cf); _fm2.materials.append(sea.data.materials[0]); _fm2.update()
        # all stands ready: now the exchange
        _me.name = 'sea_fine2'; _fo.data = _me; sea.data = _fm2
        _zl = _np.zeros_like(_z); _zl[_lj, _li] = _co[_lat, 2]; _z = _zl; _z00 = _zl.copy()
        print('SEA core sheet:', len(_co), 'corners', len(_qf), 'squares, from', round(float(_co[:, 2].min()), 2), 'to', round(float(_co[:, 2].max()), 2), 'm; foam on', round(float((_Ff > 0.3).mean()) * 100, 1), '%; rocks', len(_shr.rocks), '; far sea', len(_cf), 'faces; %.1f s' % (_tm.time() - _t0), flush=True)

        try:                                                         # ---- foam by sea_core's picture, light through thin crests
            _nt = _mt.node_tree; _N = _nt.nodes; _L = _nt.links; _pos = _N.new('ShaderNodeNewGeometry').outputs['Position']         # (the wet sand's material had taken these names)
            _fp, _fg = _sc.foam_picture(2048); _im = bpy.data.images.new('sea_foam_net', 2048, 2048, float_buffer=True, is_data=True); _pp4 = _np.ones((2048, 2048, 4), _np.float32); _pp4[..., 0] = _fp; _pp4[..., 1] = _np.clip(0.5 + 0.5 * _fg, 0, 1); _im.pixels.foreach_set(_pp4.ravel()); _im.update(); _im.pack()
            _tx = _N.new('ShaderNodeTexImage'); _tx.image = _im; _tx.extension = 'REPEAT'; _uvw = _VM('SCALE', _pos); _uvw.inputs['Scale'].default_value = 1.0 / 16.0
            _big = _noise(0.06, 2.0, _pos); _bo = _VM('SCALE', _VM('SUBTRACT', _big.outputs['Color'], (0.5, 0.5, 0.5)).outputs[0]); _bo.inputs['Scale'].default_value = 0.35; _L.new(_VM('ADD', _uvw.outputs[0], _bo.outputs[0]).outputs[0], _tx.inputs['Vector'])
            _sp = _N.new('ShaderNodeSeparateColor'); _L.new(_tx.outputs['Color'], _sp.inputs[0]); _net = _M('SUBTRACT', _A, _sp.outputs[0])
            _m2 = _M('MULTIPLY', _MR(_net, -0.03, 0.09, 0.0, 1.0, True), _MR(_A, 0.015, 0.08, 0.0, 1.0, True)); _m2 = _M('MULTIPLY', _m2, _MR(_A, 0.08, 0.55, 0.50, 1.0, True))
            _ta = _N.new('ShaderNodeAttribute'); _ta.attribute_name = 'sea_thin'; _gl = _N.new('ShaderNodeRGB'); _gl.outputs[0].default_value = (0.075, 0.40, 0.34, 1)
            _wl = mix(_nt, _M('MULTIPLY', _ta.outputs['Fac'], 0.75), _wc, _gl.outputs[0]); _c2m = mix(_nt, _m2, _wl, _fws.outputs[0])
            _L.new(_c2m, _pb.inputs['Base Color']); _L.new(_MR(_m2, 0.0, 1.0, 0.055, 0.62), _pb.inputs['Roughness']); _L.new(_m2, _fh.node.inputs[0])
            print('SEA core material: foam picture and thin crests', flush=True)
        except Exception:
            import traceback; traceback.print_exc()
        try:                                                         # ---- spray: drops over the breaking lip and where a wave struck a rock
            _sx = []; _tt = float(os.environ.get('SEA_T', '0') or 0); _amt = _np.where(_fade > 0.9, _np.clip(_ro, 0, 1) ** 2 * _np.clip(_co[:, 2], 0, 1.5), 0)
            _k1 = _np.nonzero(_amt > 0.05)[0]
            if len(_k1): _sx.append(_np.stack(_sc.spatter(_co[_k1, 0].astype(float), _co[_k1, 1].astype(float), _co[_k1, 2].astype(float), _amt[_k1], _shr.pick(_shr.gx, _px[_k1], _py[_k1]), _shr.pick(_shr.gy, _px[_k1], _py[_k1]), 60000, 5), -1))
            for _q, (_rx, _ry, _rr, _) in enumerate(_shr.rocks[:90]):
                _b4 = _np.stack([_np.broadcast_to(_np.asarray(v_, float), (900,)) for v_ in _sc.burst(_shr, _rx, _ry, _rr, 0.35 * _rr, _tt, 900, 100 + _q)], -1); _sx.append(_b4[_b4[:, 3] > 0.001])
            _sx = _np.concatenate(_sx) if _sx else _np.zeros((0, 4)); _sx = _sx[_np.isfinite(_sx).all(1)]
            if len(_sx):
                _oc = _np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float); _of = _np.array([(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)])
                _dv = (_sx[:, None, :3] + _oc[None] * _sx[:, None, 3:4]).reshape(-1, 3).astype(_np.float32); _df = (_of[None] + 6 * _np.arange(len(_sx))[:, None, None]).reshape(-1, 3).astype(_np.int32)
                _dm = bpy.data.meshes.new('sea_spray'); _dm.vertices.add(len(_dv)); _dm.vertices.foreach_set('co', _dv.ravel()); _dm.loops.add(_df.size); _dm.loops.foreach_set('vertex_index', _df.ravel()); _dm.polygons.add(len(_df)); _dm.polygons.foreach_set('loop_start', _np.arange(0, _df.size, 3, dtype=_np.int32)); _dm.polygons.foreach_set('use_smooth', _np.ones(len(_df), bool)); _dm.update(calc_edges=True)
                _dq = bpy.data.materials.new('sea_spray'); _dq.use_nodes = True; _db = _dq.node_tree.nodes['Principled BSDF']; _db.inputs['Base Color'].default_value = (0.86, 0.90, 0.91, 1); _db.inputs['Roughness'].default_value = 0.3; _dm.materials.append(_dq)
                scn.collection.objects.link(bpy.data.objects.new('sea_spray', _dm))
            print('SEA core spray:', len(_sx), 'drops', flush=True)
        except Exception:
            import traceback; traceback.print_exc()

        _SC_FLOAT = None
        def sea_time(t):
            global _SC_FLOAT
            co, F, th, ro = _sea_at(t); me = _fo.data; me.vertices.foreach_set('co', co.ravel()); me.attributes['sea_foam'].data.foreach_set('value', F * _SEA_FOAM_K); me.attributes['sea_thin'].data.foreach_set('value', th); me.update()
            if globals().get('_SEA_WASH'): _SEA_WASH.outputs[0].default_value = 1.6 * math.sin(6.2832 * t / _TW)
            for f in globals().get('_SEA_DRIFT', []): f(float(t))
            if _SC_FLOAT is None:
                _SC_FLOAT = []
                for nm in ('sea_buoys', 'sea_buoy_poles', 'sea_buoy_flags'):
                    o = bpy.data.objects.get(nm)
                    if not o or not len(o.data.vertices): continue
                    c = _np.empty(len(o.data.vertices) * 3, _np.float32); o.data.vertices.foreach_get('co', c); c = c.reshape(-1, 3)
                    _SC_FLOAT.append((o, c, _np.clip(_np.rint(c[:, 1] - _gy0).astype(int), 0, _GY - 1), _np.clip(_np.rint(c[:, 0] - _gx0).astype(int), 0, _GX - 1)))
            z = _np.zeros_like(_z00); z[_lj, _li] = co[_lat, 2]
            for o, c, jj, ii in _SC_FLOAT: q = c.copy(); q[:, 2] += (z - _z00)[jj, ii]; o.data.vertices.foreach_set('co', q.ravel()); o.data.update()
        import types as _ty; _SC_NS = dict(globals())
        for _fn in ('_sea_at', 'sea_time'): _SC_NS[_fn] = _ty.FunctionType(globals()[_fn].__code__, _SC_NS, _fn)
        sea_time = _SC_NS['sea_time']
    except Exception:
        import traceback; traceback.print_exc(); print('SEA core: not laid, the plain sheet stays', flush=True)
    mark('sea core')
