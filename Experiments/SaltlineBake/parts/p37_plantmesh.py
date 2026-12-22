# SALTLINE bake part: runs inside bake.py's namespace (bpy, math, Vector, Matrix ...). Functions only.
# Owner: the scanned plants as real geometry near the road. A plant's picture on flat cards looks flat from a moving car;
# its own leaves, each a small surface with its own baked light, do not. plant_mesh() turns one plant of a scanned model
# into a single mesh the level can carry: joined, stood on the origin, its leaf materials named so the export cuts them
# out by their alpha, its pictures no larger than needed, and thinned to a triangle budget in the way that suits it:
#   'full'      as scanned
#   'collapse'  edges collapsed (plants made of a few large leaves, each many triangles: the leaves keep their shape)
#   'quads'     every leaf piece (a twig of leaves drawn on a bent strip of ~24 triangles) becomes one flat four-cornered face
#               showing the same picture; if there are more pieces than the budget, some are left out and the rest grown to
#               cover for them; wood (trunk, limbs) is collapsed separately. Collapsing a tree whole leaves a bare trunk.
import numpy as _np


def _arrays(me):
    me.calc_loop_triangles()
    nt = len(me.loop_triangles); nv = len(me.vertices); nl = len(me.loops)
    tv = _np.empty(nt * 3, _np.int32); me.loop_triangles.foreach_get('vertices', tv); tv = tv.reshape(-1, 3)
    tl = _np.empty(nt * 3, _np.int32); me.loop_triangles.foreach_get('loops', tl); tl = tl.reshape(-1, 3)
    tm = _np.empty(nt, _np.int32); me.loop_triangles.foreach_get('material_index', tm)
    co = _np.empty(nv * 3, _np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    uv = _np.zeros((nl, 2), _np.float32)
    if me.uv_layers.active is not None:
        a = _np.empty(nl * 2, _np.float32); me.uv_layers.active.data.foreach_get('uv', a); uv = a.reshape(-1, 2)
    return tv, tl, tm, co, uv


def _build(name, co, faces, sizes, fuv, fmat, materials):
    """A mesh from arrays: corner indices `faces` (flat), `sizes` corners a face, a UV a corner, a material a face."""
    me = bpy.data.meshes.new(name); me.vertices.add(len(co)); me.vertices.foreach_set('co', _np.ascontiguousarray(co, _np.float32).ravel())
    me.loops.add(len(faces)); me.loops.foreach_set('vertex_index', _np.ascontiguousarray(faces, _np.int32))
    starts = _np.zeros(len(sizes), _np.int32); starts[1:] = _np.cumsum(sizes)[:-1]
    me.polygons.add(len(sizes)); me.polygons.foreach_set('loop_start', starts)
    try: me.polygons.foreach_set('loop_total', _np.ascontiguousarray(sizes, _np.int32))
    except Exception: pass
    me.polygons.foreach_set('material_index', _np.ascontiguousarray(fmat, _np.int32))
    ul = me.uv_layers.new(name='UVMap'); ul.data.foreach_set('uv', _np.ascontiguousarray(fuv, _np.float32).ravel())
    for m in materials: me.materials.append(m)
    me.update(calc_edges=True); me.validate(verbose=False)
    return me


def _pieces(tv, nv):
    """Which connected piece each corner of the triangles `tv` belongs to (labels 0..K-1, a triangle each), and K."""
    lab = _np.arange(nv, dtype=_np.int64); e0 = _np.concatenate([tv[:, 0], tv[:, 1]]); e1 = _np.concatenate([tv[:, 1], tv[:, 2]])
    for _ in range(200):
        m = _np.minimum(lab[e0], lab[e1]); new = lab.copy(); _np.minimum.at(new, e0, m); _np.minimum.at(new, e1, m)
        while True:
            j = new[new]
            if _np.array_equal(j, new): break
            new = j
        if _np.array_equal(new, lab): break
        lab = new
    ids, inv = _np.unique(lab[tv[:, 0]], return_inverse=True)
    return inv, len(ids)


def _collapse(ob, target, passes=3):
    for _pass in range(passes):
        now = sum(len(q.vertices) - 2 for q in ob.data.polygons)
        if now <= target * 1.25: break
        md = ob.modifiers.new('dec', 'DECIMATE'); md.ratio = max(0.004, target / now); md.use_collapse_triangulate = True
        bpy.context.view_layer.update()
        me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())); ob.modifiers.clear()
        old = ob.data; ob.data = me2; bpy.data.meshes.remove(old)


