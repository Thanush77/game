# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: mountains, distant town. Edit only this file for this part.
# ---------------------------------------------------------------- the far coast: forested mountains across the bay and inland, with a town's lights along the shore
import bmesh
cx, cy = S.get('far', S['cam'])['pos'][0], S.get('far', S['cam'])['pos'][1]
# Seen from the road the far coast is a few degrees tall: ranges one behind another, each paler and nearer the sky's own colour
# than the one in front (the air between), never a wall. Foothills rise slowly from an uneven shore; the high ground stands far
# back, so its crests clear the nearer ridges by a degree or two and no more.
bm = bmesh.new(); nA, nR = 2160, int(os.environ.get('FAR_RINGS', '210')); R0, R1 = 2600.0, 30000.0; grid = []
import random as _r; rr_ = _r.Random(11)
from mathutils import noise as _mn
def _sst(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
sun_deg = math.degrees(math.atan2(sun_dir.x, sun_dir.y))
# islets in the bay toward the sun (dark shapes on the bright water give the distance its scale): bearing from the sun, range, height, radius
ISLETS = [(-17.0, 3100.0, 95.0, 260.0), (-11.5, 4300.0, 60.0, 180.0), (12.5, 3600.0, 120.0, 330.0), (21.0, 5200.0, 70.0, 420.0), (-27.0, 6100.0, 150.0, 520.0)]
isl = [(cx + math.sin(math.radians(sun_deg + b_)) * r_, cy + math.cos(math.radians(sun_deg + b_)) * r_, h_, w_) for b_, r_, h_, w_ in ISLETS]
# (the islets stood in this ring until 23 December: at 3 to 6 km its points lie 50 to 100 m apart, and a 250 m islet came out as a few
#  faceted spikes. parts/p56_farlife.py now builds each islet as a mesh of its own, 4 to 6 m a point; FAR_ISLETS=0 brings the old ones back)
NEW_ISLETS = os.environ.get('FAR_ISLETS', '1') != '0'
raw = []
for j in range(nR + 1):
    row = []
    for i in range(nA):
        a = i / nA * 2 * math.pi; t = j / nR; deg = math.degrees(a) % 360
        shore = R0 * (1.0 + 0.3 * _mn.noise(Vector((math.sin(a) * 1.7, math.cos(a) * 1.7, 4.2))))          # bays and points
        r = shore + (R1 - shore) * t ** 1.7
        x = cx + math.sin(a) * r; y = cy + math.cos(a) * r
        sd = (deg - sun_deg + 180) % 360 - 180                                  # bearing from the sun, -180..180
        # eroded ridges: a ridged multifractal for the crests and gullies, a broad fractal for the massifs
        ridge = _mn.ridged_multi_fractal(Vector((x * 0.00019, y * 0.00019, 0.37)), 0.9, 2.05, 8, 1.0, 2.2, noise_basis='PERLIN_ORIGINAL')
        mass = _mn.fractal(Vector((x * 0.00006, y * 0.00006, 1.9)), 0.75, 2.0, 4, noise_basis='PERLIN_ORIGINAL')
        fine = _mn.fractal(Vector((x * 0.0013, y * 0.0013, 7.1)), 0.6, 2.1, 4, noise_basis='PERLIN_ORIGINAL')
        h = max(0.0, (0.6 + 0.4 * mass) * ridge + 0.06 * fine)
        # spurs and gullies a kilometre apart, as rain cuts them into every tropical slope: the sun then lights one side of each and
        # shades the other (the slopes of the first frames were smooth cones)
        spur = _mn.ridged_multi_fractal(Vector((x * 0.0011, y * 0.0011, 2.3)), 0.95, 2.1, 5, 1.0, 2.0, noise_basis='PERLIN_ORIGINAL')
        h *= 0.7 + 0.3 * min(spur, 2.0) / 1.2
        # open water to the west and a gap under the sun; lower ground across the bay beside the sun (all eased: no cliffs)
        west = _sst(185, 200, deg) * (1 - _sst(290, 305, deg))
        gap = 1 - _sst(6, 17, abs(sd))
        land = (1 - west) * (1 - gap)
        head = _sst(8, 18, sd) * (1 - _sst(50, 72, sd))
        dist_ = (r - shore) / 1000.0                                             # km inland
        env_ = _sst(0.0, 1.6, dist_) * (0.16 + 0.34 * _sst(1.0, 5.0, dist_) + 0.5 * _sst(5.0, 17.0, dist_)) * (1.0 - 0.5 * _sst(20.0, 27.4, dist_))
        z = h * land * env_ * (1.0 - 0.4 * head)
        zi = 0.0
        for ix, iy, ih, iw in (isl if not NEW_ISLETS else ()):
            q = ((x - ix) ** 2 + (y - iy) ** 2) / (iw * iw)
            if q < 7.0:      # a rocky islet: an uneven outline, a broken crest, steep sides
                rough = _mn.fractal(Vector((x * 0.006, y * 0.006, ih)), 0.7, 2.1, 5, noise_basis='PERLIN_ORIGINAL')
                zi = max(zi, ih * max(0.0, 1.0 - math.sqrt(q) / 1.7 + 0.55 * rough) ** 1.25 * (0.55 + 0.9 * ridge))
        row.append((x, y, z, zi))
    raw.append(row)
vals = sorted(v[2] for row in raw for v in row if v[2] > 0.001)
top = vals[int(len(vals) * 0.985)] if vals else 1.0
for row in raw:
    grid.append([bm.verts.new((x, y, max(-25.0, max(z / top * float(os.environ.get('FAR_CREST_M', '1250')), zi) - 22.0))) for x, y, z, zi in row])
for j in range(nR):
    for i in range(nA):
        bm.faces.new((grid[j][i], grid[j][(i + 1) % nA], grid[j + 1][(i + 1) % nA], grid[j + 1][i]))
mme = bpy.data.meshes.new('far_mountains'); bm.to_mesh(mme); bm.free()
for p in mme.polygons: p.use_smooth = True
mo = bpy.data.objects.new('far_mountains', mme); scn.collection.objects.link(mo)
print('FAR mountains', len(mme.vertices), 'points, crest', round(max(v.co.z for v in mme.vertices)), 'm', flush=True)
# ---------------------------------------------------------------- what far land is made of (the ring here, the islets in p56)
# A forested coast seen across a few kilometres of water is not one green: it is tree crowns, each a little dome with a lit side
# and a shaded side and a dark gap round it, each its own green; grey-brown rock where the ground is too steep for trees; pale
# sand and wet dark rock at the water. All of it from the place itself (world metres), so it needs no unwrapping.
def far_canopy(nt, crest=False):
    N_ = nt.nodes; L_ = nt.links; pb_ = N_['Principled BSDF']
    def M_(op, a, b=None):
        n = N_.new('ShaderNodeMath'); n.operation = op
        for k_, v_ in ((0, a), (1, b)):
            if v_ is None: continue
            if isinstance(v_, (int, float)): n.inputs[k_].default_value = v_
            else: L_.new(v_, n.inputs[k_])
        return n.outputs[0]
    def MR_(v, a, b, c=0.0, d=1.0):
        n = N_.new('ShaderNodeMapRange'); n.inputs[1].default_value = a; n.inputs[2].default_value = b; n.inputs[3].default_value = c; n.inputs[4].default_value = d; L_.new(v, n.inputs[0]); return n.outputs[0]
    def MIX_(fac, a, b, kind='MIX'):
        n = N_.new('ShaderNodeMix'); n.data_type = 'RGBA'; n.blend_type = kind
        for k_, v_ in ((0, fac), (6, a), (7, b)):
            if isinstance(v_, (int, float)): n.inputs[k_].default_value = v_
            elif isinstance(v_, tuple): n.inputs[k_].default_value = v_
            else: L_.new(v_, n.inputs[k_])
        return n.outputs[2]
    g = N_.new('ShaderNodeNewGeometry'); pos = g.outputs['Position']
    # crowns: cells about 9 m across, pushed about so they do not stand in rows
    wn = N_.new('ShaderNodeTexNoise'); wn.inputs['Scale'].default_value = 0.03; wn.inputs['Detail'].default_value = 2; L_.new(pos, wn.inputs['Vector'])
    ws = N_.new('ShaderNodeVectorMath'); ws.operation = 'SUBTRACT'; L_.new(wn.outputs['Color'], ws.inputs[0]); ws.inputs[1].default_value = (0.5, 0.5, 0.5)
    wk = N_.new('ShaderNodeVectorMath'); wk.operation = 'SCALE'; L_.new(ws.outputs[0], wk.inputs[0]); wk.inputs['Scale'].default_value = 9.0
    wa = N_.new('ShaderNodeVectorMath'); wa.operation = 'ADD'; L_.new(pos, wa.inputs[0]); L_.new(wk.outputs[0], wa.inputs[1])
    vor = N_.new('ShaderNodeTexVoronoi'); vor.voronoi_dimensions = '2D'; vor.feature = 'F1'; vor.inputs['Scale'].default_value = float(os.environ.get('FAR_CROWN', '0.105')); L_.new(wa.outputs[0], vor.inputs['Vector'])
    dome = M_('POWER', MR_(vor.outputs['Distance'], 0.0, 0.62, 1.0, 0.0), 0.6)
    cr = N_.new('ShaderNodeSeparateXYZ'); L_.new(vor.outputs['Color'], cr.inputs[0])
    ramp = N_.new('ShaderNodeValToRGB'); e_ = ramp.color_ramp.elements
    e_[0].position = 0.0; e_[0].color = (0.020, 0.043, 0.013, 1); e_[1].position = 1.0; e_[1].color = (0.105, 0.125, 0.034, 1)
    e2 = e_.new(0.45); e2.color = (0.036, 0.072, 0.019, 1); e3 = e_.new(0.82); e3.color = (0.058, 0.100, 0.027, 1)
    L_.new(cr.outputs['X'], ramp.inputs['Fac'])
    # whole slopes a little greener or drier than their neighbours
    bn = N_.new('ShaderNodeTexNoise'); bn.inputs['Scale'].default_value = 0.004; bn.inputs['Detail'].default_value = 3; L_.new(pos, bn.inputs['Vector'])
    shade = M_('MULTIPLY', MR_(dome, 0.0, 1.0, 0.38, 1.0), MR_(bn.outputs['Fac'], 0.3, 0.7, 0.72, 1.18))
    cs = N_.new('ShaderNodeVectorMath'); cs.operation = 'SCALE'; L_.new(ramp.outputs['Color'], cs.inputs[0]); L_.new(shade, cs.inputs['Scale']); col = cs.outputs[0]
    # clearings on the lower slopes: grass and old fields, paler and yellower than the forest, with no crowns
    pzc = N_.new('ShaderNodeSeparateXYZ'); L_.new(pos, pzc.inputs[0])
    cn = N_.new('ShaderNodeTexNoise'); cn.inputs['Scale'].default_value = 0.0027; cn.inputs['Detail'].default_value = 5; cn.inputs['Roughness'].default_value = 0.6; L_.new(pos, cn.inputs['Vector'])
    clear = M_('MULTIPLY', MR_(cn.outputs['Fac'], 0.61, 0.645), MR_(pzc.outputs['Z'], 320.0, 140.0))
    gn = N_.new('ShaderNodeTexNoise'); gn.inputs['Scale'].default_value = 0.02; gn.inputs['Detail'].default_value = 3; L_.new(pos, gn.inputs['Vector'])
    gr = N_.new('ShaderNodeValToRGB'); gr.color_ramp.elements[0].color = (0.06, 0.088, 0.027, 1); gr.color_ramp.elements[1].color = (0.115, 0.125, 0.045, 1); L_.new(gn.outputs['Fac'], gr.inputs['Fac'])
    col = MIX_(clear, col, gr.outputs['Color'])
    # rock: where the ground is steep, and on the highest crests of the ranges
    nz = N_.new('ShaderNodeSeparateXYZ'); L_.new(g.outputs['Normal'], nz.inputs[0])
    pz = N_.new('ShaderNodeSeparateXYZ'); L_.new(pos, pz.inputs[0])
    rock = MR_(nz.outputs['Z'], 0.8, 0.62)
    if crest: rock = M_('MAXIMUM', rock, MR_(pz.outputs['Z'], 1050.0, 1450.0))
    rn = N_.new('ShaderNodeTexNoise'); rn.inputs['Scale'].default_value = 0.05; rn.inputs['Detail'].default_value = 6; L_.new(pos, rn.inputs['Vector'])
    rr = N_.new('ShaderNodeValToRGB'); rr.color_ramp.elements[0].position = 0.3; rr.color_ramp.elements[0].color = (0.13, 0.115, 0.1, 1); rr.color_ramp.elements[1].position = 0.75; rr.color_ramp.elements[1].color = (0.34, 0.31, 0.27, 1)
    L_.new(rn.outputs['Fac'], rr.inputs['Fac'])
    col = MIX_(rock, col, rr.outputs['Color'])
    # the shore: pale sand and broken rock in the first metres above the water, dark where the sea wets it
    sand = MR_(pz.outputs['Z'], 3.0, 0.9)
    col = MIX_(sand, col, (0.44, 0.385, 0.3, 1))
    col = MIX_(MR_(pz.outputs['Z'], 0.75, 0.1), col, (0.42, 0.42, 0.44, 1), 'MULTIPLY')
    L_.new(col, pb_.inputs['Base Color']); pb_.inputs['Roughness'].default_value = 1.0
    # (no mirror-like shine at all: the first round's islands, seen at a glancing angle over the water, mirrored the bright sky off
    #  every crown and came out pale grey with no green in them. A forest's leaves face every way; from afar it is a matt surface.)
    for nm_ in ('Specular IOR Level', 'Specular'):
        try: pb_.inputs[nm_].default_value = 0.0; break
        except Exception: pass
    bp = N_.new('ShaderNodeBump'); bp.inputs['Distance'].default_value = 4.5; L_.new(dome, bp.inputs['Height'])
    L_.new(M_('MULTIPLY', M_('MULTIPLY', M_('SUBTRACT', 1.0, rock), M_('SUBTRACT', 1.0, sand)), M_('SUBTRACT', 1.0, clear)), bp.inputs['Strength']); L_.new(bp.outputs['Normal'], pb_.inputs['Normal'])
mmat = bpy.data.materials.new('far_forest'); mmat.use_nodes = True; mnt = mmat.node_tree; mb = mnt.nodes['Principled BSDF']; MN = mnt.nodes; ML = mnt.links
try:
    if os.environ.get('FAR_CANOPY', '1') == '0': raise RuntimeError('FAR_CANOPY=0: the old plain forest')
    far_canopy(mnt, crest=True)
except Exception:
    import traceback; traceback.print_exc()
    mb.inputs['Base Color'].default_value = (0.04, 0.07, 0.022, 1); mb.inputs['Roughness'].default_value = 0.9
# ---------------------------------------------------------------- the air (23 December, second attempt)
# One haze for the whole picture: air that lets 1/e of what is behind it through every FAR_AIR_M metres (10 km: a clear humid noon
# by the sea, visibility near 39 km). Up to AIR_TOP metres above the sea and AIR_R metres out it is a real slab of air in the scene
# (below): every sample of the road, the beach, the palms, the sea and the islands is seen through its own length of it, and the
# lowest degree of sky softens into it. Far land outside or above the slab adds, in its own material, the air along the part of
# the line of sight the slab does not cover. So nothing is hazed twice and the sky photograph (which has its own air) is left alone.
AIR_M = float(os.environ.get('FAR_AIR_M', '10000')); AIR_TOP = 70.0; AIR_R = 12000.0
AIR_K = float(os.environ.get('LOOK_AIR', '1') or 0)
AIR_ON = bool(DAY and not AREA_RUN and AIR_K > 0)
SKY_SOFT = None
try:
    # (a small, soft copy of the sky: the air's colour changes slowly round the horizon; the full picture's rays and cloud edges
    #  would draw themselves on the hills as upright streaks)
    soft = env.image.copy(); soft.name = 'sky_soft'; soft.scale(192, 96)
    soft.filepath_raw = os.path.join(ASSETS, 'sky_soft.hdr'); soft.file_format = 'HDR'; soft.save()      # (the renderer reads files, not a copy changed in memory)
    SKY_SOFT = bpy.data.images.load(os.path.join(ASSETS, 'sky_soft.hdr'))
except Exception:
    import traceback; traceback.print_exc()
def far_air(nt, surf):
    """mix a far surface toward the sky's own colour low on the horizon in its direction, by the air between it and the camera"""
    N_ = nt.nodes; L_ = nt.links
    def M_(op, a, b=None):
        n = N_.new('ShaderNodeMath'); n.operation = op
        for k_, v_ in ((0, a), (1, b)):
            if v_ is None: continue
            if isinstance(v_, (int, float)): n.inputs[k_].default_value = v_
            else: L_.new(v_, n.inputs[k_])
        return n.outputs[0]
    gpos = N_.new('ShaderNodeNewGeometry'); camv = tuple(S.get('far', S['cam'])['pos'])
    vv = N_.new('ShaderNodeVectorMath'); vv.operation = 'SUBTRACT'; L_.new(gpos.outputs['Position'], vv.inputs[0]); vv.inputs[1].default_value = camv
    vs_ = N_.new('ShaderNodeSeparateXYZ'); L_.new(vv.outputs['Vector'], vs_.inputs[0])
    flat = N_.new('ShaderNodeCombineXYZ'); L_.new(vs_.outputs['X'], flat.inputs['X']); L_.new(vs_.outputs['Y'], flat.inputs['Y'])
    fl_ = N_.new('ShaderNodeVectorMath'); fl_.operation = 'LENGTH'; L_.new(flat.outputs[0], fl_.inputs[0])
    up_ = M_('MULTIPLY', fl_.outputs['Value'], 0.05)                                   # 3 degrees up
    hd_ = N_.new('ShaderNodeCombineXYZ'); L_.new(vs_.outputs['X'], hd_.inputs['X']); L_.new(vs_.outputs['Y'], hd_.inputs['Y']); L_.new(up_, hd_.inputs['Z'])
    hmp = N_.new('ShaderNodeMapping'); hmp.inputs['Rotation'].default_value = tuple(mp.inputs['Rotation'].default_value); L_.new(hd_.outputs[0], hmp.inputs['Vector'])
    henv = N_.new('ShaderNodeTexEnvironment'); henv.image = SKY_SOFT; L_.new(hmp.outputs['Vector'], henv.inputs['Vector'])
    hcl = N_.new('ShaderNodeMix'); hcl.data_type = 'RGBA'; hcl.blend_type = 'DARKEN'; hcl.inputs[0].default_value = 1.0; L_.new(henv.outputs['Color'], hcl.inputs[6]); hcl.inputs[7].default_value = (1.6, 1.6, 1.6, 1)
    dd = N_.new('ShaderNodeVectorMath'); dd.operation = 'LENGTH'; L_.new(vv.outputs['Vector'], dd.inputs[0]); dist = dd.outputs['Value']
    if AIR_ON:
        # the length of the line of sight that lies in the slab: all of it for a point under the slab's top, else the part below the top
        t_ = M_('MINIMUM', M_('MAXIMUM', M_('DIVIDE', AIR_TOP - camv[2], M_('MAXIMUM', vs_.outputs['Z'], 0.001)), 0.0), 1.0)
        dist = M_('SUBTRACT', dist, M_('MINIMUM', M_('MULTIPLY', dist, t_), AIR_R))
    pz_ = N_.new('ShaderNodeSeparateXYZ'); L_.new(gpos.outputs['Position'], pz_.inputs[0])
    thin = M_('ADD', M_('MULTIPLY', M_('EXPONENT', M_('MULTIPLY', pz_.outputs['Z'], -1.0 / 500.0)), 0.5), 0.5)        # the haze thins with height: half of it left on the high crests
    fa = M_('SUBTRACT', 1.0, M_('EXPONENT', M_('MULTIPLY', M_('MULTIPLY', dist, thin), -1.0 / AIR_M)))
    hem = N_.new('ShaderNodeEmission'); L_.new(hcl.outputs[2], hem.inputs['Color']); hem.inputs['Strength'].default_value = float(bg.inputs['Strength'].default_value) * 0.8 * SKY_SEEN
    msx = N_.new('ShaderNodeMixShader'); L_.new(fa, msx.inputs[0]); L_.new(surf, msx.inputs[1]); L_.new(hem.outputs[0], msx.inputs[2])
    return msx.outputs[0]
try:
    if SKY_SOFT is None: raise RuntimeError('no soft sky')
    ML.new(far_air(mnt, mb.outputs[0]), MN['Material Output'].inputs['Surface'])
except Exception:
    import traceback; traceback.print_exc()
mme.materials.append(mmat)
# town lights strung along the far shore toward the sun
lm = bpy.data.materials.new('town_light'); lm.use_nodes = True; lnt = lm.node_tree; lnt.nodes.clear(); le = lnt.nodes.new('ShaderNodeEmission'); le.inputs['Color'].default_value = (1.0, 0.7, 0.35, 1); le.inputs['Strength'].default_value = 40.0
lo = lnt.nodes.new('ShaderNodeOutputMaterial'); lnt.links.new(le.outputs[0], lo.inputs['Surface'])
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.6); lamp_proto = bpy.context.active_object; lamp_proto.data.materials.append(lm); lamp_proto.visible_shadow = False
lp = []
sun_az = math.atan2(sun_dir.x, sun_dir.y)
for k in range(700):
    a = sun_az + math.radians(-28 + rr_.random() * 40); r = 3700 + rr_.random() * 2200
    x = cx + math.sin(a) * r; y = cy + math.cos(a) * r; lp.append((x, y, 8 + rr_.random() ** 2 * 140, 0.0, 0.6 + rr_.random() * 0.8))
