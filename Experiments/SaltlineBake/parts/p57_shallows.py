# SALTLINE bake part: runs inside bake.py's namespace. Owner: where the sea is shallow (path-traced frames only).
# The shore in a frame is made of more than the road's own strip of land: the far land and the scanned shore rocks are part of it.
# So the shallows are worked out here, when all of that stands: a ray straight down at every 4 m; what it meets first above the
# water is land. The sea's depth is then the way to the nearest land (a sandy bottom falling a hand's width every metre), and it
# is carried on the corners of a fine sheet of sea laid just over the coarse one, where the sea's material reads it.
if DAY and not AREA_RUN and globals().get('_SEA_SHALLOWS'):
    try:
        import numpy as _np
        bpy.context.view_layer.update(); _dg = bpy.context.evaluated_depsgraph_get()
        _G = 448; _half = 900.0; _x0 = S['cam']['pos'][0] - _half; _y0 = S['cam']['pos'][1] - _half; _cell = 2 * _half / _G
        _land = _np.zeros((_G, _G), bool); _skip = ('Plane', 'sea_fine', 'air', 'cam', 'car_rig')
        # (the scene's own ray_cast asks every object in turn: with the plants set out that was over an hour for these rays. The land
        #  is the few big meshes, so those alone go into one tree, and the scanned shore rocks are marked from their places.)
        from mathutils.bvhtree import BVHTree as _BVH
        _vs = []; _ps = []; _n0 = 0
        for _o in scn.objects:
            if _o.type != 'MESH' or _o.name.split('.')[0] in _skip or _o.name.startswith('pts_') or _o in car_objs: continue
            _bb = [_o.matrix_world @ Vector(c) for c in _o.bound_box]
            _ex = max(max(p.x for p in _bb) - min(p.x for p in _bb), max(p.y for p in _bb) - min(p.y for p in _bb))
            if _ex < 30.0 or _ex > 30000.0 or min(p.z for p in _bb) > 40.0 or len(_o.data.polygons) == 0: continue
            _me = _o.data; _co = _np.empty(len(_me.vertices) * 3, _np.float32); _me.vertices.foreach_get('co', _co); _co = _co.reshape(-1, 3)
            _M = _np.array(_o.matrix_world, _np.float32); _co = _co @ _M[:3, :3].T + _M[:3, 3]
            _me.calc_loop_triangles(); _tr = _np.empty(len(_me.loop_triangles) * 3, _np.int32); _me.loop_triangles.foreach_get('vertices', _tr)
            _vs.append(_co); _ps.append(_tr.reshape(-1, 3) + _n0); _n0 += len(_co)
            print('SEA land from', _o.name, len(_me.loop_triangles), 'triangles, across', round(_ex), 'm', flush=True)
        _tree = _BVH.FromPolygons(_np.concatenate(_vs).tolist(), _np.concatenate(_ps).tolist())
        _dn = Vector((0, 0, -1))
        for _j in range(_G):
            _y = _y0 + (_j + 0.5) * _cell
            for _i in range(_G):
                _hit = _tree.ray_cast(Vector((_x0 + (_i + 0.5) * _cell, _y, 400.0)), _dn, 800.0)
                if _hit[0] is not None and _hit[0].z > 0.03: _land[_j, _i] = True
        for _it in S['items']:
            if any(k in _it['m'] for k in ('coast', 'rock', 'boulder')) and _it['z'] > -0.6:
                _ci = int((_it['x'] - _x0) / _cell); _cj = int((_it['y'] - _y0) / _cell)
                if 0 <= _ci < _G and 0 <= _cj < _G: _land[_cj, _ci] = True
        _land0 = _land.copy(); _dist = _np.where(_land, 0.0, 1e9).astype(_np.float32)
        for _it in range(1, 40):
            _grow = _land.copy()
            _grow[1:, :] |= _land[:-1, :]; _grow[:-1, :] |= _land[1:, :]; _grow[:, 1:] |= _land[:, :-1]; _grow[:, :-1] |= _land[:, 1:]
            _new = _grow & ~_land; _dist[_new] = _it; _land = _grow
        _dep = _np.clip((_dist - 0.5) * _cell * float(os.environ.get('SEA_SHELF', '0.085')), 0.0, 30.0).astype(_np.float32)
        _ii, _jj = _np.meshgrid(_np.arange(_G), _np.arange(_G))
        _vv = _np.stack([_x0 + (_ii + 0.5) * _cell, _y0 + (_jj + 0.5) * _cell, _np.full(_ii.shape, 0.012)], -1).reshape(-1, 3).astype(_np.float32)
        _id = (_jj * _G + _ii)[:-1, :-1].ravel(); _quads = _np.stack([_id, _id + 1, _id + _G + 1, _id + _G], -1)
        _keep = (_dep > 0.0).ravel()[_quads].any(1); _quads = _quads[_keep]
        _fm = bpy.data.meshes.new('sea_fine'); _fm.vertices.add(len(_vv)); _fm.vertices.foreach_set('co', _vv.ravel())
        _fm.loops.add(_quads.size); _fm.loops.foreach_set('vertex_index', _quads.ravel().astype(_np.int32))
        _fm.polygons.add(len(_quads)); _fm.polygons.foreach_set('loop_start', _np.arange(0, _quads.size, 4, dtype=_np.int32)); _fm.polygons.foreach_set('loop_total', _np.full(len(_quads), 4, _np.int32))
        _fm.update(); _fm.validate()
        _fa = _fm.attributes.new('sea_shallow', 'FLOAT', 'POINT'); _fa.data.foreach_set('value', (1.0 - _np.clip(_dep / 30.0, 0, 1)).ravel().astype(_np.float32))
        _fo = bpy.data.objects.new('sea_fine', _fm); scn.collection.objects.link(_fo); _fm.materials.append(sea.data.materials[0])
        for _p in _fm.polygons: _p.use_smooth = True
        print('SEA shallows: land cells', int(_land0.sum()), 'of', _G * _G, '; sea squares', len(_quads), '; corners under 4.5 m of water', int(((_dep > 0) & (_dep < 4.5)).sum()), flush=True)
        if os.environ.get('SEA_DEBUG') == '1':
            _dbg = bpy.data.images.new('sea_depth_dbg', _G, _G); _p8 = _np.zeros((_G, _G, 4), _np.float32); _p8[..., 0] = _np.clip(_dep / 6.0, 0, 1); _p8[..., 1] = _land0.astype(_np.float32); _p8[..., 2] = ((_dep > 0) & (_dep < 4.5)).astype(_np.float32); _p8[..., 3] = 1
            _dbg.pixels.foreach_set(_p8.ravel()); _dbg.filepath_raw = os.path.join(OUT, 'sea_depth.png'); _dbg.file_format = 'PNG'; _dbg.save()
    except Exception:
        import traceback; traceback.print_exc()
    mark('shallows')
