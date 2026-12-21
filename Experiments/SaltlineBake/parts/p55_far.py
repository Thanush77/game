# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: mountains, distant town. Edit only this file for this part.
# ---------------------------------------------------------------- the far coast: forested mountains across the bay and inland, with a town's lights along the shore
import bmesh
cx, cy = S['cam']['pos'][0], S['cam']['pos'][1]
bm = bmesh.new(); nA, nR = 240, 30; R0, R1 = 3500.0, 16000.0; grid = []
import random as _r; rr_ = _r.Random(11)
def hn(x, y):
    return (math.sin(x * 0.00061 + 1.3) * math.cos(y * 0.00053) + 0.5 * math.sin(x * 0.0017 + y * 0.0013) + 0.25 * math.sin(x * 0.0043 - y * 0.0037) + 0.12 * math.sin(x * 0.011 + y * 0.009))
for j in range(nR + 1):
    row = []
    for i in range(nA):
        a = i / nA * 2 * math.pi; t = j / nR; r = R0 + (R1 - R0) * t ** 1.4
        x = cx + math.sin(a) * r; y = cy + math.cos(a) * r; deg = (math.degrees(a)) % 360
        sd = (deg - math.degrees(math.atan2(sun_dir.x, sun_dir.y))) % 360    # bearing relative to the sun
        sea = 0.0 if (190 < deg < 300) or (sd < 9 or sd > 348) else 1.0    # open water to the west and under the sun
        far_hills = 1.0 if 300 <= deg and sd >= 9 and sd <= 60 else 0.0      # a lower headland across the bay, left of the sun
        h = (500 + 700 * abs(hn(x, y)) + 260 * hn(x * 2.1, y * 2.1)) * min(1.0, t * 6) * (1 - 0.4 * t)
        if far_hills: h = (h * 0.6 + 160 * abs(hn(x * 3.3, y * 3.3))) * min(1.0, max(0.0, (r - 4200) / 1500))
        h *= sea if not far_hills else 1.0
        row.append(bm.verts.new((x, y, max(-25.0, h - 30))))
    grid.append(row)
for j in range(nR):
    for i in range(nA):
        bm.faces.new((grid[j][i], grid[j][(i + 1) % nA], grid[j + 1][(i + 1) % nA], grid[j + 1][i]))
mme = bpy.data.meshes.new('far_mountains'); bm.to_mesh(mme); bm.free()
for p in mme.polygons: p.use_smooth = True
mo = bpy.data.objects.new('far_mountains', mme); scn.collection.objects.link(mo)
mmat = bpy.data.materials.new('far_forest'); mmat.use_nodes = True; mnt = mmat.node_tree; mb = mnt.nodes['Principled BSDF']
fn = mnt.nodes.new('ShaderNodeTexNoise'); fn.inputs['Scale'].default_value = 0.02; mnt.links.new(mnt.nodes.new('ShaderNodeTexCoord').outputs['Object'], fn.inputs['Vector'])
fr_ = mnt.nodes.new('ShaderNodeValToRGB'); fr_.color_ramp.elements[0].color = (0.035, 0.05, 0.025, 1); fr_.color_ramp.elements[1].color = (0.09, 0.1, 0.05, 1)
mnt.links.new(fn.outputs['Fac'], fr_.inputs['Fac']); mnt.links.new(fr_.outputs['Color'], mb.inputs['Base Color']); mb.inputs['Roughness'].default_value = 0.95
try:   # aerial perspective: further ranges fade into the warm-grey evening air, nearer ones keep their dark forest
    gpos = mnt.nodes.new('ShaderNodeNewGeometry'); dd = mnt.nodes.new('ShaderNodeVectorMath'); dd.operation = 'DISTANCE'
    mnt.links.new(gpos.outputs['Position'], dd.inputs[0]); dd.inputs[1].default_value = tuple(S['cam']['pos'])
    ex = mnt.nodes.new('ShaderNodeMath'); ex.operation = 'MULTIPLY'; ex.inputs[1].default_value = -1.0 / 9000.0; mnt.links.new(dd.outputs['Value'], ex.inputs[0])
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

