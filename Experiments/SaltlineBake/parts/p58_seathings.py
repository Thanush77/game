# SALTLINE bake part: runs inside bake.py's namespace. Owner: what floats on this sea (path-traced frames only).
# Off a fishing coast the water is never empty: mooring buoys ride outside the bar, a fish trap's bamboo pole with a rag of flag
# marks each pot, and a coaster passes on the horizon, pale in the sea haze. Small in a frame, but an empty sea reads as a backdrop.
if DAY and not AREA_RUN and globals().get('_SEA_SHALLOWS'):
    try:
        import numpy as _np, bmesh as _bmq
        from mathutils import Matrix as _Mq
        def _pmat(name, col, rough=0.55, metal=0.0):
            m_ = bpy.data.materials.new(name); m_.use_nodes = True; b_ = m_.node_tree.nodes['Principled BSDF']
            b_.inputs['Base Color'].default_value = (col[0], col[1], col[2], 1); b_.inputs['Roughness'].default_value = rough; b_.inputs['Metallic'].default_value = metal
            return m_
        # ---- buoys and trap markers along the outside of the bar, some 45 m off the land, one every 50 to 70 m
        if '_ds' in globals():
            _cand = _np.argwhere((_np.abs(_ds - 44.0) < 0.6) & (~_land))
            _cand = _cand[(_cand[:, 0] > _P) & (_cand[:, 0] < _GY - _P) & (_cand[:, 1] > _P - 60) & (_cand[:, 1] < _GX - _P + 60)]
            _rsq = _np.random.RandomState(7); _picked = []
            for _j, _i in _cand[_rsq.permutation(len(_cand))]:
                if all((_j - a_) ** 2 + (_i - b_) ** 2 > 52 ** 2 for a_, b_ in _picked): _picked.append((int(_j), int(_i)))
            _bb = _bmq.new(); _bp = _bmq.new(); _bf = _bmq.new()
            for _n, (_j, _i) in enumerate(_picked):
                _x = _gx0 + _i + _rsq.uniform(-3, 3); _y = _gy0 + _j + _rsq.uniform(-3, 3); _zw = float(_z[_j, _i])
                _tilt = _Mq.Rotation(_rsq.uniform(-0.14, 0.14), 4, 'X') @ _Mq.Rotation(_rsq.uniform(-0.14, 0.14), 4, 'Y'); _yaw = _Mq.Rotation(_rsq.uniform(0, 6.283), 4, 'Z')
                _M0 = _Mq.Translation((_x, _y, _zw)) @ _yaw @ _tilt
                if _n % 3 == 2:
                    # a trap marker: a float, a bamboo pole through it, a rag of flag at the top
                    _bmq.ops.create_uvsphere(_bb, u_segments=12, v_segments=8, radius=0.2, matrix=_M0 @ _Mq.Translation((0, 0, 0.05)) @ _Mq.Scale(0.8, 4, (0, 0, 1)))
                    _bmq.ops.create_cone(_bp, cap_ends=True, segments=6, radius1=0.02, radius2=0.014, depth=2.6, matrix=_M0 @ _Mq.Translation((0, 0, 1.0)))
                    _q = [_bf.verts.new(_M0 @ Vector(p_)) for p_ in ((0.02, 0, 2.28), (0.42, 0.03, 2.22), (0.40, -0.02, 1.98), (0.02, 0, 2.0))]; _bf.faces.new(_q)
                else:
                    # a mooring buoy: a squat can, a third of it under water, a ring on top
                    _bmq.ops.create_uvsphere(_bb, u_segments=16, v_segments=10, radius=0.38, matrix=_M0 @ _Mq.Translation((0, 0, 0.12)) @ _Mq.Scale(0.78, 4, (0, 0, 1)))
                    _bmq.ops.create_cone(_bp, cap_ends=True, segments=8, radius1=0.05, radius2=0.05, depth=0.22, matrix=_M0 @ _Mq.Translation((0, 0, 0.5)))
            for _nm, _bm_, _mt_ in (('sea_buoys', _bb, _pmat('buoy', (0.72, 0.15, 0.03), 0.42)), ('sea_buoy_poles', _bp, _pmat('buoy_pole', (0.30, 0.24, 0.14), 0.7)), ('sea_buoy_flags', _bf, _pmat('buoy_flag', (0.035, 0.03, 0.03), 0.8))):
                _me = bpy.data.meshes.new(_nm); _bm_.to_mesh(_me); _bm_.free(); _me.materials.append(_mt_)
                for _pl in _me.polygons: _pl.use_smooth = _nm == 'sea_buoys'
                scn.collection.objects.link(bpy.data.objects.new(_nm, _me))
            print('SEA things:', len(_picked), 'buoys and trap markers', flush=True)
        # ---- a coaster on the horizon (a fixed place on the map: about 5 km out, broadside to the road, left of the island)
        _hz = (0.62, 0.70, 0.78); _k = 0.5                                     # how much of the sea haze lies between it and the road
        def _hm(name, col): return _pmat(name, tuple(c_ * (1 - _k) + h_ * _k for c_, h_ in zip(col, _hz)), 0.75)
        _mats = [_hm('ship_hull', (0.03, 0.04, 0.07)), _hm('ship_boot', (0.32, 0.07, 0.05)), _hm('ship_white', (0.78, 0.78, 0.74)), _hm('ship_c1', (0.42, 0.12, 0.08)), _hm('ship_c2', (0.10, 0.22, 0.40)), _hm('ship_c3', (0.16, 0.34, 0.20)), _hm('ship_c4', (0.50, 0.50, 0.48))]
        _bs = _bmq.new(); _Ms = _Mq.Translation((-4745.0, 6025.0, 0.0)) @ _Mq.Rotation(math.radians(68.0), 4, 'Z')
        def _prism(outline, z0, z1, mi):
            lo = [_bs.verts.new(_Ms @ Vector((x_, y_, z0))) for x_, y_ in outline]; hi = [_bs.verts.new(_Ms @ Vector((x_, y_, z1))) for x_, y_ in outline]; n_ = len(outline)
            fs = [_bs.faces.new(hi), _bs.faces.new(lo[::-1])] + [_bs.faces.new((lo[k_], lo[(k_ + 1) % n_], hi[(k_ + 1) % n_], hi[k_])) for k_ in range(n_)]
            for f_ in fs: f_.material_index = mi
        def _boxs(cx, cy, sx, sy, z0, z1, mi): _prism([(cx - sx / 2, cy - sy / 2), (cx + sx / 2, cy - sy / 2), (cx + sx / 2, cy + sy / 2), (cx - sx / 2, cy + sy / 2)], z0, z1, mi)
        _hull = [(-88, -11), (-92, -6), (-92, 6), (-88, 11), (58, 13), (78, 8), (92, 0), (78, -8), (58, -13)][::-1]
        _prism(_hull, 2.2, 11.0, 0); _prism(_hull, -1.0, 2.2, 1)
        _boxs(-70, 0, 15, 22, 11, 27, 2); _boxs(-70, 0, 17, 26, 24, 26.5, 2); _boxs(-78, 0, 5, 6, 27, 35, 0); _boxs(-70, 0, 0.6, 0.6, 27, 39, 2)
        _rsh = _np.random.RandomState(5)
        for _bay in range(9):
            _cx = -50 + _bay * 13.2
            for _row in range(3):
                _boxs(_cx, -8 + _row * 8, 12.2, 7.4, 11, 11 + 2.6 * int(_rsh.randint(1, 5)), 3 + int(_rsh.randint(0, 4)))
        _boxs(80, 0, 10, 8, 11, 13.5, 2)
        _bmq.ops.recalc_face_normals(_bs, faces=_bs.faces[:])
        _sm = bpy.data.meshes.new('sea_ship'); _bs.to_mesh(_sm); _bs.free()
        for _mt_ in _mats: _sm.materials.append(_mt_)
        scn.collection.objects.link(bpy.data.objects.new('sea_ship', _sm))
        print('SEA things: a coaster on the horizon', flush=True)
    except Exception:
        import traceback; traceback.print_exc()
    mark('seathings')
