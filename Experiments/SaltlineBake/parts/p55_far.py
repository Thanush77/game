# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: mountains, distant town. Edit only this file for this part.
# ---------------------------------------------------------------- the far coast: forested mountains across the bay and inland, with a town's lights along the shore
import bmesh
cx, cy = S['cam']['pos'][0], S['cam']['pos'][1]
# Seen from the road the far coast is a few degrees tall: ranges one behind another, each paler and nearer the sky's own colour
# than the one in front (the air between), never a wall. Foothills rise slowly from an uneven shore; the high ground stands far
# back, so its crests clear the nearer ridges by a degree or two and no more.
bm = bmesh.new(); nA, nR = 2160, 170; R0, R1 = 2600.0, 30000.0; grid = []
import random as _r; rr_ = _r.Random(11)
from mathutils import noise as _mn
def _sst(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
sun_deg = math.degrees(math.atan2(sun_dir.x, sun_dir.y))
# islets in the bay toward the sun (dark shapes on the bright water give the distance its scale): bearing from the sun, range, height, radius
ISLETS = [(-17.0, 3100.0, 95.0, 260.0), (-11.5, 4300.0, 60.0, 180.0), (12.5, 3600.0, 120.0, 330.0), (21.0, 5200.0, 70.0, 420.0), (-27.0, 6100.0, 150.0, 520.0)]
isl = [(cx + math.sin(math.radians(sun_deg + b_)) * r_, cy + math.cos(math.radians(sun_deg + b_)) * r_, h_, w_) for b_, r_, h_, w_ in ISLETS]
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
        # open water to the west and a gap under the sun; lower ground across the bay beside the sun (all eased: no cliffs)
        west = _sst(185, 200, deg) * (1 - _sst(290, 305, deg))
        gap = 1 - _sst(6, 17, abs(sd))
        land = (1 - west) * (1 - gap)
        head = _sst(8, 18, sd) * (1 - _sst(50, 72, sd))
        dist_ = (r - shore) / 1000.0                                             # km inland
        env_ = _sst(0.0, 1.6, dist_) * (0.16 + 0.34 * _sst(1.0, 5.0, dist_) + 0.5 * _sst(5.0, 17.0, dist_)) * (1.0 - 0.5 * _sst(20.0, 27.4, dist_))
        z = h * land * env_ * (1.0 - 0.4 * head)
        zi = 0.0
        for ix, iy, ih, iw in isl:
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
mmat = bpy.data.materials.new('far_forest'); mmat.use_nodes = True; mnt = mmat.node_tree; mb = mnt.nodes['Principled BSDF']; MN = mnt.nodes; ML = mnt.links
oc = MN.new('ShaderNodeTexCoord')
fn = MN.new('ShaderNodeTexNoise'); fn.inputs['Scale'].default_value = 0.02; fn.inputs['Detail'].default_value = 6; ML.new(oc.outputs['Object'], fn.inputs['Vector'])
fn2 = MN.new('ShaderNodeTexNoise'); fn2.inputs['Scale'].default_value = 0.0016; fn2.inputs['Detail'].default_value = 5; ML.new(oc.outputs['Object'], fn2.inputs['Vector'])
fmix = MN.new('ShaderNodeMath'); fmix.operation = 'MULTIPLY_ADD'; fmix.inputs[1].default_value = 0.55; ML.new(fn.outputs['Fac'], fmix.inputs[0]); ML.new(fn2.outputs['Fac'], fmix.inputs[2])
fnm = MN.new('ShaderNodeMapRange'); fnm.inputs[1].default_value = 0.45; fnm.inputs[2].default_value = 1.05; ML.new(fmix.outputs[0], fnm.inputs[0])
fr_ = MN.new('ShaderNodeValToRGB'); fr_.color_ramp.elements[0].color = (0.014, 0.032, 0.014, 1); fr_.color_ramp.elements[1].color = (0.07, 0.095, 0.03, 1)
ML.new(fnm.outputs[0], fr_.inputs['Fac']); mb.inputs['Roughness'].default_value = 0.92
try:   # forest where the slope allows, bare rock on the steep faces and the highest crests; a canopy is rough: a little bump
    gN = MN.new('ShaderNodeNewGeometry'); sz = MN.new('ShaderNodeSeparateXYZ'); ML.new(gN.outputs['Normal'], sz.inputs[0])
    st = MN.new('ShaderNodeMapRange'); st.inputs[1].default_value = 0.7; st.inputs[2].default_value = 0.5; ML.new(sz.outputs['Z'], st.inputs[0])
    hz_ = MN.new('ShaderNodeSeparateXYZ'); ML.new(gN.outputs['Position'], hz_.inputs[0])
    crest = MN.new('ShaderNodeMapRange'); crest.inputs[1].default_value = 1050; crest.inputs[2].default_value = 1450; ML.new(hz_.outputs['Z'], crest.inputs[0])
    rk = MN.new('ShaderNodeMath'); rk.operation = 'MAXIMUM'; ML.new(st.outputs[0], rk.inputs[0]); ML.new(crest.outputs[0], rk.inputs[1])
    rockc = MN.new('ShaderNodeMix'); rockc.data_type = 'RGBA'; ML.new(rk.outputs[0], rockc.inputs[0]); ML.new(fr_.outputs['Color'], rockc.inputs[6])
    rockc.inputs[7].default_value = (0.15, 0.125, 0.1, 1); ML.new(rockc.outputs[2], mb.inputs['Base Color'])
    bp_ = MN.new('ShaderNodeBump'); bp_.inputs['Strength'].default_value = 0.6; bp_.inputs['Distance'].default_value = 14.0; ML.new(fn.outputs['Fac'], bp_.inputs['Height']); ML.new(bp_.outputs['Normal'], mb.inputs['Normal'])
except Exception:
    import traceback; traceback.print_exc(); ML.new(fr_.outputs['Color'], mb.inputs['Base Color'])
try:
    # the air between: each point is mixed toward the sky's own colour low on the horizon in its direction (what the air scatters
    # into the line of sight), more with distance and more in the valleys than on the crests. So ranges fade into the sky behind
    # them, warm toward the sun and blue-grey away from it, with no colour chosen by hand.
    gpos = MN.new('ShaderNodeNewGeometry'); camv = tuple(S['cam']['pos'])
    vv = MN.new('ShaderNodeVectorMath'); vv.operation = 'SUBTRACT'; ML.new(gpos.outputs['Position'], vv.inputs[0]); vv.inputs[1].default_value = camv
    vs_ = MN.new('ShaderNodeSeparateXYZ'); ML.new(vv.outputs['Vector'], vs_.inputs[0])
    flat = MN.new('ShaderNodeCombineXYZ'); ML.new(vs_.outputs['X'], flat.inputs['X']); ML.new(vs_.outputs['Y'], flat.inputs['Y'])
    fl_ = MN.new('ShaderNodeVectorMath'); fl_.operation = 'LENGTH'; ML.new(flat.outputs[0], fl_.inputs[0])
    up_ = MN.new('ShaderNodeMath'); up_.operation = 'MULTIPLY'; up_.inputs[1].default_value = 0.05; ML.new(fl_.outputs['Value'], up_.inputs[0])       # 3 degrees up
    hd_ = MN.new('ShaderNodeCombineXYZ'); ML.new(vs_.outputs['X'], hd_.inputs['X']); ML.new(vs_.outputs['Y'], hd_.inputs['Y']); ML.new(up_.outputs[0], hd_.inputs['Z'])
    hmp = MN.new('ShaderNodeMapping'); hmp.inputs['Rotation'].default_value = tuple(mp.inputs['Rotation'].default_value); ML.new(hd_.outputs[0], hmp.inputs['Vector'])
    # (a small, soft copy of the sky: the air's colour changes slowly round the horizon; the full picture's rays and cloud edges
    #  would draw themselves on the hills as upright streaks)
    soft = env.image.copy(); soft.name = 'sky_soft'; soft.scale(192, 96)
    soft.filepath_raw = os.path.join(ASSETS, 'sky_soft.hdr'); soft.file_format = 'HDR'; soft.save()      # (the renderer reads files, not a copy changed in memory)
    henv = MN.new('ShaderNodeTexEnvironment'); henv.image = bpy.data.images.load(os.path.join(ASSETS, 'sky_soft.hdr')); ML.new(hmp.outputs['Vector'], henv.inputs['Vector'])
    hcl = MN.new('ShaderNodeMix'); hcl.data_type = 'RGBA'; hcl.blend_type = 'DARKEN'; hcl.inputs[0].default_value = 1.0; ML.new(henv.outputs['Color'], hcl.inputs[6]); hcl.inputs[7].default_value = (1.6, 1.6, 1.6, 1)
    dd = MN.new('ShaderNodeVectorMath'); dd.operation = 'LENGTH'; ML.new(vv.outputs['Vector'], dd.inputs[0])
    lowz = MN.new('ShaderNodeMath'); lowz.operation = 'MULTIPLY'; lowz.inputs[1].default_value = -1.0 / 220.0; ML.new(vs_.outputs['Z'], lowz.inputs[0])
    lowe = MN.new('ShaderNodeMath'); lowe.operation = 'EXPONENT'; ML.new(lowz.outputs[0], lowe.inputs[0])
    thick = MN.new('ShaderNodeMath'); thick.operation = 'MULTIPLY_ADD'; thick.inputs[1].default_value = 1.1; thick.inputs[2].default_value = 1.0; ML.new(lowe.outputs[0], thick.inputs[0])
    ex0 = MN.new('ShaderNodeMath'); ex0.operation = 'MULTIPLY'; ML.new(dd.outputs['Value'], ex0.inputs[0]); ML.new(thick.outputs[0], ex0.inputs[1])
    ex = MN.new('ShaderNodeMath'); ex.operation = 'MULTIPLY'; ex.inputs[1].default_value = -1.0 / float(os.environ.get('FAR_AIR_M', '21000')); ML.new(ex0.outputs[0], ex.inputs[0])
    ee = MN.new('ShaderNodeMath'); ee.operation = 'EXPONENT'; ML.new(ex.outputs[0], ee.inputs[0])
    fa = MN.new('ShaderNodeMath'); fa.operation = 'SUBTRACT'; fa.inputs[0].default_value = 1.0; ML.new(ee.outputs[0], fa.inputs[1])
    hem = MN.new('ShaderNodeEmission'); ML.new(hcl.outputs[2], hem.inputs['Color']); hem.inputs['Strength'].default_value = float(bg.inputs['Strength'].default_value) * 0.8
    msx = MN.new('ShaderNodeMixShader'); ML.new(fa.outputs[0], msx.inputs[0]); ML.new(mb.outputs[0], msx.inputs[1]); ML.new(hem.outputs[0], msx.inputs[2])
    ML.new(msx.outputs[0], MN['Material Output'].inputs['Surface'])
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

# ---------------------------------------------------------------- the air itself (23 December; LOOK_AIR = how thick, 0 leaves it out)
# Real air between the camera and everything: the distance pales by itself, light hangs in the shade under the palms and the
# sun's shafts stand in it. A thin even haze, scattering mostly forward (as humid sea air does).
try:
    _air = float(os.environ.get('LOOK_AIR', '0') or 0)
    if DAY and not AREA_RUN and _air > 0:
        _cx, _cy = S['cam']['pos'][0], S['cam']['pos'][1]
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(_cx, _cy, 120.0)); _ab = bpy.context.active_object; _ab.name = 'air'; _ab.scale = (5000.0, 5000.0, 400.0)
        _am = bpy.data.materials.new('air'); _am.use_nodes = True; _an = _am.node_tree; _an.nodes.clear()
        _ao = _an.nodes.new('ShaderNodeOutputMaterial'); _av = _an.nodes.new('ShaderNodeVolumeScatter'); _av.inputs['Density'].default_value = _air; _av.inputs['Anisotropy'].default_value = 0.72; _av.inputs['Color'].default_value = (0.93, 0.96, 1.0, 1)
        _an.links.new(_av.outputs['Volume'], _ao.inputs['Volume']); _ab.data.materials.append(_am)
        try: _ab.visible_shadow = False
        except Exception: pass
        scn.cycles.volume_bounces = 1
        print('AIR', _air, flush=True)
except Exception:
    import traceback; traceback.print_exc()

