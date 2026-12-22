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
                    pb.inputs['Base Color'].default_value = (0.02, 0.021, 0.024, 1); pb.inputs['Metallic'].default_value = 0.55
                    pb.inputs['Roughness'].default_value = 0.3; pb.inputs['Coat Weight'].default_value = 1.0; pb.inputs['Coat Roughness'].default_value = 0.02
            if m.name.startswith('Rim'):
                pb.inputs['Base Color'].default_value = (0.05, 0.05, 0.055, 1); pb.inputs['Metallic'].default_value = 0.9; pb.inputs['Roughness'].default_value = 0.3
            if m.name == 'Brake':
                pb.inputs['Base Color'].default_value = (0.75, 0.04, 0.03, 1)
            if m.name == 'Brakelight':
                pb.inputs['Emission Strength'].default_value = max(pb.inputs['Emission Strength'].default_value, 1.0) * (1.6 if DAY else 8)      # daylight: the lamps are on, not glowing
    bpy.context.view_layer.update()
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
        # bare carbon: a twill weave seen as fine diagonal bands of a little more and a little less shine, satin, not a mirror
        cbn.inputs['Roughness'].default_value = 0.42; cbn.inputs['Coat Weight'].default_value = 0.35; cbn.inputs['Coat Roughness'].default_value = 0.12
        _cn = carb.node_tree; _tc = _cn.nodes.new('ShaderNodeTexCoord'); _wv = _cn.nodes.new('ShaderNodeTexWave'); _wv.inputs['Scale'].default_value = 160.0; _wv.wave_type = 'BANDS'; _wv.bands_direction = 'DIAGONAL'
        _cn.links.new(_tc.outputs['Object'], _wv.inputs['Vector'])
        _mr = _cn.nodes.new('ShaderNodeMapRange'); _mr.inputs[3].default_value = 0.34; _mr.inputs[4].default_value = 0.5; _cn.links.new(_wv.outputs['Fac'], _mr.inputs[0]); _cn.links.new(_mr.outputs[0], cbn.inputs['Roughness'])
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
    try:
        foil('wing', span, 0.38, (0, rear - 0.32, mx_.z + 0.1), math.radians(-6))
    except Exception:
        import traceback; traceback.print_exc(); box('wing', (span, 0.36, 0.035), (0, rear - 0.32, mx_.z + 0.1), (math.radians(-8), 0, 0))
    for sx in (1, -1): box('endplate', (0.01, 0.4, 0.17), (sx * span / 2, rear - 0.31, mx_.z + 0.075))      # (a hand's height, the wing's own length: at 46 by 30 cm they were two black boards)
    for sx in (0.32, -0.32): box('neck', (0.016, 0.18, 0.34), (sx, rear - 0.42, mx_.z - 0.08), (math.radians(20), 0, 0))
    # (the splitter: a thin lip under the nose, its front edge just behind the nose's own; as a plank 82% of the car wide and 32 cm
    #  deep its square corners stood out past the rounded bumper like a board laid in front of the car)
    box('splitter', ((mx_.x - mn.x) * 0.56, 0.2, 0.018), (0, mn.y + 0.14, 0.085))
    # full-width LED light bar across the tail, carbon diffuser with fins, twin exhausts
    led = bpy.data.materials.new('led_bar'); led.use_nodes = True; lnt_ = led.node_tree; lnt_.nodes.clear()
    le_ = lnt_.nodes.new('ShaderNodeEmission'); le_.inputs['Color'].default_value = (1.0, 0.04, 0.02, 1); le_.inputs['Strength'].default_value = 3.0 if DAY else 35.0
    lo_ = lnt_.nodes.new('ShaderNodeOutputMaterial'); lnt_.links.new(le_.outputs[0], lo_.inputs['Surface'])
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, rear - 0.05, mn.z + (mx_.z - mn.z) * 0.62)); lb = bpy.context.active_object
    lb.scale = ((mx_.x - mn.x) * 0.66, 0.02, 0.018); lb.data.materials.append(led); lb.parent = rig; car_objs.append(lb)
    box('diffuser', ((mx_.x - mn.x) * 0.6, 0.45, 0.02), (0, rear - 0.3, 0.16), (math.radians(-12), 0, 0))
    for k in range(-3, 4): box('fin', (0.008, 0.42, 0.11), (k * 0.17, rear - 0.28, 0.2))
    ex = bpy.data.materials.new('exhaust'); ex.use_nodes = True; exb = ex.node_tree.nodes['Principled BSDF']; exb.inputs['Base Color'].default_value = (0.1, 0.085, 0.075, 1); exb.inputs['Metallic'].default_value = 1.0; exb.inputs['Roughness'].default_value = 0.5
    for sx in (0.16, -0.16):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=0.18, location=(sx, rear - 0.06, 0.3), rotation=(math.radians(90), 0, 0)); ep = bpy.context.active_object
        ep.data.materials.append(ex); ep.parent = rig; car_objs.append(ep)
    rig.scale = (0.946, 0.946, 0.946)
    rig.location = Vector(S['car']['pos']); rig.rotation_euler = (0, 0, S['car']['yaw'] + math.pi / 2)
mark('car')

