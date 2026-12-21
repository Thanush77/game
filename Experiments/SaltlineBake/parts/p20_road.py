# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: road, markings, wet road, guardrails, roadside. Edit only this file for this part.
def road_material():
    # rain-soaked asphalt: darker, near-mirror in the puddles, gravel on the shoulders, painted lines
    mat = bpy.data.materials.new('road'); mat.use_nodes = True; nt = mat.node_tree; N = nt.nodes; L = nt.links
    bsdf = N['Principled BSDF']
    uv = N.new('ShaderNodeTexCoord').outputs['UV']; xyz = N.new('ShaderNodeSeparateXYZ'); L.new(uv, xyz.inputs[0])
    a = scan_nodes(nt, 'asphalt_02', uv, 0.25); g = scan_nodes(nt, 'gravel_road', uv, 0.4)
    au = N.new('ShaderNodeMath'); au.operation = 'ABSOLUTE'; L.new(xyz.outputs['X'], au.inputs[0])
    sh = N.new('ShaderNodeMapRange'); sh.inputs[1].default_value = 4.0; sh.inputs[2].default_value = 4.15; L.new(au.outputs[0], sh.inputs[0])
    # lines: edge lines at 3.55-3.72 m, dashed centre line
    e1 = N.new('ShaderNodeMath'); e1.operation = 'COMPARE'; e1.inputs[1].default_value = 3.635; e1.inputs[2].default_value = 0.085; L.new(au.outputs[0], e1.inputs[0])
    c1 = N.new('ShaderNodeMath'); c1.operation = 'COMPARE'; c1.inputs[1].default_value = 0.0; c1.inputs[2].default_value = 0.075; L.new(au.outputs[0], c1.inputs[0])
    dash = N.new('ShaderNodeMath'); dash.operation = 'PINGPONG'; dash.inputs[1].default_value = 6.0; L.new(xyz.outputs['Y'], dash.inputs[0])
    dg = N.new('ShaderNodeMath'); dg.operation = 'LESS_THAN'; dg.inputs[1].default_value = 1.5; L.new(dash.outputs[0], dg.inputs[0])
    cm = N.new('ShaderNodeMath'); cm.operation = 'MULTIPLY'; L.new(c1.outputs[0], cm.inputs[0]); L.new(dg.outputs[0], cm.inputs[1])
    line = N.new('ShaderNodeMath'); line.operation = 'MAXIMUM'; L.new(e1.outputs[0], line.inputs[0]); L.new(cm.outputs[0], line.inputs[1])
    wet = N.new('ShaderNodeMix'); wet.data_type = 'RGBA'; wet.blend_type = 'MULTIPLY'; wet.inputs[0].default_value = 1.0
    L.new(a['diff'], wet.inputs[6]); wet.inputs[7].default_value = (0.42, 0.42, 0.42, 1)
    paint = N.new('ShaderNodeRGB'); paint.outputs[0].default_value = (0.75, 0.75, 0.72, 1)
    gd = N.new('ShaderNodeHueSaturation'); gd.inputs['Saturation'].default_value = 0.35; gd.inputs['Value'].default_value = 0.8; L.new(g['diff'], gd.inputs['Color'])   # grey roadside gravel, not orange
    col = mix(nt, line.outputs[0], wet.outputs[2], paint.outputs[0]); col = mix(nt, sh.outputs[0], col, gd.outputs['Color'])
    # puddles from large-scale noise: near-zero roughness, flat normal
    pn = N.new('ShaderNodeTexNoise'); pn.inputs['Scale'].default_value = 0.35; pn.inputs['Detail'].default_value = 6
    L.new(uv, pn.inputs['Vector'])
    pud = N.new('ShaderNodeMapRange'); pud.inputs[1].default_value = 0.44; pud.inputs[2].default_value = 0.5; L.new(pn.outputs['Fac'], pud.inputs[0])
    rr = N.new('ShaderNodeMath'); rr.operation = 'MULTIPLY'; rr.inputs[1].default_value = 0.28; L.new(a['rough'], rr.inputs[0])
    rough = mix(nt, pud.outputs[0], rr.outputs[0], N.new('ShaderNodeValue').outputs[0], 'FLOAT')
    rough = mix(nt, sh.outputs[0], rough, g['rough'], 'FLOAT')
    flat = N.new('ShaderNodeNewGeometry').outputs['Normal']
    rip = N.new('ShaderNodeTexVoronoi'); rip.inputs['Scale'].default_value = 9.0; L.new(uv, rip.inputs['Vector'])
    rwv = N.new('ShaderNodeMath'); rwv.operation = 'SINE'; rm_ = N.new('ShaderNodeMath'); rm_.operation = 'MULTIPLY'; rm_.inputs[1].default_value = 60.0
    L.new(rip.outputs['Distance'], rm_.inputs[0]); L.new(rm_.outputs[0], rwv.inputs[0])
    rb_ = N.new('ShaderNodeBump'); rb_.inputs['Strength'].default_value = 0.06; rb_.inputs['Distance'].default_value = 0.001; L.new(rwv.outputs[0], rb_.inputs['Height'])
    nrm = mix(nt, pud.outputs[0], a['normal'], rb_.outputs['Normal'], 'VECTOR')
    L.new(col, bsdf.inputs['Base Color']); L.new(rough, bsdf.inputs['Roughness']); L.new(nrm, bsdf.inputs['Normal'])
    bsdf.inputs['Coat Weight'].default_value = 0.55; bsdf.inputs['Coat Roughness'].default_value = 0.06
    return mat


def metal(name, rgb, rough):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Metallic'].default_value = 1.0; b.inputs['Roughness'].default_value = rough
    return m


road = import_obj('road'); road.data.materials.append(road_material())
rail = import_obj('rail'); rail.data.materials.append(metal('rail', (0.42, 0.44, 0.45), 0.55))
for o in (road, rail):
    for p in o.data.polygons: p.use_smooth = True
post_mat = metal('post', (0.42, 0.43, 0.45), 0.5)
bpy.ops.mesh.primitive_cube_add(size=1); post = bpy.context.active_object; post.scale = (0.07, 0.05, 0.45); post.data.materials.append(post_mat)
for x, y, z, yaw in S['posts']:
    o = post.copy(); o.location = (x, y, z + 0.45); o.rotation_euler = (0, 0, yaw); scn.collection.objects.link(o)
bpy.data.objects.remove(post)
cat = bpy.data.materials.new('cats_eye'); cat.use_nodes = True; ctn = cat.node_tree; cb_ = ctn.nodes['Principled BSDF']
cb_.inputs['Base Color'].default_value = (0.9, 0.9, 0.85, 1); cb_.inputs['Roughness'].default_value = 0.05; cb_.inputs['Emission Color'].default_value = (1.0, 0.85, 0.6, 1); cb_.inputs['Emission Strength'].default_value = 0.6
bpy.ops.mesh.primitive_cube_add(size=1); stud = bpy.context.active_object; stud.scale = (0.1, 0.06, 0.02); stud.data.materials.append(cat)
sc_ = bpy.data.collections.new('stud_proto'); sc_.objects.link(stud)
for c_ in list(stud.users_collection):
    if c_ is not sc_: c_.objects.unlink(stud)
scatter_points_later = [('studs', sc_, [(x, y, z + 0.01, yaw, 1.0) for x, y, z, yaw in S.get('studs', [])])]
mark('geometry')

# scanned models, each imported once into a hidden collection and placed as instances
