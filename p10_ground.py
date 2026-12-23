# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: terrain and ground. Edit only this file for this part.
def terrain_material():
    mat = bpy.data.materials.new('terrain'); mat.use_nodes = True; nt = mat.node_tree; N = nt.nodes; L = nt.links
    bsdf = N['Principled BSDF']
    geo = N.new('ShaderNodeNewGeometry'); xyz = N.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Position'], xyz.inputs[0])
    pos = geo.outputs['Position']
    grass = scan_nodes(nt, 'aerial_grass_rock' if os.path.exists(os.path.join(ASSETS, 'tex', 'aerial_grass_rock_diff.jpg')) else 'coast_sand_rocks_02', pos, 0.2)
    gt = N.new('ShaderNodeMix'); gt.data_type = 'RGBA'; gt.blend_type = 'MULTIPLY'; gt.inputs[0].default_value = 1.0; L.new(grass['diff'], gt.inputs[6]); gt.inputs[7].default_value = (0.36, 0.7, 0.2, 1); grass['diff'] = gt.outputs[2]
    forest = scan_nodes(nt, 'forest_ground_04', pos, 0.3)
    if DAY:
        # The hill above the road in plain daylight: this scan is orange leaf litter, and a whole slope of it reads as a desert
        # dune behind a jungle. Brown earth with the green of ground cover in it, darker, so the trees stand on shade.
        fd_ = N.new('ShaderNodeHueSaturation'); fd_.inputs['Saturation'].default_value = 0.4; fd_.inputs['Value'].default_value = 0.55; L.new(forest['diff'], fd_.inputs['Color'])
        fg_ = N.new('ShaderNodeMix'); fg_.data_type = 'RGBA'; fg_.blend_type = 'MULTIPLY'; fg_.inputs[0].default_value = 1.0; L.new(fd_.outputs['Color'], fg_.inputs[6]); fg_.inputs[7].default_value = (0.78, 0.95, 0.6, 1); forest['diff'] = fg_.outputs[2]
    sand = scan_nodes(nt, 'damp_beach_sand', pos, 0.3)
    rock = scan_nodes(nt, 'coast_land_rocks_01', pos, 0.12)
    noise = N.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 0.02; L.new(pos, noise.inputs['Vector'])
    # height bands: wet sand at the waterline, grass and scrub above, forest floor on the hill
    sandF = N.new('ShaderNodeMapRange'); sandF.inputs[1].default_value = 6.0; sandF.inputs[2].default_value = 3.0; L.new(xyz.outputs['Z'], sandF.inputs[0])
    hillF = N.new('ShaderNodeMapRange'); hillF.inputs[1].default_value = 30.0; hillF.inputs[2].default_value = 55.0; L.new(xyz.outputs['Z'], hillF.inputs[0])
    slope = N.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Normal'], slope.inputs[0])
    rockF = N.new('ShaderNodeMapRange'); rockF.inputs[1].default_value = 0.8; rockF.inputs[2].default_value = 0.6; L.new(slope.outputs['Z'], rockF.inputs[0])
    c = mix(nt, noise.outputs['Fac'], grass['diff'], forest['diff']); c = mix(nt, hillF.outputs[0], c, mix(nt, noise.outputs['Fac'], forest['diff'], grass['diff']))
    c = mix(nt, rockF.outputs[0], c, rock['diff'])
    r = None
    if DAY:
        # The ground beside the road, seen from a car's height: soil, leaf litter and stones at their real size (the wide scans
        # above repeat every five metres and read as a blur this close). 'road_d' is each corner's distance from the road.
        at = N.new('ShaderNodeAttribute'); at.attribute_name = 'road_d'
        nearF = N.new('ShaderNodeMapRange'); nearF.inputs[1].default_value = 16.0; nearF.inputs[2].default_value = 7.0; L.new(at.outputs['Fac'], nearF.inputs[0])
        soil = scan_nodes(nt, 'forest_ground_04', pos, 0.55); grav = scan_nodes(nt, 'gravel_road', pos, 0.7)
        gn = N.new('ShaderNodeTexNoise'); gn.inputs['Scale'].default_value = 0.35; gn.inputs['Detail'].default_value = 5; L.new(pos, gn.inputs['Vector'])
        gF = N.new('ShaderNodeMapRange'); gF.inputs[1].default_value = 0.52; gF.inputs[2].default_value = 0.62; L.new(gn.outputs['Fac'], gF.inputs[0])
        edgeF = N.new('ShaderNodeMapRange'); edgeF.inputs[1].default_value = 7.0; edgeF.inputs[2].default_value = 5.2; L.new(at.outputs['Fac'], edgeF.inputs[0])       # gravel thrown off the shoulder, thick at the rail
        gm = N.new('ShaderNodeMath'); gm.operation = 'MAXIMUM'; L.new(gF.outputs[0], gm.inputs[0]); L.new(edgeF.outputs[0], gm.inputs[1])
        sd_ = N.new('ShaderNodeHueSaturation'); sd_.inputs['Saturation'].default_value = 0.42; sd_.inputs['Value'].default_value = 0.5; L.new(soil['diff'], sd_.inputs['Color']); soil['diff'] = sd_.outputs['Color']      # damp dark earth under plants, not orange clay
        gd_ = N.new('ShaderNodeHueSaturation'); gd_.inputs['Saturation'].default_value = 0.5; gd_.inputs['Value'].default_value = 0.72; L.new(grav['diff'], gd_.inputs['Color']); grav['diff'] = gd_.outputs['Color']      # roadside gravel: grey-brown stone, not orange
        ncol = mix(nt, gm.outputs[0], soil['diff'], grav['diff']); nnor = mix(nt, gm.outputs[0], soil['normal'], grav['normal'], 'VECTOR'); nrou = mix(nt, gm.outputs[0], soil['rough'], grav['rough'], 'FLOAT')
        # (the game's picture of the ground holds 3 cm a texel: stones and litter average out to one flat colour there. Patches a
        #  hand to a stride wide survive it: damp and dry earth, drifts of litter, so the ground is not one colour from rail to hill)
        pv1 = N.new('ShaderNodeTexNoise'); pv1.inputs['Scale'].default_value = 0.9; pv1.inputs['Detail'].default_value = 4; L.new(pos, pv1.inputs['Vector'])
        pv2 = N.new('ShaderNodeTexNoise'); pv2.inputs['Scale'].default_value = 6.0; pv2.inputs['Detail'].default_value = 3; L.new(pos, pv2.inputs['Vector'])
        pm1 = N.new('ShaderNodeMapRange'); pm1.inputs[1].default_value = 0.3; pm1.inputs[2].default_value = 0.7; pm1.inputs[3].default_value = 0.62; pm1.inputs[4].default_value = 1.18; L.new(pv1.outputs['Fac'], pm1.inputs[0])
        pm2 = N.new('ShaderNodeMapRange'); pm2.inputs[1].default_value = 0.3; pm2.inputs[2].default_value = 0.7; pm2.inputs[3].default_value = 0.8; pm2.inputs[4].default_value = 1.15; L.new(pv2.outputs['Fac'], pm2.inputs[0])
        pmm = N.new('ShaderNodeMath'); pmm.operation = 'MULTIPLY'; L.new(pm1.outputs[0], pmm.inputs[0]); L.new(pm2.outputs[0], pmm.inputs[1])
        pvm = N.new('ShaderNodeVectorMath'); pvm.operation = 'SCALE'; L.new(ncol, pvm.inputs[0]); L.new(pmm.outputs[0], pvm.inputs['Scale']); ncol = pvm.outputs[0]
        # (dry earth and grit are matt: with the scans' own smoothness the ground behind the rail mirrored the sky at a glancing
        #  angle and lay there as a white sheet)
        rmx = N.new('ShaderNodeMath'); rmx.operation = 'MAXIMUM'; rmx.inputs[1].default_value = 0.88; L.new(nrou, rmx.inputs[0]); nrou = rmx.outputs[0]
        c = mix(nt, nearF.outputs[0], c, ncol); near_n = (nearF.outputs[0], nnor, nrou)
    c = mix(nt, sandF.outputs[0], c, sand['diff'])
    if DAY:
        # the waterline: sand dark where the sea has just been, a broken line of foam where it is now
        wetF = N.new('ShaderNodeMapRange'); wetF.inputs[1].default_value = 1.1; wetF.inputs[2].default_value = 0.25; L.new(xyz.outputs['Z'], wetF.inputs[0])
        wm_ = N.new('ShaderNodeMix'); wm_.data_type = 'RGBA'; wm_.blend_type = 'MULTIPLY'; L.new(wetF.outputs[0], wm_.inputs[0]); L.new(c, wm_.inputs[6]); wm_.inputs[7].default_value = (0.45, 0.42, 0.38, 1); c = wm_.outputs[2]
        fn = N.new('ShaderNodeTexNoise'); fn.inputs['Scale'].default_value = 1.3; fn.inputs['Detail'].default_value = 6; L.new(pos, fn.inputs['Vector'])
        # (a thin line: on a flat beach a band half a metre of height wide lay over the sand as a white sheet)
        fz = N.new('ShaderNodeMath'); fz.operation = 'MULTIPLY_ADD'; fz.inputs[1].default_value = 0.16; L.new(fn.outputs['Fac'], fz.inputs[0]); L.new(xyz.outputs['Z'], fz.inputs[2])       # z + noise * 0.16
        f1 = N.new('ShaderNodeMapRange'); f1.inputs[1].default_value = 0.17; f1.inputs[2].default_value = 0.1; L.new(fz.outputs[0], f1.inputs[0])
        fw = N.new('ShaderNodeRGB'); fw.outputs[0].default_value = (0.85, 0.88, 0.88, 1); c = mix(nt, f1.outputs[0], c, fw.outputs[0])
    r = mix(nt, rockF.outputs[0], grass['rough'], rock['rough'], 'FLOAT'); n = mix(nt, rockF.outputs[0], grass['normal'], rock['normal'], 'VECTOR')
    if DAY: r = mix(nt, near_n[0], r, near_n[2], 'FLOAT'); n = mix(nt, near_n[0], n, near_n[1], 'VECTOR')
    r = mix(nt, sandF.outputs[0], r, sand['rough'], 'FLOAT'); n = mix(nt, sandF.outputs[0], n, sand['normal'], 'VECTOR')
    L.new(c, bsdf.inputs['Base Color']); L.new(r, bsdf.inputs['Roughness']); L.new(n, bsdf.inputs['Normal'])
    return mat


