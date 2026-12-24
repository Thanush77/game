"""SALTLINE: the cabin as a thing of its own (run in Blender: blender -b --python cabin.py -- MAKEHUMAN_FOLDER OUT [look]).
The cloud's own car (parts/p40_car.py) with a real driver (driver.py) in it; its light is worked out by Cycles inside the closed car (roof, pillars, glass, sun, sky, road, jungle on the right) and kept at
every corner. OUT/cabin.npz: the cabin that stands still, the steering wheel, the driver, and his arms for every angle of the wheel; OUT/*.png: how it looks."""
import bpy, os, sys, math, json, time
import numpy as np
from mathutils import Vector, Matrix, Euler
HERE = os.path.dirname(os.path.abspath(__file__)); a = sys.argv[sys.argv.index('--') + 1:]; MH, OUT = a[0], a[1]; LOOK = len(a) > 2; os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, HERE); import driver as D
bpy.ops.wm.read_factory_settings(use_empty=True); scn = bpy.context.scene
def mix(nt, fac, a, b, kind='RGBA'):
    n = nt.nodes.new('ShaderNodeMix'); n.data_type = kind; nt.links.new(fac, n.inputs[0]); nt.links.new(a, n.inputs[6]); nt.links.new(b, n.inputs[7]); return n.outputs[2]
YAW = 1.66          # (as the car stands on most of the kilometre, so that the sun comes from where it comes there)
g = dict(bpy=bpy, os=os, sys=sys, math=math, json=json, np=np, Vector=Vector, Matrix=Matrix, Euler=Euler, scn=scn, S={'car': {'pos': [0.0, 0.0, 0.0], 'yaw': 0.0}, 'sun': {'elev': 50}}, DAY=True, AREA_RUN=False, HERO=False, mix=mix, mark=lambda *k: None)
g['__file__'] = os.path.join(HERE, '..', 'bake.py')          # (the part finds the car's model from there)
exec(compile(open(os.path.join(HERE, '..', 'parts', 'p40_car.py')).read(), 'p40_car.py', 'exec'), g); car = [o for o in g['car_objs']]; print('CABIN car', len(car), 'objects', flush=True)
for o in list(car):
    if o.name.startswith('driver_'): car.remove(o); bpy.data.objects.remove(o)
bpy.context.view_layer.update()
def mat(name, col, rough=0.6, metal=0.0, coat=0.0, sheen=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = m.node_tree.nodes['Principled BSDF']; p.inputs['Base Color'].default_value = (*col, 1); p.inputs['Roughness'].default_value = rough; p.inputs['Metallic'].default_value = metal; p.inputs['Coat Weight'].default_value = coat; p.inputs['Sheen Weight'].default_value = sheen; return m
BLUE, WHITE, DARK, RED = (0.012, 0.035, 0.14), (0.62, 0.62, 0.60), (0.018, 0.018, 0.021), (0.36, 0.012, 0.012)
M = {'suit': mat('dr_suit', BLUE, .82, sheen=.25), 'white': mat('dr_white', WHITE, .8), 'glove': mat('dr_glove', DARK, .7), 'gred': mat('dr_gred', RED, .7), 'boot': mat('dr_boot', DARK, .55), 'belt': mat('dr_belt', RED, .55), 'buckle': mat('dr_buckle', (.5, .5, .5), .3, 1.0),
     'shell': mat('dr_shell', (0.70, 0.71, 0.72), .22, coat=1), 'stripe': mat('dr_stripe', BLUE, .22, coat=1), 'visor': mat('dr_visor', (0.004, 0.005, 0.008), .05, coat=1), 'seal': mat('dr_seal', (0.01, 0.01, 0.01), .6), 'hans': mat('dr_hans', (0.012, 0.012, 0.013), .35, coat=.6), 'skin': mat('dr_cloth', (0.03, 0.03, 0.033), .9)}
def mesh(name, V, F, mats, which):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], [list(f) for f in F]); [me.materials.append(M[k]) for k in mats]; me.polygons.foreach_set('material_index', np.asarray(which, np.int32)); me.polygons.foreach_set('use_smooth', np.ones(len(F), bool)); me.update()
    o = bpy.data.objects.new(name, me); scn.collection.objects.link(o); return o
