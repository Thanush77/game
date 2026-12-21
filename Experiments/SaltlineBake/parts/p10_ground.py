# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: terrain and ground. Edit only this file for this part.
def terrain_material():
    mat = bpy.data.materials.new('terrain'); mat.use_nodes = True; nt = mat.node_tree; N = nt.nodes; L = nt.links
    bsdf = N['Principled BSDF']
    geo = N.new('ShaderNodeNewGeometry'); xyz = N.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Position'], xyz.inputs[0])
    pos = geo.outputs['Position']
    grass = scan_nodes(nt, 'aerial_grass_rock' if os.path.exists(os.path.join(ASSETS, 'tex', 'aerial_grass_rock_diff.jpg')) else 'coast_sand_rocks_02', pos, 0.2)
    gt = N.new('ShaderNodeMix'); gt.data_type = 'RGBA'; gt.blend_type = 'MULTIPLY'; gt.inputs[0].default_value = 1.0; L.new(grass['diff'], gt.inputs[6]); gt.inputs[7].default_value = (0.55, 0.92, 0.36, 1); grass['diff'] = gt.outputs[2]
    forest = scan_nodes(nt, 'forest_ground_04', pos, 0.3)
    sand = scan_nodes(nt, 'damp_beach_sand', pos, 0.3)
    rock = scan_nodes(nt, 'coast_land_rocks_01', pos, 0.12)
    noise = N.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 0.02; L.new(pos, noise.inputs['Vector'])
    # height bands: wet sand at the waterline, grass and scrub above, forest floor on the hill
    sandF = N.new('ShaderNodeMapRange'); sandF.inputs[1].default_value = 6.0; sandF.inputs[2].default_value = 3.0; L.new(xyz.outputs['Z'], sandF.inputs[0])
    hillF = N.new('ShaderNodeMapRange'); hillF.inputs[1].default_value = 30.0; hillF.inputs[2].default_value = 55.0; L.new(xyz.outputs['Z'], hillF.inputs[0])
    slope = N.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Normal'], slope.inputs[0])
    rockF = N.new('ShaderNodeMapRange'); rockF.inputs[1].default_value = 0.8; rockF.inputs[2].default_value = 0.6; L.new(slope.outputs['Z'], rockF.inputs[0])
    c = mix(nt, noise.outputs['Fac'], grass['diff'], forest['diff']); c = mix(nt, hillF.outputs[0], c, mix(nt, noise.outputs['Fac'], forest['diff'], grass['diff']))
    c = mix(nt, rockF.outputs[0], c, rock['diff']); c = mix(nt, sandF.outputs[0], c, sand['diff'])
    r = mix(nt, rockF.outputs[0], grass['rough'], rock['rough']); r = mix(nt, sandF.outputs[0], r, sand['rough'])
    n = mix(nt, rockF.outputs[0], grass['normal'], rock['normal'], 'VECTOR'); n = mix(nt, sandF.outputs[0], n, sand['normal'], 'VECTOR')
    L.new(c, bsdf.inputs['Base Color']); L.new(r, bsdf.inputs['Roughness']); L.new(n, bsdf.inputs['Normal'])
    return mat


# ---------------------------------------------------------------- geometry
def import_obj(name):
    bpy.ops.wm.obj_import(filepath=os.path.join(SEC, name + '.obj'), forward_axis='Y', up_axis='Z')
    return bpy.context.selected_objects[0]

terrain = import_obj('terrain'); terrain.data.materials.append(terrain_material())
for p in terrain.data.polygons: p.use_smooth = True

