# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: ocean. Edit only this file for this part.
def water():
    m = bpy.data.materials.new('sea'); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.008, 0.025, 0.035, 1); b.inputs['Roughness'].default_value = 0.11; b.inputs['IOR'].default_value = 1.33
    tc = N.new('ShaderNodeTexCoord'); mpn = N.new('ShaderNodeMapping'); mpn.inputs['Scale'].default_value = (1.0, 2.6, 1.0); L.new(tc.outputs['Object'], mpn.inputs['Vector'])
    n1 = N.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 0.06; n1.inputs['Detail'].default_value = 10; n1.inputs['Roughness'].default_value = 0.6; L.new(mpn.outputs['Vector'], n1.inputs['Vector'])
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 0.9; n2.inputs['Detail'].default_value = 6; L.new(mpn.outputs['Vector'], n2.inputs['Vector'])
    ad = N.new('ShaderNodeMath'); ad.operation = 'MULTIPLY_ADD'; ad.inputs[1].default_value = 0.35; L.new(n2.outputs['Fac'], ad.inputs[0]); L.new(n1.outputs['Fac'], ad.inputs[2])
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.22; bump.inputs['Distance'].default_value = 0.4; L.new(ad.outputs[0], bump.inputs['Height']); L.new(bump.outputs['Normal'], b.inputs['Normal'])
    if DAY:
        # mid-day tropical water: blue-green where we look down into it near the shore, the sky's blue further out (Fresnel does that),
        # a wind chop over a long low swell
        b.inputs['Base Color'].default_value = (0.01, 0.085, 0.11, 1); b.inputs['Roughness'].default_value = 0.06
        n1.inputs['Scale'].default_value = 0.2; n2.inputs['Scale'].default_value = 2.2; bump.inputs['Strength'].default_value = 1.0; bump.inputs['Distance'].default_value = 0.45
        # Tropical shallows (23 December): the sea was one flat sheet from the beach to the horizon. Over a sandy bottom the water is
        # clear turquoise where it is knee-deep and the sand shows through it, green-blue to a few metres, the deep's own dark blue
        # beyond; a thin broken line of foam lies where it meets the sand. The depth comes from the land's own shape under the water.
        if AREA_RUN: return m          # (the game's sea is drawn by the phone's own water; this is for the path-traced frames)
        try:
            import numpy as _np2
            from mathutils.bvhtree import BVHTree as _BVH
            _dg = bpy.context.evaluated_depsgraph_get(); _tr = _BVH.FromObject(terrain, _dg)
            _G = 448; _half = 900.0; _x0 = S['cam']['pos'][0] - _half; _y0 = S['cam']['pos'][1] - _half; _dep = _np2.full((_G, _G), 30.0, _np2.float32)
            _mwi = terrain.matrix_world.inverted()
            # (the land's shape stops at the waterline, so the depth is taken from the way to the nearest shore: a sandy bottom
            #  falling a hand's width every metre out, as off a gently shelving tropical beach)
            _land = _np2.zeros((_G, _G), bool)
            for _j in range(_G):
                for _i in range(_G):
                    _h = _tr.ray_cast(_mwi @ Vector((_x0 + (_i + 0.5) * 2 * _half / _G, _y0 + (_j + 0.5) * 2 * _half / _G, 200.0)), Vector((0, 0, -1)), 600.0)
                    if _h[0] is not None and (terrain.matrix_world @ _h[0]).z > 0.02: _land[_j, _i] = True
            _land0 = _land.copy()
            _cell = 2 * _half / _G; _dist = _np2.where(_land, 0.0, 1e9).astype(_np2.float32)
            for _it in range(1, 40):                                        # how many cells out from the land (to 40 cells)
                _grow = _land.copy()
                _grow[1:, :] |= _land[:-1, :]; _grow[:-1, :] |= _land[1:, :]; _grow[:, 1:] |= _land[:, :-1]; _grow[:, :-1] |= _land[:, 1:]
                _new = _grow & ~_land; _dist[_new] = _it; _land = _grow
            _dep = _np2.clip((_dist - 0.5) * _cell * float(os.environ.get('SEA_SHELF', '0.085')), 0.0, 30.0).astype(_np2.float32)
            _di = bpy.data.images.new('sea_depth', _G, _G, float_buffer=True, is_data=True)
            _px = _np2.zeros((_G, _G, 4), _np2.float32); _px[..., 0] = _px[..., 1] = _px[..., 2] = _dep / 30.0; _px[..., 3] = 1.0; _di.pixels.foreach_set(_px.ravel())
            # (written to a file and read back: the renderer did not see a picture that existed only in memory, and every part of the
            #  sea came out as deep water)
            _dp = os.path.join(OUT, 'sea_depth_map.exr'); _di.filepath_raw = _dp; _di.file_format = 'OPEN_EXR'; _di.save()
            _di = bpy.data.images.load(_dp); _di.colorspace_settings.name = 'Non-Color'
            geo = N.new('ShaderNodeNewGeometry'); mp2 = N.new('ShaderNodeMapping'); mp2.vector_type = 'POINT'
            mp2.inputs['Location'].default_value = (-_x0 / (2 * _half), -_y0 / (2 * _half), 0); mp2.inputs['Scale'].default_value = (1 / (2 * _half), 1 / (2 * _half), 1)
            L.new(geo.outputs['Position'], mp2.inputs['Vector'])
            dt = N.new('ShaderNodeTexImage'); dt.image = _di; dt.interpolation = 'Cubic'; dt.extension = 'EXTEND'; L.new(mp2.outputs['Vector'], dt.inputs['Vector'])
            # (the depth reaches the material on the corners of a fine sheet of sea laid over the coarse one, not through the picture:
            #  three tries through a picture all gave one flat depth. A corner without the value, on the coarse far sea, is deep.)
            _sat = N.new('ShaderNodeAttribute'); _sat.attribute_name = 'sea_shallow'
            _inv = N.new('ShaderNodeMath'); _inv.operation = 'SUBTRACT'; _inv.inputs[0].default_value = 1.0; L.new(_sat.outputs['Fac'], _inv.inputs[1])
            dm = N.new('ShaderNodeMath'); dm.operation = 'MULTIPLY'; dm.inputs[1].default_value = 30.0; L.new(_inv.outputs[0], dm.inputs[0])            # metres of water
            globals()['_SEA_FINE'] = (_dep.copy(), _x0, _y0, _cell, _G)
            sh = N.new('ShaderNodeMapRange'); sh.interpolation_type = 'SMOOTHSTEP'; sh.inputs[1].default_value = 0.15; sh.inputs[2].default_value = 4.5; sh.inputs[3].default_value = 1.0; sh.inputs[4].default_value = 0.0; L.new(dm.outputs[0], sh.inputs[0])
            ramp = N.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (0.01, 0.085, 0.11, 1)
            ramp.color_ramp.elements[1].position = 1.0; ramp.color_ramp.elements[1].color = (0.20, 0.52, 0.46, 1)
            e_ = ramp.color_ramp.elements.new(0.45); e_.color = (0.03, 0.24, 0.27, 1)
            L.new(sh.outputs[0], ramp.inputs['Fac'])
            tw = N.new('ShaderNodeMath'); tw.operation = 'MULTIPLY'; tw.inputs[1].default_value = 0.9; L.new(sh.outputs[0], tw.inputs[0])
            # (no light is let through the surface: there is no sea bed under it to show, and the shallows came out as dark as the deep.
            #  The colour itself is the bright sand seen through the water: turquoise where it is shallow.)
            # foam: a broken white line in the last hand's depth of water, torn by two noises
            fn_ = N.new('ShaderNodeTexNoise'); fn_.inputs['Scale'].default_value = 0.8; fn_.inputs['Detail'].default_value = 7; L.new(geo.outputs['Position'], fn_.inputs['Vector'])
            fd = N.new('ShaderNodeMath'); fd.operation = 'MULTIPLY_ADD'; fd.inputs[1].default_value = 0.55; L.new(fn_.outputs['Fac'], fd.inputs[0]); L.new(dm.outputs[0], fd.inputs[2])           # depth + noise * 0.55
            fm = N.new('ShaderNodeMapRange'); fm.inputs[1].default_value = 0.52; fm.inputs[2].default_value = 0.3; L.new(fd.outputs[0], fm.inputs[0])
            fw_ = N.new('ShaderNodeRGB'); fw_.outputs[0].default_value = (0.9, 0.92, 0.92, 1)
            # small waves running in over the shelf: two broken lines of white water lying along the shore, a few metres and a
            # dozen metres out, where the bottom trips them
            bn_ = N.new('ShaderNodeTexNoise'); bn_.inputs['Scale'].default_value = 0.11; bn_.inputs['Detail'].default_value = 4; L.new(geo.outputs['Position'], bn_.inputs['Vector'])
            bw_ = N.new('ShaderNodeMath'); bw_.operation = 'MULTIPLY_ADD'; bw_.inputs[1].default_value = 0.9; L.new(bn_.outputs['Fac'], bw_.inputs[0]); L.new(dm.outputs[0], bw_.inputs[2])       # depth + noise * 0.9
            def _line(depth_, half_):
                d1 = N.new('ShaderNodeMath'); d1.operation = 'SUBTRACT'; d1.inputs[1].default_value = depth_; L.new(bw_.outputs[0], d1.inputs[0])
                d2 = N.new('ShaderNodeMath'); d2.operation = 'ABSOLUTE'; L.new(d1.outputs[0], d2.inputs[0])
                d3 = N.new('ShaderNodeMapRange'); d3.inputs[1].default_value = half_; d3.inputs[2].default_value = half_ * 0.35; L.new(d2.outputs[0], d3.inputs[0]); return d3.outputs[0]
            tn_ = N.new('ShaderNodeTexNoise'); tn_.inputs['Scale'].default_value = 1.7; tn_.inputs['Detail'].default_value = 6; L.new(geo.outputs['Position'], tn_.inputs['Vector'])
            tm2 = N.new('ShaderNodeMapRange'); tm2.inputs[1].default_value = 0.42; tm2.inputs[2].default_value = 0.6; L.new(tn_.outputs['Fac'], tm2.inputs[0])            # torn: white water never lies in an unbroken band
            br_ = N.new('ShaderNodeMath'); br_.operation = 'MAXIMUM'; L.new(_line(0.75, 0.11), br_.inputs[0]); L.new(_line(1.55, 0.08), br_.inputs[1])
            bt_ = N.new('ShaderNodeMath'); bt_.operation = 'MULTIPLY'; L.new(br_.outputs[0], bt_.inputs[0]); L.new(tm2.outputs[0], bt_.inputs[1])
            fall = N.new('ShaderNodeMath'); fall.operation = 'MAXIMUM'; L.new(fm.outputs[0], fall.inputs[0]); L.new(bt_.outputs[0], fall.inputs[1])
            cm = mix(nt, fall.outputs[0], ramp.outputs['Color'], fw_.outputs[0]); L.new(cm, b.inputs['Base Color'])
            rr_ = N.new('ShaderNodeMapRange'); rr_.inputs[3].default_value = 0.06; rr_.inputs[4].default_value = 0.6; L.new(fall.outputs[0], rr_.inputs[0]); L.new(rr_.outputs[0], b.inputs['Roughness'])
            nf_ = N.new('ShaderNodeMath'); nf_.operation = 'SUBTRACT'; nf_.inputs[0].default_value = 1.0; L.new(fall.outputs[0], nf_.inputs[1])
            tw2 = N.new('ShaderNodeMath'); tw2.operation = 'MULTIPLY'; L.new(tw.outputs[0], tw2.inputs[0]); L.new(nf_.outputs[0], tw2.inputs[1])
            print('SEA depth map', float(_dep.min()), float(_dep.max()), float((_dep < 4.5).mean()), flush=True)
            if os.environ.get('SEA_DEBUG') == '1':            # the depth map itself as a picture, and the sea drawn in its plain colours (no light): to see where the shallows lie
                try:
                    _dbg = bpy.data.images.new('sea_depth_dbg', _G, _G); _p8 = _np2.zeros((_G, _G, 4), _np2.float32); _p8[..., 0] = _np2.clip(_dep / 6.0, 0, 1); _p8[..., 1] = _land0.astype(_np2.float32); _p8[..., 2] = (_dep < 4.5).astype(_np2.float32); _p8[..., 3] = 1
                    _dbg.pixels.foreach_set(_p8.ravel()); _dbg.filepath_raw = os.path.join(OUT, 'sea_depth.png'); _dbg.file_format = 'PNG'; _dbg.save()
                    _em = N.new('ShaderNodeEmission'); L.new(cm, _em.inputs['Color']); _out = next(n_ for n_ in N if n_.bl_idname == 'ShaderNodeOutputMaterial'); L.new(_em.outputs[0], _out.inputs['Surface'])
                    print('SEA debug: x0 y0 half', _x0, _y0, _half, 'cam', S['cam']['pos'], 'land cells', int(_land0.sum()), flush=True)
                except Exception:
                    import traceback; traceback.print_exc()
        except Exception:
            import traceback; traceback.print_exc()
    return m


