# SALTLINE bake part: runs inside bake.py's namespace (bpy, math, Vector, Matrix ...). Functions only.
# Owner: the scanned plants as real geometry near the road. A plant's picture on flat cards looks flat from a moving car;
# its own leaves, each a small surface with its own baked light, do not. plant_mesh() turns one plant of a scanned model
# into a single mesh the level can carry: joined, stood on the origin, its leaf materials named so the export cuts them
# out by their alpha, its pictures no larger than needed, and (if it has more triangles than the budget) thinned.
def plant_stats(ob):
    """Triangles, separate pieces (leaves, stems), and the triangles of a typical piece."""
    import bmesh
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.faces.ensure_lookup_table(); bm.verts.ensure_lookup_table()
    seen = set(); sizes = []
    for v in bm.verts:
        if v.index in seen: continue
        stack = [v]; seen.add(v.index); faces = set()
        while stack:
            a = stack.pop()
            for f in a.link_faces: faces.add(f.index)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b.index not in seen: seen.add(b.index); stack.append(b)
        sizes.append(sum(len(bm.faces[i].verts) - 2 for i in faces))
    tris = sum(len(f.verts) - 2 for f in bm.faces); bm.free(); sizes.sort()
    return tris, len(sizes), (sizes[len(sizes) // 2] if sizes else 0)


def plant_mesh(objs, target, name, picture_max=1024):
    """One mesh object for one plant (kept out of the scene), or None. `objs`: the model's mesh objects for this plant."""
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
    xs = [v.co.x for v in ob.data.vertices]; ys = [v.co.y for v in ob.data.vertices]; zs = [v.co.z for v in ob.data.vertices]
    ob.data.transform(Matrix.Translation((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, -min(zs))))
    # leaf materials: cut out by their picture's alpha (the export looks for 'leaf' in the name); pictures no larger than needed
    for slot in ob.material_slots:
        m = slot.material
        if m is None or not m.use_nodes: continue
        bsdf = next((n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled'), None)
        cut = bool(bsdf and bsdf.inputs['Alpha'].is_linked)
        if cut and 'leaf' not in m.name and 'frond' not in m.name: m.name = 'leaf_' + m.name
        for n in m.node_tree.nodes:
            if n.bl_idname == 'ShaderNodeTexImage' and n.image is not None and max(n.image.size) > picture_max:
                w, h = n.image.size; s = picture_max / max(w, h)
                try: n.image.scale(max(1, int(w * s)), max(1, int(h * s)))
                except Exception: pass
    before = plant_stats(ob)
    for _pass in range(3):
        now = sum(len(q.vertices) - 2 for q in ob.data.polygons)
        if now <= target * 1.25: break
        md = ob.modifiers.new('dec', 'DECIMATE'); md.ratio = max(0.01, target / now); md.use_collapse_triangulate = True
        bpy.context.view_layer.update()
        me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())); ob.modifiers.clear()
        old = ob.data; ob.data = me2; bpy.data.meshes.remove(old)
    for q in ob.data.polygons: q.use_smooth = True
    ob.name = name; bpy.context.scene.collection.objects.unlink(ob)
    after = plant_stats(ob)
    print('PLANT', name, 'triangles', before[0], '->', after[0], '| pieces', before[1], '->', after[1], '| typical piece', before[2], 'triangles |',
          [(s.material.name if s.material else None) for s in ob.material_slots], flush=True)
    return ob