def plant_mesh(objs, name, mode='collapse', target=3000, wood=6000, grow=2.0, picture_max=1024, seed=7):
    """One mesh object for one plant (kept out of the scene), or None. `objs`: the model's mesh objects for this plant.
    target: triangles (collapse) or leaf pieces kept (quads); wood: triangles for trunk and limbs (quads); grow: the most a kept
    piece may be enlarged to cover for those left out."""
    parts_ = []
    for o in objs:
        if o.type != 'MESH': continue
        c = o.copy(); c.data = o.data.copy(); W_ = o.matrix_world.copy(); c.parent = None; c.matrix_world = W_
        bpy.context.scene.collection.objects.link(c); parts_.append(c)
    if not parts_: return None
    if len(parts_) > 1:
        with bpy.context.temp_override(active_object=parts_[0], selected_editable_objects=parts_, selected_objects=parts_):
            bpy.ops.object.join()
    ob = parts_[0]; ob.data.transform(ob.matrix_world); ob.matrix_world = Matrix.Identity(4)
    co0 = _np.empty(len(ob.data.vertices) * 3, _np.float32); ob.data.vertices.foreach_get('co', co0); co0 = co0.reshape(-1, 3)
    lo = co0.min(0); hi = co0.max(0)
    ob.data.transform(Matrix.Translation((-(float(lo[0]) + float(hi[0])) / 2, -(float(lo[1]) + float(hi[1])) / 2, -float(lo[2]))))
    # leaf materials: cut out by their picture's alpha (the export looks for 'leaf' in the name); pictures no larger than needed
    leaf_slots = []
    for k, slot in enumerate(ob.material_slots):
        m = slot.material
        if m is None or not m.use_nodes: continue
        bsdf = next((n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled'), None)
        cut = bool(bsdf and bsdf.inputs['Alpha'].is_linked)
        if cut and 'leaf' not in m.name and 'frond' not in m.name: m.name = 'leaf_' + m.name
        if cut or 'leaf' in m.name or 'frond' in m.name: leaf_slots.append(k)
        for n in m.node_tree.nodes:
            if n.bl_idname == 'ShaderNodeTexImage' and n.image is not None and max(n.image.size) > picture_max:
                w, h = n.image.size; s = picture_max / max(w, h)
                try: n.image.scale(max(1, int(w * s)), max(1, int(h * s)))
                except Exception: pass
    before = sum(len(q.vertices) - 2 for q in ob.data.polygons); note = mode
    if mode == 'collapse':
        _collapse(ob, target)
    elif mode == 'quads' and leaf_slots:
        tv, tl, tm, co, uv = _arrays(ob.data); mats = [s.material for s in ob.material_slots]
        isleaf = _np.isin(tm, leaf_slots); tvl = tv[isleaf]; tll = tl[isleaf]; tml = tm[isleaf]
        pid, K = _pieces(tvl, len(co))
        # each piece: the four corners of its picture (the corners nearest the corners of the box round its UVs)
        p3 = _np.repeat(pid, 3); c_uv = uv[tll.ravel()]; c_v = tvl.ravel()
        order = _np.argsort(p3, kind='stable'); p3 = p3[order]; c_uv = c_uv[order]; c_v = c_v[order]
        starts = _np.concatenate([[0], _np.nonzero(_np.diff(p3))[0] + 1])
        u0 = _np.minimum.reduceat(c_uv[:, 0], starts); u1 = _np.maximum.reduceat(c_uv[:, 0], starts)
        v0 = _np.minimum.reduceat(c_uv[:, 1], starts); v1 = _np.maximum.reduceat(c_uv[:, 1], starts)
        Q = _np.zeros((K, 4, 3), _np.float32); QU = _np.zeros((K, 4, 2), _np.float32)
        for c, (cu, cv) in enumerate(((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            score = (c_uv[:, 0] - cu[p3]) ** 2 + (c_uv[:, 1] - cv[p3]) ** 2
            first = _np.lexsort((score, p3))[starts]
            Q[:, c] = co[c_v[first]]; QU[:, c] = c_uv[first]
        pmat = tml[_np.unique(pid, return_index=True)[1]]
        # leave out pieces that are no picture at all (slivers), then those over the budget; the rest grow to cover
        d1 = Q[:, 2] - Q[:, 0]; d2 = Q[:, 3] - Q[:, 1]; area = 0.5 * _np.linalg.norm(_np.cross(d1, d2), axis=1)
        ok = area > max(1e-5, float(_np.median(area)) * 0.05); Q = Q[ok]; QU = QU[ok]; pmat = pmat[ok]; K2 = len(Q)
        rng = _np.random.default_rng(seed); f = 1.0
        if K2 > target:
            keep = _np.sort(rng.choice(K2, target, replace=False)); f = min(grow, math.sqrt(K2 / target)); Q = Q[keep]; QU = QU[keep]; pmat = pmat[keep]
            mid = Q.mean(1, keepdims=True); Q = mid + (Q - mid) * f
        # the wood, collapsed on its own
        wv = tv[~isleaf]; wco = _np.zeros((0, 3), _np.float32); wfaces = _np.zeros(0, _np.int32); wuv = _np.zeros((0, 2), _np.float32); wmat = _np.zeros(0, _np.int32)
        if len(wv):
            used, remap = _np.unique(wv.ravel(), return_inverse=True)
            wme = _build(name + '_wood', co[used], remap.astype(_np.int32), _np.full(len(wv), 3, _np.int32), uv[tl[~isleaf].ravel()], tm[~isleaf], mats)
            wob = bpy.data.objects.new(name + '_wood', wme); bpy.context.scene.collection.objects.link(wob)
            _collapse(wob, wood, passes=4)
            tv2, tl2, tm2, co2, uv2 = _arrays(wob.data)
            wco = co2; wfaces = tv2.ravel().astype(_np.int32); wuv = uv2[tl2.ravel()]; wmat = tm2
            bpy.data.objects.remove(wob, do_unlink=True)
        nq = len(Q); qfaces = _np.arange(nq * 4, dtype=_np.int32) + len(wco)
        me = _build(name, _np.concatenate([wco, Q.reshape(-1, 3)]), _np.concatenate([wfaces, qfaces]),
                    _np.concatenate([_np.full(len(wmat), 3, _np.int32), _np.full(nq, 4, _np.int32)]),
                    _np.concatenate([wuv, QU.reshape(-1, 2)]), _np.concatenate([wmat, pmat]), mats)
        old = ob.data; ob.data = me; bpy.data.meshes.remove(old)
        note = 'quads: %d leaf pieces -> %d kept, grown x%.2f; wood %d -> %d triangles' % (K, nq, f, len(wv), len(wmat))
    for q in ob.data.polygons: q.use_smooth = True
    ob.name = name; bpy.context.scene.collection.objects.unlink(ob)
    after = sum(len(q.vertices) - 2 for q in ob.data.polygons)
    print('PLANT', name, 'triangles', before, '->', after, '|', note, '| size', [round(float(d), 2) for d in ob.dimensions], '|',
          [(s.material.name if s.material else None) for s in ob.material_slots], flush=True)
    return ob


# how each scanned model is carried as real geometry: (mode, target, wood triangles, grow)
PLANT_MODES = {
    # (budgets from the close preview of 22 December and from how many stand within reach of the road: a file's four ferns or
    #  five calatheas go down together at every place, so each must be cheap)
    'fern_02': ('collapse', 320, 0, 1.0), 'shrub_03': ('collapse', 260, 0, 1.0),
    'shrub_01': ('quads', 600, 1500, 1.5), 'shrub_02': ('quads', 700, 2500, 1.5), 'shrub_04': ('quads', 600, 1500, 1.5),
    # (grass blades share one strip of picture: a four-cornered face a blade shows its neighbours as dark shards. Edges collapsed instead.)
    'grass_medium_01': ('collapse', 150, 0, 1.0), 'grass_medium_02': ('collapse', 150, 0, 1.0),
    'calathea_orbifolia_01': ('collapse', 450, 0, 1.0), 'anthurium_botany_01': ('collapse', 520, 0, 1.0), 'pachira_aquatica_01': ('collapse', 1800, 0, 1.0),
    # (trees from level build 18: lighter each, so that every tree a driver passes close to is real geometry, not a card)
    'island_tree_01': ('quads', 5200, 4200, 2.6), 'island_tree_02': ('quads', 5200, 4200, 2.6), 'island_tree_03': ('quads', 5200, 4200, 2.6),
    'tree_small_02': ('quads', 4600, 3600, 2.5),
}
# how deep each stands in the ground, as a part of its height (the scans of the island trees stand on a slab of their own rock)
PLANT_SINK = {'island_tree_01': 0.045, 'island_tree_02': 0.04, 'island_tree_03': 0.13, 'tree_small_02': 0.02, 'pachira_aquatica_01': 0.03}


def plant_variants(objs):
    """A scanned model file often holds several plants side by side (and sometimes lower-detail copies): each group of meshes
    whose footprints overlap is one plant; of copies named _LOD1, _LOD2... only the finest stays."""
    import re as _re
    objs = [o for o in objs if o.type == 'MESH']; groups = {}
    for o in objs:
        m_ = _re.match(r'(.*?)[_. -]?LOD(\d+)$', o.name, _re.I)
        groups.setdefault(m_.group(1) if m_ else o.name, []).append((int(m_.group(2)) if m_ else 0, o))
    keep = [sorted(g, key=lambda t: t[0])[0][1] for g in groups.values()]
    boxes = []
    for o in keep:
        ws = [o.matrix_world @ Vector(b) for b in o.bound_box]
        boxes.append((min(w.x for w in ws), min(w.y for w in ws), max(w.x for w in ws), max(w.y for w in ws)))
    par = list(range(len(keep)))
    def root(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    for i in range(len(keep)):
        for j in range(i + 1, len(keep)):
            a, b = boxes[i], boxes[j]
            if a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]: par[root(i)] = root(j)
    cl = {}
    for i, o in enumerate(keep): cl.setdefault(root(i), []).append(o)
    return sorted(cl.values(), key=lambda g: min(o.name for o in g))
