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
    # (for the start screen's picture: LOOK_RISE, the camera's height over the car's middle in metres; LOOK_ASIDE, metres the camera looks past the car to its own left, so the car stands on the right)
    if os.environ.get('LOOK_RISE'): co.location.z = _t.z + float(os.environ['LOOK_RISE'])
    _as = float(os.environ.get('LOOK_ASIDE', '0') or 0); _dd = _t - co.location; _lf = Vector((-_dd.y, _dd.x, 0)).normalized()
    co.rotation_euler = (_dd + _lf * _as + Vector((0, 0, float(os.environ.get('LOOK_LIFT', '0') or 0)))).to_track_quat('-Z', 'Y').to_euler()
if os.environ.get('CINE'):     # (30 December, evening: cinematic pictures of the drive)
    _dp=os.path.join(os.path.dirname(os.path.abspath(__file__)),'cine.py'); exec(compile(open(_dp).read(),_dp,'exec'),dict(globals()))
if os.environ.get('DIO'):      # (30 December: the video's picture of the road on a phone)
    _dp=os.path.join(os.path.dirname(os.path.abspath(__file__)),'dio.py'); exec(compile(open(_dp).read(),_dp,'exec'),dict(globals()))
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
# ---------------------------------------------------------------- playback views (23 December; playback/README.md)
# The box (120 frames a second on a fifth of the phone's GPU) has no room for a scene drawn as geometry. Playback: the cloud
# path-traces the view from points along the driving line, every few metres, each with the depth of what every pixel shows; the
# phone draws the two views nearest its camera as sheets set out by their depth, and only the car live. This block renders such
# views in ONE Blender session (the scene is built once): PLAYBACK="from to step" in metres after the section's start, and
# PLAYBACK_TEST="s:side:up;..." for held-out frames from the game's own camera, to check the phone's picture against.
if LOOK and os.environ.get('PLAYBACK'):
    try:
        import numpy as _np, glob as _gl
        from mathutils import Matrix as _PM
        for _o in car_objs: _o.hide_render = True
        _R = S['route']; _c = S['car']['pos']
        _i0 = min(range(len(_R)), key=lambda i: (_R[i][0] - _c[0]) ** 2 + (_R[i][1] - _c[1]) ** 2)
        _arc = [0.0]
        for _a, _b in zip(_R[:-1], _R[1:]): _arc.append(_arc[-1] + math.hypot(_b[0] - _a[0], _b[1] - _a[1]))
        def _at(s_):
            """The driving line s_ metres after the section's start: x, y, the road's own height there (the route runs 1.2 m above it)."""
            t = _arc[_i0] + s_; k = max(0, min(len(_R) - 2, next((i for i in range(len(_R) - 1) if _arc[i + 1] >= t), len(_R) - 2)))
            f = (t - _arc[k]) / max(_arc[k + 1] - _arc[k], 1e-6); a, b = _R[k], _R[k + 1]
            return Vector((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f - 1.2))
        def _pose(s_, side=0.0, up=0.0):
            """The game's chase camera when the car's middle is 5.9 m further on: 1.75 m over the road under the car, looking at a
            point 3.2 m ahead of the car and 1.0 m over the road (Drive.swift, camera 0)."""
            e = _at(s_); car = _at(s_ + 5.9); look = _at(s_ + 9.1); e.z = car.z + 1.75; look.z = car.z + 1.0
            f = (look - e).normalized(); r = Vector((f.y, -f.x, 0.0)).normalized(); u = r.cross(f)
            e = e - r * side + Vector((0, 0, up))                              # side: metres to the left of the line
            return e, r, u, f
        # PLAYBACK_CAM=film: the frames' own camera (the picture that was approved: 74 degrees across, 1.9 m up, 6 m behind the car),
        # carried along the road; the phone's camera is then set to the same one, so its picture and the cloud's can be laid together
        _film = os.environ.get('PLAYBACK_CAM') == 'film'
        if _film:
            _FL = S['film']
            def _pose(s_, side=0.0, up=0.0):
                i = max(0, min(len(_FL) - 2, int(math.floor(s_)))); q_ = s_ - i
                L_ = lambda k: Vector(_FL[i][k]).lerp(Vector(_FL[i + 1][k]), q_)
                e = L_('cam'); f = (L_('look') - e).normalized(); r = Vector((f.y, -f.x, 0.0)).normalized(); u = r.cross(f)
                return e - r * side + Vector((0, 0, up)), r, u, f
        _from, _to, _step = [float(v) for v in os.environ['PLAYBACK'].split()]
        _W = int(os.environ.get('PLAYBACK_W', '3840')); _H = int(os.environ.get('PLAYBACK_H', '1620')); _tanH = float(os.environ.get('PLAYBACK_TANH', '1.4826'))
        _GW = int(os.environ.get('PLAYBACK_GRID', '640')); _GH = int(round(_GW * _H / _W)); _keep = os.environ.get('PLAYBACK_KEEP') == '1'
        _part = int(os.environ.get('PLAYBACK_PART', '0')); _of = int(os.environ.get('PLAYBACK_OF', '1'))
        # PLAYBACK_SIDE (metres to the left), PLAYBACK_UP, PLAYBACK_TURN (degrees to the left): the road's own pictures from the place where the game's camera stands now. On 25 December the car was brought to the middle of the screen by a camera 0.72 m further right;
        # the pictures stayed those of the old one, so at every change of pictures (each 3 m) what stands behind a trunk jumped: 5 % of the frame instead of 2.5 (tried on the CPU, two places of the road)
        _vs, _vu, _vt = [float(os.environ.get(n_, '0')) for n_ in ('PLAYBACK_SIDE', 'PLAYBACK_UP', 'PLAYBACK_TURN')]
        _views = []; _n = int(math.floor((_to - _from) / _step + 1e-6)) + 1
        for k in range(_n):
            if k % _of == _part: _views.append(('v%06d' % int(round((S['S0'] + _from + k * _step) * 100)), _from + k * _step, _vs, _vu, 'view'))
        # PLAYBACK_RING="X X ...": right round the car (24 December). X: the road's metre the car stands on. The player's swipe carries the camera round
        # the car on an oval (ring_at); from six places on it pictures look across and past the car, and with the view down the
        # road (the kilometre's own) they close the circle. RING_TEST="X:deg[:metres left of the lane];...": the phone's own frame there, held out. RING_CAR="X deg deg ...": the car alone from there.
        _ring = {}; _ringdim = {}
        def _road(X):
            k_ = X - S['S0'] - 36.0; i = max(0, min(len(S['film']) - 2, int(math.floor(k_)))); q_ = k_ - i; A_, B_ = S['film'][i], S['film'][i + 1]
            return Vector(A_['car']).lerp(Vector(B_['car']), q_), A_['yaw'] + ((B_['yaw'] - A_['yaw'] + math.pi) % (2 * math.pi) - math.pi) * q_
        def ring_at(deg, lat=0.0):
            if lat:          # (lat metres left of the lane: the oval gives way to the rails on either side, as Playback.oval and ring.py oval)
                a_ = math.radians(deg); c_, s_ = math.cos(a_), math.sin(a_); n_ = s_ * s_; room_ = 3.45 + lat if s_ > 0 else 7.05 - lat; b_ = max(3.0, min(4.6, room_)); g_ = min(1.2, (4.6 - b_) / 1.15); r_ = 1 / math.sqrt((c_ / 5.98) ** 2 + (s_ / b_) ** 2)
                return -r_ * c_, -r_ * s_, 1.9 - (0.2 + 0.2 * g_) * n_ + max(0, 3.0 - room_) * 0.7 * n_, 0.75 - 0.08 * n_, 0.75 + (0.07 + 0.18 * g_) * n_
            """The oval: where the camera stands (car's axes: ahead, left, up), the point it looks at (up), half its view across, when it looks deg to the left of ahead."""
            a_ = math.radians(deg); c_, s_ = math.cos(a_), math.sin(a_); b_ = 3.45 if s_ > 0 else 4.6; r_ = 1 / math.sqrt((c_ / 5.98) ** 2 + (s_ / b_) ** 2); n_ = s_ * s_
            return -r_ * c_, -r_ * s_, 1.9 - (0.4 if s_ > 0 else 0.2) * n_, 0.75 - 0.08 * n_, 0.75 + (0.25 if s_ > 0 else 0.07) * n_
        def _ringpose(X, deg, pitch=None, lat=0.0, up=0.0):
            car_, h_ = _road(X); car_ = car_ + Vector((-math.sin(h_) * lat, math.cos(h_) * lat, 0.0)); x_, y_, z_, l_, th_ = ring_at(deg, lat); ch, sh = math.cos(h_), math.sin(h_)
            e = car_ + Vector((x_ * ch - y_ * sh, x_ * sh + y_ * ch, z_ + up)); a_ = h_ + math.radians(deg); p_ = math.radians(pitch) if pitch is not None else math.atan2(l_ - z_, math.hypot(x_, y_))
            f = Vector((math.cos(a_) * math.cos(p_), math.sin(a_) * math.cos(p_), math.sin(p_))); r = Vector((f.y, -f.x, 0.0)).normalized(); return (e, r, r.cross(f), f), th_, car_, h_
        FACES = tuple(float(v) for v in os.environ.get('RING_LAYOUT', '72 119 166 213 260 307').split())          # (their half width, PLAYBACK_TANH, must close the circle: 0.53 for six, 0.8 for '82 153.5 225 296.5')
        _NF = len(FACES)
        if any(os.environ.get(k_) for k_ in ('PLAYBACK_RING', 'RING_TEST', 'RING_CAR', 'RING_PANO')):
            _views = []
            for X in os.environ.get('PLAYBACK_RING', '').split():          # (X/2578: these ways alone)
                X, _, only_ = X.partition('/'); X, *off_ = X.split(':'); lat_, up_ = ([float(v) for v in off_] + [0.0, 0.0])[:2]          # (X:left:up/faces: the oval that many metres to the left of the lane, the camera higher; their names end in 01 to 99, not 00)
                mark_ = int(round(lat_ * 10)) % 50 + (50 if up_ else 0)
                if '9' in only_:          # (the road's own view from the far lane: the kilometre's camera RING_FAR metres to its left)
                    n_ = 'v9%06d' % int(round(float(X) * 100)); a_ = float(os.environ.get('RING_FAR', '3.2')); car_, h_ = _road(float(X)); _ring[n_] = (_pose(float(X) - S['S0'] - 36.0, a_), 0.86, car_ + Vector((-math.sin(h_) * a_, math.cos(h_) * a_, 0.0)), h_, float(X), 0.0); _ringdim[n_] = (3264, 1536, 0.86); _views.append((n_, float(X) - S['S0'], 0.0, 0.0, 'view'))
                for j_, d_ in enumerate(FACES + (90.0, 270.0)):          # (the last two: from the middle of either side down at the road before the camera's feet, where the others do not reach)
                    if str(j_ + 1) not in (list(only_) or os.environ.get('RING_FACES', '1 2 3 4 5 6 7 8').split()): continue
                    if j_ >= _NF: n_ = 'v%d%06d' % (j_ + 1, int(round(float(X) * 100)) + mark_); _ring[n_] = _ringpose(float(X), d_, -50.0, lat_, up_) + (float(X), d_); _ringdim[n_] = tuple(int(v) for v in os.environ.get('RING_LOW', '1200 400').split()) + (1.8,); _views.append((n_, float(X) - S['S0'], 0.0, 0.0, 'view')); continue
                    n_ = 'v%d%06d' % (j_ + 1, int(round(float(X) * 100)) + mark_); _ring[n_] = _ringpose(float(X), d_, -11.5 - 6 * up_, lat_, up_) + (float(X), d_); _views.append((n_, float(X) - S['S0'], 0.0, 0.0, 'view'))
            for q_ in os.environ.get('RING_TEST', '').split(';'):
                if q_.strip():
                    X, d_, a_ = ([float(v) for v in q_.split(':')] + [0.0])[:3]; n_ = 't%06d_%03d' % (int(round(X * 100)), int(d_)) + ('_%+04d' % round(a_ * 100) if a_ else ''); _ring[n_] = _ringpose(X, d_, None, a_) + (X, d_); _views.append((n_, X - S['S0'], 0.0, 0.0, 'test'))
            _n = 0
        for k, t_ in enumerate([t for t in os.environ.get('PLAYBACK_TEST', '').split(';') if t.strip()]):
            if (_n + k) % _of == _part:
                a_ = [float(v) for v in t_.split(':')]; _views.append(('t%02d' % k, a_[0], a_[1] if len(a_) > 1 else 0.0, a_[2] if len(a_) > 2 else 0.0, 'test'))
        # PLAYBACK_CAR=1: not the scenery but the car in it, at the same places and through the same camera: cNNNNNN.png the road with
        # the car standing on it (against the view without it: its shadow and its reflection), dNNNNNN.png the car alone, cut out, in
        # that place's own light, with its depth. PLAYBACK_CROP: the part of the picture they cover (left, right, bottom, top, of 1)
        _carrun = _film and os.environ.get('PLAYBACK_CAR') in ('1', '2') and 'rig' in globals()
        _cars_ = [v for v in _views if v[4] == 'view'] if _carrun else []
        if os.environ.get('PLAYBACK_CAR') == '1': _views = []          # (2: the views first, then the car, in the one session)
        bpy.context.view_layer.use_pass_z = True; bpy.context.view_layer.update()
        _fo = ct.nodes.new('CompositorNodeOutputFile'); _fo.base_path = OUT; _fo.format.file_format = 'OPEN_EXR'; _fo.format.color_depth = '32'; _fo.file_slots[0].path = 'pbdepth_'
        _rl3 = ct.nodes.new('CompositorNodeRLayers'); ct.links.new(_rl3.outputs['Depth'], _fo.inputs[0]); gl.mix = -1.0      # (no glow spread: every pixel is its own place)
        # what every pixel is made of: 1 what the wind moves (leaves, grass, palms, trees), 2 the water: the phone moves these
        import re as _re3
        _wk = _re3.compile(r'leaf|leaves|frond|grass|fern|palm|plant|tree|shrub|calathea|anthurium|pachira|periwinkle|celandine|dandelion|weed|nettle|sorrel|rooibos|banana|pandan|vine|bamboo|heliconia|taro|crown', _re3.I); _nk = _re3.compile(r'litter|rock|dead_tree|stump|debris|root|driftwood|far_|branches|boat|pole|sign', _re3.I)
        _kn = {1: [], 2: []}
        for _m in bpy.data.materials:
            _k = 2 if _re3.match(r'^sea($|_water|_surf|_foam)|^surf|^ocean|^shallow', _m.name) else (1 if _wk.search(_m.name) and not _nk.search(_m.name) else 0); _m.pass_index = _k
            if _k: _kn[_k].append(_m.name)
        print('PLAYBACK KIND wind', _kn[1], 'water', _kn[2], 'still', [m.name for m in bpy.data.materials if not m.pass_index][:90], flush=True)
        bpy.context.view_layer.use_pass_material_index = True; bpy.context.view_layer.update()
        _fo.file_slots.new('pbkind_'); _rl4 = ct.nodes.new('CompositorNodeRLayers'); ct.links.new(_rl4.outputs['IndexMA'], _fo.inputs[1])
        cam.type = 'PERSP'; cam.sensor_fit = 'HORIZONTAL'
        if _film: gl.mix = -0.8          # (the approved frames' own faint glow)
        scn.render.use_persistent_data = os.environ.get('PLAYBACK_PERSIST', '0') == '1'          # (the built scene kept between views)
        scn.render.image_settings.file_format = 'PNG'; scn.render.image_settings.color_mode = 'RGB'; scn.render.image_settings.compression = 15
        print('PLAYBACK', len(_views), 'views here, part', _part, 'of', _of, flush=True)
        for name, s_, side, up, kind in _views:
            t1 = time.time(); e, r, u, f = _ring[name][0] if name in _ring else _pose(s_, side, up)
            if kind == 'view' and name not in _ring and _vt: q_ = math.radians(_vt); f = Vector((math.cos(q_) * f.x - math.sin(q_) * f.y, math.sin(q_) * f.x + math.cos(q_) * f.y, f.z)); r = Vector((f.y, -f.x, 0.0)).normalized(); u = r.cross(f)
            co.matrix_world = _PM(((r.x, u.x, -f.x, e.x), (r.y, u.y, -f.y, e.y), (r.z, u.z, -f.z, e.z), (0, 0, 0, 1)))
            if name in _ringdim: w_, h_, th_ = _ringdim[name]
            elif kind == 'view': w_, h_, th_ = _W, _H, _tanH
            elif name in _ring: w_, h_, th_ = 1434, 660, _ring[name][1]
            elif _film: w_, h_, th_ = 2868, 1320, 0.75                      # the phone's own frame
            else: w_, h_ = 1434, 660; th_ = math.tan(math.radians(52.75) / 2) * w_ / h_       # the game's camera at 25 m/s
            cam.angle_x = 2 * math.atan(th_); scn.render.resolution_x, scn.render.resolution_y = w_, h_; scn.render.resolution_percentage = 100
            for old in _gl.glob(os.path.join(OUT, 'pbdepth_*.exr')) + _gl.glob(os.path.join(OUT, 'pbkind_*.exr')): os.remove(old)
            scn.render.filepath = os.path.join(OUT, name + '.png'); bpy.ops.render.render(write_still=True)
            _im = bpy.data.images.load(sorted(_gl.glob(os.path.join(OUT, 'pbdepth_*.exr')))[-1])
            _z = _np.empty(w_ * h_ * 4, _np.float32); _im.pixels.foreach_get(_z); _z = _z.reshape(h_, w_, 4)[::-1, :, 0].copy(); bpy.data.images.remove(_im)
            _im = bpy.data.images.load(sorted(_gl.glob(os.path.join(OUT, 'pbkind_*.exr')))[-1]); _kd = _np.empty(w_ * h_ * 4, _np.float32); _im.pixels.foreach_get(_kd); _kd = _np.clip(_np.round(_kd.reshape(h_, w_, 4)[::-1, :, 0]), 0, 3).astype(_np.uint8); bpy.data.images.remove(_im)
            _sky = ~(_z < 1.0e8); _z = _np.clip(_z, 0.05, 2.0e4)
            # 16 bits of the logarithm of depth (0.5 m to 20 km: a part in 6000 anywhere); 0 is the sky
            def _q(z_, sky_): return _np.where(sky_, 0, 1 + _np.round(65534.0 * _np.clip(_np.log(_np.maximum(z_, 0.5) / 0.5) / math.log(40000.0), 0, 1))).astype(_np.uint16)
            meta = {'name': name, 'kind': kind, 's': S['S0'] + s_, 'side': side, 'up': up, 'pos': list(e), 'right': list(r), 'upv': list(u), 'forward': list(f), 'tanH': th_, 'tanV': th_ * h_ / w_, 'size': [w_, h_]}
            if name in _ring: meta.update(s=_ring[name][4], deg=_ring[name][5], car=list(_ring[name][2]), yaw=_ring[name][3])
            if kind == 'view':
                # the sheet's corners: one depth for each of (GW+1) x (GH+1) points; where the picture breaks in depth round a point
                # (an edge), the nearest, so a thing's outline keeps the thing's own depth
                gx = _np.round(_np.linspace(0, w_ - 1, _GW + 1)).astype(int); gy = _np.round(_np.linspace(0, h_ - 1, _GH + 1)).astype(int)
                cell = max(1, int(round(w_ / _GW))); zz = _np.where(_sky, 3.0e4, _z)
                pad = _np.pad(zz, cell, mode='edge'); near = _np.full((_GH + 1, _GW + 1), 1e9, _np.float32); far = _np.zeros((_GH + 1, _GW + 1), _np.float32)
                for dy in range(0, 2 * cell + 1, max(1, cell // 3)):
                    for dx in range(0, 2 * cell + 1, max(1, cell // 3)):
                        smp = pad[gy[:, None] + dy, gx[None, :] + dx]; near = _np.minimum(near, smp); far = _np.maximum(far, smp)
                mid = zz[gy[:, None], gx[None, :]]; g = _np.where(far > near * 1.12, near, mid)
                _q(g, g > 2.5e4).tofile(os.path.join(OUT, name + '.d16')); meta['grid'] = [_GW + 1, _GH + 1]
            if kind == 'test' or _keep: _np.savez_compressed(os.path.join(OUT, name + '.z.npz'), q=_q(_z, _sky), k=_kd)
            meta['seconds'] = round(time.time() - t1, 1); json.dump(meta, open(os.path.join(OUT, name + '.json'), 'w'))
            print('PLAYBACK view', name, kind, w_, h_, 'sky', round(float(_sky.mean()), 3), 'seconds', meta['seconds'], flush=True)
        # RING_PANO="X X ...": what the car mirrors (24 December, evening): the whole world round it from its own middle, 0.75 m over the road at metre X, the car itself left out:
        # e<X*100>.png, twice as wide as high; the middle of the picture looks along the level's +x, to the right of it lies -y, the top is up
        for X_ in os.environ.get('RING_PANO', '').split():
            t1 = time.time(); X_, *off_ = X_.split(':'); lat_ = float(off_[0]) if off_ else 0.0; car_, h_ = _road(float(X_)); e = car_ + Vector((-math.sin(h_) * lat_, math.cos(h_) * lat_, 0.75)); name = 'e%06d' % int(round(float(X_) * 100)) + ('_%02d' % round(lat_ * 10) if lat_ else '')
            for _o in car_objs: _o.hide_render = True
            cam.type = 'PANO'
            for _w in (cam, getattr(cam, 'cycles', None)):
                try: _w.panorama_type = 'EQUIRECTANGULAR'
                except Exception: pass
            co.matrix_world = _PM(((0, 0, -1, e.x), (-1, 0, 0, e.y), (0, 1, 0, e.z), (0, 0, 0, 1))); w_, h2_ = [int(v) for v in os.environ.get('PANO_SIZE', '1536 768').split()]
            scn.render.resolution_x, scn.render.resolution_y = w_, h2_; scn.render.resolution_percentage = 100; scn.render.filepath = os.path.join(OUT, name + '.png'); bpy.ops.render.render(write_still=True)
            json.dump({'name': name, 'kind': 'pano', 's': float(X_), 'side': lat_, 'pos': list(e), 'car': list(car_), 'yaw': h_, 'size': [w_, h2_], 'seconds': round(time.time() - t1, 1)}, open(os.path.join(OUT, name + '.json'), 'w')); print('PLAYBACK pano', name, 'seconds', round(time.time() - t1, 1), flush=True)
        if os.environ.get('RING_CAR') and 'rig' in globals():
            # the car alone, cut out, with its depth, from every side of the oval, in the light of one place on the road
            _q3 = os.environ['RING_CAR'].split(); _X3 = float(_q3[0]); _W3, _H3, _T3 = 3000, 1500, 1.0; _z0 = rig.location.z - S['car']['pos'][2]
            from bpy_extras.object_utils import world_to_camera_view as _w2c
            for _o in car_objs: _o.hide_render = False
            _cs_ = set(car_objs)
            for o in scn.objects:
                if o not in _cs_ and o is not rig and o.type not in ('LIGHT', 'CAMERA'): o.visible_camera = False
            _cp, _cy = _road(_X3); rig.location = _cp + Vector((0, 0, _z0)); rig.rotation_euler = (0, 0, _cy + math.pi / 2)
            scn.render.film_transparent = True; scn.render.image_settings.color_mode = 'RGBA'; scn.render.use_border = True; scn.render.use_crop_to_border = True
            for d_ in [float(v) for v in _q3[1:]]:
                t1 = time.time(); (e, r, u, f), _, _, _ = _ringpose(_X3, d_); name = 'd%04d' % int(round(d_ * 10))
                co.matrix_world = _PM(((r.x, u.x, -f.x, e.x), (r.y, u.y, -f.y, e.y), (r.z, u.z, -f.z, e.z), (0, 0, 0, 1)))
                cam.angle_x = 2 * math.atan(_T3); scn.render.resolution_x, scn.render.resolution_y = _W3, _H3; scn.render.resolution_percentage = 100; bpy.context.view_layer.update()
                _pp = [_w2c(scn, co, o.matrix_world @ Vector(c_)) for o in car_objs if o.type == 'MESH' for c_ in o.bound_box]
                _bx = [max(0.0, min(p_.x for p_ in _pp) - 0.01), min(1.0, max(p_.x for p_ in _pp) + 0.01), max(0.0, min(p_.y for p_ in _pp) - 0.02), min(1.0, max(p_.y for p_ in _pp) + 0.02)]
                # (whole picture pixels, so that the cut-out's place in the picture is exact)
                _bx = [math.floor(_bx[0] * _W3 / 8) * 8 / _W3, math.ceil(_bx[1] * _W3 / 8) * 8 / _W3, math.floor(_bx[2] * _H3 / 4) * 4 / _H3, math.ceil(_bx[3] * _H3 / 4) * 4 / _H3]; _bx = [min(1.0, v_) for v_ in _bx]
                scn.render.border_min_x, scn.render.border_max_x, scn.render.border_min_y, scn.render.border_max_y = (_bx[0] + 0.25 / _W3, _bx[1] + 0.25 / _W3, _bx[2] + 0.25 / _H3, _bx[3] + 0.25 / _H3)          # (a quarter pixel more: Blender cuts the fraction off)
                for old in _gl.glob(os.path.join(OUT, 'pbdepth_*.exr')): os.remove(old)
                scn.render.filepath = os.path.join(OUT, name + '.png'); bpy.ops.render.render(write_still=True)
                _im = bpy.data.images.load(sorted(_gl.glob(os.path.join(OUT, 'pbdepth_*.exr')))[-1]); w_, h_ = _im.size
                _z = _np.empty(w_ * h_ * 4, _np.float32); _im.pixels.foreach_get(_z); _z = _z.reshape(h_, w_, 4)[::-1, :, 0].copy(); bpy.data.images.remove(_im)
                _np.savez_compressed(os.path.join(OUT, name + '.z.npz'), z=_np.where(_z < 1e8, _z, 0).astype(_np.float32))
                json.dump({'name': name, 'kind': 'turn', 'deg': d_, 's': _X3, 'pos': list(e), 'right': list(r), 'upv': list(u), 'forward': list(f), 'tanH': _T3, 'tanV': _T3 * _H3 / _W3, 'size': [_W3, _H3], 'crop': _bx, 'part': [w_, h_], 'car': list(_cp), 'yaw': _cy, 'seconds': round(time.time() - t1, 1)}, open(os.path.join(OUT, name + '.json'), 'w'))
                print('PLAYBACK turn', name, w_, h_, 'seconds', round(time.time() - t1, 1), flush=True)
        if _carrun:
            _cr = [float(v) for v in os.environ.get('PLAYBACK_CROP', '0.36 0.92 0.0 0.52').split()]; _z0 = rig.location.z - S['car']['pos'][2]
            for _o in car_objs: _o.hide_render = False
            _cs_ = set(car_objs); _rest = [o for o in scn.objects if o not in _cs_ and o is not rig and o.type not in ('LIGHT', 'CAMERA')]; _wasv = {o.name: o.visible_camera for o in _rest}
            scn.render.use_border = True; scn.render.use_crop_to_border = True
            scn.render.border_min_x, scn.render.border_max_x, scn.render.border_min_y, scn.render.border_max_y = _cr
            for name, s_, side, up, kind in _cars_:
                t1 = time.time(); e, r, u, f = _pose(s_); i_ = max(0, min(len(_FL) - 2, int(math.floor(s_)))); q_ = s_ - i_
                co.matrix_world = _PM(((r.x, u.x, -f.x, e.x), (r.y, u.y, -f.y, e.y), (r.z, u.z, -f.z, e.z), (0, 0, 0, 1)))
                _cp = Vector(_FL[i_]['car']).lerp(Vector(_FL[i_ + 1]['car']), q_); _cy = _FL[i_]['yaw'] + (_FL[i_ + 1]['yaw'] - _FL[i_]['yaw']) * q_
                rig.location = _cp + Vector((0, 0, _z0)); rig.rotation_euler = (0, 0, _cy + math.pi / 2)
                cam.angle_x = 2 * math.atan(_tanH); scn.render.resolution_x, scn.render.resolution_y = _W, _H; scn.render.resolution_percentage = 100
                meta = {'name': name, 'kind': 'car', 's': S['S0'] + s_, 'pos': list(e), 'right': list(r), 'upv': list(u), 'forward': list(f), 'tanH': _tanH, 'tanV': _tanH * _H / _W, 'size': [_W, _H], 'crop': _cr, 'car': list(_cp), 'yaw': _cy}
                for pre in ('c', 'd'):
                    alone = pre == 'd'; scn.render.film_transparent = alone; scn.render.image_settings.color_mode = 'RGBA' if alone else 'RGB'
                    for o in _rest: o.visible_camera = False if alone else _wasv[o.name]
                    for old in _gl.glob(os.path.join(OUT, 'pbdepth_*.exr')): os.remove(old)
                    scn.render.filepath = os.path.join(OUT, pre + name[1:] + '.png'); bpy.ops.render.render(write_still=True)
                _im = bpy.data.images.load(sorted(_gl.glob(os.path.join(OUT, 'pbdepth_*.exr')))[-1]); w_, h_ = _im.size
                _z = _np.empty(w_ * h_ * 4, _np.float32); _im.pixels.foreach_get(_z); _z = _z.reshape(h_, w_, 4)[::-1, :, 0].copy(); bpy.data.images.remove(_im)
                _np.savez_compressed(os.path.join(OUT, 'd' + name[1:] + '.z.npz'), z=_np.where(_z < 1e8, _z, 0).astype(_np.float32)); meta['part'] = [w_, h_]
                meta['seconds'] = round(time.time() - t1, 1); json.dump(meta, open(os.path.join(OUT, 'd' + name[1:] + '.json'), 'w')); json.dump(dict(meta, kind='carroad'), open(os.path.join(OUT, 'c' + name[1:] + '.json'), 'w'))
                print('PLAYBACK car', name, w_, h_, 'seconds', meta['seconds'], flush=True)
    except Exception:
        import traceback; traceback.print_exc()
    T['playback'] = True; json.dump(T, open(os.path.join(OUT, 'timing.json'), 'w'), indent=1); print('DONE playback', flush=True); sys.exit(0)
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
# ---------------------------------------------------------------- a film (23 December): FILM='first count step' renders frames first, first+step, ...
# of a drive at LOOK_SPEED metres a second and 24 frames a second, in one Blender process: the scene is built once, then for each
# frame the camera and the car go along the road, the wheels turn, and whatever knows how to live does (sea_time, wind_time,
# alive_time: functions of the time in seconds that the parts define).
if LOOK and os.environ.get('FILM') and S.get('film'):
    _f0, _fn, _fs = [int(v) for v in os.environ['FILM'].split(',')]; _FP = S['film']; _v = float(os.environ.get('LOOK_SPEED', '25') or 25)
    scn.render.use_persistent_data = os.environ.get('FILM_PERSIST', '1') == '1'
    def _put_at(m):
        i = max(0, min(len(_FP) - 2, int(m))); u = m - i; L_ = lambda k: Vector(_FP[i][k]).lerp(Vector(_FP[i + 1][k]), u)
        dy = _FP[i + 1]['yaw'] - _FP[i]['yaw']; dy = (dy + math.pi) % (2 * math.pi) - math.pi
        return L_('cam'), L_('look'), L_('car'), _FP[i]['yaw'] + dy * u
    _wh = {}
    for _k in range(_fn):
        _n = _f0 + _k * _fs; _t = _n / 24.0
        try:
            for _fnm in ('sea_time', 'wind_time', 'alive_time'):
                if _fnm in globals():
                    try: globals()[_fnm](_t)
                    except Exception:
                        import traceback; traceback.print_exc()
            for _o in [co] + ([rig] if 'rig' in globals() else []): _o.animation_data_clear()
            for _fr, _dt in ((0, -1 / 24.0), (2, 1 / 24.0)):
                _c, _l, _p, _y = _put_at(1.0 + _v * (_t + _dt))
                # a chase camera is not on rails: it breathes with the road
                _j = _t + _dt; _c = _c + Vector((0, 0, 0.012 * math.sin(_j * 9.1) + 0.008 * math.sin(_j * 23.0)))
                co.location = _c; co.rotation_euler = (_l - _c).to_track_quat("-Z", "Y").to_euler("XYZ", co.rotation_euler); co.keyframe_insert('location', frame=_fr); co.keyframe_insert('rotation_euler', frame=_fr)
                if 'rig' in globals():
                    _z0 = _wh.setdefault('z', rig.location.z - S['car']['pos'][2])
                    rig.location = _p + Vector((0, 0, _z0 + 0.004 * math.sin(_j * 13.0))); rig.rotation_euler = (0, 0, _y + math.pi / 2); rig.keyframe_insert('location', frame=_fr); rig.keyframe_insert('rotation_euler', frame=_fr)
            for _o in [co] + ([rig] if 'rig' in globals() else []):
                for _fc in _o.animation_data.action.fcurves:
                    for _kp in _fc.keyframe_points: _kp.interpolation = 'LINEAR'
            scn.frame_set(1); scn.render.use_motion_blur = True; scn.render.motion_blur_shutter = 0.5
            scn.render.filepath = os.path.join(OUT, 'film_%04d.jpg' % _n); bpy.ops.render.render(write_still=True)
            mark('film_%04d' % _n)
        except Exception:
            import traceback; traceback.print_exc()
    print('DONE film', flush=True); json.dump(T, open(os.path.join(OUT, 'timing.json'), 'w'), indent=1); sys.exit(0)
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
