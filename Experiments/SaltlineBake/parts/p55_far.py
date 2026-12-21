# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: mountains, distant town. Edit only this file for this part.
# ---------------------------------------------------------------- the far coast: forested mountains across the bay and inland, with a town's lights along the shore
import bmesh
cx, cy = S['cam']['pos'][0], S['cam']['pos'][1]
bm = bmesh.new(); nA, nR = 1440, 110; R0, R1 = 3500.0, 16000.0; grid = []
import random as _r; rr_ = _r.Random(11)
from mathutils import noise as _mn
def hn(x, y):
    return (math.sin(x * 0.00061 + 1.3) * math.cos(y * 0.00053) + 0.5 * math.sin(x * 0.0017 + y * 0.0013) + 0.25 * math.sin(x * 0.0043 - y * 0.0037) + 0.12 * math.sin(x * 0.011 + y * 0.009))
def _sst(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
sun_deg = math.degrees(math.atan2(sun_dir.x, sun_dir.y))
raw = []
for j in range(nR + 1):
    row = []
    for i in range(nA):
        a = i / nA * 2 * math.pi; t = j / nR; r = R0 + (R1 - R0) * t ** 1.5
        x = cx + math.sin(a) * r; y = cy + math.cos(a) * r; deg = math.degrees(a) % 360
        sd = (deg - sun_deg + 180) % 360 - 180                                  # bearing from the sun, -180..180
        # eroded ridges: a ridged multifractal for the crests and gullies, a broad fractal for the massifs
        ridge = _mn.ridged_multi_fractal(Vector((x * 0.00021, y * 0.00021, 0.37)), 0.9, 2.05, 8, 1.0, 2.2, noise_basis='PERLIN_ORIGINAL')
        mass = _mn.fractal(Vector((x * 0.00007, y * 0.00007, 1.9)), 0.75, 2.0, 4, noise_basis='PERLIN_ORIGINAL')
        h = (0.55 + 0.45 * mass) * ridge
        # open water to the west and a gap under the sun; a lower headland across the bay left of the sun (edges eased, no cliffs)
        west = _sst(185, 200, deg) * (1 - _sst(290, 305, deg))
        gap = 1 - _sst(5, 14, abs(sd))
        land = (1 - west) * (1 - gap)
        head = _sst(8, 16, sd) * (1 - _sst(55, 70, sd)) * (1 if deg >= 290 or deg < 60 else 0)
        rise = _sst(0.0, 0.12, t) * (1 - 0.35 * t)
        row.append((x, y, h * land * rise * (0.55 if head > 0.5 else 1.0)))
    raw.append(row)
vals = sorted(v[2] for row in raw for v in row if v[2] > 0.001)
top = vals[int(len(vals) * 0.97)] if vals else 1.0
for row in raw:
    grid.append([bm.verts.new((x, y, max(-25.0, h / top * 1150.0 - 30.0))) for x, y, h in row])
for j in range(nR):
    for i in range(nA):
        bm.faces.new((grid[j][i], grid[j][(i + 1) % nA], grid[j + 1][(i + 1) % nA], grid[j + 1][i]))
mme = bpy.data.meshes.new('far_mountains'); bm.to_mesh(mme); bm.free()
for p in mme.polygons: p.use_smooth = True
mo = bpy.data.objects.new('far_mountains', mme); scn.collection.objects.link(mo)
mmat = bpy.data.materials.new('far_forest'); mmat.use_nodes = True; mnt = mmat.node_tree; mb = mnt.nodes['Principled BSDF']
fn = mnt.nodes.new('ShaderNodeTexNoise'); fn.inputs['Scale'].default_value = 0.02; mnt.links.new(mnt.nodes.new('ShaderNodeTexCoord').outputs['Object'], fn.inputs['Vector'])
fr_ = mnt.nodes.new('ShaderNodeValToRGB'); fr_.color_ramp.elements[0].color = (0.035, 0.05, 0.025, 1); fr_.color_ramp.elements[1].color = (0.09, 0.1, 0.05, 1)
mnt.links.new(fn.outputs['Fac'], fr_.inputs['Fac']); mb.inputs['Roughness'].default_value = 0.95
try:   # forest where the slope allows, bare rock on the steep faces and crests
    gN = mnt.nodes.new('ShaderNodeNewGeometry'); sz = mnt.nodes.new('ShaderNodeSeparateXYZ'); mnt.links.new(gN.outputs['Normal'], sz.inputs[0])
    st = mnt.nodes.new('ShaderNodeMapRange'); st.inputs[1].default_value = 0.72; st.inputs[2].default_value = 0.55; mnt.links.new(sz.outputs['Z'], st.inputs[0])
    hz_ = mnt.nodes.new('ShaderNodeSeparateXYZ'); mnt.links.new(gN.outputs['Position'], hz_.inputs[0])
    crest = mnt.nodes.new('ShaderNodeMapRange'); crest.inputs[1].default_value = 750; crest.inputs[2].default_value = 1100; mnt.links.new(hz_.outputs['Z'], crest.inputs[0])
    rk = mnt.nodes.new('ShaderNodeMath'); rk.operation = 'MAXIMUM'; mnt.links.new(st.outputs[0], rk.inputs[0]); mnt.links.new(crest.outputs[0], rk.inputs[1])
    rockc = mnt.nodes.new('ShaderNodeMix'); rockc.data_type = 'RGBA'; mnt.links.new(rk.outputs[0], rockc.inputs[0]); mnt.links.new(fr_.outputs['Color'], rockc.inputs[6])
    rockc.inputs[7].default_value = (0.16, 0.13, 0.1, 1); mnt.links.new(rockc.outputs[2], mb.inputs['Base Color'])
    fr_.color_ramp.elements[0].color = (0.018, 0.04, 0.016, 1); fr_.color_ramp.elements[1].color = (0.06, 0.085, 0.03, 1)
except Exception:
    import traceback; traceback.print_exc(); mnt.links.new(fr_.outputs['Color'], mb.inputs['Base Color'])
try:   # aerial perspective: further ranges fade into the warm-grey evening air, nearer ones keep their dark forest
    gpos = mnt.nodes.new('ShaderNodeNewGeometry'); dd = mnt.nodes.new('ShaderNodeVectorMath'); dd.operation = 'DISTANCE'
    mnt.links.new(gpos.outputs['Position'], dd.inputs[0]); dd.inputs[1].default_value = tuple(S['cam']['pos'])
    ex = mnt.nodes.new('ShaderNodeMath'); ex.operation = 'MULTIPLY'; ex.inputs[1].default_value = -1.0 / 15000.0; mnt.links.new(dd.outputs['Value'], ex.inputs[0])
    ee = mnt.nodes.new('ShaderNodeMath'); ee.operation = 'EXPONENT'; mnt.links.new(ex.outputs[0], ee.inputs[0])
    fa = mnt.nodes.new('ShaderNodeMath'); fa.operation = 'SUBTRACT'; fa.inputs[0].default_value = 1.0; mnt.links.new(ee.outputs[0], fa.inputs[1])
    hem = mnt.nodes.new('ShaderNodeEmission'); hem.inputs['Color'].default_value = (0.62, 0.5, 0.48, 1); hem.inputs['Strength'].default_value = 0.55
    msx = mnt.nodes.new('ShaderNodeMixShader'); mnt.links.new(fa.outputs[0], msx.inputs[0]); mnt.links.new(mb.outputs[0], msx.inputs[1]); mnt.links.new(hem.outputs[0], msx.inputs[2])
    mnt.links.new(msx.outputs[0], mnt.nodes['Material Output'].inputs['Surface'])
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
scatter_points('town_lights', lc, lp)
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 5.0; sun.angle = math.radians(0.6); sun.color = (1.0, 0.55, 0.28)
so = bpy.data.objects.new('sun', sun); scn.collection.objects.link(so)
so.rotation_euler = (-sun_dir).to_track_quat('-Z', 'Y').to_euler()
T['sun_px'] = [bu, bv, W, H]
mark('sky')

