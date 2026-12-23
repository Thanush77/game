# SALTLINE bake part: runs inside bake.py's namespace. Owner: setting the scanned plants and rocks out for the frames rendered here.
# A scanned model file often holds several plants side by side (shrub_03 four, calathea five, grass_medium_01 seventeen). Instancing
# the whole file at every place put all of them there, metres apart: one landed in the road (seen 22 December). Here each place
# gets ONE plant of the file, turned about its own foot. The playable export (p90_area.py) has always done it this way.
if not AREA_RUN:
    def _one_plant_collections(m, coll):
        out = []
        for k, grp in enumerate(plant_variants(list(coll.all_objects))):
            ws = [o.matrix_world @ Vector(b) for o in grp for b in o.bound_box]
            cx = (min(w.x for w in ws) + max(w.x for w in ws)) / 2; cy = (min(w.y for w in ws) + max(w.y for w in ws)) / 2; z0 = min(w.z for w in ws)
            c = bpy.data.collections.new('v_%s_%d' % (m, k))
            for o in grp:
                mw = o.matrix_world.copy(); o.parent = None; mw.translation = mw.translation - Vector((cx, cy, z0)); o.matrix_world = mw
                for uc in list(o.users_collection): uc.objects.unlink(o)
                c.objects.link(o)
            lib.children.link(c); out.append(c)
        return out
    bpy.context.view_layer.update()
    for m, pts in by.items():
        try:
            vs = _one_plant_collections(m, protos[m])
        except Exception:
            import traceback; traceback.print_exc(); vs = []
        if not vs: scatter_points(m, protos[m], pts); continue
        for k, c in enumerate(vs):
            sub = [p for j, p in enumerate(pts) if ((int(abs(p[0]) * 31 + abs(p[1]) * 17) if S.get('far') else j * 7 + int(abs(p[0]) * 13))) % len(vs) == k]
            if sub: scatter_points('%s_%d' % (m, k), c, sub)
        print('PLACE', m, len(pts), 'places,', len(vs), 'plants in the file', flush=True)
    # the modelled banana plants and taro clumps (p36_plants.py): they were only in the playable export
    try:
        kinds = {}
        for o in _pc3.objects: kinds.setdefault(o.name.rsplit('_', 1)[0], []).append(o)
        for kind, objs in kinds.items():
            for k, o in enumerate(objs):
                c = bpy.data.collections.new('v3d_%s_%d' % (kind, k)); c.objects.link(o); lib.children.link(c)
                sub = [(p['x'], p['y'], p['z'] - 0.03, p['r'], p['s']) for j, p in enumerate(S.get('plants', [])) if p['k'] == kind and (int(abs(p['x']) * 31 + abs(p['y']) * 17) if S.get('far') else j) % len(objs) == k]
                if sub: scatter_points('plant3d_%s_%d' % (kind, k), c, sub)
        for mt in bpy.data.materials:
            if mt.name.startswith(('banana', 'taro', 'leaf', 'fern', 'flower')): leafy(mt)
        print('PLACE plants3d', len(S.get('plants', [])), flush=True)
    except Exception:
        import traceback; traceback.print_exc()
    # the power line's wires (the game draws its own between the poles): three, hanging in a shallow curve from pole to pole
    try:
        P_ = [p for p in S.get('poles', [])]
        if len(P_) > 1:
            cu = bpy.data.curves.new('wires', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.009; cu.bevel_resolution = 1
            for a_, b_ in zip(P_[:-1], P_[1:]):
                if math.hypot(b_[0] - a_[0], b_[1] - a_[1]) > 70: continue
                for off, top in ((-0.75, 9.15), (0.0, 9.15), (0.75, 9.15)):
                    sp = cu.splines.new('POLY'); sp.points.add(12)
                    for k in range(13):
                        t = k / 12.0; ya = a_[3]; yb = b_[3]
                        ax = a_[0] - math.sin(ya) * off; ay = a_[1] + math.cos(ya) * off; bx = b_[0] - math.sin(yb) * off; by_ = b_[1] + math.cos(yb) * off
                        z = (a_[2] + (b_[2] - a_[2]) * t) + top - 0.9 * 4 * t * (1 - t)
                        sp.points[k].co = (ax + (bx - ax) * t, ay + (by_ - ay) * t, z, 1)
            wm = bpy.data.materials.new('wire'); wm.use_nodes = True; wb = wm.node_tree.nodes['Principled BSDF']; wb.inputs['Base Color'].default_value = (0.02, 0.02, 0.02, 1); wb.inputs['Roughness'].default_value = 0.6
            wo = bpy.data.objects.new('wires', cu); wo.data.materials.append(wm); scn.collection.objects.link(wo)
    except Exception:
        import traceback; traceback.print_exc()
mark('place')
