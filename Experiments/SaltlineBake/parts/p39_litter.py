# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: what lies on the ground beside a real road. Path-traced frames only (the game gets it baked into its pictures later).
# A road through palms and jungle is never clean at its edges: dry leaves blown against the rail and into the gutter line, twigs,
# loose stones kicked off the lanes onto the shoulder. Without them the shoulder is a swept strip and reads as a model.
if DAY and not AREA_RUN and os.environ.get('CLEAN', '1') == '0':          # (none on a clean road)
    try:
        import numpy as _np, random as _rnd
        from mathutils.bvhtree import BVHTree as _BVH
        _dg = bpy.context.evaluated_depsgraph_get(); _rb = _BVH.FromObject(road, _dg); _tb = _BVH.FromObject(terrain, _dg)
        _rmi = road.matrix_world.inverted(); _tmi = terrain.matrix_world.inverted()
        def _floor(x, y, z):
            best = None
            for tr_, mi_, mw_ in ((_rb, _rmi, road.matrix_world), (_tb, _tmi, terrain.matrix_world)):
                h = tr_.ray_cast(mi_ @ Vector((x, y, z + 6.0)), Vector((0, 0, -1)), 14.0)
                if h[0] is not None:
                    w = mw_ @ h[0]
                    if best is None or w.z > best.z: best = w
            return best
        _LANE = -1.8
        _rg = _rnd.Random(77); _R = S['route']
        lv = []; lf = []; luv = []; lcol = []          # leaves: one bent four-cornered face each
        sv = []; sf = []                               # stones: squashed six-sided lumps
        tv = []; tf = []                               # twigs: thin four-sided sticks
        _ico = [(0, 0, 1), (0.9, 0, 0.4), (0.28, 0.85, 0.4), (-0.72, 0.53, 0.4), (-0.72, -0.53, 0.4), (0.28, -0.85, 0.4), (0.72, 0.53, -0.4), (-0.28, 0.85, -0.4), (-0.9, 0, -0.4), (-0.28, -0.85, -0.4), (0.72, -0.53, -0.4), (0, 0, -1)]
        _icf = [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5), (0, 5, 1), (1, 6, 2), (2, 7, 3), (3, 8, 4), (4, 9, 5), (5, 10, 1), (2, 6, 7), (3, 7, 8), (4, 8, 9), (5, 9, 10), (1, 10, 6), (11, 7, 6), (11, 8, 7), (11, 9, 8), (11, 10, 9), (11, 6, 10)]
        for k in range(len(_R) - 1):
            x0, y0, z0, yw = _R[k]; x1, y1 = _R[k + 1][0], _R[k + 1][1]
            if S.get('far'): _rg.seed(int(round(x0 * 10)) * 100003 + int(round(y0 * 10)))
            for step in range(10):                                           # every half metre of road
                t = (step + _rg.random()) / 10.0; px = x0 + (x1 - x0) * t; py = y0 + (y1 - y0) * t
                fx, fy = math.cos(yw), math.sin(yw); lx, ly = -fy, fx
                cx = px - lx * _LANE; cy = py - ly * _LANE                    # the road's middle
                for side in (1, -1):
                    # leaves: thick in the last half metre before the rail and just behind it, a few out on the shoulder, the odd one at the lane's edge
                    for n in range(7):
                        u = _rg.random(); lat = (5.25 + _rg.random() * 0.9) if u < 0.6 else ((4.3 + _rg.random() * 1.0) if u < 0.9 else (3.5 + _rg.random() * 0.8))
                        al = (_rg.random() - 0.5) * 0.5; x = cx + lx * lat * side + fx * al; y = cy + ly * lat * side + fy * al
                        g = _floor(x, y, z0)
                        if g is None: continue
                        L_ = 0.035 + _rg.random() ** 2 * 0.11; Wd = L_ * (0.28 + _rg.random() * 0.3); a = _rg.random() * 6.283; ca, sa = math.cos(a), math.sin(a); curl = L_ * (0.05 + _rg.random() * 0.22)
                        b = len(lv)
                        for (ux, uy, uz) in ((-L_ / 2, -Wd / 2, curl), (L_ / 2, -Wd / 2, 0.0), (L_ / 2, Wd / 2, curl * 0.6), (-L_ / 2, Wd / 2, 0.0)):
                            lv.append((g.x + ux * ca - uy * sa, g.y + ux * sa + uy * ca, g.z + 0.004 + uz))
                        lf.append((b, b + 1, b + 2, b + 3)); luv += [(0, 0), (1, 0), (1, 1), (0, 1)]; lcol.append(_rg.random())
                    # behind the rail, under the plants: the forest's own carpet of dead leaves, bigger ones (23 December)
                    for n in range(6 if os.environ.get('GROWTH', '0') != '0' else 0):
                        lat = 6.0 + _rg.random() ** 1.3 * (4.5 if side == -1 else 14.0); al = (_rg.random() - 0.5) * 0.5; x = cx + lx * lat * side + fx * al; y = cy + ly * lat * side + fy * al
                        g = _floor(x, y, z0)
                        if g is None or g.z < 0.6: continue
                        L_ = 0.06 + _rg.random() ** 2 * 0.18; Wd = L_ * (0.3 + _rg.random() * 0.3); a = _rg.random() * 6.283; ca, sa = math.cos(a), math.sin(a); curl = L_ * (0.05 + _rg.random() * 0.25)
                        b = len(lv)
                        for (ux, uy, uz) in ((-L_ / 2, -Wd / 2, curl), (L_ / 2, -Wd / 2, 0.0), (L_ / 2, Wd / 2, curl * 0.6), (-L_ / 2, Wd / 2, 0.0)):
                            lv.append((g.x + ux * ca - uy * sa, g.y + ux * sa + uy * ca, g.z + 0.006 + uz))
                        lf.append((b, b + 1, b + 2, b + 3)); luv += [(0, 0), (1, 0), (1, 1), (0, 1)]; lcol.append(_rg.random())
                    # stones: mostly on the shoulder's outer half, some at the lane's edge
                    for n in range(2):
                        if _rg.random() < 0.45: continue
                        lat = 4.2 + _rg.random() * 1.2 if _rg.random() < 0.8 else 3.6 + _rg.random() * 0.6
                        al = (_rg.random() - 0.5) * 0.5; x = cx + lx * lat * side + fx * al; y = cy + ly * lat * side + fy * al
                        g = _floor(x, y, z0)
                        if g is None: continue
                        r_ = 0.008 + _rg.random() ** 2 * 0.03; a = _rg.random() * 6.283; ca, sa = math.cos(a), math.sin(a); sq = 0.45 + _rg.random() * 0.35; el = 0.7 + _rg.random() * 0.7
                        b = len(sv)
                        for (ux, uy, uz) in _ico:
                            jx = 1 + (_rg.random() - 0.5) * 0.3; sv.append((g.x + (ux * el * jx * ca - uy * sa) * r_, g.y + (ux * el * jx * sa + uy * ca) * r_, g.z + (uz * sq + sq * 0.55) * r_))
                        sf += [(b + i0, b + i1, b + i2) for (i0, i1, i2) in _icf]
                    # a twig now and then, lying where the leaves gather
                    if _rg.random() < 0.12:
                        lat = 5.0 + _rg.random() * 1.2; x = cx + lx * lat * side; y = cy + ly * lat * side; g = _floor(x, y, z0)
                        if g is not None:
                            L_ = 0.12 + _rg.random() * 0.3; th = 0.003 + _rg.random() * 0.004; a = _rg.random() * 6.283; ca, sa = math.cos(a), math.sin(a); b = len(tv)
                            for (ux, uy, uz) in ((-L_ / 2, -th, 0), (L_ / 2, -th * 0.6, 0), (L_ / 2, th * 0.6, 0), (-L_ / 2, th, 0), (-L_ / 2, 0, th * 1.6), (L_ / 2, 0, th)):
                                tv.append((g.x + ux * ca - uy * sa, g.y + ux * sa + uy * ca, g.z + 0.002 + uz))
                            tf += [(b, b + 1, b + 5, b + 4), (b + 3, b + 4, b + 5, b + 2)]

        def _obj(name, verts, faces, mat):
            me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update(); o = bpy.data.objects.new(name, me); scn.collection.objects.link(o); me.materials.append(mat); return o
        # dry leaves: a leaf's outline cut from the face, browns and straw yellows, a pale midrib, light passing through a little
        lm = bpy.data.materials.new('litter_leaf'); lm.use_nodes = True; nt = lm.node_tree; N = nt.nodes; L = nt.links; pb = N['Principled BSDF']
        uvn = N.new('ShaderNodeTexCoord'); sx = N.new('ShaderNodeSeparateXYZ'); L.new(uvn.outputs['UV'], sx.inputs[0])
        def _m(op, a_, b_=None):
            n_ = N.new('ShaderNodeMath'); n_.operation = op
            for i_, v_ in enumerate((a_, b_)):
                if v_ is None: continue
                if isinstance(v_, (int, float)): n_.inputs[i_].default_value = v_
                else: L.new(v_, n_.inputs[i_])
            return n_.outputs[0]
        du = _m('SUBTRACT', sx.outputs['X'], 0.5); dv = _m('SUBTRACT', sx.outputs['Y'], 0.5)
        # outline: wide in the middle of its length, pointed at both ends:  |v| < 0.5 * (1 - (2u)^2)^0.8
        prof = _m('POWER', _m('SUBTRACT', 1.0, _m('POWER', _m('ABSOLUTE', _m('MULTIPLY', du, 2.0)), 2.0)), 0.8)
        inside = _m('LESS_THAN', _m('ABSOLUTE', dv), _m('MULTIPLY', prof, 0.5))
        at_ = N.new('ShaderNodeAttribute'); at_.attribute_name = 'tone'
        ramp = N.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].color = (0.085, 0.05, 0.028, 1); ramp.color_ramp.elements[1].color = (0.26, 0.19, 0.085, 1)          # (browns of dead leaves, a few straw-pale: the first ones were orange confetti)
        e_ = ramp.color_ramp.elements.new(0.6); e_.color = (0.15, 0.09, 0.045, 1); L.new(at_.outputs['Fac'], ramp.inputs['Fac'])
        rib = _m('LESS_THAN', _m('ABSOLUTE', dv), 0.035)
        ribc = N.new('ShaderNodeMix'); ribc.data_type = 'RGBA'; ribc.blend_type = 'MULTIPLY'; ribc.inputs[7].default_value = (1.35, 1.3, 1.15, 1); L.new(rib, ribc.inputs[0]); L.new(ramp.outputs['Color'], ribc.inputs[6])
        L.new(ribc.outputs[2], pb.inputs['Base Color']); pb.inputs['Roughness'].default_value = 0.75; L.new(inside, pb.inputs['Alpha'])
        try: pb.inputs['Subsurface Weight'].default_value = 0.0
        except Exception: pass
        try: lm.blend_method = 'CLIP'
        except Exception: pass
        lo = _obj('litter_leaves', lv, lf, lm)
        uvl = lo.data.uv_layers.new(name='UVMap'); uvl.data.foreach_set('uv', _np.array(luv, _np.float32).ravel())
        ta = lo.data.attributes.new('tone', 'FLOAT', 'FACE'); ta.data.foreach_set('value', _np.array(lcol, _np.float32))
        # stones: the grey-brown of the road's own aggregate, dusty and matt
        sm_ = bpy.data.materials.new('litter_stone'); sm_.use_nodes = True; sb = sm_.node_tree.nodes['Principled BSDF']; sb.inputs['Roughness'].default_value = 0.92
        sn = sm_.node_tree.nodes.new('ShaderNodeTexNoise'); sn.inputs['Scale'].default_value = 14.0
        sr = sm_.node_tree.nodes.new('ShaderNodeValToRGB'); sr.color_ramp.elements[0].color = (0.10, 0.095, 0.085, 1); sr.color_ramp.elements[1].color = (0.33, 0.30, 0.26, 1)
        sm_.node_tree.links.new(sn.outputs['Fac'], sr.inputs['Fac']); sm_.node_tree.links.new(sr.outputs['Color'], sb.inputs['Base Color'])
        so_ = _obj('litter_stones', sv, sf, sm_)
        for p_ in so_.data.polygons: p_.use_smooth = True
        tm_ = bpy.data.materials.new('litter_twig'); tm_.use_nodes = True; tb = tm_.node_tree.nodes['Principled BSDF']; tb.inputs['Base Color'].default_value = (0.09, 0.06, 0.035, 1); tb.inputs['Roughness'].default_value = 0.85
        if tv: _obj('litter_twigs', tv, tf, tm_)
        print('LITTER leaves', len(lf), 'stones', len(sf) // 20, 'twigs', len(tf) // 2, flush=True)
    except Exception:
        import traceback; traceback.print_exc()
    mark('litter')
