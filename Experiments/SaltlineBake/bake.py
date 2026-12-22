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
HERO = os.environ.get('HERO') == '1'   # one full-quality frame of the finished look, no lightmap
if HERO: SAMPLES = 320
LOOK = os.environ.get('LOOK') == '1'   # a quick frame of the look from the chase camera, at the phone's shape (the scene is judged here before anything is exported)
os.makedirs(OUT, exist_ok=True)
T = {}; t0 = time.time()
def mark(k):
    global t0
    T[k] = round(time.time() - t0, 1); t0 = time.time(); print('STEP', k, T[k], flush=True)

S = json.load(open(os.path.join(SEC, 'section.json')))
DAY = S['sun']['elev'] > 20          # daylight (a mid-day sky photograph) or the older sunset
AREA_RUN = os.environ.get('AREA') == '1'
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
scn.view_settings.exposure = -0.1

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


# ---------------------------------------------------------------- the scene is built by the parts, in file-name order; each part owns one element
PARTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'parts')
for _pf in sorted(f for f in os.listdir(PARTS) if f.endswith('.py')):
    print('PART', _pf, flush=True)
    exec(compile(open(os.path.join(PARTS, _pf)).read(), _pf, 'exec'), globals())
    mark(_pf[:-3])


# ---------------------------------------------------------------- 1. preview from the driver's view
cam = bpy.data.cameras.new('cam'); cam.lens = 24; cam.clip_start = 0.05; cam.clip_end = 80000.0;   # far clip was 1 km: it cut off the sun, clouds, mountains, town and open sea
co = bpy.data.objects.new('cam', cam); scn.collection.objects.link(co); scn.camera = co
co.location = Vector(S['cam']['pos']); co.rotation_euler = (Vector(S['cam']['look']) - co.location).to_track_quat('-Z', 'Y').to_euler()
if LOOK and float(os.environ.get('LOOK_TURN', '0') or 0) != 0:
    # the player can swing the camera all the way round the car: frames to the side and behind show what the chase view hides
    from mathutils import Matrix as _Mx
    _d = Vector(S['cam']['look']) - co.location; _d.z = -0.04 * _d.length; _d = _Mx.Rotation(math.radians(float(os.environ['LOOK_TURN'])), 3, 'Z') @ _d
    co.rotation_euler = _d.to_track_quat('-Z', 'Y').to_euler()
if LOOK and float(os.environ.get('LOOK_ORBIT', '0') or 0) != 0:
    # the camera carried round the car (degrees, anticlockwise seen from above; 180 is from the front), looking at the car:
    # how the car itself looks from its side and its nose, which the chase view never shows. LOOK_DIST scales the distance.
    from mathutils import Matrix as _Mx2
    _t = Vector(S['car']['pos']) + Vector((0, 0, 0.55)); _o = co.location - _t
    _o = _Mx2.Rotation(math.radians(float(os.environ['LOOK_ORBIT'])), 3, 'Z') @ _o; _k = float(os.environ.get('LOOK_DIST', '1') or 1)
    co.location = _t + Vector((_o.x * _k, _o.y * _k, max(_o.z * (0.5 + 0.5 * _k), 0.5))); co.rotation_euler = (_t - co.location).to_track_quat('-Z', 'Y').to_euler()
scn.render.resolution_x, scn.render.resolution_y = (1920, 1080) if HERO else (1280, 720)
if LOOK: scn.render.resolution_x, scn.render.resolution_y = int(os.environ.get('LOOK_W', '1434')), int(os.environ.get('LOOK_H', '660'))
scn.render.image_settings.file_format = 'JPEG'; scn.render.image_settings.quality = 92
scn.render.filepath = os.path.join(OUT, 'preview.jpg')
bpy.ops.render.render(write_still=True)
mark('preview_render')

if HERO or LOOK:
    T['hero'] = True; json.dump(T, open(os.path.join(OUT, 'timing.json'), 'w'), indent=1); print('DONE hero', flush=True); sys.exit(0)
# ---------------------------------------------------------------- 2. bake the light into lightmaps (terrain and road)
scn.cycles.samples = max(32, SAMPLES // 2)
scn.render.bake.use_pass_direct = True; scn.render.bake.use_pass_indirect = True; scn.render.bake.use_pass_color = False
scn.render.bake.margin = 4
# the ground is baked with the road taken away, so the light under the road is the light on the road
# (rails, palms and the car's surroundings still cast their shadows there); the game uses it for both
road.hide_render = True
for o in car_objs: o.hide_render = True
im = bpy.data.images.new('lm_terrain', LMPX, LMPX, float_buffer=True)
for mat in terrain.data.materials:
    n = mat.node_tree.nodes.new('ShaderNodeTexImage'); n.image = im; mat.node_tree.nodes.active = n
bpy.ops.object.select_all(action='DESELECT'); terrain.select_set(True); bpy.context.view_layer.objects.active = terrain
bpy.ops.object.bake(type='DIFFUSE')
road.hide_render = False
im.filepath_raw = os.path.join(OUT, 'lightmap_terrain.exr'); im.file_format = 'OPEN_EXR'; im.save()
# for the game: 1024 px Radiance HDR (three.js reads it with RGBELoader) and a PNG preview
gm = im.copy(); gm.scale(1024, 1024)
gm.filepath_raw = os.path.join(OUT, 'lightmap_game.hdr'); gm.file_format = 'HDR'; gm.save()
pv = im.copy(); pv.scale(1024, 1024); pv.filepath_raw = os.path.join(OUT, 'lightmap_terrain_preview.png'); pv.file_format = 'PNG'; pv.save()
json.dump({'box': S['box'], 'section': [S['S0'], S['S1']], 'uv': 'u=(x-x0)/(x1-x0), v=(y-y0)/(y1-y0), map metres'}, open(os.path.join(OUT, 'lightmap_game.json'), 'w'))
mark('bake_terrain')

T['samples'] = SAMPLES; T['lightmap_px'] = LMPX; T['section'] = [S['S0'], S['S1']]; T['scatter'] = len(S['items'])
json.dump(T, open(os.path.join(OUT, 'timing.json'), 'w'), indent=1)
print('DONE', json.dumps(T), flush=True)
