# SALTLINE: a look at the far world (photographed sky, sea, mountains, islets) as the game's backdrop will show it, without the
# whole bake: the band round the horizon, all the way round, and a closer look toward the sun. A few minutes.
#   blender -b --python far_preview.py -- SECTION_DIR ASSETS_DIR OUT_DIR
import bpy, sys, os, json, math, time, urllib.request
from mathutils import Vector, Euler, Matrix
argv = sys.argv[sys.argv.index('--') + 1:]; SEC, ASSETS, OUT = argv[0], argv[1], argv[2]; os.makedirs(OUT, exist_ok=True); os.makedirs(ASSETS, exist_ok=True)
HERE = os.path.dirname(os.path.abspath(__file__)); HERO = False; T = {}
def mark(k): print('STEP', k, flush=True)
S = json.load(open(os.path.join(SEC, 'section.json')))
# the sky photograph (the one fetch_assets.py names), unless it is already there
hdr = os.path.join(ASSETS, 'sky.hdr')
if not os.path.exists(hdr):
    src = open(os.path.join(HERE, 'fetch_assets.py')).read(); sky = src.split("HDR = '")[1].split("'")[0]; UA = {'User-Agent': 'saltline-bake/1.0'}
    f = json.load(urllib.request.urlopen(urllib.request.Request('https://api.polyhaven.com/files/' + sky, headers=UA), timeout=60))
    with urllib.request.urlopen(urllib.request.Request(f['hdri'][os.environ.get('SKY_RES', '8k')]['hdr']['url'], headers=UA), timeout=900) as r, open(hdr, 'wb') as o: o.write(r.read())
    print('FAR sky', sky, os.path.getsize(hdr) // 1000000, 'MB', flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene; scn.render.engine = 'CYCLES'; scn.cycles.device = 'CPU'; scn.cycles.samples = int(os.environ.get('FAR_SPP', '32'))
scn.cycles.use_denoising = True; scn.cycles.max_bounces = 4
scn.view_settings.view_transform = 'AgX'; scn.view_settings.look = 'AgX - Punchy'; scn.view_settings.exposure = float(os.environ.get('PANO_EXPOSURE', '-1.3'))      # as parts/p90_area.py renders the backdrop
def scatter_points(*a, **k): pass
for part in ('p15_ocean.py', 'p50_sky.py', 'p55_far.py'):
    exec(compile(open(os.path.join(HERE, 'parts', part)).read(), part, 'exec'), globals())
cd = bpy.data.cameras.new('pano'); cd.type = 'PANO'
def cam_set(name, v):
    try: setattr(cd, name, v)
    except Exception: setattr(cd.cycles, name, v)
cam_set('panorama_type', 'EQUIRECTANGULAR'); cd.clip_start = 0.1; cd.clip_end = 90000
pc = bpy.data.objects.new('pano', cd); scn.collection.objects.link(pc); scn.camera = pc
az = math.atan2(sun_dir.x, sun_dir.y)                                   # compass bearing of the sun
pc.location = (S['cam']['pos'][0], S['cam']['pos'][1], S['cam']['pos'][2] + 1.0); pc.rotation_euler = (math.pi / 2, 0, -az)      # level, looking at the sun
r_ = scn.render; r_.resolution_percentage = 100; r_.image_settings.file_format = 'JPEG'; r_.image_settings.quality = 90
for name, lon, lat, w in (('round', (-180, 180), (-5, 25), 3600), ('sunward', (-55, 55), (-6, 22), 2600), ('behind', (125, 235), (-6, 22), 2000)):
    t0 = time.time()
    cam_set('longitude_min', math.radians(lon[0])); cam_set('longitude_max', math.radians(lon[1])); cam_set('latitude_min', math.radians(lat[0])); cam_set('latitude_max', math.radians(lat[1]))
    r_.resolution_x = w; r_.resolution_y = int(w * (lat[1] - lat[0]) / (lon[1] - lon[0])); r_.filepath = os.path.join(OUT, 'far-%s.jpg' % name)
    bpy.ops.render.render(write_still=True); print('FAR', name, r_.resolution_x, 'x', r_.resolution_y, round(time.time() - t0), 's', flush=True)