# a ring of faces out past the farthest range (one 90 km face did not draw in the far preview: only the sky photo's blank lower half showed)
import bmesh as _bm
_b = _bm.new(); _n = 96; _rs = [0.0, 60.0, 200.0, 600.0, 1500.0, 4000.0, 9000.0, 20000.0, 45000.0]; _cx, _cy = S['cam']['pos'][0], S['cam']['pos'][1]
_ring = [[_b.verts.new((_cx + math.cos(k * 2 * math.pi / _n) * r_, _cy + math.sin(k * 2 * math.pi / _n) * r_, 0.0)) for k in range(_n)] for r_ in _rs[1:]]
_c = _b.verts.new((_cx, _cy, 0.0))
for k in range(_n): _b.faces.new((_c, _ring[0][k], _ring[0][(k + 1) % _n]))
for j in range(len(_ring) - 1):
    for k in range(_n): _b.faces.new((_ring[j][k], _ring[j + 1][k], _ring[j + 1][(k + 1) % _n], _ring[j][(k + 1) % _n]))
_m = bpy.data.meshes.new('Plane'); _b.to_mesh(_m); _b.free()
sea = bpy.data.objects.new('Plane', _m); scn.collection.objects.link(sea); sea.data.materials.append(water())
# the fine sheet of sea near the land (4 m squares), each corner knowing how shallow the water is there
try:
    if '_SEA_FINE' in globals():
        import numpy as _np3
        _dep3, _fx0, _fy0, _fc, _fG = globals()['_SEA_FINE']
        _ii, _jj = _np3.meshgrid(_np3.arange(_fG), _np3.arange(_fG))
        _vv = _np3.stack([_fx0 + (_ii + 0.5) * _fc, _fy0 + (_jj + 0.5) * _fc, _np3.full(_ii.shape, 0.012)], -1).reshape(-1, 3).astype(_np3.float32)
        _id = (_jj * _fG + _ii)[:-1, :-1].ravel(); _quads = _np3.stack([_id, _id + 1, _id + _fG + 1, _id + _fG], -1)
        # only where the sea is (a square of sea, not of land: under the land it would never be seen)
        _wet = (_dep3 > 0.0); _keep = _wet.ravel()[_quads].any(1); _quads = _quads[_keep]
        _fm = bpy.data.meshes.new('sea_fine'); _fm.vertices.add(len(_vv)); _fm.vertices.foreach_set('co', _vv.ravel())
        _fm.loops.add(_quads.size); _fm.loops.foreach_set('vertex_index', _quads.ravel().astype(_np3.int32))
        _fm.polygons.add(len(_quads)); _fm.polygons.foreach_set('loop_start', _np3.arange(0, _quads.size, 4, dtype=_np3.int32)); _fm.polygons.foreach_set('loop_total', _np3.full(len(_quads), 4, _np3.int32))
        _fm.update(); _fm.validate()
        _fa = _fm.attributes.new('sea_shallow', 'FLOAT', 'POINT'); _fa.data.foreach_set('value', (1.0 - _np3.clip(_dep3 / 30.0, 0, 1)).ravel().astype(_np3.float32))
        _fo = bpy.data.objects.new('sea_fine', _fm); scn.collection.objects.link(_fo); _fm.materials.append(sea.data.materials[0])
        for _p in _fm.polygons: _p.use_smooth = True
        print('SEA fine sheet', len(_quads), 'squares; shallow corners', int((_dep3 < 4.5).sum()), flush=True)
except Exception:
    import traceback; traceback.print_exc()


