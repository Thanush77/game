# SALTLINE bake part: runs inside bake.py's namespace. Owner: the far world's own detail (23 December).
#   1. the islets in the bay, each a mesh of its own (4 to 6 m a point): hills, a rocky shore with cliffs in places and beaches in
#      others, sea stacks, forest by the crown (the material is p55's far_canopy), and a broken white line of surf at their feet;
#   2. what people built over there: hamlets along the far shore, a lighthouse with its keeper's house, two radio masts;
#   3. cloud shadows: the sun shaded in patches over the far sea and the far land (never over the road near the camera);
#   4. gulls: a few over the shore, a few high up.
# 1 and 2 are named far_mountains_*, so the game's backdrop (p90_area.py) draws them and then clears them away like the ranges.
# 3 and 4 are for the frames rendered here only.
import bmesh as _bm6, numpy as _np6, random as _rd6
from mathutils import noise as _mn6, Matrix as _Mx6
_R6 = _rd6.Random(23)
_cam6 = Vector(S.get('far', S['cam'])['pos'])

def _islet_h(x, y, ix, iy, ih, iw, sd, stacks):
    u0 = (x - ix) / iw; v0 = (y - iy) / iw
    z = -20.0
    if u0 * u0 + v0 * v0 < 3.3:
        # each islet lies its own way and is longer than it is wide; its outline has points and coves at two sizes
        ar = sd * 1.7; ca = math.cos(ar); sa = math.sin(ar); u = u0 * ca + v0 * sa; v = (-u0 * sa + v0 * ca) * (1.25 + 0.5 * ((sd * 0.37) % 1.0))
        uu = u + _mn6.noise(Vector((u * 1.4 + sd, v * 1.4, 0.5))) * 0.34 + _mn6.noise(Vector((u * 4.1 + sd, v * 4.1, 2.5))) * 0.09
        vv = v + _mn6.noise(Vector((u * 1.4, v * 1.4 + sd, 9.5))) * 0.34 + _mn6.noise(Vector((u * 4.1, v * 4.1 + sd, 6.5))) * 0.09
        a2 = sd * 2.399
        c1 = 1.0 - math.hypot(uu, vv); c2 = (1.0 - math.hypot(uu - 0.62 * math.cos(a2), vv - 0.62 * math.sin(a2)) / 0.6) * 0.6
        coast = max(c1, c2)
        if coast > 0.0:
            h1 = max(c1, 0.0) ** 0.75 * ih; h2 = max(c2 / 0.6, 0.0) ** 0.75 * ih * 0.55
            h = max(h1, h2) + 0.3 * min(h1, h2)
            fr = _mn6.fractal(Vector((x * 0.004, y * 0.004, sd)), 0.8, 2.0, 5, noise_basis='PERLIN_ORIGINAL')
            rg = _mn6.ridged_multi_fractal(Vector((x * 0.0035, y * 0.0035, sd + 3.0)), 0.9, 2.1, 5, 1.0, 2.0, noise_basis='PERLIN_ORIGINAL')
            h *= max(0.3, 0.7 + 0.6 * fr) * (0.5 + 0.42 * min(rg, 2.0))              # (shoulders, saddles and gullies: the first islets were plain domes)
            cl = 0.5 + 0.5 * _mn6.noise(Vector((x * 0.0045 + 7.0, y * 0.0045, sd)))
            rise = (1.5 + 24.0 * cl ** 2.2) * _sst(0.0, 0.045 + 0.03 * (1.0 - cl), coast)             # a cliff here, a beach there
            fine = 1.6 * _mn6.fractal(Vector((x * 0.05, y * 0.05, sd)), 0.6, 2.1, 3, noise_basis='PERLIN_ORIGINAL') * _sst(0.0, 0.08, coast)
            z = max(rise + h + fine, 0.6 * _sst(0.0, 0.02, coast))
        else:
            z = max(-20.0, coast * iw * 0.11)                                                          # a shelf falling a hand in a stride
    for sx, sy, sr, sh in stacks:
        q = ((x - sx) ** 2 + (y - sy) ** 2) / (sr * sr)
        if q < 1.0:
            zs = sh * (1.0 - q) ** 0.55 * (0.8 + 0.35 * _mn6.noise(Vector((x * 0.06, y * 0.06, sd + 5.0)))) - 1.0
            if zs > z: z = zs
    return z

