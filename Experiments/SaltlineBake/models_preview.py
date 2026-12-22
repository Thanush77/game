# SALTLINE: a close look at scanned plant models as real geometry before they go into a level: each model's first plant as
# scanned (left) and as the level will carry it (right, by PLANT_MODES in parts/p37_plantmesh.py), with triangle counts printed.
#   blender -b --python models_preview.py -- ASSETS_DIR OUT_DIR model [model ...]
import bpy, sys, os, math, json, urllib.request
from mathutils import Vector, Euler, Matrix
argv = sys.argv[sys.argv.index('--') + 1:]; ASSETS, OUT = argv[0], argv[1]; WANT = [a.split(':')[0] for a in argv[2:]]; os.makedirs(OUT, exist_ok=True)
UA = {'User-Agent': 'saltline-bake/1.0'}
def get(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0: return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r, open(path, 'wb') as f: f.write(r.read())
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
HERE = os.path.dirname(os.path.abspath(__file__))
exec(compile(open(os.path.join(HERE, 'parts', 'p37_plantmesh.py')).read(), 'p37_plantmesh.py', 'exec'), globals())
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, 0)); g = bpy.context.active_object
gm = bpy.data.materials.new('ground'); gm.use_nodes = True; gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.09, 0.08, 0.06, 1); g.data.materials.append(gm)
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 4.0; sun.angle = math.radians(1.0); sun.color = (1.0, 0.8, 0.6)
so = bpy.data.objects.new('sun', sun); scn.collection.objects.link(so); so.rotation_euler = Euler((math.radians(62), 0, math.radians(-35)))
w_ = bpy.data.worlds.new('w'); scn.world = w_; w_.use_nodes = True; w_.node_tree.nodes['Background'].inputs['Color'].default_value = (0.4, 0.47, 0.6, 1); w_.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.9
cam = bpy.data.cameras.new('cam'); cam.lens = 50; cam.sensor_width = 36; co = bpy.data.objects.new('cam', cam); scn.collection.objects.link(co); scn.camera = co
scn.render.engine = 'CYCLES'; scn.cycles.samples = 24; scn.cycles.device = 'CPU'
try: scn.cycles.use_denoising = True
except Exception: pass
scn.render.resolution_x = 1300; scn.render.resolution_y = 620; scn.render.image_settings.file_format = 'JPEG'; scn.render.image_settings.quality = 88
for m in WANT:
    try:
        f = json.load(urllib.request.urlopen(urllib.request.Request('https://api.polyhaven.com/files/' + m, headers=UA), timeout=60))['gltf']['2k']['gltf']
        d = os.path.join(ASSETS, 'models', m); get(f['url'], os.path.join(d, m + '.gltf'))
        for rel, inc in f.get('include', {}).items(): get(inc['url'], os.path.join(d, rel))
        before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(d, m + '.gltf'))
        new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            for uc in list(o.users_collection): uc.objects.unlink(o)
        bpy.context.view_layer.update()
        vs = plant_variants(new); mode, target, wood, grow = PLANT_MODES.get(m, ('collapse', 3000, 0, 1.0))
        full = plant_mesh(vs[0], 'full_' + m, mode='full'); thin = plant_mesh(vs[0], 'thin_' + m, mode=mode, target=target, wood=wood, grow=grow)
        print('PLANT', m, 'plants in the file', len(vs), flush=True)
        w = max(full.dimensions.x, full.dimensions.y, 0.3); h = max(full.dimensions.z, 0.2)
        full.matrix_world = Matrix.Translation((-w * 0.56, 0, 0)); thin.matrix_world = Matrix.Translation((w * 0.56, 0, 0))
        scn.collection.objects.link(full); scn.collection.objects.link(thin)
        span = max(w * 2.3, h * 2.2); dist = span / (36.0 / 50.0) * 1.02
        co.location = (0, -dist, h * 0.5 + dist * 0.12); look = Vector((0, 0, h * 0.47)) - co.location; co.rotation_euler = look.to_track_quat('-Z', 'Y').to_euler()
        scn.render.filepath = os.path.join(OUT, 'm-%s.jpg' % m); bpy.ops.render.render(write_still=True)
        for o in (full, thin): bpy.data.objects.remove(o, do_unlink=True)
        for o in new:
            try: bpy.data.objects.remove(o, do_unlink=True)
            except Exception: pass
    except Exception as ex:
        import traceback; traceback.print_exc(); print('PLANT', m, 'FAILED', ex, flush=True)
print('PREVIEW written', OUT, flush=True)
