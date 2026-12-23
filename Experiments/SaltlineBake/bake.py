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
# ---------------------------------------------------------------- a capture for the baked far view (23 December)
# The phone cannot path-trace; the cloud can. A capture is the scene path-traced from a point on the road as a band right round
# (or as one ordinary view, to check against), with the place in the world of everything each pixel shows. From such captures
# the phone can show the path-traced picture itself, moved correctly as the car moves, instead of redrawing a simpler scene.
CAPTURE = os.environ.get('CAPTURE', '') if LOOK else ''
if CAPTURE in ('pano', 'persp'):
    _fw = Vector(S['cam']['look']) - Vector(S['cam']['pos']); _fw.z = 0; _fw.normalize()
    _off = float(os.environ.get('CAPTURE_OFF', '0') or 0); _sd = float(os.environ.get('CAPTURE_SIDE', '0') or 0)
    co.location = Vector(S['car']['pos']) + Vector((0, 0, float(os.environ.get('CAPTURE_UP', '1.5')))) + _fw * _off + Vector((-_fw.y, _fw.x, 0)) * _sd
    for _o in car_objs: _o.hide_render = True
    if CAPTURE == 'pano':
        cam.type = 'PANO'
        try: cam.panorama_type = 'EQUIRECTANGULAR'; _pc = cam
        except Exception: cam.cycles.panorama_type = 'EQUIRECTANGULAR'; _pc = cam.cycles
        _pc.latitude_min = math.radians(float(os.environ.get('CAPTURE_LAT0', '-30'))); _pc.latitude_max = math.radians(float(os.environ.get('CAPTURE_LAT1', '60')))
        co.rotation_euler = (math.pi / 2, 0, 0)
    else:
        co.rotation_euler = _fw.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.view_layer.use_pass_position = True
    try:
        _fo = ct.nodes.new('CompositorNodeOutputFile'); _fo.base_path = OUT; _fo.format.file_format = 'OPEN_EXR'; _fo.format.color_depth = '32'; _fo.file_slots[0].path = 'capturepos_'
        bpy.context.view_layer.update(); _rl2 = ct.nodes.new('CompositorNodeRLayers')          # (made after the pass was switched on, so it has the socket)
        ct.links.new(_rl2.outputs['Position'], _fo.inputs[0]); gl.mix = -1.0          # (no glow spread over the picture: every pixel is its own place)
    except Exception:
        import traceback; traceback.print_exc()
# ---------------------------------------------------------------- speed, as a camera records it (LOOK_SPEED in metres a second; 0: a parked car)
# A photograph taken from a car following another at speed: the car ahead is sharp (it moves with the camera), the road, the rails
# and the verge streak past, most at the edges of the picture, and the wheels are a blur of spokes. A frame without it shows a car
# standing still on a road however fast it is meant to be going.
try:
    _spd = float(os.environ.get('LOOK_SPEED', '0') or 0)
    if LOOK and _spd > 0 and not CAPTURE and S.get('car'):
        _fw2 = Vector((math.cos(S['car']['yaw']), math.sin(S['car']['yaw']), 0.0)); _fps = 24.0; scn.render.fps = 24; scn.frame_set(1)
        def _lin(o, path, a_, b_):
            for f_, v_ in ((0, a_), (2, b_)): setattr(o, path, v_); o.keyframe_insert(path, frame=f_)
            for fc in o.animation_data.action.fcurves:
                fc.extrapolation = 'LINEAR'
                for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
        _mv = [co] + ([rig] if 'rig' in globals() else [])
        for _o in _mv:
            _p = _o.location.copy(); _lin(_o, 'location', _p - _fw2 * (_spd / _fps), _p + _fw2 * (_spd / _fps))
        # the wheels turn: each about its own axle (the narrowest way through its own shape), by the road it covers
        import re as _re
        for _o in list(car_objs):
            if not _re.match(r'^Wheel(Front|Rear)[LR](\.\d+)?$', _o.name) or _o.type not in ('MESH', 'EMPTY'): continue
            _dim = list(_o.dimensions) if _o.type == 'MESH' else [0, 1, 1]; _ax = _dim.index(min(_dim)); _rad = max(_dim) * 0.5 * 0.946 or 0.33
            _ang = (_spd / _fps) / max(_rad, 0.2); _o.rotation_mode = 'XYZ'; _e = _o.rotation_euler.copy(); _a0 = _e.copy(); _a1 = _e.copy(); _a0[_ax] -= _ang; _a1[_ax] += _ang
            _lin(_o, 'rotation_euler', _a0, _a1)
            for _c in _o.children:                      # the brake calipers stay where they are
                if 'BrakePad' in _c.name:
                    _c.rotation_mode = 'XYZ'; _ce = _c.rotation_euler.copy(); _c0 = _ce.copy(); _c1 = _ce.copy(); _c0[_ax] += _ang; _c1[_ax] -= _ang; _lin(_c, 'rotation_euler', _c0, _c1)
        scn.frame_set(1); scn.render.use_motion_blur = True; scn.render.motion_blur_shutter = float(os.environ.get('LOOK_SHUTTER', '0.5'))
        print('SPEED', _spd, 'm/s; moving', [o.name for o in _mv], flush=True)