FAR_ISLETS6 = []          # (centre x, y, height, radius, seed, stacks): p56's own list, for whoever needs the islets' ground
try:
    if not NEW_ISLETS: raise RuntimeError('FAR_ISLETS=0: the islets stay in the ring')
    _imat = bpy.data.materials.new('far_islet'); _imat.use_nodes = True
    far_canopy(_imat.node_tree, land=True)
    if SKY_SOFT is not None: _imat.node_tree.links.new(far_air(_imat.node_tree, _imat.node_tree.nodes['Principled BSDF'].outputs[0]), _imat.node_tree.nodes['Material Output'].inputs['Surface'])
    # the surf: white water lying on the sea round the shore, thick at the rock, torn and thinning outward
    _fmat = bpy.data.materials.new('far_surf'); _fmat.use_nodes = True; _fn = _fmat.node_tree; _fp = _fn.nodes['Principled BSDF']
    _fp.inputs['Base Color'].default_value = (0.82, 0.84, 0.84, 1); _fp.inputs['Roughness'].default_value = 0.7
    _fa = _fn.nodes.new('ShaderNodeAttribute'); _fa.attribute_name = 'foam'
    _fg = _fn.nodes.new('ShaderNodeNewGeometry'); _fno = _fn.nodes.new('ShaderNodeTexNoise'); _fno.inputs['Scale'].default_value = 0.09; _fno.inputs['Detail'].default_value = 5; _fn.links.new(_fg.outputs['Position'], _fno.inputs['Vector'])
    _fmr = _fn.nodes.new('ShaderNodeMapRange'); _fmr.inputs[1].default_value = 0.36; _fmr.inputs[2].default_value = 0.6; _fn.links.new(_fno.outputs['Fac'], _fmr.inputs[0])
    _fpw = _fn.nodes.new('ShaderNodeMath'); _fpw.operation = 'POWER'; _fpw.inputs[1].default_value = 1.4; _fn.links.new(_fa.outputs['Fac'], _fpw.inputs[0])
    _fmu = _fn.nodes.new('ShaderNodeMath'); _fmu.operation = 'MULTIPLY'; _fn.links.new(_fmr.outputs[0], _fmu.inputs[0]); _fn.links.new(_fpw.outputs[0], _fmu.inputs[1])
    _fmx = _fn.nodes.new('ShaderNodeMath'); _fmx.operation = 'MAXIMUM'; _fn.links.new(_fmu.outputs[0], _fmx.inputs[0])
    _fed = _fn.nodes.new('ShaderNodeMapRange'); _fed.inputs[1].default_value = 0.82; _fed.inputs[2].default_value = 1.0; _fed.inputs[3].default_value = 0.0; _fed.inputs[4].default_value = 0.9; _fn.links.new(_fa.outputs['Fac'], _fed.inputs[0])
    _fn.links.new(_fed.outputs[0], _fmx.inputs[1])                                                      # (a solid white edge right at the rock)
    _ftr = _fn.nodes.new('ShaderNodeBsdfTransparent'); _fms = _fn.nodes.new('ShaderNodeMixShader')
    _fn.links.new(_fmx.outputs[0], _fms.inputs[0]); _fn.links.new(_ftr.outputs[0], _fms.inputs[1]); _fn.links.new(_fp.outputs[0], _fms.inputs[2])
    _fn.links.new(_fms.outputs[0], _fn.nodes['Material Output'].inputs['Surface'])
    for _k, (_ix, _iy, _ih, _iw) in enumerate(isl):
        _sd = 3.7 + _k * 1.913; _st = []
        for _q in range(3):                                                                           # sea stacks off the shore
            _a = _R6.random() * 6.283; _rr = _iw * (1.12 + 0.3 * _R6.random())
            _st.append((_ix + math.cos(_a) * _rr, _iy + math.sin(_a) * _rr, 20.0 + 22.0 * _R6.random(), 8.0 + 20.0 * _R6.random()))
        FAR_ISLETS6.append((_ix, _iy, _ih, _iw, _sd, _st))
        _s = 4.0 if _iw <= 270 else (5.0 if _iw <= 340 else 6.0); _E = 1.8 * _iw; _n = int(2 * _E / _s) + 1
        _z = _np6.empty((_n, _n), _np6.float32)
        for _j in range(_n):
            _y = _iy - _E + _j * _s
            for _i in range(_n): _z[_j, _i] = _islet_h(_ix - _E + _i * _s, _y, _ix, _iy, _ih, _iw, _sd, _st)
        # what grows on it, and the trees themselves: every corner lifted to its crown, so the crest and the slopes are rough with forest
        # (they were smooth hills with a green pattern on them); bare rock where the ground is steep or the sea has cut it
        _gy, _gx = _np6.gradient(_z, _s); _sl = _np6.hypot(_gx, _gy); _J, _I = _np6.mgrid[0:_n, 0:_n]; _h1 = fw_hash(_I * 3 + _k, _J * 3 + 7, 61); _px = (_I * _s); _py = (_J * _s); _n9 = fw_fbm(_px / 70.0, _py / 70.0, 400 + _k, 4)
        _P9 = _np6.pad(_z, 5, mode='edge'); _cur = _z - 0.25 * (_P9[:-10, 5:-5] + _P9[10:, 5:-5] + _P9[5:-5, :-10] + _P9[5:-5, 10:])          # (above or below its surroundings: a rib or a gully)
        _g9 = fw_gully(_px, _py, _gx, _gy, 48.0, 500 + _k); _z = _np6.where(_z > 3.0, _z + 2.2 * _g9 * fw_step(0.2, 0.7, _sl) * fw_step(3.0, 20.0, _z), _z).astype(_np6.float32)
        _rk = _np6.maximum(fw_step(0.95, 1.4, _sl + 0.35 * _n9), fw_step(0.35, 0.7, _sl) * fw_step(13.0, 7.0, _z + 5.0 * _n9)) * fw_step(0.5, 2.0, _z)
        _gs = fw_step(0.34, 0.46, fw_fbm(_px / 190.0, _py / 190.0, 430 + _k, 4, 0.6)) * fw_step(4.0, 9.0, _z) * (1 - _rk) * fw_step(0.7, 0.4, _sl)
        _tr = (1 - _np6.clip(_rk + _gs, 0, 1)) * fw_step(3.0, 11.0, _z) * (8.5 * fw_crowns(_px, _py, 13.0, 160 + _k) + 1.0 * _h1 + 2.0 * _n9)
        _tone = _np6.clip(0.5 + 0.045 * _cur + 0.16 * _g9 + 0.3 * _n9, 0, 1); _LC = _np6.stack([_tone, _rk, _np6.zeros_like(_z), _gs], -1).reshape(-1, 4).astype(_np6.float32)
        _bare9 = _z; _z = (_z + _np6.maximum(_tr, 0)).astype(_np6.float32)
        _xs = (_ix - _E + _np6.arange(_n) * _s).astype(_np6.float32); _ys = (_iy - _E + _np6.arange(_n) * _s).astype(_np6.float32)
        _X, _Y = _np6.meshgrid(_xs, _ys); _V = _np6.stack([_X, _Y, _z], -1).reshape(-1, 3)
        _id = (_np6.arange(_n * _n).reshape(_n, _n))[:-1, :-1].ravel(); _Q = _np6.stack([_id, _id + 1, _id + _n + 1, _id + _n], -1)
        _zq = _z.ravel()[_Q]
        _land = _Q[_zq.max(1) > -3.0]
        _me = bpy.data.meshes.new('far_mountains_islet_%d' % _k); _me.from_pydata(_V.tolist(), [], _land.tolist()); _me.update()
        _me.attributes.new('land', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', _LC.ravel())
        _me.polygons.foreach_set('use_smooth', [True] * len(_me.polygons)); _me.materials.append(_imat)
        _ob = bpy.data.objects.new('far_mountains_islet_%d' % _k, _me); scn.collection.objects.link(_ob)
        # the surf lies on the sea where the bottom is less than 2.4 m down
        _fq = _Q[(_zq.max(1) < 0.9) & (_zq.min(1) > -2.4) & (_zq.min(1) < 0.0)]
        if len(_fq):
            _Vf = _V.copy(); _Vf[:, 2] = 0.025
            _mf = bpy.data.meshes.new('far_mountains_surf_%d' % _k); _mf.from_pydata(_Vf.tolist(), [], _fq.tolist()); _mf.update()
            _at = _mf.attributes.new('foam', 'FLOAT', 'POINT'); _at.data.foreach_set('value', _np6.clip(1.0 + _z.ravel() / 2.4, 0.0, 1.0).astype(_np6.float32))
            _mf.materials.append(_fmat); _of = bpy.data.objects.new('far_mountains_surf_%d' % _k, _mf); scn.collection.objects.link(_of)
            _of.visible_shadow = False
        print('FAR islet', _k, 'at', round(math.hypot(_ix - _cam6.x, _iy - _cam6.y)), 'm:', _n, 'x', _n, 'points', _s, 'm apart, top', round(float(_z.max())), 'm,', len(_land), 'faces,', len(_fq), 'of surf', flush=True)
except Exception:
    import traceback; traceback.print_exc()
mark('far_islets')

# ---------------------------------------------------------------- 2. hamlets, a lighthouse, masts: one mesh, each corner its own colour
try:
    if os.environ.get('FAR_BUILT', '1') == '0': raise RuntimeError('FAR_BUILT=0')
    from mathutils.bvhtree import BVHTree as _BV6
    bpy.context.view_layer.update()
    _tab = None
    if FW_H is not None:
        # (the new land leaves out what the road cannot see, and its corners stand at the tree tops: the bare ground comes from its own table)
        _rr6 = _np6.arange(1500.0, 9601.0, 30.0); _aa6 = _np6.radians(_np6.arange(0.0, 360.0, 0.5)); _tab = fw_ground(FW_H, _rr6[None] * _np6.sin(_aa6)[:, None], _rr6[None] * _np6.cos(_aa6)[:, None]); _tab = (_tab[0], _np6.hypot(_tab[1], _tab[2]))
    else: _rt = _BV6.FromObject(mo, bpy.context.evaluated_depsgraph_get())
    def _ring_z(x, y):
        if _tab is not None:
            _i9 = int(round(math.degrees(math.atan2(x - cx, y - cy)) * 2)) % 720; _f9 = (math.hypot(x - cx, y - cy) - 1500.0) / 30.0; _j9 = int(_f9); _f9 -= _j9
            if not 0 <= _j9 < _tab[0].shape[1] - 1: return (None, 0.0)
            return (float(_tab[0][_i9, _j9] * (1 - _f9) + _tab[0][_i9, _j9 + 1] * _f9), 1.0 / math.sqrt(1.0 + float(_tab[1][_i9, _j9]) ** 2))
        h_ = _rt.ray_cast(Vector((x, y, 3000.0)), Vector((0, 0, -1)), 4000.0)
        return (h_[0].z, h_[1].z) if h_[0] is not None else (None, 0.0)
    _bv = []; _bf = []; _bc = []
    def _poly(pts, col):
        n0 = len(_bv); _bv.extend(pts); _bf.append(tuple(range(n0, n0 + len(pts)))); _bc.extend([col] * len(pts))
    def _box6(M, sx, sy, sz, col, roof=None, ridge=0.0):
        """a box standing on its base (local z from 0 to sz); with `roof` a pitched roof over it, its ridge along x"""
        hx, hy = sx / 2, sy / 2
        c = [M @ Vector(p) for p in ((-hx, -hy, 0), (hx, -hy, 0), (hx, hy, 0), (-hx, hy, 0), (-hx, -hy, sz), (hx, -hy, sz), (hx, hy, sz), (-hx, hy, sz))]
        for a, b, cc, d in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)): _poly([c[a], c[b], c[cc], c[d]], col)
        if roof is None: _poly([c[4], c[5], c[6], c[7]], col); return
        e = 0.35; r0 = M @ Vector((-hx - e, 0, sz + ridge)); r1 = M @ Vector((hx + e, 0, sz + ridge))
        o = [M @ Vector(p) for p in ((-hx - e, -hy - e, sz - 0.15), (hx + e, -hy - e, sz - 0.15), (hx + e, hy + e, sz - 0.15), (-hx - e, hy + e, sz - 0.15))]
        _poly([o[0], o[1], r1, r0], roof); _poly([o[2], o[3], r0, r1], roof); _poly([c[4], c[7], M @ Vector((-hx, 0, sz + ridge))], col); _poly([c[5], M @ Vector((hx, 0, sz + ridge)), c[6]], col)
    def _tube6(x, y, z0, z1, r0, r1, col, n=14):
        for k in range(n):
            a0 = k * 6.2832 / n; a1 = (k + 1) * 6.2832 / n
            _poly([Vector((x + math.cos(a0) * r0, y + math.sin(a0) * r0, z0)), Vector((x + math.cos(a1) * r0, y + math.sin(a1) * r0, z0)),
                   Vector((x + math.cos(a1) * r1, y + math.sin(a1) * r1, z1)), Vector((x + math.cos(a0) * r1, y + math.sin(a0) * r1, z1))], col)
        _poly([Vector((x + math.cos(k * 6.2832 / n) * r1, y + math.sin(k * 6.2832 / n) * r1, z1)) for k in range(n)], col)
    WALLS = ((0.74, 0.72, 0.66), (0.66, 0.58, 0.44), (0.5, 0.6, 0.68), (0.72, 0.5, 0.42), (0.6, 0.66, 0.56), (0.8, 0.79, 0.75))
    ROOFS = ((0.36, 0.11, 0.07), (0.3, 0.09, 0.06), (0.3, 0.31, 0.33), (0.42, 0.24, 0.16), (0.2, 0.22, 0.25))
    def _house(x, y, z, yaw):
        w = 6.0 + 5.0 * _R6.random(); d = 5.0 + 3.0 * _R6.random(); h = 3.0 if _R6.random() < 0.7 else 5.8
        _box6(_Mx6.Translation((x, y, z - 0.6)) @ _Mx6.Rotation(yaw, 4, 'Z'), w, d, h + 0.6, _R6.choice(WALLS), _R6.choice(ROOFS), 1.3 + 0.9 * _R6.random())
    _nh = 0
    for _ad in range(0, 360, 9):                                                                      # hamlets on the far shore, where there is shore
        if _R6.random() > 0.5: continue
        _a = math.radians(_ad + _R6.random() * 6.0); _sh = None
        for _r6 in range(1500, 9000, 30):
            _zz, _nz = _ring_z(cx + math.sin(_a) * _r6, cy + math.cos(_a) * _r6)
            if _zz is not None and _zz > 1.2: _sh = _r6; break
        if _sh is None: continue
        for _q in range(int(7 + 20 * _R6.random())):
            _rr = _sh + 20.0 + 380.0 * _R6.random() ** 1.5; _aa = _a + math.radians((_R6.random() - 0.5) * 9.0) * 3000.0 / _rr
            _x = cx + math.sin(_aa) * _rr; _y = cy + math.cos(_aa) * _rr; _zz, _nz = _ring_z(_x, _y)
            if _zz is None or _zz < 1.6 or _zz > 80.0 or _nz < 0.93: continue
            _house(_x, _y, _zz, _R6.random() * 3.1416); _nh += 1
    # the lighthouse: on the nearest islet's point that faces the road, a white tower with a red lantern, the keeper's house beside it
    _lh = None
    if FAR_ISLETS6:
        _ix, _iy, _ih, _iw, _sd, _st = min(FAR_ISLETS6, key=lambda t: math.hypot(t[0] - _cam6.x, t[1] - _cam6.y))
        _dx = _cam6.x - _ix; _dy = _cam6.y - _iy; _dl = math.hypot(_dx, _dy); _dx /= _dl; _dy /= _dl; _last = None
        for _t in range(0, int(1.7 * _iw), 3):
            _zz = _islet_h(_ix + _dx * _t, _iy + _dy * _t, _ix, _iy, _ih, _iw, _sd, ())
            if _zz > 5.0: _last = (_t, _zz)
        if _last:
            _t = max(0, _last[0] - 14); _x = _ix + _dx * _t; _y = _iy + _dy * _t; _zz = _islet_h(_x, _y, _ix, _iy, _ih, _iw, _sd, ())
            _tube6(_x, _y, _zz - 1.0, _zz + 7.0, 3.3, 2.9, (0.8, 0.8, 0.78)); _tube6(_x, _y, _zz + 7.0, _zz + 11.0, 2.9, 2.7, (0.62, 0.1, 0.07)); _tube6(_x, _y, _zz + 11.0, _zz + 21.0, 2.7, 2.2, (0.8, 0.8, 0.78))
            _tube6(_x, _y, _zz + 21.0, _zz + 21.5, 3.1, 3.1, (0.2, 0.2, 0.21)); _tube6(_x, _y, _zz + 21.5, _zz + 24.3, 1.6, 1.6, (0.1, 0.13, 0.15)); _tube6(_x, _y, _zz + 24.3, _zz + 26.2, 1.9, 0.15, (0.55, 0.09, 0.06))
            _hx = _x - _dy * 11.0 - _dx * 4.0; _hy = _y + _dx * 11.0 - _dy * 4.0
            _box6(_Mx6.Translation((_hx, _hy, _islet_h(_hx, _hy, _ix, _iy, _ih, _iw, _sd, ()) - 0.8)) @ _Mx6.Rotation(math.atan2(_dy, _dx), 4, 'Z'), 10.0, 6.0, 4.0, (0.8, 0.8, 0.77), (0.36, 0.11, 0.07), 1.8)
            _lh = (round(_x), round(_y), round(_zz, 1), round(_dl - _t))
    # radio masts on two high shoulders of the ranges: red and white bands, 80 m
    _best = []
    for _ad in range(0, 360, 6):
        for _r6 in (4200, 5600, 7200, 9000):
            _x = cx + math.sin(math.radians(_ad)) * _r6; _y = cy + math.cos(math.radians(_ad)) * _r6; _zz, _nz = _ring_z(_x, _y)
            if _zz is not None and _zz > 120.0: _best.append((_zz - _r6 * 0.03, _x, _y, _zz, _ad))
    _best.sort(reverse=True); _masts = []
    for _b in _best:
        if all(abs((_b[4] - m_[4] + 180) % 360 - 180) > 50 for m_ in _masts): _masts.append(_b)
        if len(_masts) == 2: break
    for _sc, _x, _y, _zz, _ad in _masts:
        for _q in range(8): _tube6(_x, _y, _zz - 1.0 + _q * 10.0, _zz + 9.0 + _q * 10.0, 1.1, 1.1, (0.7, 0.08, 0.05) if _q % 2 == 0 else (0.82, 0.82, 0.8), 6)
        _box6(_Mx6.Translation((_x + 9.0, _y + 4.0, _zz - 0.5)), 7.0, 5.0, 3.5, (0.7, 0.69, 0.65))
    if _bf:
        _me = bpy.data.meshes.new('far_mountains_built'); _me.from_pydata([tuple(v) for v in _bv], [], _bf); _me.update()
        _ca = _me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER'); _ca.data.foreach_set('color', [c for col in _bc for c in (col[0], col[1], col[2], 1.0)])
        _bmat6 = bpy.data.materials.new('far_built'); _bmat6.use_nodes = True; _bn = _bmat6.node_tree; _bp = _bn.nodes['Principled BSDF']; _bp.inputs['Roughness'].default_value = 0.8
        _ba = _bn.nodes.new('ShaderNodeAttribute'); _ba.attribute_name = 'Col'; _bn.links.new(_ba.outputs['Color'], _bp.inputs['Base Color'])
        if SKY_SOFT is not None: _bn.links.new(far_air(_bn, _bp.outputs[0]), _bn.nodes['Material Output'].inputs['Surface'])
        _me.materials.append(_bmat6); _ob = bpy.data.objects.new('far_mountains_built', _me); scn.collection.objects.link(_ob)
    print('FAR built:', _nh, 'houses; lighthouse (x, y, ground, metres from the camera)', _lh, '; masts at bearings', [m_[4] for m_ in _masts], 'heights', [round(m_[3]) for m_ in _masts], flush=True)
