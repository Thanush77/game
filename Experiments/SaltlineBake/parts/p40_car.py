# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: car. Edit only this file for this part.
# ---------------------------------------------------------------- the player's car: the SALTLINE GT3 (black, carbon wing), placed where the game's chase view sees it
car_objs = []
CAR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'SaltlineGame', 'game', 'models', 'car', 'CarConcept.gltf')
if S.get('car') and os.path.exists(CAR):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=CAR)
    car_objs = [o for o in bpy.data.objects if o not in before]
    rig = bpy.data.objects.new('car_rig', None); scn.collection.objects.link(rig)
    for o in car_objs:
        if o.parent is None: o.parent = rig
    for o in car_objs:
        if o.type != 'MESH': continue
        for m in o.data.materials:
            if not m or not m.use_nodes: continue
            pb = m.node_tree.nodes.get('Principled BSDF')
            if not pb: continue
            if 'Paint' in m.name:
                for l in list(pb.inputs['Base Color'].links): m.node_tree.links.remove(l)
                pb.inputs['Base Color'].default_value = (0.012, 0.012, 0.014, 1); pb.inputs['Metallic'].default_value = 0.55
                pb.inputs['Roughness'].default_value = 0.22; pb.inputs['Coat Weight'].default_value = 1.0; pb.inputs['Coat Roughness'].default_value = 0.02
                # rain beads sitting on the clear coat
                mn_ = m.node_tree.nodes; ml_ = m.node_tree.links
                vo = mn_.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 90.0
                ml_.new(mn_.new('ShaderNodeTexCoord').outputs['Object'], vo.inputs['Vector'])
                dr = mn_.new('ShaderNodeMapRange'); dr.inputs[1].default_value = 0.0; dr.inputs[2].default_value = 0.22; dr.inputs[3].default_value = 1.0; dr.inputs[4].default_value = 0.0
                ml_.new(vo.outputs['Distance'], dr.inputs[0])
                bu = mn_.new('ShaderNodeBump'); bu.inputs['Strength'].default_value = 0.35; bu.inputs['Distance'].default_value = 0.002
                if not DAY: ml_.new(dr.outputs[0], bu.inputs['Height']); ml_.new(bu.outputs['Normal'], pb.inputs['Coat Normal'])
                if DAY:
                    # a dry car in daylight: solid black under a deep clear coat, so the sky, the palms and the road draw sharp
                    # lines along its shape (rain beads on the coat blurred all of that into a dull grey)
                    # (black with a little metal flake under the coat: in its own shade the body still carries the sky's and the road's
                    #  light along its curves; solid black there was one flat dark shape)
                    pb.inputs['Base Color'].default_value = (0.055, 0.0565, 0.062, 1); pb.inputs['Metallic'].default_value = 0.75      # (0.03 until this afternoon: the shaded tail could not be read)
                    pb.inputs['Roughness'].default_value = 0.34; pb.inputs['Coat Weight'].default_value = 1.0; pb.inputs['Coat Roughness'].default_value = 0.02
            if m.name.startswith('Rim'):
                pb.inputs['Base Color'].default_value = (0.05, 0.05, 0.055, 1); pb.inputs['Metallic'].default_value = 0.9; pb.inputs['Roughness'].default_value = 0.3
            if m.name == 'Brake':
                pb.inputs['Base Color'].default_value = (0.75, 0.04, 0.03, 1)
            if m.name == 'Brakelight':
                pb.inputs['Emission Strength'].default_value = max(pb.inputs['Emission Strength'].default_value, 1.0) * (0.45 if DAY else 8)      # daylight: tail lamps at their running glow behind a red lens (at 1.6 the car braked all the way down the road)
                if DAY: pb.inputs['Base Color'].default_value = (0.22, 0.008, 0.006, 1); pb.inputs['Roughness'].default_value = 0.12; pb.inputs['Coat Weight'].default_value = 1.0
            if m.name == 'Signallight' and DAY:                                    # indicators: amber lenses, not lit
                pb.inputs['Emission Strength'].default_value = 0.12; pb.inputs['Base Color'].default_value = (0.45, 0.16, 0.01, 1); pb.inputs['Roughness'].default_value = 0.12; pb.inputs['Coat Weight'].default_value = 1.0
    # ---- 23 December. Seven of the model's materials took their colour (and a glow) from the picture that once held its maker's
    # logos; with the logos painted out that picture is black with the game's name on it, so the rims, the calipers, the mirrors and
    # every trim piece were black, and the values set above never applied (a linked colour wins over its number). They get plain
    # colours of their own here. These are plain numbers, so the game's car (p90_area.py, 1b) carries them to the phone as well.
    def _up_images(sock):
        out = []; seen = set(); st = [sock]
        while st:
            s_ = st.pop()
            for l_ in s_.links:
                n_ = l_.from_node
                if n_ in seen: continue
                seen.add(n_)
                if n_.type == 'TEX_IMAGE' and n_.image: out.append(n_)
                st.extend(n_.inputs)
        return out
    def _plain(m_, pb_, col, metal, rough, coat=0.0):
        for nm_ in ('Base Color', 'Emission Color'):
            for l_ in list(pb_.inputs[nm_].links): m_.node_tree.links.remove(l_)
        pb_.inputs['Base Color'].default_value = (col[0], col[1], col[2], 1); pb_.inputs['Metallic'].default_value = metal; pb_.inputs['Roughness'].default_value = rough
        pb_.inputs['Emission Strength'].default_value = 0.0; pb_.inputs['Coat Weight'].default_value = coat
    _paints = []
    try:
        _WHAT = {'Rim1': ((0.17, 0.173, 0.185), 0.9, 0.38, 0.0),          # the wheel's body: satin gunmetal
                 'Rim2': ((0.74, 0.74, 0.76), 1.0, 0.2, 0.0),              # its cut faces: bright machined alloy
                 'Brake': ((0.5, 0.015, 0.012), 0.0, 0.32, 1.0),           # calipers: red enamel
                 'Mirror': ((0.9, 0.9, 0.9), 1.0, 0.02, 0.0), 'Hardware': ((0.3, 0.3, 0.31), 1.0, 0.4, 0.0)}
        _seen_m = set(); _fixed = []
        _plate = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'car', 'plate.png')
        for o in car_objs:
            if o.type != 'MESH': continue
            for m in o.data.materials:
                if not m or not m.use_nodes or m.name in _seen_m: continue
                _seen_m.add(m.name); pb = m.node_tree.nodes.get('Principled BSDF')
                if not pb: continue
                base = m.name.split('.')[0]
                logo = [n_ for n_ in _up_images(pb.inputs['Base Color']) + _up_images(pb.inputs['Emission Color']) if n_.image.name.startswith('Khronos_C')]
                if base == 'License':
                    if logo and os.path.exists(_plate):                     # a registration plate: white, black figures (made up)
                        im_ = bpy.data.images.load(_plate, check_existing=True)
                        for n_ in logo: n_.image = im_
                        pb.inputs['Roughness'].default_value = 0.35; _fixed.append('plate')
                elif logo:
                    col, me_, ro_, co_ = _WHAT.get(base, ((0.012, 0.012, 0.013), 0.0, 0.5, 0.0))       # anything else: satin black trim
                    _plain(m, pb, col, me_, ro_, co_); _fixed.append(m.name)
                if base == 'Tiretread': pb.inputs['Base Color'].default_value = (0.036, 0.0355, 0.035, 1); pb.inputs['Roughness'].default_value = 0.82
                if base == 'Glass': pb.inputs['Base Color'].default_value = (0.78, 0.86, 0.82, 1)     # a car's glass is faintly green
                if base.startswith('Paint'):
                    _paints.append(m)
                    for n_ in m.node_tree.nodes:
                        if n_.type == 'NORMAL_MAP': n_.inputs['Strength'].default_value = 0.15      # (at full strength the paint's grain read as specks of noise)
                    if base.startswith('Paint 2') and DAY:
                        # the model's second colour (sills, lower bumpers, the roof panel, the mirror caps): satin, a shade lighter,
                        # so the car is not one black shape from wheel arch to roof
                        pb.inputs['Base Color'].default_value = (0.07, 0.071, 0.075, 1); pb.inputs['Metallic'].default_value = 0.4
                        pb.inputs['Roughness'].default_value = 0.42; pb.inputs['Coat Weight'].default_value = 0.5; pb.inputs['Coat Roughness'].default_value = 0.12
        print('CAR materials given their own colours:', _fixed, flush=True)
    except Exception:
        import traceback; traceback.print_exc()
    # ---- the wheels as the model stands: the front pair is turned 30 degrees and each wheel is at whatever angle its maker left
    # it, which puts two calipers under the axle. Straight ahead here, each wheel turned so that its caliper sits where a car's
    # does: behind the axle and above it at the front, ahead of the axle and above it at the rear. (Frames and the exported car;
    # the game steers and spins its own wheels.)
    try:
        import re as _re2
        bpy.context.view_layer.update(); _posed = []
        for _w in [o for o in car_objs if _re2.match(r'^Wheel(Front|Rear)[LR](\.\d+)?$', o.name)]:
            _cal = [c for c in _w.children if 'BrakePad' in c.name]
            _w.rotation_mode = 'XYZ'; _want = Vector((0, 0.75, 0.66)) if 'Front' in _w.name else Vector((0, -0.75, 0.66))    # forward is -Y here
            _best = (-9.0, 0.0)
            for _k in range(72 if _cal else 0):
                _w.rotation_euler = (math.radians(_k * 5), 0, 0); bpy.context.view_layer.update()
                _cc = sum((_cal[0].matrix_world @ Vector(b) for b in _cal[0].bound_box), Vector()) / 8 - _w.matrix_world.translation
                _sc = _cc.normalized().dot(_want)
                if _sc > _best[0]: _best = (_sc, math.radians(_k * 5))
            _w.rotation_euler = (_best[1], 0, 0); _posed.append((_w.name, round(math.degrees(_best[1])), round(_best[0], 2)))
        bpy.context.view_layer.update(); print('CAR wheels straight, calipers set:', _posed, flush=True)
    except Exception:
        import traceback; traceback.print_exc()
    bpy.context.view_layer.update()
    # ---- (23 December, afternoon) the skin's details: shut lines with rolled edges, intakes with slats, the bumper's seam,
    # reflectors, a rain lamp, a fuel flap, louvres over the front wheels, strips of light inside the tail lamps. From behind the
    # car was one smooth black shell. Laid on the body's own surface by rays (car/details.py, which also draws itself outside
    # Blender); built before the tail's corners are raised below, so they rise with the body. Plain materials: the game's car
    # carries them as well (CAR_DETAILS=0 leaves them out).
    if DAY and os.environ.get('CAR_DETAILS', '1') == '1':
        try:
            import sys as _sys, numpy as _cnp
            from mathutils.bvhtree import BVHTree as _CBV
            _sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'car')); import details as _det
            def _tree(sel):
                V_ = []; F_ = []
                for o in sel:
                    b0 = len(V_); V_ += [o.matrix_world @ v.co for v in o.data.vertices]; F_ += [tuple(b0 + i for i in pl.vertices) for pl in o.data.polygons]
                return _CBV.FromPolygons(V_, F_)
            _is = lambda o, keys: any(m_ and m_.name.startswith(keys) for m_ in o.data.materials)
            _skin = _tree([o for o in car_objs if o.type == 'MESH' and o.name.startswith('Body') and not o.name.startswith('BodyWind') and 'Under' not in o.name and not _is(o, ('Glass',))])
            _lamps_o = [o for o in car_objs if o.type == 'MESH' and _is(o, ('Brakelight',))]; _lampt = _tree(_lamps_o) if _lamps_o else _skin
            _from = {'rear': lambda u, v: ((u, 6, v), (0, -1, 0)), 'lamp': lambda u, v: ((u, 6, v), (0, -1, 0)), 'front': lambda u, v: ((u, -6, v), (0, 1, 0)),
                     'side+': lambda u, v: ((6, u, v), (-1, 0, 0)), 'side-': lambda u, v: ((-6, u, v), (1, 0, 0)), 'top': lambda u, v: ((v, u, 6), (0, 0, -1))}
            def _hit(view, u, v):
                o_, d_ = _from[view](float(u), float(v)); d_ = Vector(d_); l_, n_, i_, r_ = (_lampt if view == 'lamp' else _skin).ray_cast(Vector(o_), d_)
                if l_ is None: return None
                if n_.dot(d_) > 0: n_ = -n_
                return _cnp.array(l_), _cnp.array(n_)
            def _dm(name, col, rough, metal=0.0, coat=0.0, glow=0.0):
                m_ = bpy.data.materials.new(name); m_.use_nodes = True; b_ = m_.node_tree.nodes['Principled BSDF']
                b_.inputs['Base Color'].default_value = (col[0], col[1], col[2], 1); b_.inputs['Roughness'].default_value = rough; b_.inputs['Metallic'].default_value = metal; b_.inputs['Coat Weight'].default_value = coat
                if glow: b_.inputs['Emission Color'].default_value = (col[0], col[1], col[2], 1); b_.inputs['Emission Strength'].default_value = glow
                return m_
            _dmat = {'gap': _dm('skin_gap', (0.004, 0.004, 0.004), 0.8), 'trim': _dm('skin_frame', (0.12, 0.121, 0.126), 0.38, 0.65, 0.3), 'edge': _dm('skin_edge', (0.07, 0.071, 0.076), 0.25, 0.7, 1.0),
                     'reflector': _dm('skin_reflector', (0.42, 0.012, 0.01), 0.18, 0.0, 1.0), 'amber': _dm('skin_amber', (0.6, 0.2, 0.01), 0.2, 0.0, 1.0),
                     'rain': _dm('skin_rain', (0.35, 0.012, 0.01), 0.2, 0.0, 1.0), 'led': _dm('skin_led', (1.0, 0.05, 0.03), 0.3, 0.0, 0.0, 9.0)}
            # (23 December, night: in the frames the tail is built as car/tail.py says, with openings, lamps with depth, a two-part wing and
            #  so on; its shapes are made here, before anything is changed, and set up further down. CAR_TAIL=0: the older tail.)
            _tparts = None
            if not AREA_RUN and os.environ.get('CAR_TAIL', '1') == '1':
                try:
                    import tail as _tail; _tparts = _tail.build(_hit); print('CAR tail shapes:', len(_tparts), flush=True)
                except Exception:
                    import traceback; traceback.print_exc()
            _group = {}; _n = 0
            for nm_, mt_, V_, F_ in _det.build(_hit, ('grille', 'corner', 'lamp', 'rain', 'reflector') if _tparts else ()):
                if mt_ == 'led' and AREA_RUN: continue                # (the phone lights its lamps itself)
                g_ = _group.setdefault(mt_, ([], [])); b0 = len(g_[0]); g_[0].extend([tuple(map(float, q)) for q in V_]); g_[1].extend([tuple(b0 + int(i) for i in f) for f in F_]); _n += len(F_)
            for mt_, (V_, F_) in _group.items():
                me_ = bpy.data.meshes.new('skin_' + mt_); me_.from_pydata(V_, [], F_); me_.update()
                for pl in me_.polygons: pl.use_smooth = True
                o_ = bpy.data.objects.new('skin_' + mt_, me_); scn.collection.objects.link(o_); me_.materials.append(_dmat[mt_]); o_.parent = rig; car_objs.append(o_)
            # the game's name in cast letters under the tail grille, each corner laid on the skin (seen from behind, +X is on the left)
            try:
                cu_ = bpy.data.curves.new('skin_name', 'FONT'); cu_.body = 'SALTLINE'; cu_.size = 0.062; cu_.space_character = 1.7; cu_.align_x = 'CENTER'; cu_.resolution_u = 3; cu_.extrude = 0.002; cu_.offset = 0.0012
                to_ = bpy.data.objects.new('skin_name_t', cu_); scn.collection.objects.link(to_); bpy.context.view_layer.update()
                me_ = bpy.data.meshes.new_from_object(to_.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(to_, do_unlink=True)
                for v in me_.vertices:
                    h_ = _hit('rear', -v.co.x, 0.53 + v.co.y)
                    if h_ is not None: v.co = Vector(h_[0] + h_[1] * (0.0025 + v.co.z))
                me_.materials.clear(); me_.materials.append(_dm('skin_name', (0.62, 0.62, 0.63), 0.28, 1.0)); me_.update()
                o_ = bpy.data.objects.new('skin_name', me_); scn.collection.objects.link(o_); o_.parent = rig; car_objs.append(o_)
                print('CAR name set on the tail:', len(me_.polygons), 'faces', flush=True)
            except Exception:
                import traceback; traceback.print_exc()
            if not AREA_RUN:
                for o in _lamps_o:                                       # the lens darker, so the strips inside it read as the lamp
                    for m_ in o.data.materials:
                        if m_ and m_.name.startswith('Brakelight'): m_.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 0.12
            bpy.context.view_layer.update(); print('CAR details:', {k: len(v[1]) for k, v in _group.items()}, 'faces', flush=True)
        except Exception:
            import traceback; traceback.print_exc()
    if not AREA_RUN:
        # The model's tail reaches almost to the road and hides the rear tyres from the chase camera: its outer corners are
        # raised over the wheels (the phone does the same when it loads the car, so the exported car is left as it is).
        _W = ('tire', 'tyre', 'rim', 'disc', 'wheel', 'brake', 'hub', 'lug')
        _ms = [o for o in car_objs if o.type == 'MESH']
        _all = [o.matrix_world @ v.co for o in _ms for v in o.data.vertices]
        _xc = (min(p.x for p in _all) + max(p.x for p in _all)) / 2; _yc = (min(p.y for p in _all) + max(p.y for p in _all)) / 2; _z0 = min(p.z for p in _all)
        def _sm(a_, b_, x_):
            t_ = min(1.0, max(0.0, (x_ - a_) / (b_ - a_))); return t_ * t_ * (3 - 2 * t_)
        for o in _ms:
            wheel_v = set()
            for pl in o.data.polygons:
                mt = o.data.materials[pl.material_index] if pl.material_index < len(o.data.materials) else None
                if mt and any(k in mt.name.lower() for k in _W) and 'light' not in mt.name.lower(): wheel_v.update(pl.vertices)
            inv = o.matrix_world.inverted()
            for v in o.data.vertices:
                if v.index in wheel_v: continue
                w_ = o.matrix_world @ v.co; xf = -(w_.y - _yc); lat = abs(w_.x - _xc); zz = w_.z - _z0      # forward is -Y here
                k_ = _sm(-1.25, -1.75, xf) * _sm(0.48, 0.64, lat)
                if zz < 0.5 and k_ > 0: w_.z = _z0 + zz + (0.5 - (0.5 - zz) * 0.12 - zz) * k_; v.co = inv @ w_
    # carbon swan-neck wing and splitter, like the game's build
    pts = [o.matrix_world @ Vector(c) for o in car_objs if o.type == 'MESH' for c in o.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))); mx_ = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    carb = bpy.data.materials.new('carbon'); carb.use_nodes = True; cbn = carb.node_tree.nodes['Principled BSDF']
    cbn.inputs['Base Color'].default_value = (0.012, 0.013, 0.015, 1); cbn.inputs['Roughness'].default_value = 0.3; cbn.inputs['Coat Weight'].default_value = 1.0
    if DAY:
        # clear-coated carbon: nearly black under a deep gloss, so the wing mirrors the sky and the palms instead of lying there as a
        # grey board (satin at 0.42 it read as plastic). Plain numbers: the game's car carries them.
        cbn.inputs['Base Color'].default_value = (0.014, 0.015, 0.017, 1); cbn.inputs['Roughness'].default_value = 0.3; cbn.inputs['Coat Weight'].default_value = 1.0; cbn.inputs['Coat Roughness'].default_value = 0.04
        if not AREA_RUN:
            # the twill weave under the coat: fine diagonal bands, a little more and a little less shine (frames only: a node graph)
            _cn = carb.node_tree; _tc = _cn.nodes.new('ShaderNodeTexCoord'); _wv = _cn.nodes.new('ShaderNodeTexWave'); _wv.inputs['Scale'].default_value = 160.0; _wv.wave_type = 'BANDS'; _wv.bands_direction = 'DIAGONAL'
            _cn.links.new(_tc.outputs['Object'], _wv.inputs['Vector'])
            _mr = _cn.nodes.new('ShaderNodeMapRange'); _mr.inputs[3].default_value = 0.22; _mr.inputs[4].default_value = 0.4; _cn.links.new(_wv.outputs['Fac'], _mr.inputs[0]); _cn.links.new(_mr.outputs[0], cbn.inputs['Roughness'])
    def box(name, size, loc, rot=(0, 0, 0)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.active_object; o.name = name
        o.scale = size; o.data.materials.append(carb); o.parent = rig; car_objs.append(o); return o
    span = min(1.9, (mx_.x - mn.x) * 0.78); rear = mn.y   # glTF +Z (front) becomes Blender -Y, so the rear is max y
    rear = mx_.y
    def foil(name, span_, chord, loc, tilt):
        # a wing's own section (rounded nose, thin tail kicked up, as a car's wing is: it pushes down), not a plank
        import bmesh as _bmf
        bm_ = _bmf.new(); N_ = 14; rings = []
        for xs in (-span_ / 2, span_ / 2):
            ring = []
            for side in (1, -1):
                for k in (range(N_ + 1) if side == 1 else range(N_ - 1, 0, -1)):
                    t = (k / N_) ** 1.6; th = 0.6 * 0.09 * chord * (2.969 * math.sqrt(t) - 1.26 * t - 3.516 * t * t + 2.843 * t ** 3 - 1.015 * t ** 4)
                    ring.append(bm_.verts.new((xs, (t - 0.5) * chord, 0.07 * chord * t * t + side * th)))
            rings.append(ring)
        M_ = len(rings[0])
        for k in range(M_): bm_.faces.new((rings[0][k], rings[0][(k + 1) % M_], rings[1][(k + 1) % M_], rings[1][k]))
        bm_.faces.new(rings[0][::-1]); bm_.faces.new(rings[1])
        _bmf.ops.recalc_face_normals(bm_, faces=bm_.faces[:])
        me_ = bpy.data.meshes.new(name); bm_.to_mesh(me_); bm_.free()
        for pl in me_.polygons: pl.use_smooth = len(pl.vertices) == 4
        o = bpy.data.objects.new(name, me_); scn.collection.objects.link(o); o.location = loc; o.rotation_euler = (tilt, 0, 0)
        o.data.materials.append(carb); o.parent = rig; car_objs.append(o); return o
    def plate(name, prof, x, thick):
        # a flat plate cut to a side-view outline (y back, z up), `thick` across the car
        import bmesh as _bmp
        bm_ = _bmp.new(); a_ = [bm_.verts.new((x - thick / 2, y_, z_)) for y_, z_ in prof]; b_ = [bm_.verts.new((x + thick / 2, y_, z_)) for y_, z_ in prof]
        n_ = len(prof); bm_.faces.new(a_); bm_.faces.new(b_[::-1])
        for k in range(n_): bm_.faces.new((a_[k], b_[k], b_[(k + 1) % n_], a_[(k + 1) % n_]))
        _bmp.ops.recalc_face_normals(bm_, faces=bm_.faces[:])
        me_ = bpy.data.meshes.new(name); bm_.to_mesh(me_); bm_.free()
        o = bpy.data.objects.new(name, me_); scn.collection.objects.link(o); o.data.materials.append(carb); o.parent = rig; car_objs.append(o); return o
    # (the wing stands on the tail, behind the rear glass, its trailing edge just past the body: at 32 cm in from the tail its posts
    #  came down through the glass)
    wy = rear - 0.12; wz = mx_.z + 0.07
    def _deck(x_, y_):
        best = None
        for o in car_objs:
            if o.type != 'MESH' or not o.name.startswith('Body') or 'Window' in o.name or 'Windshield' in o.name or 'window' in o.name: continue
            inv = o.matrix_world.inverted(); ok, loc, nrm, idx = o.ray_cast(inv @ Vector((x_, y_, 3.0)), (inv.to_3x3() @ Vector((0, 0, -1))).normalized())
            if ok:
                z_ = (o.matrix_world @ loc).z
                if best is None or z_ > best: best = z_
        return best
    try:
        # (tilted the way a car's wing is: trailing edge up, so the air pushes it down)
        foil('wing', span, 0.36, (0, wy, wz), math.radians(7))
    except Exception:
        import traceback; traceback.print_exc(); box('wing', (span, 0.36, 0.035), (0, wy, wz), (math.radians(8), 0, 0))
    try:
        # end plates cut to shape (low at the nose, full height from the middle back, the tail raked), 6 mm of carbon; the lip along
        # the trailing edge; two pylons from the deck, swept back, 12 mm thick (as boxes: two boards and two posts)
        for sx in (1, -1): plate('endplate', [(wy - 0.2, wz - 0.03), (wy - 0.05, wz - 0.075), (wy + 0.17, wz - 0.075), (wy + 0.215, wz + 0.082), (wy + 0.06, wz + 0.082), (wy - 0.2, wz + 0.022)], sx * span / 2, 0.006)
        box('gurney', (span, 0.004, 0.018), (0, wy + 0.178, wz + 0.058))
        bpy.context.view_layer.update()
        for sx in (0.33, -0.33):
            zb = _deck(sx, wy - 0.11)
            if zb is None or zb > wz - 0.08 or zb < wz - 0.6: zb = wz - 0.3
            plate('pylon', [(wy - 0.2, zb - 0.04), (wy - 0.02, zb - 0.04), (wy + 0.1, wz - 0.01), (wy - 0.04, wz - 0.012)], sx, 0.012)
        print('CAR wing on the tail: deck at', zb, 'wing at', round(wz, 2), flush=True)
    except Exception:
        import traceback; traceback.print_exc()
        for sx in (1, -1): box('endplate', (0.01, 0.4, 0.17), (sx * span / 2, rear - 0.31, mx_.z + 0.075))
        for sx in (0.32, -0.32): box('neck', (0.016, 0.18, 0.34), (sx, rear - 0.42, mx_.z - 0.08), (math.radians(20), 0, 0))
    # (the splitter: a thin lip under the nose, its front edge just behind the nose's own; as a plank 82% of the car wide and 32 cm
    #  deep its square corners stood out past the rounded bumper like a board laid in front of the car)
    box('splitter', ((mx_.x - mn.x) * 0.56, 0.2, 0.018), (0, mn.y + 0.14, 0.085))
    # (the full-width light bar is gone: a straight bar through a curved tail, it showed only as two red dashes sticking out of the
    #  corners. The model has its own tail lamps.)
    box('diffuser', ((mx_.x - mn.x) * 0.6, 0.45, 0.02), (0, rear - 0.3, 0.16), (math.radians(-12), 0, 0))
    for k in range(-3, 4): box('fin', (0.008, 0.42, 0.11), (k * 0.17, rear - 0.28, 0.2))
    # twin exhaust tips, one each side of the plate: polished steel tubes with a sooted throat (as solid dark discs they were two
    # black dots; at 16 cm from the middle they also stood inside the plate)
    ex = bpy.data.materials.new('exhaust'); ex.use_nodes = True; exb = ex.node_tree.nodes['Principled BSDF']; exb.inputs['Base Color'].default_value = (0.66, 0.63, 0.58, 1); exb.inputs['Metallic'].default_value = 1.0; exb.inputs['Roughness'].default_value = 0.2
    soot = bpy.data.materials.new('soot'); soot.use_nodes = True; sob = soot.node_tree.nodes['Principled BSDF']; sob.inputs['Base Color'].default_value = (0.008, 0.008, 0.008, 1); sob.inputs['Roughness'].default_value = 0.95
    for sx in (0.31, -0.31):
        try:
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.05, depth=0.2, end_fill_type='NOTHING', location=(sx, rear - 0.07, 0.3), rotation=(math.radians(90), 0, 0)); ep = bpy.context.active_object
            ep.name = 'exhaust_tip'; sm_ = ep.modifiers.new('wall', 'SOLIDIFY'); sm_.thickness = 0.006; sm_.offset = -1.0
            for pl in ep.data.polygons: pl.use_smooth = True
            ep.data.materials.append(ex); ep.parent = rig; car_objs.append(ep)
            bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.046, depth=0.012, location=(sx, rear - 0.12, 0.3), rotation=(math.radians(90), 0, 0)); et = bpy.context.active_object
            et.name = 'exhaust_throat'; et.data.materials.append(soot); et.parent = rig; car_objs.append(et)
        except Exception:
            import traceback; traceback.print_exc()
    # a red tow strap hanging from the tail, set on the body's own surface (a ray from behind finds it)
    try:
        bpy.context.view_layer.update()
        def _body_hit(origin, direction):
            best = None
            for o in car_objs:
                if o.type != 'MESH' or not o.name.startswith('Body') or 'Window' in o.name or 'Windshield' in o.name: continue
                inv = o.matrix_world.inverted(); ok, loc, nrm, idx = o.ray_cast(inv @ origin, (inv.to_3x3() @ direction).normalized())
                if ok:
                    w_ = o.matrix_world @ loc
                    if best is None or (w_ - origin).length < (best - origin).length: best = w_
            return best
        h_ = _body_hit(Vector((-0.55, rear + 1.0, 0.4)), Vector((0, -1, 0)))
        if h_ is not None:
            strap = bpy.data.materials.new('tow_strap'); strap.use_nodes = True; stb = strap.node_tree.nodes['Principled BSDF']; stb.inputs['Base Color'].default_value = (0.5, 0.02, 0.015, 1); stb.inputs['Roughness'].default_value = 0.85
            bpy.ops.mesh.primitive_cube_add(size=1, location=(h_.x, h_.y + 0.004, h_.z - 0.035)); ts = bpy.context.active_object; ts.name = 'tow_strap'; ts.scale = (0.034, 0.012, 0.115)
            ts.data.materials.append(strap); ts.parent = rig; car_objs.append(ts)
            print('CAR tow strap at', [round(v, 2) for v in h_], flush=True)
    except Exception:
        import traceback; traceback.print_exc()
    # ---- somebody is driving it: a helmet, shoulders and arms to the wheel, in the middle seat (the wheel is on the car's centre
    # line, 0.93 m ahead of the middle, rim at 0.50-0.82 m). Seen through the glass as a pale helmet over a dark suit.
    try:
        def _mat1(name, col, rough, metal=0.0, coat=0.0):
            m_ = bpy.data.materials.new(name); m_.use_nodes = True; b_ = m_.node_tree.nodes['Principled BSDF']
            b_.inputs['Base Color'].default_value = (col[0], col[1], col[2], 1); b_.inputs['Roughness'].default_value = rough; b_.inputs['Metallic'].default_value = metal; b_.inputs['Coat Weight'].default_value = coat
            return m_
        _suit = _mat1('driver_suit', (0.022, 0.022, 0.026), 0.75); _helm = _mat1('driver_helmet', (0.72, 0.72, 0.7), 0.25, 0.0, 1.0); _visor = _mat1('driver_visor', (0.006, 0.006, 0.008), 0.06, 0.0, 1.0)
        def _ball(name, loc, scl, mat_, r=1.0):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=r, location=loc); o_ = bpy.context.active_object; o_.name = name; o_.scale = scl
            for pl in o_.data.polygons: pl.use_smooth = True
            o_.data.materials.append(mat_); o_.parent = rig; car_objs.append(o_); return o_
        def _limb(name, a_, b_, r, mat_):
            d_ = Vector(b_) - Vector(a_); bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=r, depth=d_.length, location=(Vector(a_) + Vector(b_)) / 2); o_ = bpy.context.active_object; o_.name = name
            o_.rotation_euler = Vector((0, 0, 1)).rotation_difference(d_.normalized()).to_euler()
            for pl in o_.data.polygons: pl.use_smooth = True
            o_.data.materials.append(mat_); o_.parent = rig; car_objs.append(o_); return o_
        _ball('driver_helmet', (0, -0.30, 0.955), (0.122, 0.136, 0.124), _helm)
        _ball('driver_visor', (0, -0.352, 0.962), (0.104, 0.1, 0.062), _visor)
        _ball('driver_chest', (0, -0.235, 0.62), (0.2, 0.125, 0.27), _suit)
        _ball('driver_shoulders', (0, -0.26, 0.795), (0.245, 0.1, 0.075), _suit)
        for sx in (1, -1):
            _limb('driver_arm', (sx * 0.215, -0.29, 0.775), (sx * 0.25, -0.58, 0.63), 0.046, _suit)
            _limb('driver_forearm', (sx * 0.25, -0.58, 0.63), (sx * 0.165, -0.9, 0.68), 0.04, _suit)
            _ball('driver_glove', (sx * 0.165, -0.905, 0.68), (0.05, 0.055, 0.05), _suit)
        print('CAR driver seated', flush=True)
    except Exception:
        import traceback; traceback.print_exc()
    # ---- a car that has been driven (the frames rendered here; a node graph does not reach the game's car): two satin stripes
    # over the bonnet and the tail in the main colour, and road dust low on the body, thickest at the sills, lifting the gloss there
    if DAY and not AREA_RUN:
        for m in _paints:
            try:
                nt_ = m.node_tree; N_ = nt_.nodes; L_ = nt_.links; pb = N_.get('Principled BSDF'); main = not m.name.startswith('Paint 2')
                tc_ = N_.new('ShaderNodeTexCoord'); tc_.object = rig; sp_ = N_.new('ShaderNodeSeparateXYZ'); L_.new(tc_.outputs['Object'], sp_.inputs[0])
                def _mr(sock, a_, b_, lo=0.0, hi=1.0):
                    n_ = N_.new('ShaderNodeMapRange'); n_.inputs[1].default_value = a_; n_.inputs[2].default_value = b_; n_.inputs[3].default_value = lo; n_.inputs[4].default_value = hi; L_.new(sock, n_.inputs[0]); return n_.outputs[0]
                def _mt(op, a_, b_=None):
                    n_ = N_.new('ShaderNodeMath'); n_.operation = op
                    for k_, v_ in enumerate((a_, b_)):
                        if v_ is None: continue
                        if isinstance(v_, (int, float)): n_.inputs[k_].default_value = v_
                        else: L_.new(v_, n_.inputs[k_])
                    return n_.outputs[0]
                def _val(x_):
                    n_ = N_.new('ShaderNodeValue'); n_.outputs[0].default_value = x_; return n_.outputs[0]
                def _rgb(c_):
                    n_ = N_.new('ShaderNodeRGB'); n_.outputs[0].default_value = (c_[0], c_[1], c_[2], 1); return n_.outputs[0]
                def _fmix(f_, a_, b_):                # (a number mixed with a number: the Mix node's own number sockets, 2 and 3)
                    n_ = N_.new('ShaderNodeMix'); n_.data_type = 'FLOAT'; L_.new(f_, n_.inputs[0]); L_.new(a_, n_.inputs[2]); L_.new(b_, n_.inputs[3]); return n_.outputs[0]
                if main and os.environ.get('CAR_BLUE', '1') != '0':
                    # midnight blue metallic under a hard clear coat: the flakes turn bright where they face the light and near black where they do not (the
                    # colour of the metal goes from blue at the edge-on side to steel facing), so the body's curves draw themselves; plain grey metal read as plastic
                    pb.inputs['Metallic'].default_value = 0.92; pb.inputs['Roughness'].default_value = 0.27; pb.inputs['Coat Roughness'].default_value = 0.008; pb.inputs['Coat IOR'].default_value = 1.62
                    lw_ = N_.new('ShaderNodeLayerWeight'); lw_.inputs['Blend'].default_value = 0.42; col = mix(nt_, lw_.outputs['Facing'], _rgb((0.030, 0.062, 0.130)), _rgb((0.006, 0.012, 0.034)))
                    fk_ = N_.new('ShaderNodeTexVoronoi'); fk_.inputs['Scale'].default_value = 900.0; L_.new(tc_.outputs['Object'], fk_.inputs['Vector']); fs_ = N_.new('ShaderNodeSeparateColor'); L_.new(fk_.outputs['Color'], fs_.inputs[0])
                    fh_ = N_.new('ShaderNodeHueSaturation'); L_.new(col, fh_.inputs['Color']); L_.new(_mr(fs_.outputs[0], 0.0, 1.0, 0.7, 1.45), fh_.inputs['Value']); col = fh_.outputs['Color']
                else: col = _rgb(pb.inputs['Base Color'].default_value[:3])
                rou = _val(pb.inputs['Roughness'].default_value)
                met = _val(pb.inputs['Metallic'].default_value); coat = _val(pb.inputs['Coat Weight'].default_value)
                if main and os.environ.get('CAR_STRIPES', '1') == '1':
                    ax_ = _mt('ABSOLUTE', sp_.outputs['X']); st_ = _mt('MINIMUM', _mr(ax_, 0.075, 0.085), _mr(ax_, 0.205, 0.195))
                    col = mix(nt_, st_, col, _rgb((0.2, 0.202, 0.21))); rou = _fmix(st_, rou, _val(0.46)); coat = _fmix(st_, coat, _val(0.2))
                no_ = N_.new('ShaderNodeTexNoise'); no_.inputs['Scale'].default_value = 7.0; no_.inputs['Detail'].default_value = 5.0; L_.new(tc_.outputs['Object'], no_.inputs['Vector'])
                low_ = _mr(sp_.outputs['Z'], 0.58, 0.1); du_ = _mt('MULTIPLY', _mt('MULTIPLY', low_, low_), _mr(no_.outputs['Fac'], 0.3, 0.72, 0.3, 1.0))
                _washed = os.environ.get('CLEAN', '1') != '0'; du_ = _mt('MULTIPLY', du_, 0.0 if _washed else float(os.environ.get('CAR_DUST', '0.85')))
                # the air behind a car drops its dust on the tail: a thin uneven film there, thicker toward the bumper
                tail_ = _mt('MULTIPLY', _mr(sp_.outputs['Y'], 1.45, 1.85), _mr(sp_.outputs['Z'], 1.0, 0.35, 0.35, 1.0))
                du_ = _mt('ADD', du_, _mt('MULTIPLY', tail_, _mr(no_.outputs['Fac'], 0.3, 0.7, 0.0 if _washed else 0.05, 0.0 if _washed else 0.2)))
                col = mix(nt_, du_, col, _rgb((0.2, 0.165, 0.12))); rou = _fmix(du_, rou, _val(0.8))
                met = _fmix(du_, met, _val(0.0)); coat = _fmix(du_, coat, _val(0.0))
                L_.new(col, pb.inputs['Base Color']); L_.new(rou, pb.inputs['Roughness']); L_.new(met, pb.inputs['Metallic']); L_.new(coat, pb.inputs['Coat Weight'])
            except Exception:
                import traceback; traceback.print_exc()
        print('CAR paint: stripes and road dust on', [m.name for m in _paints], flush=True)
    # ---- (23 December, night) the tail of the frames: car/tail.py's shapes with their materials, the paint cut open where the
    # openings are, tyres with tread, and glass that lets the light into the cabin. Last here, so whatever fails leaves the older thing.
    if DAY and not AREA_RUN and globals().get('_tparts'):
        _new = []
        def _tm(name, col, rough, metal=0.0, coat=0.0, crough=0.03, glow=0.0):
            m_ = bpy.data.materials.new('tail_' + name); m_.use_nodes = True; b_ = m_.node_tree.nodes['Principled BSDF']
            b_.inputs['Base Color'].default_value = (col[0], col[1], col[2], 1); b_.inputs['Roughness'].default_value = rough; b_.inputs['Metallic'].default_value = metal
            b_.inputs['Coat Weight'].default_value = coat; b_.inputs['Coat Roughness'].default_value = crough
            if glow: b_.inputs['Emission Color'].default_value = (col[0], col[1], col[2], 1); b_.inputs['Emission Strength'].default_value = glow
            return m_
        def _nmath(nt_, op, a_, b_=None, c_=None):
            n_ = nt_.nodes.new('ShaderNodeMath'); n_.operation = op
            for k_, v_ in enumerate((a_, b_, c_)):
                if v_ is None: continue
                if isinstance(v_, (int, float)): n_.inputs[k_].default_value = v_
                else: nt_.links.new(v_, n_.inputs[k_])
            return n_.outputs[0]
        try:
            _TM = {'blade': _tm('blade', (0.075, 0.077, 0.082), 0.32, 0.6, 0.5), 'wire': _tm('wire', (0.2, 0.2, 0.21), 0.36, 0.9), 'duct': _tm('duct', (0.004, 0.004, 0.004), 0.9),
                   'frame': _tm('frame', (0.05, 0.051, 0.055), 0.3, 0.6, 0.8, 0.06), 'lens': _tm('lens', (0.9, 0.86, 0.86), 0.0), 'guide': _tm('guide', (1.0, 0.03, 0.016), 0.3, glow=3.0),
                   'cup': _tm('cup', (0.55, 0.03, 0.025), 0.18, 1.0), 'dot': _tm('dot', (1.0, 0.045, 0.025), 0.4, glow=1.6), 'prism': _tm('prism', (0.4, 0.012, 0.01), 0.14, 0.0, 1.0), 'case': _tm('case', (0.02, 0.02, 0.021), 0.42, 0.0, 0.3, 0.1),
                   'steel': _tm('steel', (0.66, 0.63, 0.58), 0.16, 1.0), 'burnt': _tm('burnt', (0.30, 0.25, 0.21), 0.36, 1.0), 'carbon': _tm('carbon', (0.02, 0.021, 0.023), 0.33, 0.0, 1.0), 'bolt': _tm('bolt', (0.5, 0.5, 0.5), 0.3, 1.0),
                   'strap': _tm('strap', (0.36, 0.012, 0.01), 0.85), 'shaft': _tm('shaft', (0.35, 0.35, 0.36), 0.38, 1.0), 'rubber': _tm('rubber', (0.015, 0.015, 0.015), 0.6), 'arm': _tm('arm', (0.16, 0.162, 0.17), 0.42, 0.9), 'cover': _tm('cover', (0.34, 0.02, 0.014), 0.38, 0.35, 0.3, 0.1)}
            # the lamp's glass: clear, with the sky's reflection on its outer side only
            nt_ = _TM['lens'].node_tree; N_ = nt_.nodes; tr_ = N_.new('ShaderNodeBsdfTransparent'); tr_.inputs[0].default_value = (0.92, 0.87, 0.87, 1); gs_ = N_.new('ShaderNodeBsdfGlossy'); gs_.inputs['Roughness'].default_value = 0.01
            lw_ = N_.new('ShaderNodeLayerWeight'); lw_.inputs['Blend'].default_value = 0.5; ms_ = N_.new('ShaderNodeMixShader')
            nt_.links.new(_nmath(nt_, 'ADD', _nmath(nt_, 'MULTIPLY', _nmath(nt_, 'POWER', lw_.outputs['Facing'], 5.0), 0.9), 0.045), ms_.inputs[0])
            nt_.links.new(tr_.outputs[0], ms_.inputs[1]); nt_.links.new(gs_.outputs[0], ms_.inputs[2]); nt_.links.new(ms_.outputs[0], [n for n in N_ if n.type == 'OUTPUT_MATERIAL'][0].inputs['Surface'])
            # the light guide: brightest along its middle, as a lit rod is
            nt_ = _TM['guide'].node_tree; lw_ = nt_.nodes.new('ShaderNodeLayerWeight'); lw_.inputs['Blend'].default_value = 0.5; mr_ = nt_.nodes.new('ShaderNodeMapRange'); mr_.inputs[3].default_value = 4.6; mr_.inputs[4].default_value = 0.9
            nt_.links.new(lw_.outputs['Facing'], mr_.inputs[0]); nt_.links.new(mr_.outputs[0], nt_.nodes['Principled BSDF'].inputs['Emission Strength'])
            # carbon: a two-by-two twill of 5 mm tows, each lying a little brighter or darker under the lacquer
            nt_ = _TM['carbon'].node_tree; N_ = nt_.nodes; tc_ = N_.new('ShaderNodeTexCoord'); tc_.object = rig; sp_ = N_.new('ShaderNodeSeparateXYZ'); nt_.links.new(tc_.outputs['Object'], sp_.inputs[0]); X_, Y_, Z_ = sp_.outputs
            a_ = _nmath(nt_, 'FLOOR', _nmath(nt_, 'DIVIDE', _nmath(nt_, 'ADD', X_, Z_), 0.005)); b_ = _nmath(nt_, 'FLOOR', _nmath(nt_, 'DIVIDE', _nmath(nt_, 'SUBTRACT', Y_, Z_), 0.005))
            tw_ = _nmath(nt_, 'LESS_THAN', _nmath(nt_, 'FLOORED_MODULO', _nmath(nt_, 'ADD', a_, b_), 4.0), 1.5); pb = N_['Principled BSDF']
            nt_.links.new(_nmath(nt_, 'MULTIPLY_ADD', tw_, -0.16, 0.42), pb.inputs['Roughness']); vm_ = N_.new('ShaderNodeCombineColor')
            for k_, c_ in enumerate((0.011, 0.0115, 0.0125)): nt_.links.new(_nmath(nt_, 'MULTIPLY_ADD', tw_, c_ * 2.2, c_), vm_.inputs[k_])
            nt_.links.new(vm_.outputs[0], pb.inputs['Base Color'])
            _tg = {}
            for nm_, mt_, V_, F_ in _tparts:
                g_ = _tg.setdefault(mt_, ([], [])); b0 = len(g_[0]); g_[0].extend(V_.tolist()); g_[1].extend([tuple(b0 + i for i in f) for f in F_])
            for mt_, (V_, F_) in _tg.items():
                me_ = bpy.data.meshes.new('tail_' + mt_); me_.from_pydata(V_, [], F_); me_.materials.append(_TM[mt_]); me_.update()
                for pl in me_.polygons: pl.use_smooth = True
                try: me_.set_sharp_from_angle(angle=math.radians(35))
                except Exception:
                    import traceback; traceback.print_exc()
                o_ = bpy.data.objects.new('tail_' + mt_, me_); scn.collection.objects.link(o_); o_.parent = rig; _new.append(o_)
            # the paint cut open (transparent) where the openings are
            for m in _paints:
                nt_ = m.node_tree; pb = nt_.nodes.get('Principled BSDF'); tc_ = nt_.nodes.new('ShaderNodeTexCoord'); tc_.object = rig; sp_ = nt_.nodes.new('ShaderNodeSeparateXYZ'); nt_.links.new(tc_.outputs['Object'], sp_.inputs[0])
                X_, Y_, Z_ = sp_.outputs; ax_ = _nmath(nt_, 'ABSOLUTE', X_); al_ = None
                for z0_, z1_, i0_, o0_, i1_, o1_, y_ in _tail.CUTS:
                    in_ = _nmath(nt_, 'MULTIPLY', _nmath(nt_, 'GREATER_THAN', Z_, z0_), _nmath(nt_, 'LESS_THAN', Z_, z1_)); in_ = _nmath(nt_, 'MULTIPLY', in_, _nmath(nt_, 'GREATER_THAN', Y_, y_))
                    ki_ = (i1_ - i0_) / (z1_ - z0_); ko_ = (o1_ - o0_) / (z1_ - z0_)
                    in_ = _nmath(nt_, 'MULTIPLY', in_, _nmath(nt_, 'GREATER_THAN', ax_, _nmath(nt_, 'MULTIPLY_ADD', Z_, ki_, i0_ - ki_ * z0_))); in_ = _nmath(nt_, 'MULTIPLY', in_, _nmath(nt_, 'LESS_THAN', ax_, _nmath(nt_, 'MULTIPLY_ADD', Z_, ko_, o0_ - ko_ * z0_)))
                    al_ = in_ if al_ is None else _nmath(nt_, 'MAXIMUM', al_, in_)
                nt_.links.new(_nmath(nt_, 'SUBTRACT', 1.0, al_), pb.inputs['Alpha'])
            # the older pieces these stand in for
            _gone = ('wing', 'endplate', 'gurney', 'pylon', 'neck', 'diffuser', 'fin', 'exhaust_tip', 'exhaust_throat', 'tow_strap'); _old = [o for o in car_objs if o.name.split('.')[0] in _gone] + [o for o in _lamps_o if o in car_objs]
            for o in _old: car_objs.remove(o)
            for o in _old: bpy.data.objects.remove(o, do_unlink=True)
            car_objs.extend(_new); print('CAR tail:', {k: len(v[1]) for k, v in _tg.items()}, 'faces;', len(_old), 'older pieces out', flush=True)
        except Exception:
            import traceback; traceback.print_exc()
            # (what is left behind must not stand in the pictures of the scenery: they are made with the car's own list hidden)
            for o in globals().get('_new', []):
                if o not in car_objs: car_objs.append(o)
        try:
            # tyres: one mesh for all wheels of a size, laid round each wheel's own axle (the narrowest way through the old tyre)
            _tread = _tm('tread', (0.030, 0.0295, 0.029), 0.72); _wall = _tm('sidewall', (0.017, 0.0168, 0.0165), 0.48); _tcache = {}; _nt = 0
            for o in list(car_objs):
                if o.type != 'MESH' or not any(m_ and m_.name.startswith('Tire') for m_ in o.data.materials) or not all(m_ and m_.name.startswith('Tire') for m_ in o.data.materials): continue
                C_ = _cnp.array([v.co[:] for v in o.data.vertices]); lo_, hi_ = C_.min(0), C_.max(0); d_ = hi_ - lo_; ax_ = int(d_.argmin()); c_ = (lo_ + hi_) / 2; R_ = float(max(d_)) / 2
                key = (ax_,) + tuple(round(float(v), 2) for v in list(c_) + list(d_)); print('CAR tyre', o.name, key, flush=True)
                if key not in _tcache:
                    V_, F_, w_ = _tail.tyre(R_, float(d_.min()), R_ * 0.81); Q_ = _cnp.empty_like(V_)
                    for k_ in range(3): Q_[:, (ax_ + k_) % 3] = V_[:, k_]
                    me_ = bpy.data.meshes.new('tyre'); me_.from_pydata((Q_ + c_).tolist(), [], F_); me_.materials.append(_tread); me_.materials.append(_wall); me_.update()
                    me_.polygons.foreach_set('material_index', w_); me_.polygons.foreach_set('use_smooth', [True] * len(F_)); me_.set_sharp_from_angle(angle=math.radians(35)); _tcache[key] = me_
                o.data = _tcache[key]; _nt += 1
            print('CAR tyres with tread:', _nt, 'of', len(_tcache), 'shapes', flush=True)
        except Exception:
            import traceback; traceback.print_exc()
        try:
            # the car's glass stopped every shadow ray, so no sunlight ever reached the cabin and the rear window was a grey sheet over
            # black: rays toward the light pass it now, a little tinted (what the camera sees of the glass stays real glass)
            for m in {m_ for o in car_objs if o.type == 'MESH' for m_ in o.data.materials if m_ and m_.name.startswith('Glass')}:
                nt_ = m.node_tree; ou_ = [n for n in nt_.nodes if n.type == 'OUTPUT_MATERIAL'][0]; was_ = ou_.inputs['Surface'].links[0].from_socket
                lp_ = nt_.nodes.new('ShaderNodeLightPath'); tr_ = nt_.nodes.new('ShaderNodeBsdfTransparent'); tr_.inputs[0].default_value = (0.88, 0.93, 0.9, 1); ms_ = nt_.nodes.new('ShaderNodeMixShader')
                nt_.links.new(lp_.outputs['Is Shadow Ray'], ms_.inputs[0]); nt_.links.new(was_, ms_.inputs[1]); nt_.links.new(tr_.outputs[0], ms_.inputs[2]); nt_.links.new(ms_.outputs[0], ou_.inputs['Surface'])
                pb = nt_.nodes.get('Principled BSDF')
                if pb: pb.inputs['IOR'].default_value = 1.4
            print('CAR glass lets the light in', flush=True)
        except Exception:
            import traceback; traceback.print_exc()
    rig.scale = (0.946, 0.946, 0.946)
    rig.location = Vector(S['car']['pos']); rig.rotation_euler = (0, 0, S['car']['yaw'] + math.pi / 2)
mark('car')