lc = bpy.data.collections.new('town_lights_proto'); lc.objects.link(lamp_proto)
for c_ in list(lamp_proto.users_collection):
    if c_ is not lc: c_.objects.unlink(lamp_proto)
if os.environ.get('FAR_TOWN') == '1': scatter_points('town_lights', lc, lp)      # off: with the sun still up, lamps over the far water read as glitter, not as a town
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = float(os.environ.get('LOOK_SUN', '9.0')) if DAY else 5.0; sun.angle = math.radians(0.6); sun.color = (1.0, 0.96, 0.9) if DAY else (1.0, 0.55, 0.28)
so = bpy.data.objects.new('sun', sun); scn.collection.objects.link(so)
so.rotation_euler = (-sun_dir).to_track_quat('-Z', 'Y').to_euler()
T['sun_px'] = [bu, bv, W, H]
mark('sky')

# ---------------------------------------------------------------- the slab of air (LOOK_AIR: how thick against the usual, 0 leaves it out)
# This morning's box of scattering air cut the ground's light to a third at any density. The cause: it was hidden from shadow rays,
# and Cycles carries "this ray is inside that volume" along a path; a shadow ray that never meets the box's wall never leaves it,
# so the way to the sun ran through air without end. This slab is seen by every kind of ray, so every ray leaves it properly. It is
# 76 m thick: light from the sun and the sky crosses about a hundred metres of it (under 1% lost), while the camera looks along it
# for kilometres. It takes light out (absorption) and gives the horizon sky's light back in (emission) by the same measure: exactly
# the air's veil, with no scattering to trace and no noise.
try:
    if AIR_ON:
        import numpy as _npa
        _beta = AIR_K / AIR_M; _nsec = max(1, int(os.environ.get('AIR_SECTORS', '24'))); _z0 = -6.0; _z1 = AIR_TOP
        _cols = [(0.72, 0.8, 0.9)] * _nsec
        try:
            # the air's own light, by the way one looks: the sky photograph from the horizon to 4 degrees up, in each of 24 directions
            # (toward the sun the haze is bright and warm, away from it grey-blue: the eye sees that at once when it is missing)
            _sp = _npa.empty(192 * 96 * 4, _npa.float32); SKY_SOFT.pixels.foreach_get(_sp); _sp = _npa.minimum(_sp.reshape(96, 192, 4)[48:50, :, :3].mean(0), 1.6)
            _th = float(mp.inputs['Rotation'].default_value[2]); _cc = []
            for _k in range(_nsec):
                _acc = _npa.zeros(3, _npa.float32)
                for _q in range(8):
                    _phi = (_k + (_q + 0.5) / 8.0) * 2 * math.pi / _nsec; _u = (0.5 - (_phi + _th) / (2 * math.pi)) % 1.0; _acc += _sp[int(_u * 192) % 192]
                _cc.append(_acc / 8.0)
            _cc = _npa.array(_cc); _cc = 0.25 * _npa.roll(_cc, 1, 0) + 0.5 * _cc + 0.25 * _npa.roll(_cc, -1, 0)
            _cols = [tuple(float(v) for v in c_) for c_ in _cc]
        except Exception:
            import traceback; traceback.print_exc()
        def _air_piece(verts, faces, col):
            me_ = bpy.data.meshes.new('air'); me_.from_pydata(verts, [], faces); me_.update()
            ob_ = bpy.data.objects.new('air', me_); scn.collection.objects.link(ob_)
            am_ = bpy.data.materials.new('air'); am_.use_nodes = True; an_ = am_.node_tree; an_.nodes.clear()
            ao_ = an_.nodes.new('ShaderNodeOutputMaterial')
            aa_ = an_.nodes.new('ShaderNodeVolumeAbsorption'); aa_.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1); aa_.inputs['Density'].default_value = _beta
            ae_ = an_.nodes.new('ShaderNodeEmission'); ae_.inputs['Color'].default_value = (col[0], col[1], col[2], 1); ae_.inputs['Strength'].default_value = _beta * float(bg.inputs['Strength'].default_value) * 0.9 * SKY_SEEN
            as_ = an_.nodes.new('ShaderNodeAddShader'); an_.links.new(aa_.outputs[0], as_.inputs[0]); an_.links.new(ae_.outputs[0], as_.inputs[1])
            an_.links.new(as_.outputs[0], ao_.inputs['Volume']); me_.materials.append(am_); return ob_
        def _prism(ring):
            """a closed solid over a flat outline (counter-clockwise), from _z0 up to _z1"""
            n_ = len(ring); vs_ = [(x_, y_, _z0) for x_, y_ in ring] + [(x_, y_, _z1) for x_, y_ in ring]
            fs_ = [tuple(range(n_ - 1, -1, -1)), tuple(range(n_, 2 * n_))] + [(k_, (k_ + 1) % n_, (k_ + 1) % n_ + n_, k_ + n_) for k_ in range(n_)]
            return vs_, fs_
        _one = False
        if os.environ.get('AIR_ONE', '1') != '0':
            # (23 December, for the film: the 24 wedges met at the point the camera started from, and ten metres on they showed as grey
            #  curtains.) One slab, its light by the direction of the ray itself, so it holds wherever the camera goes.
            try:
                _row = _sp.copy()
                for _r in range(3): _row = sum(_npa.roll(_row, _d, 0) for _d in range(-8, 9)) / 17.0
                _im = _npa.ones((96, 192, 4), _npa.float32); _im[:, :, :3] = _row[None]
                _ai = bpy.data.images.new('air_light', 192, 96, float_buffer=True); _ai.pixels.foreach_set(_im.ravel())
                _ai.filepath_raw = os.path.join(ASSETS, 'air_light.hdr'); _ai.file_format = 'HDR'; _ai.save(); _ai = bpy.data.images.load(os.path.join(ASSETS, 'air_light.hdr'))
                _v, _f = _prism([(cx + math.cos(k_ * 2 * math.pi / 128) * AIR_R, cy + math.sin(k_ * 2 * math.pi / 128) * AIR_R) for k_ in range(128)])
                _ob = _air_piece(_v, _f, (0.72, 0.8, 0.9)); _am = _ob.data.materials[0]; _an = _am.node_tree
                _em = next(n_ for n_ in _an.nodes if n_.type == 'EMISSION')
                _ge = _an.nodes.new('ShaderNodeNewGeometry'); _ng = _an.nodes.new('ShaderNodeVectorMath'); _ng.operation = 'SCALE'; _ng.inputs['Scale'].default_value = -1.0
                _an.links.new(_ge.outputs['Incoming'], _ng.inputs[0])
                _fl = _an.nodes.new('ShaderNodeVectorMath'); _fl.operation = 'MULTIPLY'; _fl.inputs[1].default_value = (1.0, 1.0, 0.0); _an.links.new(_ng.outputs[0], _fl.inputs[0])
                _mpa = _an.nodes.new('ShaderNodeMapping'); _mpa.inputs['Rotation'].default_value = tuple(mp.inputs['Rotation'].default_value); _an.links.new(_fl.outputs[0], _mpa.inputs['Vector'])
                _et = _an.nodes.new('ShaderNodeTexEnvironment'); _et.image = _ai; _an.links.new(_mpa.outputs[0], _et.inputs['Vector']); _an.links.new(_et.outputs['Color'], _em.inputs['Color'])
                _am.cycles.homogeneous_volume = True          # one value along the whole ray (the colour depends on its direction only): no marching
                _one = True; print('AIR one slab, its light by the way the ray goes', flush=True)
            except Exception:
                import traceback; traceback.print_exc()
        if _one: pass
        elif _nsec == 1:
            _v, _f = _prism([(cx + math.cos(k_ * 2 * math.pi / 128) * AIR_R, cy + math.sin(k_ * 2 * math.pi / 128) * AIR_R) for k_ in range(128)]); _air_piece(_v, _f, _cols[0])
        else:
            # the camera stands in a small round piece of its own (so it is never on the edge between two); round it the sectors, each a
            # finger's width clear of its neighbours (two volumes sharing a wall would have to be left and entered at the same instant)
            _rin = 80.0; _gap = 0.02; _mean = tuple(float(v) for v in _npa.array(_cols).mean(0))
            _v, _f = _prism([(cx + math.cos(k_ * 2 * math.pi / 48) * _rin, cy + math.sin(k_ * 2 * math.pi / 48) * _rin) for k_ in range(48)]); _air_piece(_v, _f, _mean)
            for _k in range(_nsec):
                _a0 = _k * 2 * math.pi / _nsec; _a1 = (_k + 1) * 2 * math.pi / _nsec; _ri = _rin + 0.05; _ring = []
                _ring.append((cx + math.cos(_a0 + _gap / _ri) * _ri, cy + math.sin(_a0 + _gap / _ri) * _ri))
                for _q in range(5): _aa_ = _a0 + _gap / AIR_R + (_a1 - _a0 - 2 * _gap / AIR_R) * _q / 4.0; _ring.append((cx + math.cos(_aa_) * AIR_R, cy + math.sin(_aa_) * AIR_R))
                _ring.append((cx + math.cos(_a1 - _gap / _ri) * _ri, cy + math.sin(_a1 - _gap / _ri) * _ri))
                _v, _f = _prism(_ring); _air_piece(_v, _f, _cols[_k])
        print('AIR slab: 1/e every', round(1.0 / _beta), 'm; top', AIR_TOP, 'm, out to', AIR_R, 'm;', _nsec, 'directions, light from', [round(v, 2) for v in min(_cols, key=sum)], 'to', [round(v, 2) for v in max(_cols, key=sum)], flush=True)
    else:
        print('AIR slab off', flush=True)
except Exception:
    import traceback; traceback.print_exc()
