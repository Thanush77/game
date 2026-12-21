# SALTLINE bake, step 3 (runs inside Blender, CPU only):
#   blender -b --python bake.py -- SECTION_DIR ASSETS_DIR OUT_DIR [samples] [lightmap_px]
# Builds the stretch in Blender from the exported geometry and the Poly Haven scans, then
#   1. path-traces a preview from the driver's view (how close we are to the target picture),
#   2. bakes the sunset light (direct + bounced, shadows included) into lightmaps for the terrain and the road,
#      which the phone shows without computing any light itself.
# Times every step into timing.json, so the full 3 km can be sized to the free build minutes.
import bpy, sys, os, json, math, time
from mathutils import Vector, Euler

argv = sys.argv[sys.argv.index('--') + 1:]
SEC, ASSETS, OUT = argv[0], argv[1], argv[2]
SAMPLES = int(argv[3]) if len(argv) > 3 else 128
LMPX = int(argv[4]) if len(argv) > 4 else 2048
os.makedirs(OUT, exist_ok=True)
T = {}; t0 = time.time()
def mark(k):
    global t0
    T[k] = round(time.time() - t0, 1); t0 = time.time(); print('STEP', k, T[k], flush=True)

S = json.load(open(os.path.join(SEC, 'section.json')))
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
scn.render.engine = 'CYCLES'
scn.cycles.device = 'CPU'
scn.cycles.samples = SAMPLES
scn.cycles.use_denoising = True
scn.cycles.denoiser = 'OPENIMAGEDENOISE'
scn.cycles.max_bounces = 6
scn.view_settings.view_transform = 'AgX'
scn.view_settings.look = 'AgX - Punchy'

# ---------------------------------------------------------------- materials from the scans
def img(path, colour):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
    return im

def scan_nodes(nt, name, vec, scale=1.0):
    """diffuse, roughness and normal of one Poly Haven texture set, sampled at vec*scale"""
    N = nt.nodes; L = nt.links
    m = N.new('ShaderNodeMapping'); m.inputs['Scale'].default_value = (scale, scale, scale); L.new(vec, m.inputs['Vector'])
    out = {}
    for k, colour in (('diff', True), ('rough', False), ('nor', False)):
        t = N.new('ShaderNodeTexImage'); t.image = img(os.path.join(ASSETS, 'tex', f'{name}_{k}.jpg'), colour)
        L.new(m.outputs['Vector'], t.inputs['Vector']); out[k] = t.outputs['Color']
    nm = N.new('ShaderNodeNormalMap'); L.new(out['nor'], nm.inputs['Color']); out['normal'] = nm.outputs['Normal']
    return out

def mix(nt, fac, a, b, kind='RGBA'):
    n = nt.nodes.new('ShaderNodeMix'); n.data_type = kind
    if kind == 'RGBA':
        nt.links.new(fac, n.inputs[0]); nt.links.new(a, n.inputs[6]); nt.links.new(b, n.inputs[7]); return n.outputs[2]
    nt.links.new(fac, n.inputs[0]); nt.links.new(a, n.inputs[4]); nt.links.new(b, n.inputs[5]); return n.outputs[1]

