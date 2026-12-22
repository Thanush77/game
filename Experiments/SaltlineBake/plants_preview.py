# SALTLINE: a quick look at the modelled plants (parts/p36_plants.py) without the whole bake.
#   blender -b --python plants_preview.py -- ASSETS_DIR OUT.jpg
# Builds each plant, stands them in a row on a ground plane under a low warm sun, and renders one picture.
import bpy, sys, os, math
from mathutils import Vector, Euler, Matrix
argv = sys.argv[sys.argv.index('--') + 1:]; ASSETS, OUT = argv[0], argv[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
lib = bpy.data.collections.new('lib')
HERE = os.path.dirname(os.path.abspath(__file__))
exec(compile(open(os.path.join(HERE, 'parts', 'p36_plants.py')).read(), 'p36_plants.py', 'exec'), globals())
col = bpy.data.collections.get('plants3d'); x = 0.0; n = 0
for o in col.objects:
    for k in range(2):
        c = o.copy(); c.matrix_world = Matrix.Translation((x, 3.0 * k, 0)) @ Matrix.Rotation(0.9 * k + 0.3 * n, 4, 'Z'); scn.collection.objects.link(c)
    x += 4.2; n += 1
# ground, sun, sky
bpy.ops.mesh.primitive_plane_add(size=200, location=(x / 2, 0, 0)); g = bpy.context.active_object
gm = bpy.data.materials.new('ground'); gm.use_nodes = True; gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.09, 0.08, 0.06, 1); g.data.materials.append(gm)
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 4.0; sun.angle = math.radians(1.0); sun.color = (1.0, 0.72, 0.45)
so = bpy.data.objects.new('sun', sun); scn.collection.objects.link(so); so.rotation_euler = Euler((math.radians(72), 0, math.radians(-125)))
w = bpy.data.worlds.new('w'); scn.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.35, 0.42, 0.6, 1); w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.7
cam = bpy.data.cameras.new('cam'); cam.lens = 28; co = bpy.data.objects.new('cam', cam); scn.collection.objects.link(co); scn.camera = co
co.location = (x / 2 - 2.1, -15.5, 2.2); look = Vector((x / 2 - 2.1, 1.5, 1.7)) - co.location; co.rotation_euler = look.to_track_quat('-Z', 'Y').to_euler()
scn.render.engine = 'CYCLES'; scn.cycles.samples = 48; scn.cycles.device = 'CPU'
try: scn.cycles.use_denoising = True
except Exception: pass
scn.render.resolution_x = 1800; scn.render.resolution_y = 640; scn.render.image_settings.file_format = 'JPEG'; scn.render.image_settings.quality = 90; scn.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print('PREVIEW written', OUT, [(o.name, len(o.data.polygons)) for o in col.objects], flush=True)