# ---------------------------------------------------------------- geometry
def import_obj(name):
    bpy.ops.wm.obj_import(filepath=os.path.join(SEC, name + '.obj'), forward_axis='Y', up_axis='Z')
    return bpy.context.selected_objects[0]

terrain = import_obj('terrain'); terrain.data.materials.append(terrain_material())
# each corner of the ground knows how far it is from the road (the material lays soil and gravel by it)
try:
    import numpy as _np
    _v = _np.empty(len(terrain.data.vertices) * 3, _np.float32); terrain.data.vertices.foreach_get('co', _v); _v = _v.reshape(-1, 3)
    _mw = _np.array(terrain.matrix_world, _np.float32); _w = _v @ _mw[:3, :3].T + _mw[:3, 3]
    _rt = _np.array([p[:2] for p in S['route']], _np.float32); _d = _np.full(len(_w), 1e9, _np.float32)
    for _k in range(len(_rt) - 1):
        _a = _rt[_k]; _b = _rt[_k + 1]; _ab = _b - _a; _t = _np.clip(((_w[:, :2] - _a) @ _ab) / max(float(_ab @ _ab), 1e-6), 0, 1)
        _d = _np.minimum(_d, _np.linalg.norm(_w[:, :2] - (_a + _t[:, None] * _ab), axis=1))
    _at = terrain.data.attributes.new('road_d', 'FLOAT', 'POINT'); _at.data.foreach_set('value', (_d + 1.2).astype(_np.float32))      # (the route runs 1.2 m right of the middle: near enough)
    print('GROUND road_d', float(_d.min()), float(_d.max()), flush=True)
except Exception:
    import traceback; traceback.print_exc()
for p in terrain.data.polygons: p.use_smooth = True