def terrain_material():
    mat = bpy.data.materials.new('terrain'); mat.use_nodes = True; nt = mat.node_tree; N = nt.nodes; L = nt.links
    bsdf = N['Principled BSDF']
    geo = N.new('ShaderNodeNewGeometry'); xyz = N.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Position'], xyz.inputs[0])
    pos = geo.outputs['Position']
    grass = scan_nodes(nt, 'coast_sand_rocks_02', pos, 0.25)
    forest = scan_nodes(nt, 'forest_ground_04', pos, 0.3)
    sand = scan_nodes(nt, 'damp_beach_sand', pos, 0.3)
    rock = scan_nodes(nt, 'coast_land_rocks_01', pos, 0.12)
    noise = N.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 0.02; L.new(pos, noise.inputs['Vector'])
    # height bands: wet sand at the waterline, grass and scrub above, forest floor on the hill
    sandF = N.new('ShaderNodeMapRange'); sandF.inputs[1].default_value = 6.0; sandF.inputs[2].default_value = 3.0; L.new(xyz.outputs['Z'], sandF.inputs[0])
    hillF = N.new('ShaderNodeMapRange'); hillF.inputs[1].default_value = 30.0; hillF.inputs[2].default_value = 55.0; L.new(xyz.outputs['Z'], hillF.inputs[0])
    slope = N.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Normal'], slope.inputs[0])
    rockF = N.new('ShaderNodeMapRange'); rockF.inputs[1].default_value = 0.8; rockF.inputs[2].default_value = 0.6; L.new(slope.outputs['Z'], rockF.inputs[0])
    c = mix(nt, noise.outputs['Fac'], grass['diff'], forest['diff']); c = mix(nt, hillF.outputs[0], c, forest['diff'])
    c = mix(nt, rockF.outputs[0], c, rock['diff']); c = mix(nt, sandF.outputs[0], c, sand['diff'])
    r = mix(nt, rockF.outputs[0], grass['rough'], rock['rough']); r = mix(nt, sandF.outputs[0], r, sand['rough'])
    n = mix(nt, rockF.outputs[0], grass['normal'], rock['normal'], 'VECTOR'); n = mix(nt, sandF.outputs[0], n, sand['normal'], 'VECTOR')
    L.new(c, bsdf.inputs['Base Color']); L.new(r, bsdf.inputs['Roughness']); L.new(n, bsdf.inputs['Normal'])
    return mat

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
    col = mix(nt, line.outputs[0], wet.outputs[2], paint.outputs[0]); col = mix(nt, sh.outputs[0], col, g['diff'])
    # puddles from large-scale noise: near-zero roughness, flat normal
    pn = N.new('ShaderNodeTexNoise'); pn.inputs['Scale'].default_value = 0.35; pn.inputs['Detail'].default_value = 6
    L.new(uv, pn.inputs['Vector'])
    pud = N.new('ShaderNodeMapRange'); pud.inputs[1].default_value = 0.52; pud.inputs[2].default_value = 0.6; L.new(pn.outputs['Fac'], pud.inputs[0])
    rr = N.new('ShaderNodeMath'); rr.operation = 'MULTIPLY'; rr.inputs[1].default_value = 0.35; L.new(a['rough'], rr.inputs[0])
    rough = mix(nt, pud.outputs[0], rr.outputs[0], N.new('ShaderNodeValue').outputs[0], 'FLOAT')
    rough = mix(nt, sh.outputs[0], rough, g['rough'], 'FLOAT')
    flat = N.new('ShaderNodeNewGeometry').outputs['Normal']
    nrm = mix(nt, pud.outputs[0], a['normal'], flat, 'VECTOR')
    L.new(col, bsdf.inputs['Base Color']); L.new(rough, bsdf.inputs['Roughness']); L.new(nrm, bsdf.inputs['Normal'])
    bsdf.inputs['Coat Weight'].default_value = 0.6; bsdf.inputs['Coat Roughness'].default_value = 0.04
    return mat

def metal(name, rgb, rough):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Metallic'].default_value = 1.0; b.inputs['Roughness'].default_value = rough
    return m

def water():
    m = bpy.data.materials.new('sea'); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.01, 0.03, 0.04, 1); b.inputs['Roughness'].default_value = 0.05; b.inputs['IOR'].default_value = 1.33
    w = N.new('ShaderNodeTexWave'); w.inputs['Scale'].default_value = 0.6; w.inputs['Distortion'].default_value = 6; w.inputs['Detail'].default_value = 8
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.08; L.new(w.outputs['Fac'], bump.inputs['Height']); L.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m

# ---------------------------------------------------------------- geometry
def import_obj(name):
    bpy.ops.wm.obj_import(filepath=os.path.join(SEC, name + '.obj'), forward_axis='Y', up_axis='Z')
    return bpy.context.selected_objects[0]

terrain = import_obj('terrain'); terrain.data.materials.append(terrain_material())
road = import_obj('road'); road.data.materials.append(road_material())
rail = import_obj('rail'); rail.data.materials.append(metal('rail', (0.75, 0.77, 0.78), 0.3))
for o in (terrain, road, rail):
    for p in o.data.polygons:
        p.use_smooth = True
bpy.ops.mesh.primitive_plane_add(size=20000, location=(0, 0, 0.0)); sea = bpy.context.active_object; sea.data.materials.append(water())
post_mat = metal('post', (0.42, 0.43, 0.45), 0.5)
bpy.ops.mesh.primitive_cube_add(size=1); post = bpy.context.active_object; post.scale = (0.07, 0.05, 0.45); post.data.materials.append(post_mat)
for x, y, z, yaw in S['posts']:
    o = post.copy(); o.location = (x, y, z + 0.45); o.rotation_euler = (0, 0, yaw); scn.collection.objects.link(o)
bpy.data.objects.remove(post)
mark('geometry')

# scanned models, each imported once into a hidden collection and placed as instances
lib = bpy.data.collections.new('lib'); scn.collection.children.link(lib); lib.hide_render = True; lib.hide_viewport = True
protos = {}
for m in sorted({it['m'] for it in S['items']}):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, 'models', m, m + '.gltf'))
    new = [o for o in bpy.data.objects if o not in before]
    c = bpy.data.collections.new('p_' + m)
    for o in new:
        for uc in o.users_collection:
            uc.objects.unlink(o)
        c.objects.link(o)
    lib.children.link(c); protos[m] = c