except Exception:
    import traceback; traceback.print_exc()
mark('far_built')

# ---------------------------------------------------------------- 3. cloud shadows (frames only: the game's light is baked from the open sun)
# A sheet 1600 m up that only shadow rays meet, and that stops only the rays running toward the sun (within 2 degrees): so it shades
# the sun in drifting patches and takes nothing from the sky's own light. No patch within 1100 m of the backdrop's own point (the whole
# driven kilometre, 5400 to 6400, lies inside that): the road keeps the light Andrew approved; the far sea, the islands and the ranges
# get light and shade. (Until the night of 23 December it was 500 m: a section's end could stand in a thin shadow.)
try:
    if DAY and not AREA_RUN and os.environ.get('FAR_CLOUD_SHADOW', '1') != '0':
        _hz = 3200.0; _el = math.asin(max(0.05, min(1.0, sun_dir.z))); _sh = Vector((sun_dir.x, sun_dir.y, 0.0)).normalized()
        _c0 = Vector((_cam6.x, _cam6.y, 0.0)) + _sh * ((_hz - _cam6.z) / math.tan(_el))
        bpy.ops.mesh.primitive_plane_add(size=64000.0, location=(_c0.x, _c0.y, _hz)); _cs = bpy.context.active_object; _cs.name = 'cloud_shadow'
        _cm = bpy.data.materials.new('cloud_shadow'); _cm.use_nodes = True; _cn = _cm.node_tree; _cn.nodes.clear(); _CN = _cn.nodes; _CL = _cn.links
        _g = _CN.new('ShaderNodeNewGeometry')
        _n1 = _CN.new('ShaderNodeTexNoise'); _n1.inputs['Scale'].default_value = 0.00055; _n1.inputs['Detail'].default_value = 4; _n1.inputs['Roughness'].default_value = 0.55; _CL.new(_g.outputs['Position'], _n1.inputs['Vector'])
        _cv = _CN.new('ShaderNodeMapRange'); _cv.inputs[1].default_value = float(os.environ.get('FAR_CLOUD_COVER', '0.49')); _cv.inputs[2].default_value = float(os.environ.get('FAR_CLOUD_COVER', '0.49')) + 0.09; _cv.inputs[4].default_value = 0.85; _CL.new(_n1.outputs['Fac'], _cv.inputs[0])
        _dv = _CN.new('ShaderNodeVectorMath'); _dv.operation = 'DISTANCE'; _CL.new(_g.outputs['Position'], _dv.inputs[0]); _dv.inputs[1].default_value = (_c0.x, _c0.y, _hz)
        _cz = _CN.new('ShaderNodeMapRange'); _cz.inputs[1].default_value = 1100.0; _cz.inputs[2].default_value = 2300.0; _CL.new(_dv.outputs['Value'], _cz.inputs[0])
        _dt = _CN.new('ShaderNodeVectorMath'); _dt.operation = 'DOT_PRODUCT'; _CL.new(_g.outputs['Incoming'], _dt.inputs[0]); _dt.inputs[1].default_value = tuple(sun_dir)
        _ab6 = _CN.new('ShaderNodeMath'); _ab6.operation = 'ABSOLUTE'; _CL.new(_dt.outputs['Value'], _ab6.inputs[0])
        _gt = _CN.new('ShaderNodeMath'); _gt.operation = 'GREATER_THAN'; _gt.inputs[1].default_value = 0.9994; _CL.new(_ab6.outputs[0], _gt.inputs[0])
        _m1 = _CN.new('ShaderNodeMath'); _m1.operation = 'MULTIPLY'; _CL.new(_cv.outputs[0], _m1.inputs[0]); _CL.new(_cz.outputs[0], _m1.inputs[1])
        _m2 = _CN.new('ShaderNodeMath'); _m2.operation = 'MULTIPLY'; _CL.new(_m1.outputs[0], _m2.inputs[0]); _CL.new(_gt.outputs[0], _m2.inputs[1])
        _tr = _CN.new('ShaderNodeBsdfTransparent'); _df = _CN.new('ShaderNodeBsdfDiffuse'); _df.inputs['Color'].default_value = (0, 0, 0, 1)
        _ms = _CN.new('ShaderNodeMixShader'); _CL.new(_m2.outputs[0], _ms.inputs[0]); _CL.new(_tr.outputs[0], _ms.inputs[1]); _CL.new(_df.outputs[0], _ms.inputs[2])
        _co = _CN.new('ShaderNodeOutputMaterial'); _CL.new(_ms.outputs[0], _co.inputs['Surface']); _cs.data.materials.append(_cm)
        _cs.visible_camera = False; _cs.visible_diffuse = False; _cs.visible_glossy = False; _cs.visible_transmission = False; _cs.visible_volume_scatter = False; _cs.visible_shadow = True
        print('FAR cloud shadows: sheet at', _hz, 'm, clear over the road to 1100 m, sun', round(math.degrees(_el), 1), 'deg up', flush=True)