B = D.Body(MH); V, R, H = D.seat(B, 0.0); use = B.use; back = -np.ones(len(V), int); back[use] = np.arange(len(use)); F = [[back[i] for i in f] for f in B.faces]; rest = B.rest[use]
print('DRIVER places', {k: np.round(H[k], 3).tolist() for k in ('head', 'wrist.L', 'wrist.R', 'foot.L', 'lowerarm01.L', 'lowerleg01.L') if k in H}, flush=True)
# what he wears, by the bone that moves each point
W = B.W[use]; names = B.names; grp = lambda f: W[:, [i for i, n in enumerate(names) if f(n)]].sum(1)
hand = grp(lambda n: n.startswith(('wrist', 'finger', 'metacarpal'))); foot = grp(lambda n: n.startswith(('foot', 'toe'))); head = grp(lambda n: n.startswith(('head', 'jaw', 'eye', 'tongue', 'oris', 'orbicular', 'levator', 'special', 'temporalis', 'risorius', 'oculi', 'neck03', 'neck02')))
def normals(V, F):
    n = np.zeros_like(V); T = np.array([[f[0], f[1], f[2]] for f in F] + [[f[0], f[2], f[3]] for f in F if len(f) > 3]); c = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    for k in range(3): np.add.at(n, T[:, k], c)
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)
E = np.unique(np.sort(np.array([[f[i], f[(i + 1) % len(f)]] for f in F for i in range(len(f))]), 1), axis=0); deg = np.bincount(E.ravel(), minlength=len(rest))[:, None]
def calm(V, w, n):          # neighbours drawn together where w says so: toes and bare anatomy become boot and cloth
    for _ in range(n):
        s = np.zeros_like(V); np.add.at(s, E[:, 0], V[E[:, 1]]); np.add.at(s, E[:, 1], V[E[:, 0]]); V = V + w[:, None] * (s / np.maximum(deg, 1) - V) * 0.6
    return V
rng = np.random.default_rng(5); waves = [(rng.normal(size=3) * f, rng.uniform(0, 6.28), a) for f, a in ((22, .0032), (31, .0026), (47, .0018), (63, .0011)) for _ in range(4)]
fold = sum(a * np.sin(rest @ k + p) for k, p, a in waves); limbw = 1 - np.clip(hand + foot + head, 0, 1)
def dressed(Vall):          # the clothes over the body in this pose
    P = calm(Vall[use], np.clip(foot * 1.0 + 0.45 * limbw + 0.10 * hand, 0, 1), 7); N = normals(P, F); return P + N * (0.013 * limbw + 0.0035 * hand + 0.008 * foot + fold * limbw)[:, None]