inst = bpy.data.collections.new('scatter'); scn.collection.children.link(inst)
for it in S['items']:
    e = bpy.data.objects.new('i', None); e.instance_type = 'COLLECTION'; e.instance_collection = protos[it['m']]
    e.location = (it['x'], it['y'], it['z']); e.rotation_euler = (0, 0, it['r']); e.scale = (it['s'],) * 3
    inst.objects.link(e)
mark('scatter')

# ---------------------------------------------------------------- sky and sun
world = bpy.data.worlds.new('sky'); scn.world = world; world.use_nodes = True; wn = world.node_tree; N = wn.nodes; L = wn.links
env = N.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(os.path.join(ASSETS, 'sky.hdr'))
# find the sun in the photo and turn the photo so its sun sits where the game's sun is
px = env.image.pixels; W, H = env.image.size; best, bu, bv = -1, 0, 0
step = 4
arr = list(px[:])  # RGBA floats
for y in range(H // 2 - 2, H - 1, step):
    row = y * W * 4
    for x in range(0, W, step):
        i = row + x * 4; l = arr[i] + arr[i + 1] + arr[i + 2]
        if l > best:
            best, bu, bv = l, x, y
del arr
el, az = math.radians(S['sun']['elev']), math.radians(S['sun']['azim'])
sun_dir = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
u = (bu + 0.5) / W
photo_ang = (u - 0.5) * 2 * math.pi                        # Blender equirect: u = atan2(d.y, -d.x)/2pi + 0.5
want_ang = math.atan2(sun_dir.y, -sun_dir.x)
mp = N.new('ShaderNodeMapping'); tc = N.new('ShaderNodeTexCoord'); L.new(tc.outputs['Generated'], mp.inputs['Vector'])
mp.inputs['Rotation'].default_value = (0, 0, photo_ang - want_ang)
L.new(mp.outputs['Vector'], env.inputs['Vector'])
bg = N['Background']; L.new(env.outputs['Color'], bg.inputs['Color']); bg.inputs['Strength'].default_value = 1.0
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 4.5; sun.angle = math.radians(0.6); sun.color = (1.0, 0.62, 0.36)
so = bpy.data.objects.new('sun', sun); scn.collection.objects.link(so)
so.rotation_euler = (-sun_dir).to_track_quat('-Z', 'Y').to_euler()
T['sun_px'] = [bu, bv, W, H]
mark('sky')

# ---------------------------------------------------------------- 1. preview from the driver's view
cam = bpy.data.cameras.new('cam'); cam.lens = 22; co = bpy.data.objects.new('cam', cam); scn.collection.objects.link(co); scn.camera = co
co.location = Vector(S['cam']['pos']); co.rotation_euler = (Vector(S['cam']['look']) - co.location).to_track_quat('-Z', 'Y').to_euler()
scn.render.resolution_x, scn.render.resolution_y = 1280, 720
scn.render.image_settings.file_format = 'JPEG'; scn.render.image_settings.quality = 92
scn.render.filepath = os.path.join(OUT, 'preview.jpg')
bpy.ops.render.render(write_still=True)
mark('preview_render')

# ---------------------------------------------------------------- 2. bake the light into lightmaps (terrain and road)
scn.cycles.samples = max(32, SAMPLES // 2)
scn.render.bake.use_pass_direct = True; scn.render.bake.use_pass_indirect = True; scn.render.bake.use_pass_color = False
scn.render.bake.margin = 4
for obj, px_w, px_h in ((terrain, LMPX, LMPX), (road, max(256, LMPX // 8), LMPX)):
    im = bpy.data.images.new('lm_' + obj.name, px_w, px_h, float_buffer=True)
    for mat in obj.data.materials:
        n = mat.node_tree.nodes.new('ShaderNodeTexImage'); n.image = im; mat.node_tree.nodes.active = n
    bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type='DIFFUSE')
    im.filepath_raw = os.path.join(OUT, f'lightmap_{obj.name}.exr'); im.file_format = 'OPEN_EXR'; im.save()
    # small preview for checking
    pv = im.copy(); pv.scale(min(px_w, 1024), min(px_h, 1024) if px_h <= px_w else 1024)
    pv.filepath_raw = os.path.join(OUT, f'lightmap_{obj.name}_preview.png'); pv.file_format = 'PNG'; pv.save()
    mark('bake_' + obj.name)

T['samples'] = SAMPLES; T['lightmap_px'] = LMPX; T['section'] = [S['S0'], S['S1']]; T['scatter'] = len(S['items'])
json.dump(T, open(os.path.join(OUT, 'timing.json'), 'w'), indent=1)
print('DONE', json.dumps(T), flush=True)
