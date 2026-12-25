# SALTLINE bake part: runs inside bake.py's namespace. Only with AREA=1 (the JSNOW area export); otherwise it does nothing.
# Turns the built stretch into what JSNOW's scene_bake.py / surface_bake.py take (Experiments/ProvingGround/world):
#   AREA_OUT/area.gltf (+ .bin, textures)   metres, +Y up; every material a base-colour texture (alpha MASK for foliage cards)
#   AREA_OUT/route.json, area.json          the drive line (right-hand lane) and the light / settings
#   AREA_OUT/sky.jpg, sky.json              the far world as a 360-degree backdrop: sunset sky, clouds, sun, mountains, town, open sea
# Near geometry stays real geometry with its own colours baked from the scanned materials; light is baked later by surface_bake.py.
# The car is not exported: the engine draws it live.
LOOK_SCENE = (os.environ.get('LOOK') == '1') and os.environ.get('AREA') != '1'      # a rendered frame only: the road's furniture is built (5b to 5d), nothing is baked or exported
if os.environ.get('AREA') == '1' or LOOK_SCENE:
    import json as _json, bmesh, numpy as np
    from mathutils import Matrix
    from mathutils import kdtree as _kd
    AO = os.environ.get('AREA_OUT', os.path.join(OUT, 'area')); os.makedirs(os.path.join(AO, 'tex'), exist_ok=True)
    TA = {}; _t0 = time.time()
    def _tick(k):
        TA[k] = round(time.time() - _t0, 1); print('AREA', k, TA[k], flush=True)

    # ---------------------------------------------------------------- route (map axes), and a k-d tree for "how far from the road"
    R = S['route']; kd = _kd.KDTree(len(R))
    for i, r in enumerate(R): kd.insert((r[0], r[1], 0.0), i)
    kd.balance()
    def road_dist(x, y): return kd.find((x, y, 0.0))[2]
    def road_side(x, y):
        """Signed metres from the road's centre line, + to the left of travel (the rails stand at 5.6), and the left direction there."""
        r_ = R[kd.find((x, y, 0.0))[1]]; lx_, ly_ = -math.sin(r_[3]), math.cos(r_[3])        # the route is the right-hand lane, 1.8 m right of the centre
        return (x - r_[0]) * lx_ + (y - r_[1]) * ly_ - 1.8, lx_, ly_
    mid = R[len(R) // 2]

    near = [terrain, road, rail] + [o for o in scn.objects if o.name.startswith(('pts_', 'post', 'life_'))]      # (life_: people's things along the road, parts/p41_life.py)
    def set_render(objs, on):
        for o in objs:
            o.hide_render = not on

    LOOKF = LOOK_SCENE
    if not LOOKF:
        # ---------------------------------------------------------------- 1. the backdrop: a 360-degree render of everything far away
        try:
            cd = bpy.data.cameras.new('pano'); cd.type = 'PANO'
            try: cd.panorama_type = 'EQUIRECTANGULAR'
            except Exception: cd.cycles.panorama_type = 'EQUIRECTANGULAR'
            cd.clip_start = 0.1; cd.clip_end = 90000
            # only the band of the sky a driver ever sees (15 degrees below the horizon to 75 above), at 22.8 pixels a degree: the
            # same memory as the whole sphere at 17, and the clouds and ranges sharper on the phone's screen
            BAND = (-15.0, 75.0)
            try:
                for nm_, v_ in (('latitude_min', math.radians(BAND[0])), ('latitude_max', math.radians(BAND[1]))):
                    try: setattr(cd, nm_, v_)
                    except Exception: setattr(cd.cycles, nm_, v_)
            except Exception:
                import traceback; traceback.print_exc(); BAND = None
            pc = bpy.data.objects.new('pano', cd); scn.collection.objects.link(pc)
            pc.location = (mid[0], mid[1], mid[2] + 1.0); pc.rotation_euler = (math.pi / 2, 0, 0)        # level, facing +Y (north)
            keep_cam = scn.camera; scn.camera = pc
            far_names = ('far_mountains', 'pts_town', 'Sphere', 'Plane')                 # mountains, town lights, sun disc, cloud deck, sea
            hidden = [o for o in scn.objects if o.type in ('MESH', 'CURVE', 'EMPTY') and not o.name.startswith(far_names)]
            set_render(hidden, False)
            r_ = scn.render; old = (r_.resolution_x, r_.resolution_y, scn.cycles.samples)
            r_.resolution_x, r_.resolution_y = (8192, 2048) if BAND else (6144, 3072); scn.cycles.samples = int(os.environ.get('PANO_SPP', '24')); r_.resolution_percentage = 100
            r_.image_settings.file_format = 'JPEG'; r_.image_settings.quality = 92; r_.filepath = os.path.join(AO, 'sky.jpg')
            # exposed for the sky, as a camera pointed at a sunset is: the clouds keep their shapes and colour right up to the sun
            # (at the scene's own exposure the photographed sky washed out to white round the sun)
            keep_exp = scn.view_settings.exposure; scn.view_settings.exposure = float(os.environ.get('PANO_EXPOSURE', '-0.2' if DAY else '-1.3'))
            bpy.ops.render.render(write_still=True); scn.view_settings.exposure = keep_exp
            # the same far world once more, small and in linear light, the whole sphere: the level's sky light for the light bake
            # (scene_bake.py sky_emitter). A wall facing the sunset is then lit by the sunset, not by one flat sky colour.
            try:
                cd2 = bpy.data.cameras.new('pano_light'); cd2.type = 'PANO'
                try: cd2.panorama_type = 'EQUIRECTANGULAR'
                except Exception: cd2.cycles.panorama_type = 'EQUIRECTANGULAR'
                cd2.clip_start = 0.1; cd2.clip_end = 90000
                pc2 = bpy.data.objects.new('pano_light', cd2); scn.collection.objects.link(pc2); pc2.location = pc.location; pc2.rotation_euler = (math.pi / 2, 0, 0); scn.camera = pc2
                r_.resolution_x, r_.resolution_y = 1024, 512; scn.cycles.samples = 24
                r_.image_settings.file_format = 'OPEN_EXR'; r_.image_settings.color_mode = 'RGB'; r_.image_settings.color_depth = '32'; r_.filepath = os.path.join(AO, 'sky_light.exr')
                bpy.ops.render.render(write_still=True); bpy.data.objects.remove(pc2, do_unlink=True)
                print('AREA sky light written', os.path.getsize(os.path.join(AO, 'sky_light.exr')), 'bytes', flush=True)
            except Exception:
                import traceback; traceback.print_exc()
            r_.image_settings.file_format = 'JPEG'; r_.image_settings.color_mode = 'RGB'
            r_.resolution_x, r_.resolution_y, scn.cycles.samples = old; scn.camera = keep_cam; set_render(hidden, True)
            # where the sun landed in the picture: the phone turns its look-ups by this, whatever the camera convention
            im = bpy.data.images.load(os.path.join(AO, 'sky.jpg')); W_, H_ = im.size; px = np.array(im.pixels[:], np.float32).reshape(H_, W_, 4)
            lum = px[..., 0] + px[..., 1] + px[..., 2]
            if not BAND: lum[: H_ // 3] = 0; lum[H_ * 2 // 3:] = 0                                                # search near the horizon only
            yb, xb = np.unravel_index(np.argmax(lum), lum.shape)
            # the camera faces north and the picture runs once round: the sun's column follows from its bearing (the brightest pixel
            # was the sun's disc while one was drawn; a photographed sun behind cloud has no single brightest point)
            xa = int(((0.5 - (math.degrees(math.atan2(sun_dir.y, sun_dir.x)) - 90.0) / 360.0) % 1.0) * W_)
            print('AREA backdrop sun column: brightest', int(xb), 'from its bearing', xa, flush=True); xb = xa
            _json.dump({'image': 'sky.jpg', 'size': [W_, H_], 'sunPixel': [int(xb), int(H_ - 1 - yb)],     # from the top-left
                        'sunAzimuthDeg': math.degrees(math.atan2(sun_dir.y, sun_dir.x)), 'sunElevationDeg': math.degrees(math.asin(sun_dir.z)), 'day': bool(DAY), 'exposed': bool(DAY),
                        'eye': [mid[0], mid[1], mid[2] + 1.0], 'band': list(BAND) if BAND else [-90.0, 90.0], 'convention': 'equirect, row 0 = straight up, u decreases as map azimuth (atan2 y, x) grows'},
                       open(os.path.join(AO, 'sky.json'), 'w'), indent=1)
        except Exception:
            import traceback; traceback.print_exc()
        _tick('backdrop')

        # ---------------------------------------------------------------- 1b. the car on its own (the engine draws it live): car space, materials as factors and textures
        try:
            if car_objs and 'rig' in globals():
                rig.location = (0, 0, 0); rig.rotation_euler = (0, 0, 0); bpy.context.view_layer.update()
                for o in scn.objects: o.select_set(False)
                rig.select_set(True)
                for o in car_objs:
                    if o.name in scn.objects: o.select_set(True)
                os.makedirs(os.path.join(AO, 'car'), exist_ok=True)
                bpy.ops.export_scene.gltf(filepath=os.path.join(AO, 'car', 'car.glb'), export_format='GLB', use_selection=True, export_apply=True,
                                          export_materials='EXPORT', export_image_format='AUTO', export_cameras=False, export_lights=False, export_yup=True)
        except Exception:
            import traceback; traceback.print_exc()
        _tick('car')

        # ---------------------------------------------------------------- 2. the far world goes: it lives in the backdrop now
        for o in list(scn.objects):
            if o in car_objs or o.name.startswith(('far_mountains', 'pts_town', 'pts_studs', 'Sphere', 'Plane', 'pano')) or o.type in ('LIGHT', 'CAMERA'):
                bpy.data.objects.remove(o, do_unlink=True)
        _tick('far removed')

        # The plants' instancers have done their work (the backdrop is rendered; below, every plant is set out again as its own
        # mesh or card from the section's list). Switched off, the scene no longer re-evaluates tens of thousands of instances
        # for each of the two hundred colour bakes (the thick verge of 22 December doubled the ground's baking time).
        for _o in scn.objects:
            if _o.name.startswith('pts_'):
                for _md in _o.modifiers: _md.show_render = False; _md.show_viewport = False
        # ---------------------------------------------------------------- 3. ground and road: split into chunks, each with its scanned colour baked to a texture
        scn.cycles.samples = 4; scn.render.bake.use_pass_direct = False; scn.render.bake.use_pass_indirect = False; scn.render.bake.use_pass_color = True
        scn.render.bake.margin = 6

        def mesh_arrays(o):
            me = o.data; me.calc_loop_triangles(); nt = len(me.loop_triangles)
            tri_v = np.zeros(nt * 3, np.int32); me.loop_triangles.foreach_get('vertices', tri_v); tri_v = tri_v.reshape(-1, 3)
            tri_l = np.zeros(nt * 3, np.int32); me.loop_triangles.foreach_get('loops', tri_l); tri_l = tri_l.reshape(-1, 3)
            co = np.zeros(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
            M = np.array(o.matrix_world); co = co @ M[:3, :3].T + M[:3, 3]
            uv = None
            if me.uv_layers:
                uv = np.zeros(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
            return co, tri_v, tri_l, uv

        def make_chunk(name, co, tri_v, tri_l, uv, sel, bake_uv_fn, mat, vattr=None):
            tv = tri_v[sel]; tl = tri_l[sel]; used, inv = np.unique(tv, return_inverse=True)
            me = bpy.data.meshes.new(name); verts = co[used]
            me.from_pydata(verts.tolist(), [], inv.reshape(-1, 3).tolist()); me.update()       # loops follow the face list, 3 per face
            if vattr is not None:
                # each corner's distance from the road goes with it into the square (the ground's material lays soil and gravel by it;
                # without it every square was baked as if it lay at the rail's foot: one flat orange gravel over the whole land)
                try: a_ = me.attributes.new('road_d', 'FLOAT', 'POINT'); a_.data.foreach_set('value', vattr[used].astype(np.float32))
                except Exception:
                    import traceback; traceback.print_exc()
                try:
                    if ss_all is not None and len(ss_all) == len(vattr): b_ = me.attributes.new('sea_side', 'FLOAT', 'POINT'); b_.data.foreach_set('value', ss_all[used].astype(np.float32))
                except Exception:
                    import traceback; traceback.print_exc()
            l0 = me.uv_layers.new(name='UVMap')
            if uv is not None: l0.data.foreach_set('uv', uv[tl.ravel()].ravel())
            lb = me.uv_layers.new(name='bake'); lb.data.foreach_set('uv', bake_uv_fn(verts[inv.ravel()], uv[tl.ravel()] if uv is not None else None).astype(np.float32).ravel())
            me.uv_layers.active = lb; l0.active_render = True
            for p in me.polygons: p.use_smooth = True
            ob = bpy.data.objects.new(name, me); scn.collection.objects.link(ob); me.materials.append(mat); return ob

        def bake_colour(ob, w, h, fname, exact=False):
            """The object's own material, colour only, into a w x h texture; then the object gets a plain textured material."""
            im = bpy.data.images.new(fname, w, h); mat = ob.data.materials[0]; nt = mat.node_tree
            tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = im; nt.nodes.active = tn
            for o in scn.objects: o.select_set(False)
            ob.select_set(True); bpy.context.view_layer.objects.active = ob
            bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, use_clear=True, margin=6)
            nt.nodes.remove(tn)
            # exact: kept without loss (the road: its painted lines against dark asphalt come out toothed from a lossy picture)
            path = os.path.join(AO, 'tex', fname + ('.png' if exact else '.jpg')); im.filepath_raw = path; im.file_format = 'PNG' if exact else 'JPEG'; im.save()
            m2 = bpy.data.materials.new(fname); m2.use_nodes = True; b2 = m2.node_tree.nodes['Principled BSDF']
            t2 = m2.node_tree.nodes.new('ShaderNodeTexImage'); t2.image = bpy.data.images.load(path)
            m2.node_tree.links.new(t2.outputs['Color'], b2.inputs['Base Color']); b2.inputs['Roughness'].default_value = 0.9
            ob.data.materials[0] = m2
            ob.data.uv_layers.remove(ob.data.uv_layers['UVMap'])                 # the export carries the baked layout only
            return path

        chunks = []
        try:
            # only the object being baked is rendered: scene sync stays small
            everything = list(scn.objects); set_render(everything, False)
            # the ground: 64 m squares; 1024 px near the drive line, 512 px further out
            co, tv, tl, uv = mesh_arrays(terrain); c = co[tv].mean(1); CS = 64.0
            key = np.floor(c[:, :2] / CS).astype(np.int64); keys = np.unique(key, axis=0)
            tmat = terrain.data.materials[0]
            rd_all = None; ss_all = None
            try:
                as_ = terrain.data.attributes.get('sea_side')
                if as_ is not None: ss_all = np.zeros(len(terrain.data.vertices), np.float32); as_.data.foreach_get('value', ss_all); print('AREA sea_side carried', flush=True)
            except Exception:
                import traceback; traceback.print_exc(); ss_all = None
            try:
                at_ = terrain.data.attributes.get('road_d')
                if at_ is not None: rd_all = np.zeros(len(terrain.data.vertices), np.float32); at_.data.foreach_get('value', rd_all); print('AREA road_d carried', float(rd_all.min()), float(rd_all.max()), flush=True)
            except Exception:
                import traceback; traceback.print_exc(); rd_all = None
            for kx, ky in keys:
                sel = (key[:, 0] == kx) & (key[:, 1] == ky)
                if sel.sum() < 2: continue
                x0_, y0_ = kx * CS, ky * CS
                fn = lambda P, U, x0_=x0_, y0_=y0_: np.stack([(P[:, 0] - x0_) / CS, (P[:, 1] - y0_) / CS], 1)
                ob = make_chunk(f'ground_{kx}_{ky}', co, tv, tl, uv, sel, fn, tmat, vattr=rd_all)
                res = int(os.environ.get('GROUND_NEAR', '2048')) if road_dist(x0_ + CS / 2, y0_ + CS / 2) < 75 else int(os.environ.get('GROUND_FAR', '1024'))
                ob.hide_render = False; bake_colour(ob, res, res, f'ground_{kx}_{ky}'); ob.hide_render = True; chunks.append(ob)
            bpy.data.objects.remove(terrain, do_unlink=True)
            _tick('ground baked %d' % len(chunks))
            # the road: 48 m pieces along it, laid out across x along (u = metres across -5.3..5.3, v = metres along)
            co, tv, tl, uv = mesh_arrays(road); rmat = road.data.materials[0]; vmid = uv[tl].mean(1)[:, 1]; RS = 48.0
            rk = np.floor(vmid / RS).astype(np.int64); n0 = len(chunks)
            for k in np.unique(rk):
                sel = rk == k; v0_ = k * RS
                fn = lambda P, U, v0_=v0_: np.stack([(U[:, 0] + 5.3) / 10.6, (U[:, 1] - v0_) / RS], 1)
                ob = make_chunk(f'road_{k}', co, tv, tl, uv, sel, fn, rmat)
                ob.hide_render = False; bake_colour(ob, 512, 2304, f'road_{k}', exact=True); ob.hide_render = True; chunks.append(ob)        # 2 cm a pixel
            bpy.data.objects.remove(road, do_unlink=True)
            _tick('road baked %d' % (len(chunks) - n0))
            set_render(scn.objects, True)
        except Exception:
            import traceback; traceback.print_exc(); set_render(scn.objects, True)

        # the rail's own picture, one 4 m length of beam: zinc with its crystal pattern, the lap joint and its eight bolts at each
        # post, rain streaks down from the top edge, rust weeping from the bolts
        rail_mat = None
        try:
            RW, RH = 1024, 128; rs = np.random.RandomState(5); px = np.ones((RH, RW, 4), np.float32)
            yy, xx = np.mgrid[0:RH, 0:RW]; u_ = xx / RW; v_ = 1.0 - (yy + 0.5) / RH
            sp1 = rs.rand(RH // 4 + 1, RW // 4 + 1).astype(np.float32).repeat(4, 0).repeat(4, 1)[:RH, :RW]; sp2 = rs.rand(RH, RW).astype(np.float32)
            base = 0.43 * (0.9 + 0.14 * sp1 + 0.06 * sp2)
            col = np.stack([base * 0.98, base * 1.02, base * 1.05], -1)
            streak = rs.rand(RW).astype(np.float32); streak = np.convolve(streak, np.ones(5) / 5, 'same') ** 3            # a few columns run dark from the top
            col *= (1.0 - 0.45 * streak[None, :, None] * np.clip(v_ * 1.3, 0, 1)[..., None])
            col *= (1.0 - 0.3 * np.clip(1.0 - v_ * 5.0, 0, 1))[..., None]                                                 # road dirt thrown up along the bottom edge
            lap = (u_ < 0.045) | (u_ > 0.985); col[lap] *= 0.9                                                             # the next beam lies over this one's end
            seam = (np.abs(u_ - 0.045) < 0.0025) | (u_ < 0.002) | (u_ > 0.998); col[seam] *= 0.35
            bolts = [(bu, bv) for bu in (0.012, 0.034, 0.5) for bv in ((0.2, 0.4, 0.6, 0.8) if bu < 0.1 else (0.5,))]      # at the lap, and one at the post between
            for bu, bv in bolts:                                                                                           # rust running down from each bolt
                weep = (np.abs((u_ - bu) * RW) < 2.0) & (v_ < bv) & (v_ > bv - 0.17)
                col[weep] = col[weep] * 0.6 + np.array([0.2, 0.09, 0.03], np.float32) * 0.4
            for bu, bv in bolts:
                d_ = np.hypot((u_ - bu) * RW, (v_ - bv) * RH * (0.32 / 4.0 * RW / RH)); col[(d_ >= 3.2) & (d_ < 4.6)] *= 0.6; col[d_ < 3.2] = (0.2, 0.2, 0.21)
            px[..., :3] = np.clip(col, 0, 1)
            im = bpy.data.images.new('steel_rail', RW, RH, alpha=True); im.pixels[:] = px[::-1].ravel()
            rp_ = os.path.join(AO, 'tex', 'steel_rail.png'); im.filepath_raw = rp_; im.file_format = 'PNG'; im.save()
            rail_mat = bpy.data.materials.new('steel_rail'); rail_mat.use_nodes = True
            rt_ = rail_mat.node_tree.nodes.new('ShaderNodeTexImage'); rt_.image = bpy.data.images.load(rp_)
            rail_mat.node_tree.links.new(rt_.outputs['Color'], rail_mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
            if not rail.data.uv_layers: rail_mat = None
        except Exception:
            import traceback; traceback.print_exc(); rail_mat = None
        # metal: the posts get a plain galvanised colour (the rail too, should its picture have failed)
        for o in scn.objects:
            if o == rail and rail_mat is not None: o.data.materials.clear(); o.data.materials.append(rail_mat); continue
            if o.type == 'MESH' and (o == rail or o.name.startswith('post')):
                m = bpy.data.materials.new('steel'); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.42, 0.44, 0.45, 1)
                o.data.materials.clear(); o.data.materials.append(m)

        # ---------------------------------------------------------------- 3b. rocks as real scanned meshes (simplified), stones and pebbles on the shoulders
        # A card cannot show a rock from the side or from the car's mirror; these get their real shape, their scanned colours and baked light.
        def variants_of(coll):
            """A scanned model file often holds several plants or stones side by side (and sometimes lower-detail copies):
            each group of meshes whose footprints overlap is one variant; of copies named _LOD1, _LOD2... only the finest stays."""
            import re as _re
            objs = [o for o in coll.all_objects if o.type == 'MESH']; groups = {}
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
            out = sorted(cl.values(), key=lambda g: min(o.name for o in g))
            print('AREA variants', coll.name, len(objs), 'meshes ->', len(out), flush=True)
            return out

    if LOOKF: chunks = [terrain]
    from mathutils.bvhtree import BVHTree
    ground_tree = None
    try:
        allv = []; allf = []
        for ob in chunks:
            b_ = len(allv); allv += [tuple(v.co) for v in ob.data.vertices]; allf += [[b_ + i for i in q.vertices] for q in ob.data.polygons]
        ground_tree = BVHTree.FromPolygons(allv, allf); del allv, allf
    except Exception:
        import traceback; traceback.print_exc()
    def ground_at(x, y, z0):
        if ground_tree is None: return z0
        hit = ground_tree.ray_cast(Vector((x, y, z0 + 30)), Vector((0, 0, -1)), 80)
        return hit[0].z if hit[0] is not None else z0

    if not LOOKF:
        rock_done = set(); tree_lod = set()
        try:
            def proto_copy(model, target, name, objs=None):
                """One mesh object, centred on its footprint: the meshes joined and simplified to about `target` triangles; kept out of the scene."""
                parts_ = []
                for o in (objs if objs is not None else protos[model].all_objects):
                    if o.type != 'MESH': continue
                    c = o.copy(); c.data = o.data.copy(); W_ = o.matrix_world.copy(); c.parent = None; c.matrix_world = W_
                    scn.collection.objects.link(c); parts_.append(c)
                if not parts_: return None
                if len(parts_) > 1:
                    with bpy.context.temp_override(active_object=parts_[0], selected_editable_objects=parts_, selected_objects=parts_):
                        bpy.ops.object.join()
                ob = parts_[0]; ob.data.transform(ob.matrix_world); ob.matrix_world = Matrix.Identity(4)
                if objs is not None:
                    xs = [v.co.x for v in ob.data.vertices]; ys = [v.co.y for v in ob.data.vertices]
                    ob.data.transform(Matrix.Translation((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, 0)))
                tris = sum(len(q.vertices) - 2 for q in ob.data.polygons)
                for _pass in range(4):                       # collapse can stop short (loose pieces, seams): again on what is left
                    now = sum(len(q.vertices) - 2 for q in ob.data.polygons)
                    if now <= target * 1.3: break
                    md = ob.modifiers.new('dec', 'DECIMATE'); md.ratio = max(0.002, target / now); md.use_collapse_triangulate = True
                    bpy.context.view_layer.update()
                    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())); ob.modifiers.clear()
                    old = ob.data; ob.data = me2; bpy.data.meshes.remove(old)
                if sum(len(q.vertices) - 2 for q in ob.data.polygons) > target * 4:
                    print('AREA rock source', model, 'could not be simplified below', sum(len(q.vertices) - 2 for q in ob.data.polygons), '- left as cards', flush=True)
                    bpy.data.objects.remove(ob, do_unlink=True); return None
                for q in ob.data.polygons: q.use_smooth = True
                ob.name = name; scn.collection.objects.unlink(ob)
                print('AREA rock source', model, tris, '->', sum(len(q.vertices) - 2 for q in ob.data.polygons), 'triangles', flush=True)
                return ob
            def place(src, M, nm):
                o = src.copy(); o.matrix_world = M; o.name = nm; scn.collection.objects.link(o); return o      # shares src's mesh
            RT = {'rock_07': 700, 'boulder_01': 900, 'coast_rocks_01': 5000, 'coast_rocks_02': 5000, 'rock_face_01': 4000, 'rock_face_02': 4000, 'coast_line_01': 8000}
            src_ = {}
            for m, t in RT.items():
                if m not in protos: continue
                vs = [proto_copy(m, t, 'rocksrc_%s_%d' % (m, k), g) for k, g in enumerate(variants_of(protos[m]))]
                vs = [o for o in vs if o is not None]
                if vs: src_[m] = vs
            coast = sorted([(road_dist(it['x'], it['y']), k) for k, it in enumerate(S['items']) if it['m'].startswith('coast_rocks') and it['m'] in src_])[:60]
            coast_ok = {k for d_, k in coast if d_ < 320}
            n_r = 0
            for k, it in enumerate(S['items']):
                m = it['m']
                if m not in src_: continue
                if m.startswith('coast_rocks') and k not in coast_ok: continue
                if not m.startswith(('coast_rocks', 'coast_line', 'rock_face')) and road_dist(it['x'], it['y']) > 160: continue
                sv = src_[m][k % len(src_[m])]
                if m.startswith('rock_face'):                                          # a rock face stands clear of the road: behind the rail by its own half-width
                    lat_, lx_, ly_ = road_side(it['x'], it['y']); need_ = 6.6 + max(sv.dimensions.x, sv.dimensions.y) * it['s'] * 0.5
                    if abs(lat_) < need_:
                        sh_ = (need_ - abs(lat_)) * (1.0 if lat_ >= 0 else -1.0); it['x'] += lx_ * sh_; it['y'] += ly_ * sh_; it['z'] = ground_at(it['x'], it['y'], it['z'])
                h0 = sv.dimensions.z; sink = 0.18 * h0 * it['s']                       # half-buried, as real stones lie
                place(sv, Matrix.Translation((it['x'], it['y'], it['z'] - sink)) @ Matrix.Rotation(it['r'], 4, 'Z') @ Matrix.Scale(it['s'], 4), 'rock_%d' % k)
                rock_done.add(k); n_r += 1
            print('AREA rocks as meshes', n_r, flush=True)
            # stones and pebbles: on the gravel shoulders and the verge, a few on the asphalt's edge; standing on the baked ground
            if 'rock_07' in protos:
                rv = variants_of(protos['rock_07'])
                pairs = [(proto_copy('rock_07', 60, 'pebblesrc%d' % k, g), proto_copy('rock_07', 180, 'stonesrc%d' % k, g)) for k, g in enumerate(rv)]
                pairs = [(a_, b_) for a_, b_ in pairs if a_ is not None and b_ is not None]; pebs = [a_ for a_, b_ in pairs]; stns = [b_ for a_, b_ in pairs]
                if not pebs: raise RuntimeError('no pebble source')
                tree = ground_tree; rng2 = __import__('random').Random(11); n_p = 0
                for r in R[:-1]:
                    hd = r[3]; dx, dy = math.cos(hd), math.sin(hd); lx, ly = -dy, dx
                    cx0, cy0 = r[0] + 1.8 * lx, r[1] + 1.8 * ly                          # the road's centre (the route is the right-hand lane)
                    for side in (-1, 1):
                        for j in range(3):                                            # a few small stones on the gravel shoulder only (none on the asphalt)
                            a_ = rng2.random() * 5.0; lat = 4.75 + rng2.random() * 0.8
                            x = cx0 + dx * a_ + side * lx * lat; y = cy0 + dy * a_ + side * ly * lat
                            hit = tree.ray_cast(Vector((x, y, r[2] + 30)), Vector((0, 0, -1)), 80)
                            if hit[0] is None: continue
                            size = 0.02 + rng2.random() ** 2.6 * 0.09
                            vi = int(rng2.random() * len(pebs)); src = stns[vi] if size > 0.11 else pebs[vi]; d0 = max(src.dimensions)
                            M = Matrix.Translation(hit[0] - Vector((0, 0, size * 0.22))) @ Matrix.Rotation(rng2.random() * 6.283, 4, 'Z') @ Matrix.Rotation((rng2.random() - 0.5) * 0.9, 4, 'X') @ Matrix.Scale(size / d0, 4)
                            place(src, M, 'pebble_%d' % n_p); n_p += 1
                print('AREA pebbles', n_p, flush=True)
        except Exception:
            import traceback; traceback.print_exc()
        _tick('rocks')

        def bounds_of(coll, angle=0.0):
            lo = Vector((1e9, 1e9, 1e9)); hi = Vector((-1e9, -1e9, -1e9)); Rz = Matrix.Rotation(angle, 3, 'Z')
            for o in coll.all_objects:
                if o.type != 'MESH': continue
                for b in o.bound_box:
                    w = Rz @ (o.matrix_world @ Vector(b)); lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
            return lo, hi

        # ---------------------------------------------------------------- 3c. the plants nearest the road as real geometry (parts/p37_plantmesh.py)
        # A picture of a plant on flat cards reads as flat from a moving car. Within reach of the road each plant is its own mesh:
        # every leaf a surface with its own baked light, trunks round, crowns with depth. Cards stay for what is further back.
        try:
            TREES_ = ('island_tree_01', 'island_tree_02', 'island_tree_03', 'tree_small_02')
            reach_t = float(os.environ.get('PLANT_TREES_M', '30')); reach_p = float(os.environ.get('PLANT_SMALL_M', '18')); reach_g = float(os.environ.get('PLANT_GRASS_M', '7.6'))
            cap_t = int(os.environ.get('PLANT_TREE_TRIANGLES', '1500000')); cap_p = int(os.environ.get('PLANT_SMALL_TRIANGLES', '2200000'))
            cand = []
            for k_, it in enumerate(S['items']):
                m_ = it['m']
                if m_ not in PLANT_MODES or m_ not in protos or k_ in rock_done: continue
                lat_, lx_, ly_ = road_side(it['x'], it['y']); d_ = abs(lat_)
                reach = reach_t if m_ in TREES_ else (reach_g if m_.startswith('grass') else reach_p)
                if d_ > reach or road_dist(it['x'], it['y']) > reach + 4: continue
                cand.append((d_, k_))
            cand.sort(); psrc = {}
            def plant_sources(m_):
                if m_ not in psrc:
                    mode, target, wood, grow = PLANT_MODES[m_]; outs = []
                    for j_, g_ in enumerate(plant_variants(list(protos[m_].all_objects))[:5]):
                        try: o_ = plant_mesh(g_, 'plantsrc_%s_%d' % (m_, j_), mode=mode, target=target, wood=wood, grow=grow)
                        except Exception:
                            import traceback; traceback.print_exc(); o_ = None
                        if o_ is not None: outs.append((o_, sum(len(q.vertices) - 2 for q in o_.data.polygons), max(o_.dimensions.x, o_.dimensions.y)))
                    psrc[m_] = outs
                return psrc[m_]
            used_t = used_p = 0; count_ = {}; rcp = __import__('random').Random(23)
            for d_, k_ in cand:
                it = S['items'][k_]; m_ = it['m']; tree = m_ in TREES_
                if (tree and used_t >= cap_t) or (not tree and used_p >= cap_p): continue
                vs_ = plant_sources(m_)
                if not vs_: continue
                lo_, hi_ = bounds_of(protos[m_]); Wf_ = max(hi_.x - lo_.x, hi_.y - lo_.y)
                for j_, (src_o, tris_, wide_) in enumerate(vs_):
                    if len(vs_) > 1:            # the plants that stood in a row in the file, scattered over the same patch of ground
                        a_ = rcp.random() * 6.283; rad_ = Wf_ * it['s'] * 0.5 * math.sqrt(rcp.random()); x_ = it['x'] + math.cos(a_) * rad_; y_ = it['y'] + math.sin(a_) * rad_
                        s_ = it['s'] * (0.85 + 0.3 * rcp.random()); rz_ = rcp.random() * 6.283; ox_ = oy_ = 0.0
                    else:           # one plant in the file: where its card would stand (the plant's middle, not the file's origin)
                        s_, rz_ = it['s'], it['r']; cr_, sr_ = math.cos(rz_), math.sin(rz_); C0x_, C0y_ = (lo_.x + hi_.x) / 2, (lo_.y + hi_.y) / 2
                        ox_, oy_ = s_ * (cr_ * C0x_ - sr_ * C0y_), s_ * (sr_ * C0x_ + cr_ * C0y_); x_, y_ = it['x'] + ox_, it['y'] + oy_
                    lat_, lx_, ly_ = road_side(x_, y_)
                    need_ = max(7.6, 4.7 + Wf_ * s_ * 0.5) if tree else max(6.3, 4.9 + wide_ * s_ * 0.5)     # a tree wholly behind the rail; small plants clear of the lane
                    if abs(lat_) < need_:
                        sh_ = (need_ - abs(lat_)) * (1.0 if lat_ >= 0 else -1.0); x_ += lx_ * sh_; y_ += ly_ * sh_
                    if tree:        # its card stays as the far stand-in, in the same place
                        it['x'], it['y'] = x_ - ox_, y_ - oy_; it['z'] = ground_at(x_, y_, it['z']) - 0.05 * s_
                    z_ = ground_at(x_, y_, it['z']) - max(0.03, PLANT_SINK.get(m_, 0.0) * src_o.dimensions.z) * s_
                    place(src_o, Matrix.Translation((x_, y_, z_)) @ Matrix.Rotation(rz_, 4, 'Z') @ Matrix.Scale(s_, 4), 'plant_%s_%d_%d' % (m_, k_, j_))
                    if tree: used_t += tris_
                    else: used_p += tris_
                    count_[m_] = count_.get(m_, 0) + 1
                if tree: tree_lod.add(k_)
                else: rock_done.add(k_)
            print('AREA plants as real geometry', sum(count_.values()), 'trees', used_t, 'triangles, others', used_p, 'triangles', count_, flush=True)
        except Exception:
            import traceback; traceback.print_exc()
        _tick('plants as meshes')

        # ---------------------------------------------------------------- 4. plants and rocks: each scanned model becomes a pair of crossed cards
        # A side picture of the model's own colours (no light: the bake adds it), with its outline as an alpha mask.
        def card_picture(model, coll, angle=0.0):
            """The plant turned by `angle` about its upright axis, seen side-on: one of the pictures of a three-card (60 degree) star."""
            lo, hi = bounds_of(coll, angle); w = max(hi.x - lo.x, 0.05); h = max(hi.z - lo.z, 0.05)
            holder = bpy.data.objects.new('card_holder', None); holder.instance_type = 'COLLECTION'; holder.instance_collection = coll
            scn.collection.objects.link(holder); holder.location = (0, 0, -20000); holder.rotation_euler = (0, 0, angle)
            cdat = bpy.data.cameras.new('cardcam'); cdat.type = 'ORTHO'; cdat.ortho_scale = max(w, h) * 1.02; cdat.clip_end = 1000
            cc = bpy.data.objects.new('cardcam', cdat); scn.collection.objects.link(cc)
            cx, cz = (lo.x + hi.x) / 2, (lo.z + hi.z) / 2
            cc.location = (cx, lo.y - 50, -20000 + cz); cc.rotation_euler = (math.pi / 2, 0, 0)
            prev = scn.camera; scn.camera = cc; r_ = scn.render
            side = 1024 if h > 2 else 512; r_.resolution_x = side if w >= h else max(32, int(side * w / h)); r_.resolution_y = side if h >= w else max(32, int(side * h / w))
            r_.film_transparent = True; scn.cycles.samples = 16
            r_.image_settings.file_format = 'PNG'; r_.image_settings.color_mode = 'RGBA'
            path = os.path.join(AO, 'tex', f'card_{model}.png'); r_.filepath = path
            set_render(scn.objects, False); holder.hide_render = False
            bpy.ops.render.render(write_still=True)
            set_render(scn.objects, True); scn.camera = prev; r_.film_transparent = False
            bpy.data.objects.remove(holder, do_unlink=True); bpy.data.objects.remove(cc, do_unlink=True)
            return path, w, h, cx

        try:
            # the compositor writes the colour pass (albedo) with the render's alpha, instead of the lit picture
            keep_nodes = scn.use_nodes; ct = scn.node_tree
            saved = [(l.from_socket, l.to_socket) for l in ct.links]
            bpy.context.view_layer.use_pass_diffuse_color = True
            ct.links.clear(); rl = next(n for n in ct.nodes if n.bl_idname == 'CompositorNodeRLayers'); comp = next(n for n in ct.nodes if n.bl_idname == 'CompositorNodeComposite')
            sa = ct.nodes.new('CompositorNodeSetAlpha'); sa.mode = 'REPLACE_ALPHA'
            ct.links.new(rl.outputs['DiffCol'], sa.inputs['Image']); ct.links.new(rl.outputs['Alpha'], sa.inputs['Alpha']); ct.links.new(sa.outputs['Image'], comp.inputs['Image'])
            try:      # the plant's own shade inside its crown (ambient occlusion): a card is flat, so the depth of a canopy is painted into it
                bpy.context.view_layer.use_pass_ambient_occlusion = True; scn.world.light_settings.distance = 0.8
                gm_ = ct.nodes.new('CompositorNodeGamma'); gm_.inputs[1].default_value = 0.75; ct.links.new(rl.outputs['AO'], gm_.inputs[0])
                mu_ = ct.nodes.new('CompositorNodeMixRGB'); mu_.blend_type = 'MULTIPLY'; mu_.inputs[0].default_value = 1.0
                ct.links.new(rl.outputs['DiffCol'], mu_.inputs[1]); ct.links.new(gm_.outputs[0], mu_.inputs[2]); ct.links.new(mu_.outputs[0], sa.inputs['Image'])
                print('AREA cards carry ambient occlusion', flush=True)
            except Exception:
                import traceback; traceback.print_exc()
            scn.view_settings.view_transform = 'Standard'; scn.view_settings.look = 'None'; scn.view_settings.exposure = 0.0
            by = {}
            for k_, it in enumerate(S['items']):
                if it['m'] not in protos or k_ in rock_done: continue
                d = road_dist(it['x'], it['y'])
                if it['m'].startswith(('island_tree', 'fir_tree')) and d > 230: continue           # beyond: bare hill under the backdrop's horizon
                if it['m'].startswith(('coast_rocks', 'coast_line')): continue                    # 50 m formations: not something a card can show
                by.setdefault(it['m'] + ('_lod' if k_ in tree_lod else ''), []).append(it)      # (_lod: the far stand-in of a tree that is real geometry near the camera)
            rng_ = __import__('random').Random(5)
            jobs = []
            for model, items in by.items():
                base_ = model[:-4] if model.endswith('_lod') else model
                vs = variants_of(protos[base_])[:5]
                if len(vs) <= 1: jobs.append((model, protos[base_], items, None)); continue
                lo_, hi_ = bounds_of(protos[base_]); Wf = max(hi_.x - lo_.x, hi_.y - lo_.y); rc = __import__('random').Random(hash(model) & 0xffff)
                per = [[] for _ in vs]
                for it in items:                     # the plants that stood in a row in the file, scattered over the same patch of ground
                    rad_ = Wf * it['s'] * 0.5           # (not R: that name holds the route)
                    for k in range(len(vs)):
                        a_ = rc.random() * 6.283; d_ = rad_ * math.sqrt(rc.random()); x_ = it['x'] + math.cos(a_) * d_; y_ = it['y'] + math.sin(a_) * d_
                        per[k].append({'m': model, 'x': x_, 'y': y_, 'z': ground_at(x_, y_, it['z']), 's': it['s'] * (0.85 + 0.3 * rc.random()), 'r': rc.random() * 6.283})
                for k, g in enumerate(vs):
                    vc = bpy.data.collections.new('v_%s_%d' % (model, k))
                    for o in g: vc.objects.link(o)
                    if per[k]: jobs.append(('%s_v%d' % (model, k), vc, per[k], 0.0))
            # each plant: three upright cards 60 degrees apart, each showing the plant as seen from its own side (a star: it keeps
            # its volume from every direction, where two crossed copies of one picture look flat), centred on the plant itself
            STAR = (0.0, math.pi / 3, 2 * math.pi / 3)
            for model, coll_, items, cx_force in jobs:
                lo0, hi0 = bounds_of(coll_); C0x, C0y = ((lo0.x + hi0.x) / 2, (lo0.y + hi0.y) / 2) if cx_force is None else (0.0, 0.0)
                n = len(items); wmax_ = max(hi0.x - lo0.x, hi0.y - lo0.y); moved_ = 0
                for it in items:
                    cr_, sr_ = math.cos(it['r']), math.sin(it['r'])                    # (the plant's middle, not the file's origin)
                    lat_, lx_, ly_ = road_side(it['x'] + it['s'] * (cr_ * C0x - sr_ * C0y), it['y'] + it['s'] * (sr_ * C0x + cr_ * C0y)); need_ = max(6.1, 4.6 + wmax_ * it['s'] / 2)
                    if abs(lat_) < need_ and road_dist(it['x'], it['y']) < 60:
                        sh_ = (need_ - abs(lat_)) * (1.0 if lat_ >= 0 else -1.0)
                        it['x'] += lx_ * sh_; it['y'] += ly_ * sh_; it['z'] = ground_at(it['x'], it['y'], it['z']) - 0.05 * it['s']; moved_ += 1
                if moved_: print('AREA', model, 'moved back from the road', moved_, flush=True)
                for kq, ang in enumerate(STAR):
                    path, w, h, cx = card_picture('%s_a%d' % (model, kq), coll_, ang)
                    P = np.zeros((n * 4, 3), np.float32); UV = np.zeros((n * 4, 2), np.float32); F = []
                    for k, it in enumerate(items):
                        s = it['s']; rz = it['r']; cr, sr = math.cos(rz), math.sin(rz); hw = w * s / 2; hh = h * s
                        px = it['x'] + s * (cr * C0x - sr * C0y); py = it['y'] + s * (sr * C0x + cr * C0y)
                        ax, ay = math.cos(rz - ang), math.sin(rz - ang); b = k * 4
                        for j, (u, v) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
                            o_ = (u - 0.5) * 2 * hw
                            P[b + j] = (px + ax * o_, py + ay * o_, it['z'] + v * hh); UV[b + j] = (u, v)
                        F += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
                    nm_ = 'card_%s_a%d' % (model, kq)
                    me = bpy.data.meshes.new(nm_); me.from_pydata(P.tolist(), [], F)
                    ul = me.uv_layers.new(name='UVMap'); ul.data.foreach_set('uv', UV[np.array(F).ravel()].ravel())
                    m = bpy.data.materials.new(nm_); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
                    ti = nt.nodes.new('ShaderNodeTexImage'); ti.image = bpy.data.images.load(path)
                    nt.links.new(ti.outputs['Color'], b.inputs['Base Color']); nt.links.new(ti.outputs['Alpha'], b.inputs['Alpha'])
                    me.materials.append(m); ob = bpy.data.objects.new(nm_, me); scn.collection.objects.link(ob)
                print('AREA cards', model, n, 'x3 size', round(w, 2), round(h, 2), flush=True)
            for o in [o for o in scn.objects if o.name.startswith('pts_') and o.name != 'pts_palms']:
                bpy.data.objects.remove(o, do_unlink=True)
            ct.links.clear()
            for a_, b_ in saved: ct.links.new(a_, b_)
            scn.view_settings.view_transform = 'AgX'
        except Exception:
            import traceback; traceback.print_exc()
        _tick('cards')

        # ---------------------------------------------------------------- 5. palms: one copy of the palm's trunk and fronds per palm (shared meshes: the export instances them)
        try:
            pc_ = bpy.data.collections.get('palm'); n_ = 0
            if pc_:
                for p in S['palms']:
                    M = Matrix.Translation((p['x'], p['y'], p['z'] - 0.2)) @ Matrix.Rotation(p['r'], 4, 'Z') @ Matrix.Scale(p['h'] / 12.0, 4)
                    for src in pc_.objects:
                        if src.type != 'MESH': continue
                        W_ = src.matrix_world.copy(); o = src.copy(); o.parent = None; o.name = 'palm_' + src.name; o.matrix_world = M @ W_; scn.collection.objects.link(o); n_ += 1
            pp = scn.objects.get('pts_palms')
            if pp: bpy.data.objects.remove(pp, do_unlink=True)
            print('AREA palms', n_, flush=True)
        except Exception:
            import traceback; traceback.print_exc()
        # the sea: a plane over the area only (beyond it, the backdrop's sea)
        try:
            for o in [o for o in scn.objects if o.name.startswith('Plane')]: bpy.data.objects.remove(o, do_unlink=True)
            bx = S['box']; bpy.ops.mesh.primitive_plane_add(size=1, location=((bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2, -0.05))
            sp = bpy.context.active_object; sp.name = 'sea_water'; sp.scale = (bx[2] - bx[0] + 600, bx[3] - bx[1] + 600, 1)
            sm_ = bpy.data.materials.new('sea_water'); sm_.use_nodes = True; sm_.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.03, 0.07, 0.09, 1)
            sp.data.materials.append(sm_)
        except Exception:
            import traceback; traceback.print_exc()
        _tick('palms, sea')

        # ---------------------------------------------------------------- 5a. the modelled plants (p36_plants.py): one copy of a plant's mesh for each place
        try:
            pcol = bpy.data.collections.get('plants3d'); n_ = 0
            if pcol and S.get('plants'):
                kinds_ = {}
                for o_ in pcol.objects: kinds_.setdefault(o_.name.rsplit('_', 1)[0], []).append(o_)
                for k_, p in enumerate(S['plants']):
                    vs_ = kinds_.get(p['k'])
                    if not vs_: continue
                    lat_, lx_, ly_ = road_side(p['x'], p['y']); need_ = 7.4 if p['k'] == 'banana' else 6.6        # leaves may lean over the rail, never over the lane
                    x_, y_ = p['x'], p['y']
                    if abs(lat_) < need_: sh_ = (need_ - abs(lat_)) * (1.0 if lat_ >= 0 else -1.0); x_ += lx_ * sh_; y_ += ly_ * sh_
                    src = vs_[k_ % len(vs_)]; o = src.copy(); o.name = 'plant3d_%d' % k_
                    o.matrix_world = Matrix.Translation((x_, y_, ground_at(x_, y_, p['z']) - 0.03)) @ Matrix.Rotation(p['r'], 4, 'Z') @ Matrix.Scale(p['s'], 4)
                    scn.collection.objects.link(o); n_ += 1
            print('AREA modelled plants', n_, flush=True)
        except Exception:
            import traceback; traceback.print_exc()

    # ---------------------------------------------------------------- 5b. streetlights: a galvanised pole every 40 m on the sea side, the lamp lit (dusk)
    try:
        if not S.get('streetlights'): raise KeyError('off: the target frame has none')
        st = bpy.data.materials.get('steel')
        if st is None:
            st = bpy.data.materials.new('steel'); st.use_nodes = True; st.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.42, 0.44, 0.45, 1)
        lg = bpy.data.materials.new('lamp_glow'); lg.use_nodes = True; lg.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (1.0, 0.8, 0.5, 1)
        bm = bmesh.new(); n_l = 0
        for i in range(4, len(R) - 1, 8):                                   # the route has a point every 5 m
            r = R[i]; hd = r[3]; lx, ly = -math.sin(hd), math.cos(hd)
            x = r[0] + 1.8 * lx + 6.3 * lx; y = r[1] + 1.8 * ly + 6.3 * ly; z = ground_at(x, y, r[2] - 1.2)
            M = Matrix.Translation((x, y, z)); toward = Matrix.Rotation(hd - math.pi / 2, 4, 'Z')       # the arm reaches over the road
            g0 = len(bm.faces)
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=12, radius1=0.11, radius2=0.07, depth=8.8, matrix=M @ Matrix.Translation((0, 0, 4.4)))
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=0.055, radius2=0.045, depth=2.2,
                                  matrix=M @ Matrix.Translation((0, 0, 8.65)) @ toward @ Matrix.Rotation(math.pi / 2, 4, 'Y') @ Matrix.Translation((0, 0, 1.1)))
            bm.faces.ensure_lookup_table(); g1 = len(bm.faces)
            bmesh.ops.create_cube(bm, size=1.0, matrix=M @ toward @ Matrix.Translation((2.15, 0, 8.6)) @ Matrix.Diagonal((0.75, 0.32, 0.13, 1)))
            bm.faces.ensure_lookup_table()
            for f in bm.faces[g1:]:
                f.material_index = 1 if f.normal.z < -0.5 else 0
            n_l += 1
        me = bpy.data.meshes.new('streetlights'); bm.to_mesh(me); bm.free()
        me.materials.append(st); me.materials.append(lg)
        uv = me.uv_layers.new(name='UVMap')
        ob = bpy.data.objects.new('streetlights', me); scn.collection.objects.link(ob)
        print('AREA streetlights', n_l, flush=True)
    except KeyError as _e:
        print('AREA streetlights: %s' % _e, flush=True)
    except Exception:
        import traceback; traceback.print_exc()
    # chevron signs on the outside of the bends: black arrows on yellow, on a steel post, facing the oncoming driver
    try:
        W_, H_ = 128, 160; px = np.zeros((H_, W_, 4), np.float32); px[..., 0] = 0.92; px[..., 1] = 0.68; px[..., 2] = 0.04; px[..., 3] = 1
        yy, xx = np.mgrid[0:H_, 0:W_]; u_ = xx / W_; v_ = yy / H_
        arrow = (np.abs((u_ - 0.62) + np.abs(v_ - 0.5) * 0.9) < 0.12) & (u_ > 0.2) & (u_ < 0.85)       # a '<' pointing into the bend
        px[arrow, :3] = 0.03
        border = (u_ < 0.04) | (u_ > 0.96) | (v_ < 0.03) | (v_ > 0.97); px[border, :3] = 0.03
        im = bpy.data.images.new('chevron', W_, H_, alpha=True); im.pixels[:] = px[::-1].ravel()
        cp_ = os.path.join(AO, 'tex', 'chevron.png'); im.filepath_raw = cp_; im.file_format = 'PNG'; im.save()
        cm = bpy.data.materials.new('chevron_sign'); cm.use_nodes = True; cb_ = cm.node_tree.nodes['Principled BSDF']
        ti = cm.node_tree.nodes.new('ShaderNodeTexImage'); ti.image = bpy.data.images.load(cp_); cm.node_tree.links.new(ti.outputs['Color'], cb_.inputs['Base Color'])
        st = bpy.data.materials.get('steel')
        if st is None:
            st = bpy.data.materials.new('steel'); st.use_nodes = True; st.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.42, 0.44, 0.45, 1)
        bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap'); n_s = 0
        for i in range(2, len(R) - 3):
            h0, h1 = R[i - 2][3], R[i + 2][3]; turn = math.atan2(math.sin(h1 - h0), math.cos(h1 - h0)) / 20.0       # radians a metre
            if abs(turn) < 0.0013 or i % 4 or os.environ.get('NO_SIGNS') == '1': continue                                                   # the bends only (this road's tightest is 430 m round), one sign every 20 m
            r = R[i]; hd = r[3]; fx, fy = math.cos(hd), math.sin(hd); lx, ly = -fy, fx                  # travel direction, and its left
            out = -1 if turn > 0 else 1                                                                 # a left bend's signs stand on the right
            lat = 1.8 + out * 6.4; x = r[0] + lx * lat; y = r[1] + ly * lat; z = ground_at(x, y, r[2] - 1.2)
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=0.04, radius2=0.04, depth=1.9, matrix=Matrix.Translation((x, y, z + 0.95)))
            # the panel: 0.6 m wide, 0.75 m tall, its middle 1.55 m up, 5 cm in front of the post (toward the oncoming driver)
            px_, py_, zc = x - fx * 0.05, y - fy * 0.05, z + 1.55; quad = []
            for s_, t_ in ((1, -1), (-1, -1), (-1, 1), (1, 1)):                                         # s_: +1 is the driver's left
                quad.append((bm.verts.new((px_ + lx * s_ * 0.3, py_ + ly * s_ * 0.3, zc + t_ * 0.375)), s_, t_))
            f = bm.faces.new([q[0] for q in quad]); f.material_index = 1
            for lp, (v_q, s_, t_) in zip(f.loops, quad):
                us = 0.5 - 0.5 * s_                                                                     # 0 at the driver's left, 1 at his right
                lp[uvl].uv = ((1.0 - us) if turn > 0 else us, 0.5 + 0.5 * t_)                           # the picture's arrow points right: turned to point into the bend
            n_s += 1
        if n_s == 0: raise KeyError('no bends')
        me = bpy.data.meshes.new('chevrons'); bm.to_mesh(me); bm.free()
        me.materials.append(st); me.materials.append(cm)
        ob = bpy.data.objects.new('chevrons', me); scn.collection.objects.link(ob)
        print('AREA chevron signs', n_s, flush=True)
    except KeyError as _e:
        print('AREA chevron signs: none (%s)' % _e, flush=True)
    except Exception:
        import traceback; traceback.print_exc()
    # ---------------------------------------------------------------- 5c. what a real road carries besides its rails: reflectors on the rail posts,
    # a speed sign, a warning before each bend, a kilometre stone every 100 m; and fishing boats lying off the shore, a lamp lit on each
    try:
        FONT = {'0': '01110100011001110101110011000101110', '1': '00100011000010000100001000010001110', '2': '01110100010000100010001000100011111',
                '3': '11110000010000101110000010000111110', '4': '00010001100101010010111110001000010', '5': '11111100001111000001000011000101110',
                '6': '00110010001000011110100011000101110', '7': '11111000010001000100010000100001000', '8': '01110100011000101110100011000101110',
                '9': '01110100011000101111000010001001100', '.': '00000000000000000000000000110001100'}
        def write(px, text, x0, y0, cell, colour):
            # 5 x 7 figures, `cell` pixels a dot, top-left at (x0, y0) (rows count down from the top)
            for ch in text:
                g_ = FONT.get(ch)
                if g_:
                    for k_ in range(35):
                        if g_[k_] == '1':
                            r_, c_ = divmod(k_, 5); px[y0 + r_ * cell:y0 + (r_ + 1) * cell, x0 + c_ * cell:x0 + (c_ + 1) * cell, :3] = colour
                x0 += 6 * cell
        def picture(name, px):
            im = bpy.data.images.new(name, px.shape[1], px.shape[0], alpha=True); im.pixels[:] = px[::-1].ravel()
            fp = os.path.join(AO, 'tex', name + '.png'); im.filepath_raw = fp; im.file_format = 'PNG'; im.save()
            m_ = bpy.data.materials.new(name); m_.use_nodes = True; b_ = m_.node_tree.nodes['Principled BSDF']
            t_ = m_.node_tree.nodes.new('ShaderNodeTexImage'); t_.image = bpy.data.images.load(fp); m_.node_tree.links.new(t_.outputs['Color'], b_.inputs['Base Color'])
            b_.inputs['Roughness'].default_value = 0.5; return m_
        def plain(name, rgb_, rough=0.6):
            m_ = bpy.data.materials.new(name); m_.use_nodes = True; b_ = m_.node_tree.nodes['Principled BSDF']
            b_.inputs['Base Color'].default_value = (*rgb_, 1); b_.inputs['Roughness'].default_value = rough; return m_
        st = bpy.data.materials.get('steel') or plain('steel', (0.42, 0.44, 0.45))
        # -- pictures: a round speed sign (white, red ring, 80), a warning triangle with a bending arrow, the stones' figures (5.4 ... one strip)
        Q = 160; yy, xx = np.mgrid[0:Q, 0:Q]; rr_ = np.hypot(xx - Q / 2 + 0.5, yy - Q / 2 + 0.5) / (Q / 2)
        sp_ = np.ones((Q, Q, 4), np.float32); sp_[..., :3] = 0.9; sp_[(rr_ > 0.74), :3] = (0.62, 0.03, 0.03); sp_[(rr_ > 0.97), :3] = 0.85
        write(sp_, '80', Q // 2 - 44, Q // 2 - 28, 8, (0.02, 0.02, 0.02)); m_speed = picture('sign_speed', sp_)
        tw = np.ones((Q, Q, 4), np.float32); tw[..., :3] = (0.62, 0.03, 0.03)
        u_ = (xx + 0.5) / Q; v_ = 1.0 - (yy + 0.5) / Q                                      # v_: 0 at the foot, 1 at the tip
        inner = (v_ > 0.12) & (np.abs(u_ - 0.5) < 0.5 * (1.0 - v_) - 0.085) ; tw[inner, :3] = 0.9
        # the arrow: up the middle, then leaning to the right (the mesh mirrors it for a left bend)
        cx_ = 0.5 + np.clip(v_ - 0.34, 0, 1) ** 1.6 * 0.75 - 0.03; shaft = (np.abs(u_ - cx_) < 0.035) & (v_ > 0.2) & (v_ < 0.58)
        head = (v_ > 0.52) & (v_ < 0.68) & (np.abs(u_ - (0.5 + (0.6 - 0.34) ** 1.6 * 0.75 - 0.03)) < (0.68 - v_) * 0.6)
        tw[(shaft | head) & inner, :3] = 0.02; m_bend = picture('sign_bend', tw)
        km0 = S['S0'] / 1000.0; labels = ['%.1f' % (km0 + 0.1 * k_) for k_ in range(0, int((S['S1'] - S['S0']) / 100) + 1)]
        CW, CH = 64, 96; strip = np.ones((CH, CW * len(labels), 4), np.float32); strip[..., :3] = (0.78, 0.77, 0.72)
        strip[:14, :, :3] = (0.55, 0.06, 0.05)                                                                       # a red cap, as on a kilometre stone
        for k_, t_ in enumerate(labels): write(strip, t_, k_ * CW + (CW - (len(t_) * 6 - 1) * 3) // 2, 34, 3, (0.03, 0.03, 0.03))
        m_km = picture('km_stone', strip)
        m_rw = plain('reflector_white', (0.92, 0.92, 0.9), 0.3); m_ra = plain('reflector_amber', (0.95, 0.5, 0.04), 0.3)
        m_cc = plain('stone_concrete', (0.5, 0.49, 0.46), 0.85)
        bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap'); MATS = [st, m_speed, m_bend, m_km, m_rw, m_ra, m_cc]
        def quad(pts, mi, uvs=((0, 0), (1, 0), (1, 1), (0, 1))):
            f_ = bm.faces.new([bm.verts.new(p_) for p_ in pts]); f_.material_index = mi
            for lp, uv_ in zip(f_.loops, uvs): lp[uvl].uv = uv_
            return f_
        def at_side(i, metres_right):
            # a place beside the road at route point i: metres to the right of the centre line; its ground, the travel direction and its left
            r = R[i]; hd = r[3]; fx, fy = math.cos(hd), math.sin(hd); lx, ly = -fy, fx; lat = 1.8 - metres_right
            x = r[0] + lx * lat; y = r[1] + ly * lat; return x, y, ground_at(x, y, r[2] - 1.2), fx, fy, lx, ly
        def post(x, y, z, h, rad=0.035):
            g0 = len(bm.faces)
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=rad, radius2=rad, depth=h, matrix=Matrix.Translation((x, y, z + h / 2)))
            bm.faces.ensure_lookup_table()
            for f_ in bm.faces[g0:]: f_.material_index = 0
        n_r = n_sg = n_k = 0
        # reflectors: a small tab on every fourth rail post, white on the driver's right, amber on his left, facing him
        for k_, (x, y, z, yaw) in enumerate(S['posts']):
            if k_ % 4: continue
            lat, lx, ly = road_side(x, y); fx, fy = ly, -lx
            sg_ = 1.0 if lat >= 0 else -1.0; x -= sg_ * lx * 0.1; y -= sg_ * ly * 0.1          # on the beam's top edge (the beam stands 0.1 m nearer the road than its posts)
            zc = z + 0.885; w_, h_ = 0.045, 0.05
            quad([(x + lx * w_, y + ly * w_, zc - h_), (x - lx * w_, y - ly * w_, zc - h_), (x - lx * w_, y - ly * w_, zc + h_), (x + lx * w_, y + ly * w_, zc + h_)], 4 if lat < 0 else 5)
            n_r += 1
        # the speed sign, 45 m into the stretch; a round plate 0.6 m across, its middle 2.0 m up, facing the driver
        def plate(i, metres_right, zc, radius, mi, sides, flip=False):
            x, y, z, fx, fy, lx, ly = at_side(i, metres_right); post(x, y, z, zc + radius * 0.2)
            cx, cy = x - fx * 0.05, y - fy * 0.05; vs = []; uvs = []
            for k_ in range(sides):
                a_ = math.pi / 2 + 2 * math.pi * k_ / sides if sides == 3 else 2 * math.pi * (k_ + 0.5) / sides
                s_, t_ = math.cos(a_), math.sin(a_)                                                     # s_: + to the driver's right
                vs.append((cx - lx * s_ * radius, cy - ly * s_ * radius, z + zc + t_ * radius))
                if sides == 3: uq = (0.5, 1.0) if k_ == 0 else ((0.0, 0.0) if s_ < 0 else (1.0, 0.0))
                else: uq = (0.5 + 0.5 * s_, 0.5 + 0.5 * t_)
                uvs.append(((1.0 - uq[0]) if flip else uq[0], uq[1]))
            quad(vs, mi, uvs)
        if len(R) > 30: plate(9, 6.2, 2.0, 0.3, 1, 20); n_sg += 1
        # a warning triangle 70 m before each bend begins (the arrow leans the way the road goes)
        bends = []; inside = False
        for i in range(2, len(R) - 3):
            h0, h1 = R[i - 2][3], R[i + 2][3]; turn = math.atan2(math.sin(h1 - h0), math.cos(h1 - h0)) / 20.0
            if abs(turn) >= 0.0013 and not inside: bends.append((i, turn)); inside = True
            elif abs(turn) < 0.0009: inside = False
        for i, turn in bends:
            j = i - 14
            if j < 3: continue
            x, y, z, fx, fy, lx, ly = at_side(j, 6.2); post(x, y, z, 1.75)
            cx, cy = x - fx * 0.05, y - fy * 0.05; zc = z + 1.75; hw = 0.4; left_bend = turn > 0
            pts = [(cx + lx * hw, cy + ly * hw, zc - 0.25), (cx - lx * hw, cy - ly * hw, zc - 0.25), (cx, cy, zc + 0.45)]       # driver's left, right, tip
            quad(pts, 2, ((1.0, 0.0), (0.0, 0.0), (0.5, 1.0)) if left_bend else ((0.0, 0.0), (1.0, 0.0), (0.5, 1.0))); n_sg += 1
        # kilometre stones: every 100 m on the right, a painted concrete stone 0.55 m tall with its figure toward the driver
        for k_, t_ in enumerate(labels):
            i = min(len(R) - 2, k_ * 20 + 1); x, y, z, fx, fy, lx, ly = at_side(i, 6.35)
            w_, d_, h_ = 0.16, 0.07, 0.55; g0 = len(bm.faces)
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((x, y, z + h_ / 2 - 0.04)) @ Matrix.Rotation(R[i][3], 4, 'Z') @ Matrix.Diagonal((d_ * 2, w_ * 2, h_, 1)))
            bm.faces.ensure_lookup_table()
            for f_ in bm.faces[g0:]: f_.material_index = 6
            bx, by = x - fx * (d_ + 0.004), y - fy * (d_ + 0.004); u0, u1 = k_ / len(labels), (k_ + 1) / len(labels)
            quad([(bx + lx * w_, by + ly * w_, z - 0.04), (bx - lx * w_, by - ly * w_, z - 0.04), (bx - lx * w_, by - ly * w_, z + h_ - 0.04), (bx + lx * w_, by + ly * w_, z + h_ - 0.04)], 3,
                 ((u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0))); n_k += 1
        me = bpy.data.meshes.new('roadside'); bm.to_mesh(me); bm.free()
        for m_ in MATS: me.materials.append(m_)
        ob = bpy.data.objects.new('roadside', me); scn.collection.objects.link(ob)
        print('AREA roadside: reflectors %d, signs %d, kilometre stones %d' % (n_r, n_sg, n_k), flush=True)
    except Exception:
        import traceback; traceback.print_exc()
    try:
        hullm = bpy.data.materials.new('boat_hull'); hullm.use_nodes = True; hullm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.1, 0.16, 0.2, 1)
        deckm = bpy.data.materials.new('boat_deck'); deckm.use_nodes = True; deckm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.5, 0.47, 0.4, 1)
        lampm = bpy.data.materials.new('lamp_glow_boat'); lampm.use_nodes = True; lb_ = lampm.node_tree.nodes['Principled BSDF']
        lb_.inputs['Base Color'].default_value = (1.0, 0.82, 0.5, 1); lb_.inputs['Emission Color'].default_value = (1.0, 0.75, 0.4, 1); lb_.inputs['Emission Strength'].default_value = 6.0
        bm = bmesh.new(); n_b = 0
        for b_ in S.get('boats', []):
            Mb = Matrix.Translation((b_['x'], b_['y'], 0.0)) @ Matrix.Rotation(b_['r'], 4, 'Z') @ Matrix.Scale(b_['s'], 4)
            # the hull: sections from stern to bow, each a rounded V; beam 2.3 m, 7.5 m long, a sheer rising to the bow
            NS, NP = 11, 9; rings = []
            for i in range(NS):
                t = i / (NS - 1); xh = -3.4 + 7.5 * t; beam = 1.15 * (math.sin(math.pi * min(1.0, 0.22 + t * 0.9)) ** 0.6) * (1.0 if t < 0.75 else max(0.0, 1.0 - ((t - 0.75) / 0.25) ** 2.2))
                sheer = 0.75 + 0.55 * t ** 2.4; keel = -0.45 + 0.5 * max(0.0, t - 0.8) / 0.2 * 0.9
                ring = []
                for k_ in range(NP):
                    a_ = -1.0 + 2.0 * k_ / (NP - 1); yb = a_ * beam; zb = keel + (sheer - keel) * abs(a_) ** 1.7
                    ring.append(bm.verts.new(Mb @ Vector((xh, yb, zb))))
                rings.append(ring)
            g0 = len(bm.faces)
            for i in range(NS - 1):
                for k_ in range(NP - 1): bm.faces.new([rings[i][k_], rings[i + 1][k_], rings[i + 1][k_ + 1], rings[i][k_ + 1]])
            bm.faces.new(rings[0])                                                           # the transom
            bm.faces.ensure_lookup_table()
            for f_ in bm.faces[g0:]: f_.material_index = 0; f_.smooth = True
            g1 = len(bm.faces)
            for i in range(NS - 1): bm.faces.new([rings[i][0], rings[i][NP - 1], rings[i + 1][NP - 1], rings[i + 1][0]])     # the deck
            bmesh.ops.create_cube(bm, size=1.0, matrix=Mb @ Matrix.Translation((-1.5, 0, 1.55)) @ Matrix.Diagonal((1.9, 1.5, 1.5, 1)))          # the wheelhouse
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6, radius1=0.05, radius2=0.035, depth=3.4, matrix=Mb @ Matrix.Translation((0.9, 0, 2.5)))   # the mast
            bm.faces.ensure_lookup_table()
            for f_ in bm.faces[g1:]: f_.material_index = 1
            g2 = len(bm.faces)
            bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.13, matrix=Mb @ Matrix.Translation((0.9, 0, 4.25)))                         # the masthead lamp
            bmesh.ops.create_cube(bm, size=1.0, matrix=Mb @ Matrix.Translation((-0.52, 0, 1.75)) @ Matrix.Diagonal((0.04, 1.1, 0.5, 1)))       # the lit window
            bm.faces.ensure_lookup_table()
            for f_ in bm.faces[g2:]: f_.material_index = 2
            n_b += 1
        if n_b:
            me = bpy.data.meshes.new('boats'); bm.to_mesh(me); me.materials.append(hullm); me.materials.append(deckm); me.materials.append(lampm)
            ob = bpy.data.objects.new('boats', me); scn.collection.objects.link(ob)
        bm.free(); print('AREA boats', n_b, flush=True)
    except Exception:
        import traceback; traceback.print_exc()
    # ---------------------------------------------------------------- 5d. the power line's poles (the game draws the wires): a weathered wooden pole 9.5 m
    # tall, a crossarm with three insulators, a pin on top, a bracket for the telephone cable; every fourth carries a transformer
    try:
        wood = bpy.data.materials.new('pole_wood'); wood.use_nodes = True; wb_ = wood.node_tree.nodes['Principled BSDF']
        wb_.inputs['Base Color'].default_value = (0.115, 0.09, 0.068, 1); wb_.inputs['Roughness'].default_value = 0.9
        can = bpy.data.materials.new('pole_can'); can.use_nodes = True; can.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.3, 0.31, 0.32, 1)
        ins = bpy.data.materials.new('pole_insulator'); ins.use_nodes = True; ins.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.24, 0.16, 0.1, 1)
        bm = bmesh.new(); tops = []; H_ = 9.5
        def cyl(M_, r0, r1, depth, mi, seg=8):
            g0 = len(bm.faces); bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r0, radius2=r1, depth=depth, matrix=M_)
            bm.faces.ensure_lookup_table()
            for f_ in bm.faces[g0:]: f_.material_index = mi; f_.smooth = seg > 6
        def box(M_, sx, sy, sz, mi):
            g0 = len(bm.faces); bmesh.ops.create_cube(bm, size=1.0, matrix=M_ @ Matrix.Diagonal((sx, sy, sz, 1)))
            bm.faces.ensure_lookup_table()
            for f_ in bm.faces[g0:]: f_.material_index = mi
        for x, y, z, yaw, heavy in S.get('poles', []):
            z = ground_at(x, y, z) - 0.25; lean = Matrix.Rotation(((hash((round(x), round(y))) % 7) - 3) * 0.006, 4, 'X')      # no two stand quite straight
            M_ = Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, 'Z') @ lean                                              # local x: along the road, y: across it
            cyl(M_ @ Matrix.Translation((0, 0, H_ / 2)), 0.15, 0.095, H_, 0, 10)
            box(M_ @ Matrix.Translation((0.11, 0, H_ - 0.3)), 0.09, 2.2, 0.11, 0)
            for off in (-0.95, 0.95): cyl(M_ @ Matrix.Translation((0.11, off, H_ - 0.15)), 0.05, 0.035, 0.2, 2)
            cyl(M_ @ Matrix.Translation((0, 0, H_ + 0.1)), 0.05, 0.035, 0.2, 2)
            box(M_ @ Matrix.Translation((0.06, 0.16, H_ - 2.4)), 0.2, 0.06, 0.05, 1)
            # braces from the pole to the crossarm
            for off in (-0.55, 0.55): box(M_ @ Matrix.Translation((0.12, off / 2, H_ - 0.6)) @ Matrix.Rotation(math.copysign(0.75, off), 4, 'X'), 0.03, 0.05, 0.85, 1)
            if heavy:
                cyl(M_ @ Matrix.Translation((0, -0.42, H_ - 1.9)), 0.27, 0.27, 0.85, 1, 12); box(M_ @ Matrix.Translation((0, -0.2, H_ - 1.9)), 0.08, 0.3, 0.5, 1)
            top = M_ @ Vector((0, 0, H_)); tops.append([round(top.x, 2), round(top.y, 2), round(top.z, 2), round(yaw, 4)])
        if tops:
            me = bpy.data.meshes.new('power_poles'); bm.to_mesh(me); me.materials.append(wood); me.materials.append(can); me.materials.append(ins)
            ob = bpy.data.objects.new('power_poles', me); scn.collection.objects.link(ob)
            sj = _json.load(open(os.path.join(AO, 'sky.json'))) if os.path.exists(os.path.join(AO, 'sky.json')) else {}; sj['poles'] = tops; _json.dump(sj, open(os.path.join(AO, 'sky.json'), 'w'), indent=1)
        bm.free(); print('AREA power-line poles', len(tops), flush=True)
    except Exception:
        import traceback; traceback.print_exc()
    # the palm's leaflets were coloured by a node graph, which the export cannot carry: give them their mean colour
    try:
        pl = bpy.data.materials.get('palm_leaf')
        if pl:
            pb = pl.node_tree.nodes.get('Principled BSDF')
            for l in list(pb.inputs['Base Color'].links): pl.node_tree.links.remove(l)
            pb.inputs['Base Color'].default_value = (0.15, 0.2, 0.05, 1)
    except Exception:
        import traceback; traceback.print_exc()

    if not LOOKF:
        # ---------------------------------------------------------------- 6. export, route, settings
        for o in scn.objects: o.select_set(False)
        bpy.ops.export_scene.gltf(filepath=os.path.join(AO, 'area.gltf'), export_format='GLTF_SEPARATE', export_texture_dir='tex',
                                  export_apply=True, export_materials='EXPORT', export_image_format='AUTO', export_cameras=False, export_lights=False, export_yup=True)
        g = _json.load(open(os.path.join(AO, 'area.gltf')))
        print('AREA exported: %d nodes, %d meshes, %d materials, %d images; people\'s things (life_): %d nodes' % (len(g.get('nodes', [])), len(g.get('meshes', [])), len(g.get('materials', [])), len(g.get('images', [])), sum(1 for n_ in g.get('nodes', []) if n_.get('name', '').startswith('life_'))), flush=True)
        for m in g.get('materials', []):
            nm = m.get('name', '')
            if nm.startswith('card_') or 'leaf' in nm or 'frond' in nm: m['alphaMode'] = 'MASK'; m['alphaCutoff'] = 0.5; m['doubleSided'] = True
        _json.dump(g, open(os.path.join(AO, 'area.gltf'), 'w'))
        pts = [{'pos': [r[0], r[2], -r[1]], 'yaw': math.degrees(r[3]), 'mode': 'ride', 'speed': 25.0} for r in R]
        _json.dump({'points': pts}, open(os.path.join(AO, 'route.json'), 'w'))
        sd = -sun_dir
        _json.dump({'name': 'SALTLINE coast, %d-%d m' % (S['S0'], S['S1']), 'sun': [sd.x, sd.y, sd.z], 'sunIrradiance': ([6.4, 6.0, 5.4] if DAY else [4.6, 2.9, 1.55]), 'sky': ([0.27, 0.35, 0.5] if DAY else [0.34, 0.37, 0.48]),
                    'exposure': (0.62 if DAY else 1.6), 'foliage': ['card_', 'leaf', 'frond'], 'water': ['sea_water'], 'glow': ['lamp_glow'], 'signs': ['chevron_sign', 'sign_', 'reflector'], 'tileM': 48, 'texelCm': 12, 'foliageTexelScale': 0.3,
                    'textureMax': int(os.environ.get('TEXTURE_MAX', '2560'))},
                   open(os.path.join(AO, 'area.json'), 'w'), indent=1)
        _json.dump(TA, open(os.path.join(AO, 'export-timing.json'), 'w'), indent=1)
        _tick('exported')
        sys.exit(0)