P0 = dressed(V); fc = np.array([rest[f].mean(0) for f in F]); fh, ff, fd = (np.array([w[f].mean() for f in F]) for w in (hand, foot, head)); mats = ['suit', 'white', 'glove', 'gred', 'boot', 'skin']
tall = rest[:, 2].max(); which = np.zeros(len(F), int); side = np.abs(fc[:, 1]); armline = (np.abs(fc[:, 2] - np.interp(side, [0.0, 0.2, 0.75], [tall * .81, tall * .80, tall * .62])) < 0.022) & (side > 0.17); which[armline] = 1          # (white: down the arms, across the chest, down the legs' outer side)
which[(np.abs(fc[:, 2] - tall * 0.74) < 0.020) & (side < 0.20)] = 1; which[(fc[:, 2] < tall * 0.48) & (side > 0.155) & (fd < .5)] = 1
which[fh > .5] = 2; which[(fh > .5) & (rng.uniform(size=len(F)) < 0)] = 3; which[ff > .5] = 4; which[fd > .4] = 5
keep = [i for i in range(len(F)) if fd[i] < 0.93]; body = mesh('dr_body', P0, [F[i] for i in keep], mats, which[keep])
# the helmet round the head's middle; the collar of the head restraint; belts
hc = H['head'] + R['head'] @ np.array([0.022, 0.0, 0.088]); hp, hf, hk = D.helmet(); hw = R['head'] @ D.rot([0, 1, 0], math.radians(2)); el = hp / np.linalg.norm(hp, axis=1, keepdims=True); hfc = np.array([el[f].mean(0) for f in hf])
stripe = (hk == 0) & (((np.abs(hfc[:, 1]) < .17) & (hfc[:, 2] > .15)) | (np.abs(hfc[:, 2] + 0.50 - 0.2 * hfc[:, 0]) < .055)); hk = np.where(stripe, 4, hk); helmet = mesh('dr_helmet', hp @ hw.T + hc, hf, ['shell', 'visor', 'seal', 'seal', 'stripe'], hk)
print('DRIVER helmet top z %.3f front x %.3f' % ((hp @ hw.T + hc)[:, 2].max(), (hp @ hw.T + hc)[:, 0].max()), flush=True)
def tube(name, pts, r, m, n=12, flat=None):
    pts = np.array(pts, float); V, F = [], []
    for i, p in enumerate(pts):
        t = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]; t /= np.linalg.norm(t); u = np.cross(t, [0, 0, 1.0]); u = u / np.linalg.norm(u) if np.linalg.norm(u) > .1 else np.array([0, 1.0, 0]); w = np.cross(t, u)
        for k in range(n): a_ = 2 * math.pi * k / n; V.append(p + u * math.cos(a_) * r + w * math.sin(a_) * (flat or r))
    for i in range(len(pts) - 1):
        for k in range(n): F.append([i * n + k, (i + 1) * n + k, (i + 1) * n + (k + 1) % n, i * n + (k + 1) % n])
    return mesh(name, V, F, [m], [0] * len(F))
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
from mathutils.bvhtree import BVHTree
tree = BVHTree.FromObject(body, dg); up = R[[n for n in B.order if n.startswith('spine01')][0]] @ np.array([0, 0, 1.0]); fwd = R['spine01'] @ np.array([1.0, 0, 0])
def on(p, off=0.004):          # the clothes' surface before this point
    h = tree.ray_cast(Vector(p + fwd * 0.5), Vector(-fwd)); return (np.array(h[0]) + fwd * off) if h[0] else p
sh = H['spine01'] if 'spine01' in H else H['neck01']; nk = H['neck01']; lap = np.array([0.70, 0.0, 0.36]); objs = [body, helmet]
def strap(name, path, wide, m='belt'):
    V, F = [], []; path = np.array(path)
    for i, p in enumerate(path):
        t = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]; t /= np.linalg.norm(t); s = np.cross(t, fwd); s /= np.linalg.norm(s); V += [p - s * wide / 2, p + s * wide / 2]
    F = [[2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2] for i in range(len(path) - 1)]; return mesh(name, V, F, [m], [0] * len(F))
buck = on(np.array([0.585, 0, 0.37]))
for sg in (1, -1):
    top = nk + np.array([-0.03, sg * 0.085, -0.02]); pts = [top - up * 0.02 - fwd * 0.12 + np.array([0, 0, .05])] + [on(top + (buck + np.array([0, sg * .03, 0]) - top) * k) for k in np.linspace(0.04, 1, 22)]; objs.append(strap('dr_belt', pts, 0.055))
    hipp = np.array([0.50, sg * 0.21, 0.24]); objs.append(strap('dr_lap', [hipp] + [on(hipp + (buck - hipp) * k) for k in np.linspace(.15, 1, 12)], 0.05))
