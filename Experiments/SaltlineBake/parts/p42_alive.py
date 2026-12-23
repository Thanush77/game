# SALTLINE bake part: runs inside bake.py's namespace. Owner: what is alive in the place (23 December, afternoon; path-traced frames only).
# "The location should feel live, not only the car": traffic coming the other way, a rickshaw, a parked car and a scooter at the
# stall, people there, on the verge, by the boats and on the beach, dogs, goats, hens, egrets, crows, banners in the wind, smoke from
# the stove, leaves blown over the road. The meshes are made ahead by alive/shapes.py (alive/*.npz) and only set out here.
# alive_time(t) moves all of it to the second t, in place (a film calls it for every frame; LIFE_T sets it for a still).
# ALIVE=0 leaves all of it out.
if DAY and not AREA_RUN and S.get('life') and os.environ.get('ALIVE', '1') != '0':
    # (one function: every part shares one namespace and later parts write over names, so all that the movers use must be the
    #  function's own. Only alive_time comes out.)
    def _alive_build(bpy=bpy, math=math, os=os, S=S, scn=scn, road=road, _gz=_gz, _Site=_Site, PARTS=PARTS, DAY=DAY):
        import traceback as _atb, random as _ar, numpy as _an
        from mathutils import Matrix as _AM, Vector as _AV
        from mathutils.bvhtree import BVHTree as _ABV
        _AD = os.path.join(os.path.dirname(PARTS), 'alive'); _arnd = _ar.Random(42); _MOVE = []; _acount = {}
        # ------------------------------------------------------------ materials
        def _amat(name, rgb, rough=0.6, metal=0.0, coat=0.0, emit=0.0, dirt=0.0, var=0.0, sheen=0.0):
            m = bpy.data.materials.get('alive_' + name)
            if m: return m
            m = bpy.data.materials.new('alive_' + name); m.use_nodes = True; nt = m.node_tree; pb = nt.nodes['Principled BSDF']; N = nt.nodes.new; Lk = nt.links.new
            pb.inputs['Base Color'].default_value = (*rgb, 1); pb.inputs['Roughness'].default_value = rough; pb.inputs['Metallic'].default_value = metal; pb.inputs['Coat Weight'].default_value = coat; pb.inputs['Coat Roughness'].default_value = 0.06; pb.inputs['Sheen Weight'].default_value = sheen
            if emit: pb.inputs['Emission Color'].default_value = (*rgb, 1); pb.inputs['Emission Strength'].default_value = emit
            if dirt or var:
                tc = N('ShaderNodeTexCoord'); nz = N('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 6.0 if dirt else 14.0; nz.inputs['Detail'].default_value = 7.0; Lk(tc.outputs['Object'], nz.inputs['Vector'])
                mx = N('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs[6].default_value = (*rgb, 1); mx.inputs[7].default_value = (0.27, 0.21, 0.145, 1) if dirt else (rgb[0] * .62, rgb[1] * .62, rgb[2] * .62, 1)
                if dirt:                                                            # road dust: thick over the sills, thin on the roof
                    sx = N('ShaderNodeSeparateXYZ'); Lk(tc.outputs['Object'], sx.inputs[0]); r1 = N('ShaderNodeMapRange'); r1.inputs[1].default_value = 1.0; r1.inputs[2].default_value = 0.25; r1.inputs[3].default_value = 0.12; r1.inputs[4].default_value = 1.0; Lk(sx.outputs['Z'], r1.inputs[0])
                    r2 = N('ShaderNodeMapRange'); r2.inputs[1].default_value = 0.3; r2.inputs[2].default_value = 0.7; r2.inputs[3].default_value = 0.35; r2.inputs[4].default_value = 1.0; Lk(nz.outputs['Fac'], r2.inputs[0])
                    a = N('ShaderNodeMath'); a.operation = 'MULTIPLY'; Lk(r1.outputs[0], a.inputs[0]); Lk(r2.outputs[0], a.inputs[1]); b = N('ShaderNodeMath'); b.operation = 'MULTIPLY'; Lk(a.outputs[0], b.inputs[0]); b.inputs[1].default_value = dirt; Lk(b.outputs[0], mx.inputs[0])
                    r3 = N('ShaderNodeMapRange'); r3.inputs[3].default_value = rough; r3.inputs[4].default_value = 0.85; Lk(b.outputs[0], r3.inputs[0]); Lk(r3.outputs[0], pb.inputs['Roughness'])
                    if coat: r4 = N('ShaderNodeMapRange'); r4.inputs[3].default_value = coat; r4.inputs[4].default_value = 0.0; Lk(b.outputs[0], r4.inputs[0]); Lk(r4.outputs[0], pb.inputs['Coat Weight'])
                else: r2 = N('ShaderNodeMapRange'); r2.inputs[1].default_value = 0.4; r2.inputs[2].default_value = 0.65; r2.inputs[4].default_value = var; Lk(nz.outputs['Fac'], r2.inputs[0]); Lk(r2.outputs[0], mx.inputs[0])
                Lk(mx.outputs[2], pb.inputs['Base Color'])
            return m
        def _glassmat():
            """a window: dim daylight through it, the sky and the road in it, a film of dust on it"""
            m = bpy.data.materials.new('alive_glass'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new; Lk = nt.links.new
            tr = N('ShaderNodeBsdfTransparent'); tr.inputs[0].default_value = (0.5, 0.56, 0.53, 1); gl = N('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value = 0.035; gl.inputs['Color'].default_value = (0.95, 0.97, 1.0, 1); fr = N('ShaderNodeFresnel'); fr.inputs['IOR'].default_value = 1.62; a = N('ShaderNodeMixShader'); Lk(fr.outputs[0], a.inputs[0]); Lk(tr.outputs[0], a.inputs[1]); Lk(gl.outputs[0], a.inputs[2])
            df = N('ShaderNodeBsdfDiffuse'); df.inputs[0].default_value = (0.3, 0.26, 0.2, 1); nz = N('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 5.0; nz.inputs['Detail'].default_value = 6.0; tc = N('ShaderNodeTexCoord'); Lk(tc.outputs['Object'], nz.inputs['Vector']); r = N('ShaderNodeMapRange'); r.inputs[1].default_value = 0.4; r.inputs[2].default_value = 0.75; r.inputs[3].default_value = 0.03; r.inputs[4].default_value = 0.17; Lk(nz.outputs['Fac'], r.inputs[0])
            b = N('ShaderNodeMixShader'); Lk(r.outputs[0], b.inputs[0]); Lk(a.outputs[0], b.inputs[1]); Lk(df.outputs[0], b.inputs[2]); out = N('ShaderNodeOutputMaterial'); Lk(b.outputs[0], out.inputs['Surface']); return m
        _aglass = _glassmat(); _adark = _amat('dark', (0.018, 0.018, 0.019), 0.65, dirt=0.35); _atyre = _amat('tyre', (0.022, 0.021, 0.02), 0.85, dirt=0.4); _arim = _amat('rim', (0.42, 0.42, 0.42), 0.38, 0.85, dirt=0.4)
        _alampf = _amat('lampf', (0.8, 0.8, 0.76), 0.12, coat=1.0); _alampon = _amat('lampon', (1.0, 0.93, 0.8), 0.2, emit=2.6); _alampr = _amat('lampr', (0.32, 0.012, 0.01), 0.18, coat=1.0); _aamber = _amat('amber', (0.7, 0.24, 0.02), 0.2, coat=1.0); _asack = _amat('sack', (0.42, 0.33, 0.2), 0.95, var=0.6); _acrate = _amat('crate', (0.26, 0.16, 0.085), 0.85, var=0.7)
        def _vmats(paint, second=(0.7, 0.68, 0.6), on=False, sack=None): return [_amat('paint_%d_%d_%d' % tuple(int(c * 999) for c in paint), paint, 0.42, coat=0.55, dirt=0.75), _aglass, _adark, _alampon if on else _alampf, _alampr, _amat('second_%d_%d_%d' % tuple(int(c * 999) for c in second), second, 0.6, dirt=0.5), _atyre, _arim, _aamber, _asack, _acrate]
        _SKIN = [(0.2, 0.105, 0.06), (0.27, 0.15, 0.09), (0.33, 0.19, 0.12), (0.15, 0.078, 0.045)]
        def _pmats(skin, up, lo, hair=(0.012, 0.01, 0.009), shoe=(0.05, 0.035, 0.028), hat=(0.5, 0.4, 0.22), bag=(0.07, 0.1, 0.045)):
            c = lambda k, rgb, **kw: _amat('%s_%d_%d_%d' % (k, *[int(v * 999) for v in rgb]), rgb, **kw)
            return [c('skin', _SKIN[skin % 4], rough=0.5), c('cloth', up, rough=0.92, var=0.35, sheen=0.25), c('cloth', lo, rough=0.92, var=0.4, sheen=0.2), c('hair', hair, rough=0.55), c('shoe', shoe, rough=0.7), c('cloth', hat, rough=0.8, var=0.4), c('cloth', bag, rough=0.9, var=0.45)]
        # ------------------------------------------------------------ meshes, each file brought in once
        _AMESH = {}; _AEX = {}
        def _amesh(name):
            if name in _AMESH: return _AMESH[name]
            z = _an.load(os.path.join(_AD, name + '.npz')); v = z['v'].astype(_an.float32); v = v / 2000.0 if z['v'].dtype == _an.int16 else v; f = z['f'].astype(_an.int32)
            me = bpy.data.meshes.new('alive_' + name); me.vertices.add(len(v)); me.vertices.foreach_set('co', v.ravel()); me.loops.add(f.size); me.loops.foreach_set('vertex_index', f.ravel())
            me.polygons.add(len(f)); me.polygons.foreach_set('loop_start', _an.arange(0, f.size, 3, dtype=_an.int32)); me.polygons.foreach_set('loop_total', _an.full(len(f), 3, _an.int32)); me.polygons.foreach_set('material_index', z['m'].astype(_an.int32)); me.polygons.foreach_set('use_smooth', _an.ones(len(f), bool))
            for k in range(11): me.materials.append(None)
            me.update(); _AMESH[name] = me; _AEX[name] = {k: z[k] for k in z.files if k in ('axles', 'wz')}
            return me
        def _aobj(name, mats, M=None, parent=None):
            o = bpy.data.objects.new('alive_' + name, _amesh(name)); scn.collection.objects.link(o)
            for k, sl in enumerate(o.material_slots): sl.link = 'OBJECT'; sl.material = mats[min(k, len(mats) - 1)]
            if parent: o.parent = parent
            if M is not None: o.matrix_local = M
            _acount[name.rstrip('0123456789')] = _acount.get(name.rstrip('0123456789'), 0) + 1
            return o
        # ------------------------------------------------------------ the road as a line: metre, metres toward the sea -> place, heading
        _al_rt = _an.array(S['route'], float); _al_seg = _an.r_[0, _an.cumsum(_an.hypot(_an.diff(_al_rt[:, 0]), _an.diff(_al_rt[:, 1])))]; _asites = {}
        for _d in S['life']: _asites.setdefault(_d['k'], _Site(_d))
        _ofs = []; _m0s = []
        for _d in S['life']:                                                            # where the line runs beside the road's middle, and its metres
            _k = int(_an.argmin(_an.hypot(_al_rt[:, 0] - _d['x'], _al_rt[:, 1] - _d['y']))); _e = (_d['x'] - _al_rt[_k, 0], _d['y'] - _al_rt[_k, 1]); _ofs.append(_e[0] * -_d['fy'] + _e[1] * _d['fx']); _m0s.append(_d['m'] - (_al_seg[_k] + _e[0] * _d['fx'] + _e[1] * _d['fy']))
        _aof = float(_an.median(_ofs)); _am0 = float(_an.median(_m0s)); _k = int(_an.argmin(_an.hypot(_al_rt[:, 0] - S['car']['pos'][0], _al_rt[:, 1] - S['car']['pos'][1]))); _al_M0 = _am0 + float(_al_seg[_k]) - 2.0          # the metre the car stands at: all that moves is counted from there
        try:
            _rm = road.data; _rv = _an.empty(len(_rm.vertices) * 3, _an.float32); _rm.vertices.foreach_get('co', _rv); _rw = _an.array(road.matrix_world, _an.float32); _rv = _rv.reshape(-1, 3) @ _rw[:3, :3].T + _rw[:3, 3]; _rm.calc_loop_triangles(); _rf = _an.empty(len(_rm.loop_triangles) * 3, _an.int32); _rm.loop_triangles.foreach_get('vertices', _rf); _rtree = _ABV.FromPolygons(_rv.tolist(), _rf.reshape(-1, 3).tolist())
        except Exception:
            _atb.print_exc(); _rtree = None
        def _aroad(m, o, ground=False):
            """place and heading at metre m, o metres toward the sea; on the road's own surface, or the ground's"""
            q = m - _am0; x = _an.interp(q, _al_seg, _al_rt[:, 0]); y = _an.interp(q, _al_seg, _al_rt[:, 1]); h = float(_an.interp(q, _al_seg, _an.unwrap(_al_rt[:, 3]))); z = float(_an.interp(q, _al_seg, _al_rt[:, 2])) - 1.17
            o = o + _aof; x += -math.sin(h) * o; y += math.cos(h) * o; hit = None
            if _rtree is not None and not ground: hit = _rtree.ray_cast(_AV((x, y, z + 3)), _AV((0, 0, -1)), 6.0)[0]
            return _AV((x, y, hit.z if hit else (_gz(x, y, z) if ground else z))), h
        print('LIFE road line: middle %.2f m from the driven line, its metre 0 at %.1f' % (_aof, _am0), flush=True)
        def _aM(p, h, pitch=0.0, roll=0.0): return _AM.Translation(p) @ _AM.Rotation(h, 4, 'Z') @ _AM.Rotation(-pitch, 4, 'Y') @ _AM.Rotation(roll, 4, 'X')
        # ------------------------------------------------------------ traffic
        def _inside(b, x, z, n=1):
            """who sits at the wheel, and beside him"""
            for k in range(n):
                o = _aobj('drive' if k == 0 else 'sit', _pmats(k + 1, ((0.42, 0.44, 0.45), (0.45, 0.2, 0.05))[k], (0.08, 0.08, 0.1), hat=(0.35, 0.3, 0.2)), None, b); o.matrix_local = _AM.Translation((x - 0.08, 0.34 * (1 - 2 * k), z)) @ _AM.Scale(0.9, 4)
        def _vehicle(name, mats, whl, R):
            b = _aobj(name, mats); ws = []; ex = _AEX[name]; wz = float(ex['wz'])
            for x, y in ex['axles']:
                for sg in ((1, -1) if y else (1,)): ws.append((_aobj(whl, mats, None, b), _AM.Translation((float(x), float(y) * sg, wz)) @ (_AM.Identity(4) if sg == 1 else _AM.Rotation(math.pi, 4, 'Z')), sg))
            def turn(d):
                for w, m, sg in ws: w.matrix_local = m @ _AM.Rotation(sg * d / R, 4, 'Y')
            turn(_arnd.uniform(0, 3)); return b, turn
        def _drive(b, turn, m0, v, o, way, half=1.3):
            """from metre m0 at v metres a second, o metres toward the sea; way 1: with us, -1: toward us"""
            def f(t):
                m = m0 + way * v * t; p, h = _aroad(m, o); a, _ = _aroad(m + way * half, o); c, _ = _aroad(m - way * half, o); h += 0 if way > 0 else math.pi
                b.matrix_world = _aM(p, h, math.atan2(a.z - c.z, 2 * half) + 0.003 * math.sin(t * 7.1 + m0), 0.004 * math.sin(t * 5.3 + m0)); turn(v * t)
            _MOVE.append(f)
        try:
            b, tr = _vehicle('pickup', _vmats((0.055, 0.17, 0.27), (0.62, 0.6, 0.5), on=True), 'wheelvan', 0.3); _inside(b, 0.95, 0.44, 1); _drive(b, tr, _al_M0 + 66, 13.0, 1.85, -1)
            b, tr = _vehicle('van', _vmats((0.72, 0.71, 0.66), (0.62, 0.6, 0.5), on=True), 'wheelvan', 0.3); _inside(b, 0.77, 0.44, 2); _drive(b, tr, _al_M0 + 128, 14.0, 1.8, -1)
            b, tr = _vehicle('hatch', _vmats((0.34, 0.035, 0.028), on=True), 'wheelcar', 0.285); _drive(b, tr, _al_M0 + 205, 15.0, 1.8, -1)
            b, tr = _vehicle('scooter', _vmats((0.12, 0.3, 0.33)), 'wheelsmall', 0.22); _drive(b, tr, _al_M0 + 58, 14.0, -4.5, 1, 0.55); r = _aobj('ride', _pmats(1, (0.5, 0.13, 0.035), (0.035, 0.05, 0.1), hat=(0.02, 0.021, 0.024), bag=(0.06, 0.085, 0.045)), None, b); r.matrix_local = _AM.Translation((-0.28, 0, 0.3)); r.material_slots[5].material = _amat('helmet', (0.02, 0.021, 0.024), 0.22, coat=1.0, dirt=0.2)
        except Exception:
            _atb.print_exc()
        # ------------------------------------------------------------ the stall: who stops there, who sells
        def _stand(s, name, mats, o, al, face, scale=1.0, dz=0.0, z=None, sway=0.012):
            """someone at a place of a site; face: 0 on along the road, pi/2 toward the sea"""
            ob = _aobj(name, mats); p = s.P(o, al, dz, z); ph = _arnd.uniform(0, 6)
            def f(t): ob.matrix_world = _aM(p, s.hd + face + 0.05 * math.sin(t * 0.5 + ph), sway * math.sin(t * 0.9 + ph), sway * 0.7 * math.sin(t * 0.63 + 2 * ph)) @ _AM.Scale(scale, 4)
            f(0.0); _MOVE.append(f); return ob
        def _still(s, name, mats, o, al, face, scale=1.0, tilt=0.0, dz=0.0): ob = _aobj(name, mats); ob.matrix_world = _aM(s.P(o, al, dz), s.hd + face, 0.0, tilt) @ _AM.Scale(scale, 4); return ob
        def _beastm(coat, dark=(0.02, 0.018, 0.016), pale=(0.7, 0.69, 0.64)): return [_amat('coat_%d_%d_%d' % tuple(int(c * 999) for c in coat), coat, 0.9, var=0.6, sheen=0.2), _amat('bdark', dark, 0.5), _amat('pale_%d' % int(pale[0] * 999), pale, 0.85)]
        try:
            s = _asites.get('stall')
            if s:
                b, tr = _vehicle('rickshaw', _vmats((0.04, 0.2, 0.09), (0.66, 0.44, 0.03)), 'wheelsmall', 0.22); b.matrix_world = _aM(s.P(7.7, -5.6, 0.035), s.hd + 0.12)
                b, tr = _vehicle('hatch', _vmats((0.5, 0.5, 0.48)), 'wheelcar', 0.285); b.matrix_world = _aM(s.P(7.6, 5.2, 0.035), s.hd - 0.1)
                b, tr = _vehicle('scooter', _vmats((0.36, 0.05, 0.03)), 'wheelsmall', 0.22); b.matrix_world = _aM(s.P(8.9, 1.9, 0.035), s.hd + 1.1, 0, 0.12)
                _still(s, 'bicycle', [_amat('frame', (0.03, 0.05, 0.11), 0.4, coat=0.4, dirt=0.4), _adark, _adark, _alampf, _alampr, _adark, _atyre, _arim], 12.9, -2.62, math.pi / 2, tilt=-0.14)
                _stand(s, 'standc', _pmats(0, (0.55, 0.52, 0.45), (0.1, 0.09, 0.08)), 12.0, -0.5, -math.pi / 2)                                # behind the counter
                _stand(s, 'stande', _pmats(1, (0.13, 0.25, 0.4), (0.24, 0.21, 0.16)), 10.05, 0.35, math.pi / 2 + 0.2, 1.0); _stand(s, 'standd', _pmats(2, (0.5, 0.17, 0.07), (0.1, 0.17, 0.25)), 9.95, 1.15, math.pi / 2 - 0.25, 0.95)
                _stand(s, 'standb', _pmats(0, (0.5, 0.42, 0.12), (0.07, 0.08, 0.1), hat=(0.1, 0.12, 0.2)), 8.6, -3.1, 2.2, 1.01)                                                              # the rickshaw's driver, waiting
                _still(s, 'sit', _pmats(3, (0.32, 0.35, 0.33), (0.13, 0.1, 0.08), hat=(0.3, 0.05, 0.04)), 8.65, -8.3, -math.pi / 2 + 0.1, dz=0.0)                                                            # on the bench
                _still(s, 'doglying', _beastm((0.36, 0.22, 0.11)), 10.2, 2.9, 2.6)
                for k in range(6):                                                    # hens scratching about
                    a, r_ = _arnd.uniform(0, 6.28), _arnd.uniform(0.5, 2.4); ob = _aobj('hen', _beastm((0.3, 0.12, 0.05) if k % 3 else (0.6, 0.56, 0.5), (0.25, 0.16, 0.05), (0.5, 0.03, 0.02))); c = s.P(9.4 + r_ * math.sin(a), 11.0 + r_ * math.cos(a), 0.0)
                    def f(t, ob=ob, c=c, k=k): ob.matrix_world = _aM(c + _AV((0.25 * math.sin(t * 0.4 + k * 2), 0.25 * math.cos(t * 0.33 + k), 0)), k * 1.7 + 0.8 * math.sin(t * 0.4 + k), -0.35 * max(0, math.sin(t * 2.3 + k * 1.9)) ** 3)
                    _MOVE.append(f)
                print('LIFE people, a rickshaw, a parked car, a scooter and a bicycle at the stall', flush=True)
        except Exception:
            _atb.print_exc()
        # ------------------------------------------------------------ walkers behind the rail, goats on the hill side, crows on the shoulder
        def _walker(kind, mats, m0, o, way, v=1.25, period=1.12, scale=1.0, path=None, ph=0.0):
            ms = [_amesh(kind + str(k)) for k in range(8)]; ob = _aobj(kind + '0', mats)
            def f(t):
                k = int(((t / period + ph) % 1.0) * 8) % 8; ob.data = ms[k]
                for i, sl in enumerate(ob.material_slots): sl.link = 'OBJECT'; sl.material = mats[min(i, len(mats) - 1)]
                if path: p, h = path(t)
                else: p, h = _aroad(m0 + way * v * t, o, True); h += 0 if way > 0 else math.pi
                ob.matrix_world = _aM(p, h) @ _AM.Scale(scale, 4)
            _MOVE.append(f)
        try:
            _walker('walka', _pmats(1, (0.5, 0.49, 0.45), (0.09, 0.1, 0.13), hat=(0.33, 0.05, 0.04)), _al_M0 + 20, 6.35, 1); _walker('walkb', _pmats(2, (0.5, 0.3, 0.06), (0.22, 0.05, 0.1)), _al_M0 + 21.1, 6.25, 1, period=1.06, scale=0.94, ph=0.4)
            _walker('walka', _pmats(3, (0.08, 0.18, 0.13), (0.27, 0.23, 0.17), hat=(0.45, 0.42, 0.36)), _al_M0 + 78, 6.3, -1, ph=0.2)
            for k, (dm, o, kind, col) in enumerate(((27, -7.0, 'goata', (0.42, 0.36, 0.28)), (29.5, -7.6, 'goatb', (0.09, 0.07, 0.055)), (31, -6.9, 'goata', (0.24, 0.13, 0.07)))):
                p, h = _aroad(_al_M0 + dm, o, True); ob = _aobj(kind, _beastm(col)); ob.matrix_world = _aM(p, h + _arnd.uniform(0, 6.28)) @ _AM.Scale(0.85 + 0.12 * (k == 1), 4)
            for k in range(5):
                p, h = _aroad(_al_M0 + 52 + 2.1 * k + _arnd.uniform(-.8, .8), 4.75 + _arnd.uniform(-.25, .25)); ob = _aobj('crow', _beastm((0.05, 0.045, 0.04), (0.012, 0.012, 0.014))); hh = _arnd.uniform(0, 6.28)
                def f(t, ob=ob, p=p, hh=hh, k=k): ob.matrix_world = _aM(p, hh + 0.5 * math.sin(t * 0.7 + k), -0.5 * max(0, math.sin(t * 3.1 + 2 * k)) ** 4) @ _AM.Scale(1.15, 4)
                _MOVE.append(f)
        except Exception:
            _atb.print_exc()
        # ------------------------------------------------------------ the landing and the beaches
        def _shore(s):
            ob = ow = None
            for o in range(9, 120):
                z = s.P(o).z
                if ob is None and z < 1.6: ob = float(o)
                if z < 0.3: ow = float(o); break
            return ob, ow
        try:
            s = _asites.get('landing')
            if s:
                ob_, ow = _shore(s)
                if ow:
                    _stand(s, 'bend', _pmats(0, (0.45, 0.47, 0.45), (0.1, 0.15, 0.22)), ow - 8.0, -14.4, -0.5); _stand(s, 'standa', _pmats(3, (0.12, 0.27, 0.34), (0.2, 0.17, 0.13)), ow - 9.0, -11.0, -2.4); _stand(s, 'stande', _pmats(1, (0.45, 0.09, 0.06), (0.3, 0.27, 0.2)), ow - 7.4, -18.3, 1.2)
                    _stand(s, 'standb', _pmats(1, (0.5, 0.48, 0.4), (0.06, 0.09, 0.17), hat=(0.5, 0.42, 0.1)), ow - 5.2, 18.2, 2.6); _stand(s, 'bend', _pmats(3, (0.28, 0.32, 0.1), (0.16, 0.12, 0.1)), ow - 8.6, 14.6, 0.9)
                    _stand(s, 'standa', _pmats(2, (0.5, 0.3, 0.1), (0.1, 0.1, 0.11)), ow + 24.0, 10.6, 1.4, z=1.47); _stand(s, 'standd', _pmats(0, (0.12, 0.34, 0.3), (0.36, 0.09, 0.08)), 26.0 if ow > 32 else ow - 11, 1.6, -0.6)
                    _still(s, 'dog', _beastm((0.45, 0.36, 0.24)), ow - 10.0, -8.6, -2.0)
                    print('LIFE people at the landing, waterline at %.0f m' % ow, flush=True)
            for d in S['life']:
                if d['k'] != 'beach': continue
                s = _Site(d); ob_, ow = _shore(s)
                if ob_ is None or ow is None or ow - ob_ < 7: continue
                for k in range(_arnd.randint(2, 5)): ob = _aobj('egret', _beastm((0.62, 0.36, 0.05), (0.03, 0.028, 0.025), (0.8, 0.8, 0.77))); ob.matrix_world = _aM(s.P(ow - _arnd.uniform(0.2, 2.5), _arnd.uniform(-22, 22)), _arnd.uniform(0, 6.28)) @ _AM.Scale(_arnd.uniform(0.85, 1.05), 4)
                if d.get('i', 0) % 6 == 3:                                             # the pitch: seven children after one ball
                    mid = (ob_ + ow) / 2; shirts = [(0.5, 0.06, 0.04), (0.07, 0.2, 0.46), (0.55, 0.42, 0.05), (0.5, 0.5, 0.46), (0.07, 0.3, 0.14), (0.45, 0.2, 0.04), (0.1, 0.12, 0.25)]
                    for k in range(7):
                        ax, ay, w, q = _arnd.uniform(1.5, 3.2), _arnd.uniform(2.0, 4.5), _arnd.uniform(0.5, 0.8), _arnd.uniform(0, 6.28); co_, ca = mid + _arnd.uniform(-1.8, 1.8), _arnd.uniform(-5.5, 5.5)
                        def pth(t, s=s, ax=ax, ay=ay, w=w, q=q, co_=co_, ca=ca):
                            g = lambda u: s.P(co_ + ax * math.sin(w * u + q), ca + ay * math.cos(w * u * 0.9 + 2 * q)); a, b_ = g(t), g(t + 0.05); return a, math.atan2(b_.y - a.y, b_.x - a.x)
                        _walker('run', _pmats(k, shirts[k], (0.08, 0.09, 0.14) if k % 2 else (0.32, 0.3, 0.27)), 0, 0, 1, period=0.72, scale=_arnd.uniform(0.7, 0.82), path=pth, ph=_arnd.random())
                    bm_ = bpy.data.meshes.new('alive_ball'); import bmesh as _abm; bb = _abm.new(); _abm.ops.create_icosphere(bb, subdivisions=3, radius=0.11); bb.to_mesh(bm_); bb.free(); bm_.materials.append(_amat('ball', (0.7, 0.7, 0.66), 0.5, var=0.8)); ball = bpy.data.objects.new('alive_ball', bm_); scn.collection.objects.link(ball)
                    def f(t, s=s, mid=mid, ball=ball): ball.location = s.P(mid + 2.2 * math.sin(0.7 * t), 3.5 * math.cos(0.5 * t + 1), 0.11 + 0.9 * abs(math.sin(1.9 * t + 0.6)))
                    _MOVE.append(f); print('LIFE children on the beach pitch at', d['m'], flush=True)
        except Exception:
            _atb.print_exc()
        # ------------------------------------------------------------ one wind, off the sea
        _p0, _h0 = _aroad(_al_M0 + 60, 0.0); _WD = _AV((math.sin(_h0) + math.cos(_h0) * 0.35, -math.cos(_h0) + math.sin(_h0) * 0.35, 0)).normalized()          # (off the sea, a little along the road: the same wind as in p59_wind.py)
        def _grid(name, nx, ny, mat):
            """a sheet whose corners are set every time: returns the object's mesh"""
            i, j = _an.meshgrid(_an.arange(nx), _an.arange(ny), indexing='ij'); a = (i * (ny + 1) + j).ravel(); q = _an.stack([a, a + ny + 1, a + ny + 2, a + 1], -1).astype(_an.int32); me = bpy.data.meshes.new(name); me.vertices.add((nx + 1) * (ny + 1)); me.loops.add(q.size); me.loops.foreach_set('vertex_index', q.ravel()); me.polygons.add(len(q)); me.polygons.foreach_set('loop_start', _an.arange(0, q.size, 4, dtype=_an.int32)); me.polygons.foreach_set('loop_total', _an.full(len(q), 4, _an.int32)); me.polygons.foreach_set('use_smooth', _an.ones(len(q), bool)); me.materials.append(mat); me.update(); o = bpy.data.objects.new(name, me); scn.collection.objects.link(o); return me
        def _cloth(name, rgb):
            m = _amat('flag_' + name, rgb, 0.85, var=0.3)
            try:
                nt = m.node_tree
                if not nt.nodes.get('thin'):                                               # thin cloth: the sun comes through it
                    tr = nt.nodes.new('ShaderNodeBsdfTranslucent'); tr.name = 'thin'; tr.inputs[0].default_value = (*rgb, 1); ms = nt.nodes.new('ShaderNodeMixShader'); ms.inputs[0].default_value = 0.4; out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'][0]; nt.links.new(nt.nodes['Principled BSDF'].outputs[0], ms.inputs[1]); nt.links.new(tr.outputs[0], ms.inputs[2]); nt.links.new(ms.outputs[0], out.inputs[0])
            except Exception: _atb.print_exc()
            return m
        def _banner(foot, H, w, h, rgb, name, ph):
            """a pole with a tall banner, or a flag, streaming down the wind"""
            nx, ny = 26, 16; me = _grid('alive_flag', nx, ny, _cloth(name, rgb)); u, v = [a.astype(float) for a in _an.meshgrid(_an.arange(nx + 1) / nx, _an.arange(ny + 1) / ny, indexing='ij')]; side = _AV((-_WD.y, _WD.x, 0))
            def f(t):
                a = 5.2 * t + ph; d = 0.17 * w ** 0.5 * u ** 0.8 * _an.sin(7.5 * u - a + 1.3 * v) + 0.06 * u * _an.sin(16 * u - 1.9 * a + 5 * v); x = u * w * (0.93 - 0.05 * _an.sin(a * 0.4)); z = H - v * h - 0.22 * w * u ** 1.6 * (1 + 0.35 * _an.sin(0.6 * a)) + 0.03 * u * _an.sin(9 * u - a)
                co_ = _an.stack([foot.x + _WD.x * x + side.x * d, foot.y + _WD.y * x + side.y * d, foot.z + z], -1).astype(_an.float32); me.vertices.foreach_set('co', co_.ravel()); me.update()
            _MOVE.append(f)
            pm = bpy.data.meshes.new('alive_pole'); n = 8; vs = [(foot.x + 0.022 * math.cos(k * math.tau / n), foot.y + 0.022 * math.sin(k * math.tau / n), foot.z + z) for z in (-0.4, H + 0.12) for k in range(n)]; pm.from_pydata(vs, [], [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)] + [tuple(range(n, 2 * n))]); pm.materials.append(_arim); scn.collection.objects.link(bpy.data.objects.new('alive_pole', pm))
        try:
            s = _asites.get('stall')
            if s:
                for k, (al, rgb, nm) in enumerate(((11.8, (0.62, 0.42, 0.03), 'yel'), (14.8, (0.5, 0.05, 0.035), 'red'), (17.8, (0.05, 0.2, 0.42), 'blu'))): _banner(s.P(7.1, al), 3.6, 0.75, 2.1, rgb, nm, k * 1.7)
            s = _asites.get('landing')
            if s:
                _, ow = _shore(s)
                if ow:
                    for k, al in enumerate((-20.5, -12.0, 20.5)): _banner(s.P(ow - 6.5, al, 0.4), 2.7, 0.7, 0.45, ((0.5, 0.05, 0.035), (0.62, 0.42, 0.03), (0.6, 0.6, 0.56))[k], ('red', 'yel', 'whi')[k], k * 2.1)
        except Exception:
            _atb.print_exc()
        # ------------------------------------------------------------ leaves on the wind, over the road
        def _leaves():
            nl = 60; lm = _amat('leaf', (0.24, 0.15, 0.06), 0.8, var=0.6); me = bpy.data.meshes.new('alive_leaves'); base = _an.array([(-1, 0, 0), (-.35, .34, .1), (-.35, -.34, .1), (.35, .3, .12), (.35, -.3, .12), (1, 0, .05)], _an.float32); fc = [(0, 2, 1), (1, 2, 4, 3), (3, 4, 5)]
            me.from_pydata([(0, 0, 0)] * (6 * nl), [], [tuple(i + 6 * k for i in q) for k in range(nl) for q in fc]); me.materials.append(lm); scn.collection.objects.link(bpy.data.objects.new('alive_leaves', me)); rs = _an.random.RandomState(8)
            lp = _an.stack([rs.uniform(0, 110, nl), rs.uniform(-5, 6, nl)], -1); lh = rs.gamma(1.2, 0.35, nl); lv = rs.uniform(1.6, 4.0, nl); ls = rs.uniform(0.02, 0.045, nl); lr = rs.uniform(0, 6.28, (nl, 3)); lw = rs.uniform(-7, 7, (nl, 3))
            def f(t):
                out = _an.empty((nl, 6, 3), _an.float32)
                for k in range(nl):
                    m = _al_M0 + 6 + (lp[k, 0] + lv[k] * t) % 110; p, _ = _aroad(m, float(_an.clip(lp[k, 1] - 0.35 * lv[k] * (t % 9), -5, 6))); a = lr[k] + lw[k] * t; R = _AM.Rotation(a[2], 3, 'Z') @ _AM.Rotation(a[0], 3, 'X') @ _AM.Rotation(a[1], 3, 'Y'); out[k] = base * ls[k] @ _an.array(R).T + _an.array((p.x, p.y, p.z + 0.03 + lh[k] * abs(math.sin(1.3 * t + lr[k, 0]))))
                me.vertices.foreach_set('co', out.ravel()); me.update()
            _MOVE.append(f)
        try: _leaves()
        except Exception:
            _atb.print_exc()
        # ------------------------------------------------------------ terns crossing low over the road and the beach, their wings beating
        def _terns():
            nb = 11; rs = _an.random.RandomState(3); me = bpy.data.meshes.new('alive_birds'); nv = 8 + 12; fcs = []
            for k in range(nb): b0 = k * nv; fcs += [tuple(b0 + i for i in q) for q in ((0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1), (1, 5, 2), (2, 5, 3), (3, 5, 4), (4, 5, 1), (5, 6, 7), (8, 9, 11, 10), (10, 11, 13, 12), (14, 16, 17, 15), (16, 18, 19, 17))]
            me.from_pydata([(0, 0, 0)] * (nb * nv), [], fcs); me.materials.append(_amat('tern', (0.62, 0.63, 0.63), 0.8)); scn.collection.objects.link(bpy.data.objects.new('alive_birds', me)); bq = _an.stack([rs.uniform(25, 150, nb), rs.uniform(-2, 45, nb), rs.uniform(7, 19, nb)], -1); bph = rs.uniform(0, 6.28, nb); bh = rs.uniform(-0.5, 0.5, nb) + _an.where(rs.rand(nb) > .5, 0, math.pi)
            def f(t):
                out = _an.empty((nb, nv, 3), _an.float32)
                for k in range(nb):
                    w = 0.55 * math.sin(9.5 * t + bph[k]) + 0.12; w2 = 0.6 * math.sin(9.5 * t + bph[k] - 0.9); v = out[k]
                    v[:8] = [(.2, 0, 0), (.06, .035, 0), (.06, 0, .035), (.06, -.035, 0), (.06, 0, -.035), (-.17, 0, 0), (-.27, .05, 0), (-.27, -.05, 0)]
                    for j, sg in enumerate((1, -1)):
                        y1, z1 = .2 * math.cos(w), .2 * math.sin(w); y2, z2 = y1 + .27 * math.cos(w * .4 + w2), z1 + .27 * math.sin(w * .4 + w2); v[8 + 6 * j:14 + 6 * j] = [(.08, .02 * sg, .02), (-.05, .02 * sg, .02), (.11, y1 * sg, z1), (-.02, y1 * sg, z1), (-.02, y2 * sg, z2), (-.05, y2 * sg * .97, z2)]
                    p, h = _aroad(_al_M0 + float(bq[k, 0]) + 0.0, float(bq[k, 1])); h = h + bh[k]; r_ = 8.0 * t; p = p + _AV((math.cos(h) * r_, math.sin(h) * r_, float(bq[k, 2]) + 0.5 * math.sin(0.8 * t + bph[k]) - p.z + 9.0)); c, sn = math.cos(h), math.sin(h); x, y = v[:, 0].copy(), v[:, 1].copy(); v[:, 0] = p.x + x * c - y * sn; v[:, 1] = p.y + x * sn + y * c; v[:, 2] += p.z
                me.vertices.foreach_set('co', out.ravel()); me.update()
            _MOVE.append(f)
        try: _terns()
        except Exception:
            _atb.print_exc()
        # ------------------------------------------------------------ the stove's smoke: a thin plume the wind lays over
        def _smoke():
            s = _asites.get('stall')
            if s and os.environ.get('ALIVE_SMOKE', '1') != '0':
                foot = s.P(13.2, 3.1, 0.9); m = bpy.data.materials.new('alive_smoke'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new; Lk = nt.links.new
                def mth(op, a, b=None, c=None):
                    q = N('ShaderNodeMath'); q.operation = op
                    for k, vv in enumerate((a, b, c)):
                        if vv is None: continue
                        if isinstance(vv, (int, float)): q.inputs[k].default_value = vv
                        else: Lk(vv, q.inputs[k])
                    return q.outputs[0]
                tc = N('ShaderNodeTexCoord'); sx = N('ShaderNodeSeparateXYZ'); Lk(tc.outputs['Object'], sx.inputs[0]); X, Y, Z = sx.outputs                # x down the wind, z up from the stove
                mp = N('ShaderNodeMapping'); Lk(tc.outputs['Object'], mp.inputs[0]); nz = N('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 2.6; nz.inputs['Detail'].default_value = 5.0; nz.inputs['Distortion'].default_value = 0.7; Lk(mp.outputs[0], nz.inputs['Vector'])
                wob = mth('MULTIPLY', mth('SUBTRACT', nz.outputs['Fac'], 0.5), mth('MULTIPLY', Z, 0.5)); cx = mth('MULTIPLY', mth('POWER', mth('MAXIMUM', Z, 0.0), 1.35), 0.55); rx_ = mth('SUBTRACT', mth('ADD', X, wob), cx); ry_ = mth('ADD', Y, wob); r2 = mth('ADD', mth('MULTIPLY', rx_, rx_), mth('MULTIPLY', ry_, ry_)); w = mth('ADD', mth('MULTIPLY', Z, 0.17), 0.07); g = mth('EXPONENT', mth('MULTIPLY', mth('DIVIDE', r2, mth('MULTIPLY', w, w)), -1.0)); n2 = mth('MAXIMUM', mth('SUBTRACT', mth('MULTIPLY', nz.outputs['Fac'], 2.4), 0.75), 0.0); fade = mth('DIVIDE', 1.0, mth('ADD', 1.0, mth('MULTIPLY', mth('MULTIPLY', Z, Z), 1.1))); top = mth('MAXIMUM', mth('SUBTRACT', 1.0, mth('DIVIDE', Z, 4.4)), 0.0)
                pv = N('ShaderNodeVolumePrincipled'); pv.inputs['Color'].default_value = (0.78, 0.8, 0.83, 1); Lk(mth('MULTIPLY', mth('MULTIPLY', mth('MULTIPLY', g, n2), mth('MULTIPLY', fade, top)), 3.2), pv.inputs['Density']); out = N('ShaderNodeOutputMaterial'); Lk(pv.outputs[0], out.inputs['Volume'])
                me = bpy.data.meshes.new('alive_smoke'); me.from_pydata([(x, y, z) for z in (0, 4.4) for y in (-1.4, 1.4) for x in (-0.8, 5.2)], [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]); me.materials.append(m); ob = bpy.data.objects.new('alive_smoke', me); scn.collection.objects.link(ob); ob.matrix_world = _AM.Translation(foot) @ _AM.Rotation(math.atan2(_WD.y, _WD.x), 4, 'Z')
                def f(t): mp.inputs['Location'].default_value = (-0.55 * t, 0.05 * t, -0.75 * t)
                _MOVE.append(f)
        try: _smoke()
        except Exception:
            _atb.print_exc()
        # ------------------------------------------------------------ time
        def alive_time(t):
            """everything alive, at the second t"""
            for f in _MOVE:
                try: f(float(t))
                except Exception: _atb.print_exc()
        import time as _atm; _t0 = _atm.time(); alive_time(float(os.environ.get('LIFE_T', '0') or 0)); bpy.context.view_layer.update()
        print('LIFE alive:', ', '.join('%d %s' % (v, k) for k, v in sorted(_acount.items())), '; %d moving things, one step takes %.2f s' % (len(_MOVE), _atm.time() - _t0), flush=True)
        return alive_time
    try: alive_time = _alive_build()
    except Exception:
        import traceback; traceback.print_exc()
mark('alive')