except Exception:
    import traceback; traceback.print_exc()

# ---------------------------------------------------------------- 3b. cloud caught on the highest crests
# Moist air from the sea lifts over a high island and leaves a cap of cloud on its top. Each cap is five upright sheets, one behind
# another through the crest, so the peak stands partly in front of the cloud and partly in it; soft at every edge, lit as the sky
# photograph is in that direction. They light and shade nothing.
try:
    if DAY and FW_H is not None and SKY_SOFT is not None and os.environ.get('FAR_CAP', '1') != '0':
        _H9 = FW_H; _yy, _xx = _np6.mgrid[0:_H9.shape[0], 0:_H9.shape[1]]; _xx = -21000.0 + (_xx + 0.5) * FW_CELL; _yy = -1000.0 + (_yy + 0.5) * FW_CELL; _D9 = _np6.hypot(_xx, _yy); _B9 = _np6.degrees(_np6.arctan2(_xx, _yy)); _nc = 0
        for _ci, (_b0, _b1, _wd, _ht) in enumerate(((-2.0, 17.0, 5200.0, 620.0), (17.0, 36.0, 4600.0, 560.0), (-50.0, -38.0, 4200.0, 480.0))):
            _m9 = _np6.where((_D9 > 14500) & (_D9 < 25000) & (_B9 > _b0) & (_B9 < _b1), _H9, -99.0); _p9 = _np6.unravel_index(int(_np6.argmax(_m9)), _m9.shape); _top = float(_m9[_p9])
            if _top < 500.0: continue
            _px9 = float(_xx[_p9]); _py9 = float(_yy[_p9]); _r9 = math.hypot(_px9, _py9); _ux = _px9 / _r9; _uy = _py9 / _r9
            for _q in range(5):
                # the sheet's own picture: how much cloud (alpha) and how light it is (tops bright, the underside grey)
                _TW, _TH = 384, 96; _tv, _tu = _np6.mgrid[0:_TH, 0:_TW].astype(_np6.float32); _tu = _tu / _TW * 2 - 1; _tv = _tv / _TH * 2 - 1; _asp = _wd / _ht
                _sd9 = 700 + 20 * _ci + 3 * _q; _nz = fw_fbm(_tu * _asp * 0.8, _tv * 0.9, _sd9, 6, 0.56); _wv = 0.35 * fw_fbm(_tu * 2.2, _tu * 0 + 3.0, _sd9 + 11, 3)
                _body = 1.0 - _np6.abs(_tu + 0.25 * (_q - 2) * 0.35) ** 2 * 1.25 - ((_tv - _wv) / 0.62) ** 2; _al = fw_step(0.0, 0.85, _body * 0.75 + 0.75 * _nz) * fw_step(1.0, 0.72, _np6.abs(_tu)) * fw_step(1.0, 0.6, _np6.abs(_tv))
                _lt = 0.92 + 0.30 * _np6.clip(0.5 + 0.55 * (_tv - _wv) + 0.35 * _nz, 0, 1)
                _im9 = _np6.ones((_TH, _TW, 4), _np6.float32); _im9[:, :, 0] = _al * 0.62; _im9[:, :, 1] = _lt * 0.5
                _bi = bpy.data.images.new('far_cap', _TW, _TH, float_buffer=True); _bi.pixels.foreach_set(_im9.ravel()); _fp9 = os.path.join(ASSETS, 'far_cap_%d_%d.hdr' % (_ci, _q)); _bi.filepath_raw = _fp9; _bi.file_format = 'HDR'; _bi.save(); _bi = bpy.data.images.load(_fp9)
                _off = (_q - 2.6) * 420.0; _mx = cx + _px9 + _ux * _off; _my = cy + _py9 + _uy * _off; _zc = _top * (0.90 + 0.03 * ((_q * 2) % 5 - 2)); _hw = _wd / 2 * (0.8 + 0.1 * ((_q * 3) % 5)); _hh9 = _ht / 2
                _me = bpy.data.meshes.new('far_mountains_cap'); _me.from_pydata([(_mx - _uy * _hw, _my + _ux * _hw, _zc - _hh9), (_mx + _uy * _hw, _my - _ux * _hw, _zc - _hh9), (_mx + _uy * _hw, _my - _ux * _hw, _zc + _hh9), (_mx - _uy * _hw, _my + _ux * _hw, _zc + _hh9)], [], [(0, 1, 2, 3)]); _me.update()
                _uvl = _me.uv_layers.new(name='UVMap'); _uvl.data.foreach_set('uv', [0.0, 0.0, 1.0, 0.0, 1.0, 1.0, 0.0, 1.0])
                _wm = bpy.data.materials.new('far_cap'); _wm.use_nodes = True; _wt = _wm.node_tree; _wt.nodes.clear(); _WN = _wt.nodes; _WL = _wt.links
                _it = _WN.new('ShaderNodeTexImage'); _it.image = _bi; _it.extension = 'EXTEND'; _uvn = _WN.new('ShaderNodeUVMap'); _uvn.uv_map = 'UVMap'; _WL.new(_uvn.outputs[0], _it.inputs['Vector']); _sp9 = _WN.new('ShaderNodeSeparateColor'); _WL.new(_it.outputs['Color'], _sp9.inputs[0])
                _hd9 = _WN.new('ShaderNodeCombineXYZ'); _hd9.inputs[0].default_value = _ux; _hd9.inputs[1].default_value = _uy; _hd9.inputs[2].default_value = 0.07
                _mp9 = _WN.new('ShaderNodeMapping'); _mp9.inputs['Rotation'].default_value = tuple(mp.inputs['Rotation'].default_value); _WL.new(_hd9.outputs[0], _mp9.inputs['Vector'])
                _ev = _WN.new('ShaderNodeTexEnvironment'); _ev.image = SKY_SOFT; _WL.new(_mp9.outputs[0], _ev.inputs['Vector'])
                _em9 = _WN.new('ShaderNodeEmission'); _WL.new(_ev.outputs['Color'], _em9.inputs['Color']); _s9 = _WN.new('ShaderNodeMath'); _s9.operation = 'MULTIPLY'; _s9.inputs[1].default_value = 2.0 * float(bg.inputs['Strength'].default_value) * SKY_SEEN; _WL.new(_sp9.outputs[1], _s9.inputs[0]); _WL.new(_s9.outputs[0], _em9.inputs['Strength'])
                _tr9 = _WN.new('ShaderNodeBsdfTransparent'); _mx9 = _WN.new('ShaderNodeMixShader'); _WL.new(_sp9.outputs[0], _mx9.inputs[0]); _WL.new(_tr9.outputs[0], _mx9.inputs[1]); _WL.new(_em9.outputs[0], _mx9.inputs[2])
                _WL.new(_mx9.outputs[0], _WN.new('ShaderNodeOutputMaterial').inputs['Surface']); _me.materials.append(_wm)
                _ob = bpy.data.objects.new('far_mountains_cap', _me); scn.collection.objects.link(_ob); _ob.visible_shadow = False; _ob.visible_diffuse = False; _nc += 1
            print('FAR cloud cap at bearing', round(math.degrees(math.atan2(_px9, _py9)) % 360), 'on a crest of', round(_top), 'm,', round(_r9 / 1000, 1), 'km away', flush=True)
        del _H9, _yy, _xx, _D9, _B9