except Exception:
    import traceback; traceback.print_exc()
scn.render.resolution_x, scn.render.resolution_y = (1920, 1080) if HERO else (1280, 720)
if LOOK: scn.render.resolution_x, scn.render.resolution_y = int(os.environ.get('LOOK_W', '1434')), int(os.environ.get('LOOK_H', '660'))
if CAPTURE == 'pano': scn.render.resolution_x, scn.render.resolution_y = int(os.environ.get('CAPTURE_W', '2048')), int(os.environ.get('CAPTURE_H', '512'))
scn.render.image_settings.file_format = 'JPEG'; scn.render.image_settings.quality = 92
scn.render.filepath = os.path.join(OUT, 'preview.jpg')
bpy.ops.render.render(write_still=True)
mark('preview_render')
if CAPTURE in ('pano', 'persp'):
    try:
        import glob as _gl, numpy as _np
        bpy.context.view_layer.update()
        _f = sorted(_gl.glob(os.path.join(OUT, 'capturepos_*.exr')))[-1]; _im = bpy.data.images.load(_f); _W, _H = _im.size
        _a = _np.empty(_W * _H * 4, _np.float32); _im.pixels.foreach_get(_a); _a = _a.reshape(_H, _W, 4)[::-1, :, :3]
        _c = _np.array(co.location, _np.float32); _seen = _np.abs(_a).sum(-1) > 1e-6
        _rel = _np.where(_seen[..., None], _a - _c, 0).astype(_np.float32)
        _d = _np.linalg.norm(_rel, axis=-1)
        _np.savez_compressed(os.path.join(OUT, 'capture.npz'), rel=_rel.astype(_np.float16) if float(_d.max()) < 3.0e4 else _rel, seen=_seen)
        _mw = [list(r) for r in co.matrix_world]
        json.dump({'mode': CAPTURE, 'at': list(co.location), 'forward': [_fw.x, _fw.y, 0.0], 'off': _off, 'side': _sd, 'size': [_W, _H], 'matrix_world': _mw, 'lens': cam.lens, 'sensor': cam.sensor_width,
                   'lat': [float(os.environ.get('CAPTURE_LAT0', '-30')), float(os.environ.get('CAPTURE_LAT1', '60'))], 'seen': float(_seen.mean()), 'far': float(_d.max())}, open(os.path.join(OUT, 'capture.json'), 'w'))
        print('CAPTURE saved', CAPTURE, _W, _H, 'seen', float(_seen.mean()), flush=True)
    except Exception:
        import traceback; traceback.print_exc()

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
