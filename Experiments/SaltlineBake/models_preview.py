# SALTLINE: a look at scanned plant models as real geometry before they go into a level: each as it comes (back row) and
# thinned to its triangle budget (front row), under a low warm sun; their triangle counts are printed.
#   blender -b --python models_preview.py -- ASSETS_DIR OUT.jpg model:budget [model:budget ...]
import bpy, sys, os, math, json, urllib.request
from mathutils import Vector, Euler, Matrix
argv = sys.argv[sys.argv.index('--') + 1:]; ASSETS, OUT = argv[0], argv[1]; WANT = [a.split(':') for a in argv[2:]]
UA = {'User-Agent': 'saltline-bake/1.0'}
def get(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0: return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r, open(path, 'wb') as f: f.write(r.read())
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
HERE = os.path.dirname(os.path.abspath(__file__))
exec(compile(open(os.path.join(HERE, 'parts', 'p37_plantmesh.py')).read(), 'p37_plantmesh.py', 'exec'), globals())
x = 0.0
for m, budget in WANT:
    try:
        f = json.load(urllib.request.urlopen(urllib.request.Request('https://api.polyhaven.com/files/' + m, headers=UA), timeout=60))['gltf']['2k']['gltf']
        d = os.path.join(ASSETS, 'models', m); get(f['url'], os.path.join(d, m + '.gltf'))
        for rel, inc in f.get('include', {}).items(): get(inc['url'], os.path.join(d, rel))
        before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(d, m + '.gltf'))
        new = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
        for o in bpy.data.objects:
            if o not in before:
                for uc in list(o.users_collection): uc.objects.unlink(o)
        bpy.context.view_layer.update()
        # the file's first plant only (files often hold several side by side): the meshes whose names share the first one's stem
        full = plant_mesh(new, 10 ** 9, 'full_' + m); thin = plant_mesh(new, int(budget), 'thin_' + m)
        w = max(full.dimensions.x, full.dimensions.y, 1.0)
        for ob, y in ((full, 0.0), (thin, -max(full.dimensions.y, 2.0) - 1.5)):
            ob.matrix_world = Matrix.Translation((x + w / 2, y, 0)); scn.collection.objects.link(ob)
        x += w + 1.0
    except Exception as ex:
        import traceback; traceback.print_exc(); print('PLANT', m, 'FAILED', ex, flush=True)
bpy.ops.mesh.primitive_plane_add(size=400, location=(x / 2, 0, 0)); g = bpy.context.active_object
gm = bpy.data.materials.new('ground'); gm.use_nodes = True; gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.09, 0.08, 0.06, 1); g.data.materials.append(gm)
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 4.0; sun.angle = math.radians(1.0); sun.color = (1.0, 0.8, 0.6)
so = bpy.data.objects.new('sun', sun); scn.collection.objects.link(so); so.rotation_euler = Euler((math.radians(62), 0, math.radians(-35)))
w_ = bpy.data.worlds.new('w'); scn.world = w_; w_.use_nodes = True; w_.node_tree.nodes['Background'].inputs['Color'].default_value = (0.4, 0.47, 0.6, 1); w_.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.8
cam = bpy.data.cameras.new('cam'); cam.type = 'ORTHO'; cam.ortho_scale = x * 1.02; co = bpy.data.objects.new('cam', cam); scn.collection.objects.link(co); scn.camera = co
co.location = (x / 2, -60, 22); look = Vector((x / 2, -2, 3.0)) - co.location; co.rotation_euler = look.to_track_quat('-Z', 'Y').to_euler()
scn.render.engine = 'CYCLES'; scn.cycles.samples = 24; scn.cycles.device = 'CPU'
try: scn.cycles.use_denoising = True
except Exception: pass
scn.render.resolution_x = 2400; scn.render.resolution_y = 900; scn.render.image_settings.file_format = 'JPEG'; scn.render.image_settings.quality = 88; scn.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print('PREVIEW written', OUT, flush=True)