except Exception:
    import traceback; traceback.print_exc()

# ---------------------------------------------------------------- 4. gulls (frames only)
try:
    if DAY and not AREA_RUN and os.environ.get('FAR_GULLS', '1') != '0':
        _gw = bpy.data.materials.new('gull_white'); _gw.use_nodes = True; _gw.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.78, 0.78, 0.76, 1); _gw.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.7
        _gg = bpy.data.materials.new('gull_grey'); _gg.use_nodes = True; _gg.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.33, 0.35, 0.38, 1); _gg.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.7
        _gk = bpy.data.materials.new('gull_dark'); _gk.use_nodes = True; _gk.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.03, 0.03, 0.03, 1)
        def _gull_mesh(name, elbow, tip):
            bm = _bm6.new()
            _bm6.ops.create_icosphere(bm, subdivisions=2, radius=0.5, matrix=_Mx6.Diagonal((0.42, 0.11, 0.1, 1.0)))                      # body, nose toward +x
            _bm6.ops.create_icosphere(bm, subdivisions=1, radius=0.5, matrix=_Mx6.Translation((0.2, 0, 0.025)) @ _Mx6.Diagonal((0.1, 0.085, 0.08, 1.0)))
            for f in bm.faces: f.material_index = 0
            tl = [bm.verts.new(p) for p in ((-0.17, -0.04, 0.0), (-0.17, 0.04, 0.0), (-0.33, 0.065, 0.005), (-0.33, -0.065, 0.005))]; bm.faces.new(tl).material_index = 0
            bk = [bm.verts.new(p) for p in ((0.24, -0.012, 0.02), (0.24, 0.012, 0.02), (0.3, 0.0, 0.005))]; bm.faces.new(bk).material_index = 2
            for sgn in (1, -1):
                a0 = bm.verts.new((0.09, sgn * 0.045, 0.02)); a1 = bm.verts.new((-0.07, sgn * 0.045, 0.02))
                b0 = bm.verts.new((0.1, sgn * 0.32, 0.02 + elbow)); b1 = bm.verts.new((-0.065, sgn * 0.32, 0.02 + elbow))
                c0 = bm.verts.new((0.03, sgn * 0.56, 0.02 + elbow + (tip - elbow) * 0.6)); c1 = bm.verts.new((-0.085, sgn * 0.56, 0.02 + elbow + (tip - elbow) * 0.6))
                d0 = bm.verts.new((-0.07, sgn * 0.67, 0.02 + tip)); d1 = bm.verts.new((-0.12, sgn * 0.66, 0.02 + tip))
                for q, mi in (((a0, b0, b1, a1), 1), ((b0, c0, c1, b1), 1), ((c0, d0, d1, c1), 2)):
                    bm.faces.new(q if sgn == 1 else q[::-1]).material_index = mi
            me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
            for m_ in (_gw, _gg, _gk): me.materials.append(m_)
            for p in me.polygons: p.use_smooth = p.material_index == 0
            return me
        _gm = [_gull_mesh('gull_glide', 0.035, 0.0), _gull_mesh('gull_up', 0.14, 0.2), _gull_mesh('gull_down', 0.0, -0.13)]
        _f = Vector(S.get('far', S['cam'])['look']) - _cam6; _f.z = 0; _f.normalize(); _l = Vector((-_f.y, _f.x, 0.0))               # the sea lies to the left of the way we drive
        _G6 = _rd6.Random(5); _ng = 0
        def _gull(p, yaw):
            o = bpy.data.objects.new('gull', _G6.choice(_gm)); scn.collection.objects.link(o)
            o.location = p; o.rotation_euler = ((_G6.random() - 0.5) * 0.7, (_G6.random() - 0.5) * 0.25, yaw); s = 0.9 + 0.3 * _G6.random(); o.scale = (s, s, s); o.visible_shadow = True
        for _q in range(3):                                                                           # small parties wheeling over the beach
            _c = _cam6 + _f * (60.0 + 190.0 * _G6.random()) + _l * (25.0 + 90.0 * _G6.random()) + Vector((0, 0, 6.0 + 22.0 * _G6.random())); _yw = _G6.random() * 6.283
            for _b in range(3 + int(_G6.random() * 4)):
                _gull(_c + Vector(((_G6.random() - 0.5) * 26.0, (_G6.random() - 0.5) * 26.0, (_G6.random() - 0.5) * 9.0)), _yw + (_G6.random() - 0.5) * 1.6); _ng += 1
        for _q in range(7):                                                                           # singles, some far out, some high
            _gull(_cam6 + _f * (30.0 + 420.0 * _G6.random()) + _l * (-20.0 + 320.0 * _G6.random()) + Vector((0, 0, 12.0 + 110.0 * _G6.random() ** 1.5)), _G6.random() * 6.283); _ng += 1
        print('FAR gulls', _ng, flush=True)
except Exception:
    import traceback; traceback.print_exc()
mark('far_life')