o = tube('dr_buckle', [buck - fwd * .004, buck + fwd * .016], 0.034, 'buckle', 20); objs.append(o)
col = [nk + R['spine01'] @ np.array([-0.055 * math.cos(q) + 0.005, 0.105 * math.sin(q), 0.035 + 0.02 * math.cos(q)]) for q in np.linspace(-2.2, 2.2, 22)]; objs.append(tube('dr_hans', col, 0.02, 'hans', 12, 0.013))
# ---- the light: the sun and sky of the kilometre, the road, the jungle's wall on the right, the sea on the left
rig = g['rig']; turn = Matrix.Rotation(YAW, 4, 'Z')
for o in objs: o.parent = rig; o.matrix_parent_inverse = rig.matrix_world.inverted()
rig.matrix_world = turn @ rig.matrix_world; bpy.context.view_layer.update()
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); scn.collection.objects.link(sun); sun.data.energy = 4.4; sun.data.angle = 0.0093; sun.data.color = (1.0, 0.95, 0.87); sun.rotation_euler = Vector((0.37489, -0.55580, -0.74198)).to_track_quat('-Z', 'Y').to_euler()
wd = bpy.data.worlds.new('w'); scn.world = wd; wd.use_nodes = True; nt = wd.node_tree; bg = nt.nodes['Background']; sky = nt.nodes.new('ShaderNodeTexSky'); sky.sky_type = 'NISHITA'; sky.sun_disc = False; sky.sun_elevation = math.radians(47.9); sky.sun_rotation = math.radians(-34); nt.links.new(sky.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 0.22
def slab(name, c, s, col): bpy.ops.mesh.primitive_cube_add(size=1, location=c); q = bpy.context.object; q.scale = s; q.name = name; M[name] = mat(name, col, .9); q.data.materials.append(M[name]); return q
slab('road', (0, 0, -0.5), (300, 300, 1), (0.11, 0.11, 0.115)); q = slab('jungle', turn @ Vector((0, -11, 4)), (200, 4, 9), (0.03, 0.055, 0.015)); q.rotation_euler = (0, 0, YAW)
scn.render.engine = 'CYCLES'; scn.cycles.device = 'CPU'; scn.cycles.samples = 48; scn.cycles.use_denoising = True; scn.cycles.max_bounces = 8; scn.cycles.transparent_max_bounces = 24; scn.view_settings.view_transform = 'Khronos PBR Neutral'; scn.view_settings.look = 'None'; scn.view_settings.exposure = -0.3
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); scn.collection.objects.link(cam); scn.camera = cam
def shot(name, eye, at, lens, size=(1100, 700), hide=()):
    e = turn @ Vector(eye); q = (turn @ Vector(at)) - e; cam.location = e; cam.rotation_euler = q.to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens; scn.render.resolution_x, scn.render.resolution_y = size
    for o in hide: o.hide_render = True
    scn.render.filepath = os.path.join(OUT, name + '.png'); t = time.time(); bpy.ops.render.render(write_still=True); print('LOOK', name, round(time.time() - t), 's', flush=True)
    for o in hide: o.hide_render = False
shell = [o for o in car if not o.name.startswith('Interior')]
if LOOK:
    shot('driver-front', (3.0, 0.7, 1.35), (0.55, 0, 0.62), 60, hide=shell); shot('driver-side', (0.62, 2.6, 0.95), (0.62, 0, 0.55), 50, hide=shell); shot('driver-hands', (1.55, 0.35, 1.05), (0.80, 0, 0.62), 50, hide=shell); shot('car-front', (5.6, 0.6, 1.7), (0.6, 0, 0.7), 60); shot('car-side', (1.2, 4.6, 1.5), (0.5, 0, 0.7), 50)
np.savez_compressed(os.path.join(OUT, 'pose.npz'), P0=P0, which=which, F=np.array([f if len(f) == 4 else f + [f[-1]] for f in F])); print('DONE cabin', flush=True)
