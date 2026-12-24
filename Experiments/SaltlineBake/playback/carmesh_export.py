"""SALTLINE: the cloud's own car as it stands in the pictures, every triangle of it (run inside Blender: blender -b --python carmesh_export.py -- OUT.npz).
Runs parts/p40_car.py by itself, without the road. P: corners (triangles, 3, 3) in the car's own axes (x ahead, y left, z up, metres), N: their normals, mat, obj: which material and
which object each belongs to, matnames, objnames. playback/carmesh.py makes the phone's mesh of it."""
import bpy, os, sys, math, json
import numpy as np
from mathutils import Vector, Matrix, Euler
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.read_factory_settings(use_empty=True); scn = bpy.context.scene
def mix(nt, fac, a, b, kind='RGBA'):
    n = nt.nodes.new('ShaderNodeMix'); n.data_type = kind; nt.links.new(fac, n.inputs[0]); nt.links.new(a, n.inputs[6]); nt.links.new(b, n.inputs[7]); return n.outputs[2]
g = dict(bpy=bpy, os=os, sys=sys, math=math, json=json, np=np, Vector=Vector, Matrix=Matrix, Euler=Euler, scn=scn, S={'car': {'pos': [0.0, 0.0, 0.0], 'yaw': 0.0}, 'sun': {'elev': 50}}, DAY=True, AREA_RUN=False, HERO=False, mix=mix, mark=lambda k: print('STEP', k, flush=True), __file__=os.path.join(HERE, '..', 'bake.py'), __name__='bake')
exec(compile(open(os.path.join(HERE, '..', 'parts', 'p40_car.py')).read(), 'p40_car.py', 'exec'), g)
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); P, N, M, O = [], [], [], []; mats, objs = [], []
for o in g['car_objs']:
    if o.type != 'MESH': continue
    e = o.evaluated_get(dg); me = e.to_mesh(); me.calc_loop_triangles(); n = len(me.loop_triangles)
    if not n: e.to_mesh_clear(); continue
    W = np.array(o.matrix_world); co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]
    lt = np.empty(n * 3, np.int64); me.loop_triangles.foreach_get('vertices', lt); ll = np.empty(n * 3, np.int64); me.loop_triangles.foreach_get('loops', ll); mi = np.empty(n, np.int64); me.loop_triangles.foreach_get('material_index', mi)
    cn = np.empty(len(me.loops) * 3); me.corner_normals.foreach_get('vector', cn); cn = cn.reshape(-1, 3) @ np.linalg.inv(W[:3, :3]); cn /= np.linalg.norm(cn, axis=1, keepdims=True) + 1e-12
    names = [m.name if m else '-' for m in me.materials] or ['-']; ix = []
    for k in names:
        if k not in mats: mats.append(k)
        ix.append(mats.index(k))
    P.append(co[lt].reshape(-1, 3, 3)); N.append(cn[ll].reshape(-1, 3, 3)); M.append(np.array(ix)[np.minimum(mi, len(ix) - 1)]); O.append(np.full(n, len(objs))); objs.append(o.name); e.to_mesh_clear()
P, N, M, O = [np.concatenate(a) for a in (P, N, M, O)]          # (with yaw 0 the rig already looks along +x, y to the left)
np.savez_compressed(OUT, P=P.astype(np.float32), N=N.astype(np.float32), mat=M.astype(np.int16), obj=O.astype(np.int16), matnames=np.array(mats), objnames=np.array(objs)); print('CARMESH', len(P), 'triangles', len(objs), 'objects', P.reshape(-1, 3).min(0), P.reshape(-1, 3).max(0), flush=True)
